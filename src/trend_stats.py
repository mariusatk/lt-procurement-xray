"""Calculations for the package C pages: buyer timeline, seasonality, estimated vs contract value, data stories.

Plain pandas, no Streamlit. Same rules as group_stats.py:
- input tables have the columns of the `tenders` table; no tender id is needed or used;
- a statistic for fewer than MIN_GROUP_SIZE tenders is left empty (NaN); counts are always kept;
- a share is computed from the year's tenders of the SAME group, so groups of different size stay comparable.
"""
import math

import numpy as np
import pandas as pd

import public_view
from analysis import MIN_GROUP_SIZE, safe_pct

OTHER = "__other__"        # the group that collects everything outside the largest groups

# Bands of the percentage difference (contract value vs estimated value). Edges in percent.
DIFFERENCE_EDGES = [-math.inf, -50, -20, -5, -1, 1, 5, 20, 50, math.inf]

# Edges of the value grid (EUR): steps of half a power of ten, from 100 EUR to 100 million EUR.
GRID_EDGES = [10 ** (k / 2) for k in range(4, 17)]


# ---------------------------------------------------------------------- 1. buyer timeline


def year_summary(frame: pd.DataFrame, years: list, min_n: int = MIN_GROUP_SIZE) -> pd.DataFrame:
    """One row per year (also a year with no tenders): n, known contract value with its n, bid data with its n.

    Shares are empty when the year has fewer than min_n tenders. The known value is the SUM of the contract values
    that exist (empty when none exist); it is not the whole spending of the buyer.
    """
    rows = []
    for year in years:
        part = frame[frame["source_year"] == year]
        n = len(part)
        n_value = int(part["contract_value_eur"].notna().sum())
        n_bids = int((part["bids_status"] != "no_electronic_data").sum())
        rows.append({
            "year": year, "n_tenders": n, "n_value": n_value,
            "known_value_eur": float(part["contract_value_eur"].sum()) if n_value else float("nan"),
            "n_bid_data": n_bids,
            "pct_value": safe_pct(n_value, n) if n >= min_n else float("nan"),
            "pct_bid_data": safe_pct(n_bids, n) if n >= min_n else float("nan")})
    return pd.DataFrame(rows)


def composition_by_year(frame: pd.DataFrame, column: str, years: list, top: int | None = None,
                        min_n: int = MIN_GROUP_SIZE) -> pd.DataFrame:
    """Long table: year, group, n, n_year, pct (share of that year's tenders; empty when the year has < min_n tenders).

    top=N keeps the N groups with the most tenders over all the given years; the rest become the group OTHER.
    A missing value is its own group ('missing'), never dropped.
    """
    data = frame[frame["source_year"].isin(years)].copy()
    data[column] = data[column].fillna("missing")
    if top is not None:
        biggest = data[column].value_counts().index[:top]
        data[column] = data[column].where(data[column].isin(biggest), OTHER)
    counts = data.groupby(["source_year", column]).size().rename("n").reset_index()
    counts = counts.rename(columns={"source_year": "year", column: "group"})
    # every (year, group) pair exists, also with n = 0, so tables have no holes
    full = pd.MultiIndex.from_product([years, counts["group"].unique()], names=["year", "group"])
    counts = counts.set_index(["year", "group"]).reindex(full, fill_value=0).reset_index()
    counts["n_year"] = counts.groupby("year")["n"].transform("sum")
    counts["pct"] = [safe_pct(n, total) if total >= min_n else float("nan")
                     for n, total in zip(counts["n"], counts["n_year"])]
    return counts


def value_share_by_group(frame: pd.DataFrame, column: str, top: int | None = None) -> pd.DataFrame:
    """Share of the KNOWN contract value by group (only tenders that have a value). Columns: group, n_value, value_eur, pct."""
    data = frame[frame["contract_value_eur"].notna()].copy()
    data[column] = data[column].fillna("missing")
    if top is not None:
        biggest = data.groupby(column)["contract_value_eur"].sum().sort_values(ascending=False).index[:top]
        data[column] = data[column].where(data[column].isin(biggest), OTHER)
    table = (data.groupby(column).agg(n_value=("contract_value_eur", "size"), value_eur=("contract_value_eur", "sum"))
             .reset_index().rename(columns={column: "group"}))
    total = table["value_eur"].sum()
    table["pct"] = [safe_pct(v, total) for v in table["value_eur"]]
    table["_other"] = table["group"] == OTHER
    return table.sort_values(["_other", "value_eur"], ascending=[True, False]).drop(columns="_other").reset_index(drop=True)


