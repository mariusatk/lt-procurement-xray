"""The public / local switch of the anomalies page, and the aggregate tables of the public view (no Streamlit here).

PUBLIC_MODE (environment variable): on by default. PUBLIC_MODE=0 (also false / no / off) = local full view.
Public view: counts only (by year, direction, audit class, group, method). No tender id and no row per tender.
Local full view: the same counts plus the tender-level tables and the CSV download.

The functions work on the frame that app.load_anomalies() returns. They never use `main_ocid`, so a frame
loaded without ids (the public mode) is enough. Every function returns plain numbers with database names
for columns and codes; app.py translates them (readable()).
"""

import os

import pandas as pd

from formatting import EMPTY_TEXT, lt_number

PUBLIC_MODE_VARIABLE = "PUBLIC_MODE"
OFF_VALUES = {"0", "false", "no", "off"}
HIGH, LOW = "unusually_high", "unusually_low"
AUDIT_CLASSES = ["currency_or_field_issue", "multi_award_different", "repeated_or_summed_lots", "units_candidate",
                 "no_issue_found"]
GROUP_COLUMNS = ["cpv_division", "main_category", "method_class"]
SMALL_COUNT = 3                      # a count below this is shown as "<3" in the public tables
SMALL_TEXT = f"<{SMALL_COUNT}"
# Group columns that would let a reader work out where a flagged value starts. The bounds are median * 10^(+-3.5 * sigma),
# so the spread (sigma) is hidden together with the bounds. Median and group size stay.
GROUP_BOUND_COLUMNS = ["low_threshold_eur", "high_threshold_eur", "robust_sigma_log10"]


def is_public_mode(environ=None) -> bool:
    """True unless PUBLIC_MODE is set to an 'off' value. Not set, empty or anything unknown = public (the safe side)."""
    environ = os.environ if environ is None else environ
    return str(environ.get(PUBLIC_MODE_VARIABLE, "")).strip().lower() not in OFF_VALUES


def _counts(frame: pd.DataFrame, by: list) -> pd.DataFrame:
    """Per value of `by`: scored tenders, unusually high, unusually low (the rows of `frame` must carry a status)."""
    scored = frame[frame["status"] != "not_scored"]
    table = scored.groupby(by).agg(n_scored=("status", "size"),
                                   n_high=("status", lambda s: int((s == HIGH).sum())),
                                   n_low=("status", lambda s: int((s == LOW).sum())))
    return table.reset_index()


def by_year(data: pd.DataFrame) -> pd.DataFrame:
    """source_year, n_scored, n_high, n_low, pct_flagged (share of scored tenders that are flagged)."""
    table = _counts(data, ["source_year"])
    table["pct_flagged"] = 100 * (table["n_high"] + table["n_low"]) / table["n_scored"]
    return table.sort_values("source_year").reset_index(drop=True)


def by_method(part: pd.DataFrame) -> pd.DataFrame:
    """method_class, n_scored, n_high, n_low."""
    return _counts(part, ["method_class"]).sort_values("method_class").reset_index(drop=True)


def by_audit_class(flagged: pd.DataFrame) -> pd.DataFrame:
    """One row per audit class (all five, also with zero), then the counts of high and low flagged tenders."""
    table = pd.DataFrame({"audit_class": AUDIT_CLASSES})
    table["n_high"] = [int(((flagged["audit_class"] == c) & (flagged["status"] == HIGH)).sum()) for c in AUDIT_CLASSES]
    table["n_low"] = [int(((flagged["audit_class"] == c) & (flagged["status"] == LOW)).sum()) for c in AUDIT_CLASSES]
    return table


def by_group(part: pd.DataFrame, groups: pd.DataFrame) -> pd.DataFrame:
    """Groups with at least one flagged tender: group columns, n_with_value (group size), n_high, n_low.

    Ordered by the group codes (not by the counts), because the order must not look like a ranking.
    """
    flagged = part[part["status"].isin([HIGH, LOW])]
    if flagged.empty:
        return pd.DataFrame(columns=GROUP_COLUMNS + ["n_with_value", "n_high", "n_low"])
    counts = flagged.groupby(GROUP_COLUMNS).agg(n_high=("status", lambda s: int((s == HIGH).sum())),
                                                n_low=("status", lambda s: int((s == LOW).sum()))).reset_index()
    sizes = groups[GROUP_COLUMNS + ["n_with_value"]]
    merged = counts.merge(sizes, on=GROUP_COLUMNS, how="left")
    return merged.sort_values(GROUP_COLUMNS).reset_index(drop=True)[GROUP_COLUMNS + ["n_with_value", "n_high", "n_low"]]


