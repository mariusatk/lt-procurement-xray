"""Statistical anomalies in contract value (Phase 5): which tenders have an unusual value for their group?

The idea in plain words
  1. Put tenders that can be compared into a GROUP: same CPV division + same main category + the same kind of
     procedure (a direct award, or a competitive one = open or selective).
  2. Inside a group, look at the contract values on a log scale (a tender worth 10 million is "10 times" a tender worth
     1 million, not "9 million more"). Take the MEDIAN (the middle value) and the MAD (the typical distance from the
     median). Both hardly move when a few extreme values are in the group - that is why they are used.
  3. z-score = how many "typical distances" a tender is away from its group's median:
         z = 0.6745 * (log10(value) - median) / MAD          (0.6745 makes z comparable with the usual z-score)
     |z| above 3.5 -> "unusually high" (z > 3.5) or "unusually low" (z < -3.5).
  4. Next to the z-score every tender gets a PERCENTILE in its group (a plain-language reading: "the value is higher
     than 99% of the tenders in its group") and a FOLD DIFFERENCE from the group median ("3.2 times the median").

What this is NOT: a statement about why a value is unusual. A unusual value can be a data error (units, a lot value
repeated, a wrong currency), a very large or very small purchase, or a group that is too wide. There are no labels,
so nothing here is "correct" or "wrong"; the numbers only describe how far a value is from similar tenders.

Rules (agreed in Phase 5, step 1)
  - Only 2020-2023 (every year with low_coverage_year = 0 in the database; 2024 is excluded).
  - The statistics of every group come from all those years together (pooled).
  - A tender is NOT SCORED (never "0", never "normal") when: it has no contract value, its main category is empty,
    its procurement method is empty, or its group has fewer than MIN_GROUP_SIZE tenders with a value.
  - Threshold 3.5; wording stays "statistical anomaly" / "unusual value".

Reads:  data/processed/public_money.db      (tables tenders; opened READ-ONLY for reading)
Writes: data/processed/anomalies/group_stats.csv      one row per group (n, median, MAD, thresholds in EUR)
        data/processed/anomalies/tender_scores.csv    one row per tender of 2020-2023 (status, z, percentile, fold)
        public_money.db: tables value_anomaly_groups and value_anomalies (the ONLY thing written to the database;
        the other tables are not touched; build_database.py deletes and rebuilds the file, so run this script after it;
        it also removes value_anomaly_audit, so run src/audit_flagged.py after this script)

Run:    python src/anomalies.py        (without -I: it imports analysis.py and years.py)
Only aggregated numbers are printed - no tender rows.
"""

import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

from analysis import DB_PATH, MIN_GROUP_SIZE, open_database

PROJECT_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = PROJECT_DIR / "data" / "processed" / "anomalies"

Z_THRESHOLD = 3.5        # |z| above this = "unusually high" / "unusually low"
MAD_TO_SIGMA = 0.6745    # makes the z-score comparable with the usual z-score (for bell-shaped data)
GROUP_KEYS = ["cpv_division", "main_category", "method_class"]   # grouping B (agreed)

# The numbers found while planning this step (step 1). The script compares its own result with them and stops
# if they differ, because a difference would mean that the rules were applied differently.
EXPECTED_POOLED = {"groups_total": 106, "groups_usable": 40, "eligible": 13_323, "scored": 12_791,
                   "flagged": 53, "high": 26, "low": 27}

STATUS_HIGH, STATUS_LOW, STATUS_OK, STATUS_NONE = "unusually_high", "unusually_low", "within_usual_range", "not_scored"


# ------------------------------------------------------------------------------ loading


def load_tenders(connection: sqlite3.Connection) -> pd.DataFrame:
    """One row per tender of every year that is NOT flagged as lower coverage (so 2020-2023). No text columns."""
    sql = """
        SELECT main_ocid, source_year, cpv_code, cpv_division, main_category, procurement_method,
               contract_value_eur, estimated_value_eur, n_lots, multi_award_lot, value_status, cpv_mixed
        FROM tenders
        WHERE low_coverage_year = 0
    """
    return pd.read_sql_query(sql, connection)


