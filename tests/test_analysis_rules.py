"""Identical-value tolerance, single-bid share and the Wilson interval (src/analysis.py)."""
import math

import pandas as pd
import pytest

import analysis


# ---- identical value (0.005 EUR)
def test_identical_tolerance_constant_is_half_a_cent():
    assert analysis.IDENTICAL_TOLERANCE_EUR == 0.005


def test_identical_within_half_a_cent_only():
    contract = pd.Series([100.0, 100.004, 100.006, 100.01, 100.0 + 1e-10])
    estimate = pd.Series([100.0] * 5)
    # 1e-10 is the rounding leftover of summed lot values and must be ignored. (Exactly 0.005 is not tested:
    # 100.005 - 100.0 is 0.00499999... in computer arithmetic, so the boundary itself is not reliable.)
    assert analysis.is_identical(contract, estimate).tolist() == [True, True, False, False, True]


def test_identical_is_symmetric():
    assert analysis.is_identical(pd.Series([99.0]), pd.Series([99.001])).iloc[0]
    assert analysis.is_identical(pd.Series([99.001]), pd.Series([99.0])).iloc[0]


# ---- Wilson interval
def test_wilson_zero_n_is_empty():
    low, high = analysis.wilson_interval(0, 0)
    assert math.isnan(low) and math.isnan(high)


def test_wilson_known_value():
    # 50 of 100 at 95%: the textbook Wilson interval is 40.4% - 59.6%.
    assert analysis.wilson_interval(50, 100) == (40.4, 59.6)


def test_wilson_stays_inside_0_and_100_at_the_edges():
    low0, high0 = analysis.wilson_interval(0, 20)
    low1, high1 = analysis.wilson_interval(20, 20)
    assert low0 == 0.0 and 0 < high0 < 100
    assert high1 == 100.0 and 0 < low1 < 100


def test_wilson_contains_the_measured_share_and_narrows_with_n():
    low_a, high_a = analysis.wilson_interval(10, 40)
    low_b, high_b = analysis.wilson_interval(100, 400)
    assert low_a < 25 < high_a and low_b < 25 < high_b
    assert (high_b - low_b) < (high_a - low_a)


def test_safe_pct():
    assert analysis.safe_pct(1, 3) == 33.3
    assert math.isnan(analysis.safe_pct(1, 0))


# ---- single-bid share
def test_single_bid_share_counts_only_tenders_with_bid_data():
    frame = pd.DataFrame({
        "g": ["a"] * 6,
        "has_bid_data": [True, True, True, True, False, False],
        "max_lot_bids": [1, 1, 3, 2, None, None],       # single bid = every lot with data has exactly 1 bid
        "min_lot_bids": [1, 1, 1, 2, None, None],
        "total_bids": [1, 1, 5, 2, None, None],
    })
    row = analysis.competition_table(frame, "g").iloc[0]
    assert row["n_tenders"] == 6
    assert row["n_with_bid_data"] == 4                    # the two without data are NOT in the denominator
    assert row["n_single_bid"] == 2
    assert row["pct_single_bid"] == 50.0
    assert row["pct_any_single_bid_lot"] == 75.0          # 3 of 4 have at least one lot with exactly 1 bid
    assert row["pct_with_bid_data"] == 66.7
    assert (row["range_low"], row["range_high"]) == analysis.wilson_interval(2, 4)


def test_small_group_is_noted():
    frame = pd.DataFrame({"g": ["a"] * 3, "has_bid_data": [True] * 3, "max_lot_bids": [1, 2, 3],
                          "min_lot_bids": [1, 2, 3], "total_bids": [1, 2, 3]})
    assert analysis.competition_table(frame, "g").iloc[0]["note"] == "n < 30 with bid data"
