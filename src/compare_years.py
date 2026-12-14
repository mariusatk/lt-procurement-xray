"""Compare the raw yearly OpenTender files (2022, 2023, 2024) WITHOUT changing anything.

Purpose (multi-year step 1): before the cleaning scripts are made year-aware, find out whether the
yearly files have the same structure and the same kind of content. The main worry is the change of
the national system (CVP IS) on 2024-12-01, which may show up in the last months of the 2024 file.

Reads:  data/unpacked/<year>/...   (only reads)
Writes: nothing. Everything is printed, and ONLY aggregates are printed: counts, shares, quantiles.
        No tender rows, no titles, no buyer or supplier names.

Sections:
  A. files and columns            same files, same columns, how many rows
  B. categories and formats       methods, categories, currencies, id shapes, date range
  C. missing-value rates          overall and per record month (the part that shows a system change)
  D. weekly counts                autumn weeks and the days around 2024-12-01
  E. identifiers across years     are ocids unique across years? do buyer ids stay the same?
  F. values and bids              contract value, estimated value, electronic bids

For 2023 the script recomputes figures we already know (3,479 tenders with a contract value,
4,580,065,294 EUR, 1,967 tenders with bid data). That is the proof that it applies our rules correctly.
"""

from pathlib import Path

import pandas as pd

from years import YEARS

BASE_YEAR = 2023  # the year the cleaning rules were built on; the others are compared with it
UNPACKED = Path(__file__).resolve().parent.parent / "data" / "unpacked"

FILES = ["main.csv", "tender_lots.csv", "tender_items.csv", "awards.csv", "awards_suppliers.csv",
         "awards_items.csv", "awards_documents.csv", "bids_statistics.csv", "bids_details.csv",
         "bids_details_tenderers.csv", "tender_documents.csv", "parties.csv",
         "parties_additionalIdentifiers.csv"]

MAIN_COLUMNS = ["ocid", "date", "buyer_id", "buyer_name", "tender_id", "tender_procurementMethod",
                "tender_mainProcurementCategory", "tender_awardCriteria", "tender_tenderPeriod_endDate",
                "tender_value_amount", "tender_value_currency"]


# ---------------------------------------------------------------------------- reading helpers


def file_path(year: int, name: str) -> Path:
    matches = sorted((UNPACKED / str(year)).rglob(name))
    assert len(matches) == 1, f"{name} for {year}: expected exactly one file, found {len(matches)}"
    return matches[0]


def header(year: int, name: str) -> list[str]:
    return list(pd.read_csv(file_path(year, name), nrows=0).columns)


def read(year: int, name: str, columns: list[str]) -> pd.DataFrame:
    """Read selected columns as TEXT (ids and codes stay exactly as written)."""
    available = header(year, name)
    missing = [column for column in columns if column not in available]
    if missing:
        print(f"   !! {name} {year}: columns not found and skipped: {missing}")
    return pd.read_csv(file_path(year, name), usecols=[c for c in columns if c in available], dtype=str)


def title(text: str) -> None:
    print("\n" + "=" * 100 + f"\n{text}\n" + "=" * 100)


def side_by_side(columns: dict, index_name: str = "") -> pd.DataFrame:
    """A table with one column per year. `columns` maps year -> Series."""
    table = pd.DataFrame(columns)
    table.index.name = index_name
    return table


def show(table: pd.DataFrame, **kwargs) -> None:
    print(table.to_string(**kwargs))


def percent(part, whole) -> float:
    return round(100 * part / whole, 1) if whole else float("nan")


def shape_of(values: pd.Series) -> pd.Series:
    """Replace every digit by 9 and every letter by A, so only the SHAPE of an id is compared."""
    return values.dropna().str.replace(r"[0-9]", "9", regex=True).str.replace(r"[A-Za-z]", "A", regex=True)


# ---------------------------------------------------------------------------- A. files and columns


