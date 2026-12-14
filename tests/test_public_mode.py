"""Tests for the public / local switch of the anomalies page (PUBLIC_MODE) and for its aggregate tables."""
from pathlib import Path

import pandas as pd
import pytest

import public_view as pv

APP_PATH = Path(__file__).resolve().parent.parent / "src" / "app.py"
DB_PATH = Path(__file__).resolve().parent.parent / "data" / "processed" / "public_money.db"
PUBLIC_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "public" / "public_money_public.db"


# ---------------------------------------------------------------- the switch


@pytest.mark.parametrize("value, expected", [
    (None, True), ("", True), ("1", True), ("true", True), ("yes", True), ("anything", True),
    ("0", False), ("false", False), (" FALSE ", False), ("no", False), ("off", False)])
def test_switch_default_is_public(value, expected):
    environ = {} if value is None else {"PUBLIC_MODE": value}
    assert pv.is_public_mode(environ) is expected


# ---------------------------------------------------------------- the aggregates


def sample_frame() -> pd.DataFrame:
    rows = [  # source_year, status, audit_class, cpv_division, main_category, method_class
        (2022, "unusually_high", "no_issue_found", "33", "goods", "competitive"),
        (2022, "unusually_low", "units_candidate", "33", "goods", "competitive"),
        (2022, "within_usual_range", None, "33", "goods", "competitive"),
        (2023, "unusually_low", "units_candidate", "45", "works", "direct"),
        (2023, "within_usual_range", None, "45", "works", "direct"),
        (2023, "not_scored", None, "45", "works", "direct"),
    ]
    return pd.DataFrame(rows, columns=["source_year", "status", "audit_class", "cpv_division", "main_category", "method_class"])


def test_aggregates_count_correctly_and_have_no_id_column():
    data = sample_frame()
    flagged = data[data["status"].isin(["unusually_high", "unusually_low"])]
    groups = pd.DataFrame({"cpv_division": ["33", "45"], "main_category": ["goods", "works"],
                           "method_class": ["competitive", "direct"], "n_with_value": [100, 40]})
    year = pv.by_year(data)
    assert year[["source_year", "n_scored", "n_high", "n_low"]].values.tolist() == [[2022, 3, 1, 1], [2023, 2, 0, 1]]
    assert round(year.loc[0, "pct_flagged"], 1) == 66.7
    classes = pv.by_audit_class(flagged).set_index("audit_class")
    assert classes.loc["units_candidate", ["n_high", "n_low"]].tolist() == [0, 2]
    assert len(classes) == 5 and classes.loc["currency_or_field_issue"].sum() == 0
    group = pv.by_group(data, groups)
    assert group.loc[0, ["cpv_division", "n_with_value", "n_high", "n_low"]].tolist() == ["33", 100, 1, 1]
    method = pv.by_method(data).set_index("method_class")
    assert method.loc["direct", ["n_scored", "n_high", "n_low"]].tolist() == [2, 0, 1]
    for table in (year, classes.reset_index(), group, method.reset_index()):
        assert "main_ocid" not in table.columns and "tender_id" not in table.columns


# ---------------------------------------------------------------- small counts and group bounds (public mode)


def test_counts_below_three_are_masked_including_zero():
    table = pd.DataFrame({"n_scored": [3029, 120], "n_high": [2, 14], "n_low": [4, 0], "pct_flagged": [0.2, 11.7]})
    shown = pv.mask_small_counts(table, ["n_scored", "n_high", "n_low"], ["pct_flagged"])
    assert shown.loc[0].tolist() == ["3\u00a0029", "<3", "4", "–"] or shown.loc[0].tolist() == ["3 029", "<3", "4", "–"]
    assert shown.loc[1, ["n_high", "n_low"]].tolist() == ["14", "<3"]      # zero is below 3 too
    assert shown.loc[1, "pct_flagged"] == "–"                              # a share next to a hidden count is hidden
    assert table.loc[0, "n_high"] == 2                                     # the input is not changed


def test_exactly_three_is_shown_and_share_stays_when_nothing_is_hidden():
    table = pd.DataFrame({"n_scored": [500], "n_high": [3], "n_low": [4], "pct_flagged": [1.4]})
    shown = pv.mask_small_counts(table, ["n_scored", "n_high", "n_low"], ["pct_flagged"])
    assert shown.loc[0].tolist() == ["500", "3", "4", "1,40"]


def test_group_bounds_and_spread_are_dropped_but_median_and_size_stay():
    groups = pd.DataFrame({"cpv_division": ["33"], "main_category": ["goods"], "method_class": ["competitive"],
                           "n_with_value": [3718], "median_eur": [86278.05], "low_threshold_eur": [437.55],
                           "high_threshold_eur": [17012530.67], "robust_sigma_log10": [0.6557]})
    shown = pv.hide_group_bounds(groups)
    assert list(shown.columns) == ["cpv_division", "main_category", "method_class", "n_with_value", "median_eur"]
    assert len(groups.columns) == 8                                        # the input is not changed


