"""Basic analysis (Phase 3) of public_money.db: CSV tables and a short markdown report, one per year,
plus a comparison between the years.

Status: all eight questions are written (1 coverage, 2 months, 3 buyers, 4 CPV divisions, 5 value
distribution, 6 competition, 7 competition by group, 8 contract value vs estimated value),
plus a short summary of findings and limits at the top of the report.

Run:    python src/analysis.py                  every year in src/years.py, then the comparison
        python src/analysis.py --year 2023      one year (the comparison is then not rewritten)

Reads:  data/processed/public_money.db   (opened READ-ONLY, this script cannot change it)
Writes: docs/analysis/<year>/qNN_*.csv   one CSV table per result and year
        docs/analysis/<year>/report.md   one report per year
        docs/analysis/comparison.md      the years side by side (2024 shown separately, lower coverage)
        (all generated every run - do not edit by hand)

Rules for every result (agreed in Phase 3):
  - Show n (number of tenders) next to every figure, and the coverage of the data it is based on.
  - Groups with fewer than MIN_GROUP_SIZE tenders are flagged.
  - Neutral wording only: statistical terms, no statements about reasons.
  - No ranking of buyers by share of single-bid tenders (samples too small).
  - The known limit of the data is printed in the report right next to the result.

Only aggregated numbers are printed or saved - no tender rows.
"""

import math
import numbers
import sqlite3
from pathlib import Path

import pandas as pd

from years import YEARS, years_from_command_line

PROJECT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_DIR / "data" / "processed" / "public_money.db"
# The small public database (built by src/build_public_db.py, committed to git): the only database the app reads in public mode.
PUBLIC_DB_PATH = PROJECT_DIR / "data" / "public" / "public_money_public.db"
ANALYSIS_ROOT = PROJECT_DIR / "docs" / "analysis"

MIN_GROUP_SIZE = 30  # smaller groups are flagged in the tables
MISSING_LABEL = "(missing in source)"  # label for tenders where the category is empty


# --------------------------------------------------------------------------- helpers


# The questions below are written for ONE year at a time. `YEAR` is the year being analysed now and
# `OUTPUT_DIR` its folder; set_year() changes both (run_year() does it before the questions run).
# The app does not use them: it asks the database for the year chosen in its year selector.
YEAR = None
OUTPUT_DIR = None

# Lots with several awards of DIFFERENT values per year (the largest value is used for them). These
# are the figures printed by src/compare_years.py; see docs/data_sources.md. The database does not hold awards.
LOTS_WITH_DIFFERENT_AWARD_VALUES = {2020: 7, 2021: 7, 2022: 2, 2023: 12, 2024: 45}


def set_year(year: int) -> None:
    """Choose the year the questions are about and the folder where their files go."""
    global YEAR, OUTPUT_DIR
    YEAR = int(year)
    OUTPUT_DIR = ANALYSIS_ROOT / str(YEAR)


def open_database(path: Path | None = None) -> sqlite3.Connection:
    """Read-only connection to the whole database (every year). The app and the comparison use it.

    path: another database file (the app passes PUBLIC_DB_PATH in public mode); None = the full local database.
    """
    path = DB_PATH if path is None else path
    if not path.exists():
        raise FileNotFoundError(f"{path} not found - run src/build_database.py (or src/build_public_db.py) first (see README.md).")
    # mode=ro in the address = read-only. Any INSERT / UPDATE / DELETE would fail with an error.
    # Path.as_uri() turns the path into a safe address (spaces become %20).
    return sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)


def connect_all_years() -> sqlite3.Connection:
    """Read-only connection that sees every year (used for the comparison)."""
    return open_database()


def connect_read_only(year: int) -> sqlite3.Connection:
    """Open the database so that it can only be read, never changed. Only `year` is visible."""
    connection = open_database()
    # TEMP views: SQLite looks in the temporary schema first, so every query that says "FROM tenders"
    # now sees only the rows of one year. They live only in this connection; the database file is not
    # changed. int(year): the year is put into the SQL text, so it must be a plain number.
    year = int(year)
    connection.executescript(f"""
        CREATE TEMP VIEW tenders  AS SELECT * FROM main.tenders  WHERE source_year = {year};
        CREATE TEMP VIEW lot_bids AS SELECT * FROM main.lot_bids WHERE source_year = {year};
        -- the buyers of that year, with the name and name count that THAT year's file gave
        CREATE TEMP VIEW buyers   AS
            SELECT buyer_id, buyer_name, n_names_in_source
            FROM main.buyer_names_by_year WHERE source_year = {year};
    """)
    return connection


def run_query(connection: sqlite3.Connection, sql: str) -> pd.DataFrame:
    """Run a SELECT and return the result as a table (DataFrame)."""
    return pd.read_sql_query(sql, connection)


def format_cell(value: object) -> str:
    """Whole numbers with thousand separators, decimals with one digit, everything else as text."""
    if isinstance(value, numbers.Integral):
        return f"{value:,}"
    if isinstance(value, float):
        # An empty value (NaN, "not a number") is shown as an empty cell, not as the text "nan".
        return "" if math.isnan(value) else f"{value:.1f}"
    return str(value)


def to_markdown_table(table: pd.DataFrame) -> str:
    """Turn a DataFrame into a markdown table (written by hand, so no extra library is needed)."""
    header = "| " + " | ".join(table.columns) + " |"
    separator = "|" + "|".join("---" for _ in table.columns) + "|"
    # A column called "year" is shown as plain text: 2020, not 2,020.
    rows = [
        "| " + " | ".join(str(value) if name == "year" else format_cell(value)
                          for name, value in zip(table.columns, row)) + " |"
        for row in table.itertuples(index=False)
    ]
    return "\n".join([header, separator, *rows])


def save_csv(table: pd.DataFrame, filename: str) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUTPUT_DIR / filename, index=False)


# ---------------------------------------------------------------------- question 1


def coverage_by_status(connection: sqlite3.Connection, total: int) -> pd.DataFrame:
    """How many tenders are in each value_status and each bids_status."""
    # UNION ALL stacks two SELECTs on top of each other. GROUP BY counts tenders per status.
    sql = """
        SELECT 'value_status' AS measure, value_status AS status, COUNT(*) AS n_tenders
        FROM tenders GROUP BY value_status
        UNION ALL
        SELECT 'bids_status', bids_status, COUNT(*)
        FROM tenders GROUP BY bids_status
    """
    table = run_query(connection, sql)
    table["pct_of_tenders"] = (100 * table["n_tenders"] / total).round(1)
    return table.sort_values(["measure", "n_tenders"], ascending=[False, False]).reset_index(drop=True)


def coverage_by_group(connection: sqlite3.Connection, column: str) -> pd.DataFrame:
    """For each value of `column`: how many tenders, and how many have a value / bid data."""
    # `column` is one of our own fixed column names (never typed by a user), so it is safe to put
    # it into the SQL text. COALESCE(x, label) = x, or the label when x is empty.
    # "contract_value_eur IS NOT NULL" is 1 (true) or 0 (false), so SUM counts the tenders that
    # have a value and AVG gives the share of them.
    sql = f"""
        SELECT COALESCE({column}, '{MISSING_LABEL}')                      AS grp,
               COUNT(*)                                                    AS n_tenders,
               SUM(contract_value_eur IS NOT NULL)                         AS n_with_value,
               ROUND(100.0 * AVG(contract_value_eur IS NOT NULL), 1)       AS pct_with_value,
               SUM(bids_status <> 'no_electronic_data')                    AS n_with_bid_data,
               ROUND(100.0 * AVG(bids_status <> 'no_electronic_data'), 1)  AS pct_with_bid_data
        FROM tenders
        GROUP BY grp
        ORDER BY n_tenders DESC
    """
    table = run_query(connection, sql).rename(columns={"grp": column})
    # Flag small groups: figures based on few tenders can change a lot from one tender to the next.
    table["note"] = table["n_tenders"].map(lambda n: f"n < {MIN_GROUP_SIZE}" if n < MIN_GROUP_SIZE else "")
    return table


def describe_range(table: pd.DataFrame, group_column: str, pct_column: str, what: str) -> str:
    """One sentence: the lowest and highest coverage among named groups with enough tenders."""
    usable = table[(table["n_tenders"] >= MIN_GROUP_SIZE) & (table[group_column] != MISSING_LABEL)]
    low = usable.loc[usable[pct_column].idxmin()]
    high = usable.loc[usable[pct_column].idxmax()]
    return (
        f"By `{group_column}`, the share of tenders with {what} ranges from "
        f"{low[pct_column]:.1f}% ({low[group_column]}, n = {low['n_tenders']:,}) to "
        f"{high[pct_column]:.1f}% ({high[group_column]}, n = {high['n_tenders']:,})."
    )


def missing_group_sentence(table: pd.DataFrame, group_column: str) -> str:
    """One sentence about tenders where the category itself is empty (if there are any)."""
    row = table[table[group_column] == MISSING_LABEL]
    if row.empty:
        return ""
    row = row.iloc[0]
    return (
        f"Tenders with an empty `{group_column}` (n = {row['n_tenders']:,}) have a contract value in "
        f"{row['pct_with_value']:.1f}% and bid data in {row['pct_with_bid_data']:.1f}% of cases."
    )