def section_files() -> None:
    title("A. Files and columns (rows per file; columns that differ from 2023)")
    rows = []
    for name in FILES:
        row = {"file": name}
        base_columns = set(header(BASE_YEAR, name))
        for year in YEARS:
            columns = header(year, name)
            first = pd.read_csv(file_path(year, name), usecols=[0], dtype=str)
            row[f"rows {year}"] = len(first)
            if year != BASE_YEAR:
                only_here = sorted(set(columns) - base_columns)
                only_base = sorted(base_columns - set(columns))
                row[f"new in {year}"] = ", ".join(only_here) or "-"
                row[f"gone in {year}"] = ", ".join(only_base) or "-"
        rows.append(row)
    table = pd.DataFrame(rows).set_index("file")
    show(table[[f"rows {y}" for y in YEARS]])
    for year in YEARS:
        if year == BASE_YEAR:
            continue
        print(f"\nColumn differences, {year} compared with {BASE_YEAR}:")
        changed = table[(table[f"new in {year}"] != "-") | (table[f"gone in {year}"] != "-")]
        if changed.empty:
            print("   none: every file has exactly the same columns.")
        else:
            show(changed[[f"new in {year}", f"gone in {year}"]])


# ---------------------------------------------------------------------------- per-year tender table


def load_year(year: int) -> dict:
    """Everything needed for sections B-F for one year, computed with OUR cleaning rules."""
    main = read(year, "main.csv", MAIN_COLUMNS).rename(columns={"ocid": "main_ocid"})
    main["month"] = main["date"].str[5:7]
    main["date_year"] = main["date"].str[:4]

    awards = read(year, "awards.csv", ["main_ocid", "relatedLots", "value_amount", "value_currency"])
    amount = pd.to_numeric(awards["value_amount"], errors="coerce")
    awards["amount"] = amount
    awards["is_eur"] = amount.notna() & (awards["value_currency"] == "EUR")
    usable = awards[awards["is_eur"]]
    # The same rule as clean_awards.py: per (tender, lot) the largest value, then the lots are added up.
    per_lot = usable.groupby(["main_ocid", "relatedLots"])["amount"].max()
    contract_value = per_lot.groupby(level="main_ocid").sum()

    stats = read(year, "bids_statistics.csv", ["main_ocid", "measure", "relatedLot", "value"])
    electronic = stats[stats["measure"] == "electronicBids"].copy()
    electronic["bids"] = pd.to_numeric(electronic["value"], errors="coerce")
    per_tender_bids = electronic.groupby("main_ocid")["bids"].agg(["sum", "min", "max", "size"])

    items = read(year, "tender_items.csv", ["main_ocid", "classification_id"])
    lots = read(year, "tender_lots.csv", ["main_ocid"])

    flags = pd.DataFrame(index=pd.Index(main["main_ocid"], name="main_ocid"))
    flags["month"] = main["month"].to_numpy()
    flags["method"] = main["tender_procurementMethod"].to_numpy()
    flags["has_value"] = flags.index.isin(contract_value.index)
    flags["has_bids"] = flags.index.isin(per_tender_bids.index)
    flags["has_end_date"] = main["tender_tenderPeriod_endDate"].notna().to_numpy()
    flags["has_estimate"] = main["tender_value_amount"].notna().to_numpy()
    flags["has_cpv"] = flags.index.isin(items.loc[items["classification_id"].notna(), "main_ocid"])
    flags["has_lots"] = flags.index.isin(lots["main_ocid"])
    flags["has_awards"] = flags.index.isin(awards["main_ocid"])
    return {"main": main, "awards": awards, "stats": stats, "electronic": electronic, "items": items,
            "lots": lots, "contract_value": contract_value, "per_tender_bids": per_tender_bids,
            "flags": flags}


# ---------------------------------------------------------------------------- B. categories and formats


