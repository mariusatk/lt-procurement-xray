"""Build the small PUBLIC database from the full local one. The public app reads only this file.

Why: the public website must not carry titles, descriptions, anomaly rows or the thresholds of the method. The full database
stays on your machine. This script copies ONLY what the public pages use (allow-lists below), and replaces the anomaly
rows by summary tables in which every count below 3 is already the text "<3" (the same rule as on the page, so the file
cannot be opened to read the exact small counts).

Reads:  data/processed/public_money.db   (READ-ONLY; run build_database.py, anomalies.py and audit_flagged.py first)
Writes: data/public/public_money_public.db   (about 4 MB; committed to git; replaced on every run)

What goes in (ALLOWED_COLUMNS):
  tenders                  the columns the pages use; NO tender_title, NO tender_description, no supplier or award data
  buyer_names_by_year      buyer id, year, name (names of buyers, checked with src/check_buyers_gdpr.py)
  value_anomaly_groups     group, group size and MEDIAN only (no lower / upper bound, no spread: they would let a reader find the flagged values)
  public_anomaly_*         summary tables (counts per scope: 0 = all years together, or one year). NO tender id, NO value, NO z-score.
What stays out: value_anomalies, value_anomaly_audit, lot_bids, buyers, every other column.
Tender ids stay in `tenders` because the tender search lists them. That means the ids of flagged tenders are in the file
among all the others; nothing in the file says which ones are flagged (check_public_db tests this).

After writing, the script checks the file itself (check_public_db) and stops with an error when anything is wrong.
Run:    python src/build_public_db.py    (without -I: it imports analysis.py and public_view.py)
"""

import sqlite3
import sys
from pathlib import Path

import pandas as pd

import public_view
from analysis import DB_PATH, PUBLIC_DB_PATH, open_database

ALLOWED_COLUMNS = {
    "tenders": ["main_ocid", "source_year", "low_coverage_year", "record_date", "buyer_id", "tender_end_date", "cpv_division",
                "procurement_method", "main_category", "contract_value_eur", "estimated_value_eur", "value_status", "n_lots",
                "bids_status", "electronic_bids_total", "electronic_bids_min_lot", "electronic_bids_max_lot"],
    "buyer_names_by_year": ["buyer_id", "source_year", "buyer_name"],
    "value_anomaly_groups": ["cpv_division", "main_category", "method_class", "n_with_value", "median_eur"],
    "public_anomaly_totals": ["scope_year", "n_tenders", "n_no_value", "n_missing_category", "n_missing_method",
                              "n_small_group", "n_scored", "n_high", "n_low"],
    "public_anomaly_by_year": ["source_year", "n_scored", "n_high", "n_low", "pct_flagged"],
    "public_anomaly_by_class": ["audit_class", "n_high", "n_low", "scope_year"],
    "public_anomaly_by_group": ["cpv_division", "main_category", "method_class", "n_with_value", "n_high", "n_low", "scope_year"],
    "public_anomaly_by_method": ["method_class", "n_scored", "n_high", "n_low", "scope_year"],
}
# Names that must never appear as a column of the public file (a second, explicit guard next to the allow-list).
FORBIDDEN_COLUMNS = {"tender_title", "tender_description", "z_score", "percentile_in_group", "fold_vs_group_median", "group_n",
                     "status", "not_scored_reason", "low_threshold_eur", "high_threshold_eur", "robust_sigma_log10", "mad_log10",
                     "audit_class_signs", "supplier", "winner", "awards_cover_only_some_lots"}
ID_MARKER = "ocds-"
ID_TABLE = "tenders"      # the only table that may hold tender ids (the search page lists every tender)


def load_anomaly_rows(connection: sqlite3.Connection) -> pd.DataFrame:
    """One row per tender of the years with anomaly scores, WITHOUT the id and the value: only what the summaries count."""
    sql = """
        SELECT a.source_year, a.status, a.not_scored_reason, a.cpv_division, a.main_category, a.method_class, u.audit_class
        FROM value_anomalies AS a
        LEFT JOIN value_anomaly_audit AS u ON u.main_ocid = a.main_ocid
    """
    return pd.read_sql_query(sql, connection)