def question_1(connection: sqlite3.Connection) -> tuple[str, dict]:
    """Question 1: How complete is the data, and where is it missing? Returns (report text, numbers)."""
    total = run_query(connection, "SELECT COUNT(*) AS n FROM tenders")["n"].iloc[0]
    by_status = coverage_by_status(connection, total)
    by_category = coverage_by_group(connection, "main_category")
    by_method = coverage_by_group(connection, "procurement_method")

    # Safety checks: the pieces must add up to the whole.
    for measure in ["value_status", "bids_status"]:
        assert by_status.loc[by_status["measure"] == measure, "n_tenders"].sum() == total, measure
    assert by_category["n_tenders"].sum() == total, "main_category groups do not add up"
    assert by_method["n_tenders"].sum() == total, "procurement_method groups do not add up"
    n_with_value = int(by_category["n_with_value"].sum())
    n_with_bids = int(by_category["n_with_bid_data"].sum())
    assert n_with_value == int(by_method["n_with_value"].sum()), "value counts differ between groupings"
    assert n_with_bids == int(by_method["n_with_bid_data"].sum()), "bid counts differ between groupings"
    status_counts = by_status.set_index(["measure", "status"])["n_tenders"]
    # "ok" + "partial" are exactly the tenders with a contract value; the two "..._lots" are those with bids.
    assert n_with_value == status_counts[("value_status", "ok")] + status_counts[("value_status", "partial")]
    assert n_with_bids == status_counts[("bids_status", "all_lots")] + status_counts[("bids_status", "some_lots")]

    save_csv(by_status, "q01_coverage_by_status.csv")
    save_csv(by_category, "q01_coverage_by_category.csv")
    save_csv(by_method, "q01_coverage_by_method.csv")

    no_award = int(status_counts[("value_status", "no_award")])
    some_lots = int(status_counts[("bids_status", "some_lots")])
    pct_value = 100 * n_with_value / total
    pct_bids = 100 * n_with_bids / total

    text = f"""## Question 1: How complete is the data, and where is it missing?

Uses: table `tenders`, columns `value_status`, `bids_status`, `main_category`, `procurement_method`.
All {YEAR} tenders in the database: **n = {total:,}**.

- Contract value in EUR is known for **{n_with_value:,} tenders ({pct_value:.1f}%)**.
- Electronic bid data exists for **{n_with_bids:,} tenders ({pct_bids:.1f}%)**.

### Tenders by status

{to_markdown_table(by_status)}

### Coverage by main category

{to_markdown_table(by_category)}

### Coverage by procurement method

{to_markdown_table(by_method)}

**Limits - read before using any later result**

- Every later figure about contract values describes only the {n_with_value:,} tenders with a value, and every figure
  about the number of bids only the {n_with_bids:,} tenders with bid data. They are not figures for all {total:,} tenders.
- {no_award:,} tenders have no award row in the source data (`no_award`). The data does not say why; this must not be read
  as "not awarded".
- {some_lots:,} tenders with bid data cover only some of their lots, so their bid totals are lower bounds.
- Missing data is not spread evenly. {describe_range(by_category, "main_category", "pct_with_value", "a contract value")}
  {describe_range(by_method, "procurement_method", "pct_with_value", "a contract value")}
  {describe_range(by_method, "procurement_method", "pct_with_bid_data", "electronic bid data")}
  {missing_group_sentence(by_method, "procurement_method")}
  Comparisons between groups therefore mix real differences with differences in what is recorded.
- The source counts electronic bids only. Whether this equals the total number of bids was not verified.
"""
    numbers_found = {
        "total": int(total),
        "n_with_value": n_with_value,
        "n_with_bid_data": n_with_bids,
        "by_status": by_status,
        "by_category": by_category,
        "by_method": by_method,
    }
    return text, numbers_found


# ------------------------------------------------------- helpers for questions 3, 4 and 5


def pct(part: pd.Series | float, whole: float) -> pd.Series | float:
    """Percentage, rounded to one decimal."""
    return (100 * part / whole).round(1) if isinstance(part, pd.Series) else round(100 * part / whole, 1)


def whole_euro(column: pd.Series) -> pd.Series:
    """Euro amounts as whole numbers (cents are not meaningful for these totals)."""
    return column.round(0).astype("int64")


def known_totals(connection: sqlite3.Connection) -> dict:
    """The three totals that every share in questions 3-5 is measured against."""
    row = run_query(
        connection,
        "SELECT COUNT(*) AS n_tenders, COUNT(contract_value_eur) AS n_with_value, "
        "SUM(contract_value_eur) AS value_eur FROM tenders",
    ).iloc[0]
    return {"n_tenders": int(row["n_tenders"]), "n_with_value": int(row["n_with_value"]),
            "value_eur": float(row["value_eur"])}


def add_share_columns(table: pd.DataFrame, totals: dict) -> pd.DataFrame:
    """Add the share of all tenders, the share with a value, and the share of the known value."""
    table["pct_of_tenders"] = pct(table["n_tenders"], totals["n_tenders"])
    table["pct_with_value"] = pct(table["n_with_value"], table["n_tenders"])
    table["pct_of_known_value"] = pct(table["value_eur"], totals["value_eur"])
    table["value_eur"] = whole_euro(table["value_eur"])
    return table


# ---------------------------------------------------------------------- question 3

BUYER_COLUMNS = ["rank", "buyer_name", "n_tenders", "pct_of_tenders", "n_with_value",
                 "pct_with_value", "value_eur", "pct_of_known_value", "note"]


def buyer_table(connection: sqlite3.Connection, totals: dict) -> pd.DataFrame:
    """One row per buyer: number of tenders, number with a value, sum of the known values."""
    # JOIN buyers: add the buyer name to every tender. COUNT(column) counts only non-empty cells,
    # so COUNT(contract_value_eur) = tenders with a value. COALESCE(SUM(...), 0): a buyer with no
    # value at all has an empty sum, which we show as 0 EUR of KNOWN value.
    sql = """
        SELECT t.buyer_id, b.buyer_name, b.n_names_in_source,
               COUNT(*)                                AS n_tenders,
               COUNT(t.contract_value_eur)             AS n_with_value,
               COALESCE(SUM(t.contract_value_eur), 0)  AS value_eur
        FROM tenders AS t
        JOIN buyers AS b ON b.buyer_id = t.buyer_id
        GROUP BY t.buyer_id, b.buyer_name, b.n_names_in_source
    """
    table = add_share_columns(run_query(connection, sql), totals)
    # Mark the two known inconsistencies of the source (see docs/data_sources.md): one name used
    # by two buyer_ids, and one buyer_id that has two names.
    inconsistent = table["buyer_name"].duplicated(keep=False) | (table["n_names_in_source"] > 1)
    table["note"] = inconsistent.map({True: "name/id inconsistency in source", False: ""})
    return table


def top_buyers(table: pd.DataFrame, sort_column: str) -> pd.DataFrame:
    """The 10 largest buyers by `sort_column`. Ties are broken by the other measure, then buyer_id."""
    other = "value_eur" if sort_column == "n_tenders" else "n_tenders"
    top = table.sort_values([sort_column, other, "buyer_id"], ascending=[False, False, True]).head(10)
    top = top.reset_index(drop=True)
    top.insert(0, "rank", top.index + 1)
    return top


def buyer_concentration(table: pd.DataFrame, totals: dict) -> pd.DataFrame:
    """Share held by the k largest buyers, for k = 1, 5, 10, 20 (largest by count, and largest by value)."""
    by_count = table["n_tenders"].sort_values(ascending=False).reset_index(drop=True)
    by_value = table["value_eur"].sort_values(ascending=False).reset_index(drop=True)
    rows = []
    for k in (1, 5, 10, 20):
        rows.append({
            "top_k_buyers": k,
            "pct_of_tenders_held_by_top_k_by_count": pct(by_count.head(k).sum(), totals["n_tenders"]),
            "pct_of_known_value_held_by_top_k_by_value": pct(by_value.head(k).sum(), totals["value_eur"]),
        })
    return pd.DataFrame(rows)


def question_3(connection: sqlite3.Connection) -> tuple[str, dict]:
    """Question 3: Which buyers have the most tenders and the highest contract value?"""
    totals = known_totals(connection)
    buyers = buyer_table(connection, totals)
    by_count = top_buyers(buyers, "n_tenders")
    by_value = top_buyers(buyers, "value_eur")
    concentration = buyer_concentration(buyers, totals)

    # Safety checks: the parts must add up to the totals.
    assert buyers["n_tenders"].sum() == totals["n_tenders"], "buyer tender counts do not add up"
    assert buyers["n_with_value"].sum() == totals["n_with_value"], "buyer value counts do not add up"
    assert abs(buyers["value_eur"].sum() - round(totals["value_eur"])) <= len(buyers), "buyer values do not add up"

    save_csv(buyers.sort_values("n_tenders", ascending=False), "q03_buyers_all.csv")
    save_csv(by_count[["rank", "buyer_id", *BUYER_COLUMNS[1:]]], "q03_top10_buyers_by_count.csv")
    save_csv(by_value[["rank", "buyer_id", *BUYER_COLUMNS[1:]]], "q03_top10_buyers_by_value.csv")
    save_csv(concentration, "q03_buyer_concentration.csv")

    n_buyers = len(buyers)
    n_ten_plus = int((buyers["n_tenders"] >= 10).sum())
    n_no_value = int((buyers["n_with_value"] == 0).sum())
    median_tenders = float(buyers["n_tenders"].median())
    overlap = len(set(by_count["buyer_id"]) & set(by_value["buyer_id"]))
    flagged = int((pd.concat([by_count, by_value])["note"] != "").sum())
    n_flagged_all = int((buyers["note"] != "").sum())
    # Only one name is kept per buyer_id, so the "one name, two buyer_ids" case is visible in this
    # table only if both ids kept the same name. The case "one buyer_id, two names" is always marked.
    if flagged == 0:
        inconsistency_sentence = (
            "None of the buyers in the two top-10 lists is marked in the `note` column "
            f"(it marks {n_flagged_all} buyer(s) in `q03_buyers_all.csv`). The marking can miss the case of one name "
            "used by two `buyer_id` values, because only the most frequent name is kept for each `buyer_id`."
        )
    else:
        inconsistency_sentence = (
            f"{flagged} of the 20 rows above are marked in the `note` column. The marking can miss the case of one "
            "name used by two `buyer_id` values, because only the most frequent name is kept for each `buyer_id`."
        )
    one = concentration.set_index("top_k_buyers")
    c_count = one.loc[10, "pct_of_tenders_held_by_top_k_by_count"]
    c_value = one.loc[10, "pct_of_known_value_held_by_top_k_by_value"]
    top1_count = one.loc[1, "pct_of_tenders_held_by_top_k_by_count"]
    top1_value = one.loc[1, "pct_of_known_value_held_by_top_k_by_value"]

    text = f"""## Question 3: Which buyers have the most tenders and the highest contract value?

Uses: tables `tenders` and `buyers`; columns `buyer_id`, `buyer_name`, `contract_value_eur`.
Base: all {totals['n_tenders']:,} tenders and {n_buyers:,} buyers for the number of tenders; the
{totals['n_with_value']:,} tenders with a value ({pct(totals['n_with_value'], totals['n_tenders']):.1f}%) and
{totals['value_eur']:,.0f} EUR of known contract value for the value figures.

- The 10 buyers with the most tenders hold **{c_count:.1f}%** of all tenders; the largest single buyer holds {top1_count:.1f}%.
- The 10 buyers with the highest known contract value hold **{c_value:.1f}%** of the known value; the largest single
  buyer holds {top1_value:.1f}%.
- Only {overlap} buyers are in both top-10 lists: many tenders and high value are different things.

### Top 10 buyers by number of tenders

{to_markdown_table(by_count[BUYER_COLUMNS])}

### Top 10 buyers by known contract value

{to_markdown_table(by_value[BUYER_COLUMNS])}

### Concentration

{to_markdown_table(concentration)}

**Limits**

- Value figures cover only tenders with a contract value ({pct(totals['n_with_value'], totals['n_tenders']):.1f}% of all).
  A buyer with a low `pct_with_value` is under-represented in the value ranking; {n_no_value:,} of {n_buyers:,} buyers
  have no known value at all. Compare `pct_with_value` before comparing buyers.
- The value ranking depends on a few very large tenders (see question 5); one large tender can move a buyer up the list.
- Buyers are small on average: median {median_tenders:.0f} tenders per buyer, only {n_ten_plus:,} buyers have 10 or more.
- `buyer_id` is an identifier of the source, not a company code. In the source, one `buyer_id` has two names and one
  name belongs to two `buyer_id` values; they were not merged. {inconsistency_sentence} An institution split in two
  would look smaller than it is.
- The ranking says how much a buyer buys in this data, nothing more. Buyers are not ranked by competition measures
  (see "How to read this report").
"""
    return text, {"concentration": concentration, "by_count": by_count, "by_value": by_value,
                  "overlap": overlap, "totals": totals}


