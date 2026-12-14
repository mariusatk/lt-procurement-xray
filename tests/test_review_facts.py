"""Tests for the objective facts of the manual-review sheet."""
import pandas as pd

import prepare_review_facts as pf


def award_rows(rows):
    return pd.DataFrame(rows, columns=["relatedLots", "value_amount", "value_currency"])


def test_round_thousand():
    assert pf.is_round_thousand(5000.0) and pf.is_round_thousand(12_000.004)
    assert not pf.is_round_thousand(5000.5) and not pf.is_round_thousand(999.0)
    assert not pf.is_round_thousand(0) and not pf.is_round_thousand(float("nan"))


def test_same_value_across_lots_needs_two_different_lots():
    repeated = pf.award_facts(award_rows([("1", 100.0, "EUR"), ("2", 100.0, "EUR"), ("3", 50.0, "EUR")]))
    assert repeated["same_value_across_lots"] == "yes" and repeated["n_distinct_award_values"] == 2
    one_lot = pf.award_facts(award_rows([("1", 100.0, "EUR"), ("1", 100.0, "EUR")]))  # two suppliers, one lot
    assert one_lot["same_value_across_lots"] == "no" and one_lot["n_award_rows"] == 2


def test_non_eur_rows_are_counted_apart():
    facts = pf.award_facts(award_rows([("1", 100.0, "EUR"), ("2", 100.0, "USD")]))
    assert facts["n_non_eur_award_rows"] == 1 and facts["same_value_across_lots"] == "no"


def test_facts_keep_sheet_order_and_have_no_marker_column():
    tenders = pd.DataFrame({"main_ocid": ["a", "b"], "estimated_value_eur": [None, 10.0], "n_lots": [1, 2],
                            "contract_value_eur": [1000.0, 7.0], "procurement_method": ["open", "direct"],
                            "procurement_method_details": ["pt_open", "x"], "main_category": ["goods", None]})
    awards = pd.DataFrame({"main_ocid": ["a"], "relatedLots": ["1"], "value_amount": [1000.0], "value_currency": ["EUR"]})
    facts = pf.build_facts(["b", "a"], tenders, awards)
    assert list(facts["tender_id"]) == ["b", "a"]
    assert list(facts.columns) == pf.FACT_COLUMNS
    assert not any(w in " ".join(facts.columns) for w in ("flag", "control", "status", "anomal", "title", "name"))
    assert facts.loc[0, "n_award_rows"] == 0 and facts.loc[1, "value_round_thousand"] == "yes"
