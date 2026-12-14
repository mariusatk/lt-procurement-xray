"""Robust z-score, the group rule (n >= 30, MAD > 0), the 3.5 threshold and the low-coverage year flag."""
import sqlite3

import numpy as np
import pandas as pd

import anomalies
import build_database

KEYS = anomalies.GROUP_KEYS


def make_frame(values, category="goods", method="open", division="33", start=0):
    """Made-up tenders of ONE group with the given contract values."""
    frame = pd.DataFrame({
        "main_ocid": [f"t{start + i}" for i in range(len(values))],
        "cpv_code": [division + "000000"] * len(values), "cpv_division": division,
        "main_category": category, "procurement_method": method,
        "contract_value_eur": [float(v) for v in values]})
    return anomalies.add_group_columns(frame)


def spread_values(n=40):
    """n values 1,000 ... about 1,000 * 10^0.39: a normal-looking spread, the MAD is above 0."""
    return list(np.round(1000 * 10 ** np.linspace(0, 0.4, n), 2))


def test_constants():
    assert anomalies.Z_THRESHOLD == 3.5
    assert anomalies.MAD_TO_SIGMA == 0.6745


def test_method_class_merges_open_and_selective_and_keeps_direct():
    frame = pd.concat([make_frame([1], method="open"), make_frame([1], method="selective"),
                       make_frame([1], method="direct"), make_frame([1], method="other")])
    assert frame["method_class"].tolist()[:3] == ["competitive", "competitive", "direct"]
    assert pd.isna(frame["method_class"].iloc[3])          # unknown method stays empty


def test_group_median_and_mad_are_computed_on_log10():
    frame = make_frame([10, 100, 1000, 10_000, 100_000])    # logs 1..5, median 3, distances 2,1,0,1,2 -> MAD 1
    stats, _ = anomalies.fit_groups(frame, KEYS, min_n=5)
    row = stats.iloc[0]
    assert row["median_log10"] == 3.0 and row["mad_log10"] == 1.0
    assert row["median_eur"] == 1000.0
    assert np.isclose(row["robust_sigma_log10"], 1 / 0.6745)


def test_group_is_usable_only_from_30_tenders():
    small, _ = anomalies.fit_groups(make_frame(spread_values(29)), KEYS)
    exact, _ = anomalies.fit_groups(make_frame(spread_values(30)), KEYS)
    assert not small.iloc[0]["usable"]
    assert exact.iloc[0]["usable"]


def test_group_with_mad_zero_is_not_usable():
    stats, _ = anomalies.fit_groups(make_frame([500.0] * 40), KEYS)
    assert stats.iloc[0]["mad_log10"] == 0 and not stats.iloc[0]["usable"]


def test_z_score_formula():
    frame = make_frame([10, 100, 1000, 10_000, 100_000])
    stats, values = anomalies.fit_groups(frame, KEYS, min_n=5)
    scores = anomalies.score_tenders(frame, stats, values, KEYS)
    # z = 0.6745 * (log10 v - median) / MAD  ->  for 100: 0.6745 * (2 - 3) / 1
    assert np.isclose(scores["z_score"].iloc[1], -0.6745, atol=1e-3)
    assert scores["z_score"].iloc[2] == 0
    assert scores["fold_vs_group_median"].iloc[4] == 100.0      # 100,000 / 1,000


def test_threshold_is_strictly_above_3_5():
    base = make_frame(spread_values(40))
    stats, values = anomalies.fit_groups(base, KEYS)
    stats = anomalies.add_thresholds(stats)
    high_edge = stats.iloc[0]["high_threshold_eur"]
    low_edge = stats.iloc[0]["low_threshold_eur"]
    probe = pd.concat([make_frame([high_edge * 1.05], start=100), make_frame([high_edge * 0.95], start=101),
                       make_frame([low_edge * 0.95], start=102), make_frame([low_edge * 1.05], start=103)],
                      ignore_index=True)
    scores = anomalies.score_tenders(probe, stats, values, KEYS)
    assert scores["status"].tolist() == ["unusually_high", "within_usual_range",
                                         "unusually_low", "within_usual_range"]
    assert (scores["z_score"].iloc[0] > 3.5) and (scores["z_score"].iloc[1] < 3.5)


def test_thresholds_are_symmetric_around_the_median_in_log_space():
    stats = anomalies.add_thresholds(anomalies.fit_groups(make_frame(spread_values(40)), KEYS)[0])
    row = stats.iloc[0]
    assert np.isclose(np.log10(row["high_threshold_eur"]) - row["median_log10"],
                      row["median_log10"] - np.log10(row["low_threshold_eur"]))


def test_not_scored_reasons():
    base = make_frame(spread_values(40))
    stats, values = anomalies.fit_groups(base, KEYS)
    probe = pd.concat([
        make_frame([2000.0], start=200),                                  # fine
        make_frame([np.nan], start=201),                                  # no value
        make_frame([2000.0], category=None, start=202),                   # no category
        make_frame([2000.0], method=None, start=203),                     # no method
        make_frame([2000.0], division="45", start=204),                   # a group that does not exist (small)
    ], ignore_index=True)
    scores = anomalies.score_tenders(probe, stats, values, KEYS)
    assert scores["not_scored_reason"].tolist() == ["", "no_value", "missing_category", "missing_method", "small_group"]
    assert scores["status"].tolist()[0] != "not_scored"
    assert set(scores["status"].iloc[1:]) == {"not_scored"}
    assert scores["z_score"].iloc[1:].isna().all()                        # never a fake 0


def test_percentile_uses_mid_rank_for_ties():
    frame = make_frame(spread_values(40))
    stats, values = anomalies.fit_groups(frame, KEYS)
    scores = anomalies.score_tenders(frame, stats, values, KEYS)
    assert scores["percentile_in_group"].iloc[0] == 1.2      # lowest of 40: 100 * 0.5 / 40, rounded to 1 decimal
    assert scores["percentile_in_group"].iloc[-1] == 98.8


# ---- year / low-coverage flag
def test_only_2024_is_flagged_as_low_coverage():
    assert build_database.LOW_COVERAGE_YEARS == {2024}
    assert [int(year in build_database.LOW_COVERAGE_YEARS) for year in (2020, 2021, 2022, 2023, 2024)] == [0, 0, 0, 0, 1]


def test_anomaly_loader_leaves_out_flagged_years():
    connection = sqlite3.connect(":memory:")
    connection.execute("""CREATE TABLE tenders (main_ocid TEXT, source_year INT, low_coverage_year INT, cpv_code TEXT,
        cpv_division TEXT, main_category TEXT, procurement_method TEXT, contract_value_eur REAL,
        estimated_value_eur REAL, n_lots INT, multi_award_lot INT, value_status TEXT, cpv_mixed INT)""")
    connection.executemany("INSERT INTO tenders VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", [
        (f"t{year}", year, int(year == 2024), "33100000", "33", "goods", "open", 1000.0, None, 1, 0, "ok", 0)
        for year in (2020, 2023, 2024)])
    loaded = anomalies.load_tenders(connection)
    assert sorted(loaded["source_year"]) == [2020, 2023]