# ---------------------------------------------------------------------- question 4

DIVISION_COLUMNS = ["rank", "cpv_division", "n_tenders", "pct_of_tenders", "n_with_value",
                    "pct_with_value", "value_eur", "pct_of_known_value", "pct_mixed", "note"]


def division_table(connection: sqlite3.Connection, totals: dict) -> pd.DataFrame:
    """One row per CPV division (first 2 digits of the tender's CPV code)."""
    # SUM(cpv_mixed): cpv_mixed is 1 when the tender's items belong to more than one division,
    # so the sum is the number of such "mixed" tenders in the division.
    sql = """
        SELECT cpv_division,
               COUNT(*)                                AS n_tenders,
               COUNT(contract_value_eur)               AS n_with_value,
               COALESCE(SUM(contract_value_eur), 0)    AS value_eur,
               SUM(cpv_mixed)                          AS n_mixed
        FROM tenders
        GROUP BY cpv_division
    """
    table = add_share_columns(run_query(connection, sql), totals)
    table["pct_mixed"] = pct(table["n_mixed"], table["n_tenders"])
    table["note"] = table["n_tenders"].map(lambda n: f"n < {MIN_GROUP_SIZE}" if n < MIN_GROUP_SIZE else "")
    return table


def top_divisions(table: pd.DataFrame, sort_column: str) -> pd.DataFrame:
    other = "value_eur" if sort_column == "n_tenders" else "n_tenders"
    top = table.sort_values([sort_column, other, "cpv_division"], ascending=[False, False, True]).head(10)
    top = top.reset_index(drop=True)
    top.insert(0, "rank", top.index + 1)
    return top


def question_4(connection: sqlite3.Connection) -> tuple[str, dict]:
    """Question 4: Which CPV divisions are the largest by number of tenders and by value?"""
    totals = known_totals(connection)
    divisions = division_table(connection, totals)
    by_count = top_divisions(divisions, "n_tenders")
    by_value = top_divisions(divisions, "value_eur")

    assert divisions["n_tenders"].sum() == totals["n_tenders"], "division tender counts do not add up"
    assert divisions["n_with_value"].sum() == totals["n_with_value"], "division value counts do not add up"
    assert divisions["cpv_division"].str.len().eq(2).all(), "a CPV division is not 2 characters"

    save_csv(divisions.sort_values("n_tenders", ascending=False).drop(columns="n_mixed"), "q04_cpv_divisions_all.csv")
    save_csv(by_count[DIVISION_COLUMNS], "q04_top10_divisions_by_count.csv")
    save_csv(by_value[DIVISION_COLUMNS], "q04_top10_divisions_by_value.csv")

    n_div = len(divisions)
    n_small = int((divisions["n_tenders"] < MIN_GROUP_SIZE).sum())
    n_small_value = int((divisions["n_with_value"] < MIN_GROUP_SIZE).sum())
    top5_count = pct(divisions["n_tenders"].nlargest(5).sum(), totals["n_tenders"])
    top5_value = pct(divisions["value_eur"].nlargest(5).sum(), totals["value_eur"])
    overlap5 = len(set(by_count["cpv_division"].head(5)) & set(by_value["cpv_division"].head(5)))
    mixed_all = pct(divisions["n_mixed"].sum(), totals["n_tenders"])
    first_c, first_v = by_count.iloc[0], by_value.iloc[0]

    text = f"""## Question 4: Which CPV divisions are the largest by number of tenders and by value?

Uses: table `tenders`; columns `cpv_division`, `cpv_mixed`, `contract_value_eur`.
Base: all {totals['n_tenders']:,} tenders in {n_div} divisions for counts; the {totals['n_with_value']:,} tenders with
a value ({pct(totals['n_with_value'], totals['n_tenders']):.1f}%) for value figures.

- Largest division by number of tenders: **{first_c['cpv_division']}** ({first_c['n_tenders']:,} tenders,
  {first_c['pct_of_tenders']:.1f}% of all).
- Largest division by known contract value: **{first_v['cpv_division']}** ({first_v['value_eur']:,} EUR,
  {first_v['pct_of_known_value']:.1f}% of the known value).
- The 5 divisions with the most tenders hold {top5_count:.1f}% of all tenders; the 5 with the highest value hold
  {top5_value:.1f}% of the known value. Only {overlap5} of 5 divisions are in both lists.

### Top 10 divisions by number of tenders

{to_markdown_table(by_count[DIVISION_COLUMNS])}

### Top 10 divisions by known contract value

{to_markdown_table(by_value[DIVISION_COLUMNS])}

All {n_div} divisions: `docs/analysis/{YEAR}/q04_cpv_divisions_all.csv`.

**Limits**

- Each tender has ONE CPV code (the most frequent among its items; ties go to the first in the file). {mixed_all:.1f}% of
  tenders have items in more than one division (`pct_mixed`); for them the division describes only part of the purchase.
- {n_small} of {n_div} divisions have fewer than {MIN_GROUP_SIZE} tenders and {n_small_value} have fewer than {MIN_GROUP_SIZE}
  tenders with a value; their shares are unstable and are flagged in `note`.
- Value shares use only tenders with a value; the share of tenders with a value differs between divisions
  (`pct_with_value`). A division with a low `pct_with_value` is under-represented in the value ranking.
- The value ranking depends on a few very large tenders (see question 5).
- CPV names are not in the database, so divisions are shown as codes. Labels would have to come from the official
  CPV list and are not added here.
- This report covers {YEAR} only. Years side by side: `docs/analysis/comparison.md`. Other countries were not compared.
"""
    return text, {"by_count": by_count, "by_value": by_value, "n_div": n_div, "overlap5": overlap5,
                  "mixed_all": mixed_all}


# ---------------------------------------------------------------------- question 5

BUCKET_EDGES = [0, 10_000, 100_000, 1_000_000, 10_000_000, 100_000_000, float("inf")]
BUCKET_LABELS = ["< 10 thousand", "10 thousand - 100 thousand", "100 thousand - 1 million",
                 "1 - 10 million", "10 - 100 million", ">= 100 million"]


def read_values(connection: sqlite3.Connection) -> pd.DataFrame:
    """All known contract values (one row per tender WITH a value) and the tender's category."""
    sql = "SELECT contract_value_eur AS value_eur, main_category FROM tenders WHERE contract_value_eur IS NOT NULL"
    values = run_query(connection, sql)
    values["main_category"] = values["main_category"].fillna(MISSING_LABEL)
    return values


def value_summary(values: pd.DataFrame) -> pd.DataFrame:
    """Typical values: count, total, mean, and percentiles (the median is the 50th percentile)."""
    x = values["value_eur"]
    # quantile(0.5) = the value that half of the tenders are below: the median.
    rows = [("tenders with a value (n)", len(x)), ("total, EUR", x.sum()), ("mean, EUR", x.mean()),
            ("minimum, EUR", x.min())]
    for q in (0.01, 0.10, 0.25, 0.50, 0.75, 0.90, 0.99):
        rows.append((f"percentile {round(q * 100)}, EUR" if q != 0.5 else "median, EUR", x.quantile(q)))
    rows.append(("maximum, EUR", x.max()))
    return pd.DataFrame({"statistic": [name for name, _ in rows],
                         "value": [int(round(number)) for _, number in rows]})


def value_buckets(values: pd.DataFrame) -> pd.DataFrame:
    """How many tenders (and how much value) fall into each size class."""
    # pd.cut sorts every value into a class. right=False means: 10,000 belongs to the NEXT class.
    classes = pd.cut(values["value_eur"], bins=BUCKET_EDGES, labels=BUCKET_LABELS, right=False)
    classes = classes.rename("size_class")  # a name for the new grouping column
    # observed=False: keep a class in the table even if no tender falls into it (it shows 0).
    table = (
        values.groupby(classes, observed=False)
        .agg(n_tenders=("value_eur", "size"), value_eur=("value_eur", "sum"))
        .reset_index()
    )
    table["size_class"] = table["size_class"].astype(str)
    table["pct_of_tenders"] = pct(table["n_tenders"], len(values))
    table["pct_of_known_value"] = pct(table["value_eur"], values["value_eur"].sum())
    table["value_eur"] = whole_euro(table["value_eur"])
    return table


def value_concentration(values: pd.DataFrame) -> pd.DataFrame:
    """Share of the known value held by the largest tenders."""
    x = values["value_eur"].sort_values(ascending=False).reset_index(drop=True)
    total = x.sum()
    rows = []
    for label, count in [("10 largest tenders", 10),
                         ("largest 1% of tenders", int(len(x) * 0.01)),
                         ("largest 10% of tenders", int(len(x) * 0.10)),
                         ("all other tenders (without the 10 largest)", None)]:
        part = x.head(count) if count else x.iloc[10:]
        rows.append({"group": label, "n_tenders": len(part), "value_eur": int(round(part.sum())),
                     "pct_of_known_value": pct(part.sum(), total)})
    return pd.DataFrame(rows)