def section_formats(data: dict) -> None:
    title("B. Categories, formats and ranges")
    mains = {y: data[y]["main"] for y in YEARS}

    print("Tenders (rows of main.csv) / unique ocid / tenders with no ocid:")
    show(pd.DataFrame({y: {"rows": len(m), "unique ocid": m["main_ocid"].nunique(),
                           "missing ocid": int(m["main_ocid"].isna().sum())} for y, m in mains.items()}))

    print("\nocid prefix (first two parts) - a different prefix would mean a different source system:")
    show(side_by_side({y: m["main_ocid"].str.split("-").str[:2].str.join("-").value_counts() for y, m in mains.items()}).fillna(0).astype(int))

    print("\nRecord date (column `date`): first / last date, and tenders whose date year differs from the file year:")
    show(pd.DataFrame({y: {"first": m["date"].min()[:10], "last": m["date"].max()[:10],
                           "date year != file year": int((m["date_year"] != str(y)).sum())} for y, m in mains.items()}))

    for column, label in [("tender_procurementMethod", "Procurement method (% of tenders)"),
                          ("tender_mainProcurementCategory", "Main category (% of tenders)"),
                          ("tender_value_currency", "Currency of the estimated value (% of tenders)")]:
        print(f"\n{label}:")
        table = side_by_side({y: (100 * m[column].fillna("(empty)").value_counts(normalize=True)).round(1)
                              for y, m in mains.items()}).fillna(0)
        show(table)

    print("\nAward criteria: number of distinct values / top value share (% of tenders):")
    show(pd.DataFrame({y: {"distinct values": m["tender_awardCriteria"].nunique(),
                           "empty %": percent(m["tender_awardCriteria"].isna().sum(), len(m)),
                           "top value %": percent(m["tender_awardCriteria"].value_counts().iloc[0], len(m))}
                       for y, m in mains.items()}))

    print("\nShape of `tender_id` (digits->9, letters->A): the five most common shapes, % of tenders:")
    show(side_by_side({y: (100 * shape_of(m["tender_id"]).value_counts(normalize=True)).round(1).head(5)
                       for y, m in mains.items()}).fillna(0))

    print("\nShape of `buyer_id` (five most common), % of tenders:")
    show(side_by_side({y: (100 * shape_of(m["buyer_id"]).value_counts(normalize=True)).round(1).head(5)
                       for y, m in mains.items()}).fillna(0))

    print("\nCPV codes (tender_items): length of `classification_id` in characters, % of item rows:")
    show(side_by_side({y: (100 * data[y]["items"]["classification_id"].dropna().str.len().value_counts(normalize=True)).round(1)
                       for y in YEARS}).fillna(0))


# ---------------------------------------------------------------------------- C. missing-value rates


INDICATORS = [("has_value", "contract value known (EUR awards)"), ("has_bids", "electronic bid data"),
              ("has_end_date", "tender end date"), ("has_estimate", "estimated value"),
              ("has_cpv", "CPV code"), ("has_lots", "at least one lot"), ("has_awards", "at least one award")]


def section_missing(data: dict) -> None:
    title("C. Share of tenders that HAVE the data (%), overall and by record month")
    overall = pd.DataFrame({y: {label: percent(data[y]["flags"][key].sum(), len(data[y]["flags"]))
                                for key, label in INDICATORS} for y in YEARS})
    print("Overall (% of tenders):")
    show(overall)

    counts = side_by_side({y: data[y]["flags"].groupby("month").size() for y in YEARS}, "month")
    print("\nTenders per record month (n):")
    show(counts)
    for key, label in INDICATORS[:4]:
        table = side_by_side({y: (100 * data[y]["flags"].groupby("month")[key].mean()).round(1) for y in YEARS}, "month")
        print(f"\n{label}: % of tenders in the month")
        show(table)

    print("\nProcurement method inside Oct-Dec (% of tenders of those months):")
    quarter = {}
    for y in YEARS:
        flags = data[y]["flags"]
        last = flags[flags["month"].isin(["10", "11", "12"])]
        quarter[y] = (100 * last["method"].fillna("(empty)").value_counts(normalize=True)).round(1)
    show(side_by_side(quarter).fillna(0))


# ---------------------------------------------------------------------------- D. weekly and daily counts


