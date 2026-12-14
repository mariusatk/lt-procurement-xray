"""Electronic bids per lot and per tender (one year at a time), from bids_statistics.csv and tender_lots.csv.

Outputs (data/processed/):
  lot_bids.csv     one row per lot that has an 'electronicBids' number:
                   main_ocid, lot_id, electronic_bids
  tender_bids.csv  one row for EVERY tender in main.csv:
                   main_ocid, n_lots, n_lots_with_bid_data, electronic_bids_total,
                   electronic_bids_min_lot, electronic_bids_max_lot, bids_status

bids_status:
  all_lots            bid numbers exist for every lot of the tender
  some_lots           bid numbers exist for only some lots (the total is then too low)
  no_electronic_data  no 'electronicBids' number at all (the tender may still have other
                      statistics, or none); the bid columns are left EMPTY, not 0

Limits:
  - 'electronicBids' counts electronic bids only. Whether it equals all bids is not verified.
  - bids_details.csv is NOT used: it mostly contains the winning bids (see docs/data_sources.md).
  - A "single-bid" lot (electronic_bids == 1) is a statistical indicator of low competition,
    nothing more. It can only be computed for tenders that have electronic bid data.

Raw data in data/raw and data/unpacked is only read, never changed.
Only counts are printed - no data rows.

Output: data/processed/<year>/lot_bids.csv and tender_bids.csv
Usage:  python src/clean_bids.py              (all years in src/years.py)
        python src/clean_bids.py --year 2023  (one year)
"""

import pandas as pd

from years import processed_dir, unpacked_dir, years_from_command_line


def read_table(year: int, filename: str, columns: list[str]) -> pd.DataFrame:
    """Read selected columns of one CSV as TEXT (ids stay exactly as written)."""
    matches = sorted(unpacked_dir(year).rglob(filename))
    if not matches:
        raise FileNotFoundError(f"{filename} not found under {unpacked_dir(year)}")
    return pd.read_csv(matches[0], usecols=columns, dtype=str)


def build_lot_bids(statistics: pd.DataFrame) -> pd.DataFrame:
    """One row per (tender, lot) with the number of electronic bids."""
    # Keep only the rows that count electronic bids. The file also has smeBids, etc.
    electronic = statistics[statistics["measure"] == "electronicBids"]

    lot_bids = pd.DataFrame(
        {
            "main_ocid": electronic["main_ocid"],
            "lot_id": electronic["relatedLot"],
            # to_numeric stops with an error if some value is not a number.
            "electronic_bids": pd.to_numeric(electronic["value"]).astype(int),
        }
    )
    return lot_bids.sort_values(["main_ocid", "lot_id"]).reset_index(drop=True)


def build_tender_bids(
    tenders: pd.DataFrame, lots: pd.DataFrame, lot_bids: pd.DataFrame
) -> pd.DataFrame:
    """One row for every tender: how many lots it has, and a summary of the bids."""
    # Number of lots per tender, from tender_lots.csv. size() counts the rows of each group.
    lots_per_tender = lots.groupby("main_ocid").size().rename("n_lots").reset_index()

    # Summary of the lot numbers: one row per tender that has any bid data.
    # agg(...) computes several values at once; named aggregation = new_name=(column, function).
    summary = (
        lot_bids.groupby("main_ocid")
        .agg(
            n_lots_with_bid_data=("electronic_bids", "size"),
            electronic_bids_total=("electronic_bids", "sum"),
            electronic_bids_min_lot=("electronic_bids", "min"),
            electronic_bids_max_lot=("electronic_bids", "max"),
        )
        .reset_index()
    )

    # how="left": keep EVERY tender from main.csv. Tenders without lots or without bid data
    # get empty values in the new columns.
    result = tenders.merge(lots_per_tender, on="main_ocid", how="left").merge(
        summary, on="main_ocid", how="left"
    )

    # A tender without any bid data has 0 lots with data (the count is known), but its totals
    # stay EMPTY, because "no data" is not the same as "zero bids".
    result["n_lots_with_bid_data"] = result["n_lots_with_bid_data"].fillna(0)

    # Status. np.select would do the same; plain masks are easier to read.
    has_data = result["n_lots_with_bid_data"] > 0
    # fillna(False): a tender without lots in tender_lots.csv has an empty n_lots, so the
    # comparison is empty too; "not known" must count as "does not cover all lots".
    covers_all = (result["n_lots_with_bid_data"] == result["n_lots"]).fillna(False)
    status = pd.Series("no_electronic_data", index=result.index)
    status[has_data] = "some_lots"
    status[has_data & covers_all] = "all_lots"
    result["bids_status"] = status

    # Columns that hold whole numbers but may be empty: use the nullable "Int64" type,
    # otherwise pandas turns them into decimals (3.0) because NaN is a decimal.
    for column in [
        "n_lots", "n_lots_with_bid_data", "electronic_bids_total",
        "electronic_bids_min_lot", "electronic_bids_max_lot",
    ]:
        result[column] = result[column].astype("Int64")

    columns = [
        "main_ocid", "n_lots", "n_lots_with_bid_data", "electronic_bids_total",
        "electronic_bids_min_lot", "electronic_bids_max_lot", "bids_status",
    ]
    return result[columns].sort_values("main_ocid").reset_index(drop=True)