def add_group_columns(frame: pd.DataFrame, cpv_depth: int = 2) -> pd.DataFrame:
    """Add the pieces of the group: `cpv_group` (first `cpv_depth` digits of the CPV code) and `method_class`.

    method_class: "direct" for a direct award; "competitive" for open and selective procedures (selective alone has
    too few tenders per group). An empty or unknown method stays empty (the tender will be "not scored").
    """
    frame = frame.copy()
    frame["cpv_group"] = frame["cpv_code"].str[:cpv_depth]
    frame["method_class"] = frame["procurement_method"].map(
        {"direct": "direct", "open": "competitive", "selective": "competitive"})
    frame["log_value"] = np.log10(frame["contract_value_eur"])   # NaN where the value is unknown
    return frame


def eligible_mask(frame: pd.DataFrame, keys: list) -> pd.Series:
    """Tenders that may be used for the statistics: a known value and every part of the group known."""
    return frame["contract_value_eur"].notna() & frame[keys].notna().all(axis=1)


# ------------------------------------------------------------------------------ the statistics of the groups


def fit_groups(frame: pd.DataFrame, keys: list, min_n: int = MIN_GROUP_SIZE) -> tuple[pd.DataFrame, dict]:
    """Group statistics: n, median and MAD of the log value, per group. Returns (table, sorted values per group).

    A group is `usable` when it has at least `min_n` tenders and a MAD above 0 (with MAD = 0 more than half of the
    group has the same value and a z-score cannot be computed).
    """
    rows, values = [], {}
    for group, part in frame[eligible_mask(frame, keys)].groupby(keys):
        logs = np.sort(part["log_value"].to_numpy())
        median = float(np.median(logs))
        mad = float(np.median(np.abs(logs - median)))   # MAD = median of the distances from the median
        group = group if isinstance(group, tuple) else (group,)
        rows.append({**dict(zip(keys, group)), "n_with_value": len(logs), "median_log10": median, "mad_log10": mad,
                     "usable": bool(len(logs) >= min_n and mad > 0)})
        values[group] = logs   # kept sorted so that the percentile can be looked up quickly later
    table = pd.DataFrame(rows)
    table["median_eur"] = 10 ** table["median_log10"]
    table["robust_sigma_log10"] = table["mad_log10"] / MAD_TO_SIGMA
    return table, values


def add_thresholds(stats: pd.DataFrame, z_threshold: float = Z_THRESHOLD) -> pd.DataFrame:
    """Add the two values in EUR where |z| reaches the threshold: below `low` = unusually low, above `high` = high."""
    stats = stats.copy()
    reach = z_threshold * stats["mad_log10"] / MAD_TO_SIGMA        # distance from the median, in log10
    stats["low_threshold_eur"] = 10 ** (stats["median_log10"] - reach)
    stats["high_threshold_eur"] = 10 ** (stats["median_log10"] + reach)
    return stats


# ------------------------------------------------------------------------------ scoring tenders


def score_tenders(frame: pd.DataFrame, stats: pd.DataFrame, values: dict, keys: list,
                  z_threshold: float = Z_THRESHOLD) -> pd.DataFrame:
    """Give every tender of `frame` a status, z-score, percentile and fold difference from its group's median.

    `stats` and `values` come from fit_groups(); they may come from OTHER tenders than `frame` (for example fitted on
    2020-2022 and applied to 2023). Returns a table with the same rows as `frame` (same index).
    """
    columns = keys + ["n_with_value", "median_log10", "mad_log10", "median_eur", "usable"]
    merged = frame[keys + ["log_value", "contract_value_eur"]].merge(
        stats[columns], on=keys, how="left").set_index(frame.index)

    z = MAD_TO_SIGMA * (merged["log_value"] - merged["median_log10"]) / merged["mad_log10"]
    fold = merged["contract_value_eur"] / merged["median_eur"]

    # Why a tender is not scored. The first reason that applies is given (order = the order of the rules).
    reason = pd.Series(np.select(
        [frame["contract_value_eur"].isna(), frame["main_category"].isna(), frame["method_class"].isna(),
         merged["usable"].ne(True)],
        ["no_value", "missing_category", "missing_method", "small_group"], default=""), index=frame.index)
    scored = reason == ""

    status = pd.Series(STATUS_NONE, index=frame.index)
    status[scored] = STATUS_OK
    status[scored & (z > z_threshold)] = STATUS_HIGH
    status[scored & (z < -z_threshold)] = STATUS_LOW

    # Percentile inside the group: the share of the group's values below this value (ties count half).
    percentile = pd.Series(np.nan, index=frame.index)
    for group, index in frame[scored].groupby(keys).groups.items():
        group = group if isinstance(group, tuple) else (group,)
        logs = values[group]
        own = frame.loc[index, "log_value"].to_numpy()
        below, up_to = np.searchsorted(logs, own, side="left"), np.searchsorted(logs, own, side="right")
        percentile.loc[index] = 100 * (below + up_to) / 2 / len(logs)

    result = pd.DataFrame({
        "status": status, "not_scored_reason": reason,
        "z_score": z.where(scored).round(3), "percentile_in_group": percentile.round(1),
        "fold_vs_group_median": fold.where(scored).round(3),
        "group_n": merged["n_with_value"].where(scored).astype("Int64"),
    })
    return result


