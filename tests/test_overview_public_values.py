"""Public mode, overview page: the buyer search, the top-10 buyers table and the division value bars follow the same
small-number rules as the rest of the app (count < 3 -> "<3"; a value only from VALUE_MIN_TENDERS valued tenders).

Local mode must stay unchanged. The page checks use the real public database / a small made-up frame.
"""
import math
import re
from pathlib import Path

import pandas as pd
import pytest

import public_view as pv
import trend_stats

ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DB = ROOT / "data" / "public" / "public_money_public.db"
FULL_DB = ROOT / "data" / "processed" / "public_money.db"
NAME = "Lietuvos Respublikos valstybės saugumo departamentas"


def run_script(monkeypatch, public: bool, body: str, selectbox_label: str | None = None):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("PUBLIC_MODE", "1" if public else "0")
    script = f'''
import sys, os
sys.path.insert(0, r"{ROOT / "src"}")
os.chdir(r"{ROOT}")
src = open(r"{ROOT / "src" / "app.py"}", encoding="utf-8").read().rsplit("\\nmain()", 1)[0]
exec(compile(src, "app.py", "exec"), globals())
{body}
'''
    at = AppTest.from_string(script, default_timeout=180)
    at.session_state["year"] = 2023
    at.run()
    assert not at.exception
    if selectbox_label:
        at.selectbox[0].select(selectbox_label).run()
        assert not at.exception
    return at


# ---------------------------------------------------------------- (1) the buyer search of the overview

def test_search_numbers_hide_value_and_small_counts_in_public_mode():
    shown = pv.search_result_numbers(4, 4, 2650567.0, public=True)
    assert shown["n"] == 4 and shown["n_value"] == 4 and math.isnan(shown["value"])      # 4 valued tenders < 10
    tiny = pv.search_result_numbers(2, 1, 500.0, public=True)
    assert tiny["n"] == "<3" and tiny["n_value"] == "<3" and math.isnan(tiny["value"])
    assert pv.search_result_numbers(40, 10, 1234.0, public=True)["value"] == 1234.0       # exactly 10: shown
    assert pv.search_result_numbers(2, 1, 500.0, public=False) == {"n": 2, "n_value": 1, "value": 500.0}


@pytest.mark.skipif(not PUBLIC_DB.exists(), reason="public database not present")
def test_overview_search_of_the_state_security_department_shows_no_value_in_public_mode(monkeypatch):
    at = run_script(monkeypatch, True, "show_hero(load_tenders(2023))", NAME)
    text = " ".join(i.value for i in at.info)
    assert NAME in text and "2,7" not in text and "mln" not in text and "mažiau nei 10" in text


@pytest.mark.skipif(not FULL_DB.exists(), reason="full database not present")
def test_overview_search_in_local_mode_still_shows_the_value(monkeypatch):
    at = run_script(monkeypatch, False, "show_hero(load_tenders(2023))", NAME)
    assert "2,7 mln" in " ".join(i.value for i in at.info)


# ---------------------------------------------------------------- (2) the top-10 buyers table

def made_up_tenders():
    """Three buyers: a big one (20 valued), a small one (4 valued of 5) and a tiny one (2 tenders, 1 valued)."""
    rows = []
    for buyer, n, n_value, each in [("b1", 20, 20, 1000.0), ("b2", 5, 4, 50000.0), ("b3", 2, 1, 700.0)]:
        for i in range(n):
            rows.append({"main_ocid": f"{buyer}-{i}", "buyer_id": buyer, "buyer_name": f"Buyer {buyer}",
                         "contract_value_eur": each if i < n_value else None})
    frame = pd.DataFrame(rows)
    frame["has_value"] = frame["contract_value_eur"].notna()
    return frame


def test_top_buyers_hide_values_and_shares_of_thin_buyers_in_public_mode():
    top = trend_stats.top_buyers(made_up_tenders(), public=True).set_index("buyer_id")
    assert top.loc["b1", "value_eur"] == 20000.0 and top.loc["b1", "pct_with_value"] == 100.0
    assert math.isnan(top.loc["b2", "value_eur"]) and top.loc["b2", "pct_with_value"] == 80.0   # 4 valued: share shown
    assert math.isnan(top.loc["b3", "value_eur"]) and math.isnan(top.loc["b3", "pct_with_value"])  # 1 valued: both hidden


def test_top_buyers_in_local_mode_show_everything_and_keep_the_order():
    top = trend_stats.top_buyers(made_up_tenders(), public=False)
    assert list(top["buyer_id"]) == ["b1", "b2", "b3"]                  # by number of tenders
    assert list(top["value_eur"]) == [20000.0, 200000.0, 700.0]
    assert list(top["pct_with_value"]) == [100.0, 80.0, 50.0]


@pytest.mark.skipif(not PUBLIC_DB.exists(), reason="public database not present")
def test_buyers_table_page_hides_the_value_of_a_thin_buyer(monkeypatch):
    body = "\n".join([
        "import pandas as pd",
        "nan = float(\"nan\")",
        "tenders = pd.DataFrame(" + repr(made_up_tenders().to_dict("list")) + ")",
        "show_buyers_table(tenders)"])
    cells = lambda public: re.findall(r"<td[^>]*>(.*?)</td>", " ".join(m.value for m in run_script(monkeypatch, public, body).markdown))
    public, local = cells(True), cells(False)
    assert "200\u00a0000 €" not in public and "&lt;3" in public       # b2's 200 000 EUR hidden; b3 (2 tenders) is "<3"
    assert "200\u00a0000 €" in local and "&lt;3" not in local


# ---------------------------------------------------------------- (3) the largest-value divisions

def divisions_frame():
    """Division 33: 12 valued tenders (big value), 45: 4 valued (second biggest value), 30: 15 valued, 15: 11 valued."""
    rows = []
    for division, n, each in [("33", 12, 1_000_000.0), ("45", 4, 2_000_000.0), ("30", 15, 100_000.0), ("15", 11, 10_000.0)]:
        rows += [{"cpv_division": division, "contract_value_eur": each} for _ in range(n)]
    return pd.DataFrame(rows)


def test_division_values_public_merge_thin_divisions_into_other_and_keep_the_full_denominator():
    table = trend_stats.division_value_rows(divisions_frame(), top_n=2, public=True).set_index("group")
    assert list(table.index) == ["33", "30", trend_stats.OTHER]         # 45 has 4 valued tenders: not its own bar
    total = 12_000_000 + 8_000_000 + 1_500_000 + 110_000
    assert table.loc["33", "share"] == pytest.approx(100 * 12_000_000 / total)
    assert table.loc[trend_stats.OTHER, "n_groups"] == 2 and table.loc[trend_stats.OTHER, "n_value"] == 15
    assert table.loc[trend_stats.OTHER, "value"] == 8_110_000


def test_division_values_in_local_mode_keep_the_old_ranking():
    table = trend_stats.division_value_rows(divisions_frame(), top_n=2, public=False).set_index("group")
    assert list(table.index) == ["33", "45", trend_stats.OTHER]
    assert table["share"].sum() == pytest.approx(100.0)


def test_an_other_row_made_of_fewer_than_10_valued_tenders_is_hidden():
    frame = pd.DataFrame([{"cpv_division": "33", "contract_value_eur": 1.0}] * 12 +
                         [{"cpv_division": "45", "contract_value_eur": 5.0}] * 4)
    table = trend_stats.division_value_rows(frame, top_n=3, public=True).set_index("group")
    assert math.isnan(table.loc[trend_stats.OTHER, "value"]) and math.isnan(table.loc[trend_stats.OTHER, "share"])
