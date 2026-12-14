"""Clean main.csv (one year at a time): one row per tender, plus a table of buyers.

Outputs (data/processed/):
  tenders_main.csv  one row per tender, columns:
      main_ocid, record_date, buyer_id, source_tender_id, tender_title, tender_description,
      procurement_method, procurement_method_details, main_category, award_criteria,
      tender_end_date, estimated_value_eur
  buyers.csv        one row per buyer_id: buyer_id, buyer_name, n_names_in_source

Rules (decided in Phase 2):
  - Constant and almost empty columns are dropped (they stay in the raw file).
  - Dates are saved as text YYYY-MM-DD. The time part is always midnight, so it is dropped.
  - estimated_value_eur = tender_value_amount, ONLY when the currency is EUR.
    It is the ESTIMATED value of the tender, not the contract price. Other currencies are
    left empty (no conversion).
  - Missing categories stay empty. Nothing is filled in.
  - One buyer_id with several names: the most frequent name wins (tie: first in the file).

GDPR note: tender_title and tender_description are free text and may contain names of people.
They were not checked. Decide how to handle them before publishing the data.

Raw data in data/raw and data/unpacked is only read, never changed.
Only counts are printed - no data rows.

Output: data/processed/<year>/tenders_main.csv and buyers.csv
Usage:  python src/clean_main.py              (all years in src/years.py)
        python src/clean_main.py --year 2023  (one year)
"""

import pandas as pd

from years import processed_dir, unpacked_dir, years_from_command_line

# Columns we keep from main.csv, and the new name each one gets.
KEEP_COLUMNS = {
    "ocid": "main_ocid",
    "date": "record_date",
    "buyer_id": "buyer_id",
    "buyer_name": "buyer_name",  # used for the buyers table only, removed from tenders later
    "tender_id": "source_tender_id",
    "tender_title": "tender_title",
    "tender_description": "tender_description",
    "tender_procurementMethod": "procurement_method",
    "tender_procurementMethodDetails": "procurement_method_details",
    "tender_mainProcurementCategory": "main_category",
    "tender_awardCriteria": "award_criteria",
    "tender_tenderPeriod_endDate": "tender_end_date",
    "tender_value_amount": "tender_value_amount",
    "tender_value_currency": "tender_value_currency",
}


def read_main(year: int) -> pd.DataFrame:
    """Read the kept columns of main.csv. Everything is read as TEXT first."""
    matches = sorted(unpacked_dir(year).rglob("main.csv"))
    if not matches:
        raise FileNotFoundError(f"main.csv not found under {unpacked_dir(year)}")
    # usecols: load only the columns we keep. dtype=str: no guessing of types, so ids stay
    # exactly as written. We convert dates and numbers ourselves below.
    main = pd.read_csv(matches[0], usecols=list(KEEP_COLUMNS), dtype=str)
    return main.rename(columns=KEEP_COLUMNS)


def clean_date(column: pd.Series) -> tuple[pd.Series, int]:
    """Turn date text like 2023-01-02T00:00:00.000Z into 2023-01-02.

    Returns the cleaned column and the number of values that could not be read as a date.
    """
    # errors="coerce": a value that is not a date becomes NaT ("not a time") instead of a crash.
    # utc=True: treat all values as UTC so mixed time zones cannot cause an error.
    parsed = pd.to_datetime(column, errors="coerce", utc=True)
    # Values that had text but did not parse = unreadable dates. Empty cells are not counted.
    unreadable = int(column.notna().sum() - parsed.notna().sum())
    # .dt.strftime("%Y-%m-%d") writes the date part as text. NaT stays empty.
    return parsed.dt.strftime("%Y-%m-%d"), unreadable


def clean_estimated_value(main: pd.DataFrame) -> pd.Series:
    """Estimated value in EUR; empty if the amount is missing or the currency is not EUR."""
    # to_numeric turns the text into numbers and stops with an error if some text is not a number.
    amount = pd.to_numeric(main["tender_value_amount"])
    # where(condition): keep the value where the condition is True, otherwise make it empty.
    return amount.where(main["tender_value_currency"] == "EUR")


