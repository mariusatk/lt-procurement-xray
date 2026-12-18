"""Streamlit app (Phase 4): browse the procurement data (one chosen year at a time) in a web page.

Run from the project folder:   streamlit run src/app.py

Reads:  PUBLIC MODE (default): data/public/public_money_public.db only (built by src/build_public_db.py, committed to git).
        LOCAL FULL MODE (PUBLIC_MODE=0): data/processed/public_money.db. Both are opened READ-ONLY through
        analysis.open_database; every tender query filters on source_year = the year chosen at the top.
Writes: nothing.

Pages (chosen in the sidebar):
  1. Overview        - key numbers, months, value by CPV division, single-bid dot plot, ten largest buyers by n
  2. Tender search   - filters + a table of tenders, with n and coverage of the selection
  3. Buyer profile   - counts, value and CPV mix of ONE buyer (no ranking of buyers by single-bid share)
  4. CPV division    - one row per 2-digit CPV division; competition indicators only where n >= 30
  5. Statistical anomalies (Statistiniai nuokrypiai) - unusual contract values, no buyer names or titles. Public mode
     (default; PUBLIC_MODE=0 switches it off): counts only, no tender id, no tender row, no CSV (see src/public_view.py)
  6. Methodology and 7. Data sources - docs/methodology_lt.md (Lithuanian) and docs/data_sources.md (English only), read-only

Look: follows docs/design/mockup_overview.html (src/style.css, src/widgets_html.py); numbers: src/formatting.py.

All visible texts live in src/ui_texts.py (Lithuanian today). This file contains no user-facing sentences.

Rules (same as in the Phase 3 report):
  - n (number of tenders) is shown next to every figure, together with the coverage of the data behind it.
  - Neutral wording only: statistics, no statements about reasons.
  - No supplier data and no free text (tender title / description) is loaded or shown (GDPR).
"""

import html
import math
import re
from datetime import date
from urllib.parse import urlencode
from pathlib import Path

import pandas as pd
import streamlit as st

# We reuse small helpers from the Phase 3 script instead of copying them (one definition = one place to fix).
# This import works because `streamlit run src/app.py` puts the folder of app.py on the import path.
from formatting import EMPTY_TEXT, NUMBER_COLUMNS, format_numbers, lt_number, pct_text, whole
from analysis import DB_PATH, MIN_GROUP_SIZE, MISSING_LABEL, PUBLIC_DB_PATH, open_database, safe_pct, wilson_interval
from anomalies import Z_THRESHOLD
import group_stats
import public_view
import trend_stats
import view_state
from ui_texts import has_text, t, value_label
import widgets_html as html_parts
from years import YEARS

# Streamlit needs this to be the FIRST Streamlit call in the script: tab title and page width.
# menu_items: the "About" text is ours (Lithuanian); the two other entries are switched off.
st.set_page_config(page_title=t("app.page_title"), layout="wide",
                   menu_items={"Get help": None, "Report a bug": None,
                              "About": t("app.about", first=YEARS[0], last=YEARS[-1])})

PROJECT_DIR = Path(__file__).resolve().parent.parent
STYLE_PATH = Path(__file__).with_name("style.css")
CPV_NAMES_PATH = PROJECT_DIR / "data" / "reference" / "cpv_divisions.csv"
SOURCE_URL = "https://data.open-contracting.org/en/publication/68"
LICENCE_URL = "https://creativecommons.org/licenses/by-nc-sa/4.0/"
CPV_PAGE_URL = "https://ted.europa.eu/en/simap/cpv"
DEFAULT_YEAR = 2023  # the year the selector starts on

BUYER_TOP_DIVISIONS = 6  # CPV divisions with their own row in a buyer's composition table
METHOD_CODES = ["open", "selective", "direct"]  # the procurement methods of the data, for filters
TOP_DIVISIONS_N = 6  # the six largest divisions get their own bar; the rest are one grey bar

# CSV downloads: "utf-8-sig" = UTF-8 with a small marker at the start. Excel needs that marker to show
# Lithuanian letters (ą, č, ę, ė, į, š, ų, ū, ž) correctly; other programs ignore it.
# The separator is ";" because Excel with Lithuanian settings expects ";" (a comma is its decimal sign).
CSV_ENCODING = "utf-8-sig"
CSV_SEPARATOR = ";"


# ------------------------------------------------------------------------------ loading data
# @st.cache_data: Streamlit re-runs this whole script after EVERY click. Without the cache the
# database would be read again each time. With it, the result is kept in memory and only
# re-computed when the function's arguments change (here there are none, so: once).


def open_app_database():
    """The database the app reads. Public mode: ONLY the small public file (data/public/). Local full mode: the full database."""
    return open_database(PUBLIC_DB_PATH if public_view.is_public_mode() else DB_PATH)


@st.cache_data(show_spinner=t("app.loading"))  # show_spinner = the text shown while loading (Lithuanian)
def load_tenders(year: int) -> pd.DataFrame:
    """One row per tender OF ONE YEAR with the columns the app needs. Title and description are NOT selected.

    The cache keeps one result per year: choosing another year computes (once) another result.
    """
    # "?" is a placeholder: the year is handed over separately (params=...), never pasted into the SQL text.
    # The buyer name comes from buyer_names_by_year: the name that THAT year's source file gave.
    sql = """
        SELECT t.main_ocid, t.source_year, t.low_coverage_year, t.record_date, t.buyer_id, b.buyer_name,
               t.tender_end_date IS NOT NULL AS has_end_date,
               t.cpv_division, t.procurement_method, t.main_category,
               t.contract_value_eur, t.estimated_value_eur, t.value_status,
               t.n_lots, t.bids_status,
               t.electronic_bids_total, t.electronic_bids_min_lot, t.electronic_bids_max_lot
        FROM tenders AS t
        JOIN buyer_names_by_year AS b ON b.buyer_id = t.buyer_id AND b.source_year = t.source_year
        WHERE t.source_year = ?
    """
    connection = open_app_database()
    try:
        frame = pd.read_sql_query(sql, connection, params=(int(year),))
    finally:
        connection.close()  # always close, even when the query fails

    # An empty method / category is shown with a visible label instead of a blank.
    frame["procurement_method"] = frame["procurement_method"].fillna(MISSING_LABEL)
    frame["main_category"] = frame["main_category"].fillna(MISSING_LABEL)
    frame["record_month"] = frame["record_date"].str[:7]  # "2023-05-17" -> "2023-05"
    frame["has_value"] = frame["contract_value_eur"].notna()
    frame["has_bid_data"] = frame["bids_status"] != "no_electronic_data"
    frame["has_end_date"] = frame["has_end_date"].astype(bool)
    return frame


@st.cache_data(show_spinner=t("app.loading"))
def load_year_table() -> pd.DataFrame:
    """One row per year (all years): coverage and the single-bid share. Used by the year warning and the comparison."""
    # SUM(condition) counts the tenders where the condition is true (1) - same trick as in analysis.py.
    sql = """
        SELECT source_year AS year, MAX(low_coverage_year) AS flagged, COUNT(*) AS n_tenders,
               COUNT(contract_value_eur) AS n_with_value,
               COUNT(tender_end_date) AS n_with_end_date,
               SUM(bids_status <> 'no_electronic_data') AS n_with_bid_data,
               SUM(bids_status <> 'no_electronic_data' AND electronic_bids_max_lot = 1) AS n_single_bid
        FROM tenders GROUP BY source_year ORDER BY source_year
    """
    connection = open_app_database()
    try:
        table = pd.read_sql_query(sql, connection)
    finally:
        connection.close()
    table["flagged"] = table["flagged"].astype(bool)
    for part, whole_column, name in [("n_with_value", "n_tenders", "pct_with_value"),
                                     ("n_with_bid_data", "n_tenders", "pct_with_bid_data"),
                                     ("n_with_end_date", "n_tenders", "pct_with_end_date")]:
        table[name] = [safe_pct(a, b) for a, b in zip(table[part], table[whole_column])]
    # Single-bid share: only where there are at least MIN_GROUP_SIZE tenders with bid data (same rule as everywhere).
    shares = []
    for row in table.itertuples():
        if row.n_with_bid_data >= MIN_GROUP_SIZE:
            low, high = wilson_interval(int(row.n_single_bid), int(row.n_with_bid_data))
            shares.append((safe_pct(row.n_single_bid, row.n_with_bid_data), low, high))
        else:
            shares.append((float("nan"),) * 3)
    table["pct_single_bid"], table["range_low"], table["range_high"] = zip(*shares)
    return table


@st.cache_data
def load_division_names() -> dict:
    """CPV division code -> official Lithuanian name, from data/reference/cpv_divisions.csv.

    The file is made by src/build_cpv_names.py from the official CPV 2008 list. If it is missing, the
    app still works and shows the code alone (a name is never made up).
    """
    if not CPV_NAMES_PATH.exists():
        return {}
    # dtype=str: the code "03" must stay "03" (as a number it would become 3).
    names = pd.read_csv(CPV_NAMES_PATH, dtype=str, keep_default_na=False, na_values=[""])
    return dict(zip(names["cpv_division"], names["name_lt"]))


# ------------------------------------------------------------------------------ small helpers

def division_label(code: str) -> str:
    """'33' -> '33 – Medicinos įranga, ...'. Without an official name: just the code."""
    name = load_division_names().get(code)
    return f"{code} – {name}" if name else code


def readable(table: pd.DataFrame, text_numbers: bool = True, short_cpv: bool = False) -> pd.DataFrame:
    """A copy of `table` ready to show: coded values, CPV names and column names in Lithuanian.

    The tables inside the program keep the codes from the database ("goods", "open", "33") because the
    filters compare against them. Only this display copy is translated.
    text_numbers=True  -> numbers as Lithuanian-style text, empty values as "–" (for the screen).
    text_numbers=False -> numbers stay numbers, empty values stay empty (for CSV downloads).
    short_cpv=True     -> long CPV names are cut with "…" (for narrow tables; the code stays in front).
    """
    shown = table.copy()
    for column in ["procurement_method", "main_category", "bids_status", "method_class", "audit_class"]:
        if column in shown.columns:
            shown[column] = shown[column].map(display_value(column))
    if "cpv_division" in shown.columns:
        shown["cpv_division"] = shown["cpv_division"].map(short_division_label if short_cpv else division_label)
    if text_numbers:
        shown = format_numbers(shown)
    return shown.rename(columns={name: t(f"col.{name}") for name in shown.columns if has_text(f"col.{name}")})


def display_value(column: str):
    """Returns a function that turns one code of `column` into its readable name."""
    def convert(code: object) -> object:
        if code == MISSING_LABEL:
            return t("app.missing_value_label")
        return value_label(column, code)
    return convert


# Table headers (Lithuanian) of the number columns: these get right-aligned in on-screen tables.
RIGHT_ALIGNED_HEADERS = {t(f"col.{name}") for name in NUMBER_COLUMNS if has_text(f"col.{name}")}


def show_table(shown: pd.DataFrame, right: tuple = ()) -> None:
    """An on-screen table: Lithuanian number text is right-aligned (like numbers), empty values are "–"."""
    config = {name: st.column_config.TextColumn(alignment="right")
              for name in shown.columns if name in RIGHT_ALIGNED_HEADERS or name in right}
    # On a narrow screen a table can be scrolled sideways; this line says so (CSS hides it on wide screens).
    st.markdown(f'<p class="scroll-hint">{html.escape(t("table.scroll_hint"))}</p>', unsafe_allow_html=True)
    st.dataframe(shown, hide_index=True, width="stretch", column_config=config)


def csv_bytes(table: pd.DataFrame) -> bytes:
    """The table as CSV bytes for a download button (UTF-8 with marker, ';' separator, decimal comma)."""
    return table.to_csv(index=False, sep=CSV_SEPARATOR, decimal=",").encode(CSV_ENCODING)


def current_year() -> int:
    """The year chosen in the sidebar selector (the selector is drawn first in main(), so it always exists)."""
    return int(st.session_state["year"])


def topline_html(key: str) -> str:
    """The breadcrumb line ('Pagrindinis / Apžvalga') with the period shown on the right."""
    year = current_year()
    flagged = bool(load_year_table().set_index("year").loc[year, "flagged"])
    return html_parts.topline(t("topline.home"), t(f"page.{key}"),
                              t("topline.period_flagged" if flagged else "topline.period", year=year))


def page_header(key: str, title: str, intro: str = "") -> None:
    """Breadcrumb + a small violet banner with the page title (every page except the overview)."""
    st.markdown(topline_html(key) + html_parts.hero(title, intro, small=True), unsafe_allow_html=True)
    show_year_pills()


def show_year_warning(year: int) -> None:
    """On every page: a visible warning for a year flagged as lower coverage, with its own coverage numbers."""
    table = load_year_table()
    row = table[table["year"] == year].iloc[0]
    if not row["flagged"]:
        return
    others = table[~table["flagged"]]  # the years that are not flagged: the yardstick for "lower"

    def span(column: str) -> str:
        return t("year.range", low=lt_number(others[column].min(), 1), high=lt_number(others[column].max(), 1))

    st.warning(
        t("year.warning", year=year, n=whole(row["n_tenders"]),
          n_value=whole(row["n_with_value"]), pct_value=pct_text(row["pct_with_value"]),
          n_bids=whole(row["n_with_bid_data"]), pct_bids=pct_text(row["pct_with_bid_data"]),
          n_end=whole(row["n_with_end_date"]), pct_end=pct_text(row["pct_with_end_date"]),
          others=f"{others['year'].min()}–{others['year'].max()}",
          range_value=span("pct_with_value"), range_bids=span("pct_with_bid_data"),
          range_end=span("pct_with_end_date")),
        icon=":material/warning:")


def show_footer(share_params: dict | None = None) -> None:
    """Source and licence, shown at the bottom of every page (and the share-link hint)."""
    if share_params is not None:
        show_share_hint(share_params)
    st.divider()
    st.caption(t("footer", source_url=SOURCE_URL, licence_url=LICENCE_URL, cpv_url=CPV_PAGE_URL,
                 first=YEARS[0], last=YEARS[-1]))


# A place in the sidebar that is reserved ABOVE the limits text (main() creates it). A page can put its
# filters there, so they are found without scrolling past the limits. None = not created (tests): use the sidebar itself.
FILTER_AREA = None


def filter_area():
    return FILTER_AREA if FILTER_AREA is not None else st.sidebar


# Pages that have no limits box or note of their own. On a narrow screen the sidebar is hidden, so these pages get
# one short limits line (CSS shows it only on narrow screens).
PAGES_WITHOUT_OWN_LIMITS = ("buyer", "division", "methodology", "sources")


def show_limits_mobile() -> None:
    st.markdown(f'<p class="limits-mobile">{html.escape(t("limits.mobile", min_n=MIN_GROUP_SIZE))}</p>',
                unsafe_allow_html=True)


def show_limits_short() -> None:
    """Three key limits, repeated in the sidebar so they are visible on every page."""
    st.sidebar.markdown(f"**{t('limits.sidebar_title')}**")
    st.sidebar.caption(t("limits.sidebar_text", min_n=MIN_GROUP_SIZE))


def coverage_row(part: pd.DataFrame) -> dict:
    """n and coverage for a set of tenders: how many have a contract value / electronic bid data."""
    n = len(part)
    return {
        "n_tenders": n,
        "n_with_value": int(part["has_value"].sum()),
        "pct_with_value": safe_pct(part["has_value"].sum(), n),
        "n_with_bid_data": int(part["has_bid_data"].sum()),
        "pct_with_bid_data": safe_pct(part["has_bid_data"].sum(), n),
    }


def coverage_by(frame: pd.DataFrame, column: str) -> pd.DataFrame:
    """One coverage row per group of `column` (for example per procurement method)."""
    rows = []
    for group, part in frame.groupby(column):
        rows.append({column: group, **coverage_row(part)})
    return pd.DataFrame(rows).sort_values("n_tenders", ascending=False).reset_index(drop=True)


def whole_or_text(value) -> str:
    """A count for the screen: the text "<3" stays as it is, a number gets the Lithuanian thousands spacing."""
    return value if isinstance(value, str) else whole(value)


def coverage_protected(table: pd.DataFrame, public: bool) -> pd.DataFrame:
    """A coverage_by() table for the screen. Public mode: counts below 3 are "<3" and their shares are empty."""
    return public_view.protect_table(
        table, ["n_tenders", "n_with_value", "n_with_bid_data"],
        hides={"n_with_value": ["pct_with_value"], "n_with_bid_data": ["pct_with_bid_data"]}, public=public)


