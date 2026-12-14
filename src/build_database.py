"""Build the SQLite database data/processed/public_money.db from the cleaned CSV files of ALL years.

Tables:
  buyers    one row per buyer, the same table for all years   (from <year>/buyers.csv)
  buyer_names_by_year  the name(s) of each buyer as the source gave them IN EACH YEAR (so that one year
            can still be described exactly as its own file says)
  tenders   one row per tender, ONE WIDE TABLE                (<year>/tenders_main.csv + tender_cpv.csv
            + tender_awards.csv + tender_bids.csv, joined on main_ocid)
  lot_bids  one row per lot with electronic bids              (from <year>/lot_bids.csv)

Years: every year in src/years.py. Each tender row carries
  source_year        the year of the file it comes from (checked against the year of record_date)
  low_coverage_year  1 for years whose data is clearly less complete (LOW_COVERAGE_YEARS, today 2024), else 0
A question about one year is asked with  WHERE source_year = 2023.

Checked BEFORE anything is inserted (the script stops if one fails):
  - main_ocid is unique across all years,
  - the year of record_date equals source_year for every tender,
  - the per-year numbers of the CSV files are printed; they are compared with the database after the insert.

The database is rebuilt from scratch on every run: the old file is deleted first.
Only files in data/processed are read and written. data/raw and data/unpacked are never touched.
Run the clean_*.py scripts first (see README.md).

No supplier data (names of companies or people) is loaded. Free-text columns tender_title and
tender_description may contain personal data (GDPR) - not checked, see docs/data_sources.md.
"""

import sqlite3
from pathlib import Path

import pandas as pd

from years import YEARS, processed_dir

PROJECT_DIR = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"
DB_PATH = PROCESSED_DIR / "public_money.db"

# Years whose data is clearly less complete (docs/data_sources.md, "Several years"). They are loaded, but
# every tender of such a year gets low_coverage_year = 1, so analyses and the app can warn or leave them out.
LOW_COVERAGE_YEARS = {2024}

# The per-year figures that the cleaning scripts printed (see docs/data_sources.md). The database must give
# exactly these: tenders, tenders with a contract value, sum of contract values (EUR), tenders with bid data.
EXPECTED_PER_YEAR = {
    2020: (4392, 3193, 2881989961, 1778),
    2021: (4559, 3217, 2889961057, 1953),
    2022: (4990, 3587, 4246565123, 2203),
    2023: (4854, 3479, 4580065294, 1967),
    2024: (4801, 3014, 6261576406, 1256),
}

