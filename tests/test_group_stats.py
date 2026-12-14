"""Tests for src/group_stats.py: coverage, value distribution and single-bid share with their small-group rules."""
import math

import pandas as pd
import pytest

import group_stats as gs
from analysis import wilson_interval


def make_frame(n: int, category: str = "goods", method: str = "open", division: str = "33", year: int = 2023,
               values=None, bids=None, estimated: int = 0) -> pd.DataFrame:
    """n tenders. values: list of contract values (None = unknown); bids: list of max-bids-per-lot (None = no data)."""
    values = values if values is not None else [100.0 * (i + 1) for i in range(n)]
    bids = bids if bids is not None else [1] * n
    return pd.DataFrame({
        "source_year": year, "cpv_division": division, "main_category": category, "procurement_method": method,
        "contract_value_eur": values,
        "estimated_value_eur": [5.0 if i < estimated else None for i in range(n)],
        "bids_status": ["no_electronic_data" if b is None else "all_lots" for b in bids],
        "electronic_bids_max_lot": [float("nan") if b is None else float(b) for b in bids]})


# ---------------------------------------------------------------- coverage


def test_coverage_counts_and_shares_per_group():
    frame = pd.concat([make_frame(40, values=[1.0] * 30 + [None] * 10, estimated=8, bids=[2] * 20 + [None] * 20),
                       make_frame(10, division="45")], ignore_index=True)
    table = gs.coverage_table(frame, "cpv_division").set_index("group")
    big = table.loc["33"]
    assert (big["n_tenders"], big["n_value"], big["n_estimated"], big["n_bid_data"]) == (40, 30, 8, 20)
    assert big["pct_value"] == 75.0 and big["pct_estimated"] == 20.0 and big["pct_bid_data"] == 50.0
    assert big["pct_method"] == 100.0 and big["pct_category"] == 100.0


def test_coverage_share_is_empty_below_30_but_counts_stay():
    table = gs.coverage_table(make_frame(10), "cpv_division").set_index("group")
    assert table.loc["33", "n_tenders"] == 10 and table.loc["33", "n_value"] == 10
    assert math.isnan(table.loc["33", "pct_value"]) and math.isnan(table.loc["33", "pct_bid_data"])


def test_coverage_missing_method_and_category_are_counted_as_missing():
    frame = make_frame(40)
    frame.loc[:9, "procurement_method"] = None
    frame.loc[:3, "main_category"] = None
    row = gs.coverage_table(frame, None).iloc[0]
    assert row["n_method"] == 30 and row["n_category"] == 36
    assert row["pct_method"] == 75.0


# ---------------------------------------------------------------- value distribution


def test_value_summary_quartiles():
    frame = make_frame(100, values=[float(i) for i in range(1, 101)])     # 1 ... 100
    row = gs.value_summary(frame, None).iloc[0]
    assert row["n_value"] == 100 and row["pct_value"] == 100.0
    assert row["median"] == pytest.approx(50.5) and row["q1"] == pytest.approx(25.75) and row["q3"] == pytest.approx(75.25)
    assert row["p10"] < row["q1"] < row["median"] < row["q3"] < row["p90"]


def test_value_summary_suppresses_small_groups_and_counts_only_known_values():
    frame = make_frame(60, values=[10.0] * 25 + [None] * 35)       # only 25 known values: below 30
    row = gs.value_summary(frame, None).iloc[0]
    assert row["n_tenders"] == 60 and row["n_value"] == 25
    assert math.isnan(row["median"]) and math.isnan(row["q1"])


def test_value_summary_never_returns_the_extremes():
    frame = make_frame(50, values=[float(i) for i in range(1, 50)] + [9_999_999.0])
    row = gs.value_summary(frame, None).iloc[0]
    assert row["p90"] < 9_999_999.0 and row["p10"] > 1.0
    assert not {"min", "max"} & set(gs.value_summary(frame, None).columns)


