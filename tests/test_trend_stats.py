"""Tests of src/trend_stats.py (buyer timeline, seasonality, estimated vs contract value)."""
import math

import pandas as pd
import pytest

import trend_stats as ts


def tenders(rows):
    columns = ["source_year", "record_date", "cpv_division", "procurement_method", "contract_value_eur",
               "estimated_value_eur", "bids_status"]
    return pd.DataFrame(rows, columns=columns)


def test_year_summary_counts_value_and_bids_and_hides_shares_for_small_years():
    rows = [(2023, "2023-01-05", "33", "open", 100.0, None, "all_lots")] * 40
    rows += [(2022, "2022-02-05", "33", "open", None, None, "no_electronic_data")] * 5
    summary = ts.year_summary(tenders(rows), [2021, 2022, 2023])
    by_year = summary.set_index("year")
    assert by_year.loc[2021, "n_tenders"] == 0 and math.isnan(by_year.loc[2021, "known_value_eur"])
    assert by_year.loc[2022, "n_tenders"] == 5 and math.isnan(by_year.loc[2022, "pct_value"])   # n < 30: no share
    assert by_year.loc[2022, "n_value"] == 0 and math.isnan(by_year.loc[2022, "known_value_eur"])  # no 0 shown as a value
    assert by_year.loc[2023, "known_value_eur"] == 4000.0 and by_year.loc[2023, "pct_value"] == 100.0
    assert by_year.loc[2023, "pct_bid_data"] == 100.0


def test_composition_has_every_year_and_group_and_shares_only_for_big_years():
    rows = [(2022, "2022-01-01", "33", "open", 1.0, None, "x")] * 30 + [(2022, "2022-01-01", "45", "direct", 1.0, None, "x")] * 10
    rows += [(2023, "2023-01-01", "33", "open", 1.0, None, "x")] * 5
    table = ts.composition_by_year(tenders(rows), "cpv_division", [2022, 2023])
    assert len(table) == 4                                   # 2 years x 2 groups, also the zero cells
    cell = table.set_index(["year", "group"])
    assert cell.loc[(2022, "33"), "pct"] == 75.0
    assert cell.loc[(2023, "45"), "n"] == 0
    assert math.isnan(cell.loc[(2023, "33"), "pct"])         # 2023 has 5 tenders only: no share


def test_composition_top_collects_the_rest_in_other():
    rows = [(2022, "2022-01-01", d, "open", 1.0, None, "x") for d in ["1"] * 5 + ["2"] * 4 + ["3"] * 2 + ["4"]]
    table = ts.composition_by_year(tenders(rows), "cpv_division", [2022], top=2)
    assert set(table["group"]) == {"1", "2", ts.OTHER}
    assert table.set_index("group").loc[ts.OTHER, "n"] == 3


def test_value_share_adds_up_to_100_and_puts_other_last():
    rows = [(2022, "2022-01-01", "1", "open", 600.0, None, "x"), (2022, "2022-01-01", "2", "open", 300.0, None, "x"),
            (2022, "2022-01-01", "3", "open", 100.0, None, "x"), (2022, "2022-01-01", "4", "open", None, None, "x")]
    table = ts.value_share_by_group(tenders(rows), "cpv_division", top=2)
    assert list(table["group"]) == ["1", "2", ts.OTHER]
    assert table["pct"].sum() == pytest.approx(100.0)
    assert table["n_value"].sum() == 3                       # the tender without a value is not counted


def test_monthly_table_uses_record_date_and_suppresses_shares_of_small_years():
    rows = [(2023, "2023-03-10", "1", "open", None, None, "x")] * 20 + [(2023, "2023-04-10", "1", "open", None, None, "x")] * 20
    rows += [(2022, "2022-03-10", "1", "open", None, None, "x")] * 4
    table = ts.monthly_table(tenders(rows), [2022, 2023]).set_index(["year", "month"])
    assert len(table) == 24
    assert table.loc[(2023, 3), "n"] == 20 and table.loc[(2023, 3), "pct"] == 50.0
    assert table.loc[(2023, 5), "n"] == 0
    assert table.loc[(2022, 3), "n"] == 4 and math.isnan(table.loc[(2022, 3), "pct"])


def test_estimate_pairs_need_both_values_above_zero_and_compute_the_difference():
    rows = [(2023, "2023-01-01", "1", "open", 110.0, 100.0, "x"), (2023, "2023-01-01", "1", "open", 50.0, 100.0, "x"),
            (2023, "2023-01-01", "1", "open", 10.0, 0.0, "x"), (2023, "2023-01-01", "1", "open", None, 10.0, "x"),
            (2023, "2023-01-01", "1", "open", 10.0, None, "x")]
    pairs = ts.estimate_pairs(tenders(rows))
    assert sorted(pairs["pct_diff"]) == [-50.0, 10.0]


