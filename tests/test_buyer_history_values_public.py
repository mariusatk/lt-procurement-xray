"""Public mode, buyer page: the known value per year follows the 10-valued-tenders rule everywhere (table, chart, CSV).

The real case: "Lietuvos Respublikos valstybes saugumo departamentas" has 4 valued tenders in 2023 (2 650 567 EUR) and
in 2020 (434 298 EUR). Those sums must not be shown in the public version. Local mode must stay unchanged.
"""
import math
import os
import sys
from pathlib import Path

import pandas as pd
import pytest

import public_view as pv
import trend_stats

ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DB = ROOT / "data" / "public" / "public_money_public.db"
STATE_SECURITY = "e51ee39f-da46-4a18-af69-fa43f745285a"


def tenders(year, n, n_value, value_each):
    """n tenders of one year; the first n_value have a contract value."""
    return pd.DataFrame({"source_year": year, "bids_status": "no_electronic_data",
                         "contract_value_eur": [value_each] * n_value + [None] * (n - n_value)})


def test_year_values_from_fewer_than_10_valued_tenders_are_emptied_in_public_mode():
    frame = pd.concat([tenders(2020, 6, 4, 108574.5), tenders(2023, 4, 4, 662641.75), tenders(2022, 30, 12, 1000.0)])
    summary = trend_stats.year_summary(frame, [2020, 2022, 2023])
    shown = pv.mask_year_values(summary, public=True).set_index("year")
    assert math.isnan(shown.loc[2020, "known_value_eur"]) and math.isnan(shown.loc[2023, "known_value_eur"])
    assert shown.loc[2022, "known_value_eur"] == 12000.0           # 12 valued tenders: shown
    assert shown.loc[2023, "n_value"] == 4                          # the counts stay (4 >= 3)


def test_the_limit_is_exactly_10_valued_tenders():
    summary = trend_stats.year_summary(pd.concat([tenders(2021, 20, 9, 1.0), tenders(2022, 20, 10, 1.0)]), [2021, 2022])
    shown = pv.mask_year_values(summary, public=True).set_index("year")
    assert math.isnan(shown.loc[2021, "known_value_eur"]) and shown.loc[2022, "known_value_eur"] == 10.0


def test_local_mode_keeps_every_year_value_and_the_input_is_not_changed():
    summary = trend_stats.year_summary(tenders(2023, 4, 4, 100.0), [2023])
    before = summary.copy()
    assert pv.mask_year_values(summary, public=False).loc[0, "known_value_eur"] == 400.0
    pv.mask_year_values(summary, public=True)
    pd.testing.assert_frame_equal(summary, before)                  # a copy is returned, the original stays


# ---------------------------------------------------------------- the real page, public database

needs_db = pytest.mark.skipif(not PUBLIC_DB.exists(), reason="public database not present")


def run_buyer_page(monkeypatch, public: bool, year: int, label: str):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("PUBLIC_MODE", "1" if public else "0")
    if not public and not (ROOT / "data" / "processed" / "public_money.db").exists():
        pytest.skip("full database not present")
    script = f'''
import sys, os
sys.path.insert(0, r"{ROOT / "src"}")
os.chdir(r"{ROOT}")
src = open(r"{ROOT / "src" / "app.py"}", encoding="utf-8").read().rsplit("\\nmain()", 1)[0]
exec(compile(src, "app.py", "exec"), globals())
page_buyer(load_tenders({year}))
'''
    at = AppTest.from_string(script, default_timeout=180)
    at.session_state["year"] = year
    at.session_state["buyer_choice"] = label
    at.run()
    assert not at.exception
    return at


NAME = "Lietuvos Respublikos valstybės saugumo departamentas"


@needs_db
def test_state_security_department_page_shows_no_year_value_in_public_mode(monkeypatch):
    at = run_buyer_page(monkeypatch, True, 2023, NAME)
    by_year = [df.value for df in at.dataframe if "Žinoma sutarčių vertė, EUR" in df.value.columns]
    assert by_year, "the per-year table is missing"
    assert set(by_year[0]["Žinoma sutarčių vertė, EUR"]) == {"–"}      # 2020..2024 all have < 10 valued tenders
    page_text = " ".join(m.value for m in at.markdown)
    assert "2 650" not in page_text and "434" not in page_text           # the sums (in EUR or thousand EUR) are nowhere


@needs_db
def test_state_security_department_value_chart_bars_are_empty_in_public_mode(monkeypatch):
    at = run_buyer_page(monkeypatch, True, 2023, NAME)
    charts = [m.value for m in at.markdown if "Žinoma sutarčių vertė pagal metus" in m.value]
    assert charts and "2 650" not in charts[0] and "2650" not in charts[0] and "434" not in charts[0]


@needs_db
def test_state_security_department_page_in_local_mode_still_shows_the_values(monkeypatch):
    at = run_buyer_page(monkeypatch, False, 2023, NAME)
    by_year = [df.value for df in at.dataframe if "Žinoma sutarčių vertė, EUR" in df.value.columns]
    assert any(cell != "–" for cell in by_year[0]["Žinoma sutarčių vertė, EUR"])
