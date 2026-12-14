"""Compute ONE contract value in EUR per tender from awards.csv (one year at a time) and save it.

Rule (decided in Phase 2, option C):
  - Only awards with a value AND currency EUR are used. No currency conversion.
  - Inside one lot (tender + relatedLots) take the LARGEST value, then add the lots up.
    Why: in 136 of 148 lots with several awards, every award has the SAME value. This is
    probably one total value repeated for each supplier (a guess, not verified), and adding
    it up would count it several times.
  - A tender without any usable value gets an EMPTY contract_value_eur (never 0).

Output: data/processed/<year>/tender_awards.csv, one row for EVERY tender in main.csv:
  main_ocid           tender key
  contract_value_eur  value in EUR, empty if unknown
  value_status        ok / partial / non_eur_only / missing_value / no_award
  n_awards            number of award rows of the tender (0 if none)
  multi_award_lot     True if some lot of the tender has more than one award

Raw data in data/raw and data/unpacked is only read, never changed.
Only counts are printed - no data rows.

Usage:  python src/clean_awards.py              (all years in src/years.py)
        python src/clean_awards.py --year 2023  (one year)
"""

import pandas as pd

from years import processed_dir, unpacked_dir, years_from_command_line


def read_table(year: int, filename: str, columns: list[str]) -> pd.DataFrame:
    """Read selected columns of one CSV as TEXT, except the ones we convert later."""
    matches = sorted(unpacked_dir(year).rglob(filename))
    if not matches:
        raise FileNotFoundError(f"{filename} not found under {unpacked_dir(year)}")
    # dtype=str keeps ids and codes exactly as written (no lost zeros, no surprises).
    return pd.read_csv(matches[0], usecols=columns, dtype=str)


def read_awards(year: int) -> pd.DataFrame:
    awards = read_table(
        year, "awards.csv", ["main_ocid", "relatedLots", "value_amount", "value_currency"]
    )
    # The amount is a real number, so convert it. errors="raise" (the default) stops the
    # script if some text is not a number - better than silently losing a value.
    awards["value_amount"] = pd.to_numeric(awards["value_amount"])
    return awards


def add_award_flags(awards: pd.DataFrame) -> pd.DataFrame:
    """Add three True/False columns that describe every award row."""
    # A row is usable only if it has an amount AND the currency is exactly EUR.
    awards["is_eur_valued"] = awards["value_amount"].notna() & (awards["value_currency"] == "EUR")
    # Another currency (DKK, BGN, ...): the currency is filled in and it is not EUR.
    awards["is_other_currency"] = awards["value_currency"].notna() & (awards["value_currency"] != "EUR")
    awards["is_missing_value"] = awards["value_amount"].isna()
    return awards


def build_status_table(awards: pd.DataFrame) -> pd.DataFrame:
    """One row per tender that has awards: counts of award rows and a value_status."""
    # groupby(...).agg(...) makes one row per tender.
    # For True/False columns "sum" counts the True values.
    per_tender = (
        awards.groupby("main_ocid")
        .agg(
            n_awards=("is_eur_valued", "size"),
            n_eur=("is_eur_valued", "sum"),
            n_other_currency=("is_other_currency", "sum"),
        )
        .reset_index()
    )

    # Status, checked in this order for every tender:
    #   all awards usable                    -> ok
    #   some usable, some not                -> partial
    #   none usable, some in another currency -> non_eur_only
    #   none usable, no other currency       -> missing_value (awards have no amount)
    # numpy.select would do the same, but plain boolean masks are easier to read.
    status = pd.Series("missing_value", index=per_tender.index)
    status[per_tender["n_other_currency"] > 0] = "non_eur_only"
    status[per_tender["n_eur"] > 0] = "partial"
    status[per_tender["n_eur"] == per_tender["n_awards"]] = "ok"
    # Order matters: a later line overwrites an earlier one, so the strongest status wins.
    per_tender["value_status"] = status
    return per_tender.drop(columns=["n_eur", "n_other_currency"])


def build_value_table(awards: pd.DataFrame) -> pd.DataFrame:
    """One row per tender with a usable EUR value: contract_value_eur."""
    usable = awards[awards["is_eur_valued"]]

    # Step 1: largest value inside each lot of each tender.
    per_lot = usable.groupby(["main_ocid", "relatedLots"])["value_amount"].max()
    # Step 2: add the lots of the same tender up. groupby(level="main_ocid") groups by
    # the first part of the index we just created.
    per_tender = per_lot.groupby(level="main_ocid").sum()
    return per_tender.rename("contract_value_eur").reset_index()


