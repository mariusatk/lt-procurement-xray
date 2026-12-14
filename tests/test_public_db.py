"""Tests for the small public database (src/build_public_db.py) and for the checker that looks inside the file."""
import sqlite3
from pathlib import Path

import pandas as pd
import pytest

import build_public_db as bp

ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DB = ROOT / "data" / "public" / "public_money_public.db"
FULL_DB = ROOT / "data" / "processed" / "public_money.db"
needs_public_db = pytest.mark.skipif(not PUBLIC_DB.exists(), reason="the public database is not built")
needs_full_db = pytest.mark.skipif(not FULL_DB.exists(), reason="the full database is not built on this machine")


# ---------------------------------------------------------------- a tiny made-up full database (no real data, runs anywhere)

def make_full_database(path: Path) -> sqlite3.Connection:
    full = sqlite3.connect(path)
    rows = []
    for i in range(40):
        year = 2022 if i < 20 else 2023
        rows.append((f"ocds-70d2nz-{i:08x}-aaaa", year, 0, f"{year}-05-01", f"b{i % 3}", f"{year}-06-01", "33", "open", "goods",
                     1000.0 + i, None, "ok", 1, "all_lots", 2, 1, 3, f"Secret title {i}", f"Secret description {i}", 7))
    pd.DataFrame(rows, columns=bp.ALLOWED_COLUMNS["tenders"] + ["tender_title", "tender_description", "n_awards"]).to_sql(
        "tenders", full, index=False)
    pd.DataFrame({"buyer_id": ["b0", "b1", "b2"] * 2, "source_year": [2022] * 3 + [2023] * 3,
                  "buyer_name": ["Alytaus savivaldybė"] * 6}).to_sql("buyer_names_by_year", full, index=False)
    pd.DataFrame({"cpv_division": ["33"], "main_category": ["goods"], "method_class": ["competitive"], "n_with_value": [40],
                  "median_eur": [1020.0], "low_threshold_eur": [10.0], "high_threshold_eur": [99999.0],
                  "robust_sigma_log10": [0.5], "usable": [1]}).to_sql("value_anomaly_groups", full, index=False)
    status = ["unusually_high"] * 4 + ["unusually_low"] * 1 + ["within_usual_range"] * 35
    ids = [r[0] for r in rows]
    pd.DataFrame({"main_ocid": ids, "source_year": [r[1] for r in rows], "status": status, "not_scored_reason": "",
                  "cpv_division": "33", "main_category": "goods", "method_class": "competitive"}).to_sql(
        "value_anomalies", full, index=False)
    pd.DataFrame({"main_ocid": ids[:5], "audit_class": ["no_issue_found"] * 3 + ["units_candidate"] * 2}).to_sql(
        "value_anomaly_audit", full, index=False)
    full.commit()
    return full


def test_build_makes_a_clean_public_database(tmp_path):
    full = make_full_database(tmp_path / "full.db")
    target = tmp_path / "public.db"
    bp.build(full, target)
    assert bp.check_public_db(target, full) == []

    out = sqlite3.connect(target)
    tables = {r[0] for r in out.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert tables == set(bp.ALLOWED_COLUMNS)
    tender_columns = [r[1] for r in out.execute("PRAGMA table_info(tenders)")]
    assert "tender_title" not in tender_columns and "tender_description" not in tender_columns and "n_awards" not in tender_columns
    group_columns = [r[1] for r in out.execute("PRAGMA table_info(value_anomaly_groups)")]
    assert group_columns == ["cpv_division", "main_category", "method_class", "n_with_value", "median_eur"]
    # small counts are text "<3" in the file; the card numbers (totals) are exact
    by_class = pd.read_sql_query("SELECT * FROM public_anomaly_by_class WHERE scope_year = 0", out).set_index("audit_class")
    assert by_class.loc["units_candidate", "n_high"] == "<3" and by_class.loc["no_issue_found", "n_high"] == "3"
    totals = pd.read_sql_query("SELECT * FROM public_anomaly_totals WHERE scope_year = 0", out).iloc[0]
    assert (totals["n_scored"], totals["n_high"], totals["n_low"]) == (40, 4, 1)
    # no flagged tender id outside the tenders table; the ids are in tenders (the search lists them) without a flag column
    flagged = [r[0] for r in full.execute("SELECT main_ocid FROM value_anomalies WHERE status LIKE 'unusually%'")]
    for table in tables - {"tenders"}:
        for column in [r[1] for r in out.execute(f"PRAGMA table_info({table})")]:
            values = {str(r[0]) for r in out.execute(f'SELECT "{column}" FROM {table}')}
            assert not values & set(flagged)
    out.close()
    full.close()


def test_checker_finds_problems(tmp_path):
    bad = sqlite3.connect(tmp_path / "bad.db")
    bad.execute("CREATE TABLE tenders (main_ocid TEXT, tender_title TEXT)")
    bad.execute("CREATE TABLE value_anomalies (main_ocid TEXT, status TEXT)")
    bad.execute("INSERT INTO value_anomalies VALUES ('ocds-70d2nz-' || '00000001-aaaa', 'unusually_high')")
    bad.commit()
    bad.close()
    problems = " | ".join(bp.check_public_db(tmp_path / "bad.db"))
    assert "differ from the allow-list" in problems and "forbidden columns" in problems and "look like a tender id" in problems


# ---------------------------------------------------------------- the real public database file


@needs_public_db
def test_public_database_passes_its_own_check():
    assert bp.check_public_db(PUBLIC_DB) == []


@needs_public_db
def test_public_database_has_no_forbidden_tables_or_columns():
    connection = sqlite3.connect(f"file:{PUBLIC_DB.as_posix()}?mode=ro", uri=True)
    tables = {r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert not tables & {"value_anomalies", "value_anomaly_audit", "lot_bids", "buyers"}
    for table in tables:
        columns = {r[1] for r in connection.execute(f"PRAGMA table_info({table})")}
        assert not columns & bp.FORBIDDEN_COLUMNS, table
    assert "main_ocid" not in {r[1] for t in tables - {"tenders"} for r in connection.execute(f"PRAGMA table_info({t})")}
    connection.close()


@needs_public_db
def test_public_summary_tables_hold_no_small_exact_counts():
    connection = sqlite3.connect(f"file:{PUBLIC_DB.as_posix()}?mode=ro", uri=True)
    for table, columns in [("public_anomaly_by_year", ["n_scored", "n_high", "n_low"]),
                           ("public_anomaly_by_class", ["n_high", "n_low"]),
                           ("public_anomaly_by_group", ["n_with_value", "n_high", "n_low"]),
                           ("public_anomaly_by_method", ["n_scored", "n_high", "n_low"])]:
        for column in columns:
            shown = [str(r[0]).replace("\u00a0", "").replace(" ", "") for r in connection.execute(f"SELECT {column} FROM {table}")]
            assert not [v for v in shown if v.isdigit() and int(v) < 3], (table, column)
    connection.close()


@needs_public_db
@needs_full_db
def test_no_flagged_tender_id_outside_the_tenders_table_and_same_tender_count():
    full = sqlite3.connect(f"file:{FULL_DB.as_posix()}?mode=ro", uri=True)
    try:
        assert bp.check_public_db(PUBLIC_DB, full) == []
    finally:
        full.close()