def check_public_db(path: Path, full_connection: sqlite3.Connection | None = None) -> list:
    """Look inside the public database file. Returns a list of problems (empty = fine).

    - exactly the allowed tables, each with exactly its allowed columns, none of the forbidden columns
    - no tender id in any table other than `tenders` (searched in every text column)
    - when the full database is given: the same number of tenders, and no table (other than tenders) holds a flagged tender id
    """
    problems = []
    connection = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    try:
        tables = [r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
        if set(tables) != set(ALLOWED_COLUMNS):
            problems.append(f"tables differ from the allow-list: extra {sorted(set(tables) - set(ALLOWED_COLUMNS))}, "
                            f"missing {sorted(set(ALLOWED_COLUMNS) - set(tables))}")
        for table in tables:
            columns = [r[1] for r in connection.execute(f"PRAGMA table_info({table})")]
            if table in ALLOWED_COLUMNS and set(columns) != set(ALLOWED_COLUMNS[table]):
                problems.append(f"{table}: columns differ from the allow-list: {sorted(set(columns) ^ set(ALLOWED_COLUMNS[table]))}")
            if set(columns) & FORBIDDEN_COLUMNS:
                problems.append(f"{table}: forbidden columns {sorted(set(columns) & FORBIDDEN_COLUMNS)}")
            if table == ID_TABLE:
                continue
            for column in columns:                           # a tender id in any other table (any column) is a problem
                hits = connection.execute(f'SELECT COUNT(*) FROM {table} WHERE CAST("{column}" AS TEXT) LIKE ?',
                                          (f"%{ID_MARKER}%",)).fetchone()[0]
                if hits:
                    problems.append(f"{table}.{column}: {hits} values look like a tender id")
        if full_connection is not None and ID_TABLE in tables:
            n_full = full_connection.execute("SELECT COUNT(*) FROM tenders").fetchone()[0]
            n_public = connection.execute(f"SELECT COUNT(*) FROM {ID_TABLE}").fetchone()[0]
            if n_full != n_public:
                problems.append(f"tenders: {n_public} rows in the public file, {n_full} in the full database")
            flagged = [r[0] for r in full_connection.execute(
                "SELECT main_ocid FROM value_anomalies WHERE status IN ('unusually_high', 'unusually_low')")]
            for table in tables:
                if table == ID_TABLE:
                    continue
                for column in [r[1] for r in connection.execute(f"PRAGMA table_info({table})")]:
                    for start in range(0, len(flagged), 500):
                        chunk = flagged[start:start + 500]
                        marks = ",".join("?" * len(chunk))
                        found = connection.execute(f'SELECT COUNT(*) FROM {table} WHERE CAST("{column}" AS TEXT) IN ({marks})',
                                                   chunk).fetchone()[0]
                        if found:
                            problems.append(f"{table}.{column}: holds a flagged tender id")
    finally:
        connection.close()
    return problems


def build(full: sqlite3.Connection, target: Path) -> None:
    """Write the public database to `target` (a path that does not exist yet)."""
    out = sqlite3.connect(target)
    try:
        for table in ["tenders", "buyer_names_by_year"]:
            columns = ", ".join(ALLOWED_COLUMNS[table])
            pd.read_sql_query(f"SELECT {columns} FROM {table}", full).to_sql(table, out, index=False)
        groups = pd.read_sql_query(
            "SELECT cpv_division, main_category, method_class, n_with_value, median_eur FROM value_anomaly_groups "
            "WHERE usable = 1 ORDER BY n_with_value DESC, cpv_division, main_category, method_class", full)
        groups.to_sql("value_anomaly_groups", out, index=False)

        summary = public_view.mask_summary(public_view.build_summary(load_anomaly_rows(full), groups))
        for name, table in summary.items():
            table[ALLOWED_COLUMNS[f"public_anomaly_{name}"]].to_sql(f"public_anomaly_{name}", out, index=False)
        out.execute("CREATE INDEX idx_tenders_year ON tenders (source_year)")
        out.execute("CREATE INDEX idx_names_buyer_year ON buyer_names_by_year (buyer_id, source_year)")
        out.commit()
        out.execute("VACUUM")
    finally:
        out.close()


def main() -> None:
    PUBLIC_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary = PUBLIC_DB_PATH.with_suffix(".tmp")
    temporary.unlink(missing_ok=True)
    full = open_database(DB_PATH)
    try:
        build(full, temporary)
        problems = check_public_db(temporary, full)
    finally:
        full.close()
    if problems:
        temporary.unlink(missing_ok=True)
        print("STOP: the public database did not pass its own check; nothing was written.\n  - " + "\n  - ".join(problems))
        sys.exit(1)
    temporary.replace(PUBLIC_DB_PATH)
    print(f"Wrote {PUBLIC_DB_PATH.relative_to(PUBLIC_DB_PATH.parents[2])}: {PUBLIC_DB_PATH.stat().st_size / 1e6:.1f} MB; "
          "check_public_db: no problems")
    check = sqlite3.connect(f"file:{PUBLIC_DB_PATH.as_posix()}?mode=ro", uri=True)
    try:
        for table in ALLOWED_COLUMNS:
            print(f"  {table:28s}{check.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]:>8,} rows")
    finally:
        check.close()


if __name__ == "__main__":
    main()
