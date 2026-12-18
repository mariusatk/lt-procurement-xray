"""The buyer portfolio must work with what the PUBLIC database holds, and its texts must exist (no Streamlit needed)."""
import pandas as pd

import build_public_db as bp
import trend_stats as ts
import ui_texts

PORTFOLIO_TENDER_COLUMNS = {"buyer_id", "source_year", "cpv_division", "contract_value_eur", "bids_status"}
PORTFOLIO_TEXT_KEYS = ["bh.value_chart_title", "bh.value_chart_subtitle", "bh.value_chart_note", "bh.value_coverage", "bh.value_of",
                       "pf.title", "pf.period", "pf.totals", "pf.tab_count", "pf.tab_value", "pf.col_n", "pf.col_value_n",
                       "pf.col_value", "pf.col_share", "pf.col_name", "pf.denominator_note", "pf.small_note", "pf.too_small",
                       "pf.names_changed"]


def test_the_public_database_already_holds_every_column_the_portfolio_needs():
    assert PORTFOLIO_TENDER_COLUMNS <= set(bp.ALLOWED_COLUMNS["tenders"])
    assert {"buyer_id", "source_year", "buyer_name"} <= set(bp.ALLOWED_COLUMNS["buyer_names_by_year"])


def test_portfolio_runs_on_a_frame_made_only_of_public_columns():
    columns = [c for c in bp.ALLOWED_COLUMNS["tenders"] if c in PORTFOLIO_TENDER_COLUMNS]
    frame = pd.DataFrame([("b1", 2022, "33", 100.0, "all_lots")] * 12, columns=["buyer_id", "source_year", "cpv_division",
                                                                                "contract_value_eur", "bids_status"])[columns]
    table = ts.portfolio_by_division(frame, [2022])
    assert table.loc[0, "n_tenders"] == 12 and table.loc[0, "value_eur"] == 1200.0


def test_every_portfolio_text_exists_and_fills_in_its_placeholders():
    for key in PORTFOLIO_TEXT_KEYS:
        assert ui_texts.has_text(key), key
        assert len(ui_texts.t(key, n=3, flagged="2024", first=2020, last=2023, min_n=10, items="x", value="1", n_value=2)) > 1


def test_the_denominator_sentence_says_that_shares_may_sum_to_less_than_100_percent():
    sentence = ui_texts.t("pf.denominator_note")
    assert "vardikl" in sentence and "100 %" in sentence
