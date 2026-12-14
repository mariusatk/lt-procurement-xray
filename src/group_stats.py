"""Group statistics for the three comparison pages (coverage, value distribution, single-bid share).

Plain pandas, no Streamlit: the numbers are computed here and shown by app.py. Rules used everywhere:
- a group with fewer than MIN_GROUP_SIZE tenders (with a value / with bid data, depending on the statistic) gets
  NO statistic (the cell is empty = NaN); the page shows "maža imtis" instead;
- counts are always kept, so the page can show n next to every number;
- the input is a table of tenders with the columns of the `tenders` table; no tender id is needed or used.
"""
import math

import numpy as np
import pandas as pd

from analysis import MIN_GROUP_SIZE, safe_pct, wilson_interval

# Edges of the histogram bins (EUR). Steps of about x3, so every bin is a "round" range.
HISTOGRAM_EDGES = [0, 1_000, 3_000, 10_000, 30_000, 100_000, 300_000, 1_000_000, 3_000_000, 10_000_000, math.inf]
SMALL_BIN = 3  # a histogram bin with fewer tenders is not drawn (it could be a single tender)


def has_bid_data(frame: pd.DataFrame) -> pd.Series:
    """True for tenders that have electronic bid data (same definition as the app: status is not 'no_electronic_data')."""
    return frame["bids_status"] != "no_electronic_data"


def grouped(frame: pd.DataFrame, by: str | None):
    """(group name, part of the table) pairs. by=None -> one group with everything."""
    if by is None:
        return [("all", frame)]
    return list(frame.groupby(by, dropna=False))


# ---------------------------------------------------------------------- 1. coverage


def coverage_table(frame: pd.DataFrame, by: str | None, min_n: int = MIN_GROUP_SIZE) -> pd.DataFrame:
    """For each group: n and, for every field, how many tenders have it and what share that is.

    Fields: contract value, estimated value, electronic bid data, procurement method, main category.
    A share is empty (NaN) when the group has fewer than min_n tenders. Missing values do not establish a reason.
    """
    rows = []
    for name, part in grouped(frame, by):
        n = len(part)
        counts = {
            "n_value": int(part["contract_value_eur"].notna().sum()),
            "n_estimated": int(part["estimated_value_eur"].notna().sum()),
            "n_bid_data": int(has_bid_data(part).sum()),
            "n_method": int(part["procurement_method"].notna().sum()),
            "n_category": int(part["main_category"].notna().sum()),
        }
        row = {"group": name, "n_tenders": n, **counts}
        for count_name, count in counts.items():
            row["pct_" + count_name[2:]] = safe_pct(count, n) if n >= min_n else float("nan")
        rows.append(row)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------- 2. value distribution


def value_summary(frame: pd.DataFrame, by: str | None, min_n: int = MIN_GROUP_SIZE) -> pd.DataFrame:
    """Known contract values per group: n, value coverage, median, quartiles and the 10th / 90th percentile.

    The statistics are empty (NaN) when fewer than min_n tenders in the group have a value. The smallest and the
    largest value are never returned (they would be single tenders).
    """
    rows = []
    for name, part in grouped(frame, by):
        values = part["contract_value_eur"].dropna()
        row = {"group": name, "n_tenders": len(part), "n_value": len(values),
               "pct_value": safe_pct(len(values), len(part))}
        enough = len(values) >= min_n
        for column, q in [("p10", .10), ("q1", .25), ("median", .50), ("q3", .75), ("p90", .90)]:
            row[column] = float(values.quantile(q)) if enough else float("nan")
        rows.append(row)
    return pd.DataFrame(rows)


def histogram(values: pd.Series, edges: list = HISTOGRAM_EDGES, hide_below: int = 0) -> pd.DataFrame:
    """Number of values per bin [low, high). Bins with fewer than hide_below values get n = NaN (not drawn)."""
    values = values.dropna()
    counts = []
    for low, high in zip(edges[:-1], edges[1:]):
        n = int(((values >= low) & (values < high)).sum())
        counts.append(float("nan") if n < hide_below else n)
    return pd.DataFrame({"low": edges[:-1], "high": edges[1:], "n": counts})


# ---------------------------------------------------------------------- 3. single-bid share