def show_selection_summary(part: pd.DataFrame, total_n: int, note: bool = True) -> None:
    """Four number cards for a set of tenders, always with n and coverage next to the value.

    note=False: the page shows the public-version note itself (the buyer and division pages, so it appears once).
    """
    public = public_view.is_public_mode()
    row = coverage_row(part)
    known_total = part["contract_value_eur"].sum()  # sum() skips empty values
    n = row["n_tenders"]
    # Public mode: counts below 3 are "<3", their shares are empty, a value from fewer than 10 valued tenders is hidden.
    shown = public_view.summary_numbers(row, known_total, public)
    n_text, n_pct = whole_or_text(shown["n_tenders"]), (pct_text(safe_pct(n, total_n)) if shown["n_tenders"] == n else EMPTY_TEXT)
    value_hidden = pd.isna(shown["known_value_eur"]) and n > 0
    st.markdown(html_parts.kpi_cards([
        {"label": t("summary.n_tenders"), "value": n_text,
         "help": t("summary.n_tenders_help", pct=n_pct, total=whole(total_n)),
         "foot": t("summary.foot_n", pct=n_pct, total=whole(total_n))},
        {"label": t("summary.with_value"), "value": pct_text(shown["pct_with_value"]),
         "help": t("summary.foot_of", n=whole_or_text(shown["n_with_value"]), total=n_text),
         "foot": t("summary.foot_of", n=whole_or_text(shown["n_with_value"]), total=n_text)},
        {"label": t("summary.known_value"), "value": EMPTY_TEXT if value_hidden else whole(shown["known_value_eur"]),
         "help": t("summary.value_hidden", min_n=public_view.VALUE_MIN_TENDERS) if value_hidden else t("summary.known_value_help"),
         "foot": t("summary.foot_known")},
        {"label": t("summary.with_bid_data"), "value": pct_text(shown["pct_with_bid_data"]),
         "help": t("summary.foot_of", n=whole_or_text(shown["n_with_bid_data"]), total=n_text),
         "foot": t("summary.foot_of", n=whole_or_text(shown["n_with_bid_data"]), total=n_text)},
    ]), unsafe_allow_html=True)
    if n < MIN_GROUP_SIZE:
        st.warning(t("summary.small_sample", n=n_text, min_n=MIN_GROUP_SIZE))
    if note and public and (value_hidden or n < public_view.SMALL_COUNT):
        st.caption(t("public.small_note", n=public_view.SMALL_COUNT, min_n=public_view.VALUE_MIN_TENDERS))


# Columns of the search table, in display order (database names; headers come from ui_texts.py).
# The tender ID is the LAST column: the useful columns (buyer, value, method) come first.
SEARCH_COLUMNS = ["record_date", "buyer_name", "cpv_division", "procurement_method",
                  "main_category", "contract_value_eur", "estimated_value_eur", "bids_status",
                  "electronic_bids_total", "main_ocid"]


# ------------------------------------------------------------------------------ page 1: overview


def compact_eur(value: float) -> str:
    """4580065294 -> '4,58 mlrd. EUR' (big money amounts are easier to read in billions / millions)."""
    if value >= 1_000_000_000:
        return f"{lt_number(value / 1_000_000_000, 2)} {t('units.billion')}"
    if value >= 1_000_000:
        return f"{lt_number(value / 1_000_000, 1)} {t('units.million')}"
    return f"{lt_number(value, 0)} {t('units.eur')}"


def short_division_label(code: str, max_length: int = 40) -> str:
    """'33 – Medicinos įranga, farmacijos ir asmens higienos produktai' cut to fit a narrow table."""
    label = division_label(code)
    return label if len(label) <= max_length else label[: max_length - 1].rstrip(" ,;") + "…"


def month_bars(frame: pd.DataFrame, year: int) -> list:
    """[(month abbreviation, number of tenders)] for January-December of `year` (record months of that year)."""
    counts = frame["record_month"].value_counts()
    names = t("month.abbr").split("|")
    return [(names[m - 1], int(counts.get(f"{year}-{m:02d}", 0))) for m in range(1, 13)]


def show_start_card() -> None:
    """'Kur pradėti': three short pointers (journalist, student, recruiter) to the pages. Fixed texts only."""
    with st.container(border=True):
        st.markdown(f"**{t('start.title')}**")
        for key in ("start.journalist", "start.student", "start.recruiter"):
            st.markdown(f"- {t(key)}")


# Guided questions on the Overview: (id, target page, the widget values that are preselected there).
# The year stays as chosen. Every target page shows n, coverage and its limits next to the numbers.
GUIDED_QUESTIONS = [
    ("division_value", "division", {}),                               # the division with the largest known value is chosen
    ("activity", "coverage", {}),
    ("value_info", "coverage", {}),
    ("method_single_bid", "competition", {"cmp_direct": False}),
    ("one_bid_share", "competition", {"cmp_direct": True}),
    ("goods_values", "values", {"vd_mode": "within", "vd_category": "goods"}),
    ("season", "seasonality", {}),
    ("estimate_gap", "estimates", {}),
    ("method_mix", "stories", {}),
    ("bid_data_story", "stories", {}),
]


def guided_presets(question: str, preset: dict, tenders: pd.DataFrame) -> dict:
    """The widget values to preselect for a question. 'division_value': the CPV division with the largest known value."""
    values = dict(preset)
    if question == "division_value":
        by_division = tenders.dropna(subset=["contract_value_eur"]).groupby("cpv_division")["contract_value_eur"].sum()
        if not by_division.empty:
            values["division_choice"] = by_division.idxmax()
    return values


def show_guided_questions(tenders: pd.DataFrame) -> None:
    """'Klausimai, nuo kurių galite pradėti': buttons that open the right page with the right values preselected."""
    st.subheader(t("guide.title"))
    st.caption(t("guide.caption"))
    columns = st.columns(2)
    for position, (question, target, preset) in enumerate(GUIDED_QUESTIONS):
        if columns[position % 2].button(t(f"guide.{question}"), key=f"guide_{question}", width="stretch"):
            for key, value in guided_presets(question, preset, tenders).items():
                st.session_state[key] = value
            st.switch_page(PAGE_OBJECTS[target])


def show_hero(tenders: pd.DataFrame) -> None:
    """Breadcrumb, banner and a buyer search. The search covers buyer names only (no free text: GDPR)."""
    # This HTML contains only our own fixed texts, never data from the database.
    st.markdown(topline_html("overview") + html_parts.hero(t("hero.title"), t("hero.subtitle", year=current_year())),
                unsafe_allow_html=True)
    show_year_pills()
    show_start_card()
    labels = buyer_labels(tenders)
    choice = st.selectbox(t("hero.search_label"), list(labels), index=None, placeholder=t("hero.search_label") + "...",
                          label_visibility="collapsed")
    st.caption(t("hero.search_note"))
    if choice is not None:
        part = tenders[tenders["buyer_id"] == labels[choice]]
        public = public_view.is_public_mode()
        shown = public_view.search_result_numbers(len(part), int(part["has_value"].sum()),
                                                  part["contract_value_eur"].sum(), public)
        key = "hero.search_result_hidden" if pd.isna(shown["value"]) else "hero.search_result"
        st.info(t(key, name=choice, n=whole(shown["n"]) if isinstance(shown["n"], int) else shown["n"],
                  n_value=whole(shown["n_value"]) if isinstance(shown["n_value"], int) else shown["n_value"],
                  value="" if pd.isna(shown["value"]) else compact_eur(shown["value"]), min_n=public_view.VALUE_MIN_TENDERS))


def show_kpi_cards(tenders: pd.DataFrame) -> None:
    """Four number cards: all numbers come straight from the tenders table."""
    n = len(tenders)
    with_value = int(tenders["has_value"].sum())
    with_bids = int(tenders["has_bid_data"].sum())
    known_total = tenders["contract_value_eur"].sum()
    year = current_year()
    st.markdown(html_parts.kpi_cards([
        {"label": t("kpi.tenders"), "value": whole(n), "help": t("kpi.tenders_help", year=year),
         "foot": t("kpi.tenders_foot")},
        {"label": t("kpi.with_value"), "value": pct_text(safe_pct(with_value, n)),
         "help": t("kpi.with_value_help", n=whole(with_value), total=whole(n)), "foot": t("kpi.with_value_foot")},
        {"label": t("kpi.known_value"), "value": compact_eur(known_total),
         "help": t("kpi.known_value_help", n=whole(with_value), year=year), "foot": t("kpi.known_value_foot")},
        {"label": t("kpi.with_bids"), "value": pct_text(safe_pct(with_bids, n)),
         "help": t("kpi.with_bids_help", n=whole(with_bids), total=whole(n)), "foot": t("kpi.with_bids_foot")},
    ]), unsafe_allow_html=True)


def division_value_table(tenders: pd.DataFrame, public: bool = False) -> pd.DataFrame:
    """Known contract value per CPV division: the largest ones + one 'other' row, with each share of the known total."""
    table = trend_stats.division_value_rows(tenders[tenders["has_value"]], TOP_DIVISIONS_N, public)
    table["label"] = [t("divbars.other", n=row.n_groups) if row.group == trend_stats.OTHER else division_label(row.group)
                      for row in table.itertuples()]
    return table


def show_month_and_division_bars(tenders: pd.DataFrame) -> None:
    """Two cards side by side: tenders per record month (bars) and known value by CPV division (horizontal bars)."""
    year = current_year()
    n_value = int(tenders["has_value"].sum())
    public = public_view.is_public_mode()
    table = division_value_table(tenders, public).dropna(subset=["share"])   # a hidden row gets no bar
    bars = html_parts.bar_chart(month_bars(tenders, year), t("monthly.title"), t("monthly.subtitle", year=year))
    division_bars = html_parts.share_bars(
        list(zip(table["label"], table["share"])), t("divbars.title"), t("divbars.subtitle"),
        t("divbars.note", n=whole(n_value), pct=pct_text(safe_pct(n_value, len(tenders))), top=TOP_DIVISIONS_N)
        + (" " + t("divbars.public_note", min_n=public_view.VALUE_MIN_TENDERS) if public else ""))
    st.markdown(f'<div class="grid-two">{bars}{division_bars}</div>', unsafe_allow_html=True)
    st.caption(t("monthly.note"))


def single_bid_row(label: str, part: pd.DataFrame) -> dict:
    """Single-bid share (with a 95% range) for tenders that HAVE bid data. Same definition as the report."""
    data = part[part["has_bid_data"]]
    n = len(data)
    row = {"label": label, "n": n, "share": float("nan"), "low": float("nan"), "high": float("nan")}
    if n >= MIN_GROUP_SIZE:
        single = int((data["electronic_bids_max_lot"] == 1).sum())
        row["share"] = safe_pct(single, n)
        row["low"], row["high"] = wilson_interval(single, n)
    return row


def show_competition(tenders: pd.DataFrame) -> None:
    """Single-bid share (a dot) with its 95% range (a line) among tenders with bid data; direct awards in their own colour."""
    n_bids = int(tenders["has_bid_data"].sum())
    method = tenders["procurement_method"]
    parts = [(t("comp.row_all_competitive"), tenders[method != "direct"], False),
             (t("comp.row_open"), tenders[method == "open"], False),
             (t("comp.row_selective"), tenders[method == "selective"], False),
             (t("comp.row_direct"), tenders[method == "direct"], True)]
    rows = []
    for label, part, is_direct in parts:
        row = single_bid_row(label, part)
        enough = row["n"] >= MIN_GROUP_SIZE
        rows.append({
            "label": label, "n_text": t("comp.n_text", n=whole(row["n"])), "direct": is_direct,
            "share": row["share"] if enough else float("nan"), "low": row["low"], "high": row["high"],
            "value_text": (f"{pct_text(row['share'])} ({lt_number(row['low'], 1)}–{lt_number(row['high'], 1)})"
                           if enough else ""),
            "small_text": t("comp.small_text", min_n=MIN_GROUP_SIZE)})
    st.markdown(html_parts.dot_plot(
        rows, (t("comp.head_label"), t("comp.head_share"), t("comp.head_n")),
        [f"{v}\u00a0%" for v in (0, 25, 50, 75, 100)], t("comp.title"), t("comp.subtitle"),
        t("comp.note", n=whole(n_bids), pct=pct_text(safe_pct(n_bids, len(tenders)))),
        t("comp.plot_note") + " " + t("comp.direct_note")), unsafe_allow_html=True)


def show_buyers_table(tenders: pd.DataFrame) -> None:
    """The ten buyers with the most tenders: n, share with a value, known value. Ordered by volume only."""
    public = public_view.is_public_mode()
    top = trend_stats.top_buyers(tenders, 10, public)
    rows = [[row.buyer_name, count_text(row.n_tenders, public), EMPTY_TEXT if pd.isna(row.pct_with_value) else pct_text(row.pct_with_value),
             EMPTY_TEXT if pd.isna(row.value_eur) else compact_eur(row.value_eur)]
            for row in top.itertuples()]
    foot = t("buyers.foot") + (" " + t("buyers.public_note", n=public_view.SMALL_COUNT, min_n=public_view.VALUE_MIN_TENDERS)
                               if public else "")
    st.markdown(html_parts.html_table(
        [t("col.buyer_name"), t("col.n_tenders"), t("col.pct_with_value"), t("col.known_value_eur")], rows,
        [False, True, True, True], t("buyers.title"), t("buyers.subtitle", shown=len(top), total=whole(tenders["buyer_id"].nunique()),
                                                        year=current_year()), foot, t("table.scroll_hint")),
        unsafe_allow_html=True)


def show_year_comparison() -> None:
    """Small table 'Metų palyginimas': coverage and single-bid share for EVERY year; a flagged year is marked."""
    st.subheader(t("yearcmp.title"))
    table = load_year_table()
    st.caption(t("yearcmp.intro"))
    # Seven columns (count and share of one measure are put in one cell) so the table fits without side-scrolling.
    shown = pd.DataFrame({
        t("col.year"): table["year"].astype(str),  # as text, so that 2020 is not shown as "2 020"
        t("col.n_tenders"): table["n_tenders"].map(whole),
        t("col.n_with_value"): [f"{whole(n)} ({pct_text(p)})" for n, p in zip(table["n_with_value"], table["pct_with_value"])],
        t("col.n_with_bid_data"): [f"{whole(n)} ({pct_text(p)})" for n, p in zip(table["n_with_bid_data"], table["pct_with_bid_data"])],
        t("col.pct_single_bid"): table["pct_single_bid"].map(lambda v: lt_number(v, 1)),
        t("yearcmp.col_range"): [EMPTY_TEXT if pd.isna(low) else f"{lt_number(low, 1)}–{lt_number(high, 1)}"
                                  for low, high in zip(table["range_low"], table["range_high"])],
        t("col.note"): table["flagged"].map({True: t("yearcmp.flagged_note"), False: EMPTY_TEXT}),
    })
    show_table(shown, right=tuple(c for c in shown.columns if c != t("col.note")))
    flagged = ", ".join(str(y) for y in table.loc[table["flagged"], "year"])
    st.caption(t("yearcmp.note", flagged=flagged))


def page_overview(tenders: pd.DataFrame) -> None:
    show_hero(tenders)
    show_kpi_cards(tenders)
    show_term_help("overview")
    show_guided_questions(tenders)

    # The limits stay right under the numbers they limit.
    n = len(tenders)
    with_value = int(tenders["has_value"].sum())
    with_bids = int(tenders["has_bid_data"].sum())
    complete_bids = int((tenders["bids_status"] == "all_lots").sum())
    st.markdown(html_parts.note_box(t("overview.limits_title"), [
        t("overview.note_value", pct_value=pct_text(safe_pct(with_value, n)), with_value=whole(with_value), n=whole(n)),
        t("overview.note_bids", pct_bids=pct_text(safe_pct(with_bids, n)), with_bids=whole(with_bids),
          complete_bids=whole(complete_bids)),
        t("overview.note_year", year=current_year(), min_n=MIN_GROUP_SIZE)]), unsafe_allow_html=True)
    with st.expander(t("overview.limits_more_title")):
        st.markdown(t("overview.limits_more"))

    show_month_and_division_bars(tenders)
    show_competition(tenders)
    show_buyers_table(tenders)

    with st.container(border=True):
        show_year_comparison()

    # The three coverage tables are folded away (the key limits stay in the yellow box above).
    with st.expander(t("overview.coverage_title")):
        public = public_view.is_public_mode()
        total = pd.DataFrame([{"group": t("table.all_tenders"), **coverage_row(tenders)}])
        show_table(readable(coverage_protected(total, public)).rename(columns={"group": t("table.group")}))
        st.caption(t("overview.coverage_note"))
        st.markdown(t("overview.by_method"))
        show_table(readable(coverage_protected(coverage_by(tenders, "procurement_method"), public)))
        st.markdown(t("overview.by_category"))
        show_table(readable(coverage_protected(coverage_by(tenders, "main_category"), public)))
        if public:
            st.caption(t("public.small_note", n=public_view.SMALL_COUNT, min_n=public_view.VALUE_MIN_TENDERS))