def percentile_flag(scores: pd.DataFrame, cut: float = 1.0) -> pd.Series:
    """The plain percentile method: True where the tender is in the lowest or highest `cut` percent of its group."""
    p = scores["percentile_in_group"]
    return (p <= cut) | (p >= 100 - cut)


# ------------------------------------------------------------------------------ summary and checks


def summarize(frame: pd.DataFrame, stats: pd.DataFrame, scores: pd.DataFrame, keys: list) -> dict:
    """The numbers that are printed and compared with the expectations."""
    return {
        "groups_total": len(stats), "groups_usable": int(stats["usable"].sum()),
        "eligible": int(eligible_mask(frame, keys).sum()),
        "scored": int((scores["status"] != STATUS_NONE).sum()),
        "high": int((scores["status"] == STATUS_HIGH).sum()), "low": int((scores["status"] == STATUS_LOW).sum()),
        "flagged": int(scores["status"].isin([STATUS_HIGH, STATUS_LOW]).sum()),
    }


# ------------------------------------------------------------------------------ saving


GROUP_TABLE_SQL = """
    CREATE TABLE value_anomaly_groups (
        cpv_division        TEXT NOT NULL,
        main_category       TEXT NOT NULL,
        method_class        TEXT NOT NULL CHECK (method_class IN ('direct', 'competitive')),
        n_with_value        INTEGER NOT NULL CHECK (n_with_value > 0),
        median_eur          REAL NOT NULL,
        mad_log10           REAL NOT NULL,
        robust_sigma_log10  REAL NOT NULL,
        low_threshold_eur   REAL NOT NULL,
        high_threshold_eur  REAL NOT NULL,
        usable              INTEGER NOT NULL CHECK (usable IN (0, 1)),   -- 1 = n >= 30 and MAD > 0
        PRIMARY KEY (cpv_division, main_category, method_class)
    );
"""
ANOMALY_TABLE_SQL = """
    CREATE TABLE value_anomalies (
        main_ocid            TEXT PRIMARY KEY REFERENCES tenders (main_ocid),
        source_year          INTEGER NOT NULL,
        cpv_division         TEXT,
        main_category        TEXT,
        method_class         TEXT,
        status               TEXT NOT NULL CHECK (status IN
                                 ('unusually_high', 'unusually_low', 'within_usual_range', 'not_scored')),
        not_scored_reason    TEXT NOT NULL,          -- empty for scored tenders
        z_score              REAL,                    -- empty when not scored
        percentile_in_group  REAL,
        fold_vs_group_median REAL,
        group_n              INTEGER,
        CHECK ((status = 'not_scored') = (not_scored_reason <> '')),
        CHECK ((status = 'not_scored') = (z_score IS NULL))
    );
    CREATE INDEX idx_value_anomalies_status ON value_anomalies (status);
"""


def save_files(stats: pd.DataFrame, frame: pd.DataFrame, scores: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Write the two CSV files and return the two tables in the shape of the database tables."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    group_table = add_thresholds(stats)[
        GROUP_KEYS + ["n_with_value", "median_eur", "mad_log10", "robust_sigma_log10",
                      "low_threshold_eur", "high_threshold_eur", "usable"]].copy()
    group_table["usable"] = group_table["usable"].astype(int)
    for column in ["median_eur", "low_threshold_eur", "high_threshold_eur"]:
        group_table[column] = group_table[column].round(2)
    group_table[["mad_log10", "robust_sigma_log10"]] = group_table[["mad_log10", "robust_sigma_log10"]].round(4)
    group_table = group_table.sort_values("n_with_value", ascending=False).reset_index(drop=True)

    tender_table = pd.concat([frame[["main_ocid", "source_year", "cpv_division", "main_category", "method_class"]],
                              scores], axis=1)
    group_table.to_csv(OUTPUT_DIR / "group_stats.csv", index=False)
    tender_table.to_csv(OUTPUT_DIR / "tender_scores.csv", index=False)
    return group_table, tender_table