def test_difference_summary_suppresses_small_groups():
    rows = [(2023, "2023-01-01", "A", "open", 100.0 + i, 100.0, "x") for i in range(30)]
    rows += [(2023, "2023-01-01", "B", "open", 120.0, 100.0, "x")] * 5
    summary = ts.difference_summary(ts.estimate_pairs(tenders(rows)), "cpv_division").set_index("group")
    assert summary.loc["A", "n_pairs"] == 30 and not math.isnan(summary.loc["A", "median"])
    assert summary.loc["B", "n_pairs"] == 5 and math.isnan(summary.loc["B", "median"])


def test_difference_bands_count_every_pair_once():
    rows = [(2023, "2023-01-01", "1", "open", c, 100.0, "x") for c in (30.0, 90.0, 100.0, 103.0, 150.0, 400.0)]
    bands = ts.difference_bands(ts.estimate_pairs(tenders(rows)))
    assert bands["n"].sum() == 6 and bands["pct"].sum() == pytest.approx(100.0, abs=0.3)
    equal_band = bands[(bands["low"] == -1) & (bands["high"] == 1)]
    assert int(equal_band["n"].iloc[0]) == 1                 # only 100 vs 100 is within +-1 %


def test_value_grid_drops_small_cells_and_keeps_totals_otherwise():
    rows = [(2023, "2023-01-01", "1", "open", 1000.0, 1000.0, "x")] * 5 + [(2023, "2023-01-01", "1", "open", 5e6, 1e3, "x")]
    pairs = ts.estimate_pairs(tenders(rows))
    assert ts.value_grid(pairs)["n"].sum() == 6
    hidden = ts.value_grid(pairs, hide_below=3)
    assert hidden["n"].sum() == 5 and len(hidden) == 1       # the single tender is not shown as a cell


def test_2023_numbers_match_the_existing_pages():
    """The numbers of the new pages for 2023 agree with the Overview and the earlier pages (skipped without the public DB)."""
    import sqlite3
    from analysis import PUBLIC_DB_PATH
    if not PUBLIC_DB_PATH.exists():
        pytest.skip("public database not built")
    connection = sqlite3.connect(f"file:{PUBLIC_DB_PATH.as_posix()}?mode=ro", uri=True)
    frame = pd.read_sql_query("SELECT source_year, record_date, cpv_division, procurement_method, main_category, "
                              "contract_value_eur, estimated_value_eur, bids_status FROM tenders", connection)
    connection.close()
    year = frame[frame["source_year"] == 2023]
    assert len(year) == 4854                                              # Overview: tenders 2023
    monthly = ts.monthly_table(year, [2023])
    assert monthly["n"].sum() == 4854                                     # every tender has a record month
    summary = ts.year_summary(year, [2023]).iloc[0]
    assert summary["n_value"] == 3479 and summary["n_bid_data"] == 1967   # coverage page
    assert len(ts.estimate_pairs(year)) == 959                            # both values known
    composition = ts.composition_by_year(year, "procurement_method", [2023])
    assert composition["n"].sum() == 4854


# ---------------------------------------------------------------------- buyer portfolio


def division_rows(division, n, n_with_value, year=2022, value=100.0):
    """n tenders of one division, the first n_with_value of them with a contract value."""
    return [(year, f"{year}-01-01", division, "open", value if i < n_with_value else None, None, "x") for i in range(n)]


def test_portfolio_merges_small_divisions_into_other_and_counts_add_up():
    rows = division_rows("33", 12, 12) + division_rows("45", 10, 10) + division_rows("71", 3, 3) + division_rows("72", 2, 2)
    table = ts.portfolio_by_division(tenders(rows), [2022])
    assert list(table["group"]) == ["33", "45", ts.OTHER]
    assert table["n_tenders"].sum() == 27
    assert table.set_index("group").loc[ts.OTHER, "n_tenders"] == 5
    assert table["pct_tenders"].sum() == pytest.approx(100.0, abs=0.2)     # each share is rounded to 1 decimal


def test_portfolio_value_shares_use_the_whole_known_value_and_add_up_to_100_when_nothing_is_hidden():
    rows = division_rows("33", 12, 12, value=300.0) + division_rows("45", 10, 10, value=100.0)
    table = ts.portfolio_by_division(tenders(rows), [2022], sort_by="value_eur").set_index("group")
    assert table.loc["33", "value_eur"] == 3600.0 and table.loc["45", "value_eur"] == 1000.0
    assert table["pct_of_known_value"].sum() == pytest.approx(100.0, abs=0.2)
    assert table.loc["33", "pct_with_value"] == 100.0                      # coverage inside the division