# ---------------------------------------------------------------------- 1b. buyer portfolio (CPV divisions)

PORTFOLIO_MIN_TENDERS = public_view.VALUE_MIN_TENDERS   # one rule for the whole app (see public_view.py)


def portfolio_totals(frame: pd.DataFrame, years: list) -> dict:
    """The buyer's whole portfolio in the given years: tenders, tenders with a value, known value, coverage in percent.

    These numbers are the denominators of the portfolio table. The known value is the SUM of the contract values that
    exist (NaN when none exist), not the whole spending of the buyer.
    """
    data = frame[frame["source_year"].isin(years)]
    n_value = int(data["contract_value_eur"].notna().sum())
    return {"n_tenders": len(data), "n_value": n_value,
            "value_eur": float(data["contract_value_eur"].sum()) if n_value else float("nan"),
            "pct_with_value": safe_pct(n_value, len(data))}


def portfolio_by_division(frame: pd.DataFrame, years: list, sort_by: str = "n_tenders",
                          min_n: int = PORTFOLIO_MIN_TENDERS) -> pd.DataFrame:
    """One row per CPV division of ONE buyer (the frame must hold only that buyer's tenders), over the given years.

    Columns: group, n_tenders, pct_tenders (share of the buyer's tenders), n_value (tenders with a contract value),
    pct_with_value (coverage inside the division), value_eur (known value), pct_of_known_value (share of the buyer's known value).

    Small groups: a division with fewer than min_n tenders is merged into the group OTHER (the counts still add up).
    The value of any row (OTHER included) is left empty when fewer than min_n of its tenders have a value, because such a sum
    is close to one single contract. Shares of the known value use the buyer's WHOLE known value, so the shares shown can add
    up to less than 100 when some values are hidden.
    sort_by: "n_tenders" or "value_eur" (largest first; empty values last; OTHER always last).
    """
    columns = ["group", "n_tenders", "pct_tenders", "n_value", "pct_with_value", "value_eur", "pct_of_known_value"]
    data = frame[frame["source_year"].isin(years)].copy()
    if data.empty:
        return pd.DataFrame(columns=columns)
    data["cpv_division"] = data["cpv_division"].fillna("missing")      # a missing division is its own group, never dropped
    per_division = data.groupby("cpv_division").agg(
        n_tenders=("cpv_division", "size"),
        n_value=("contract_value_eur", "count"),                       # count() skips empty values
        value_eur=("contract_value_eur", "sum"))
    small = per_division["n_tenders"] < min_n
    table = per_division[~small]
    if small.any():
        table = pd.concat([table, per_division[small].sum().to_frame(OTHER).T.astype(per_division.dtypes.to_dict())])
    table = table.rename_axis("group").reset_index()
    table.loc[table["n_value"] < min_n, "value_eur"] = float("nan")    # never show the sum of a handful of values

    totals = portfolio_totals(data, years)
    table["pct_tenders"] = [safe_pct(n, totals["n_tenders"]) for n in table["n_tenders"]]
    table["pct_with_value"] = [safe_pct(v, n) for v, n in zip(table["n_value"], table["n_tenders"])]
    table["pct_of_known_value"] = [safe_pct(v, totals["value_eur"]) for v in table["value_eur"]]
    table["_other"] = table["group"] == OTHER
    table = table.sort_values(["_other", sort_by, "n_tenders"], ascending=[True, False, False], na_position="last")
    return table.drop(columns="_other").reset_index(drop=True)[columns]


