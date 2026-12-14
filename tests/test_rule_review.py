"""Tests for the rule-based review of the 60 sampled tenders."""
from pathlib import Path

import pandas as pd

import rule_review as rr

NAN = float("nan")


def verdict(value, median=100_000.0, estimate=NAN, lots=1, repeated=False):
    return rr.classify(value, median, estimate, lots, repeated)[:2]


def test_multiple_of_estimate_with_equal_lots_is_data_error():
    assert verdict(30_000, estimate=10_000, lots=3) == (rr.ERROR, "multiple_of_estimate_equal_lots")
    assert verdict(30_000, estimate=10_000, lots=2)[0] != rr.ERROR      # lots differ from the multiple
    assert verdict(30_500, estimate=10_000, lots=3)[0] != rr.ERROR      # more than 1% away from a whole multiple


def test_same_value_across_lots_is_data_error():
    assert verdict(50_000, estimate=NAN, lots=2, repeated=True) == (rr.ERROR, "same_value_across_lots")


def test_small_value_needs_estimate_support():
    assert verdict(500) == (rr.UNSURE, "small_value_no_estimate_support")
    assert verdict(500, estimate=5_000)[0] == rr.UNSURE                 # the estimate does not support it
    assert verdict(500, estimate=600) == (rr.PLAUSIBLE, "near_estimate")  # 0.83x the estimate


def test_plausible_by_estimate_then_median_otherwise_unsure():
    assert verdict(15_000, estimate=10_000) == (rr.PLAUSIBLE, "near_estimate")
    assert verdict(150_000) == (rr.PLAUSIBLE, "near_group_median")
    assert verdict(5_000_000) == (rr.UNSURE, "no_rule_applies")
    assert verdict(5_000_000, estimate=10_000, lots=1)[0] == rr.UNSURE


def test_apply_rules_checks_order_and_fills_columns():
    sheet = pd.DataFrame({"tender_id": ["a"], "year": ["2022"], "value_eur": ["15000,0"], "group_median_eur": ["100000,0"],
                          "fold_from_median": ["0,15"], "my_verdict": [""], "my_note": [""]})
    facts = pd.DataFrame({"tender_id": ["a"], "estimated_value_eur": ["10000,0"], "n_lots": ["1"],
                          "same_value_across_lots": ["no"]})
    result = rr.apply_rules(sheet, facts)
    assert result.loc[0, "my_verdict"] == rr.PLAUSIBLE and result.loc[0, "my_note"].startswith("rule-based: near_estimate")
    facts.loc[0, "tender_id"] = "b"
    try:
        rr.apply_rules(sheet, facts)
        assert False, "different ids must stop the script"
    except SystemExit:
        pass


def test_rules_never_touch_the_answer_key():
    source = Path(rr.__file__).read_text(encoding="utf-8")
    code = source.split('"""', 2)[2]   # the code after the module docstring
    assert "manual_review_key" not in code and "KEY_PATH" not in code and "value_anomal" not in code
    assert not any(w in source.lower() for w in ("risk", "fraud", "corrupt", "suspicious"))