def hide_group_bounds(groups: pd.DataFrame) -> pd.DataFrame:
    """The groups table without the lower / upper bound and the spread (public mode). Median and group size stay."""
    return groups.drop(columns=[c for c in GROUP_BOUND_COLUMNS if c in groups.columns])


def mask_small_counts(table: pd.DataFrame, count_columns: list, dependent_columns: list = ()) -> pd.DataFrame:
    """Public tables: every count below SMALL_COUNT (zero too) becomes the text "<3"; other counts become Lithuanian text.

    dependent_columns hold numbers computed from the counts (for example a share). In a row where any count was masked
    they become "-" (an en dash), because the share would give the hidden count away. Returns a copy; the masked
    columns are text, so use it only for what is shown on screen.
    """
    shown = table.copy()
    hidden_row = pd.Series(False, index=shown.index)
    for column in count_columns:
        small = shown[column] < SMALL_COUNT
        hidden_row |= small
        shown[column] = [SMALL_TEXT if flag else lt_number(value, 0) for value, flag in zip(shown[column], small)]
    for column in dependent_columns:
        shown[column] = [EMPTY_TEXT if flag else lt_number(value, 2) for value, flag in zip(shown[column], hidden_row)]
    return shown


# ---------------------------------------------------------------- the summary behind the anomalies page


def scopes(data: pd.DataFrame) -> list:
    """Scope 0 = all years together, then every year that has anomaly scores."""
    return [0] + sorted(int(y) for y in data["source_year"].unique())


def build_summary(data: pd.DataFrame, groups: pd.DataFrame) -> dict:
    """All numbers the anomalies page shows, as plain tables with a column scope_year (0 = all years together).

    data: one row per tender with status, not_scored_reason, source_year, the group columns and audit_class (no id needed).
    groups: usable groups with n_with_value (the group size).
    Returns: totals (card numbers), by_year, by_class, by_group, by_method (exact numbers; mask_summary() hides small ones).
    """
    totals, classes, group_rows, methods = [], [], [], []
    for scope in scopes(data):
        part = data if scope == 0 else data[data["source_year"] == scope]
        reasons = part.loc[part["status"] == "not_scored", "not_scored_reason"].value_counts()
        totals.append({"scope_year": scope, "n_tenders": len(part), "n_no_value": int(reasons.get("no_value", 0)),
                       "n_missing_category": int(reasons.get("missing_category", 0)),
                       "n_missing_method": int(reasons.get("missing_method", 0)),
                       "n_small_group": int(reasons.get("small_group", 0)),
                       "n_scored": int((part["status"] != "not_scored").sum()),
                       "n_high": int((part["status"] == HIGH).sum()), "n_low": int((part["status"] == LOW).sum())})
        flagged = part[part["status"].isin([HIGH, LOW])]
        classes.append(by_audit_class(flagged).assign(scope_year=scope))
        group_rows.append(by_group(part, groups).assign(scope_year=scope))
        methods.append(by_method(part).assign(scope_year=scope))
    return {"totals": pd.DataFrame(totals), "by_year": by_year(data),
            "by_class": pd.concat(classes, ignore_index=True), "by_group": pd.concat(group_rows, ignore_index=True),
            "by_method": pd.concat(methods, ignore_index=True)}


def mask_summary(summary: dict) -> dict:
    """The same tables for the PUBLIC database: counts below 3 become the text "<3" (see mask_small_counts)."""
    return {
        "totals": summary["totals"],
        "by_year": mask_small_counts(summary["by_year"], ["n_scored", "n_high", "n_low"], ["pct_flagged"]),
        "by_class": mask_small_counts(summary["by_class"], ["n_high", "n_low"]),
        "by_group": mask_small_counts(summary["by_group"], ["n_with_value", "n_high", "n_low"]),
        "by_method": mask_small_counts(summary["by_method"], ["n_scored", "n_high", "n_low"]),
    }


def scope_table(table: pd.DataFrame, scope: int) -> pd.DataFrame:
    """The rows of one scope (0 = all years together) without the scope column."""
    return table[table["scope_year"] == scope].drop(columns="scope_year").reset_index(drop=True)


# ---------------------------------------------------------------- small numbers in every public table, card and chart

VALUE_MIN_TENDERS = 10     # public mode: a value (sum) built from fewer tenders WITH a value is not shown


def small_or_number(n, public: bool):
    """Public mode: a count below SMALL_COUNT (zero too) becomes the text "<3". Otherwise the number itself."""
    return SMALL_TEXT if public and n < SMALL_COUNT else n