def buyer_cpv_table(part: pd.DataFrame, years: list, public: bool) -> pd.DataFrame:
    """The CPV table at the top of the buyer page: same columns as portfolio_by_division, sorted by tender count.

    Local mode: every division has its own row (min_n = 1), so the table is as detailed as before.
    Public mode: the portfolio rule - divisions with fewer than PORTFOLIO_MIN_TENDERS tenders are merged into OTHER, and a value
    built from fewer than PORTFOLIO_MIN_TENDERS tenders with a value is hidden.
    """
    return portfolio_by_division(part, years, sort_by="n_tenders", min_n=PORTFOLIO_MIN_TENDERS if public else 1)


def names_changed_across_years(names: pd.DataFrame, years: list) -> pd.DataFrame:
    """For ONE buyer_id: the name per year (columns source_year, buyer_name) if the names differ between the given years.

    Names are compared after trimming spaces and ignoring capital letters. When there is only one name (or no row) the
    result is empty. A non-empty result means: one buyer_id was used for different organisations - do not combine its years.
    """
    part = names[names["source_year"].isin(years)].sort_values("source_year")
    distinct = part["buyer_name"].map(lambda name: " ".join(str(name).split()).casefold()).nunique()
    if distinct <= 1:
        return part.iloc[0:0][["source_year", "buyer_name"]]
    return part[["source_year", "buyer_name"]].reset_index(drop=True)


# ---------------------------------------------------------------------- 2. seasonality


def monthly_table(frame: pd.DataFrame, years: list, min_n: int = MIN_GROUP_SIZE) -> pd.DataFrame:
    """Long table: year, month (1-12), n, n_year, pct. Months come from the RECORD date (record_date), not from spending.

    pct = the month's share of that year's tenders in the given frame; empty when the year has fewer than min_n tenders.
    """
    data = frame[frame["source_year"].isin(years)]
    months = pd.to_datetime(data["record_date"], errors="coerce").dt.month
    pairs = pd.DataFrame({"year": data["source_year"].to_numpy(), "month": months.to_numpy()}).dropna().astype(int)
    counts = pairs.groupby(["year", "month"]).size()
    rows = []
    for year in years:
        year_counts = [int(counts.get((year, month), 0)) for month in range(1, 13)]
        total = sum(year_counts)
        for month, n in enumerate(year_counts, start=1):
            rows.append({"year": year, "month": month, "n": n, "n_year": total,
                         "pct": safe_pct(n, total) if total >= min_n else float("nan")})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------- 3. estimated vs contract value


def estimate_pairs(frame: pd.DataFrame) -> pd.DataFrame:
    """Tenders with BOTH values (both above 0), with the difference in percent: (contract - estimated) / estimated * 100.

    A tender with a missing value, or a value of 0 or less, is not in the result (0 cannot be the base of a percentage).
    """
    both = frame[(frame["contract_value_eur"] > 0) & (frame["estimated_value_eur"] > 0)].copy()
    both["pct_diff"] = 100.0 * (both["contract_value_eur"] - both["estimated_value_eur"]) / both["estimated_value_eur"]
    return both


def difference_summary(pairs: pd.DataFrame, by: str | None, min_n: int = MIN_GROUP_SIZE) -> pd.DataFrame:
    """Per group: n and the median and quartiles of the percentage difference (empty when n < min_n)."""
    rows = []
    groups = [("all", pairs)] if by is None else list(pairs.groupby(by, dropna=False))
    for name, part in groups:
        n = len(part)
        row = {"group": name, "n_pairs": n, "median": float("nan"), "q1": float("nan"), "q3": float("nan")}
        if n >= min_n:
            row["median"], row["q1"], row["q3"] = (float(part["pct_diff"].quantile(q)) for q in (0.5, 0.25, 0.75))
        rows.append(row)
    return pd.DataFrame(rows)


def difference_bands(pairs: pd.DataFrame, edges: list = DIFFERENCE_EDGES) -> pd.DataFrame:
    """How many tenders fall in each band of the percentage difference. Columns: low, high, n, pct (of the pairs)."""
    n_total = len(pairs)
    counts, _ = np.histogram(pairs["pct_diff"].to_numpy(), bins=edges)
    return pd.DataFrame({"low": edges[:-1], "high": edges[1:], "n": counts.astype(int),
                         "pct": [safe_pct(int(c), n_total) for c in counts]})