def value_by_category(connection: sqlite3.Connection, values: pd.DataFrame) -> pd.DataFrame:
    """Median and total known value per main category, with the coverage of the category."""
    counts = run_query(
        connection,
        f"SELECT COALESCE(main_category, '{MISSING_LABEL}') AS main_category, COUNT(*) AS n_tenders "
        "FROM tenders GROUP BY 1",
    )
    grouped = values.groupby("main_category")["value_eur"].agg(
        n_with_value="size", median_eur="median", total_eur="sum"
    ).reset_index()
    table = counts.merge(grouped, on="main_category", how="left")
    table["pct_with_value"] = pct(table["n_with_value"], table["n_tenders"])
    table["pct_of_known_value"] = pct(table["total_eur"], values["value_eur"].sum())
    table["median_eur"] = whole_euro(table["median_eur"])
    table["total_eur"] = whole_euro(table["total_eur"])
    table["note"] = table["n_with_value"].map(lambda n: f"n < {MIN_GROUP_SIZE}" if n < MIN_GROUP_SIZE else "")
    return table.sort_values("n_with_value", ascending=False).reset_index(drop=True)


def question_5(connection: sqlite3.Connection) -> tuple[str, dict]:
    """Question 5: What does the distribution of contract values look like?"""
    totals = known_totals(connection)
    values = read_values(connection)
    summary = value_summary(values)
    buckets = value_buckets(values)
    concentration = value_concentration(values)
    by_category = value_by_category(connection, values)

    assert len(values) == totals["n_with_value"], "number of values differs from the database"
    assert buckets["n_tenders"].sum() == len(values), "size classes do not add up"
    assert abs(buckets["value_eur"].sum() - values["value_eur"].sum()) <= len(buckets), "class values do not add up"
    assert (values["value_eur"] > 0).all(), "a value is zero or negative"
    assert by_category["n_with_value"].sum() == len(values), "category counts do not add up"

    save_csv(summary, "q05_value_summary.csv")
    save_csv(buckets, "q05_value_size_classes.csv")
    save_csv(concentration, "q05_value_concentration.csv")
    save_csv(by_category, "q05_value_by_category.csv")

    stat = summary.set_index("statistic")["value"]
    median, mean, total = stat["median, EUR"], stat["mean, EUR"], stat["total, EUR"]
    top10 = concentration.iloc[0]
    top1pct = concentration.iloc[1]
    top10pct = concentration.iloc[2]
    rest = concentration.iloc[3]

    text = f"""## Question 5: What does the distribution of contract values look like?

Uses: table `tenders`; columns `contract_value_eur`, `main_category`.
Base: the **{len(values):,} tenders with a contract value** ({pct(len(values), totals['n_tenders']):.1f}% of all
{totals['n_tenders']:,}); known contract value in total {total:,} EUR.

- The **median** contract value is **{median:,} EUR**; the mean is {mean:,} EUR. The mean is far above the median, so the
  median describes a typical tender better.
- The 10 largest tenders hold **{top10['pct_of_known_value']:.1f}%** of the known value; the largest 1% of tenders
  ({top1pct['n_tenders']:,}) hold {top1pct['pct_of_known_value']:.1f}%; the largest 10% ({top10pct['n_tenders']:,})
  hold **{top10pct['pct_of_known_value']:.1f}%**.

### Summary

{to_markdown_table(summary)}

### Size classes

{to_markdown_table(buckets)}

### How concentrated is the value?

{to_markdown_table(concentration)}

### By main category

{to_markdown_table(by_category)}

**Limits**

- Only {len(values):,} of {totals['n_tenders']:,} tenders have a contract value; the rest ({totals['n_tenders'] - len(values):,})
  are not in these figures. The share with a value differs by category (`pct_with_value`; see also question 1).
- The distribution is very uneven: the 10 largest tenders hold {top10['pct_of_known_value']:.1f}% of the value, and the
  other {rest['n_tenders']:,} tenders {rest['pct_of_known_value']:.1f}%. Totals and means move a lot with a few tenders;
  medians and size classes are more stable.
- Very large values are statistical outliers in this data. They were not corrected or removed and are not known to be
  errors. The largest value is {stat['maximum, EUR']:,} EUR.
- The value of a tender is the sum over its lots of the largest award value inside each lot, EUR only (rule in
  `docs/data_sources.md`). In {LOTS_WITH_DIFFERENT_AWARD_VALUES[YEAR]} lots with several different award values the largest was used, which may understate
  those tenders. Awards in other currencies are left out.
- It is the contract value from the awards, not the estimated value of the tender (question 8).
- Category medians differ strongly (`works` is much larger); mixing categories in one average would hide this.
"""
    return text, {"summary": summary, "buckets": buckets, "concentration": concentration,
                  "by_category": by_category}


# ---------------------------------------------------------------------- question 2

MONTH_COLUMNS = ["month", "n_tenders", "pct_of_tenders", "n_with_value", "pct_with_value", "value_eur",
                 "pct_of_known_value", "largest_tender_eur", "pct_from_largest_tender"]


def month_table(connection: sqlite3.Connection, totals: dict) -> pd.DataFrame:
    """One row per record month: tenders, tenders with a value, known value, and the largest tender."""
    # substr(record_date, 1, 7) keeps the first 7 characters of "2023-05-17", which is "2023-05".
    # MAX(...) is the largest single contract value in the month.
    sql = """
        SELECT substr(record_date, 1, 7)                  AS month,
               COUNT(*)                                    AS n_tenders,
               COUNT(contract_value_eur)                   AS n_with_value,
               COALESCE(SUM(contract_value_eur), 0)        AS value_eur,
               COALESCE(MAX(contract_value_eur), 0)        AS largest_tender_eur
        FROM tenders
        GROUP BY month
        ORDER BY month
    """
    table = run_query(connection, sql)
    # How much of the month's value comes from its single largest tender (before rounding to whole euros).
    table["pct_from_largest_tender"] = pct(table["largest_tender_eur"], table["value_eur"])
    table = add_share_columns(table, totals)
    table["largest_tender_eur"] = whole_euro(table["largest_tender_eur"])
    return table


def question_2(connection: sqlite3.Connection) -> tuple[str, dict]:
    """Question 2: How many tenders, and how much contract value, per record month?"""
    totals = known_totals(connection)
    months = month_table(connection, totals)

    assert months["n_tenders"].sum() == totals["n_tenders"], "month tender counts do not add up"
    assert months["n_with_value"].sum() == totals["n_with_value"], "month value counts do not add up"
    assert months["month"].str.fullmatch(f"{YEAR}-\\d{{2}}").all(), f"a record date is outside {YEAR} or malformed"

    save_csv(months[MONTH_COLUMNS], "q02_tenders_by_record_month.csv")

    busiest = months.loc[months["n_tenders"].idxmax()]
    quietest = months.loc[months["n_tenders"].idxmin()]
    top_value = months.loc[months["value_eur"].idxmax()]
    low_value = months.loc[months["value_eur"].idxmin()]
    cov_low, cov_high = months["pct_with_value"].min(), months["pct_with_value"].max()
    # Tenders that have an end date, and how many of those have an end date earlier than the record date.
    ends = run_query(
        connection,
        "SELECT COUNT(tender_end_date) AS n_end, "
        "COALESCE(SUM(tender_end_date < substr(record_date, 1, 10)), 0) AS n_before FROM tenders",
    ).iloc[0]
    n_end, n_end_before = int(ends["n_end"]), int(ends["n_before"])

    text = f"""## Question 2: How many tenders, and how much contract value, per record month?

Uses: table `tenders`; columns `record_date`, `contract_value_eur`.
Base: all {totals['n_tenders']:,} tenders for counts; the {totals['n_with_value']:,} tenders with a value
({pct(totals['n_with_value'], totals['n_tenders']):.1f}%) for value figures. Months are the **record date** of the
tender record (field `date` of the source), not a publication date.

- Tenders per record month range from {quietest['n_tenders']:,} ({quietest['month']}) to {busiest['n_tenders']:,}
  ({busiest['month']}).
- Known contract value per record month ranges from {low_value['value_eur']:,} EUR ({low_value['month']}) to
  {top_value['value_eur']:,} EUR ({top_value['month']}); the highest month holds {top_value['pct_of_known_value']:.1f}% of the
  known value, and {top_value['pct_from_largest_tender']:.1f}% of that month's value comes from its single largest tender.

### Tenders and known contract value by record month

{to_markdown_table(months[MONTH_COLUMNS])}

**Limits**

- The meaning of the record date is not documented in the data. For {n_end_before:,} of the {n_end:,} tenders that have a tender end
  date, the end date is earlier than the record date, so it is not "published before the deadline". These months are
  not publication months and nothing here says when a tender was published or awarded.
- The share of tenders with a value differs between months ({cov_low:.1f}% to {cov_high:.1f}%); month-to-month changes in
  value partly reflect what was recorded.
- Month values depend on a few very large tenders (see question 5); one tender can decide which month is highest.
- This is one year. A seasonal pattern cannot be told from a single year, and none is claimed (years side by side: `docs/analysis/comparison.md`).
"""
    return text, {"months": months, "busiest": busiest, "quietest": quietest, "top_value": top_value}


# ---------------------------------------------------- shared data for questions 6, 7 and 8


def read_frame(connection: sqlite3.Connection) -> pd.DataFrame:
    """The columns of `tenders` needed for questions 6-8 (one row per tender, no text, no names)."""
    sql = """
        SELECT procurement_method, main_category, cpv_division, bids_status, n_lots,
               electronic_bids_total      AS total_bids,
               electronic_bids_min_lot    AS min_lot_bids,
               electronic_bids_max_lot    AS max_lot_bids,
               contract_value_eur, estimated_value_eur
        FROM tenders
    """
    frame = run_query(connection, sql)
    frame["procurement_method"] = frame["procurement_method"].fillna(MISSING_LABEL)
    frame["main_category"] = frame["main_category"].fillna(MISSING_LABEL)
    frame["has_bid_data"] = frame["bids_status"] != "no_electronic_data"
    return frame


def safe_pct(part: float, whole: float) -> float:
    """Percentage with one decimal, or an empty value when the whole is 0."""
    return float("nan") if whole == 0 else round(100 * part / whole, 1)