def section_weeks(data: dict) -> None:
    title("D. Weekly counts in autumn, and the days around 2024-12-01")
    weekly = {}
    for y in YEARS:
        dates = pd.to_datetime(data[y]["main"]["date"].str[:10], errors="coerce")
        weeks = dates.dt.isocalendar().week
        weekly[y] = weeks[weeks >= 40].value_counts().sort_index()
    print("Tenders per ISO week (weeks 40 and later):")
    show(side_by_side(weekly, "week").fillna(0).astype(int))

    print("\nTenders per day, 2024-11-18 ... 2024-12-13 (and the same calendar days in 2023 for reference):")
    rows = {}
    for y in (2024, 2023):
        dates = pd.to_datetime(data[y]["main"]["date"].str[:10], errors="coerce")
        counts = dates.value_counts()
        days = pd.date_range(f"{y}-11-18", f"{y}-12-13")
        rows[y] = pd.Series([int(counts.get(day, 0)) for day in days], index=[d.strftime("%m-%d") for d in days])
    show(side_by_side(rows, "mm-dd"))


# ---------------------------------------------------------------------------- E. identifiers across years


def section_identifiers(data: dict) -> None:
    title("E. Identifiers across years")
    ocids = {y: set(data[y]["main"]["main_ocid"]) for y in YEARS}
    print("ocid in two yearly files at once (should be 0 if ocids are unique across years):")
    for i, a in enumerate(YEARS):
        for b in YEARS[i + 1:]:
            print(f"   {a} and {b}: {len(ocids[a] & ocids[b])}")

    buyers = {y: data[y]["main"][["buyer_id", "buyer_name"]].drop_duplicates() for y in YEARS}
    print("\nBuyers (distinct buyer_id):")
    show(pd.DataFrame({y: {"distinct buyer_id": b["buyer_id"].nunique(),
                           "tenders without buyer_id": int(data[y]["main"]["buyer_id"].isna().sum())}
                       for y, b in buyers.items()}))

    base_ids = set(buyers[BASE_YEAR]["buyer_id"])
    for y in YEARS:
        if y == BASE_YEAR:
            continue
        ids = set(buyers[y]["buyer_id"])
        shared = ids & base_ids
        tenders_with_known_buyer = data[y]["main"]["buyer_id"].isin(base_ids).sum()
        # for shared ids: is the name the same text in both years?
        name_base = buyers[BASE_YEAR].dropna().drop_duplicates("buyer_id").set_index("buyer_id")["buyer_name"]
        name_here = buyers[y].dropna().drop_duplicates("buyer_id").set_index("buyer_id")["buyer_name"]
        both = name_base.index.intersection(name_here.index)
        names_differ = int((name_base.loc[both] != name_here.loc[both]).sum())
        # the same name under a different id (id changed)?
        by_name_base = buyers[BASE_YEAR].dropna().drop_duplicates("buyer_name").set_index("buyer_name")["buyer_id"]
        by_name_here = buyers[y].dropna().drop_duplicates("buyer_name").set_index("buyer_name")["buyer_id"]
        both_names = by_name_base.index.intersection(by_name_here.index)
        id_changed = int((by_name_base.loc[both_names] != by_name_here.loc[both_names]).sum())
        print(f"\n{y} compared with {BASE_YEAR}:")
        print(f"   buyer ids in both years: {len(shared)} of {len(ids)} ids in {y} ({percent(len(shared), len(ids))}%)")
        print(f"   tenders of {y} whose buyer id also exists in {BASE_YEAR}: {tenders_with_known_buyer} "
              f"of {len(data[y]['main'])} ({percent(tenders_with_known_buyer, len(data[y]['main']))}%)")
        print(f"   shared ids whose name text differs: {names_differ}")
        print(f"   names present in both years but with a different id: {id_changed}")


# ---------------------------------------------------------------------------- F. values and bids


def quantiles(series: pd.Series) -> dict:
    q = series.quantile([0.01, 0.25, 0.5, 0.75, 0.95, 0.99])
    return {"n": int(series.size), "min": round(series.min()), "p1": round(q[0.01]), "p25": round(q[0.25]),
            "median": round(q[0.5]), "p75": round(q[0.75]), "p95": round(q[0.95]), "p99": round(q[0.99]),
            "max": round(series.max()), "sum": round(series.sum())}


