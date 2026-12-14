"""Objective facts for the 60 tenders of the manual-review sheet (a helper for the blind review).

Reads:  docs/anomalies/manual_review_sheet.csv   ONLY the tender_id column and the row order (the sheet is not changed)
        public_money.db: tenders                  estimated value, number of lots, value, method, category
        data/unpacked/<year>/awards.csv           main_ocid, relatedLots, value_amount, value_currency (award rows)
Writes: docs/anomalies/manual_review_facts.csv   same row order as the sheet; ";" separator, utf-8-sig, decimal comma
Does NOT read or write: titles, descriptions, buyer or supplier names, the answer key, or any flagged/anomaly table.
Every tender goes through exactly the same code, so the facts cannot tell flagged from control by construction.

Columns:
  tender_id
  estimated_value_eur       the estimate in the database (empty when the data has none)
  n_lots                    number of lots (database)
  n_award_rows              number of rows for this tender in awards.csv
  n_distinct_award_values   number of different amounts among the award rows in EUR
  same_value_across_lots    yes if one amount (EUR) appears in award rows of two or more different lots
  value_round_thousand      yes if the contract value (database) is a whole multiple of 1,000 EUR
  procurement_method        database column (open / selective / direct / empty)
  procurement_method_code   database column procurement_method_details (the code from the source, not a name)
  main_category             goods / services / works / empty
  (non-EUR award rows are not counted in the amounts; their number is in n_non_eur_award_rows)

Run:    python src/prepare_review_facts.py    (without -I: it imports years.py)
"""

import sqlite3

import pandas as pd

from analysis import DB_PATH
from anomalies import PROJECT_DIR
from prepare_review import SHEET_PATH
from years import unpacked_dir

FACTS_PATH = PROJECT_DIR / "docs" / "anomalies" / "manual_review_facts.csv"
FACT_COLUMNS = ["tender_id", "estimated_value_eur", "n_lots", "n_award_rows", "n_distinct_award_values",
                "same_value_across_lots", "value_round_thousand", "procurement_method", "procurement_method_code",
                "main_category", "n_non_eur_award_rows"]


def yes_no(flag: bool) -> str:
    return "yes" if flag else "no"


def is_round_thousand(value) -> bool:
    """True when the value is a whole multiple of 1,000 (and above zero). Cents are rounded away first."""
    if pd.isna(value) or value <= 0:
        return False
    cents = round(float(value) * 100)
    return cents % 100_000 == 0


def award_facts(awards: pd.DataFrame) -> dict:
    """Facts from the award rows of ONE tender (columns relatedLots, value_amount as number, value_currency)."""
    eur = awards[(awards["value_currency"] == "EUR") & awards["value_amount"].notna()]
    lots_per_amount = eur.groupby("value_amount")["relatedLots"].nunique()
    return {
        "n_award_rows": len(awards),
        "n_distinct_award_values": int(eur["value_amount"].nunique()),
        "same_value_across_lots": yes_no(bool((lots_per_amount >= 2).any())),
        "n_non_eur_award_rows": int((awards["value_currency"].notna() & (awards["value_currency"] != "EUR")).sum()),
    }


def build_facts(ids: list, tenders: pd.DataFrame, awards: pd.DataFrame) -> pd.DataFrame:
    """ids: tender ids in the order of the sheet. tenders: one row per id. awards: award rows of those tenders."""
    tenders = tenders.set_index("main_ocid")
    rows = []
    for tender_id in ids:
        t = tenders.loc[tender_id]
        mine = awards[awards["main_ocid"] == tender_id]
        rows.append({
            "tender_id": tender_id,
            "estimated_value_eur": t["estimated_value_eur"],
            "n_lots": t["n_lots"],
            **award_facts(mine),
            "value_round_thousand": yes_no(is_round_thousand(t["contract_value_eur"])),
            "procurement_method": t["procurement_method"],
            "procurement_method_code": t["procurement_method_details"],
            "main_category": t["main_category"],
        })
    return pd.DataFrame(rows)[FACT_COLUMNS]


def main() -> None:
    sheet = pd.read_csv(SHEET_PATH, sep=";", encoding="utf-8-sig", dtype=str, usecols=["tender_id"])
    ids = list(sheet["tender_id"])

    connection = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)
    try:
        marks = ",".join("?" * len(ids))
        tenders = pd.read_sql_query(
            f"""SELECT main_ocid, source_year, estimated_value_eur, n_lots, contract_value_eur, procurement_method,
                       procurement_method_details, main_category FROM tenders WHERE main_ocid IN ({marks})""",
            connection, params=ids)
    finally:
        connection.close()
    if len(tenders) != len(ids):
        raise SystemExit(f"STOP: found {len(tenders)} of {len(ids)} sheet tenders in the database")

    parts = []
    for year in sorted(tenders["source_year"].unique()):
        path = sorted(unpacked_dir(int(year)).rglob("awards.csv"))[0]
        table = pd.read_csv(path, usecols=["main_ocid", "relatedLots", "value_amount", "value_currency"], dtype=str)
        table = table[table["main_ocid"].isin(ids)]
        table["value_amount"] = pd.to_numeric(table["value_amount"])
        parts.append(table)
    awards = pd.concat(parts, ignore_index=True)

    facts = build_facts(ids, tenders, awards)
    facts.to_csv(FACTS_PATH, index=False, sep=";", decimal=",", encoding="utf-8-sig")
    print(f"Wrote {FACTS_PATH.relative_to(PROJECT_DIR)}: {len(facts)} rows, same order as the sheet")
    print(facts.drop(columns="tender_id").describe(include="all").loc[["count", "unique"]].T.to_string())


if __name__ == "__main__":
    main()
