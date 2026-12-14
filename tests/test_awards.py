"""Contract value rule (src/clean_awards.py): EUR only, largest per lot, then the sum; unknown stays NULL, never 0."""
import numpy as np
import pandas as pd

import clean_awards


def awards(rows):
    """Tiny made-up awards table: (tender, lot, amount, currency)."""
    table = pd.DataFrame(rows, columns=["main_ocid", "relatedLots", "value_amount", "value_currency"])
    return clean_awards.add_award_flags(table)


def tenders(*ids):
    return pd.DataFrame({"main_ocid": list(ids)})


def value_of(result, tender):
    return result.set_index("main_ocid").loc[tender, "contract_value_eur"]


def test_largest_per_lot_then_sum_over_lots():
    table = awards([("t1", "L1", 100.0, "EUR"), ("t1", "L1", 100.0, "EUR"),    # same lot twice: counted once
                    ("t1", "L1", 90.0, "EUR"),                                   # smaller award in the same lot
                    ("t1", "L2", 50.0, "EUR")])
    result = clean_awards.build_tender_awards(tenders("t1"), table)
    assert value_of(result, "t1") == 150.0           # max(100, 100, 90) + 50


def test_other_currency_is_not_converted_and_not_added():
    table = awards([("t1", "L1", 100.0, "EUR"), ("t1", "L2", 5000.0, "DKK")])
    result = clean_awards.build_tender_awards(tenders("t1"), table)
    assert value_of(result, "t1") == 100.0
    assert result.set_index("main_ocid").loc["t1", "value_status"] == "partial"


def test_only_foreign_currency_gives_empty_value_not_zero():
    result = clean_awards.build_tender_awards(tenders("t1"), awards([("t1", "L1", 5000.0, "DKK")]))
    assert np.isnan(value_of(result, "t1"))
    assert result.set_index("main_ocid").loc["t1", "value_status"] == "non_eur_only"


def test_award_without_amount_gives_empty_value_not_zero():
    result = clean_awards.build_tender_awards(tenders("t1"), awards([("t1", "L1", np.nan, "EUR")]))
    assert np.isnan(value_of(result, "t1"))
    assert result.set_index("main_ocid").loc["t1", "value_status"] == "missing_value"


def test_a_real_zero_amount_stays_zero():
    result = clean_awards.build_tender_awards(tenders("t1"), awards([("t1", "L1", 0.0, "EUR")]))
    assert value_of(result, "t1") == 0.0


def test_tender_without_any_award_is_kept_with_empty_value():
    result = clean_awards.build_tender_awards(tenders("t1", "t2"), awards([("t1", "L1", 10.0, "EUR")]))
    row = result.set_index("main_ocid").loc["t2"]
    assert np.isnan(row["contract_value_eur"])
    assert row["value_status"] == "no_award"
    assert row["n_awards"] == 0
    assert len(result) == 2                          # one row for EVERY tender


def test_multi_award_lot_is_marked():
    table = awards([("t1", "L1", 10.0, "EUR"), ("t1", "L1", 10.0, "EUR"), ("t2", "L1", 5.0, "EUR")])
    result = clean_awards.build_tender_awards(tenders("t1", "t2"), table).set_index("main_ocid")
    assert bool(result.loc["t1", "multi_award_lot"]) and not bool(result.loc["t2", "multi_award_lot"])