# Explicit table definitions. We write them by hand (instead of letting pandas guess) so that
#   - codes and dates are TEXT (leading zeros survive),
#   - keys, foreign keys and CHECK rules are real database rules,
#   - SQLite has no true/false type, so yes/no columns are INTEGER 0/1.
SCHEMA = """
CREATE TABLE buyers (
    buyer_id          TEXT PRIMARY KEY,
    buyer_name        TEXT NOT NULL,        -- if the source has several names for one id: see merge_buyers()
    n_names_in_source INTEGER NOT NULL      -- how many different names the source has for this id (all years)
);

CREATE TABLE buyer_names_by_year (
    buyer_id          TEXT NOT NULL REFERENCES buyers (buyer_id),
    source_year       INTEGER NOT NULL,
    buyer_name        TEXT NOT NULL,        -- the main name of the id in that year's file
    n_names_in_source INTEGER NOT NULL,     -- how many different names that year's file has for the id
    PRIMARY KEY (buyer_id, source_year)
);

CREATE TABLE tenders (
    main_ocid                  TEXT PRIMARY KEY,   -- unique across ALL years (checked before inserting)
    source_year                INTEGER NOT NULL CHECK (source_year >= 2006),  -- year of the source file
    low_coverage_year          INTEGER NOT NULL CHECK (low_coverage_year IN (0, 1)),  -- 1 = less complete year
    record_date                TEXT NOT NULL,      -- YYYY-MM-DD, meaning of the source field not documented
    tender_end_date            TEXT,               -- YYYY-MM-DD, empty for some tenders
    buyer_id                   TEXT NOT NULL REFERENCES buyers (buyer_id),
    source_tender_id           TEXT,
    tender_title               TEXT,               -- free text, may contain personal data (GDPR)
    tender_description         TEXT,               -- free text, may contain personal data (GDPR)
    procurement_method         TEXT,
    procurement_method_details TEXT,
    main_category              TEXT,
    award_criteria             TEXT,
    estimated_value_eur        REAL,               -- ESTIMATED value of the tender, EUR only
    cpv_code                   TEXT NOT NULL CHECK (length(cpv_code) = 8),
    cpv_division               TEXT NOT NULL CHECK (length(cpv_division) = 2),
    n_cpv_codes                INTEGER NOT NULL,
    cpv_mixed                  INTEGER NOT NULL CHECK (cpv_mixed IN (0, 1)),
    contract_value_eur         REAL,               -- empty when unknown, never 0
    value_status               TEXT NOT NULL CHECK (value_status IN
                                   ('ok', 'partial', 'non_eur_only', 'missing_value', 'no_award')),
    n_awards                   INTEGER NOT NULL,
    multi_award_lot            INTEGER NOT NULL CHECK (multi_award_lot IN (0, 1)),
    n_lots                     INTEGER,
    n_lots_with_bid_data       INTEGER NOT NULL,
    electronic_bids_total      INTEGER,            -- empty when there is no electronic bid data
    electronic_bids_min_lot    INTEGER,
    electronic_bids_max_lot    INTEGER,
    bids_status                TEXT NOT NULL CHECK (bids_status IN
                                   ('all_lots', 'some_lots', 'no_electronic_data')),
    -- the year of record_date must be the year of the file (the first 4 characters of YYYY-MM-DD)
    CHECK (CAST(substr(record_date, 1, 4) AS INTEGER) = source_year),
    -- needed so that lot_bids can point to (main_ocid, source_year) together
    UNIQUE (main_ocid, source_year)
);

CREATE TABLE lot_bids (
    main_ocid       TEXT NOT NULL,
    source_year     INTEGER NOT NULL,
    lot_id          TEXT NOT NULL,
    electronic_bids INTEGER NOT NULL CHECK (electronic_bids >= 0),
    PRIMARY KEY (main_ocid, lot_id),
    -- the lot must belong to a tender of the SAME year
    FOREIGN KEY (main_ocid, source_year) REFERENCES tenders (main_ocid, source_year)
);

-- Indexes make the most common filters and joins fast.
CREATE INDEX idx_tenders_buyer_id      ON tenders (buyer_id);
CREATE INDEX idx_tenders_cpv_division  ON tenders (cpv_division);
CREATE INDEX idx_tenders_main_category ON tenders (main_category);
CREATE INDEX idx_tenders_source_year   ON tenders (source_year);
CREATE INDEX idx_lot_bids_source_year  ON lot_bids (source_year);
"""

# Column groups of the wide tenders table, by type. Used to convert the text read from CSV.
TENDER_COLUMNS = [
    "main_ocid", "source_year", "low_coverage_year", "record_date", "tender_end_date", "buyer_id", "source_tender_id", "tender_title",
    "tender_description", "procurement_method", "procurement_method_details", "main_category",
    "award_criteria", "estimated_value_eur", "cpv_code", "cpv_division", "n_cpv_codes", "cpv_mixed",
    "contract_value_eur", "value_status", "n_awards", "multi_award_lot", "n_lots",
    "n_lots_with_bid_data", "electronic_bids_total", "electronic_bids_min_lot",
    "electronic_bids_max_lot", "bids_status",
]
REAL_COLUMNS = ["estimated_value_eur", "contract_value_eur"]
INTEGER_COLUMNS = [
    "n_cpv_codes", "n_awards", "n_lots", "n_lots_with_bid_data", "electronic_bids_total",
    "electronic_bids_min_lot", "electronic_bids_max_lot",
]
YES_NO_COLUMNS = ["cpv_mixed", "multi_award_lot"]


def read_csv_as_text(year: int, filename: str) -> pd.DataFrame:
    """Read a cleaned CSV of one year with EVERY column as text, so nothing is guessed (no lost zeros)."""
    path = processed_dir(year) / filename
    if not path.exists():
        raise FileNotFoundError(f"{path} not found - run the clean_*.py scripts first (see README.md).")
    # keep_default_na=False + na_values=[""]: only an EMPTY cell means "missing". Without this,
    # pandas would also turn real text such as "NA" or "null" in a title into a missing value.
    return pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])