# ------------------------------------------------------------------------------ page 2: tender search


def buyer_labels(tenders: pd.DataFrame) -> dict:
    """label -> buyer_id. If two buyers share one name, the id is added so labels stay unique."""
    buyers = tenders[["buyer_id", "buyer_name"]].drop_duplicates().sort_values("buyer_name")
    duplicated = buyers["buyer_name"].duplicated(keep=False)
    labels = {}
    for (_, row), is_dup in zip(buyers.iterrows(), duplicated):
        label = f"{row['buyer_name']} [{row['buyer_id']}]" if is_dup else row["buyer_name"]
        labels[label] = row["buyer_id"]
    return labels


def page_search(tenders: pd.DataFrame) -> None:
    page_header("search", t("search.title"), t("search.intro"))
    show_term_help("search")
    st.caption(t("search.limits_note"))  # the key limits, also here at the top (the full text is in the sidebar)

    labels = buyer_labels(tenders)
    area = filter_area()
    area.markdown(t("search.filters"))
    chosen_buyers = area.multiselect(t("search.f_buyer"), list(labels), placeholder=t("widget.choose_options"))
    for key, options in [("f_division", sorted(tenders["cpv_division"].unique())),
                         ("f_method", sorted(tenders["procurement_method"].unique())),
                         ("f_category", sorted(tenders["main_category"].unique()))]:
        if key in st.session_state:        # a preselected value must exist in this year's options
            st.session_state[key] = [v for v in st.session_state[key] if v in options]
    chosen_divisions = area.multiselect(
        t("search.f_division"), sorted(tenders["cpv_division"].unique()), key="f_division",
        format_func=division_label, placeholder=t("widget.choose_options"))
    # format_func: the widget keeps the code ("open") but SHOWS its Lithuanian name.
    chosen_methods = area.multiselect(
        t("search.f_method"), sorted(tenders["procurement_method"].unique()), key="f_method",
        format_func=display_value("procurement_method"), placeholder=t("widget.choose_options"))
    chosen_categories = area.multiselect(
        t("search.f_category"), sorted(tenders["main_category"].unique()), key="f_category",
        format_func=display_value("main_category"), placeholder=t("widget.choose_options"))
    chosen_months = area.multiselect(t("search.f_month"), sorted(tenders["record_month"].unique()),
                                      placeholder=t("widget.choose_options"))

    top_value = float(tenders["contract_value_eur"].max())
    value_min = area.number_input(t("search.f_value_from"), min_value=0.0, max_value=top_value,
                                   value=0.0, step=10_000.0)
    value_max = area.number_input(t("search.f_value_to"), min_value=0.0, max_value=top_value,
                                   value=top_value, step=10_000.0)
    area.markdown("---")  # a line between the filters and the limits text below them

    # Each filter narrows `selected`. A filter with nothing chosen does nothing.
    selected = tenders
    if chosen_buyers:
        selected = selected[selected["buyer_id"].isin([labels[name] for name in chosen_buyers])]
    if chosen_divisions:
        selected = selected[selected["cpv_division"].isin(chosen_divisions)]
    if chosen_methods:
        selected = selected[selected["procurement_method"].isin(chosen_methods)]
    if chosen_categories:
        selected = selected[selected["main_category"].isin(chosen_categories)]
    if chosen_months:
        selected = selected[selected["record_month"].isin(chosen_months)]

    value_filter_on = value_min > 0 or value_max < top_value
    if value_filter_on:
        # A tender with an unknown value cannot be inside a value range, so it drops out. Say so.
        before = len(selected)
        selected = selected[selected["contract_value_eur"].between(value_min, value_max)]
        st.info(t("search.value_filter_info", removed=whole(before - len(selected)), before=whole(before)))

    show_selection_summary(selected, total_n=len(tenders))
    if selected.empty:
        st.write(t("search.no_match"))
        return

    st.subheader(t("search.table_title"))
    ordered = selected.sort_values("contract_value_eur", ascending=False, na_position="last")[SEARCH_COLUMNS]
    st.caption(t("search.table_note", n=whole(len(ordered))))
    show_table(readable(ordered))
    # The download gets real numbers (text_numbers=False), not the Lithuanian-style text of the screen.
    st.download_button(t("search.download"), data=csv_bytes(readable(ordered, text_numbers=False)),
                       file_name=t("search.download_name", year=current_year()),
                       mime="text/csv", help=t("search.download_help"))


# ------------------------------------------------------------------------------ page 3: buyer profile


def count_table(part: pd.DataFrame, column: str) -> pd.DataFrame:
    """Number of tenders per value of `column`, as a small table with Lithuanian headers and values."""
    counts = part.groupby(column).size().rename("n_tenders").reset_index()
    return readable(public_view.protect_table(counts, ["n_tenders"], public=public_view.is_public_mode()))


def pick_buyer(name: str) -> None:
    """Button callback: put the clicked example into the buyer selectbox (key "buyer_choice")."""
    st.session_state["buyer_choice"] = name


def show_buyer_examples(tenders: pd.DataFrame, labels: dict) -> None:
    """Empty start of the buyer page: a hint and three example buyers (the ones with the most tenders, from the data)."""
    st.info(t("buyer.empty_hint"))
    st.caption(t("buyer.examples_label"))
    by_id = {buyer_id: name for name, buyer_id in labels.items()}
    top_ids = tenders["buyer_id"].value_counts().index[:3]
    for position, buyer_id in enumerate(top_ids):
        st.button(by_id[buyer_id], key=f"buyer_example_{position}", on_click=pick_buyer, args=(by_id[buyer_id],))


def page_buyer(tenders: pd.DataFrame) -> None:
    page_header("buyer", t("buyer.title"), t("buyer.intro"))
    show_term_help("buyer")

    labels = buyer_labels(tenders)
    names = list(labels)
    if st.session_state.get("buyer_choice") not in names:
        st.session_state.pop("buyer_choice", None)  # a buyer chosen in another year may not exist in this one
    choice = st.selectbox(t("buyer.select"), names, index=None, key="buyer_choice", placeholder=t("buyer.placeholder"))
    if choice is None:
        show_buyer_examples(tenders, labels)
        return

    part = tenders[tenders["buyer_id"] == labels[choice]]
    show_selection_summary(part, total_n=len(tenders), note=False)

    all_known = tenders["contract_value_eur"].sum()
    known = part["contract_value_eur"].sum()
    public = public_view.is_public_mode()
    pct_n, pct_value = public_view.share_caption_numbers(
        safe_pct(len(part), len(tenders)), len(part), safe_pct(known, all_known), int(part["has_value"].sum()), public)
    st.caption(t("buyer.share_caption", pct_n=pct_text(pct_n), pct_value=pct_text(pct_value)))

    st.subheader(t("buyer.cpv_title"))
    # Same calculation as the portfolio. Public mode: small divisions are merged, a value from < 10 valued tenders is hidden,
    # a count below 3 is written "<3" (portfolio_display -> count_with_share).
    mix = trend_stats.buyer_cpv_table(part, [current_year()], public)
    shown = portfolio_display(mix, public)
    show_table(shown, right=tuple(c for c in shown.columns if c != t("cov.col_group")))
    st.caption(t("buyer.cpv_note"))
    if public:
        st.caption(t("pf.small_note", min_n=trend_stats.PORTFOLIO_MIN_TENDERS))

    left, right = st.columns(2)
    with left:
        st.markdown(t("buyer.by_method"))
        show_table(count_table(part, "procurement_method"))
    with right:
        st.markdown(t("buyer.by_category"))
        show_table(count_table(part, "main_category"))

    year = current_year()
    st.markdown(html_parts.bar_chart(public_view.mask_bars(month_bars(part, year), public), t("monthly.title"),
                                     t("monthly.subtitle", year=year)), unsafe_allow_html=True)
    if public:
        st.caption(t("public.small_note", n=public_view.SMALL_COUNT, min_n=public_view.VALUE_MIN_TENDERS))
    show_buyer_history(labels[choice], choice)


# ------------------------------------------------------------------------------ page 4: CPV division


def division_table(tenders: pd.DataFrame) -> pd.DataFrame:
    """One row per 2-digit CPV division: counts, known value and (where n is large enough) competition.

    Competition indicators exclude direct awards (a direct award is not a competitive procedure, so
    'one bid' means something different there) and use only tenders WITH electronic bid data.
    "single bid" = every lot with data has exactly 1 electronic bid (same definition as in the report).
    """
    rows = []
    for division, part in tenders.groupby("cpv_division"):
        competitive = part[(part["procurement_method"] != "direct") & part["has_bid_data"]]
        n = len(competitive)
        row = {
            "cpv_division": division,
            "n_tenders": len(part),
            "n_with_value": int(part["has_value"].sum()),
            "known_value_eur": round(part["contract_value_eur"].sum()) if part["has_value"].any() else float("nan"),
            "n_competitive_with_bid_data": n,
            "pct_single_bid": float("nan"),
            "range_low": float("nan"),
            "range_high": float("nan"),
            "median_total_bids": float("nan"),
            "note": "",
        }
        if n >= MIN_GROUP_SIZE:  # the rule: no indicator below 30 tenders
            single = int((competitive["electronic_bids_max_lot"] == 1).sum())
            row["pct_single_bid"] = safe_pct(single, n)
            row["range_low"], row["range_high"] = wilson_interval(single, n)
            row["median_total_bids"] = float(competitive["electronic_bids_total"].median())
        else:
            row["note"] = t("note.small_group", min_n=MIN_GROUP_SIZE)
        rows.append(row)
    return pd.DataFrame(rows).sort_values("n_tenders", ascending=False).reset_index(drop=True)


def page_division(tenders: pd.DataFrame) -> None:
    page_header("division", t("division.title"), t("division.intro"))
    show_term_help("division")
    st.info(t("division.info", min_n=MIN_GROUP_SIZE))

    public = public_view.is_public_mode()
    table = division_table(tenders)
    public_table = public_view.protect_table(
        table, ["n_tenders", "n_with_value", "n_competitive_with_bid_data"],
        value_columns={"known_value_eur": "n_with_value"}, public=public)       # local mode: the table unchanged
    show_table(readable(public_table))
    shown = int((table["n_competitive_with_bid_data"] >= MIN_GROUP_SIZE).sum())
    st.caption(t("division.caption", shown=shown, total=len(table)))
    if public:
        st.caption(t("public.small_note", n=public_view.SMALL_COUNT, min_n=public_view.VALUE_MIN_TENDERS))
    st.download_button(t("division.download"), data=csv_bytes(readable(public_table, text_numbers=False)),
                       file_name=t("division.download_name", year=current_year()), mime="text/csv", help=t("search.download_help"))

    st.subheader(t("division.detail_title"))
    if st.session_state.get("division_choice") not in table["cpv_division"].tolist():
        st.session_state.pop("division_choice", None)      # a preselected division that is not in this year
    division = st.selectbox(t("division.select"), table["cpv_division"].tolist(), key="division_choice",
                            format_func=division_label, placeholder=t("widget.choose_option"))
    part = tenders[tenders["cpv_division"] == division]
    show_selection_summary(part, total_n=len(tenders), note=False)

    st.markdown(t("division.by_method", min_n=MIN_GROUP_SIZE))
    rows = []
    for method, group in part.groupby("procurement_method"):
        data = group[group["has_bid_data"]]
        n = len(data)
        row = {"procurement_method": method, "n_tenders": len(group), "n_with_bid_data": n,
               "pct_single_bid": float("nan"), "note": ""}
        if method == "direct":
            row["note"] = t("note.direct_no_indicator")
        elif n >= MIN_GROUP_SIZE:
            row["pct_single_bid"] = safe_pct(int((data["electronic_bids_max_lot"] == 1).sum()), n)
        else:
            row["note"] = t("note.small_group", min_n=MIN_GROUP_SIZE)
        rows.append(row)
    show_table(readable(public_view.protect_table(pd.DataFrame(rows), ["n_tenders", "n_with_bid_data"], public=public)))

    st.markdown(t("division.by_category"))
    show_table(count_table(part, "main_category"))


# ------------------------------------------------------------------------------ glossary and term help

PAGE_OBJECTS: dict = {}   # page key -> st.Page; filled by main() (used for links between pages)

GLOSSARY_TERMS = ["cpv", "buyer", "contract_value", "estimated_value", "single_bid", "direct", "open", "restricted",
                  "interval", "median", "quartiles", "zscore", "anomaly", "coverage", "lt3", "small_sample",
                  "record_date", "seasonality", "difference"]

# Which terms get a small help button on which page (the most important ones only).
TERM_HELP = {
    "overview": ["contract_value", "coverage", "single_bid"],
    "search": ["cpv", "contract_value", "open", "restricted", "direct"],
    "buyer": ["buyer", "cpv", "coverage"],
    "division": ["cpv", "single_bid", "direct"],
    "coverage": ["coverage", "contract_value", "estimated_value", "lt3"],
    "values": ["median", "quartiles", "contract_value"],
    "competition": ["single_bid", "interval", "direct", "small_sample"],
    "seasonality": ["record_date", "seasonality", "coverage"],
    "estimates": ["estimated_value", "contract_value", "difference", "median"],
    "stories": ["coverage", "cpv", "contract_value", "single_bid"],
    "anomalies": ["anomaly", "zscore", "median", "lt3"],
}


def term_text(term: str, part: str) -> str:
    return t(f"gl.{term}.{part}", z=lt_number(Z_THRESHOLD, 1), min_n=MIN_GROUP_SIZE)


def show_term_help(page_key: str) -> None:
    """A row of small buttons 'ⓘ term'. Each opens a short explanation and a button to the glossary."""
    terms = TERM_HELP.get(page_key, [])
    if not terms:
        return
    with st.container(horizontal=True, gap="small"):
        for term in terms:
            with st.popover(f"ⓘ {term_text(term, 'term')}"):
                st.markdown(f"**{term_text(term, 'term')}**")
                st.markdown(term_text(term, "plain"))
                st.caption(term_text(term, "app"))
                if "glossary" in PAGE_OBJECTS and st.button(t("gl.open_glossary"), key=f"gl_{page_key}_{term}"):
                    st.session_state["glossary_focus"] = term
                    st.switch_page(PAGE_OBJECTS["glossary"])


def page_glossary(tenders: pd.DataFrame) -> None:
    page_header("glossary", t("gl.title"), t("gl.intro"))
    st.info(t("gl.how_to_read"))
    focus = st.session_state.pop("glossary_focus", None)
    for term in GLOSSARY_TERMS:
        with st.expander(term_text(term, "term"), expanded=(term == focus)):
            for part in ("plain", "legal", "app"):
                st.markdown(f"**{t(f'gl.label_{part}')}:** {term_text(term, part)}")


# ------------------------------------------------------------------------------ pages A1-A3: comparison pages
# Three pages that compare groups of tenders: coverage, value distribution, single-bid share. The numbers come
# from src/group_stats.py (tested); here they are only laid out. Only aggregates are shown, never a tender row.


@st.cache_data(show_spinner=t("app.loading"))
def load_all_years() -> pd.DataFrame:
    """The columns the comparison pages need, for ALL years. No tender id, no buyer, no title: only what is counted."""
    sql = """
        SELECT source_year, low_coverage_year, record_date, cpv_division, procurement_method, main_category,
               contract_value_eur, estimated_value_eur, bids_status, electronic_bids_max_lot
        FROM tenders
    """
    connection = open_app_database()
    try:
        return pd.read_sql_query(sql, connection)
    finally:
        connection.close()


def export_meta(page_title: str, period: str, filters: str, n_line: str, how: str, limits: list, public: bool) -> list:
    """The header lines of an aggregated CSV file: what it shows, for which filters, how big it is, how it is made."""
    return [(t("export.l_page"), page_title), (t("export.l_date"), date.today().isoformat()),
            (t("export.l_period"), period), (t("export.l_filters"), filters), (t("export.l_n"), n_line),
            (t("export.l_source"), t("export.source_value")), (t("export.l_method"), how),
            (t("export.l_limits"), " ".join(limits)),
            (t("export.l_small"), t("export.small_value", min_n=MIN_GROUP_SIZE, n=public_view.SMALL_COUNT)),
            (t("export.l_mode"), t("export.mode_public" if public else "export.mode_local")),
            (t("export.l_note"), t("export.note"))]