def test_histogram_bins_and_hidden_small_bins():
    values = pd.Series([500, 800, 2_000, 2_500, 2_900, 50_000, None])
    plain = dict(zip(gs.histogram(values)["low"], gs.histogram(values)["n"]))
    assert plain[0] == 2 and plain[1_000] == 3 and plain[30_000] == 1 and plain[3_000] == 0
    hidden = dict(zip(gs.histogram(values, hide_below=3)["low"], gs.histogram(values, hide_below=3)["n"]))
    assert hidden[1_000] == 3                                         # 3 values: drawn
    assert math.isnan(hidden[0]) and math.isnan(hidden[30_000])       # 2 and 1 values: not drawn
    assert hidden[3_000] != hidden[3_000]                             # 0 values (< 3): not drawn either


def test_histogram_counts_add_up_to_the_known_values():
    values = pd.Series([1.0, 999.0, 1_000.0, 5e6, 5e9, None])
    assert gs.histogram(values)["n"].sum() == 5


# ---------------------------------------------------------------- single-bid share


def test_single_bid_share_uses_only_tenders_with_bid_data_and_the_wilson_interval():
    frame = make_frame(100, bids=[1] * 20 + [3] * 40 + [None] * 40)
    row = gs.single_bid_table(frame, None).iloc[0]
    assert (row["n_tenders"], row["n_bid_data"], row["n_single"]) == (100, 60, 20)
    assert row["pct_bid_data"] == 60.0
    assert row["pct_single"] == pytest.approx(100 * 20 / 60, abs=0.05)
    assert (row["low"], row["high"]) == wilson_interval(20, 60)
    assert row["low"] < row["pct_single"] < row["high"]


def test_single_bid_suppressed_below_30_with_bid_data():
    frame = make_frame(100, bids=[1] * 10 + [None] * 90)          # only 10 with bid data
    row = gs.single_bid_table(frame, None).iloc[0]
    assert row["n_bid_data"] == 10 and row["n_single"] == 10
    assert math.isnan(row["pct_single"]) and math.isnan(row["low"])


def test_single_bid_can_leave_out_direct_awards():
    frame = pd.concat([make_frame(40, method="open", bids=[1] * 10 + [2] * 30),
                       make_frame(40, method="direct", bids=[1] * 40)], ignore_index=True)
    with_direct = gs.single_bid_table(frame, None).iloc[0]
    without = gs.single_bid_table(frame, None, include_direct=False).iloc[0]
    assert with_direct["n_bid_data"] == 80 and without["n_bid_data"] == 40
    assert without["pct_single"] == 25.0


def test_single_bid_by_year_gives_one_row_per_year():
    frame = pd.concat([make_frame(40, year=2022), make_frame(40, year=2023, bids=[2] * 40)], ignore_index=True)
    table = gs.single_bid_table(frame, "source_year").set_index("group")
    assert table.loc[2022, "pct_single"] == 100.0 and table.loc[2023, "pct_single"] == 0.0


# ---------------------------------------------------------------- public-mode masking


@pytest.mark.parametrize("count, expected", [(0, "<3"), (1, "<3"), (2, "<3"), (3, 3), (50, 50)])
def test_mask_count(count, expected):
    assert gs.mask_count(count) == expected


def test_count_cell_hides_share_next_to_a_masked_count():
    fmt_n, fmt_pct = (lambda n: f"{n}"), (lambda p: f"{p} %")
    assert gs.count_cell(1, 3.1, True, "maža imtis", fmt_n, fmt_pct) == "<3"          # public: no share beside '<3'
    assert gs.count_cell(1, 3.1, False, "maža imtis", fmt_n, fmt_pct) == "1 (3.1 %)"  # local: exact
    assert gs.count_cell(50, 62.5, True, "maža imtis", fmt_n, fmt_pct) == "50 (62.5 %)"
    assert gs.count_cell(12, float("nan"), True, "maža imtis", fmt_n, fmt_pct) == "12 (maža imtis)"