def find_multi_award_tenders(awards: pd.DataFrame) -> pd.Series:
    """Tenders where at least one lot has more than one award (all award rows count)."""
    awards_per_lot = awards.groupby(["main_ocid", "relatedLots"]).size()
    multi_lots = awards_per_lot[awards_per_lot > 1].reset_index()
    return multi_lots["main_ocid"].drop_duplicates()


def count_lots_with_different_values(awards: pd.DataFrame) -> int:
    """Information only: lots with several valued awards whose values are NOT all equal."""
    usable = awards[awards["is_eur_valued"]]
    stats = usable.groupby(["main_ocid", "relatedLots"])["value_amount"].agg(["size", "nunique"])
    return int(((stats["size"] > 1) & (stats["nunique"] > 1)).sum())


def build_tender_awards(tenders: pd.DataFrame, awards: pd.DataFrame) -> pd.DataFrame:
    """Combine everything: one row for every tender in main.csv."""
    status_table = build_status_table(awards)
    value_table = build_value_table(awards)
    multi_tenders = set(find_multi_award_tenders(awards))

    # how="left": keep EVERY tender from main.csv, even those with no award rows.
    # For them the columns from the right-hand tables are empty (NaN).
    result = (
        tenders.merge(status_table, on="main_ocid", how="left")
        .merge(value_table, on="main_ocid", how="left")
    )
    result["value_status"] = result["value_status"].fillna("no_award")
    result["n_awards"] = result["n_awards"].fillna(0).astype(int)
    result["multi_award_lot"] = result["main_ocid"].isin(multi_tenders)

    columns = ["main_ocid", "contract_value_eur", "value_status", "n_awards", "multi_award_lot"]
    return result[columns].sort_values("main_ocid").reset_index(drop=True)


def check_result(result: pd.DataFrame, tenders: pd.DataFrame, awards: pd.DataFrame) -> None:
    """Safety checks: stop with an error if something does not add up."""
    assert result["main_ocid"].is_unique, "a tender appears more than once"
    assert len(result) == len(tenders), "a tender got lost or added"
    assert awards["main_ocid"].isin(tenders["main_ocid"]).all(), "awards for an unknown tender"
    assert result["n_awards"].sum() == len(awards), "award rows do not add up"
    allowed = {"ok", "partial", "non_eur_only", "missing_value", "no_award"}
    assert set(result["value_status"]) <= allowed, "unexpected value_status"
    # A value must exist exactly for the statuses ok and partial.
    has_value = result["contract_value_eur"].notna()
    assert has_value.equals(result["value_status"].isin(["ok", "partial"])), "value and status disagree"
    assert (result.loc[has_value, "contract_value_eur"] > 0).all(), "a value is zero or negative"
    assert ((result["value_status"] == "no_award") == (result["n_awards"] == 0)).all(), "no_award mismatch"


def clean_year(year: int) -> None:
    tenders = read_table(year, "main.csv", ["ocid"]).rename(columns={"ocid": "main_ocid"})
    awards = add_award_flags(read_awards(year))
    print(f"Tenders in main.csv: {len(tenders):,}")
    print(f"Award rows read: {len(awards):,}")

    result = build_tender_awards(tenders, awards)
    check_result(result, tenders, awards)
    print("All checks passed.\n")

    print(f"Tenders (rows in result): {len(result):,}")
    print("value_status counts:")
    for status, count in result["value_status"].value_counts().items():
        print(f"  {status}: {count:,}")
    with_value = result["contract_value_eur"].notna().sum()
    print(f"Tenders with a value: {with_value:,} ({with_value / len(result):.1%})")
    print(f"Tenders without a value: {len(result) - with_value:,}")
    print(f"Sum of contract_value_eur: {result['contract_value_eur'].sum():,.0f} EUR")
    print(f"Largest contract_value_eur: {result['contract_value_eur'].max():,.0f} EUR")
    print(f"Tenders with more than one award: {(result['n_awards'] > 1).sum():,}")
    print(f"Tenders with multi_award_lot = True: {result['multi_award_lot'].sum():,}")
    print(f"Lots with several awards of DIFFERENT values: {count_lots_with_different_values(awards):,}")

    output_path = processed_dir(year) / "tender_awards.csv"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(output_path, index=False)
    print(f"\nSaved: {output_path}")


def main() -> None:
    for year in years_from_command_line("Compute one contract value in EUR per tender."):
        print(f"\n===== {year} =====")
        clean_year(year)


if __name__ == "__main__":
    main()