def export_button(prefix: str, year: int, meta: list, blocks: list) -> None:
    """Download button for an aggregated CSV (utf-8-sig, ';'): header lines, then one block per table. No tender ids."""
    data = group_stats.build_export(meta, blocks).encode(CSV_ENCODING)
    st.download_button(t("export.button"), data=data, file_name=t(f"export.name_{prefix}", year=year), mime="text/csv",
                       help=t("export.help"), key=f"export_{prefix}")


def rename_for_export(table: pd.DataFrame, names: dict) -> pd.DataFrame:
    return table[list(names)].rename(columns=names)


def year_line(frame: pd.DataFrame, public: bool) -> str:
    """'n 4 854; sutarties vertė 3 479 (71,7 %); ...' for a set of tenders (a year)."""
    row = group_stats.coverage_table(frame, None).iloc[0]
    return t("export.n_line", n=whole(row["n_tenders"]), value=count_with_share(row["n_value"], row["pct_value"], public),
             estimated=count_with_share(row["n_estimated"], row["pct_estimated"], public),
             bids=count_with_share(row["n_bid_data"], row["pct_bid_data"], public))


def show_explainer(prefix: str) -> None:
    """The three plain-language questions of a page: what you see, how it is calculated, what it does not show."""
    with st.container(border=True):
        for part in ("what", "how", "not"):
            st.markdown(f"**{t(f'explain.{part}')}** {t(f'{prefix}.{part}', min_n=MIN_GROUP_SIZE)}")


def count_text(n: int, public: bool) -> str:
    """A count for the screen. Public mode: a count below 3 (also 0) is written as '<3'."""
    shown = group_stats.mask_count(n) if public else n
    return shown if isinstance(shown, str) else whole(shown)


def count_with_share(n: int, share: float, public: bool) -> str:
    """'3 479 (71,7 %)'. A group too small for a share: '12 (maža imtis)'. Public mode: a count below 3 is just '<3'."""
    return group_stats.count_cell(n, share, public, t("small_sample_short"), whole, pct_text)


def group_label_function(kind: str):
    """Returns a function that turns a group value (year / CPV division / method code) into its display text."""
    if kind == "source_year":
        flagged = [int(y) for y in load_year_table().query("flagged")["year"]]
        return lambda year: t("year.option_flagged", year=int(year)) if int(year) in flagged else str(int(year))
    if kind == "cpv_division":
        return lambda code: t("app.missing_value_label") if pd.isna(code) else short_division_label(code)
    convert = display_value(kind)
    return lambda code: t("app.missing_value_label") if pd.isna(code) else convert(code)


def coverage_display(table: pd.DataFrame, kind: str, public: bool) -> pd.DataFrame:
    """The coverage table as text: the group, n, and 'n (share)' per field."""
    label = group_label_function(kind)
    shown = pd.DataFrame({
        t("cov.col_group"): table["group"].map(label),
        t("col.n_tenders"): [count_text(n, public) for n in table["n_tenders"]]})
    for field, header in [("value", "cov.col_value"), ("estimated", "cov.col_estimated"), ("bid_data", "cov.col_bids"),
                          ("method", "cov.col_method"), ("category", "cov.col_category")]:
        shown[t(header)] = [count_with_share(n, share, public)
                            for n, share in zip(table["n_" + field], table["pct_" + field])]
    return shown


def coverage_export(table: pd.DataFrame, kind: str, public: bool) -> pd.DataFrame:
    """The coverage table for the CSV: numbers (not text), small counts '<3' in public mode."""
    pairs = {"n_tenders": None, "n_value": "pct_value", "n_estimated": "pct_estimated", "n_bid_data": "pct_bid_data",
             "n_method": "pct_method", "n_category": "pct_category"}
    prepared = group_stats.export_counts(table, pairs, public)
    prepared["group"] = prepared["group"].map(group_label_function(kind))
    names = {"group": t("cov.col_group"), "n_tenders": t("col.n_tenders")}
    for field, header in [("value", "cov.col_value"), ("estimated", "cov.col_estimated"), ("bid_data", "cov.col_bids"),
                          ("method", "cov.col_method"), ("category", "cov.col_category")]:
        names["n_" + field], names["pct_" + field] = f"{t(header)} (n)", f"{t(header)} (%)"
    return rename_for_export(prepared, names)


def show_coverage_block(title: str, caption: str, table: pd.DataFrame, kind: str, public: bool) -> tuple:
    """Shows one coverage table and returns (title, CSV version) for the download."""
    st.subheader(title)
    st.caption(caption)
    shown = coverage_display(table, kind, public)
    show_table(shown, right=tuple(c for c in shown.columns if c != t("cov.col_group")))
    return title, coverage_export(table, kind, public)


def page_coverage(tenders: pd.DataFrame) -> None:
    page_header("coverage", t("cov.title"), t("cov.intro"))
    show_explainer("cov")
    show_term_help("coverage")
    limits = [t("cov.limit_1"), t("cov.limit_2", min_n=MIN_GROUP_SIZE), t("cov.limit_3", n=public_view.SMALL_COUNT)]
    st.markdown(html_parts.note_box(t("cov.limits_title"), limits), unsafe_allow_html=True)
    st.caption(t("cov.reason_line"))
    public = public_view.is_public_mode()
    year = current_year()
    every_year = load_all_years()
    this_year = every_year[every_year["source_year"] == year]

    blocks = [show_coverage_block(t("cov.by_year"), t("cov.by_year_note"),
                                  group_stats.coverage_table(every_year, "source_year"), "source_year", public)]
    for column, title_key in [("cpv_division", "cov.by_division"), ("procurement_method", "cov.by_method")]:
        table = group_stats.coverage_table(this_year, column).sort_values("n_tenders", ascending=False)
        blocks.append(show_coverage_block(t(title_key, year=year), t("cov.group_note", year=year, n=whole(len(this_year)),
                                                                      min_n=MIN_GROUP_SIZE), table, column, public))
    meta = export_meta(t("cov.title"), t("export.period_coverage", year=year, first=YEARS[0], last=YEARS[-1]),
                       t("export.filters_year", year=year), year_line(this_year, public), t("cov.how", min_n=MIN_GROUP_SIZE),
                       limits, public)
    export_button("coverage", year, meta, blocks)


def money(value: float) -> str:
    """12345.6 -> '12 346' (whole euros, Lithuanian spacing)."""
    return lt_number(value, 0)


def value_note_box() -> str:
    return html_parts.note_box(t("vd.limits_title"), [t("vd.limit_1"), t("vd.limit_2"), t("vd.limit_3"),
                                                       t("vd.limit_4", n=public_view.SMALL_COUNT)])


def bin_label(low: float, high: float) -> str:
    """'3 000–10 000 EUR', 'iki 1 000 EUR', 'nuo 10 000 000 EUR'."""
    if low == 0:
        return t("vd.bin_first", high=money(high))
    if high == float("inf"):
        return t("vd.bin_last", low=money(low))
    return t("vd.bin_range", low=money(low), high=money(high))


def value_export(table: pd.DataFrame, kind: str, public: bool) -> pd.DataFrame:
    """The value summary for the CSV: numbers (EUR, whole), statistics empty for a group with too few known values."""
    prepared = group_stats.export_counts(table, {"n_tenders": None, "n_value": "pct_value"}, public)
    prepared["group"] = prepared["group"].map(group_label_function(kind))
    for column in ("p10", "q1", "median", "q3", "p90"):
        prepared[column] = prepared[column].round(0)
    return rename_for_export(prepared, {
        "group": t("cov.col_group"), "n_tenders": t("col.n_tenders"), "n_value": f"{t('cov.col_value')} (n)",
        "pct_value": f"{t('cov.col_value')} (%)", "median": t("vd.col_median"), "q1": t("vd.col_q1"),
        "q3": t("vd.col_q3"), "p10": t("export.col_p10"), "p90": t("export.col_p90")})


def value_table_display(table: pd.DataFrame, kind: str, public: bool) -> pd.DataFrame:
    """Value summary as text. A group with too few known values shows 'maža imtis' instead of the statistics."""
    label = group_label_function(kind)
    small = t("small_sample_short")
    rows = []
    for row in table.itertuples():
        enough = pd.notna(row.median)
        rows.append({
            t("cov.col_group"): label(row.group),
            t("col.n_tenders"): count_text(row.n_tenders, public),
            t("cov.col_value"): group_stats.count_cell(row.n_value, row.pct_value, public, small, whole, pct_text),
            t("vd.col_median"): money(row.median) if enough else small,
            t("vd.col_q1"): money(row.q1) if enough else EMPTY_TEXT,
            t("vd.col_q3"): money(row.q3) if enough else EMPTY_TEXT,
            t("vd.col_p10_p90"): f"{money(row.p10)}–{money(row.p90)}" if enough else EMPTY_TEXT})
    return pd.DataFrame(rows)


def value_box_plot(table: pd.DataFrame, kind: str, public: bool, title: str, subtitle: str) -> str | None:
    """The box plot of the groups that have statistics (None if there are none)."""
    label = group_label_function(kind)
    enough = table[table["median"].notna()]
    if enough.empty:
        return None
    low_power = math.floor(math.log10(enough["p10"].min()))
    high_power = math.ceil(math.log10(enough["p90"].max()))
    ticks = {p: compact_eur(10.0 ** p) for p in range(low_power, high_power + 1)}
    rows = [{"label": label(r.group), "p10": r.p10, "q1": r.q1, "median": r.median, "q3": r.q3, "p90": r.p90,
             "value_text": t("vd.median_text", value=money(r.median)),
             "n_text": t("vd.n_text", n=count_text(r.n_value, public))} for r in enough.itertuples()]
    return html_parts.box_plot(rows, ticks, (t("cov.col_group"), t("vd.head_box"), t("vd.head_n")), title, subtitle,
                               t("vd.box_note"))


def histogram_export(bins: pd.DataFrame, public: bool) -> pd.DataFrame:
    """Histogram bins for the CSV: public mode writes '<3' for a bin with fewer than 3 tenders."""
    shown = pd.DataFrame({t("export.col_from"): bins["low"],
                          t("export.col_to"): bins["high"].map(lambda v: "" if v == float("inf") else v),
                          t("export.col_n"): bins["n"].astype(object)})
    shown.loc[bins["n"].isna(), t("export.col_n")] = f"<{public_view.SMALL_COUNT}"
    return shown


def show_histogram(values: pd.Series, n_tenders: int, public: bool, name: str) -> tuple:
    """Shows the histogram and returns (title, CSV version) for the download."""
    bins = group_stats.histogram(values, hide_below=public_view.SMALL_COUNT if public else 0)
    total = int(values.notna().sum())
    rows = []
    for row in bins.itertuples():
        if pd.isna(row.n):
            rows.append((bin_label(row.low, row.high), None, f"<{public_view.SMALL_COUNT}"))
        else:
            rows.append((bin_label(row.low, row.high), row.n,
                         f"{whole(row.n)} ({pct_text(safe_pct(row.n, total))})"))
    st.markdown(html_parts.count_bars(
        rows, t("vd.hist_title", name=name), t("vd.hist_subtitle"),
        t("vd.hist_foot", n=whole(total), total=whole(n_tenders), pct=pct_text(safe_pct(total, n_tenders)))),
        unsafe_allow_html=True)
    return t("vd.hist_title", name=name), histogram_export(bins, public)


def page_values(tenders: pd.DataFrame) -> None:
    page_header("values", t("vd.title"), t("vd.intro"))
    show_explainer("vd")
    show_term_help("values")
    st.markdown(value_note_box(), unsafe_allow_html=True)
    public = public_view.is_public_mode()
    year = current_year()
    every_year = load_all_years()
    this_year = every_year[every_year["source_year"] == year]

    mode = st.radio(t("vd.mode"), ["within", "between"], format_func=lambda key: t(f"vd.mode_{key}"),
                    horizontal=True, key="vd_mode")
    category_name = display_value("main_category")
    if mode == "within":
        # Default comparison: CPV divisions inside ONE main category (like with like).
        known = this_year.dropna(subset=["main_category", "contract_value_eur"])
        counts = known["main_category"].value_counts()
        categories = [c for c in counts.index if counts[c] >= MIN_GROUP_SIZE]
        if not categories:
            st.info(t("vd.no_category", min_n=MIN_GROUP_SIZE))
            return
        if st.session_state.get("vd_category") not in categories:
            st.session_state.pop("vd_category", None)
        category = st.selectbox(t("vd.category"), categories, format_func=category_name, key="vd_category")
        frame, kind = this_year[this_year["main_category"] == category], "cpv_division"
        title = t("vd.by_division", category=category_name(category), year=year)
        scope_name = category_name(category)
    else:
        frame, kind = this_year, "main_category"
        title = t("vd.by_category", year=year)
        scope_name = t("vd.all_categories")

    table = group_stats.value_summary(frame, kind).sort_values("n_value", ascending=False)
    st.subheader(title)
    st.caption(t("vd.table_note", year=year, n=whole(len(frame)), min_n=MIN_GROUP_SIZE))
    if mode == "between":
        st.warning(t("vd.between_note"))
    shown = value_table_display(table, kind, public)
    show_table(shown, right=tuple(c for c in shown.columns if c != t("cov.col_group")))
    chart = value_box_plot(table, kind, public, t("vd.box_title"), t("vd.box_subtitle", year=year))
    if chart:
        st.markdown(chart, unsafe_allow_html=True)

    # Histogram of one group: the whole selection or one group of the table that has enough known values.
    options = {scope_name: None}
    label = group_label_function(kind)
    for row in table[table["median"].notna()].itertuples():
        options[label(row.group)] = row.group
    if st.session_state.get("vd_hist") not in options:
        st.session_state.pop("vd_hist", None)
    chosen = st.selectbox(t("vd.hist_choose"), list(options), key="vd_hist")
    part = frame if options[chosen] is None else frame[frame[kind] == options[chosen]]
    histogram_block = show_histogram(part["contract_value_eur"], len(part), public, chosen)

    limits = [t("vd.limit_1"), t("vd.limit_2"), t("vd.limit_3"), t("vd.limit_4", n=public_view.SMALL_COUNT)]
    filters = t("export.filters_values", year=year, mode=t(f"vd.mode_{mode}"), scope=scope_name, histogram=chosen)
    meta = export_meta(t("vd.title"), t("export.period_year", year=year), filters, year_line(this_year, public),
                       t("vd.how", min_n=MIN_GROUP_SIZE), limits, public)
    export_button("values", year, meta, [(title, value_export(table, kind, public)), histogram_block])


def single_bid_display(table: pd.DataFrame, label, public: bool) -> pd.DataFrame:
    """Single-bid table as text: group, n, bid-data coverage, number with one bid, share and 95% interval."""
    small = t("small_sample_short")
    rows = []
    for row in table.itertuples():
        masked = bool(getattr(row, "masked", False))
        if pd.notna(row.pct_single):
            share, interval = pct_text(row.pct_single), f"{lt_number(row.low, 1)}–{lt_number(row.high, 1)}"
        else:
            share = interval = f"<{public_view.SMALL_COUNT}" if masked else small
        rows.append({
            t("cov.col_group"): label(row.group),
            t("col.n_tenders"): count_text(row.n_tenders, public),
            t("cov.col_bids"): group_stats.count_cell(row.n_bid_data, row.pct_bid_data, public, small, whole, pct_text),
            t("cmp.col_single"): count_text(row.n_single, public) if row.n_bid_data >= MIN_GROUP_SIZE else EMPTY_TEXT,
            t("cmp.col_share"): share,
            t("yearcmp.col_range"): interval})
    return pd.DataFrame(rows)


def single_bid_plot(table: pd.DataFrame, label, title: str, subtitle: str, intro: str, note: str,
                    direct_groups=(), unplotted: dict | None = None, public: bool = False) -> str:
    """Dot plot of the shares with their 95% intervals. Groups without a share are listed with their reason."""
    unplotted = unplotted or {}
    rows = []
    for row in table.itertuples():
        enough = pd.notna(row.pct_single)
        rows.append({
            "label": label(row.group), "n_text": t("comp.n_text", n=whole_or_text(public_view.small_or_number(row.n_bid_data, public))),
            "direct": row.group in direct_groups, "share": row.pct_single if enough else float("nan"),
            "low": row.low, "high": row.high,
            "value_text": f"{pct_text(row.pct_single)} ({lt_number(row.low, 1)}–{lt_number(row.high, 1)})" if enough else "",
            "small_text": unplotted.get(row.group, t("comp.small_text", min_n=MIN_GROUP_SIZE))})
    return html_parts.dot_plot(rows, (t("cov.col_group"), t("comp.head_share"), t("comp.head_n")),
                               [f"{v}\u00a0%" for v in (0, 25, 50, 75, 100)], title, subtitle, intro, note)


