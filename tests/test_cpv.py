"""CPV rules (src/clean_cpv.py): one code per tender, 8-digit codes, the division keeps its leading zero."""
import pandas as pd
import pytest

import clean_cpv


def items(rows):
    """Tiny made-up tender_items table: (tender, code) pairs, in file order."""
    return pd.DataFrame(rows, columns=["main_ocid", "cpv_code"])


def test_most_frequent_code_wins():
    result = clean_cpv.choose_one_cpv_per_tender(items([("t1", "33100000"), ("t1", "45000000"), ("t1", "45000000")]))
    assert result.loc[0, "cpv_code"] == "45000000"
    assert result.loc[0, "n_cpv_codes"] == 2


def test_tie_goes_to_the_code_that_appears_first_in_the_file():
    result = clean_cpv.choose_one_cpv_per_tender(items([("t1", "45000000"), ("t1", "33100000")]))
    assert result.loc[0, "cpv_code"] == "45000000"


def test_exactly_one_row_per_tender():
    result = clean_cpv.choose_one_cpv_per_tender(
        items([("t1", "33100000"), ("t2", "03111000"), ("t2", "03111000"), ("t3", "45000000"), ("t3", "33100000")]))
    assert result["main_ocid"].tolist() == ["t1", "t2", "t3"]
    assert result["main_ocid"].is_unique


def test_division_is_text_and_keeps_the_leading_zero():
    result = clean_cpv.choose_one_cpv_per_tender(items([("t1", "03111000")]))
    assert result.loc[0, "cpv_division"] == "03"
    assert pd.api.types.is_string_dtype(result["cpv_division"])


def test_mixed_flag_is_true_only_when_the_items_span_several_divisions():
    result = clean_cpv.choose_one_cpv_per_tender(
        items([("same", "33100000"), ("same", "33200000"), ("mixed", "33100000"), ("mixed", "45000000")])
    ).set_index("main_ocid")
    assert not result.loc["same", "cpv_mixed"]      # two codes, one division (33)
    assert result.loc["mixed", "cpv_mixed"]


def test_seven_digit_code_stops_the_script():
    with pytest.raises(ValueError):
        clean_cpv.check_codes(items([("t1", "3310000")]))


def test_missing_code_stops_the_script():
    with pytest.raises(ValueError):
        clean_cpv.check_codes(items([("t1", None)]))


def test_eight_digit_codes_pass_even_with_leading_zero():
    clean_cpv.check_codes(items([("t1", "03111000"), ("t2", "45000000")]))   # no error


def test_long_form_with_check_digit_is_shortened_and_zero_is_kept():
    table = items([("t1", "03111000-4"), ("t2", "45000000")])
    changed = clean_cpv.strip_check_digit(table)
    assert changed == 1
    assert table["cpv_code"].tolist() == ["03111000", "45000000"]


def test_other_malformed_codes_are_not_repaired():
    table = items([("t1", "3310000-1")])           # 7 digits plus a check digit: not the accepted form
    assert clean_cpv.strip_check_digit(table) == 0
    with pytest.raises(ValueError):
        clean_cpv.check_codes(table)
