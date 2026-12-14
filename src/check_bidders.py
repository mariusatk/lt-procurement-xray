"""Check whether bids_details*.csv (2023) can give the number of bidders per tender.

Compares them with awards.csv and with bids_statistics 'electronicBids'.
Only counts are printed - no data rows and no tenderer names (possible personal data).
"""

from pathlib import Path

import pandas as pd

YEAR = 2023
UNPACKED_DIR = Path(__file__).resolve().parent.parent / "data" / "unpacked" / str(YEAR)


def read(filename: str) -> pd.DataFrame:
    path = sorted(UNPACKED_DIR.rglob(filename))[0]
    return pd.read_csv(path, low_memory=False)


def main() -> None:
    main_df = read("main.csv")
    bids = read("bids_details.csv")
    tenderers = read("bids_details_tenderers.csv")
    awards = read("awards.csv")
    stats = read("bids_statistics.csv")
    total = len(main_df)

    # --- 1. Keys: bid ids repeat between tenders, so the pair (main_ocid, id) is the real key.
    print("bids_details.id unique:", bids["id"].is_unique)
    print("(main_ocid, id) unique:", not bids.duplicated(["main_ocid", "id"]).any())

    # --- 2. Coverage: how many tenders have at least one row?
    # nunique() counts distinct values in a column.
    print(f"\nTenders with a bids_details row: {bids['main_ocid'].nunique():,} of {total:,}")
    print(f"Tenders with a tenderers row:    {tenderers['main_ocid'].nunique():,} of {total:,}")

    # --- 3. Are the bids just the winning bids? Compare with awards.relatedBid.
    # set(zip(a, b)) builds a set of (a, b) pairs, so we can intersect two sets with &.
    award_keys = set(zip(awards["main_ocid"], awards["relatedBid"].astype(str)))
    bid_keys = set(zip(bids["main_ocid"], bids["id"].astype(str)))
    both = award_keys & bid_keys
    print(f"\nbids_details rows: {len(bid_keys):,} | awards rows: {len(award_keys):,}")
    print(f"bids that are the relatedBid of an award: {len(both):,} ({len(both) / len(bid_keys):.1%})")
    print(f"bids that are NOT an award's relatedBid: {len(bid_keys - award_keys):,}")

    # --- 4. Bids per lot versus electronicBids per lot.
    # groupby(...).size() counts rows in each group; here: bid rows per (tender, lot).
    bids_per_lot = bids.groupby(["main_ocid", "relatedLots"]).size().rename("bid_rows").reset_index()
    electronic = stats[stats["measure"] == "electronicBids"]
    # merge() joins two tables side by side where the key columns are equal (like SQL JOIN).
    joined = electronic.merge(
        bids_per_lot,
        left_on=["main_ocid", "relatedLot"],
        right_on=["main_ocid", "relatedLots"],
        how="inner",
    )
    print(f"\nLots with electronicBids: {len(electronic):,} | found in bids_details: {len(joined):,}")
    print(f"electronicBids > bid rows: {(joined['value'] > joined['bid_rows']).sum():,}")
    print(f"electronicBids == bid rows: {(joined['value'] == joined['bid_rows']).sum():,}")
    print(f"electronicBids < bid rows: {(joined['value'] < joined['bid_rows']).sum():,}")


if __name__ == "__main__":
    main()
