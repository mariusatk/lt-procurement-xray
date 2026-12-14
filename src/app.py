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
  6. Methodology and 7. Data sources - docs/methodology.md and docs/data_sources.md, read-only (English only)

Look: follows docs/design/mockup_overview.html (src/style.css, src/widgets_html.py); numbers: src/formatting.py.

All visible texts live in src/ui_texts.py (Lithuanian today). This file contains no user-facing sentences.

Rules (same as in the Phase 3 report):
  - n (number of tenders) is shown next to every figure, together with the coverage of the data behind it.
  - Neutral wording only: statistics, no statements about reasons.
  - No supplier data and no free text (tender title / description) is loaded or shown (GDPR).
"""

import html
import re
from pathlib import Path

import pandas as pd
import streamlit as st

# We reuse small helpers from the Phase 3 script instead of copying them (one definition = one place to fix).
# This import works because `streamlit run src/app.py` puts the folder of app.py on the import path.
from formatting import EMPTY_TEXT, NUMBER_COLUMNS, format_numbers, lt_number, pct_text, whole
from analysis import DB_PATH, MIN_GROUP_SIZE, MISSING_LABEL, PUBLIC_DB_PATH, open_database, safe_pct, wilson_interval
from anomalies import Z_THRESHOLD
import public_view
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

DONUT_TOP_N = 6  # the six largest divisions get their own slice; the rest are one grey slice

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


def readable(table: pd.DataFrame, text_numbers: bool = True) -> pd.DataFrame:
    """A copy of `table` ready to show: coded values, CPV names and column names in Lithuanian.

    The tables inside the program keep the codes from the database ("goods", "open", "33") because the
    filters compare against them. Only this display copy is translated.
    text_numbers=True  -> numbers as Lithuanian-style text, empty values as "–" (for the screen).
    text_numbers=False -> numbers stay numbers, empty values stay empty (for CSV downloads).
    """
    shown = table.copy()
    for column in ["procurement_method", "main_category", "bids_status", "method_class", "audit_class"]:
        if column in shown.columns:
            shown[column] = shown[column].map(display_value(column))
    if "cpv_division" in shown.columns:
        shown["cpv_division"] = shown["cpv_division"].map(division_label)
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


def show_footer() -> None:
    """Source and licence, shown at the bottom of every page."""
    st.divider()
    st.caption(t("footer", source_url=SOURCE_URL, licence_url=LICENCE_URL, cpv_url=CPV_PAGE_URL,
                 first=YEARS[0], last=YEARS[-1]))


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


def show_selection_summary(part: pd.DataFrame, total_n: int) -> None:
    """Four number cards for a set of tenders, always with n and coverage next to the value."""
    row = coverage_row(part)
    known_total = part["contract_value_eur"].sum()  # sum() skips empty values
    n = row["n_tenders"]
    st.markdown(html_parts.kpi_cards([
        {"label": t("summary.n_tenders"), "value": whole(n),
         "help": t("summary.n_tenders_help", pct=pct_text(safe_pct(n, total_n)), total=whole(total_n)),
         "foot": t("summary.foot_n", pct=pct_text(safe_pct(n, total_n)), total=whole(total_n))},
        {"label": t("summary.with_value"), "value": pct_text(row["pct_with_value"]),
         "help": t("summary.foot_of", n=whole(row["n_with_value"]), total=whole(n)),
         "foot": t("summary.foot_of", n=whole(row["n_with_value"]), total=whole(n))},
        {"label": t("summary.known_value"), "value": whole(known_total), "help": t("summary.known_value_help"),
         "foot": t("summary.foot_known")},
        {"label": t("summary.with_bid_data"), "value": pct_text(row["pct_with_bid_data"]),
         "help": t("summary.foot_of", n=whole(row["n_with_bid_data"]), total=whole(n)),
         "foot": t("summary.foot_of", n=whole(row["n_with_bid_data"]), total=whole(n))},
    ]), unsafe_allow_html=True)
    if n < MIN_GROUP_SIZE:
        st.warning(t("summary.small_sample", n=n, min_n=MIN_GROUP_SIZE))


# Columns of the search table, in display order (database names; headers come from ui_texts.py).
SEARCH_COLUMNS = ["main_ocid", "record_date", "buyer_name", "cpv_division", "procurement_method",
                  "main_category", "contract_value_eur", "estimated_value_eur", "bids_status",
                  "electronic_bids_total"]


# ------------------------------------------------------------------------------ page 1: overview


def compact_eur(value: float) -> str:
    """4580065294 -> '4,58 mlrd. EUR' (big money amounts are easier to read in billions / millions)."""
    if value >= 1_000_000_000:
        return f"{lt_number(value / 1_000_000_000, 2)} {t('units.billion')}"
    if value >= 1_000_000:
        return f"{lt_number(value / 1_000_000, 1)} {t('units.million')}"
    return f"{lt_number(value, 0)} {t('units.eur')}"


def short_division_label(code: str, max_length: int = 38) -> str:
    """'33 – Medicinos įranga, farmacijos ir asmens higienos produktai' cut to fit a chart legend."""
    label = division_label(code)
    return label if len(label) <= max_length else label[: max_length - 1].rstrip(" ,;") + "…"


def month_bars(frame: pd.DataFrame, year: int) -> list:
    """[(month abbreviation, number of tenders)] for January-December of `year` (record months of that year)."""
    counts = frame["record_month"].value_counts()
    names = t("month.abbr").split("|")
    return [(names[m - 1], int(counts.get(f"{year}-{m:02d}", 0))) for m in range(1, 13)]


def show_hero(tenders: pd.DataFrame) -> None:
    """Breadcrumb, banner and a buyer search. The search covers buyer names only (no free text: GDPR)."""
    # This HTML contains only our own fixed texts, never data from the database.
    st.markdown(topline_html("overview") + html_parts.hero(t("hero.title"), t("hero.subtitle", year=current_year())),
                unsafe_allow_html=True)
    labels = buyer_labels(tenders)
    choice = st.selectbox(t("hero.search_label"), list(labels), index=None, placeholder=t("hero.search_label") + "...",
                          label_visibility="collapsed")
    st.caption(t("hero.search_note"))
    if choice is not None:
        part = tenders[tenders["buyer_id"] == labels[choice]]
        st.info(t("hero.search_result", name=choice, n=whole(len(part)), n_value=whole(part["has_value"].sum()),
                  value=compact_eur(part["contract_value_eur"].sum())))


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


def division_value_table(tenders: pd.DataFrame) -> pd.DataFrame:
    """Known contract value per CPV division: the 6 largest + one 'other' row, with each share of the known total."""
    known = tenders[tenders["has_value"]]
    by_division = known.groupby("cpv_division")["contract_value_eur"].sum().sort_values(ascending=False)
    total = by_division.sum()
    rows = []
    for code, value in by_division.head(DONUT_TOP_N).items():
        rows.append({"short": short_division_label(code), "value": value})
    rest = by_division.iloc[DONUT_TOP_N:]
    if len(rest):
        rows.append({"short": t("donut.other", n=len(rest)), "value": rest.sum()})
    table = pd.DataFrame(rows)
    table["share"] = 100 * table["value"] / total
    return table


def show_month_and_donut(tenders: pd.DataFrame) -> None:
    """Two cards side by side: tenders per record month (bars) and known value by CPV division (donut)."""
    year = current_year()
    n_value = int(tenders["has_value"].sum())
    table = division_value_table(tenders)
    bars = html_parts.bar_chart(month_bars(tenders, year), t("monthly.title"), t("monthly.subtitle", year=year))
    donut = html_parts.donut(list(zip(table["short"], table["share"])), t("donut.center_big"),
                             t("donut.center_small"), t("donut.title"), t("donut.subtitle"),
                             t("donut.note", n=whole(n_value), pct=pct_text(safe_pct(n_value, len(tenders))),
                               top=DONUT_TOP_N))
    st.markdown(f'<div class="grid-two">{bars}{donut}</div>', unsafe_allow_html=True)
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
    by_buyer = (tenders.groupby("buyer_id")
                .agg(name=("buyer_name", "first"), n=("main_ocid", "size"), n_value=("has_value", "sum"),
                     value=("contract_value_eur", "sum"))
                .sort_values(["n", "name"], ascending=[False, True]))
    top = by_buyer.head(10)
    rows = [[row.name_, whole(row.n), pct_text(safe_pct(row.n_value, row.n)),
             compact_eur(row.value) if row.n_value else ""]
            for row in top.rename(columns={"name": "name_"}).itertuples()]
    st.markdown(html_parts.html_table(
        [t("col.buyer_name"), t("col.n_tenders"), t("col.pct_with_value"), t("col.known_value_eur")], rows,
        [False, True, True, True], t("buyers.title"), t("buyers.subtitle", shown=len(top), total=whole(len(by_buyer)),
                                                        year=current_year()), t("buyers.foot")),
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

    show_month_and_donut(tenders)
    show_competition(tenders)
    show_buyers_table(tenders)

    with st.container(border=True):
        show_year_comparison()

    st.subheader(t("overview.coverage_title"))
    total = pd.DataFrame([{"group": t("table.all_tenders"), **coverage_row(tenders)}])
    show_table(readable(total).rename(columns={"group": t("table.group")}))
    st.caption(t("overview.coverage_note"))
    st.markdown(t("overview.by_method"))
    show_table(readable(coverage_by(tenders, "procurement_method")))
    st.markdown(t("overview.by_category"))
    show_table(readable(coverage_by(tenders, "main_category")))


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

    labels = buyer_labels(tenders)
    st.sidebar.markdown("---")
    st.sidebar.markdown(t("search.filters"))
    chosen_buyers = st.sidebar.multiselect(t("search.f_buyer"), list(labels), placeholder=t("widget.choose_options"))
    chosen_divisions = st.sidebar.multiselect(
        t("search.f_division"), sorted(tenders["cpv_division"].unique()),
        format_func=division_label, placeholder=t("widget.choose_options"))
    # format_func: the widget keeps the code ("open") but SHOWS its Lithuanian name.
    chosen_methods = st.sidebar.multiselect(
        t("search.f_method"), sorted(tenders["procurement_method"].unique()),
        format_func=display_value("procurement_method"), placeholder=t("widget.choose_options"))
    chosen_categories = st.sidebar.multiselect(
        t("search.f_category"), sorted(tenders["main_category"].unique()),
        format_func=display_value("main_category"), placeholder=t("widget.choose_options"))
    chosen_months = st.sidebar.multiselect(t("search.f_month"), sorted(tenders["record_month"].unique()),
                                           placeholder=t("widget.choose_options"))

    top_value = float(tenders["contract_value_eur"].max())
    value_min = st.sidebar.number_input(t("search.f_value_from"), min_value=0.0, max_value=top_value,
                                        value=0.0, step=10_000.0)
    value_max = st.sidebar.number_input(t("search.f_value_to"), min_value=0.0, max_value=top_value,
                                        value=top_value, step=10_000.0)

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
    return readable(counts)


def page_buyer(tenders: pd.DataFrame) -> None:
    page_header("buyer", t("buyer.title"), t("buyer.intro"))

    labels = buyer_labels(tenders)
    # Default = the buyer with the most tenders, so the page opens with a meaningful example.
    busiest = tenders["buyer_id"].value_counts().index[0]
    names = list(labels)
    default_index = names.index(next(name for name, buyer_id in labels.items() if buyer_id == busiest))
    choice = st.selectbox(t("buyer.select"), names, index=default_index, placeholder=t("widget.choose_option"))

    part = tenders[tenders["buyer_id"] == labels[choice]]
    show_selection_summary(part, total_n=len(tenders))

    all_known = tenders["contract_value_eur"].sum()
    known = part["contract_value_eur"].sum()
    st.caption(t("buyer.share_caption", pct_n=pct_text(safe_pct(len(part), len(tenders))),
                 pct_value=pct_text(safe_pct(known, all_known))))

    st.subheader(t("buyer.cpv_title"))
    mix = (part.groupby("cpv_division")
               .agg(n_tenders=("main_ocid", "size"), n_with_value=("has_value", "sum"),
                    known_value_eur=("contract_value_eur", "sum"))
               .sort_values("n_tenders", ascending=False))
    mix["pct_of_buyer_tenders"] = (100 * mix["n_tenders"] / len(part)).round(1)
    # sum() of an all-empty group is 0, which would look like a real value: blank it when nothing is known.
    mix.loc[mix["n_with_value"] == 0, "known_value_eur"] = float("nan")
    mix["known_value_eur"] = mix["known_value_eur"].round(0)
    show_table(readable(mix.reset_index()))
    st.caption(t("buyer.cpv_note"))

    left, right = st.columns(2)
    with left:
        st.markdown(t("buyer.by_method"))
        show_table(count_table(part, "procurement_method"))
    with right:
        st.markdown(t("buyer.by_category"))
        show_table(count_table(part, "main_category"))

    year = current_year()
    st.markdown(html_parts.bar_chart(month_bars(part, year), t("monthly.title"), t("monthly.subtitle", year=year)),
                unsafe_allow_html=True)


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
    st.info(t("division.info", min_n=MIN_GROUP_SIZE))

    table = division_table(tenders)
    show_table(readable(table))
    shown = int((table["n_competitive_with_bid_data"] >= MIN_GROUP_SIZE).sum())
    st.caption(t("division.caption", shown=shown, total=len(table)))
    st.download_button(t("division.download"), data=csv_bytes(readable(table, text_numbers=False)),
                       file_name=t("division.download_name", year=current_year()), mime="text/csv", help=t("search.download_help"))

    st.subheader(t("division.detail_title"))
    division = st.selectbox(t("division.select"), table["cpv_division"].tolist(),
                            format_func=division_label, placeholder=t("widget.choose_option"))
    part = tenders[tenders["cpv_division"] == division]
    show_selection_summary(part, total_n=len(tenders))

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
    show_table(readable(pd.DataFrame(rows)))

    st.markdown(t("division.by_category"))
    show_table(count_table(part, "main_category"))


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

    with st.container(border=True):
        st.markdown(f"**{t('anom.method_title')}**")
        st.markdown(t("anom.method", min_n=MIN_GROUP_SIZE, groups=len(groups), first=first, last=last,
                      z=lt_number(Z_THRESHOLD, 1)))
    st.warning(f"**{t('anom.limits_title')}**\n\n" + t(
        "anom.limits", n_value=whole(n_value), n=whole(n), pct_value=pct_text(safe_pct(n_value, n)),
        scored=whole(scored)))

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
            show_table(readable(table))
    groups = summary["groups"]
    with st.expander(t("anom.groups_title", n=len(groups), min_n=MIN_GROUP_SIZE)):
        note_key = "anom.groups_note_public" if public else "anom.groups_note"
        st.caption(t(note_key, first=summary["years"][0], last=summary["years"][-1]))
        show_table(readable(groups))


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


def page_document(key: str, filename: str, open_first: int) -> None:
    """Show a project document read-only: a Lithuanian summary, the English-only notice, then the sections."""
    page_header(key, t(f"{key}.title"), t(f"{key}.intro"))
    text = load_document(filename)
    if text is None:
        st.error(t("doc.missing", file=filename))
        return
    st.info(t("doc.english_only", file=f"docs/{filename}"))
    with st.container(border=True):
        st.markdown(f"**{t('doc.summary_title')}**")
        st.markdown(t(f"{key}.summary"))
    intro, sections = split_sections(RELATIVE_LINK.sub(r"\1", text))
    st.subheader(t("doc.full_title"))
    st.markdown(intro.split("\n", 1)[1] if intro.startswith("# ") else intro)  # without the "# Title" line
    for number, (heading, body) in enumerate(sections):
        with st.expander(heading, expanded=number < open_first):
            st.markdown(body)


def page_methodology(tenders: pd.DataFrame) -> None:
    page_document("methodology", "methodology.md", open_first=0)


def page_sources(tenders: pd.DataFrame) -> None:
    page_document("sources", "data_sources.md", open_first=2)


# ------------------------------------------------------------------------------ main

# page key -> (function, icon). The visible page name comes from ui_texts.py ("page.<key>").
# Icons are Streamlit's built-in Material icons (":material/<name>:").
PAGES = {
    "overview": (page_overview, ":material/dashboard:"),
    "search": (page_search, ":material/manage_search:"),
    "buyer": (page_buyer, ":material/account_balance:"),
    "division": (page_division, ":material/category:"),
    "anomalies": (page_anomalies, ":material/query_stats:"),
    "methodology": (page_methodology, ":material/info:"),
    "sources": (page_sources, ":material/database:"),
}


def show_brand() -> None:
    """The name of the app at the top of the sidebar: a rounded violet mark + two lines of title + a small subtitle."""
    words = html.escape(t("app.sidebar_title")).split(" ", 1)
    first, second = (words + [""])[:2]
    sub = html.escape(t("brand.sub"))
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="300" height="56" viewBox="0 0 300 56">'
           '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#9b8cff"/>'
           '<stop offset="1" stop-color="#5d4bc2"/></linearGradient></defs>'
           '<rect x="4" y="9" width="38" height="38" rx="12" fill="url(#g)"/>'
           '<circle cx="21" cy="26" r="8" fill="none" stroke="#FFFFFF" stroke-width="3"/>'
           '<line x1="27" y1="32" x2="34" y2="39" stroke="#FFFFFF" stroke-width="3" stroke-linecap="round"/>'
           f'<text x="54" y="25" font-family="Segoe UI, Arial, sans-serif" font-size="15" font-weight="700" '
           f'fill="#FFFFFF">{first}</text>'
           f'<text x="54" y="42" font-family="Segoe UI, Arial, sans-serif" font-size="15" font-weight="700" '
           f'fill="#FFFFFF">{second}</text>'
           f'<text x="54" y="54" font-family="Segoe UI, Arial, sans-serif" font-size="7" fill="#B9B3D2" '
           f'letter-spacing="0.4">{sub}</text></svg>')
    st.logo(svg, size="large")


def choose_year() -> int:
    """The year selector in the top bar (right side). The choice is kept in st.session_state["year"]."""
    table = load_year_table()
    flagged = [int(y) for y in table.loc[table["flagged"], "year"]]

    def label(year: int) -> str:
        return t("year.option_flagged", year=year) if year in flagged else str(year)

    with st.container(key="topbar"):
        _, label_column, select_column = st.columns([7, 1.5, 1.5], vertical_alignment="center")
        label_column.markdown(
            f'<div class="topbar-label" title="{html.escape(t("year.selector_help", flagged=", ".join(map(str, flagged))))}">'
            f'{html.escape(t("topbar.year_label"))}</div>', unsafe_allow_html=True)
        return select_column.selectbox(t("topbar.year_label"), YEARS, index=YEARS.index(DEFAULT_YEAR), key="year",
                                       format_func=label, label_visibility="collapsed")


def inject_css() -> None:
    """Add the style sheet (src/style.css). The label above the menu is a text from ui_texts.py, added here."""
    menu_label = t("nav.label").replace("\\", "").replace('"', "")
    st.markdown(f"<style>{STYLE_PATH.read_text(encoding='utf-8')}"
                f'[data-testid="stSidebarNav"]::before{{content:"{menu_label}";}}</style>', unsafe_allow_html=True)


def make_page(key: str, tenders: pd.DataFrame) -> st.Page:
    """One entry of the sidebar navigation. `function` is what runs when the entry is clicked."""
    function, icon = PAGES[key]

    def run_page() -> None:
        show_year_warning(current_year())  # a flagged year gets its warning at the top of EVERY page
        function(tenders)

    # url_path: the address of the page (for example /search), so every page can be bookmarked.
    return st.Page(run_page, title=t(f"page.{key}"), icon=icon, url_path=key, default=(key == "overview"))


def main() -> None:
    inject_css()
    show_brand()
    try:
        year = choose_year()
        tenders = load_tenders(year)
    except FileNotFoundError:
        st.error(t("error.no_database_public" if public_view.is_public_mode() else "error.no_database"))
        st.stop()

    # st.navigation draws the menu with icons at the top of the sidebar and returns the chosen page.
    navigation = st.navigation([make_page(key, tenders) for key in PAGES])
    show_limits_short()  # appears in the sidebar under the menu on every page

    navigation.run()  # run the chosen page
    show_footer()


main()