def test_hide_extreme_counts_removes_share_when_a_side_has_fewer_than_3():
    frame = pd.concat([make_frame(40, division="33", bids=[1] * 1 + [3] * 39),       # 1 single bid
                       make_frame(40, division="45", bids=[1] * 39 + [3] * 1),       # 1 tender with several bids
                       make_frame(40, division="71", bids=[1] * 10 + [3] * 30),      # ordinary
                       make_frame(10, division="90")], ignore_index=True)           # small group: no share anyway
    table = gs.hide_extreme_counts(gs.single_bid_table(frame, "cpv_division")).set_index("group")
    assert table.loc["33", "masked"] and table.loc["45", "masked"]
    assert math.isnan(table.loc["33", "pct_single"]) and math.isnan(table.loc["45", "high"])
    assert not table.loc["71", "masked"] and table.loc["71", "pct_single"] == 25.0
    assert not table.loc["90", "masked"] and math.isnan(table.loc["90", "pct_single"])


# ---------------------------------------------------------------- the real public database (skipped when it is missing)

PUBLIC_DB = __import__("pathlib").Path(__file__).resolve().parent.parent / "data" / "public" / "public_money_public.db"


@pytest.mark.skipif(not PUBLIC_DB.exists(), reason="public database not built")
def test_2023_numbers_match_the_existing_overview():
    import sqlite3
    connection = sqlite3.connect(PUBLIC_DB)
    frame = pd.read_sql_query("SELECT * FROM tenders WHERE source_year = 2023", connection)
    connection.close()
    cov = gs.coverage_table(frame, None).iloc[0]
    assert (cov["n_tenders"], cov["n_value"], cov["n_bid_data"]) == (4854, 3479, 1967)       # Overview cards
    row = gs.single_bid_table(frame[frame["procurement_method"] != "direct"], None).iloc[0]
    assert (row["n_bid_data"], row["pct_single"], row["low"], row["high"]) == (1854, 36.9, 34.8, 39.2)   # Overview dot plot
    direct = gs.single_bid_table(frame[frame["procurement_method"] == "direct"], None).iloc[0]
    assert (direct["n_bid_data"], direct["pct_single"]) == (113, 85.8)
    everything = gs.single_bid_table(frame, None).iloc[0]                       # "Metų palyginimas" row of 2023
    assert (everything["pct_single"], everything["low"], everything["high"]) == (39.8, 37.6, 41.9)


# ---------------------------------------------------------------- CSV export


def test_export_counts_masks_small_counts_and_their_shares_in_public_mode_only():
    table = pd.DataFrame({"group": ["a", "b", "c"], "n_value": [1, 0, 40], "pct_value": [3.1, 0.0, 80.04]})
    public = gs.export_counts(table, {"n_value": "pct_value"}, public=True)
    assert public["n_value"].tolist() == ["<3", "<3", 40]
    assert public["pct_value"].isna().tolist() == [True, True, False] and public.loc[2, "pct_value"] == 80.0
    local = gs.export_counts(table, {"n_value": "pct_value"}, public=False)
    assert local["n_value"].tolist() == [1, 0, 40] and local.loc[0, "pct_value"] == 3.1


def test_build_export_has_header_lines_then_blocks_with_decimal_comma_and_semicolon():
    meta = [("Puslapis", "Test; su kabliataškiu"), ("Metai", "2023")]
    block = pd.DataFrame({"Grupė": ["33", "45"], "Dalis, %": [30.5, float("nan")], "n": ["<3", 120]})
    text = gs.build_export(meta, [("Blokas A", block)])
    lines = text.split("\n")
    assert lines[0] == 'Puslapis;"Test; su kabliataškiu"' and lines[1] == "Metai;2023"      # a value with ';' is quoted
    assert lines[2] == "" and lines[3] == "Blokas A" and lines[4] == "Grupė;Dalis, %;n"
    assert lines[5] == "33;30,5;<3" and lines[6] == "45;;120"                                # decimal comma, empty = missing


def test_export_never_contains_tender_ids():
    frame = make_frame(40)
    block = gs.coverage_table(frame, "cpv_division")
    text = gs.build_export([("Puslapis", "x")], [("Aprėptis", block)])
    assert "ocds-" not in text and "main_ocid" not in text


def test_export_writes_whole_numbers_without_decimals():
    table = pd.DataFrame({"n": [123.0, float("nan")], "share": [30.04, 12.5]})
    text = gs.build_export([("a", "b")], [("Title", table)])
    assert "123;" in text and "123.0" not in text
    assert "30,04" in text