def to_whole_numbers(column: pd.Series) -> pd.Series:
    """Text -> whole numbers, empty stays empty. Stops with an error on anything else."""
    return pd.to_numeric(column).astype("Int64")


def yes_no_to_int(column: pd.Series) -> pd.Series:
    """'True' / 'False' (as written by the clean scripts) -> 1 / 0."""
    converted = column.map({"True": 1, "False": 0})
    if converted.isna().any():
        raise ValueError(f"unexpected value in a yes/no column: {column.name}")
    return converted.astype(int)


def join_one_to_one(left: pd.DataFrame, right: pd.DataFrame, name: str) -> pd.DataFrame:
    """Add the columns of `right` to `left` (matching main_ocid). Every tender must match once."""
    # Both tables must describe exactly the same tenders. (We compare the main_ocid values, not
    # the other columns: those may be legitimately empty, e.g. contract_value_eur.)
    if set(left["main_ocid"]) != set(right["main_ocid"]):
        raise ValueError(f"{name} does not contain exactly the same tenders as tenders_main")
    # validate="one_to_one": pandas stops with an error if a main_ocid repeats on either side.
    joined = left.merge(right, on="main_ocid", how="left", validate="one_to_one")
    if len(joined) != len(left):
        raise ValueError(f"joining {name} changed the number of tenders")
    return joined


def build_tenders_table(year: int) -> pd.DataFrame:
    """Combine the four one-row-per-tender CSV files of ONE year into the wide tenders table."""
    tenders = read_csv_as_text(year, "tenders_main.csv")
    tenders = join_one_to_one(tenders, read_csv_as_text(year, "tender_cpv.csv"), "tender_cpv")
    tenders = join_one_to_one(tenders, read_csv_as_text(year, "tender_awards.csv"), "tender_awards")
    tenders = join_one_to_one(tenders, read_csv_as_text(year, "tender_bids.csv"), "tender_bids")
    tenders["source_year"] = year
    tenders["low_coverage_year"] = int(year in LOW_COVERAGE_YEARS)

    for column in REAL_COLUMNS:
        tenders[column] = pd.to_numeric(tenders[column])
    for column in INTEGER_COLUMNS:
        tenders[column] = to_whole_numbers(tenders[column])
    for column in YES_NO_COLUMNS:
        tenders[column] = yes_no_to_int(tenders[column])
    return tenders[TENDER_COLUMNS]


def insert_rows(connection: sqlite3.Connection, table: str, data: pd.DataFrame) -> None:
    """Insert all rows of a DataFrame into a table. Empty values become NULL."""
    # astype(object) turns numpy numbers into plain Python numbers (sqlite3 needs those);
    # where(notna, None) turns every empty value (NaN / pd.NA) into None, which SQLite stores as NULL.
    clean = data.astype(object).where(data.notna(), None)
    placeholders = ", ".join("?" for _ in data.columns)
    sql = f"INSERT INTO {table} ({', '.join(data.columns)}) VALUES ({placeholders})"
    connection.executemany(sql, clean.itertuples(index=False, name=None))


