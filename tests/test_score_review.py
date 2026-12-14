"""Tests for the blind-review sheet and its scoring."""
import pandas as pd

import prepare_review
import score_review as sr


def test_sheet_has_no_flag_column_and_keeps_all_rows():
    sample = pd.DataFrame({"main_ocid": ["a", "b", "c"], "year": [2022, 2023, 2023], "contract_value_eur": [100.0, 5000.0, 20.0]})
    groups = pd.DataFrame({"main_ocid": ["a", "b", "c"], "median_eur": [100.0, 500.0, 40.0]})
    sheet = prepare_review.build_sheet(sample, groups)
    assert list(sheet.columns) == prepare_review.SHEET_COLUMNS
    assert sorted(sheet["tender_id"]) == ["a", "b", "c"]
    assert sheet.set_index("tender_id").loc["b", "fold_from_median"] == 10.0
    assert (sheet["my_verdict"] == "").all()


def test_score_counts_per_group():
    key = pd.DataFrame({"main_ocid": ["a", "b", "c", "d"],
                        "status": ["unusually_high", "unusually_low", "within_usual_range", "within_usual_range"]})
    sheet = pd.DataFrame({"tender_id": ["a", "b", "c", "d"],
                          "my_verdict": ["looks like data error", "Looks plausible ", "unsure", ""]})
    counts = sr.score(sheet, key)["counts"]
    assert counts.loc["flagged", sr.ERROR] == 1 and counts.loc["flagged", sr.PLAUSIBLE] == 1
    assert counts.loc["control", sr.UNSURE] == 1 and counts.loc["control", sr.EMPTY] == 1


def test_score_reports_problems_and_unknown_wording():
    key = pd.DataFrame({"main_ocid": ["a", "b"], "status": ["unusually_high", "within_usual_range"]})
    sheet = pd.DataFrame({"tender_id": ["a", "zzz"], "my_verdict": ["maybe", "unsure"]})
    result = sr.score(sheet, key)
    text = " ".join(result["problems"])
    assert "not in your sheet" in text and "not in the key" in text and "maybe" in text


def test_report_has_no_forbidden_words():
    key = pd.DataFrame({"main_ocid": ["a"], "status": ["unusually_high"]})
    text = sr.report(sr.score(pd.DataFrame({"tender_id": ["a"], "my_verdict": ["unsure"]}), key)).lower()
    assert not any(w in text for w in ("risk", "fraud", "corrupt", "suspicious"))