def test_portfolio_hides_value_when_fewer_than_10_tenders_have_one_but_keeps_the_counts():
    rows = division_rows("33", 12, 4) + division_rows("45", 10, 10)
    table = ts.portfolio_by_division(tenders(rows), [2022]).set_index("group")
    assert table.loc["33", "n_tenders"] == 12 and table.loc["33", "n_value"] == 4
    assert table.loc["33", "pct_with_value"] == pytest.approx(33.3)
    assert math.isnan(table.loc["33", "value_eur"]) and math.isnan(table.loc["33", "pct_of_known_value"])
    assert table.loc["45", "pct_of_known_value"] < 100.0                   # the whole known value includes the hidden 4 values


def test_portfolio_without_any_value_is_empty_not_zero():
    table = ts.portfolio_by_division(tenders(division_rows("33", 15, 0)), [2022])
    assert table.loc[0, "n_value"] == 0 and math.isnan(table.loc[0, "value_eur"])
    assert math.isnan(ts.portfolio_totals(tenders(division_rows("33", 15, 0)), [2022])["value_eur"])


def test_portfolio_uses_only_the_given_years():
    rows = division_rows("33", 10, 10, year=2023) + division_rows("33", 40, 40, year=2024)
    table = ts.portfolio_by_division(tenders(rows), [2020, 2021, 2022, 2023])
    assert table.loc[0, "n_tenders"] == 10
    assert ts.portfolio_totals(tenders(rows), [2020, 2021, 2022, 2023])["n_tenders"] == 10


def test_portfolio_sorts_by_count_or_by_value_and_puts_other_last():
    rows = division_rows("33", 20, 20, value=10.0) + division_rows("45", 12, 12, value=500.0) + division_rows("71", 3, 3)
    by_count = ts.portfolio_by_division(tenders(rows), [2022])
    by_value = ts.portfolio_by_division(tenders(rows), [2022], sort_by="value_eur")
    assert list(by_count["group"]) == ["33", "45", ts.OTHER]
    assert list(by_value["group"]) == ["45", "33", ts.OTHER]


def test_portfolio_keeps_a_missing_division_as_its_own_group():
    rows = division_rows(None, 11, 11) + division_rows("33", 10, 10)
    assert "missing" in set(ts.portfolio_by_division(tenders(rows), [2022])["group"])


def test_portfolio_of_no_tenders_is_an_empty_table():
    assert ts.portfolio_by_division(tenders(division_rows("33", 12, 12, year=2024)), [2020, 2021]).empty


def names(rows):
    return pd.DataFrame(rows, columns=["source_year", "buyer_name"])


def test_names_changed_across_years_finds_one_id_with_two_organisations():
    result = ts.names_changed_across_years(
        names([(2020, "Organisation A"), (2021, "Organisation B"), (2022, "Organisation A"), (2023, "Organisation A")]),
        [2020, 2021, 2022, 2023])
    assert list(result["source_year"]) == [2020, 2021, 2022, 2023] and result.loc[1, "buyer_name"] == "Organisation B"


def test_names_changed_across_years_ignores_spaces_and_capitals_and_years_outside_the_period():
    same = names([(2020, "Organisation A"), (2021, " organisation   a "), (2024, "Other name")])
    assert ts.names_changed_across_years(same, [2020, 2021, 2022, 2023]).empty
    assert not ts.names_changed_across_years(same, [2020, 2021, 2024]).empty


# ---------------------------------------------------------------------- the CPV table at the top of the buyer page


def small_buyer_like_the_state_security_department():
    """4 tenders in 4 different divisions, each with a contract value (the shape of the real case in the public database)."""
    rows = [(2023, "2023-03-01", division, "open", value, None, "x")
            for division, value in [("34", 193872.0), ("48", 570560.0), ("50", 86136.0), ("63", 1800000.0)]]
    return tenders(rows)


def test_public_cpv_table_never_shows_the_value_of_a_single_tender():
    table = ts.buyer_cpv_table(small_buyer_like_the_state_security_department(), [2023], public=True)
    assert table["value_eur"].isna().all()                                   # every value comes from fewer than 10 tenders
    assert set(table["group"]) == {ts.OTHER} and table.loc[0, "n_tenders"] == 4   # the divisions are merged, counts stay


def test_public_cpv_table_hides_a_value_built_from_fewer_than_10_valued_tenders_and_keeps_big_ones():
    rows = division_rows("33", 20, 12, value=10.0) + division_rows("45", 15, 3, value=5.0)
    table = ts.buyer_cpv_table(tenders(rows), [2022], public=True).set_index("group")
    assert table.loc["33", "value_eur"] == 120.0                              # 12 valued tenders: shown
    assert math.isnan(table.loc["45", "value_eur"]) and table.loc["45", "n_value"] == 3   # 3 valued tenders: hidden, n stays


def test_local_cpv_table_keeps_every_division_and_value():
    table = ts.buyer_cpv_table(small_buyer_like_the_state_security_department(), [2023], public=False)
    assert sorted(table["group"]) == ["34", "48", "50", "63"]
    assert table.set_index("group").loc["63", "value_eur"] == 1800000.0