def single_bid_export(table: pd.DataFrame, label, public: bool, notes: dict | None = None) -> pd.DataFrame:
    """The single-bid table for the CSV: numbers, an empty share where there is none, and a note saying why."""
    notes = notes or {}
    prepared = table.copy()
    reasons = []
    for row in prepared.itertuples():
        if row.group in notes:
            reasons.append(notes[row.group])
        elif bool(getattr(row, "masked", False)):
            reasons.append(f"<{public_view.SMALL_COUNT}")
        elif pd.isna(row.pct_single):
            reasons.append(t("small_sample_short"))
        else:
            reasons.append("")
    prepared["note"] = reasons
    prepared.loc[prepared["n_bid_data"] < MIN_GROUP_SIZE, "n_single"] = float("nan")   # same as on the screen
    prepared = group_stats.export_counts(prepared, {"n_tenders": None, "n_bid_data": "pct_bid_data", "n_single": None},
                                         public)
    prepared["group"] = prepared["group"].map(label)
    for column in ("pct_single", "low", "high"):
        prepared[column] = prepared[column].round(1)
    return rename_for_export(prepared, {
        "group": t("cov.col_group"), "n_tenders": t("col.n_tenders"), "n_bid_data": f"{t('cov.col_bids')} (n)",
        "pct_bid_data": f"{t('cov.col_bids')} (%)", "n_single": t("cmp.col_single"),
        "pct_single": f"{t('cmp.col_share')} (%)", "low": t("export.col_low"), "high": t("export.col_high"),
        "note": t("col.note")})


def show_single_bid_block(title: str, caption: str, table: pd.DataFrame, label, public: bool, plot_title: str,
                          plot_note: str, direct_groups=(), unplotted: dict | None = None) -> tuple:
    """Shows a table and its plot; returns (title, CSV version) for the download."""
    st.subheader(title)
    st.caption(caption)
    if public:
        table = group_stats.hide_extreme_counts(table, public_view.SMALL_COUNT)
    shown = single_bid_display(table, label, public)
    show_table(shown, right=tuple(c for c in shown.columns if c != t("cov.col_group")))
    plotted = table[table["pct_single"].notna() | table["group"].isin(list((unplotted or {}).keys()))]
    if plotted["pct_single"].notna().any():
        st.markdown(single_bid_plot(plotted, label, plot_title, t("comp.subtitle"), "", plot_note,
                                    direct_groups, unplotted, public), unsafe_allow_html=True)
    return title, single_bid_export(table, label, public, unplotted)


def page_competition(tenders: pd.DataFrame) -> None:
    page_header("competition", t("cmp.title"), t("cmp.intro"))
    show_explainer("cmp")
    show_term_help("competition")
    st.markdown(html_parts.note_box(t("cmp.limits_title"), [
        t("cmp.limit_1"), t("cmp.limit_2"), t("cmp.limit_3", min_n=MIN_GROUP_SIZE), t("cmp.limit_4"),
        t("cmp.limit_5", n=public_view.SMALL_COUNT)]), unsafe_allow_html=True)
    public = public_view.is_public_mode()
    year = current_year()
    every_year = load_all_years()
    this_year = every_year[every_year["source_year"] == year]
    with_direct = st.toggle(t("cmp.include_direct"), value=False, help=t("cmp.include_direct_help"), key="cmp_direct")

    # 1. CPV divisions (the chosen year)
    table = group_stats.single_bid_table(this_year, "cpv_division", include_direct=with_direct)
    table = table.sort_values("n_bid_data", ascending=False)
    blocks = [show_single_bid_block(t("cmp.by_division", year=year), t("cmp.division_note", year=year, min_n=MIN_GROUP_SIZE),
                                    table, group_label_function("cpv_division"), public, t("cmp.plot_division"),
                                    t("cmp.plot_note"))]

    # 2. procurement methods (the chosen year): every method on its own; direct awards in their own colour
    parts = [("all_competitive", this_year[this_year["procurement_method"] != "direct"]),
             ("open", this_year[this_year["procurement_method"] == "open"]),
             ("selective", this_year[this_year["procurement_method"] == "selective"]),
             ("direct", this_year[this_year["procurement_method"] == "direct"])]
    method_table = pd.concat([group_stats.single_bid_table(part, None).assign(group=key) for key, part in parts],
                             ignore_index=True)
    names = {"all_competitive": t("comp.row_all_competitive"), "open": t("comp.row_open"),
             "selective": t("comp.row_selective"), "direct": t("comp.row_direct")}
    blocks.append(show_single_bid_block(t("cmp.by_method", year=year), t("cmp.method_note"), method_table, names.get,
                                        public, t("cmp.plot_method"), t("comp.plot_note") + " " + t("comp.direct_note"),
                                        direct_groups=("direct",)))

    # 3. years: the not flagged years are compared; a flagged year is listed but not compared
    flagged = [int(y) for y in load_year_table().query("flagged")["year"]]
    year_table = group_stats.single_bid_table(every_year, "source_year", include_direct=with_direct)
    flagged_rows = year_table["group"].isin(flagged)
    year_table.loc[flagged_rows, ["pct_single", "low", "high"]] = float("nan")   # excluded from the comparison
    unplotted = {y: t("cmp.not_comparable") for y in flagged}
    label = group_label_function("source_year")
    st.subheader(t("cmp.by_year"))
    st.caption(t("cmp.year_note", flagged=", ".join(map(str, flagged))))
    shown_table = group_stats.hide_extreme_counts(year_table, public_view.SMALL_COUNT) if public else year_table
    shown = single_bid_display(shown_table, label, public)
    # in the table a flagged year says so instead of 'maža imtis'
    for position, row in enumerate(shown_table.itertuples()):
        if row.group in flagged:
            shown.loc[position, [t("cmp.col_share"), t("yearcmp.col_range")]] = t("cmp.not_comparable")
    show_table(shown, right=tuple(c for c in shown.columns if c != t("cov.col_group")))
    st.markdown(single_bid_plot(shown_table, label, t("cmp.plot_year"), t("comp.subtitle"), "", t("cmp.plot_note"),
                                unplotted=unplotted, public=public), unsafe_allow_html=True)
    blocks.append((t("cmp.by_year"), single_bid_export(shown_table, label, public, unplotted)))

    limits = [t("cmp.limit_1"), t("cmp.limit_2"), t("cmp.limit_3", min_n=MIN_GROUP_SIZE), t("cmp.limit_4"),
              t("cmp.limit_5", n=public_view.SMALL_COUNT)]
    filters = t("export.filters_competition", year=year,
                direct=t("export.direct_included" if with_direct else "export.direct_excluded"))
    meta = export_meta(t("cmp.title"), t("export.period_competition", year=year), filters, year_line(this_year, public),
                       t("cmp.how", min_n=MIN_GROUP_SIZE), limits, public)
    export_button("competition", year, meta, blocks)


# ------------------------------------------------------------------------------ page 5: statistical anomalies

# The signs that make up the "pattern" text of a flagged tender, in the order of the audit rules
# (src/audit_flagged.py). Each has a sentence in ui_texts.py under "anom.sign.<name>".
PATTERN_SIGNS = ["other_currency_or_missing_amount", "database_value_differs_from_raw", "multi_award_different",
                 "same_value_repeated_in_lot", "same_value_in_several_lots", "whole_multiple_of_estimate",
                 "small_value_not_confirmed", "far_from_estimate"]
FLAG_STATUSES = ["unusually_high", "unusually_low"]


def load_anomalies() -> pd.DataFrame | None:
    """LOCAL FULL MODE ONLY: every tender of the years that have anomaly scores (id, status, z, percentile, group, audit pattern).

    Public mode never calls this (the public database has no such rows); a call is a programming error and stops. The check
    is NOT inside the cached function on purpose: a cached result must never be handed out in public mode.
    """
    if public_view.is_public_mode():
        raise RuntimeError("load_anomalies() must not be called in public mode")
    return load_anomaly_rows()


@st.cache_data(show_spinner=t("app.loading"))
def load_anomaly_rows() -> pd.DataFrame | None:
    """The cached part of load_anomalies(). No buyer, no title, no description is selected.

    Returns None when the anomaly tables are not in the database.
    """
    sql = """
        SELECT a.main_ocid, a.source_year, a.status, a.not_scored_reason, a.z_score, a.percentile_in_group,
               a.fold_vs_group_median, a.group_n, a.cpv_division, a.main_category, a.method_class,
               t.contract_value_eur, g.median_eur AS group_median_eur,
               u.audit_class, u.awards_cover_only_some_lots, {signs}
        FROM value_anomalies AS a
        JOIN tenders AS t ON t.main_ocid = a.main_ocid
        LEFT JOIN value_anomaly_groups AS g ON g.cpv_division = a.cpv_division
             AND g.main_category = a.main_category AND g.method_class = a.method_class
        LEFT JOIN value_anomaly_audit AS u ON u.main_ocid = a.main_ocid
    """.format(signs=", ".join(f"u.{name}" for name in PATTERN_SIGNS))
    connection = open_app_database()
    try:
        return pd.read_sql_query(sql, connection)
    except pd.errors.DatabaseError:   # a table is missing: the anomaly scripts were not run
        return None
    finally:
        connection.close()


@st.cache_data
def load_anomaly_groups(public: bool) -> pd.DataFrame:
    """The usable groups (at least MIN_GROUP_SIZE tenders with a value) with their median.

    Public mode: only group, size and median (the public database has no bounds or spread). Local mode: also the bounds and spread.
    """
    sql = ("SELECT cpv_division, main_category, method_class, n_with_value, median_eur FROM value_anomaly_groups "
           "ORDER BY n_with_value DESC, cpv_division, main_category, method_class") if public else (
          "SELECT cpv_division, main_category, method_class, n_with_value, median_eur, low_threshold_eur, "
          "high_threshold_eur, robust_sigma_log10 FROM value_anomaly_groups WHERE usable = 1 "
          "ORDER BY n_with_value DESC, cpv_division, main_category, method_class")
    connection = open_app_database()
    try:
        return pd.read_sql_query(sql, connection)
    finally:
        connection.close()


SUMMARY_TABLES = ["totals", "by_year", "by_class", "by_group", "by_method"]


@st.cache_data(show_spinner=t("app.loading"))
def load_anomaly_summary(public: bool) -> dict | None:
    """The numbers behind the anomalies page: totals, by_year, by_class, by_group, by_method, groups, years.

    Public mode: read from the ready-made tables of the public database (small counts already "<3").
    Local mode: computed from the rows of the full database (exact numbers). None when the tables are missing.
    """
    groups = load_anomaly_groups(public)
    if public:
        connection = open_app_database()
        try:
            summary = {name: pd.read_sql_query(f"SELECT * FROM public_anomaly_{name}", connection) for name in SUMMARY_TABLES}
        except pd.errors.DatabaseError:
            return None
        finally:
            connection.close()
    else:
        rows = load_anomalies()
        if rows is None:
            return None
        summary = public_view.build_summary(rows, groups)
    summary["groups"] = groups
    summary["years"] = sorted(int(y) for y in summary["totals"]["scope_year"] if y > 0)
    return summary


def group_text(row: pd.Series) -> str:
    """'33 – Medicinos įranga ... · prekės · konkurencinis (atviras / ribotas)'."""
    return " · ".join([division_label(row["cpv_division"]), display_value("main_category")(row["main_category"]),
                       display_value("method_class")(row["method_class"])])


def pattern_text(row: pd.Series) -> str:
    """The sentences of the audit signs that apply to a tender, joined with '; ' (empty when none applies)."""
    return "; ".join(t(f"anom.sign.{name}") for name in PATTERN_SIGNS if row[name] == 1)


def anomaly_table(part: pd.DataFrame, with_pattern: bool, text_numbers: bool) -> pd.DataFrame:
    """The rows to show (or download): ids and numbers only. Ordered by year and id (an order, not a ranking)."""
    part = part.sort_values(["source_year", "main_ocid"])
    shown = pd.DataFrame({
        "main_ocid": part["main_ocid"], "source_year": part["source_year"].astype(str),
        "status": part["status"].map(lambda s: value_label("status", s)),
        "contract_value_eur": part["contract_value_eur"], "group_median_eur": part["group_median_eur"],
        "fold_vs_group_median": part["fold_vs_group_median"], "percentile_in_group": part["percentile_in_group"],
        "z_score": part["z_score"], "group_n": part["group_n"].astype("float"),
        "group": part.apply(group_text, axis=1),
    })
    if with_pattern:
        shown["pattern"] = part.apply(pattern_text, axis=1)
    shown["note"] = part["awards_cover_only_some_lots"].map(
        lambda flag: t("anom.note_only_some_lots") if flag == 1 else "")
    return readable(shown.reset_index(drop=True), text_numbers=text_numbers)


def page_anomalies(tenders: pd.DataFrame) -> None:
    page_header("anomalies", t("anom.title"), t("anom.intro"))
    show_term_help("anomalies")
    year = current_year()

    year_row = load_year_table().set_index("year").loc[year]
    public = public_view.is_public_mode()
    summary = load_anomaly_summary(public)
    if summary is None:
        st.info(t("anom.no_tables"))
        return
    first, last = summary["years"][0], summary["years"][-1]
    if bool(year_row["flagged"]) or year not in summary["years"]:
        st.info(t("anom.notice_flagged", year=year, first=first, last=last))   # a flagged year: notice only
        return

    all_years = st.toggle(t("anom.all_years", first=first, last=last), value=False, help=t("anom.all_years_help"))
    scope = 0 if all_years else year                                  # scope 0 = all years together
    totals = summary["totals"].set_index("scope_year")
    row, every = totals.loc[scope], totals.loc[0]
    n, scored, high, low = int(row["n_tenders"]), int(row["n_scored"]), int(row["n_high"]), int(row["n_low"])
    n_value = n - int(row["n_no_value"])
    groups = summary["groups"]

    # One plain sentence with the real numbers comes first.
    period = f"{first}–{last} m. kartu" if all_years else f"{year} m."
    st.markdown(t("anom.summary", period=period, scored=whole(scored), flagged=whole(high + low),
                  pct=pct_text(safe_pct(high + low, scored)), high=whole(high), low=whole(low)))
    # The limits box stays open and visible; only the method description is folded.
    st.warning(f"**{t('anom.limits_title')}**\n\n" + t(
        "anom.limits", n_value=whole(n_value), n=whole(n), pct_value=pct_text(safe_pct(n_value, n)),
        scored=whole(scored)))
    with st.expander(t("anom.method_title")):
        st.markdown(t("anom.method", min_n=MIN_GROUP_SIZE, groups=len(groups), first=first, last=last,
                      z=lt_number(Z_THRESHOLD, 1)))

    scored_help = t("anom.card_scored_help", min_n=MIN_GROUP_SIZE, no_value=whole(row["n_no_value"]),
                    category=whole(row["n_missing_category"]), method=whole(row["n_missing_method"]),
                    small=whole(row["n_small_group"]))
    st.markdown(html_parts.kpi_cards([
        {"label": t("anom.card_with_value"), "value": whole(n_value),
         "help": t("anom.card_with_value_help", n_value=whole(n_value), n=whole(n)),
         "foot": t("summary.foot_of", n=whole(n_value), total=whole(n))},
        {"label": t("anom.card_scored"), "value": whole(scored), "help": scored_help,
         "foot": t("anom.foot_share_value", pct=pct_text(safe_pct(scored, n_value)))},
        {"label": t("anom.card_high"), "value": whole(high), "help": t("anom.card_share_help"),
         "foot": t("anom.foot_share_scored", pct=pct_text(safe_pct(high, scored)))},
        {"label": t("anom.card_low"), "value": whole(low), "help": t("anom.card_share_help"),
         "foot": t("anom.foot_share_scored", pct=pct_text(safe_pct(low, scored)))},
    ]), unsafe_allow_html=True)
    flagged_all = int(every["n_high"] + every["n_low"])
    st.caption(t("anom.totals", first=first, last=last, scored=whole(every["n_scored"]), flagged=whole(flagged_all),
                 pct=pct_text(safe_pct(flagged_all, int(every["n_scored"]))),
                 high=whole(every["n_high"]), low=whole(every["n_low"])))

    if public:
        st.info(t("anom.public_note"))   # why there are no tender rows here (above the tables, so it is seen first)
    show_aggregates(summary, scope, public)
    if not public:                        # local full mode: the tender-level tables need the rows of the full database
        rows = load_anomalies()
        part = rows if all_years else rows[rows["source_year"] == year]
        show_tender_tables(part[part["status"].isin(FLAG_STATUSES)], groups, first, last, year, all_years)