# ---------------------------------------------------------------- the ids stay out of git


def test_files_with_tender_ids_are_ignored_and_not_tracked():
    import subprocess
    names = ["flagged_audit.csv", "manual_review_sample.csv", "manual_review_sheet.csv",
             "manual_review_sheet_original.csv", "manual_review_facts.csv"]
    root = Path(__file__).resolve().parent.parent
    ignore = (root / ".gitignore").read_text(encoding="utf-8")
    for name in names:
        assert f"docs/anomalies/{name}" in ignore
    try:
        tracked = subprocess.run(["git", "ls-files", "docs/anomalies"], cwd=root, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("git is not available")
    assert not any(name in tracked for name in names)


# ---------------------------------------------------------------- the page itself (AppTest, real database files)

needs_full_database = pytest.mark.skipif(not DB_PATH.exists(), reason="the full database is not built on this machine")
needs_public_database = pytest.mark.skipif(not PUBLIC_DB_PATH.exists(), reason="the public database is not built (src/build_public_db.py)")


def run_app_script(monkeypatch, public_mode, action="page"):
    """Run app.py's functions in AppTest WITHOUT its main() call (AppTest cannot switch pages).

    action "page": draw page_anomalies. action "guard": try load_anomalies() and print what happened.
    The test must run from the project folder (the harness reads src/app.py by that relative path).
    """
    from streamlit.testing.v1 import AppTest

    if public_mode is None:
        monkeypatch.delenv("PUBLIC_MODE", raising=False)
    else:
        monkeypatch.setenv("PUBLIC_MODE", public_mode)
    monkeypatch.setenv("HARNESS_ACTION", action)

    def harness():
        import os
        from pathlib import Path as P
        import streamlit as st
        source = P("src/app.py").read_text(encoding="utf-8").rsplit("\nmain()", 1)[0]
        namespace = {"__file__": str(P("src/app.py").resolve()), "__name__": "app_under_test"}
        exec(compile(source, "app.py", "exec"), namespace)
        st.session_state.setdefault("year", 2023)
        if os.environ["HARNESS_ACTION"] == "guard":
            try:
                namespace["load_anomalies"]()
                st.write("LOADED")
            except RuntimeError as error:
                st.write("BLOCKED " + str(error))
        else:
            namespace["page_anomalies"](namespace["load_tenders"](2023))

    at = AppTest.from_function(harness, default_timeout=120)
    at.run()
    return at


def page_text(at) -> str:
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption] + [i.value for i in at.info]
    parts += [str(df.value.to_csv()) for df in at.dataframe]
    return "\n".join(str(p) for p in parts)


@needs_public_database
@pytest.mark.parametrize("public_mode", [None, "1", "true"])
def test_public_mode_page_has_no_tender_level_content(monkeypatch, public_mode):
    at = run_app_script(monkeypatch, public_mode)
    assert not at.exception
    text = page_text(at)
    assert "ocds-70d2nz" not in text
    assert "Pirkimo ID" not in text
    assert not at.get("download_button")                       # no CSV download
    assert any("tik suvestinės" in i.value for i in at.info)   # the short Lithuanian note
    assert len(at.dataframe) >= 5                              # the aggregate tables + the group table are there
    frames = [df.value for df in at.dataframe]
    assert not any("Žemiau – neįprastai maža, EUR" in list(f.columns) or "Sklaida (log10)" in list(f.columns) for f in frames)
    assert any("Mediana, EUR" in list(f.columns) and "Su sutarties verte" in list(f.columns) for f in frames)  # median + size stay
    assert any((f == "<3").any().any() for f in frames)        # small counts are masked


@needs_full_database
@needs_public_database
def test_local_mode_page_shows_tender_rows_and_download(monkeypatch):
    at = run_app_script(monkeypatch, "0")
    assert not at.exception
    assert "ocds-70d2nz" in page_text(at)
    assert at.get("download_button")
    assert not any("tik suvestinės" in i.value for i in at.info)
    frames = [df.value for df in at.dataframe]
    assert any("Žemiau – neįprastai maža, EUR" in list(f.columns) for f in frames)   # the bounds are there locally
    assert not any((f == "<3").any().any() for f in frames)                           # exact counts locally


def test_the_row_loader_refuses_to_run_in_public_mode(monkeypatch):
    """The only code that reads anomaly rows (with ids) must stop in public mode; needs no database file."""
    public = run_app_script(monkeypatch, "1", action="guard")
    assert not public.exception
    assert public.markdown[0].value.startswith("BLOCKED")