def value_grid(pairs: pd.DataFrame, edges: list = GRID_EDGES, hide_below: int = 0) -> pd.DataFrame:
    """Tenders counted in a grid of (estimated value, contract value) cells instead of single points.

    Columns: x (estimated value bin), y (contract value bin), n. Values outside the edges go in the first/last bin.
    A cell with fewer than hide_below tenders is dropped (it could be one tender). The page shows where the values
    lie, but never one tender's pair of values.
    """
    last = len(edges) - 2
    x = np.clip(np.searchsorted(edges, pairs["estimated_value_eur"].to_numpy(), side="right") - 1, 0, last)
    y = np.clip(np.searchsorted(edges, pairs["contract_value_eur"].to_numpy(), side="right") - 1, 0, last)
    table = pd.DataFrame({"x": x, "y": y}).groupby(["x", "y"]).size().rename("n").reset_index()
    return table[table["n"] >= max(hide_below, 1)].reset_index(drop=True)


# ---------------------------------------------------------------------- overview: buyers and divisions (public rules)


def top_buyers(tenders: pd.DataFrame, top_n: int = 10, public: bool = False) -> pd.DataFrame:
    """The buyers with the most tenders: n, n with a value, share with a value, known value (EUR). Ordered by volume only.

    Public mode: the value is NaN unless VALUE_MIN_TENDERS tenders have a value; the share with a value is NaN when
    fewer than SMALL_COUNT tenders (of the buyer, or with a value) stand behind it. Local mode: nothing is hidden
    (a value is empty only when no tender has one).
    """
    grouped = (tenders.assign(has_known_value=tenders["contract_value_eur"].notna())
               .groupby("buyer_id")
               .agg(buyer_name=("buyer_name", "first"), n_tenders=("buyer_id", "size"),
                    n_value=("has_known_value", "sum"), value_eur=("contract_value_eur", "sum"))
               .reset_index()
               .sort_values(["n_tenders", "buyer_name"], ascending=[False, True])
               .head(top_n).reset_index(drop=True))
    grouped["pct_with_value"] = [safe_pct(v, n) for v, n in zip(grouped["n_value"], grouped["n_tenders"])]
    no_value = grouped["n_value"] == 0
    grouped.loc[no_value, "value_eur"] = float("nan")
    if public:
        grouped.loc[grouped["n_value"] < public_view.VALUE_MIN_TENDERS, "value_eur"] = float("nan")
        small = (grouped["n_tenders"] < public_view.SMALL_COUNT) | (grouped["n_value"] < public_view.SMALL_COUNT)
        grouped.loc[small, "pct_with_value"] = float("nan")
    return grouped


def division_value_rows(known: pd.DataFrame, top_n: int, public: bool = False) -> pd.DataFrame:
    """Known contract value per CPV division: the top_n largest + one OTHER row, with each share of the known total.

    `known` holds only tenders WITH a contract value. Columns: group, value, n_value, n_groups (divisions in the row),
    share (percent of the WHOLE known value). Public mode: a division with fewer than VALUE_MIN_TENDERS valued tenders
    never gets its own row (it goes into OTHER); an OTHER row from fewer valued tenders than that has no value or share.
    The denominator always holds the whole known value, so the shares may sum to less than 100 %.
    """
    by_division = (known.groupby("cpv_division")["contract_value_eur"].agg(value="sum", n_value="size")
                   .sort_values("value", ascending=False))
    total = by_division["value"].sum()
    eligible = by_division[by_division["n_value"] >= public_view.VALUE_MIN_TENDERS] if public else by_division
    top = eligible.head(top_n)
    rest = by_division.drop(top.index)
    rows = [{"group": code, "value": row.value, "n_value": int(row.n_value), "n_groups": 1} for code, row in top.iterrows()]
    if len(rest):
        other_n = int(rest["n_value"].sum())
        hidden = public and other_n < public_view.VALUE_MIN_TENDERS
        rows.append({"group": OTHER, "value": float("nan") if hidden else rest["value"].sum(),
                     "n_value": other_n, "n_groups": len(rest)})
    table = pd.DataFrame(rows, columns=["group", "value", "n_value", "n_groups"])
    table["share"] = 100 * table["value"] / total
    return table
