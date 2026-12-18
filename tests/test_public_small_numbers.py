"""Public mode: no exact count below 3 and no value built from fewer than 10 valued tenders (cards, tables, captions, bars).

Local mode must keep showing everything. The functions are in src/public_view.py (no Streamlit); app.py only formats the result.
"""
import math

import pandas as pd

import public_view as pv


def coverage(n, n_value, n_bids):
    return {"n_tenders": n, "n_with_value": n_value, "pct_with_value": 100 * n_value / n,
            "n_with_bid_data": n_bids, "pct_with_bid_data": 100 * n_bids / n}


# ---------------------------------------------------------------- (1) the four cards of a selection (buyer / division / search)

def test_summary_cards_hide_the_value_of_a_buyer_with_fewer_than_10_valued_tenders():
    """The state security department case: 4 tenders, 4 with a value."""
    shown = pv.summary_numbers(coverage(4, 4, 2), 2650568.0, public=True)
    assert math.isnan(shown["known_value_eur"])                   # a sum of 4 contract values is not shown
    assert shown["n_tenders"] == 4 and shown["n_with_value"] == 4  # counts from 3 up are shown
    assert shown["n_with_bid_data"] == "<3" and math.isnan(shown["pct_with_bid_data"])   # 2 bid data -> "<3", share hidden


def test_summary_cards_of_a_tiny_selection_show_only_small_text():
    shown = pv.summary_numbers(coverage(2, 1, 0), 500.0, public=True)
    assert shown["n_tenders"] == shown["n_with_value"] == shown["n_with_bid_data"] == "<3"
    assert math.isnan(shown["pct_with_value"]) and math.isnan(shown["known_value_eur"])


def test_summary_cards_keep_a_value_of_10_valued_tenders_and_local_mode_shows_everything():
    assert pv.summary_numbers(coverage(40, 10, 5), 1234.0, public=True)["known_value_eur"] == 1234.0
    local = pv.summary_numbers(coverage(2, 1, 0), 500.0, public=False)
    assert local["n_tenders"] == 2 and local["known_value_eur"] == 500.0 and local["pct_with_value"] == 50.0


# ---------------------------------------------------------------- (2) and (5) count tables, (3) the share caption

def test_count_table_by_method_shows_small_counts_as_text():
    table = pd.DataFrame({"procurement_method": ["open", "direct", "selective"], "n_tenders": [40, 2, 1]})
    shown = pv.protect_table(table, ["n_tenders"], public=True)
    assert list(shown["n_tenders"]) == [40, "<3", "<3"]
    assert list(pv.protect_table(table, ["n_tenders"], public=False)["n_tenders"]) == [40, 2, 1]


def test_share_caption_hides_a_share_of_a_small_count_and_a_share_of_a_value_from_few_tenders():
    assert pv.share_caption_numbers(0.04, 2, 0.5, 40, public=True)[0] != 0.04      # 2 tenders: the share is hidden
    pct_n, pct_value = pv.share_caption_numbers(1.5, 70, 2.0, 4, public=True)
    assert pct_n == 1.5 and math.isnan(pct_value)                                  # 4 valued tenders: no value share
    assert pv.share_caption_numbers(0.04, 2, 0.5, 4, public=False) == (0.04, 0.5)


# ---------------------------------------------------------------- (4) the CPV division main table

def division_rows():
    return pd.DataFrame({
        "cpv_division": ["33", "45", "99"], "n_tenders": [400, 25, 1], "n_with_value": [300, 5, 1],
        "known_value_eur": [9e6, 1.5e6, 7e5], "n_competitive_with_bid_data": [200, 2, 0],
        "pct_single_bid": [30.0, float("nan"), float("nan")]})


def division_protect(public):
    return pv.protect_table(division_rows(), ["n_tenders", "n_with_value", "n_competitive_with_bid_data"],
                            value_columns={"known_value_eur": "n_with_value"}, public=public)


def test_division_table_hides_values_from_fewer_than_10_valued_tenders_and_small_counts():
    shown = division_protect(True).set_index("cpv_division")
    assert shown.loc["33", "known_value_eur"] == 9e6                               # 300 valued tenders: shown
    assert math.isnan(shown.loc["45", "known_value_eur"]) and shown.loc["45", "n_with_value"] == 5   # 5 valued: hidden, n stays
    assert math.isnan(shown.loc["99", "known_value_eur"]) and shown.loc["99", "n_tenders"] == "<3"
    assert shown.loc["45", "n_competitive_with_bid_data"] == "<3" and shown.loc["99", "n_competitive_with_bid_data"] == "<3"


def test_division_table_in_local_mode_is_unchanged():
    assert division_protect(False).equals(division_rows())


# ---------------------------------------------------------------- (6) the coverage tables of the overview

def test_coverage_table_hides_the_share_of_a_masked_count():
    table = pd.DataFrame({"procurement_method": ["open", "(missing)"], "n_tenders": [4199, 32],
                          "n_with_value": [3029, 4], "pct_with_value": [72.1, 12.5],
                          "n_with_bid_data": [1760, 1], "pct_with_bid_data": [41.9, 3.1]})
    shown = pv.protect_table(table, ["n_tenders", "n_with_value", "n_with_bid_data"],
                             hides={"n_with_value": ["pct_with_value"], "n_with_bid_data": ["pct_with_bid_data"]}, public=True)
    assert shown.loc[1, "n_with_bid_data"] == "<3" and math.isnan(shown.loc[1, "pct_with_bid_data"])
    assert shown.loc[1, "pct_with_value"] == 12.5 and shown.loc[0, "pct_with_bid_data"] == 41.9    # the rest is untouched


# ---------------------------------------------------------------- bars (the monthly chart of a buyer)

def test_bar_chart_values_below_3_are_flattened_in_public_mode_only():
    bars = [("Sau", 1), ("Vas", 2), ("Kov", 3), ("Bal", 0)]
    assert [value for _, value in pv.mask_bars(bars, True)] == [0, 0, 3, 0]
    assert pv.mask_bars(bars, False) == bars