def wilson_interval(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """A plausible range (95%) for a share measured on n tenders (the "Wilson interval").

    With few tenders the measured share is uncertain; the range shows by how much. It is plain
    arithmetic: no library is needed. Returns percentages with one decimal.
    """
    if n == 0:
        return float("nan"), float("nan")
    p = successes / n
    denominator = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denominator
    half_width = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denominator
    return round(100 * (centre - half_width), 1), round(100 * (centre + half_width), 1)


# ---------------------------------------------------------------------- question 6

BID_CLASS_EDGES = [-1, 0, 1, 2, 3, 5, 10, float("inf")]
BID_CLASS_LABELS = ["0", "1", "2", "3", "4 - 5", "6 - 10", "11 or more"]


def bid_count_classes(data: pd.DataFrame) -> pd.DataFrame:
    """How many tenders have 0, 1, 2, ... electronic bids in total (all lots added up)."""
    # pd.cut sorts every total into a class. right=True: the class "1" is the interval (0, 1].
    classes = pd.cut(data["total_bids"], bins=BID_CLASS_EDGES, labels=BID_CLASS_LABELS)
    only_complete = classes[data["bids_status"] == "all_lots"]
    # value_counts(sort=False) keeps the classes in their natural order and shows 0 for empty ones.
    table = pd.DataFrame({
        "electronic_bids_in_tender": BID_CLASS_LABELS,
        "n_tenders": classes.value_counts(sort=False).to_numpy(),
        "n_tenders_all_lots": only_complete.value_counts(sort=False).to_numpy(),
    })
    table.insert(2, "pct_of_tenders", pct(table["n_tenders"], len(data)))
    table["pct_all_lots"] = pct(table["n_tenders_all_lots"], len(only_complete))
    return table


def single_bid_indicators(data: pd.DataFrame) -> pd.DataFrame:
    """Counts of the single-bid indicators, for all tenders with data and for the complete ones only."""
    complete = data[data["bids_status"] == "all_lots"]
    definitions = [
        ("every lot with data has exactly 1 electronic bid (max = 1)", lambda d: d["max_lot_bids"] == 1),
        ("at least one lot with data has exactly 1 electronic bid (min = 1)", lambda d: d["min_lot_bids"] == 1),
        ("no electronic bid at all (total = 0)", lambda d: d["total_bids"] == 0),
    ]
    rows = []
    for label, test in definitions:
        n_all, n_complete = int(test(data).sum()), int(test(complete).sum())
        rows.append({
            "indicator": label,
            "n_tenders": n_all, "pct_of_tenders_with_data": safe_pct(n_all, len(data)),
            "n_tenders_all_lots": n_complete, "pct_of_all_lots_tenders": safe_pct(n_complete, len(complete)),
        })
    return pd.DataFrame(rows)


def single_lot_table(data: pd.DataFrame) -> pd.DataFrame:
    """Tenders with exactly one lot: the cleanest case, because the lot total is the tender total."""
    single = data[data["n_lots"] == 1]
    rows = []
    for label, mask in [("0 electronic bids", single["total_bids"] == 0),
                        ("1 electronic bid", single["total_bids"] == 1),
                        ("2 electronic bids", single["total_bids"] == 2),
                        ("3 or more electronic bids", single["total_bids"] >= 3)]:
        rows.append({"single_lot_tenders_with": label, "n_tenders": int(mask.sum()),
                     "pct_of_single_lot_tenders": safe_pct(int(mask.sum()), len(single))})
    return pd.DataFrame(rows)


def question_6(connection: sqlite3.Connection) -> tuple[str, dict]:
    """Question 6: What is the level of competition among tenders with electronic bid data?"""
    totals = known_totals(connection)
    frame = read_frame(connection)
    data = frame[frame["has_bid_data"]]

    classes = bid_count_classes(data)
    indicators = single_bid_indicators(data)
    single_lot = single_lot_table(data)

    assert classes["n_tenders"].sum() == len(data), "bid classes do not add up"
    assert data["total_bids"].notna().all() and data["max_lot_bids"].notna().all(), "bid data has an empty total"
    assert (data["min_lot_bids"] <= data["max_lot_bids"]).all(), "min is above max"
    assert single_lot["n_tenders"].sum() == int((data["n_lots"] == 1).sum()), "single-lot rows do not add up"

    save_csv(classes, "q06_electronic_bids_per_tender.csv")
    save_csv(indicators, "q06_single_bid_indicators.csv")
    save_csv(single_lot, "q06_single_lot_tenders.csv")

    n_data, n_complete = len(data), int((data["bids_status"] == "all_lots").sum())
    n_some = n_data - n_complete
    median, p75, p90 = (data["total_bids"].quantile(q) for q in (0.5, 0.75, 0.9))
    max_row, min_row = indicators.iloc[0], indicators.iloc[1]
    one_bid_single = single_lot.iloc[1]
    n_single_lot = int(single_lot["n_tenders"].sum())

    text = f"""## Question 6: What is the level of competition among tenders with electronic bid data?

Uses: table `tenders`; columns `electronic_bids_total`, `electronic_bids_min_lot`, `electronic_bids_max_lot`,
`bids_status`, `n_lots`.
Base: the **{n_data:,} tenders with electronic bid data** ({pct(n_data, totals['n_tenders']):.1f}% of all
{totals['n_tenders']:,}). {n_complete:,} of them have bid numbers for every lot (`all_lots`); {n_some:,} only for some lots.

- Typical number of electronic bids per tender: median {median:.0f}, 75th percentile {p75:.0f}, 90th percentile {p90:.0f}
  (for the {n_some:,} tenders with data for some lots only, the total is a lower bound).
- **{max_row['n_tenders']:,} tenders ({max_row['pct_of_tenders_with_data']:.1f}% of those with data)** have exactly one
  electronic bid in every lot that has data; {min_row['n_tenders']:,} ({min_row['pct_of_tenders_with_data']:.1f}%) have at
  least one such lot.
- Among the {n_single_lot:,} tenders with a single lot, {one_bid_single['n_tenders']:,}
  ({one_bid_single['pct_of_single_lot_tenders']:.1f}%) have exactly one electronic bid.

### Electronic bids per tender (all lots added up)

{to_markdown_table(classes)}

### Single-bid indicators

{to_markdown_table(indicators)}

### Tenders with a single lot

{to_markdown_table(single_lot)}

**Limits**

- Only {n_data:,} of {totals['n_tenders']:,} tenders ({pct(n_data, totals['n_tenders']):.1f}%) have electronic bid data. For the
  other {totals['n_tenders'] - n_data:,} the level of competition is unknown; they are neither "competitive" nor
  "single-bid", and no share here applies to them.
- Which tenders have bid data is not random (see question 1 and question 7), so these shares describe the tenders with
  data and cannot be applied to all tenders.
- {n_some:,} tenders have bid numbers for only some of their lots; totals are lower bounds, and `max = 1` / `min = 1`
  describe only the lots with data. The columns `n_tenders_all_lots` and `pct_all_lots` show the same figures for the
  {n_complete:,} tenders with complete lot data.
- The source counts electronic bids only. Whether this equals the number of all bids was not verified, so a lot with
  one electronic bid may have had other bids.
- "One electronic bid" is a statistical indicator of low competition in the data. It does not tell why there was one bid
  and says nothing about any buyer or supplier.
"""
    return text, {"classes": classes, "indicators": indicators, "single_lot": single_lot,
                  "n_data": n_data, "n_complete": n_complete, "median": median}


# ---------------------------------------------------------------------- question 7

COMPETITION_COLUMNS = ["n_tenders", "pct_with_bid_data", "n_with_bid_data", "n_single_bid", "pct_single_bid",
                       "range_low", "range_high", "pct_any_single_bid_lot", "median_total_bids", "note"]


def competition_table(frame: pd.DataFrame, column: str) -> pd.DataFrame:
    """For each group of `column`: how many tenders have bid data, and how many have one bid.

    "single bid" = every lot with data has exactly 1 electronic bid (max = 1).
    The shares are measured only on tenders WITH bid data. range_low / range_high is the
    plausible range (95%) of the share, because small groups give uncertain shares.
    """
    rows = []
    for group, part in frame.groupby(column):
        data = part[part["has_bid_data"]]
        n = len(data)
        single = int((data["max_lot_bids"] == 1).sum())
        any_single = int((data["min_lot_bids"] == 1).sum())
        low, high = wilson_interval(single, n)
        rows.append({
            column: group,
            "n_tenders": len(part),
            "pct_with_bid_data": safe_pct(n, len(part)),
            "n_with_bid_data": n,
            "n_single_bid": single,
            "pct_single_bid": safe_pct(single, n),
            "range_low": low,
            "range_high": high,
            "pct_any_single_bid_lot": safe_pct(any_single, n),
            "median_total_bids": float(data["total_bids"].median()) if n else float("nan"),
            "note": f"n < {MIN_GROUP_SIZE} with bid data" if n < MIN_GROUP_SIZE else "",
        })
    table = pd.DataFrame(rows)
    return table.sort_values("n_with_bid_data", ascending=False).reset_index(drop=True)


def question_7(connection: sqlite3.Connection) -> tuple[str, dict]:
    """Question 7: How does competition differ by procurement method, category and CPV division?"""
    frame = read_frame(connection)
    n_all = len(frame)
    # Direct awards are shown on their own (first table) and left OUT of the category and division
    # tables, because they would dominate those groups (see the figures in the first table).
    not_direct = frame[frame["procurement_method"] != "direct"]
    n_direct = int((frame["procurement_method"] == "direct").sum())
    n_direct_data = int(((frame["procurement_method"] == "direct") & frame["has_bid_data"]).sum())

    by_method = competition_table(frame, "procurement_method")
    by_category = competition_table(not_direct, "main_category")
    by_division = competition_table(not_direct, "cpv_division")
    shown_divisions = by_division[by_division["n_with_bid_data"] >= MIN_GROUP_SIZE].reset_index(drop=True)

    for name, table, base in [("method", by_method, frame), ("category", by_category, not_direct),
                              ("division", by_division, not_direct)]:
        assert table["n_tenders"].sum() == len(base), f"{name} groups do not add up"
        assert table["n_with_bid_data"].sum() == int(base["has_bid_data"].sum()), f"{name} bid data does not add up"

    save_csv(by_method, "q07_competition_by_procurement_method.csv")
    save_csv(by_category, "q07_competition_by_category_excl_direct.csv")
    save_csv(by_division, "q07_competition_by_cpv_division_excl_direct.csv")

    def row(table: pd.DataFrame, column: str, value: str) -> pd.Series:
        return table[table[column] == value].iloc[0]

    direct, opened, selective = (row(by_method, "procurement_method", name) for name in ("direct", "open", "selective"))
    n_hidden = len(by_division) - len(shown_divisions)
    cov_low, cov_high = by_method.loc[by_method["n_tenders"] >= MIN_GROUP_SIZE, "pct_with_bid_data"].agg(["min", "max"])
    n_data_not_direct = int(not_direct["has_bid_data"].sum())

    text = f"""## Question 7: How does competition differ by procurement method, category and CPV division?

Uses: table `tenders`; columns `procurement_method`, `main_category`, `cpv_division`, `electronic_bids_*`, `bids_status`.
Base: tenders with electronic bid data in each group. "Single bid" means exactly one electronic bid in every lot with data
(`max = 1`). `range_low`-`range_high` is the plausible range (95%) of the share, which is wide for small groups.
Groups with fewer than {MIN_GROUP_SIZE} tenders with bid data are flagged in `note`.

- Share of tenders with a single bid, by procurement method: **direct {direct['pct_single_bid']:.1f}%**
  (n = {direct['n_with_bid_data']:,}), **open {opened['pct_single_bid']:.1f}%** (n = {opened['n_with_bid_data']:,}),
  **selective {selective['pct_single_bid']:.1f}%** (n = {selective['n_with_bid_data']:,}).
- Direct awards differ strongly from the other methods, so they are shown only in the first table and **left out of the
  category and division tables** ({n_direct:,} direct tenders, {n_direct_data:,} of them with bid data; the category and
  division tables describe the other {n_data_not_direct:,} tenders with bid data).

### By procurement method (direct awards shown separately)

{to_markdown_table(by_method[["procurement_method", *COMPETITION_COLUMNS]])}

### By main category (direct awards left out)

{to_markdown_table(by_category[["main_category", *COMPETITION_COLUMNS]])}

### By CPV division (direct awards left out; divisions with at least {MIN_GROUP_SIZE} tenders with bid data)

{to_markdown_table(shown_divisions[["cpv_division", *COMPETITION_COLUMNS]])}

{n_hidden} further divisions have fewer than {MIN_GROUP_SIZE} tenders with bid data and are only in
`docs/analysis/{YEAR}/q07_competition_by_cpv_division_excl_direct.csv`, flagged. The table is sorted by the number of tenders
with bid data, not by the share, on purpose: it is not a ranking.

**Limits**

- The share is measured only on tenders with bid data, and the share of tenders that have bid data differs between groups
  (`pct_with_bid_data`: from {cov_low:.1f}% to {cov_high:.1f}% between procurement methods with at least {MIN_GROUP_SIZE}
  tenders). A difference between groups can reflect which tenders are recorded, not only competition.
- Methods, categories and divisions overlap (for example, direct awards are a method, not a category). The tables are
  separate views, not an explanation of one by the other, and no model was fitted.
- Division = the most frequent CPV code of the tender; tenders with items in several divisions are counted under one
  division only (see question 4).
- Small groups have wide plausible ranges; differences between groups whose ranges overlap are not distinguishable here.
- The data is one year; electronic bids are counted only; a single electronic bid is an indicator, not an explanation.
- Buyers are deliberately not compared (samples per buyer are too small; see "How to read this report").
"""
    return text, {"by_method": by_method, "by_category": by_category, "shown_divisions": shown_divisions,
                  "direct": direct, "opened": opened, "selective": selective, "n_hidden": n_hidden}


# ---------------------------------------------------------------------- question 8

RATIO_CLASSES = ["below 50% of the estimate", "50% to below 100% of the estimate", "identical to the estimate",
                 "above 100% up to 200% of the estimate", "above 200% of the estimate"]


# Two values are "identical" when they differ by less than half a cent. Comparing in euros (not as a
# ratio) keeps the rule the same for small and large tenders, and it ignores the tiny rounding
# leftovers (about 0.0000000001 EUR) that appear when lot values are added up on a computer.
IDENTICAL_TOLERANCE_EUR = 0.005


def is_identical(contract: pd.Series, estimated: pd.Series) -> pd.Series:
    """True where the contract value and the estimated value differ by less than half a cent."""
    return (contract - estimated).abs() < IDENTICAL_TOLERANCE_EUR


def ratio_classes(ratio: pd.Series, identical: pd.Series) -> pd.DataFrame:
    """Sort tenders into classes by contract value divided by estimated value."""
    masks = [(ratio < 0.5) & ~identical, (ratio >= 0.5) & (ratio < 1) & ~identical, identical,
             (ratio > 1) & (ratio <= 2) & ~identical, (ratio > 2) & ~identical]
    counts = [int(mask.sum()) for mask in masks]
    table = pd.DataFrame({"contract_vs_estimated_value": RATIO_CLASSES, "n_tenders": counts})
    table["pct_of_tenders"] = pct(table["n_tenders"], len(ratio))
    return table


def question_8(connection: sqlite3.Connection) -> tuple[str, dict]:
    """Question 8: How does the contract value compare with the estimated value?"""
    totals = known_totals(connection)
    frame = read_frame(connection)
    n_estimate = int(frame["estimated_value_eur"].notna().sum())
    both = frame[frame["estimated_value_eur"].notna() & frame["contract_value_eur"].notna()
                 & (frame["estimated_value_eur"] > 0)].copy()
    # The ratio: 1.0 means the contract value equals the estimate, 0.5 is half of it, 2.0 is double.
    both["ratio"] = both["contract_value_eur"] / both["estimated_value_eur"]
    both["identical"] = is_identical(both["contract_value_eur"], both["estimated_value_eur"])
    n_both = len(both)

    classes = ratio_classes(both["ratio"], both["identical"])
    percent_of_estimate = (100 * both["ratio"]).quantile([0.10, 0.25, 0.50, 0.75, 0.90]).round(1)
    quantiles = pd.DataFrame({"percentile": ["10th", "25th", "median", "75th", "90th"],
                              "contract_value_as_pct_of_estimate": percent_of_estimate.to_numpy()})

    both["lot_group"] = "lots unknown"
    both.loc[both["n_lots"] == 1, "lot_group"] = "single lot"
    both.loc[both["n_lots"] > 1, "lot_group"] = "several lots"
    rows = []
    for group, part in both.groupby("lot_group"):
        n_identical = int(part["identical"].sum())
        rows.append({"lot_group": group, "n_tenders": len(part), "n_identical": n_identical,
                     "pct_identical": safe_pct(n_identical, len(part)),
                     "median_contract_as_pct_of_estimate": round(100 * float(part["ratio"].median()), 1),
                     "note": f"n < {MIN_GROUP_SIZE}" if len(part) < MIN_GROUP_SIZE else ""})
    by_lots = pd.DataFrame(rows).sort_values("n_tenders", ascending=False).reset_index(drop=True)

    assert classes["n_tenders"].sum() == n_both, "ratio classes do not add up"
    assert by_lots["n_tenders"].sum() == n_both, "lot groups do not add up"
    assert (both["ratio"] > 0).all(), "a ratio is zero or negative"

    save_csv(classes, "q08_contract_vs_estimated_classes.csv")
    save_csv(quantiles, "q08_contract_vs_estimated_percentiles.csv")
    save_csv(by_lots, "q08_identical_by_number_of_lots.csv")

    n_identical = int(classes.loc[classes["contract_vs_estimated_value"] == "identical to the estimate", "n_tenders"].iloc[0])
    pct_identical = safe_pct(n_identical, n_both)
    n_over_10 = int((both["ratio"] > 10).sum())
    median_pct = float(percent_of_estimate.loc[0.50])

    text = f"""## Question 8: How does the contract value compare with the estimated value?

Uses: table `tenders`; columns `contract_value_eur`, `estimated_value_eur`, `n_lots`.
Base: the **{n_both:,} tenders that have both values** ({pct(n_both, totals['n_tenders']):.1f}% of all
{totals['n_tenders']:,}; {pct(n_both, totals['n_with_value']):.1f}% of the {totals['n_with_value']:,} tenders with a
contract value; {n_estimate:,} tenders have an estimated value in EUR). The ratio is contract value divided by estimated value.

- For **{n_identical:,} of {n_both:,} tenders ({pct_identical:.1f}%)** the two values are identical
  ("identical" = they differ by less than 0.005 EUR, half a cent).
- The median contract value is {median_pct:.1f}% of the estimate; {n_over_10:,} tenders have a contract value more than
  10 times the estimate.

### Contract value compared with the estimated value

{to_markdown_table(classes)}

### Percentiles of the contract value as a share of the estimate

{to_markdown_table(quantiles)}

### Identical values by number of lots

{to_markdown_table(by_lots)}

**Limits**

- Only {n_both:,} tenders ({pct(n_both, totals['n_tenders']):.1f}% of all) have both values; the other tenders are not in these
  figures, and whether they differ from these ones was not tested.
- The data does not say why {pct_identical:.1f}% of the values are identical. Where they are, the estimated value tells
  nothing extra about the contract value; this limits what a price comparison based on the estimate can show.
- The estimated value is the tender's estimate; the contract value is the sum of the largest award values per lot. For tenders
  with several lots the two may cover different parts of the purchase, so a difference between them is not a saving or an
  overpayment and cannot be interpreted as one.
- Only EUR values are used; other currencies are left out. Very large ratios are statistical outliers, not known errors.
- A difference between contract and estimated value is not evidence of anything by itself.
"""
    return text, {"classes": classes, "quantiles": quantiles, "by_lots": by_lots, "n_both": n_both,
                  "n_identical": n_identical, "pct_identical": pct_identical, "n_over_10": n_over_10,
                  "n_estimate": n_estimate, "median_pct": median_pct}


# ------------------------------------------------------------------------- report


def coverage_range(table: pd.DataFrame, column: str, pct_column: str) -> tuple[float, float]:
    """Lowest and highest coverage among named groups with at least MIN_GROUP_SIZE tenders."""
    usable = table[(table["n_tenders"] >= MIN_GROUP_SIZE) & (table[column] != MISSING_LABEL)]
    return float(usable[pct_column].min()), float(usable[pct_column].max())


def build_summary(f: dict) -> str:
    """The summary at the top of the report. Every number comes from the questions above it."""
    q1, q2, q3, q4, q5, q6, q7, q8 = (f[key] for key in ("q1", "q2", "q3", "q4", "q5", "q6", "q7", "q8"))
    total, n_value, n_bids = q1["total"], q1["n_with_value"], q1["n_with_bid_data"]
    stat = q5["summary"].set_index("statistic")["value"]
    conc5 = q5["concentration"].set_index("group")["pct_of_known_value"]
    conc3 = q3["concentration"].set_index("top_k_buyers")
    first_count, first_value = q4["by_count"].iloc[0], q4["by_value"].iloc[0]
    method_low, method_high = coverage_range(q1["by_method"], "procurement_method", "pct_with_value")
    cat_low, cat_high = coverage_range(q1["by_category"], "main_category", "pct_with_value")
    bid_low, bid_high = coverage_range(q1["by_method"], "procurement_method", "pct_with_bid_data")
    max_row = q6["indicators"].iloc[0]
    one_lot = q6["single_lot"].iloc[1]
    direct, opened, selective = q7["direct"], q7["opened"], q7["selective"]
    months = q2["months"]

    return f"""## Summary of findings and limits

All figures are for the {YEAR} data in the database ({total:,} tenders). They are statistical descriptions of this data. They
do not explain why anything looks the way it does, and none of them is a statement about any buyer or supplier.

### Findings

- **Coverage.** A contract value in EUR is known for {n_value:,} tenders ({pct(n_value, total):.1f}%); electronic bid data
  exists for {n_bids:,} ({pct(n_bids, total):.1f}%) (question 1).
- **Size.** The median contract value is {stat['median, EUR']:,} EUR. The 10 largest tenders hold
  {conc5['10 largest tenders']:.1f}% of the known value and the largest 10% of tenders hold
  {conc5['largest 10% of tenders']:.1f}% (question 5).
- **Buyers.** The 10 buyers with the highest known value hold {conc3.loc[10, 'pct_of_known_value_held_by_top_k_by_value']:.1f}%
  of it, while the 10 with the most tenders hold {conc3.loc[10, 'pct_of_tenders_held_by_top_k_by_count']:.1f}% of all tenders;
  only {q3['overlap']} buyers are in both lists (question 3).
- **What is bought.** CPV division {first_count['cpv_division']} has the most tenders ({first_count['pct_of_tenders']:.1f}%);
  division {first_value['cpv_division']} has the highest known value ({first_value['pct_of_known_value']:.1f}%)
  (question 4).
- **Over the year.** Tenders per record month range from {months['n_tenders'].min():,} to {months['n_tenders'].max():,}
  (question 2).
- **Competition.** Among the {q6['n_data']:,} tenders with bid data, {max_row['pct_of_tenders_with_data']:.1f}% have exactly
  one electronic bid in every lot with data, and {one_lot['pct_of_single_lot_tenders']:.1f}% of single-lot tenders have one
  (question 6). By procurement method: direct {direct['pct_single_bid']:.1f}%, open {opened['pct_single_bid']:.1f}%,
  selective {selective['pct_single_bid']:.1f}% (question 7).
- **Contract vs estimated value.** For {q8['n_identical']:,} of the {q8['n_both']:,} tenders that have both, the two values
  are identical ({q8['pct_identical']:.1f}%) (question 8).

### Limits that apply to every finding

- **Missing data is not random.** The share of tenders with a contract value ranges from {method_low:.1f}% to
  {method_high:.1f}% between procurement methods and from {cat_low:.1f}% to {cat_high:.1f}% between main categories; bid data
  from {bid_low:.1f}% to {bid_high:.1f}% between methods. Value and competition findings describe the tenders that have the
  data, not all tenders.
- **Value rules.** Contract value is in EUR only, summed over lots using the largest award value per lot (the source repeats
  the same value for several awards). Very large values are statistical outliers; they were not corrected.
- **One CPV code per tender.** It is the most frequent code of the tender's items; {q4['mixed_all']:.1f}% of tenders have
  items in more than one division.
- **Bids.** Only electronic bids are counted, and for some tenders only some lots. A single electronic bid is an indicator
  of low competition, not an explanation.
- **Dates.** The record date has no documented meaning; months are record months, not publication months.
- **One year.** This report does not compare years (see `docs/analysis/comparison.md`), and trends cannot be read from one year.
- **Estimated value.** The estimate is available for few tenders and is often identical to the contract value, so it is a
  weak yardstick.
- **Personal data (GDPR).** No supplier data is used. Buyer names are public bodies; the free-text columns of the database
  were not checked and are not shown here.
"""


def low_coverage_notice(found_1: dict, n_end: int) -> str:
    """The warning printed at the top of the report of a year that is flagged as lower coverage."""
    total = found_1["total"]
    return f"""> **Lower data coverage: {YEAR} is flagged (`low_coverage_year = 1` in the database).**
> Of the {total:,} tenders, {found_1['n_with_value']:,} ({pct(found_1['n_with_value'], total):.1f}%) have a contract value,
> {found_1['n_with_bid_data']:,} ({pct(found_1['n_with_bid_data'], total):.1f}%) have electronic bid data and
> {n_end:,} ({pct(n_end, total):.1f}%) have a tender end date. Other years have more complete data, so the figures
> below describe a smaller and differently composed part of the tenders. They are not comparable with other years and
> are not used for conclusions or for model training. What is known about the difference: `docs/data_sources.md`.

"""


def build_report(total: int, summary: str, sections: list[str], notice: str = "") -> str:
    """Put the report together: header, summary of findings and limits, reading rules, all sections."""
    return f"""# Public Money X-Ray: basic analysis of Lithuanian public procurement, {YEAR}

_Generated by `src/analysis.py` from `data/processed/public_money.db`. Do not edit by hand: the file is
overwritten on every run._

{notice}{summary}
## How to read this report

- Data: OpenTender Lithuania (via the Open Contracting Partnership registry), year {YEAR}, {total:,} tenders.
  License CC BY-NC-SA 4.0. What was verified about the data: `docs/data_sources.md`.
- Every table shows the number of tenders (`n_...`) behind each figure. Groups with fewer than {MIN_GROUP_SIZE} tenders
  are flagged in the `note` column.
- Wording is statistical. A pattern in the data is not an explanation and says nothing about reasons.
- Buyers are not ranked by their share of single-bid tenders: the samples are too small, and such a ranking would
  point at institutions without a basis. Competition is analysed by CPV division, procurement method and category.
- Each result is followed by its limits. The limits are part of the result.
- All tables are also saved as CSV files in `docs/analysis/{YEAR}/` (`qNN_...csv`, NN = question number).

{chr(10).join(sections)}
## Not covered here

- Prices compared with a model of what is typical (planned for Phase 5, with an evaluation).
- Suppliers (not loaded, personal-data question open) and the text columns of tenders.
- Other years: each year has its own report; the years side by side are in `docs/analysis/comparison.md`.
"""


def run_year(year: int) -> dict:
    """Make the report and the CSV files of one year. Returns a few numbers for the final check."""
    set_year(year)
    connection = connect_read_only(year)
    try:
        is_flagged = bool(run_query(connection, "SELECT MAX(low_coverage_year) AS flag FROM tenders")["flag"].iloc[0])
        n_end = int(run_query(connection, "SELECT COUNT(tender_end_date) AS n FROM tenders")["n"].iloc[0])
        text_1, found_1 = question_1(connection)
        text_2, found_2 = question_2(connection)
        text_3, found_3 = question_3(connection)
        text_4, found_4 = question_4(connection)
        text_5, found_5 = question_5(connection)
        text_6, found_6 = question_6(connection)
        text_7, found_7 = question_7(connection)
        text_8, found_8 = question_8(connection)
    finally:
        connection.close()

    facts = {"q1": found_1, "q2": found_2, "q3": found_3, "q4": found_4, "q5": found_5,
             "q6": found_6, "q7": found_7, "q8": found_8}
    sections = [text_1, text_2, text_3, text_4, text_5, text_6, text_7, text_8]
    notice = low_coverage_notice(found_1, n_end) if is_flagged else ""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "report.md").write_text(
        build_report(found_1["total"], build_summary(facts), sections, notice), encoding="utf-8")
    print_year(year, found_1, found_2, found_3, found_4, found_5, found_6, found_7, found_8)
    return {"total": found_1["total"], "n_with_value": found_1["n_with_value"],
            "n_with_bid_data": found_1["n_with_bid_data"]}