def single_bid_table(frame: pd.DataFrame, by: str | None, include_direct: bool = True,
                     min_n: int = MIN_GROUP_SIZE) -> pd.DataFrame:
    """Share of tenders with exactly one electronic bid, with a 95% (Wilson) interval, per group.

    Only tenders WITH bid data count. "One bid" = the largest number of bids in any lot is 1 (same definition as the
    Overview and the report). include_direct=False drops direct awards first (they are not competitive procedures).
    Share and interval are empty (NaN) when the group has fewer than min_n tenders with bid data.
    """
    if not include_direct:
        frame = frame[frame["procurement_method"] != "direct"]
    rows = []
    for name, part in grouped(frame, by):
        data = part[has_bid_data(part)]
        n = len(data)
        single = int((data["electronic_bids_max_lot"] == 1).sum())
        row = {"group": name, "n_tenders": len(part), "n_bid_data": n, "pct_bid_data": safe_pct(n, len(part)),
               "n_single": single, "pct_single": float("nan"), "low": float("nan"), "high": float("nan")}
        if n >= min_n:
            row["pct_single"] = safe_pct(single, n)
            row["low"], row["high"] = wilson_interval(single, n)
        rows.append(row)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------- public-mode masking


def mask_count(value: float, small: int = 3) -> str | float:
    """Public mode: a count below `small` (also 0) is shown as '<3'. Larger counts stay numbers."""
    return f"<{small}" if value < small else value


def count_cell(n: int, share: float, public: bool, small_text: str, format_n, format_share, small: int = 3) -> str:
    """The text of one table cell: 'n (share)'.

    - share empty (group too small for a share) -> 'n (small_text)';
    - public mode and n below `small` -> just '<3' (the share is NOT shown: with the group size it would give the count back).
    """
    if public and n < small:
        return f"<{small}"
    return f"{format_n(n)} ({small_text if pd.isna(share) else format_share(share)})"


def hide_extreme_counts(table: pd.DataFrame, small: int = 3) -> pd.DataFrame:
    """Public mode: where fewer than `small` tenders have one bid, or fewer than `small` have more than one, the share
    and its interval are removed (they would give back a count below 3). Adds a column 'masked' (True for those rows)."""
    table = table.copy()
    shown = table["pct_single"].notna()
    table["masked"] = shown & ((table["n_single"] < small) | (table["n_bid_data"] - table["n_single"] < small))
    for column in ("pct_single", "low", "high"):
        table.loc[table["masked"], column] = float("nan")
    return table


# ---------------------------------------------------------------------- CSV export of aggregated tables


def export_counts(table: pd.DataFrame, pairs: dict, public: bool, small: int = 3) -> pd.DataFrame:
    """Prepare an aggregated table for a CSV file.

    `pairs` = {count column: share column or None}. Public mode: a count below `small` (also 0) becomes the text '<3' and
    its share is left empty (the share would give the count back). Shares are rounded to one decimal.
    """
    table = table.copy()
    for count_column, share_column in pairs.items():
        if share_column is not None:
            table[share_column] = table[share_column].round(1)
        if public:
            hidden = table[count_column] < small
            table[count_column] = table[count_column].astype(object)
            table.loc[hidden, count_column] = f"<{small}"
            if share_column is not None:
                table.loc[hidden, share_column] = float("nan")
    return table


def whole_number_columns(table: pd.DataFrame) -> pd.DataFrame:
    """Every cell as text for the CSV: 123 (not 123.0), 30,4 (decimal comma), empty for a gap, '<3' unchanged."""
    def cell(value):
        if value is None or (isinstance(value, float) and value != value) or value is pd.NA:
            return ""
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if float(value) % 1 == 0:
                return str(int(value))
            return str(round(float(value), 4)).replace(".", ",")
        return str(value)

    return table.astype(object).apply(lambda column: column.map(cell))


def build_export(meta: list, blocks: list) -> str:
    """The text of an aggregated CSV file (separator ';', decimal comma).

    First the header lines (label;value): selected filters, period, n and coverage, method note, limits. Then each block:
    an empty line, its title line and its table. No tender id is ever part of the input.
    """
    import csv
    import io
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";", lineterminator="\n")
    for label, value in meta:
        writer.writerow([label, value])
    for title, table in blocks:
        writer.writerow([])
        writer.writerow([title])
        out.write(whole_number_columns(table).to_csv(index=False, sep=";", lineterminator="\n"))
    return out.getvalue()