def show_aggregates(summary: dict, scope: int, public: bool) -> None:
    """The counts: by year, audit class, group and method. Shown in both modes. No tender id, no tender row.

    Public mode: the tables come from the public database with every count below 3 already written as "<3" (and the share of
    a year row with a hidden count as an en dash). The group table has no lower / upper bound. Local mode: exact numbers.
    """
    st.subheader(t("anom.agg_title"))
    if public:
        st.caption(t("anom.small_counts_note", n=public_view.SMALL_COUNT))
    for title, note, table in [
            ("anom.agg_year_title", "anom.agg_year_note", summary["by_year"]),
            ("anom.agg_class_title", "anom.agg_class_note", public_view.scope_table(summary["by_class"], scope)),
            ("anom.agg_group_title", "anom.agg_group_note", public_view.scope_table(summary["by_group"], scope)),
            ("anom.agg_method_title", "anom.agg_method_note", public_view.scope_table(summary["by_method"], scope))]:
        st.markdown(f"**{t(title)}**")
        st.caption(t(note))
        if table.empty:
            st.write(t("anom.empty"))
        else:
            show_table(readable(table, short_cpv=True))
    groups = summary["groups"]
    with st.expander(t("anom.groups_title", n=len(groups), min_n=MIN_GROUP_SIZE)):
        note_key = "anom.groups_note_public" if public else "anom.groups_note"
        st.caption(t(note_key, first=summary["years"][0], last=summary["years"][-1]))
        show_table(readable(groups, short_cpv=True))


def show_tender_tables(flagged: pd.DataFrame, groups: pd.DataFrame, first: int, last: int, year: int,
                       all_years: bool) -> None:
    """Local full view only (PUBLIC_MODE=0): one row per flagged tender (ids and numbers) and the CSV download."""
    st.info(t("anom.local_note"))
    has_pattern = flagged[PATTERN_SIGNS].eq(1).any(axis=1)
    st.caption(t("anom.order_note"))
    # Two separate tables: tenders whose raw rows show no data-quality pattern, and those that do.
    for title, note, rows, with_pattern in [
            ("anom.table_ok_title", "anom.table_ok_note", flagged[~has_pattern], False),
            ("anom.table_dq_title", "anom.table_dq_note", flagged[has_pattern], True)]:
        st.subheader(t(title, n=whole(len(rows))))
        st.caption(t(note))
        if rows.empty:
            st.write(t("anom.empty"))
        else:
            show_table(anomaly_table(rows, with_pattern, True),
                       right=(t("col.fold_vs_group_median"),))

    if not flagged.empty:
        years_text = f"{first}-{last}" if all_years else str(year)
        st.download_button(t("anom.download"), data=csv_bytes(anomaly_table(flagged, True, False)),
                           file_name=t("anom.download_name", years=years_text), mime="text/csv",
                           help=t("search.download_help"))


# ------------------------------------------------------------------------------ pages 6 and 7: documents

RELATIVE_LINK = re.compile(r"\[([^\]]+)\]\((?!https?://|#)[^)]*\)")  # [text](file.md) -> text (the link would not work here)


@st.cache_data
def load_document(filename: str) -> str | None:
    """The text of docs/<filename>, or None when it does not exist. Read only."""
    path = PROJECT_DIR / "docs" / filename
    return path.read_text(encoding="utf-8") if path.exists() else None


def split_sections(text: str) -> tuple[str, list]:
    """Split a markdown document at its '## ' headings: (text before the first one, [(heading, body), ...])."""
    intro, sections, in_code = [], [], False
    for line in text.splitlines():
        if line.startswith("```"):
            in_code = not in_code
        if line.startswith("## ") and not in_code:
            sections.append((line[3:].strip(), []))
        elif sections:
            sections[-1][1].append(line)
        else:
            intro.append(line)
    return "\n".join(intro), [(heading, "\n".join(body)) for heading, body in sections]


# The key sections of each document (start of the heading), shown first and in this order.
# All other sections go into one folded block at the bottom.
KEY_SECTIONS = {
    # Sources: where the data is from + licence, coverage, one main cleaning rule, what was not checked.
    "sources": ["Datasets used", "OpenTender Lithuania", "Several years: registry facts", "Contract value rule", "Notes"],
    # Methodology: every numbered section of docs/methodology_lt.md.
    # (the Lithuanian document is shown whole: all eight sections, in order, none folded away)
    "methodology": ["1. ", "2. ", "3. ", "4. ", "5. ", "6. ", "7. ", "8. "],
}


def page_document(key: str, filename: str, open_first: int, translated: bool = False) -> None:
    """Show a project document read-only. An English-only document gets a Lithuanian summary and a notice first;
    a document that is already in Lithuanian (translated=True) is shown as it is. The key sections come first as
    expanders, everything else is folded at the bottom."""
    page_header(key, t(f"{key}.title"), t(f"{key}.intro"))
    text = load_document(filename)
    if text is None:
        st.error(t("doc.missing", file=filename))
        return
    if not translated:
        st.info(t("doc.english_only", file=f"docs/{filename}"))
        with st.container(border=True):
            st.markdown(f"**{t('doc.summary_title')}**")
            st.markdown(t(f"{key}.summary"))
    intro, sections = split_sections(RELATIVE_LINK.sub(r"\1", text))
    if not translated:
        st.subheader(t("doc.full_title"))
    st.markdown(intro.split("\n", 1)[1] if intro.startswith("# ") else intro)  # without the "# Title" line
    key_sections = [next((s for s in sections if s[0].startswith(start)), None) for start in KEY_SECTIONS[key]]
    key_sections = [s for s in key_sections if s is not None]
    other_sections = [s for s in sections if s not in key_sections]
    for number, (heading, body) in enumerate(key_sections):
        with st.expander(heading, expanded=number < open_first):
            st.markdown(body)
    if other_sections:
        with st.expander(t(f"{key}.log_title", n=len(other_sections))):
            st.caption(t(f"{key}.log_note"))
            for heading, body in other_sections:
                st.markdown(f"---\n**{heading}**")
                st.markdown(body)


def page_methodology(tenders: pd.DataFrame) -> None:
    page_document("methodology", "methodology_lt.md", open_first=0, translated=True)


def page_sources(tenders: pd.DataFrame) -> None:
    page_document("sources", "data_sources.md", open_first=2)


# ------------------------------------------------------------------------------ package C: buyer timeline


@st.cache_data(show_spinner=t("app.loading"))
def load_buyer_history(buyer_id: str) -> pd.DataFrame:
    """All years of ONE buyer: only the columns that are counted. No tender id, title or description."""
    sql = """
        SELECT source_year, record_date, cpv_division, procurement_method, main_category,
               contract_value_eur, estimated_value_eur, bids_status
        FROM tenders WHERE buyer_id = ?
    """
    connection = open_app_database()
    try:
        frame = pd.read_sql_query(sql, connection, params=(buyer_id,))
    finally:
        connection.close()
    frame["procurement_method"] = frame["procurement_method"].fillna(MISSING_LABEL)
    return frame


def composition_label(kind: str):
    """Display text of a group of a composition table: a method / CPV division, 'other' or 'missing'."""
    base = group_label_function(kind)

    def label(group: str) -> str:
        if group == trend_stats.OTHER:
            return t("bh.other")
        if group in ("missing", MISSING_LABEL):
            return t("app.missing_value_label")
        return base(group)
    return label


def composition_display(long: pd.DataFrame, kind: str, public: bool) -> pd.DataFrame:
    """Rows = groups (largest first, 'other' last), columns = years, cells = 'n (share)'."""
    year_label = group_label_function("source_year")
    label = composition_label(kind)
    totals = long.groupby("group")["n"].sum().sort_values(ascending=False)
    order = [g for g in totals.index if g != trend_stats.OTHER] + ([trend_stats.OTHER] if trend_stats.OTHER in totals.index else [])
    cells = long.set_index(["group", "year"])
    rows = []
    for group in order:
        row = {t("cov.col_group"): label(group)}
        for year in sorted(long["year"].unique()):
            cell = cells.loc[(group, year)]
            row[year_label(year)] = count_with_share(int(cell["n"]), cell["pct"], public)
        rows.append(row)
    return pd.DataFrame(rows)


def composition_export(long: pd.DataFrame, kind: str, public: bool) -> pd.DataFrame:
    """The composition for the CSV, one row per (group, year); small counts '<3' in public mode."""
    prepared = group_stats.export_counts(long, {"n": "pct", "n_year": None}, public)
    prepared["group"] = prepared["group"].map(composition_label(kind))
    prepared["year"] = prepared["year"].map(group_label_function("source_year"))
    return rename_for_export(prepared, {"group": t("cov.col_group"), "year": t("bh.col_year"), "n": t("col.n_tenders"),
                                        "pct": t("bh.col_share"), "n_year": t("bh.col_year_total")})


def history_display(summary: pd.DataFrame, public: bool) -> pd.DataFrame:
    year_label = group_label_function("source_year")
    summary = public_view.mask_year_values(summary, public)   # a year value from < 10 valued tenders becomes NaN
    rows = []
    for row in summary.itertuples():
        rows.append({
            t("bh.col_year"): year_label(row.year),
            t("col.n_tenders"): count_text(row.n_tenders, public),
            t("cov.col_value"): count_with_share(row.n_value, row.pct_value, public),
            t("bh.col_known"): EMPTY_TEXT if pd.isna(row.known_value_eur) else money(row.known_value_eur),
            t("cov.col_bids"): count_with_share(row.n_bid_data, row.pct_bid_data, public)})
    return pd.DataFrame(rows)


def history_export(summary: pd.DataFrame, public: bool) -> pd.DataFrame:
    prepared = public_view.mask_year_values(summary, public)
    prepared["known_value_eur"] = prepared["known_value_eur"].round(0)
    prepared = group_stats.export_counts(prepared, {"n_tenders": None, "n_value": "pct_value", "n_bid_data": "pct_bid_data"},
                                         public)
    prepared["year"] = prepared["year"].map(group_label_function("source_year"))
    return rename_for_export(prepared, {
        "year": t("bh.col_year"), "n_tenders": t("col.n_tenders"), "n_value": f"{t('cov.col_value')} (n)",
        "pct_value": f"{t('cov.col_value')} (%)", "known_value_eur": t("bh.col_known"),
        "n_bid_data": f"{t('cov.col_bids')} (n)", "pct_bid_data": f"{t('cov.col_bids')} (%)"})


@st.cache_data(show_spinner=t("app.loading"))
def load_buyer_names(buyer_id: str) -> pd.DataFrame:
    """The name of ONE buyer_id in each year's source file. The table is also in the public database."""
    connection = open_app_database()
    try:
        return pd.read_sql_query("SELECT source_year, buyer_name FROM buyer_names_by_year WHERE buyer_id = ?",
                                 connection, params=(buyer_id,))
    finally:
        connection.close()


def value_bars(summary: pd.DataFrame, flagged: list, public: bool) -> list:
    """(label, thousand EUR) per year for the bar chart. A year without a known value (or, public mode, with < 10) gets no bar."""
    bars = []
    for row in public_view.mask_year_values(summary, public).itertuples():
        bars.append((f"{row.year}*" if row.year in flagged else str(row.year),
                     0 if pd.isna(row.known_value_eur) else row.known_value_eur / 1000))
    return bars


def value_coverage_line(summary: pd.DataFrame, public: bool) -> str:
    """'2020: 45 iš 60; 2021: ...' - how many of each year's tenders have a contract value (the coverage of the chart)."""
    items = [f"{row.year}: {count_text(row.n_value, public)} {t('bh.value_of')} {count_text(row.n_tenders, public)}"
             for row in summary.itertuples()]
    return t("bh.value_coverage", items="; ".join(items))


def portfolio_display(table: pd.DataFrame, public: bool) -> pd.DataFrame:
    """The portfolio as on-screen text. Hidden values (NaN) show as a dash."""
    label = composition_label("cpv_division")
    rows = []
    for row in table.itertuples():
        rows.append({
            t("cov.col_group"): label(row.group),
            t("pf.col_n"): count_with_share(row.n_tenders, row.pct_tenders, public),
            t("pf.col_value_n"): count_with_share(row.n_value, row.pct_with_value, public),
            t("pf.col_value"): EMPTY_TEXT if pd.isna(row.value_eur) else money(row.value_eur),
            t("pf.col_share"): EMPTY_TEXT if pd.isna(row.pct_of_known_value) else pct_text(row.pct_of_known_value)})
    return pd.DataFrame(rows)


def portfolio_export(table: pd.DataFrame, public: bool) -> pd.DataFrame:
    """The portfolio for the CSV: numbers, small counts '<3' in public mode (their shares are left empty)."""
    prepared = group_stats.export_counts(table, {"n_tenders": "pct_tenders", "n_value": "pct_with_value"}, public)
    prepared["value_eur"] = prepared["value_eur"].round(0)
    prepared["pct_of_known_value"] = prepared["pct_of_known_value"].round(1)
    prepared["group"] = prepared["group"].map(composition_label("cpv_division"))
    return rename_for_export(prepared, {
        "group": t("cov.col_group"), "n_tenders": t("col.n_tenders"), "pct_tenders": t("pf.col_n") + " (%)",
        "n_value": t("pf.col_value_n") + " (n)", "pct_with_value": t("pf.col_value_n") + " (%)",
        "value_eur": t("pf.col_value"), "pct_of_known_value": t("pf.col_share")})


def show_buyer_portfolio(buyer_id: str, history: pd.DataFrame, flagged: list, public: bool) -> list:
    """The CPV portfolio of the buyer over the not-flagged years. Returns the CSV blocks (empty when nothing is shown).

    A buyer_id that has different names in different years gets a warning and NO portfolio.
    """
    years = [year for year in YEARS if year not in flagged]
    st.markdown(f"**{t('pf.title')}**")
    st.caption(t("pf.period", first=years[0], last=years[-1], flagged=", ".join(map(str, flagged))))

    changed = trend_stats.names_changed_across_years(load_buyer_names(buyer_id), years)
    if not changed.empty:
        st.warning(t("pf.names_changed"))
        show_table(pd.DataFrame({t("bh.col_year"): changed["source_year"].map(str), t("pf.col_name"): changed["buyer_name"]}))
        return []

    min_n = trend_stats.PORTFOLIO_MIN_TENDERS
    totals = trend_stats.portfolio_totals(history, years)
    if totals["n_tenders"] < min_n:
        st.info(t("pf.too_small", first=years[0], last=years[-1], min_n=min_n))
        return []
    hide_total = pd.isna(totals["value_eur"]) or (public and totals["n_value"] < public_view.VALUE_MIN_TENDERS)
    st.caption(t("pf.totals", n=count_text(totals["n_tenders"], public), n_value=count_text(totals["n_value"], public),
                 value=EMPTY_TEXT if hide_total else money(totals["value_eur"])))

    tabs = st.tabs([t("pf.tab_count"), t("pf.tab_value")])
    for tab, sort_by in zip(tabs, ["n_tenders", "value_eur"]):
        table = trend_stats.portfolio_by_division(history, years, sort_by=sort_by)
        with tab:
            shown = portfolio_display(table, public)
            show_table(shown, right=tuple(c for c in shown.columns if c != t("cov.col_group")))
            st.caption(t("pf.denominator_note"))
            st.caption(t("pf.small_note", min_n=min_n))
    return [(t("pf.title"), portfolio_export(trend_stats.portfolio_by_division(history, years), public))]