def print_year(year, found_1, found_2, found_3, found_4, found_5, found_6, found_7, found_8) -> None:
    """Print the aggregated results of one year to the terminal."""
    print("\n" + "#" * 60)
    print(f"YEAR {year}")
    print("Question 1: coverage of the data")
    print(f"Tenders: {found_1['total']:,}")
    print(f"With contract value: {found_1['n_with_value']:,} ({100 * found_1['n_with_value'] / found_1['total']:.1f}%)")
    print(f"With electronic bid data: {found_1['n_with_bid_data']:,} "
          f"({100 * found_1['n_with_bid_data'] / found_1['total']:.1f}%)")

    months = found_2["months"]
    print(f"Q2 record months: {len(months)} months, {months['n_tenders'].min():,} to {months['n_tenders'].max():,} tenders per month")
    print(f"Q3 top-10 buyers hold {found_3['concentration'].set_index('top_k_buyers').loc[10, 'pct_of_tenders_held_by_top_k_by_count']:.1f}% of tenders")
    print(f"Q4 CPV divisions: {found_4['n_div']}")
    stat = found_5["summary"].set_index("statistic")["value"]
    print(f"Q5 median contract value: {stat['median, EUR']:,} EUR (n = {stat['tenders with a value (n)']:,})")
    ind = found_6["indicators"].iloc[0]
    print(f"Q6 single bid in every lot with data: {ind['n_tenders']:,} of {found_6['n_data']:,} ({ind['pct_of_tenders_with_data']:.1f}%)")
    print(f"Q7 single-bid share by method: direct {found_7['direct']['pct_single_bid']:.1f}%, "
          f"open {found_7['opened']['pct_single_bid']:.1f}%, selective {found_7['selective']['pct_single_bid']:.1f}%")
    print(f"Q8 identical contract/estimated value: {found_8['n_identical']:,} of {found_8['n_both']:,} ({found_8['pct_identical']:.1f}%)")
    print(f"Saved: {OUTPUT_DIR}\\report.md and qNN_*.csv")