def merge_buyers(buyers_by_year: dict[int, pd.DataFrame], tenders: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One buyers table for all years (plus the names by year). Prints every buyer_id that has different names in different years.

    Rule when one buyer_id has several names: take the name that was the main name of the id in the
    years with the most tenders (the tender counts of the years are added up per name). On a tie the
    name of the latest year wins. n_names_in_source = how many different names the source has for the id:
    the largest per-year number, or the number of different yearly main names if that is larger.
    The second returned table keeps what each year's file said (name and number of names for the id).
    """
    stacked = pd.concat([table.assign(source_year=year) for year, table in buyers_by_year.items()],
                        ignore_index=True)
    # Tenders per buyer and year: the weight of each yearly name.
    per_year = tenders.groupby(["buyer_id", "source_year"]).size().rename("n_tenders").reset_index()
    stacked = stacked.merge(per_year, on=["buyer_id", "source_year"], how="left", validate="one_to_one")

    names_per_id = stacked.groupby("buyer_id")["buyer_name"].nunique()
    conflicts = names_per_id[names_per_id > 1].index
    print(f"\nBuyers: {stacked['buyer_id'].nunique():,} different buyer_id over all years.")
    print(f"buyer_id with DIFFERENT names in different years: {len(conflicts):,}")
    for buyer_id in conflicts:
        rows = stacked[stacked["buyer_id"] == buyer_id].sort_values("source_year")
        print(f"  buyer_id {buyer_id}:")
        for row in rows.itertuples():
            print(f"    {row.source_year}: {row.buyer_name}  ({row.n_tenders} tenders, "
                  f"names for this id in that year: {row.n_names_in_source})")

    # The winning name per buyer_id: most tenders in total, then the latest year.
    by_name = (stacked.groupby(["buyer_id", "buyer_name"])
               .agg(total_tenders=("n_tenders", "sum"), last_year=("source_year", "max"))
               .reset_index()
               .sort_values(["buyer_id", "total_tenders", "last_year"], ascending=[True, False, False]))
    chosen = by_name.drop_duplicates("buyer_id", keep="first")[["buyer_id", "buyer_name"]]
    for buyer_id in conflicts:
        print(f"  -> kept for {buyer_id}: {chosen.loc[chosen['buyer_id'] == buyer_id, 'buyer_name'].iloc[0]}")

    stacked["n_names_in_source"] = pd.to_numeric(stacked["n_names_in_source"])
    n_names = pd.DataFrame({
        "per_year_max": stacked.groupby("buyer_id")["n_names_in_source"].max(),
        "yearly_main_names": names_per_id,
    }).max(axis=1).astype(int).rename("n_names_in_source").reset_index()
    buyers = chosen.merge(n_names, on="buyer_id", validate="one_to_one").sort_values("buyer_id")
    if set(buyers["buyer_id"]) != set(tenders["buyer_id"]):
        raise ValueError("buyers and tenders do not describe the same buyer ids")
    by_year = stacked[["buyer_id", "source_year", "buyer_name", "n_names_in_source"]]
    by_year = by_year.astype({"n_names_in_source": int}).sort_values(["buyer_id", "source_year"])
    return buyers.reset_index(drop=True), by_year.reset_index(drop=True)


def check_across_years(tenders: pd.DataFrame) -> None:
    """Checks that need ALL years together. Stops with an error if one fails."""
    print("\nChecks across all years (before inserting):")
    duplicated = tenders["main_ocid"].duplicated(keep=False)
    print(f"  main_ocid values: {len(tenders):,} rows, {tenders['main_ocid'].nunique():,} different")
    print(f"  main_ocid appearing more than once (inside a year or between years): {int(duplicated.sum()):,}")
    if duplicated.any():
        years = tenders.loc[duplicated].groupby("main_ocid")["source_year"].nunique()
        raise ValueError(f"{int(duplicated.sum())} duplicated main_ocid rows "
                         f"({int((years > 1).sum())} ocids appear in more than one year) - nothing was inserted")
    wrong_year = tenders["record_date"].str[:4].astype(int) != tenders["source_year"]
    print(f"  tenders whose record_date year differs from source_year: {int(wrong_year.sum()):,}")
    if wrong_year.any():
        raise ValueError("a record_date lies outside the year of its file - nothing was inserted")


def csv_year_numbers(tenders: pd.DataFrame) -> pd.DataFrame:
    """The per-year figures computed straight from the CSV data (the same figures the cleaning scripts print)."""
    rows = []
    for year, part in tenders.groupby("source_year"):
        rows.append({
            "source_year": year,
            "tenders": len(part),
            "with_value": int(part["contract_value_eur"].notna().sum()),
            "value_sum_eur": round(float(part["contract_value_eur"].sum())),
            "with_bid_data": int(part["electronic_bids_total"].notna().sum()),
        })
    return pd.DataFrame(rows).set_index("source_year")


# One JOIN query: tenders + buyers + (lot_bids summed per tender). The lot_bids are summed in a sub-query
# FIRST; joining the raw lot rows would repeat each tender once per lot and inflate the sums.
# {select} and {where} are filled in below (all years, one row per year, or one year only).
JOIN_QUERY = """
    SELECT {select}
           COUNT(*)                                  AS tenders,
           COUNT(b.buyer_id)                         AS tenders_with_buyer,
           COUNT(t.contract_value_eur)               AS tenders_with_value,
           ROUND(SUM(t.contract_value_eur), 0)       AS contract_value_sum,
           COUNT(lb.main_ocid)                       AS tenders_with_bid_data,
           SUM(lb.bids)                              AS bids_from_lot_bids,
           SUM(t.electronic_bids_total)              AS bids_from_tenders,
           SUM(lb.bids <> t.electronic_bids_total)   AS tenders_where_they_differ
    FROM tenders AS t
    JOIN buyers AS b ON b.buyer_id = t.buyer_id
    LEFT JOIN (SELECT main_ocid, SUM(electronic_bids) AS bids
               FROM lot_bids GROUP BY main_ocid) AS lb ON lb.main_ocid = t.main_ocid
    {where}
"""
JOIN_COLUMNS = ["tenders", "tenders_with_buyer", "tenders_with_value", "contract_value_sum",
                "tenders_with_bid_data", "bids_from_lot_bids", "bids_from_tenders", "tenders_where_they_differ"]


def verify(connection: sqlite3.Connection, expected_rows: dict[str, int], csv_numbers: pd.DataFrame) -> None:
    """Print and check the database. Stops with an error if something does not add up."""
    print("\nRow counts:")
    for table, expected in expected_rows.items():
        count = connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"  {table}: {count:,}")
        assert count == expected, f"{table}: {count} rows in the database, {expected} in the CSV"

    # PRAGMA foreign_key_check lists every row whose foreign key points to nothing.
    violations = connection.execute("PRAGMA foreign_key_check").fetchall()
    print(f"\nForeign key violations: {len(violations):,}")
    assert not violations, "foreign key violations found"
    integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
    print(f"Integrity check: {integrity}")
    assert integrity == "ok"

    # CPV codes must still be 8 characters of TEXT everywhere (leading zeros kept).
    lengths, types = connection.execute(
        "SELECT COUNT(DISTINCT length(cpv_code)) || ':' || MIN(length(cpv_code)), "
        "COUNT(DISTINCT typeof(cpv_code)) || ':' || MIN(typeof(cpv_code)) FROM tenders"
    ).fetchone()
    short = connection.execute("SELECT COUNT(*) FROM tenders WHERE length(cpv_code) <> 8").fetchone()[0]
    with_zero = connection.execute("SELECT COUNT(*) FROM tenders WHERE cpv_code LIKE '0%'").fetchone()[0]
    print(f"\ncpv_code: distinct lengths:min = {lengths} | distinct types:min = {types}")
    print(f"  tenders with cpv_code not 8 characters: {short:,}")
    print(f"  tenders with cpv_code starting with 0: {with_zero:,}")
    assert short == 0 and types == "1:text"

    # The same JOIN query for ALL years together.
    query = JOIN_QUERY.format(select="", where="")
    result = dict(zip(JOIN_COLUMNS, connection.execute(query).fetchone()))
    print("\nJOIN query (tenders + buyers + lot_bids), ALL years together:")
    for name, value in result.items():
        print(f"  {name}: {value:,.0f}" if value is not None else f"  {name}: NULL")
    assert result["tenders"] == result["tenders_with_buyer"], "a tender has no buyer"
    assert result["bids_from_lot_bids"] == result["bids_from_tenders"], "bids do not add up"
    assert result["tenders_where_they_differ"] == 0, "tender totals differ from lot_bids"

    # The same query, one row per year. Compared with (1) the CSV data and (2) the cleaning scripts' figures.
    query = JOIN_QUERY.format(select="t.source_year, MIN(t.low_coverage_year) AS low_coverage_min, "
                                     "MAX(t.low_coverage_year) AS low_coverage_max,",
                              where="GROUP BY t.source_year ORDER BY t.source_year")
    per_year = pd.DataFrame(connection.execute(query).fetchall(),
                            columns=["source_year", "low_coverage_min", "low_coverage_max"] + JOIN_COLUMNS)
    print("\nPer year (database):")
    print(per_year[["source_year", "low_coverage_min", "tenders", "tenders_with_value", "contract_value_sum",
                    "tenders_with_bid_data"]].rename(columns={"low_coverage_min": "low_coverage_year"})
          .to_string(index=False, formatters={"contract_value_sum": "{:,.0f}".format}))
    for row in per_year.itertuples():
        year = row.source_year
        flag = int(year in LOW_COVERAGE_YEARS)
        assert row.low_coverage_min == row.low_coverage_max == flag, f"{year}: wrong low_coverage_year"
        in_db = (row.tenders, row.tenders_with_value, int(row.contract_value_sum), row.tenders_with_bid_data)
        from_csv = csv_numbers.loc[year]
        csv_tuple = (from_csv["tenders"], from_csv["with_value"], from_csv["value_sum_eur"], from_csv["with_bid_data"])
        assert in_db == csv_tuple, f"{year}: database {in_db} differs from the CSV files {csv_tuple}"
        assert in_db == EXPECTED_PER_YEAR[year], f"{year}: {in_db} differs from the cleaning-script figures {EXPECTED_PER_YEAR[year]}"
    print("  -> every year matches the CSV files AND the figures printed by the cleaning scripts.")

    # buyer_names_by_year must have exactly one row for every buyer that has tenders in that year.
    gaps = connection.execute("""
        SELECT COUNT(*) FROM (
            SELECT DISTINCT buyer_id, source_year FROM tenders
            EXCEPT SELECT buyer_id, source_year FROM buyer_names_by_year
            UNION ALL
            SELECT buyer_id, source_year FROM buyer_names_by_year
            EXCEPT SELECT DISTINCT buyer_id, source_year FROM tenders)
    """).fetchone()[0]
    print(f"\nbuyer_names_by_year rows that do not match the buyers of the tenders (per year): {gaps:,}")
    assert gaps == 0, "buyer_names_by_year does not match the tenders"

    # The 2023-only figures that the whole analysis was built on must be reproducible with one condition.
    query = JOIN_QUERY.format(select="", where="WHERE t.source_year = 2023")
    only_2023 = dict(zip(JOIN_COLUMNS, connection.execute(query).fetchone()))
    print("\nOnly source_year = 2023:")
    for name in ["tenders", "tenders_with_value", "contract_value_sum", "tenders_with_bid_data"]:
        print(f"  {name}: {only_2023[name]:,.0f}")
    assert (only_2023["tenders"], only_2023["tenders_with_value"], only_2023["contract_value_sum"],
            only_2023["tenders_with_bid_data"]) == (4854, 3479, 4580065294, 1967), "2023 figures changed"


def main() -> None:
    tenders_by_year, buyers_by_year, lot_bids_by_year = [], {}, []
    for year in YEARS:
        tenders = build_tenders_table(year)[TENDER_COLUMNS].copy()
        buyers_by_year[year] = read_csv_as_text(year, "buyers.csv")
        lot_bids = read_csv_as_text(year, "lot_bids.csv")
        lot_bids["electronic_bids"] = to_whole_numbers(lot_bids["electronic_bids"])
        lot_bids["source_year"] = year
        tenders_by_year.append(tenders)
        lot_bids_by_year.append(lot_bids)
        print(f"{year}: {len(tenders):,} tenders, {len(lot_bids):,} lot_bids rows read"
              + ("  (low_coverage_year = 1)" if year in LOW_COVERAGE_YEARS else ""))

    tenders = pd.concat(tenders_by_year, ignore_index=True)
    lot_bids = pd.concat(lot_bids_by_year, ignore_index=True)[["main_ocid", "source_year", "lot_id", "electronic_bids"]]
    check_across_years(tenders)
    buyers, buyer_names_by_year = merge_buyers(buyers_by_year, tenders)
    csv_numbers = csv_year_numbers(tenders)

    # Rebuild from scratch: delete the old database file (our own output, never raw data).
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    DB_PATH.unlink(missing_ok=True)

    connection = sqlite3.connect(DB_PATH)
    try:
        # SQLite checks foreign keys only if we switch this on for the connection.
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(SCHEMA)
        # Parents first (buyers, tenders), then the table that points to them (lot_bids).
        # "with connection" saves everything at the end, or undoes everything if an error happens.
        with connection:
            insert_rows(connection, "buyers", buyers)
            insert_rows(connection, "buyer_names_by_year", buyer_names_by_year)
            insert_rows(connection, "tenders", tenders)
            insert_rows(connection, "lot_bids", lot_bids)
        verify(connection, {"tenders": len(tenders), "buyers": len(buyers), "lot_bids": len(lot_bids),
                            "buyer_names_by_year": len(buyer_names_by_year)}, csv_numbers)
    finally:
        connection.close()

    print(f"\nDatabase saved: {DB_PATH}")


if __name__ == "__main__":
    main()