def write_to_database(group_table: pd.DataFrame, tender_table: pd.DataFrame) -> None:
    """Replace the two anomaly tables in the database. Nothing else in the database is changed."""
    connection = sqlite3.connect(DB_PATH)       # the only place in the project that opens the database for writing
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        tenders_before = connection.execute("SELECT COUNT(*) FROM tenders").fetchone()[0]
        # value_anomaly_audit (made by audit_flagged.py) points at value_anomalies, so it has to go first.
        connection.executescript("DROP TABLE IF EXISTS value_anomaly_audit; DROP TABLE IF EXISTS value_anomalies; "
                                 "DROP TABLE IF EXISTS value_anomaly_groups;")
        connection.executescript(GROUP_TABLE_SQL + ANOMALY_TABLE_SQL)
        # to_sql(append) keeps OUR table definitions (with CHECK rules); NaN becomes an empty (NULL) cell.
        group_table.to_sql("value_anomaly_groups", connection, if_exists="append", index=False)
        tender_table.to_sql("value_anomalies", connection, if_exists="append", index=False)
        connection.commit()

        violations = connection.execute("PRAGMA foreign_key_check").fetchall()
        tenders_after = connection.execute("SELECT COUNT(*) FROM tenders").fetchone()[0]
        n_groups = connection.execute("SELECT COUNT(*) FROM value_anomaly_groups").fetchone()[0]
        n_rows = connection.execute("SELECT COUNT(*) FROM value_anomalies").fetchone()[0]
        flagged = connection.execute(
            "SELECT status, COUNT(*) FROM value_anomalies GROUP BY status ORDER BY status").fetchall()
    finally:
        connection.close()
    assert not violations, f"foreign key violations: {len(violations)}"
    assert tenders_before == tenders_after, "the tenders table changed"
    assert n_groups == len(group_table) and n_rows == len(tender_table), "row counts differ after loading"
    print(f"Database: value_anomaly_groups {n_groups:,} rows, value_anomalies {n_rows:,} rows, "
          f"foreign key violations 0, tenders table unchanged ({tenders_after:,} rows)")
    print("  by status:", {status: n for status, n in flagged})


# ------------------------------------------------------------------------------ main


def main() -> None:
    connection = open_database()
    try:
        raw = load_tenders(connection)
    finally:
        connection.close()
    years = sorted(raw["source_year"].unique())
    frame = add_group_columns(raw)
    print(f"Tenders of the years {years[0]}-{years[-1]} (years with low_coverage_year = 0): {len(frame):,}")
    print(f"  with a known contract value: {int(frame['contract_value_eur'].notna().sum()):,}")

    stats, values = fit_groups(frame, GROUP_KEYS)
    scores = score_tenders(frame, stats, values, GROUP_KEYS)
    found = summarize(frame, stats, scores, GROUP_KEYS)

    reasons = scores.loc[scores["status"] == STATUS_NONE, "not_scored_reason"].value_counts()
    print(f"Groups: {found['groups_total']} in total, {found['groups_usable']} usable (n >= {MIN_GROUP_SIZE})")
    print(f"Tenders that can take part (value, category and method known): {found['eligible']:,}")
    print(f"Scored (their group is usable): {found['scored']:,}")
    print(f"Flagged at |z| > {Z_THRESHOLD}: {found['flagged']} = {100 * found['flagged'] / found['scored']:.2f}% "
          f"(unusually high {found['high']}, unusually low {found['low']})")
    print("Not scored, by reason:", {reason: int(n) for reason, n in reasons.items()})

    # Compare with what step 1 found. A difference means the rules were applied differently: stop and look.
    differences = {key: (found[key], expected) for key, expected in EXPECTED_POOLED.items() if found[key] != expected}
    if differences:
        raise SystemExit(f"STOP: the result differs from the numbers found in step 1 (found, expected): {differences}")
    print("Check: the numbers equal those found in step 1 (106 groups, 40 usable, 12,791 scored, 53 flagged).")

    group_table, tender_table = save_files(stats, frame, scores)
    print(f"Saved: {OUTPUT_DIR / 'group_stats.csv'} ({len(group_table)} rows) and tender_scores.csv ({len(tender_table):,} rows)")
    write_to_database(group_table, tender_table)


if __name__ == "__main__":
    main()