# ---------------------------------------------------------------------- comparison between years


def comparison_frames(connection: sqlite3.Connection, years: list[int]) -> dict:
    """All tables of comparison.md for the given years (one DataFrame each), read from the whole database."""
    coverage_rows, monthly, single_rows, median_rows, median_cat_rows = [], {}, [], [], []
    for year in years:
        # connect_read_only(year) shows only one year through temporary views, like in the reports.
        year_connection = connect_read_only(year)
        try:
            frame = read_frame(year_connection)
            row = run_query(year_connection,
                            "SELECT COUNT(*) AS n_tenders, COUNT(contract_value_eur) AS n_with_value, "
                            "COUNT(tender_end_date) AS n_with_end_date FROM tenders").iloc[0]
            months = run_query(year_connection,
                               "SELECT substr(record_date, 6, 2) AS month, COUNT(*) AS n FROM tenders GROUP BY 1")
            values = read_values(year_connection)
        finally:
            year_connection.close()
        n = int(row["n_tenders"])
        n_bids = int(frame["has_bid_data"].sum())
        coverage_rows.append({"year": year, "n_tenders": n,
                              "n_with_value": int(row["n_with_value"]), "pct_with_value": safe_pct(row["n_with_value"], n),
                              "n_with_bid_data": n_bids, "pct_with_bid_data": safe_pct(n_bids, n),
                              "n_with_end_date": int(row["n_with_end_date"]),
                              "pct_with_end_date": safe_pct(row["n_with_end_date"], n)})
        monthly[year] = months.set_index("month")["n"]

        # Single-bid share (every lot with data has exactly 1 electronic bid), by procurement method.
        parts = frame.copy()
        parts["group"] = parts["procurement_method"]
        everything = frame.assign(group="all methods")
        not_direct = frame[frame["procurement_method"] != "direct"].assign(group="all methods except direct")
        for part in (parts, everything, not_direct):
            table = competition_table(part, "group")
            table.insert(0, "year", year)
            single_rows.append(table)

        median_rows.append({"year": year, "n_with_value": len(values),
                            "pct_with_value": safe_pct(len(values), n),
                            "median_eur": int(round(values["value_eur"].median())),
                            "mean_eur": int(round(values["value_eur"].mean()))})
        for category, part in values.groupby("main_category"):
            median_cat_rows.append({"main_category": category, "year": year, "n_with_value": len(part),
                                    "median_eur": int(round(part["value_eur"].median())),
                                    "note": f"n < {MIN_GROUP_SIZE}" if len(part) < MIN_GROUP_SIZE else ""})

    month_table = pd.DataFrame(monthly).sort_index().fillna(0).astype(int)
    month_table.loc["all months"] = month_table.sum()
    month_table = month_table.reset_index().rename(columns={"index": "month"})
    month_table["month"] = month_table["month"].astype(str)
    month_table.columns = [str(column) for column in month_table.columns]  # years as text for the table
    single = pd.concat(single_rows, ignore_index=True)
    order = {"direct": 0, "open": 1, "selective": 2, "all methods": 8, "all methods except direct": 9}
    single["_order"] = single["group"].map(lambda g: order.get(g, 5))
    single = single.sort_values(["_order", "group", "year"]).drop(columns="_order").reset_index(drop=True)
    single = single.rename(columns={"group": "procurement_method"})
    return {
        "coverage": pd.DataFrame(coverage_rows),
        "months": month_table,
        "single": single[["procurement_method", "year", "n_tenders", "n_with_bid_data", "pct_with_bid_data",
                          "n_single_bid", "pct_single_bid", "range_low", "range_high", "note"]],
        "median": pd.DataFrame(median_rows),
        "median_category": pd.DataFrame(median_cat_rows).sort_values(["main_category", "year"]).reset_index(drop=True),
    }