def show_buyer_history(buyer_id: str, buyer_label: str) -> None:
    """Package C item 1: the chosen buyer over 2020-2024: counts, known value, method and CPV composition."""
    st.divider()
    st.subheader(t("bh.title"))
    st.caption(t("bh.intro"))
    show_explainer("bh")
    st.markdown(html_parts.note_box(t("bh.limits_title"), [
        t("bh.limit_1"), t("bh.limit_2", min_n=MIN_GROUP_SIZE), t("bh.limit_3", n=public_view.SMALL_COUNT)]),
        unsafe_allow_html=True)
    public = public_view.is_public_mode()
    history = load_buyer_history(buyer_id)
    years = list(YEARS)
    flagged = [int(y) for y in load_year_table().query("flagged")["year"]]

    summary = trend_stats.year_summary(history, years)
    st.markdown(f"**{t('bh.by_year')}**")
    shown = history_display(summary, public)
    show_table(shown, right=tuple(c for c in shown.columns if c != t("bh.col_year")))
    bars = [(f"{row.year}*" if row.year in flagged else str(row.year),
             0 if public and row.n_tenders < public_view.SMALL_COUNT else row.n_tenders) for row in summary.itertuples()]
    st.markdown(html_parts.bar_chart(bars, t("bh.chart_title"), t("bh.chart_subtitle", flagged=", ".join(map(str, flagged)))),
                unsafe_allow_html=True)
    st.caption(t("bh.by_year_note", flagged=", ".join(map(str, flagged))))
    st.markdown(html_parts.bar_chart(value_bars(summary, flagged, public), t("bh.value_chart_title"),
                                     t("bh.value_chart_subtitle", flagged=", ".join(map(str, flagged)))),
                unsafe_allow_html=True)
    st.caption(value_coverage_line(summary, public))
    st.caption(t("bh.value_chart_note", n=public_view.VALUE_MIN_TENDERS, flagged=", ".join(map(str, flagged))))

    blocks = [(t("bh.by_year"), history_export(summary, public))]
    for column, kind, title_key, top in [("procurement_method", "procurement_method", "bh.method_title", None),
                                         ("cpv_division", "cpv_division", "bh.cpv_title", BUYER_TOP_DIVISIONS)]:
        long = trend_stats.composition_by_year(history, column, years, top=top)
        st.markdown(f"**{t(title_key)}**")
        shown = composition_display(long, kind, public)
        show_table(shown, right=tuple(c for c in shown.columns if c != t("cov.col_group")))
        blocks.append((t(title_key), composition_export(long, kind, public)))
    st.caption(t("bh.composition_note", min_n=MIN_GROUP_SIZE))
    st.info(t("bh.change_note"))
    blocks += show_buyer_portfolio(buyer_id, history, flagged, public)

    limits = [t("bh.limit_1"), t("bh.limit_2", min_n=MIN_GROUP_SIZE), t("bh.limit_3", n=public_view.SMALL_COUNT)]
    meta = export_meta(t("bh.title"), t("export.period_buyer", first=years[0], last=years[-1]),
                       t("export.filters_buyer", buyer=buyer_label),
                       t("export.n_line_buyer", n=whole(len(history))), t("bh.how", min_n=MIN_GROUP_SIZE), limits, public)
    export_button("buyer", current_year(), meta, blocks)


# ------------------------------------------------------------------------------ package C: seasonality


def seasonality_display(table: pd.DataFrame, public: bool) -> pd.DataFrame:
    """Rows = months (and a total row), columns = years, cells = 'n (share of the year)'."""
    names = t("month.abbr").split("|")
    year_label = group_label_function("source_year")
    cells = table.set_index(["month", "year"])
    years = sorted(table["year"].unique())
    rows = []
    for month in range(1, 13):
        row = {t("sea.col_month"): names[month - 1]}
        for year in years:
            cell = cells.loc[(month, year)]
            row[year_label(year)] = count_with_share(int(cell["n"]), cell["pct"], public)
        rows.append(row)
    total = {t("sea.col_month"): t("sea.total")}
    for year in years:
        total[year_label(year)] = count_text(int(cells.loc[(1, year), "n_year"]), public)
    rows.append(total)
    return pd.DataFrame(rows)


def seasonality_export(table: pd.DataFrame, public: bool) -> pd.DataFrame:
    prepared = group_stats.export_counts(table, {"n": "pct", "n_year": None}, public)
    names = t("month.abbr").split("|")
    prepared["month"] = prepared["month"].map(lambda m: names[int(m) - 1])
    prepared["year"] = prepared["year"].map(group_label_function("source_year"))
    return rename_for_export(prepared, {"year": t("bh.col_year"), "month": t("sea.col_month"), "n": t("col.n_tenders"),
                                        "pct": t("sea.col_share"), "n_year": t("sea.col_year_total")})


def page_seasonality(tenders: pd.DataFrame) -> None:
    page_header("seasonality", t("sea.title"), t("sea.intro"))
    show_explainer("sea")
    show_term_help("seasonality")
    st.markdown(html_parts.note_box(t("sea.limits_title"), [
        t("sea.limit_1"), t("sea.limit_2", min_n=MIN_GROUP_SIZE), t("sea.limit_3", n=public_view.SMALL_COUNT),
        t("sea.limit_4")]), unsafe_allow_html=True)
    public = public_view.is_public_mode()
    year = current_year()
    every_year = load_all_years()
    flagged = [int(y) for y in load_year_table().query("flagged")["year"]]

    divisions = sorted(every_year["cpv_division"].dropna().unique())
    for key, options in (("sea_division", divisions), ("sea_method", METHOD_CODES)):
        if st.session_state.get(key) not in options:
            st.session_state.pop(key, None)
    left, right = st.columns(2)
    division = left.selectbox(t("sea.division"), divisions, index=None, placeholder=t("sea.all"),
                              format_func=division_label, key="sea_division")
    method = right.selectbox(t("sea.method"), METHOD_CODES, index=None, placeholder=t("sea.all"),
                             format_func=display_value("procurement_method"), key="sea_method")
    selected = every_year
    if division is not None:
        selected = selected[selected["cpv_division"] == division]
    if method is not None:
        selected = selected[selected["procurement_method"] == method]
    this_year = selected[selected["source_year"] == year]
    all_this_year = every_year[every_year["source_year"] == year]

    table = trend_stats.monthly_table(selected, list(YEARS))
    n_year = len(this_year)
    with_date = int(pd.to_datetime(this_year["record_date"], errors="coerce").notna().sum())
    st.caption(t("sea.n_line", year=year, n=count_text(n_year, public), total=whole(len(all_this_year)),
                 pct=pct_text(safe_pct(n_year, len(all_this_year))), dated=count_with_share(with_date, safe_pct(with_date, n_year), public)))
    if n_year < MIN_GROUP_SIZE:
        st.warning(t("sea.small", n=count_text(n_year, public), min_n=MIN_GROUP_SIZE))

    names = t("month.abbr").split("|")
    this_table = table[table["year"] == year].sort_values("month")
    bars = [(names[int(row.month) - 1], 0 if public and row.n < public_view.SMALL_COUNT else int(row.n))
            for row in this_table.itertuples()]
    st.markdown(html_parts.bar_chart(bars, t("sea.chart_title"), t("sea.chart_subtitle", year=year)), unsafe_allow_html=True)

    st.subheader(t("sea.table_title"))
    st.caption(t("sea.table_note", min_n=MIN_GROUP_SIZE, flagged=", ".join(map(str, flagged))))
    shown = seasonality_display(table, public)
    show_table(shown, right=tuple(c for c in shown.columns if c != t("sea.col_month")))
    st.info(t("sea.not_motives"))

    division_text = division_label(division) if division is not None else t("sea.all")
    method_text = display_value("procurement_method")(method) if method is not None else t("sea.all")
    limits = [t("sea.limit_1"), t("sea.limit_2", min_n=MIN_GROUP_SIZE), t("sea.limit_3", n=public_view.SMALL_COUNT),
              t("sea.limit_4")]
    meta = export_meta(t("sea.title"), t("export.period_all", first=YEARS[0], last=YEARS[-1]),
                       t("export.filters_seasonality", year=year, division=division_text, method=method_text),
                       year_line(all_this_year, public), t("sea.how", min_n=MIN_GROUP_SIZE), limits, public)
    export_button("seasonality", year, meta, [(t("sea.table_title"), seasonality_export(table, public))])


# ------------------------------------------------------------------------------ package C: estimated vs contract value


def signed_pct(value: float) -> str:
    """12.3 -> '+12,3 %'; -5 -> '−5,0 %' (the sign is always written, so the direction is clear)."""
    if pd.isna(value):
        return EMPTY_TEXT
    value = round(float(value), 1)          # a value that rounds to 0,0 gets no sign
    sign = "+" if value > 0 else ("−" if value < 0 else "")
    return f"{sign}{lt_number(abs(value), 1)}\u00a0%"


def band_label(low: float, high: float) -> str:
    """Text of one band of the percentage difference ('contract value lower by 5-20 %')."""
    if low == -math.inf:
        return t("est.band_down_open", a=lt_number(abs(high), 0))
    if high == math.inf:
        return t("est.band_up_open", a=lt_number(low, 0))
    if low < 0 and high <= 0:
        return t("est.band_down", a=lt_number(abs(high), 0), b=lt_number(abs(low), 0))
    if low < 0 < high:
        return t("est.band_equal", a=lt_number(high, 0))
    return t("est.band_up", a=lt_number(low, 0), b=lt_number(high, 0))


def edge_text(value: float) -> str:
    """100 -> '100', 3162 -> '3 tūkst.', 1e6 -> '1 mln.' (short, for the axes of the grid)."""
    if value >= 1_000_000:
        return f"{lt_number(value / 1_000_000, 0 if value >= 10_000_000 else 1)} {t('units.million')}".replace(",0 ", " ")
    if value >= 1_000:
        return f"{lt_number(value / 1_000, 0)} {t('units.thousand')}"
    return lt_number(value, 0)


def estimate_group_table(this_year: pd.DataFrame, pairs: pd.DataFrame, column: str) -> pd.DataFrame:
    """Per group: tenders (n), tenders with both values (n and share), median and quartiles of the percentage difference."""
    summary = trend_stats.difference_summary(pairs, column).set_index("group")
    sizes = this_year[column].fillna(MISSING_LABEL).value_counts()
    rows = []
    for group, n_tenders in sizes.items():
        n_pairs = int(summary["n_pairs"].get(group, 0))
        rows.append({"group": group, "n_tenders": int(n_tenders), "n_pairs": n_pairs,
                     "pct_pairs": safe_pct(n_pairs, n_tenders) if n_tenders >= MIN_GROUP_SIZE else float("nan"),
                     "median": summary["median"].get(group, float("nan")), "q1": summary["q1"].get(group, float("nan")),
                     "q3": summary["q3"].get(group, float("nan"))})
    return pd.DataFrame(rows)


def estimate_group_display(table: pd.DataFrame, kind: str, public: bool) -> pd.DataFrame:
    label = group_label_function(kind)
    small = t("small_sample_short")
    rows = []
    for row in table.itertuples():
        enough = pd.notna(row.median)
        rows.append({
            t("cov.col_group"): label(row.group), t("col.n_tenders"): count_text(row.n_tenders, public),
            t("est.col_pairs"): count_with_share(row.n_pairs, row.pct_pairs, public),
            t("est.col_median"): signed_pct(row.median) if enough else (small if row.n_pairs else EMPTY_TEXT),
            t("est.col_q1"): signed_pct(row.q1) if enough else EMPTY_TEXT,
            t("est.col_q3"): signed_pct(row.q3) if enough else EMPTY_TEXT})
    return pd.DataFrame(rows)


def estimate_group_export(table: pd.DataFrame, kind: str, public: bool) -> pd.DataFrame:
    prepared = group_stats.export_counts(table, {"n_tenders": None, "n_pairs": "pct_pairs"}, public)
    prepared["group"] = prepared["group"].map(group_label_function(kind))
    for column in ("median", "q1", "q3"):
        prepared[column] = prepared[column].round(1)
    return rename_for_export(prepared, {
        "group": t("cov.col_group"), "n_tenders": t("col.n_tenders"), "n_pairs": f"{t('est.col_pairs')} (n)",
        "pct_pairs": f"{t('est.col_pairs')} (%)", "median": f"{t('est.col_median')} (%)", "q1": f"{t('est.col_q1')} (%)",
        "q3": f"{t('est.col_q3')} (%)"})


def page_estimates(tenders: pd.DataFrame) -> None:
    page_header("estimates", t("est.title"), t("est.intro"))
    show_explainer("est")
    show_term_help("estimates")
    st.markdown(html_parts.note_box(t("est.limits_title"), [
        t("est.limit_1"), t("est.limit_2"), t("est.limit_3", min_n=MIN_GROUP_SIZE), t("est.limit_4", n=public_view.SMALL_COUNT)]),
        unsafe_allow_html=True)
    public = public_view.is_public_mode()
    year = current_year()
    this_year = load_all_years().query("source_year == @year").copy()
    this_year["procurement_method"] = this_year["procurement_method"].fillna(MISSING_LABEL)
    pairs = trend_stats.estimate_pairs(this_year)
    n_all, n_pairs = len(this_year), len(pairs)
    n_contract, n_estimated = int(this_year["contract_value_eur"].notna().sum()), int(this_year["estimated_value_eur"].notna().sum())
    st.caption(t("est.n_line", year=year, pairs=count_text(n_pairs, public), total=whole(n_all),
                 pct=pct_text(safe_pct(n_pairs, n_all)), contract=whole(n_contract), estimated=whole(n_estimated)))
    if n_pairs < MIN_GROUP_SIZE:
        st.warning(t("est.small", n=count_text(n_pairs, public), min_n=MIN_GROUP_SIZE))
        return

    overall = trend_stats.difference_summary(pairs, None).iloc[0]
    st.markdown(html_parts.kpi_cards([
        {"label": t("est.card_pairs"), "value": whole(n_pairs), "help": t("est.card_pairs_help"),
         "foot": t("est.card_pairs_foot", pct=pct_text(safe_pct(n_pairs, n_all)), total=whole(n_all))},
        {"label": t("est.card_median"), "value": signed_pct(overall["median"]), "help": t("est.card_median_help"),
         "foot": t("est.card_median_foot", n=whole(n_pairs))},
        {"label": t("est.card_range"), "value": f"{signed_pct(overall['q1'])} … {signed_pct(overall['q3'])}",
         "help": t("est.card_range_help"), "foot": t("est.card_range_foot")}]), unsafe_allow_html=True)

    # 1. scatter plot made of cells (never single points) with the equality line
    cells = trend_stats.value_grid(pairs, hide_below=public_view.SMALL_COUNT if public else 0)
    n_bins = len(trend_stats.GRID_EDGES) - 1
    ticks = [(i, edge_text(edge)) for i, edge in enumerate(trend_stats.GRID_EDGES) if i % 2 == 0]
    summary = t("est.plot_summary", n=whole(n_pairs), shown=whole(int(cells["n"].sum())))
    st.markdown(html_parts.grid_scatter(list(zip(cells["x"], cells["y"], cells["n"])), n_bins, ticks, t("est.plot_title"),
                                        t("est.plot_subtitle", year=year, n=whole(n_pairs)), t("est.axis_x"), t("est.axis_y"),
                                        t("est.plot_note", n=public_view.SMALL_COUNT if public else 1), summary),
                unsafe_allow_html=True)

    # 2. how the percentage difference is distributed
    bands = trend_stats.difference_bands(pairs)
    rows = []
    for band in bands.itertuples():
        hidden = public and band.n < public_view.SMALL_COUNT
        text = public_view.SMALL_TEXT if hidden else f"{whole(band.n)} ({pct_text(band.pct)})"
        rows.append((band_label(band.low, band.high), None if hidden else band.n, text))
    st.markdown(html_parts.count_bars(rows, t("est.bands_title"), t("est.bands_subtitle", year=year),
                                      t("est.bands_foot", n=whole(n_pairs), total=whole(n_all))), unsafe_allow_html=True)

    # 3. by CPV division and by method (groups under 30 tenders with both values: no statistics)
    blocks = []
    band_export = bands.assign(label=[band_label(lo, hi) for lo, hi in zip(bands["low"], bands["high"])])
    band_export = group_stats.export_counts(band_export, {"n": "pct"}, public)
    blocks.append((t("est.bands_title"), rename_for_export(band_export, {"label": t("est.col_band"), "n": t("col.n_tenders"),
                                                                        "pct": t("est.col_share")})))
    for column, kind, title_key in [("cpv_division", "cpv_division", "est.by_division"),
                                    ("procurement_method", "procurement_method", "est.by_method")]:
        table = estimate_group_table(this_year, pairs, column)
        table = table[table["n_pairs"] > 0].sort_values("n_pairs", ascending=False)
        st.subheader(t(title_key, year=year))
        st.caption(t("est.group_note", min_n=MIN_GROUP_SIZE))
        shown = estimate_group_display(table, kind, public)
        show_table(shown, right=tuple(c for c in shown.columns if c != t("cov.col_group")))
        blocks.append((t(title_key, year=year), estimate_group_export(table, kind, public)))
    st.info(t("est.not_why"))

    limits = [t("est.limit_1"), t("est.limit_2"), t("est.limit_3", min_n=MIN_GROUP_SIZE), t("est.limit_4", n=public_view.SMALL_COUNT)]
    meta = export_meta(t("est.title"), t("export.period_year", year=year), t("export.filters_year", year=year),
                       year_line(this_year, public), t("est.how", min_n=MIN_GROUP_SIZE), limits, public)
    export_button("estimates", year, meta, blocks)