def check_result(
    tender_bids: pd.DataFrame, lot_bids: pd.DataFrame, tenders: pd.DataFrame, lots: pd.DataFrame
) -> None:
    """Safety checks: stop with an error if something does not add up."""
    # lot_bids
    assert not lot_bids.duplicated(["main_ocid", "lot_id"]).any(), "a lot appears twice"
    assert lot_bids["lot_id"].notna().all(), "a lot has no id"
    assert (lot_bids["electronic_bids"] >= 0).all(), "a negative number of bids"
    assert lot_bids["main_ocid"].isin(tenders["main_ocid"]).all(), "bids for an unknown tender"
    known_lots = set(zip(lots["main_ocid"], lots["id"]))
    assert all(key in known_lots for key in zip(lot_bids["main_ocid"], lot_bids["lot_id"])), \
        "a lot with bids is not in tender_lots.csv"

    # tender_bids
    assert tender_bids["main_ocid"].is_unique, "a tender appears more than once"
    assert len(tender_bids) == len(tenders), "a tender got lost or added"
    assert tender_bids["n_lots_with_bid_data"].sum() == len(lot_bids), "lot rows do not add up"
    assert tender_bids["electronic_bids_total"].sum() == lot_bids["electronic_bids"].sum(), \
        "total of bids does not add up"
    allowed = {"all_lots", "some_lots", "no_electronic_data"}
    assert set(tender_bids["bids_status"]) <= allowed, "unexpected bids_status"
    # Values exist exactly when the tender has bid data.
    # astype(bool): comparing an "Int64" column gives the type "boolean", which .equals() does
    # not treat as the same as plain "bool" - so we convert it first.
    has_data = (tender_bids["n_lots_with_bid_data"] > 0).astype(bool)
    assert has_data.equals(tender_bids["electronic_bids_total"].notna()), "data and totals disagree"
    assert has_data.equals(tender_bids["bids_status"] != "no_electronic_data"), "data and status disagree"
    # A tender cannot have bid numbers for more lots than it has.
    known = tender_bids["n_lots"].notna()
    assert (tender_bids.loc[known, "n_lots_with_bid_data"] <= tender_bids.loc[known, "n_lots"]).all(), \
        "more lots with data than lots"
    assert (tender_bids["electronic_bids_min_lot"].dropna() <= tender_bids["electronic_bids_max_lot"].dropna()).all()


def clean_year(year: int) -> None:
    tenders = read_table(year, "main.csv", ["ocid"]).rename(columns={"ocid": "main_ocid"})
    lots = read_table(year, "tender_lots.csv", ["main_ocid", "id"])
    statistics = read_table(year, "bids_statistics.csv", ["main_ocid", "relatedLot", "measure", "value"])
    print(f"Tenders in main.csv: {len(tenders):,}")
    print(f"Rows in tender_lots.csv: {len(lots):,}")
    print(f"Rows in bids_statistics.csv: {len(statistics):,}")

    lot_bids = build_lot_bids(statistics)
    tender_bids = build_tender_bids(tenders, lots, lot_bids)
    check_result(tender_bids, lot_bids, tenders, lots)
    print("All checks passed.\n")

    print("lot_bids:")
    print(f"  Lot rows: {len(lot_bids):,}")
    print(f"  Total electronic_bids: {lot_bids['electronic_bids'].sum():,}")
    print(f"  Largest single lot: {lot_bids['electronic_bids'].max():,}")
    print(f"  Lots with 0 bids: {(lot_bids['electronic_bids'] == 0).sum():,}")

    print("\ntender_bids:")
    print(f"  Tenders (rows): {len(tender_bids):,}")
    print("  bids_status counts:")
    for status, count in tender_bids["bids_status"].value_counts().items():
        print(f"    {status}: {count:,}")
    with_data = tender_bids["electronic_bids_total"].notna().sum()
    print(f"  Tenders with electronic bid data: {with_data:,} ({with_data / len(tender_bids):.1%})")
    print(f"  Tenders without lots in tender_lots.csv (n_lots empty): {tender_bids['n_lots'].isna().sum():,}")
    print(f"  Tenders whose total is 0: {(tender_bids['electronic_bids_total'] == 0).sum():,}")

    # Single-bid indicators. Only computed for tenders that HAVE electronic bid data.
    print("  Of the tenders with electronic bid data:")
    print(f"    every lot with data has exactly 1 bid (max == 1): "
          f"{(tender_bids['electronic_bids_max_lot'] == 1).sum():,}")
    print(f"    at least one lot with data has exactly 1 bid (min == 1): "
          f"{(tender_bids['electronic_bids_min_lot'] == 1).sum():,}")

    # Information: tenders that have other statistics (smeBids, ...) but no electronicBids.
    other_only = set(statistics["main_ocid"]) - set(lot_bids["main_ocid"])
    print(f"  Tenders with other statistics but no electronicBids: {len(other_only):,}")
    print(f"  Tenders with no statistics at all: {len(tenders) - statistics['main_ocid'].nunique():,}")

    output_dir = processed_dir(year)
    output_dir.mkdir(parents=True, exist_ok=True)
    lot_bids.to_csv(output_dir / "lot_bids.csv", index=False)
    tender_bids.to_csv(output_dir / "tender_bids.csv", index=False)
    print(f"\nSaved: {output_dir / 'lot_bids.csv'}")
    print(f"Saved: {output_dir / 'tender_bids.csv'}")


def main() -> None:
    for year in years_from_command_line("Electronic bids per lot and per tender."):
        print(f"\n===== {year} =====")
        clean_year(year)


if __name__ == "__main__":
    main()