def share_sentence(single: pd.DataFrame, method: str) -> str:
    """One sentence about the single-bid share of one procurement method over the comparable years."""
    part = single[single["procurement_method"] == method]
    if (part["n_with_bid_data"] < MIN_GROUP_SIZE).any():
        return f"- `{method}`: at least one year has fewer than {MIN_GROUP_SIZE} tenders with bid data; no statement."
    low, high = part["pct_single_bid"].min(), part["pct_single_bid"].max()
    # If the largest "range_low" is not above the smallest "range_high", one share is inside the range of every year.
    common = part["range_low"].max() <= part["range_high"].min()
    verdict = ("the 95% ranges of all years overlap, so the differences between these years are not distinguishable "
               "at this sample size" if common else
               "the 95% ranges of at least two years do not overlap; this is a statistical difference in the "
               "recorded data, not an explanation")
    sizes = ", ".join(f"{int(n):,}" for n in part["n_with_bid_data"])
    return (f"- `{method}`: single-bid share between {low:.1f}% and {high:.1f}% over the years "
            f"(n with bid data per year: {sizes}); {verdict}.")


def build_comparison(connection: sqlite3.Connection) -> str:
    """The text of docs/analysis/comparison.md."""
    flags = run_query(connection, "SELECT source_year AS year, MAX(low_coverage_year) AS flag FROM tenders "
                                  "GROUP BY source_year ORDER BY source_year")
    comparable = [int(y) for y in flags.loc[flags["flag"] == 0, "year"]]
    flagged = [int(y) for y in flags.loc[flags["flag"] == 1, "year"]]
    main = comparison_frames(connection, comparable)
    other = comparison_frames(connection, flagged) if flagged else None
    both = comparison_frames(connection, comparable + flagged)

    # The tenders / with value / with bid data figures must equal the ones printed by the cleaning scripts.
    from build_database import EXPECTED_PER_YEAR
    for row in both["coverage"].itertuples(index=False):
        expected = EXPECTED_PER_YEAR[row.year]
        assert (row.n_tenders, row.n_with_value, row.n_with_bid_data) == (expected[0], expected[1], expected[3]), \
            f"year {row.year}: coverage figures differ from the cleaning scripts"

    cov = main["coverage"]
    flagged_label = ", ".join(str(y) for y in flagged)
    first, last = comparable[0], comparable[-1]
    medians = main["median"]
    cat = main["median_category"]
    single = main["single"]

    def years_range(column: str) -> str:
        return f"{cov[column].min():.1f}% to {cov[column].max():.1f}%"

    sections = [f"""# Public Money X-Ray: years side by side

_Generated by `src/analysis.py` from `data/processed/public_money.db`. Do not edit by hand._

**Read this first.** The years {first}-{last} are compared in the main tables. **{flagged_label} is flagged as lower
coverage** (`low_coverage_year = 1`) and is shown only in separate tables marked "not for comparison"; it is left out of
every statement below. Every row shows `n` (the number of tenders behind it) and the coverage of the data it is based on.
Wording is statistical: a difference in the data is not an explanation and says nothing about any buyer or supplier.
Each year's own report: `docs/analysis/<year>/report.md`.
"""]

    def block(title: str, key: str, intro: str, **kwargs) -> str:
        text = f"## {title}\n\n{intro}\n\n{to_markdown_table(main[key])}\n"
        if other is not None:
            text += (f"\n**{flagged_label} - lower coverage, NOT for comparison (shown separately):**\n\n"
                     f"{to_markdown_table(other[key])}\n")
        return text

    sections.append(f"""## 1. Coverage by year

How much of each year's data has the field at all. All years are in this one table (including {flagged_label}) because
the difference in coverage is the reason for the flag.

{to_markdown_table(both['coverage'])}

Over {first}-{last}: contract value known for {years_range('pct_with_value')} of tenders, electronic bid data for
{years_range('pct_with_bid_data')}, a tender end date for {years_range('pct_with_end_date')}.
""")
    sections.append(block(
        "2. Tenders per record month, by year",
        "months",
        "Number of tenders (`n`) by the month of the record date (not a publication month; the meaning of the date is not "
        "documented). Columns are years."))
    sections.append(block(
        "3. Single-bid share by year and procurement method",
        "single",
        "\"Single bid\" = exactly one electronic bid in every lot with data. The share is measured only on tenders with bid "
        "data (`n_with_bid_data`, `pct_with_bid_data` is how many of the `n_tenders` that is). `range_low` - `range_high` is "
        "the plausible 95% range (Wilson interval). Groups with fewer than "
        f"{MIN_GROUP_SIZE} tenders with bid data are flagged."))
    sections.append(block(
        "4. Median contract value by year",
        "median",
        "Tenders with a known contract value (`n_with_value`, `pct_with_value` of all tenders). The median is used because "
        "a few very large tenders move the mean (shown for reference) a lot."))
    median_category = f"""### Median contract value by main category and year

The mix of categories can change between years, and the categories differ strongly in size, so the categories are shown
too.

{to_markdown_table(cat)}
"""
    if other is not None:
        median_category += (f"\n**{flagged_label} - lower coverage, NOT for comparison:**\n\n"
                            f"{to_markdown_table(other['median_category'])}\n")
    sections.append(median_category)

    single_lines = "\n".join(share_sentence(single, m) for m in ["direct", "open", "selective", "all methods"])
    sections.append(f"""## 5. What is comparable and what is not

**Comparable ({first}-{last}).**

- The same cleaning rules and the same scripts were used for every year, and the 2020 and 2021 files look like the 2022
  and 2023 files in structure and coverage (`docs/data_sources.md`). Coverage is similar: contract value known for
  {years_range('pct_with_value')}, bid data for {years_range('pct_with_bid_data')}, end date for
  {years_range('pct_with_end_date')} of tenders.
- Counts and shares **among the tenders that have the data** can be put next to each other, with their `n` and their
  95% ranges. Differences between years whose ranges overlap are not distinguishable here.
{single_lines}
- Median contract value: {int(medians['median_eur'].min()):,} to {int(medians['median_eur'].max()):,} EUR over the years
  (n with value per year: {", ".join(f"{int(n):,}" for n in medians['n_with_value'])}).

**Not comparable, or not safe to compare.**

- **{flagged_label}.** Much less of the data has a contract value, bid data and an end date (table 1), the tenders per record
  month in November and December differ strongly from the rest of that year (table 2), and more lots have several awards of different values (see
  `docs/data_sources.md`). A figure for {flagged_label} describes a smaller and differently composed part of the tenders,
  so a difference to other years could be caused by what is recorded. It is not used for conclusions.
- **Sums of contract value** (and means) between years: a few very large tenders decide them (see question 5 of each
  report), and only the tenders with a value are in them. Medians and size classes are more stable.
- **Shares among tenders with bid data** apply only to those tenders; they are not shares for all tenders. The part of
  tenders with bid data is different in every year (table 1).
- **Buyers across years.** One `buyer_id` is used for two different organisations in the source (see
  `docs/data_sources.md`), so buyer-level figures across years are not compared here.
- **Months** are record months, not publication or award months. One or two years cannot show a seasonal pattern, and none
  is claimed.
- **Reasons.** Nothing here says why a figure differs between years.
""")
    return "\n".join(sections)


def main() -> None:
    years = years_from_command_line("Basic analysis: one report per year and a comparison between the years.")
    summaries = {}
    for year in years:
        summaries[year] = run_year(year)

    # The comparison is written only when every year was analysed (a run for one year leaves it alone).
    if sorted(years) == sorted(YEARS):
        connection = connect_all_years()
        try:
            text = build_comparison(connection)
        finally:
            connection.close()
        ANALYSIS_ROOT.mkdir(parents=True, exist_ok=True)
        (ANALYSIS_ROOT / "comparison.md").write_text(text, encoding="utf-8")
        print(f"\nSaved: {ANALYSIS_ROOT}\\comparison.md")
    print("\nAll checks passed.")


if __name__ == "__main__":
    main()