# ------------------------------------------------------------------------------ package C: data stories


def stack_data(long: pd.DataFrame, kind: str, public: bool) -> tuple:
    """(rows for html_parts.stacked_bars, legend). Groups are ordered by size; 'other' and 'missing' last (grey).
    Public mode: a group with fewer than 3 tenders in a year is not drawn (its share would give the count back)."""
    label = composition_label(kind)
    totals = long.groupby("group")["n"].sum().sort_values(ascending=False)
    special = [g for g in totals.index if g in (trend_stats.OTHER, "missing", MISSING_LABEL)]
    order = [g for g in totals.index if g not in special] + special
    cells = long.set_index(["group", "year"])
    rows = []
    for year in sorted(long["year"].unique()):
        segments = []
        for group in order:
            cell = cells.loc[(group, year)]
            if pd.isna(cell["pct"]) or cell["n"] == 0 or (public and cell["n"] < public_view.SMALL_COUNT):
                continue
            segments.append((label(group), float(cell["pct"])))
        rows.append((str(year), segments))
    return rows, [label(g) for g in order]


def share_change(long: pd.DataFrame, kind: str, first: int, last: int) -> dict:
    """The largest group of the last year and its share in the first and last year (for the sentence under a chart)."""
    in_last = long[long["year"] == last].sort_values("n", ascending=False)
    group = in_last["group"].iloc[0]
    pick = lambda year: long[(long["year"] == year) & (long["group"] == group)]["pct"].iloc[0]
    return {"group": composition_label(kind)(group), "a": pct_text(pick(first)), "b": pct_text(pick(last))}


def story_block(number: int, headline: str, question: str, chart: str, explanation: str, n_line: str, limit: str) -> None:
    """One short story: neutral headline, plain question, chart, explanation, n and coverage, limitation, source."""
    st.subheader(f"{number}. {headline}")
    st.markdown(f"**{t('story.question_label')}** {question}")
    st.markdown(chart, unsafe_allow_html=True)
    st.markdown(explanation)
    st.caption(f"{t('story.n_label')} {n_line}")
    st.caption(f"{t('story.limit_label')} {limit}")
    st.caption(t("story.source"))
    st.divider()


def page_stories(tenders: pd.DataFrame) -> None:
    page_header("stories", t("story.title"), t("story.intro"))
    show_explainer("story")
    show_term_help("stories")
    st.markdown(html_parts.note_box(t("story.limits_title"), [
        t("story.limit_1"), t("story.limit_2", min_n=MIN_GROUP_SIZE), t("story.limit_3", n=public_view.SMALL_COUNT)]),
        unsafe_allow_html=True)
    public = public_view.is_public_mode()
    year = current_year()
    every = load_all_years()
    every["procurement_method"] = every["procurement_method"].fillna("missing")
    flagged = [int(y) for y in load_year_table().query("flagged")["year"]]
    years = [y for y in YEARS if y not in flagged]                 # years that are compared
    first, last = years[0], years[-1]
    compared = every[every["source_year"].isin(years)]
    year_names = group_label_function("source_year")
    blocks = []
    span = {"first": first, "last": last}

    # 1. number of tenders and coverage of the contract value, by year
    summary = trend_stats.year_summary(compared, years)
    bars = [(str(row.year), 0 if public and row.n_tenders < public_view.SMALL_COUNT else row.n_tenders) for row in summary.itertuples()]
    chart = html_parts.bar_chart(bars, t("story.s1_chart", **span), t("story.s1_chart_sub"))
    n1, n2 = int(summary["n_tenders"].iloc[0]), int(summary["n_tenders"].iloc[-1])
    text = t("story.s1_text", n1=whole(n1), n2=whole(n2), change=signed_pct(100 * (n2 - n1) / n1),
             p1=pct_text(summary["pct_value"].iloc[0]), p2=pct_text(summary["pct_value"].iloc[-1]), **span)
    story_block(1, t("story.s1_title", **span), t("story.s1_question"), chart, text, year_line(compared, public),
                t("story.s1_limit"))
    blocks.append((t("story.s1_title", **span), history_export(summary, public)))

    # 2. procurement method composition
    long = trend_stats.composition_by_year(compared, "procurement_method", years)
    rows, legend = stack_data(long, "procurement_method", public)
    change = share_change(long, "procurement_method", first, last)
    story_block(2, t("story.s2_title", **span), t("story.s2_question"),
                html_parts.stacked_bars(rows, legend, t("story.s2_chart"), t("story.share_sub"), t("story.share_foot")),
                t("story.s2_text", **change, **span), year_line(compared, public), t("story.s2_limit"))
    blocks.append((t("story.s2_title", **span), composition_export(long, "procurement_method", public)))

    # 3. share of the known contract value by CPV division (the chosen year)
    this_year = every[every["source_year"] == year]
    value_shares = trend_stats.value_share_by_group(this_year, "cpv_division", top=TOP_DIVISIONS_N)
    label = composition_label("cpv_division")
    chart = html_parts.share_bars([(label(g), p) for g, p in zip(value_shares["group"], value_shares["pct"])],
                                  t("story.s3_chart", year=year), t("story.s3_chart_sub", year=year),
                                  t("story.s3_foot", n=whole(value_shares["n_value"].sum()), total=whole(len(this_year))))
    top_row = value_shares.iloc[0]
    story_block(3, t("story.s3_title", year=year), t("story.s3_question"), chart,
                t("story.s3_text", year=year, group=label(top_row["group"]), pct=pct_text(top_row["pct"]),
                  n=whole(top_row["n_value"])), year_line(this_year, public), t("story.s3_limit"))
    export_values = value_shares.assign(group=value_shares["group"].map(label))
    blocks.append((t("story.s3_title", year=year), rename_for_export(export_values.round({"value_eur": 0, "pct": 1}), {
        "group": t("cov.col_group"), "n_value": f"{t('cov.col_value')} (n)", "value_eur": t("bh.col_known"),
        "pct": t("story.col_value_share")})))

    # 4. how often electronic bid data exists, by year (a flagged year is mentioned, not compared)
    all_years = trend_stats.year_summary(every, list(YEARS))
    rows = [(year_names(r.year), r.pct_bid_data) for r in all_years.itertuples() if r.year in years]
    flagged_row = all_years[all_years["year"].isin(flagged)]
    flagged_text = ", ".join(f"{int(r.year)} m.: {pct_text(r.pct_bid_data)}" for r in flagged_row.itertuples())
    chart = html_parts.share_bars(rows, t("story.s4_chart"), t("story.s4_chart_sub"),
                                  t("story.s4_foot", flagged=flagged_text or EMPTY_TEXT), grey_last=False)
    story_block(4, t("story.s4_title"), t("story.s4_question"), chart,
                t("story.s4_text", a=pct_text(all_years.set_index("year").loc[first, "pct_bid_data"]),
                  b=pct_text(all_years.set_index("year").loc[last, "pct_bid_data"]), **span),
                year_line(compared, public), t("story.s4_limit"))
    blocks.append((t("story.s4_title"), history_export(all_years, public)))

    # 5. goods / services / works composition
    long = trend_stats.composition_by_year(compared.assign(main_category=compared["main_category"]), "main_category", years)
    rows, legend = stack_data(long, "main_category", public)
    change = share_change(long, "main_category", first, last)
    story_block(5, t("story.s5_title", **span), t("story.s5_question"),
                html_parts.stacked_bars(rows, legend, t("story.s5_chart"), t("story.share_sub"), t("story.share_foot")),
                t("story.s5_text", **change, **span), year_line(compared, public), t("story.s5_limit"))
    blocks.append((t("story.s5_title", **span), composition_export(long, "main_category", public)))

    limits = [t("story.limit_1"), t("story.limit_2", min_n=MIN_GROUP_SIZE), t("story.limit_3", n=public_view.SMALL_COUNT)]
    meta = export_meta(t("story.title"), t("export.period_all", first=YEARS[0], last=YEARS[-1]),
                       t("export.filters_year", year=year), year_line(this_year, public), t("story.how", min_n=MIN_GROUP_SIZE),
                       limits, public)
    export_button("stories", year, meta, blocks)


# ------------------------------------------------------------------------------ share links (query parameters)
# The year and a few main filters are kept in the address, so a link shows the same view. The rules (what is allowed,
# how invalid values are ignored) are in src/view_state.py and are tested there.

YEAR_PARAM = view_state.Param("year", "year", "choice", int)
PAGE_PARAMS = {
    "search": [view_state.Param("division", "f_division", "list"), view_state.Param("method", "f_method", "list"),
               view_state.Param("category", "f_category", "list")],
    "division": [view_state.Param("division", "division_choice", "choice")],
    "values": [view_state.Param("mode", "vd_mode", "choice"), view_state.Param("category", "vd_category", "choice")],
    "competition": [view_state.Param("direct", "cmp_direct", "bool")],
    "seasonality": [view_state.Param("division", "sea_division", "choice"), view_state.Param("method", "sea_method", "choice")],
}


def allowed_param_values() -> dict:
    """What an address may contain. The years come from the project; divisions from the data; the rest are the fixed codes."""
    divisions = {str(code) for code in load_all_years()["cpv_division"].dropna().unique()}
    return {"year": {str(year) for year in YEARS}, "division": divisions, "method": {"open", "selective", "direct"},
            "category": {"goods", "services", "works"}, "mode": {"within", "between"}}


def seed_year_from_address() -> None:
    """Once per session, before anything is loaded: a valid ?year=... in the address sets the year."""
    if st.session_state.get("_year_seeded"):
        return
    st.session_state["_year_seeded"] = True
    found = view_state.parse_params(dict(st.query_params), [YEAR_PARAM], {"year": {str(y) for y in YEARS}})
    if "year" in found:
        st.session_state["year"] = found["year"]


def seed_page_from_address(page_key: str) -> None:
    """Once per session, when the page is known: valid filters in the address are preselected on that page."""
    if st.session_state.get("_page_seeded"):
        return
    st.session_state["_page_seeded"] = True
    found = view_state.parse_params(dict(st.query_params), PAGE_PARAMS.get(page_key, []), allowed_param_values())
    for key, value in found.items():
        st.session_state[key] = value


def current_address_params(page_key: str) -> dict:
    return view_state.build_params(st.session_state, [YEAR_PARAM] + PAGE_PARAMS.get(page_key, []),
                                   allowed_param_values())


def update_address(params: dict) -> None:
    if dict(st.query_params) != params:
        st.query_params.from_dict(params)


def show_share_hint(params: dict) -> None:
    """'Dalintis šiuo vaizdu': how to copy the link, and the link itself (page + year + main filters, nothing else)."""
    try:
        base = str(st.context.url).split("?")[0]
    except Exception:           # the address of the app is not always known (for example in tests)
        base = ""
    query = urlencode(params)
    with st.popover(t("share.title"), icon=":material/link:"):
        st.markdown(t("share.text"))
        if base:
            st.code(base + ("?" + query if query else ""), language=None)


# ------------------------------------------------------------------------------ main

# page key -> (function, icon). The visible page name comes from ui_texts.py ("page.<key>").
# Icons are Streamlit's built-in Material icons (":material/<name>:").
PAGES = {
    "overview": (page_overview, ":material/dashboard:"),
    "search": (page_search, ":material/manage_search:"),
    "buyer": (page_buyer, ":material/account_balance:"),
    "division": (page_division, ":material/category:"),
    "coverage": (page_coverage, ":material/fact_check:"),
    "values": (page_values, ":material/bar_chart:"),
    "competition": (page_competition, ":material/compare_arrows:"),
    "seasonality": (page_seasonality, ":material/calendar_month:"),
    "estimates": (page_estimates, ":material/balance:"),
    "stories": (page_stories, ":material/auto_stories:"),
    "anomalies": (page_anomalies, ":material/query_stats:"),
    "methodology": (page_methodology, ":material/info:"),
    "sources": (page_sources, ":material/database:"),
    "glossary": (page_glossary, ":material/menu_book:"),
}


def show_brand() -> None:
    """The name of the app at the top of the sidebar: a rounded violet mark + two lines of title."""
    words = html.escape(t("app.sidebar_title")).split(" ", 1)
    first, second = (words + [""])[:2]
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="300" height="56" viewBox="0 0 300 56">'
           '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#9b8cff"/>'
           '<stop offset="1" stop-color="#5d4bc2"/></linearGradient></defs>'
           '<rect x="4" y="9" width="38" height="38" rx="12" fill="url(#g)"/>'
           '<circle cx="21" cy="26" r="8" fill="none" stroke="#FFFFFF" stroke-width="3"/>'
           '<line x1="27" y1="32" x2="34" y2="39" stroke="#FFFFFF" stroke-width="3" stroke-linecap="round"/>'
           f'<text x="54" y="25" font-family="Segoe UI, Arial, sans-serif" font-size="15" font-weight="700" '
           f'fill="#FFFFFF">{first}</text>'
           f'<text x="54" y="42" font-family="Segoe UI, Arial, sans-serif" font-size="15" font-weight="700" '
           f'fill="#FFFFFF">{second}</text></svg>')
    st.logo(svg, size="large")


def choose_year() -> int:
    """The chosen year, kept in st.session_state["year"] (set by the year pills, see remember_year); before the first
    click it is the default year."""
    st.session_state.setdefault("year", DEFAULT_YEAR)
    return int(st.session_state["year"])


def remember_year() -> None:
    """Called when a pill is clicked: copy the choice to st.session_state["year"]. That key is not a widget key, so it
    survives when the page changes (a widget's own state can be dropped when another page is opened)."""
    chosen = st.session_state.get("year_pills")
    if chosen is not None:
        st.session_state["year"] = int(chosen)


def show_year_pills() -> None:
    """Year choice as pills (2020 ... 2024) under the page header. A year with lower coverage says so in its label.
    required=True: clicking the chosen pill again does not clear the choice (a year is always selected)."""
    table = load_year_table()
    flagged = [int(y) for y in table.loc[table["flagged"], "year"]]

    def label(year: int) -> str:
        return t("year.option_flagged", year=year) if year in flagged else str(year)

    st.pills(t("topbar.year_label"), YEARS, default=current_year(), key="year_pills", required=True, format_func=label,
             wrap=True, on_change=remember_year, help=t("year.selector_help", flagged=", ".join(map(str, flagged))))


def inject_css() -> None:
    """Add the style sheet (src/style.css). The label above the menu is a text from ui_texts.py, added here."""
    menu_label = t("nav.label").replace("\\", "").replace('"', "")
    st.markdown(f"<style>{STYLE_PATH.read_text(encoding='utf-8')}"
                f'[data-testid="stSidebarNav"]::before{{content:"{menu_label}";}}'
                f'[data-testid="stExpandSidebarButton"]::after{{content:"{menu_label}";}}</style>', unsafe_allow_html=True)


def make_page(key: str, tenders: pd.DataFrame) -> st.Page:
    """One entry of the sidebar navigation. `function` is what runs when the entry is clicked."""
    function, icon = PAGES[key]

    def run_page() -> None:
        show_year_warning(current_year())  # a flagged year gets its warning at the top of EVERY page
        if key in PAGES_WITHOUT_OWN_LIMITS:
            show_limits_mobile()
        function(tenders)

    # url_path: the address of the page (for example /search), so every page can be bookmarked.
    return st.Page(run_page, title=t(f"page.{key}"), icon=icon, url_path=key, default=(key == "overview"))


def main() -> None:
    inject_css()
    show_brand()
    seed_year_from_address()
    try:
        year = choose_year()
        tenders = load_tenders(year)
    except FileNotFoundError:
        st.error(t("error.no_database_public" if public_view.is_public_mode() else "error.no_database"))
        st.stop()

    # st.navigation draws the menu with icons at the top of the sidebar and returns the chosen page.
    PAGE_OBJECTS.update({key: make_page(key, tenders) for key in PAGES})
    navigation = st.navigation(list(PAGE_OBJECTS.values()), expanded=True)
    global FILTER_AREA
    FILTER_AREA = st.sidebar.container()  # filled by the search page; empty on other pages
    show_limits_short()  # appears in the sidebar under the menu on every page

    seed_page_from_address(navigation.url_path)
    navigation.run()  # run the chosen page
    params = current_address_params(navigation.url_path)
    show_footer(params)
    update_address(params)


main()