def protect_table(table: pd.DataFrame, count_columns: list, hides: dict | None = None, value_columns: dict | None = None,
                  public: bool = True) -> pd.DataFrame:
    """The public version of an aggregated table (a copy; local mode: the table unchanged).

    count_columns: counts. A count below SMALL_COUNT becomes the text "<3".
    hides:         {count column: [columns]}. Those columns (shares computed from the count) are emptied where the count is
                   masked, because a share and the group size would give the hidden count back.
    value_columns: {value column: count column}. The value is emptied where fewer than VALUE_MIN_TENDERS tenders HAVE a value
                   (the sum of a few values is close to one single contract). The counts themselves stay.
    The masks are worked out from the real numbers first; only then do counts become text.
    """
    shown = table.copy()
    if not public:
        return shown
    small = {column: shown[column] < SMALL_COUNT for column in count_columns}
    few_values = {value: shown[count] < VALUE_MIN_TENDERS for value, count in (value_columns or {}).items()}
    for value, mask in few_values.items():
        shown[value] = shown[value].astype(float).mask(mask)
    for count, columns in (hides or {}).items():
        for column in columns:
            shown[column] = shown[column].astype(float).mask(small[count])
    for column, mask in small.items():
        shown[column] = pd.Series([SMALL_TEXT if flag else value for value, flag in zip(shown[column], mask)],
                                  index=shown.index, dtype=object)
    return shown


def summary_numbers(row: dict, known_total: float, public: bool) -> dict:
    """The numbers of the four cards of a selection of tenders (buyer, division, search result).

    row: n_tenders, n_with_value, pct_with_value, n_with_bid_data, pct_with_bid_data (what app.coverage_row returns).
    Public mode: counts below 3 become "<3", their shares are emptied, and the known value is emptied when fewer than
    VALUE_MIN_TENDERS tenders have a value. Local mode: the numbers as they are.
    """
    nan = float("nan")
    if not public:
        return {**row, "known_value_eur": known_total}
    n_small = row["n_tenders"] < SMALL_COUNT           # a part of a small selection is small too
    value_small = n_small or row["n_with_value"] < SMALL_COUNT
    bids_small = n_small or row["n_with_bid_data"] < SMALL_COUNT
    return {
        "n_tenders": small_or_number(row["n_tenders"], True),
        "n_with_value": SMALL_TEXT if value_small else row["n_with_value"],
        "pct_with_value": nan if value_small else row["pct_with_value"],
        "n_with_bid_data": SMALL_TEXT if bids_small else row["n_with_bid_data"],
        "pct_with_bid_data": nan if bids_small else row["pct_with_bid_data"],
        "known_value_eur": nan if row["n_with_value"] < VALUE_MIN_TENDERS else known_total}


def share_caption_numbers(pct_n: float, n: int, pct_value: float, n_valued: int, public: bool) -> tuple:
    """(share of the year's tenders, share of the year's known value) of a buyer, for the caption under the cards.

    Public mode: the first is emptied when the buyer has fewer than 3 tenders, the second when fewer than
    VALUE_MIN_TENDERS of them have a value.
    """
    nan = float("nan")
    if not public:
        return pct_n, pct_value
    return (nan if n < SMALL_COUNT else pct_n), (nan if n_valued < VALUE_MIN_TENDERS else pct_value)


def mask_bars(bars: list, public: bool) -> list:
    """[(label, value)] for a bar chart. Public mode: a value below SMALL_COUNT gets no bar (0), like the other public charts."""
    return [(label, 0 if public and value < SMALL_COUNT else value) for label, value in bars]


def mask_year_values(summary, public: bool):
    """The per-year summary of a buyer (trend_stats.year_summary) with the known value emptied where it is too thin.

    Public mode: a year whose known value comes from fewer than VALUE_MIN_TENDERS tenders WITH a value gets NaN in
    "known_value_eur" (the same rule as every other sum in the public version). The counts are left alone: they follow
    the "<3" rule separately. Local mode: the summary as it is. A copy is returned.
    """
    shown = summary.copy()
    if public:
        shown.loc[shown["n_value"] < VALUE_MIN_TENDERS, "known_value_eur"] = float("nan")
    return shown


def search_result_numbers(n: int, n_value: int, value: float, public: bool) -> dict:
    """The line under the overview buyer search: tenders, tenders with a value, known value of one buyer.

    Public mode: a count below SMALL_COUNT becomes "<3" (the part with a value is small too when the whole is small);
    the value is NaN unless VALUE_MIN_TENDERS tenders have a value. Local mode: the numbers as they are.
    """
    if not public:
        return {"n": n, "n_value": n_value, "value": value}
    n_small = n < SMALL_COUNT
    return {"n": SMALL_TEXT if n_small else n,
            "n_value": SMALL_TEXT if n_small or n_value < SMALL_COUNT else n_value,
            "value": float("nan") if n_value < VALUE_MIN_TENDERS else value}