def build_tenders(main: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Return the cleaned tenders table and the number of unreadable dates."""
    tenders = main.copy()
    tenders["record_date"], bad_record = clean_date(main["record_date"])
    tenders["tender_end_date"], bad_end = clean_date(main["tender_end_date"])
    tenders["estimated_value_eur"] = clean_estimated_value(main)

    columns = [
        "main_ocid", "record_date", "buyer_id", "source_tender_id", "tender_title",
        "tender_description", "procurement_method", "procurement_method_details",
        "main_category", "award_criteria", "tender_end_date", "estimated_value_eur",
    ]
    return tenders[columns], bad_record + bad_end


def build_buyers(main: pd.DataFrame) -> pd.DataFrame:
    """One row per buyer_id. If a buyer_id has several names, take the most frequent one."""
    names = main[["buyer_id", "buyer_name"]].reset_index(drop=True)
    names["position"] = names.index  # position in the file, for the tie-break

    # Step 1: for each (buyer_id, name) pair: how many tenders, and where it first appears.
    counts = (
        names.groupby(["buyer_id", "buyer_name"])
        .agg(n_tenders=("position", "size"), first_position=("position", "min"))
        .reset_index()
    )
    # Step 2: how many different names each buyer_id has (nunique = number of different values).
    n_names = counts.groupby("buyer_id").size().rename("n_names_in_source").reset_index()

    # Step 3: best name first (more tenders, then earlier in the file), keep one row per buyer_id.
    counts = counts.sort_values(
        ["buyer_id", "n_tenders", "first_position"], ascending=[True, False, True]
    )
    best = counts.drop_duplicates(subset="buyer_id", keep="first")[["buyer_id", "buyer_name"]]

    buyers = best.merge(n_names, on="buyer_id", how="left")
    return buyers.sort_values("buyer_id").reset_index(drop=True)


def check_result(tenders: pd.DataFrame, buyers: pd.DataFrame, main: pd.DataFrame) -> None:
    """Safety checks: stop with an error if something does not add up."""
    assert tenders["main_ocid"].is_unique, "a tender appears more than once"
    assert len(tenders) == len(main), "a tender got lost or added"
    assert tenders["main_ocid"].notna().all(), "a tender has no main_ocid"
    assert tenders["buyer_id"].notna().all(), "a tender has no buyer_id"
    assert tenders["record_date"].notna().all(), "a tender has no readable record_date"
    assert buyers["buyer_id"].is_unique, "a buyer appears more than once"
    assert buyers["buyer_name"].notna().all(), "a buyer has no name"
    # Every buyer_id used in tenders must exist in buyers, and the other way round.
    assert set(tenders["buyer_id"]) == set(buyers["buyer_id"]), "tenders and buyers do not match"
    assert (tenders["estimated_value_eur"].dropna() > 0).all(), "an estimated value is zero or negative"


def clean_year(year: int) -> None:
    raw = read_main(year)
    print(f"Rows read from main.csv: {len(raw):,}")

    tenders, unreadable_dates = build_tenders(raw)
    buyers = build_buyers(raw)
    check_result(tenders, buyers, raw)
    print("All checks passed.\n")

    print(f"Tenders: {len(tenders):,}")
    print(f"Buyers: {len(buyers):,}")
    print(f"Buyers without a name: {buyers['buyer_name'].isna().sum():,}")

    print("\nDates:")
    print(f"  Unreadable dates (record_date + tender_end_date): {unreadable_dates:,}")
    print(f"  record_date: {tenders['record_date'].min()} .. {tenders['record_date'].max()}")
    print(f"  tender_end_date: {tenders['tender_end_date'].min()} .. {tenders['tender_end_date'].max()}")
    print(f"  tender_end_date missing: {tenders['tender_end_date'].isna().sum():,}")

    with_value = tenders["estimated_value_eur"].notna().sum()
    print("\nEstimated value:")
    print(f"  estimated_value_eur filled: {with_value:,} ({with_value / len(tenders):.1%})")
    print(f"  Largest estimated_value_eur: {tenders['estimated_value_eur'].max():,.0f} EUR")

    print("\nMissing categories:")
    for column in ["main_category", "procurement_method", "award_criteria"]:
        print(f"  {column}: {tenders[column].isna().sum():,}")

    # Buyer problems in the source (information only; nothing is merged automatically).
    pairs = raw[["buyer_id", "buyer_name"]].drop_duplicates()
    ids_with_2_names = pairs["buyer_id"][pairs["buyer_id"].duplicated(keep=False)].unique()
    names_with_2_ids = pairs["buyer_name"][pairs["buyer_name"].duplicated(keep=False)].unique()
    print("\nBuyer inconsistencies in the source:")
    print(f"  buyer_id with several names: {len(ids_with_2_names):,} "
          f"(tenders: {raw['buyer_id'].isin(ids_with_2_names).sum():,})")
    print(f"  name with several buyer_ids: {len(names_with_2_ids):,} "
          f"(tenders: {raw['buyer_name'].isin(names_with_2_ids).sum():,})")

    output_dir = processed_dir(year)
    output_dir.mkdir(parents=True, exist_ok=True)
    tenders.to_csv(output_dir / "tenders_main.csv", index=False)
    buyers.to_csv(output_dir / "buyers.csv", index=False)
    print(f"\nSaved: {output_dir / 'tenders_main.csv'}")
    print(f"Saved: {output_dir / 'buyers.csv'}")


def main() -> None:
    for year in years_from_command_line("Clean main.csv: tenders and buyers."):
        print(f"\n===== {year} =====")
        clean_year(year)


if __name__ == "__main__":
    main()