def section_values(data: dict) -> None:
    title("F. Values and bids")
    print("Contract value per tender, EUR (our rule: per lot the largest EUR award value, lots added up):")
    show(pd.DataFrame({y: quantiles(data[y]["contract_value"]) for y in YEARS}))

    print("\nEstimated value of the tender (main.csv, EUR only), EUR:")
    est = {}
    for y in YEARS:
        main = data[y]["main"]
        values = pd.to_numeric(main["tender_value_amount"], errors="coerce")[main["tender_value_currency"] == "EUR"].dropna()
        est[y] = quantiles(values[values > 0])
    show(pd.DataFrame(est))

    print("\nAwards: currency mix, zero or negative values, lots with several awards:")
    rows = {}
    for y in YEARS:
        awards = data[y]["awards"]
        n = len(awards)
        per_lot = awards.groupby(["main_ocid", "relatedLots"]).size()
        rows[y] = {"award rows": n,
                   "% EUR with value": percent(awards["is_eur"].sum(), n),
                   "% other currency with value": percent((awards["amount"].notna() & ~awards["is_eur"]).sum(), n),
                   "% without value": percent(awards["amount"].isna().sum(), n),
                   "values <= 0": int((awards["amount"] <= 0).sum()),
                   "% lots with >1 award": percent((per_lot > 1).sum(), len(per_lot))}
    show(pd.DataFrame(rows))

    print("\nbids_statistics.csv: rows per `measure` (this file got much smaller in 2024):")
    show(side_by_side({y: data[y]["stats"]["measure"].fillna("(empty)").value_counts() for y in YEARS}).fillna(0).astype(int))

    print("\nElectronic bids (our rule: only measure = electronicBids):")
    rows = {}
    for y in YEARS:
        per_tender = data[y]["per_tender_bids"]
        flags = data[y]["flags"]
        n_lots = len(data[y]["lots"])
        lot_rows = data[y]["electronic"][["main_ocid", "relatedLot"]].drop_duplicates()
        non_direct = flags[flags["method"] != "direct"]
        with_data = non_direct[non_direct["has_bids"]]
        rows[y] = {"tenders with bid data": len(per_tender),
                   "% of tenders": percent(len(per_tender), len(flags)),
                   "lot rows in tender_lots": n_lots,
                   "lots with electronic bid data": len(lot_rows),
                   "% of lots with bid data": percent(len(lot_rows), n_lots),
                   "% tenders with data: every lot has 1 bid (max=1)": percent((per_tender["max"] == 1).sum(), len(per_tender)),
                   "median total electronic bids": float(per_tender["sum"].median()),
                   "non-direct tenders with data": len(with_data)}
    show(pd.DataFrame(rows))


# ---------------------------------------------------------------------------- main


def main() -> None:
    for year in YEARS:
        for name in FILES:
            assert file_path(year, name).exists()
    section_files()
    print("\nLoading and computing tender-level figures for every year (this takes a little while)...")
    data = {year: load_year(year) for year in YEARS}
    section_formats(data)
    section_missing(data)
    section_weeks(data)
    section_identifiers(data)
    section_values(data)

    # Self-check: the 2023 figures that the whole project is built on must come out unchanged.
    f = data[2023]["flags"]
    known = {"tenders": (len(f), 4854), "tenders with contract value": (int(f["has_value"].sum()), 3479),
             "tenders with bid data": (int(f["has_bids"].sum()), 1967),
             "contract value sum EUR": (round(data[2023]["contract_value"].sum()), 4580065294)}
    title("Self-check against the known 2023 figures")
    for label, (got, expected) in known.items():
        print(f"   {label}: {got:,}  expected {expected:,}  {'OK' if got == expected else 'DIFFERENT'}")
    assert all(got == expected for got, expected in known.values()), "the script does not reproduce 2023"
    print("\nDone. Nothing was written.")


if __name__ == "__main__":
    main()
