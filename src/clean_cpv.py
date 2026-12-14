"""Choose ONE CPV code per tender from tender_items.csv (one year at a time) and save it.

Rule (decided in Phase 2, step 1):
  - cpv_code      : the most frequent 8-digit code among the tender's items.
                    Ties are broken by the code that appears first in the file.
  - cpv_division  : first 2 digits of cpv_code (coarse group, for comparing tenders).
  - n_cpv_codes   : how many different codes the tender's items have.
  - cpv_mixed     : True if the items belong to more than one division.

Raw data in data/raw and data/unpacked is only read, never changed.
Output: data/processed/<year>/tender_cpv.csv (one row per tender).
Only counts are printed - no data rows.

Usage:  python src/clean_cpv.py              (all years in src/years.py)
        python src/clean_cpv.py --year 2023  (one year)
"""

import pandas as pd

from years import processed_dir, unpacked_dir, years_from_command_line


def read_items(year: int) -> pd.DataFrame:
    """Read tender_items.csv with the CPV code as TEXT, so leading zeros survive."""
    matches = sorted(unpacked_dir(year).rglob("tender_items.csv"))
    if not matches:
        raise FileNotFoundError(f"tender_items.csv not found under {unpacked_dir(year)}")
    # dtype=str: "03111000" stays "03111000". As a number it would become 3111000
    # (7 digits) - that was the 7-digit problem found in Phase 1.
    # usecols: we only need two columns, so we do not load the rest.
    items = pd.read_csv(
        matches[0],
        usecols=["main_ocid", "classification_id"],
        dtype={"main_ocid": str, "classification_id": str},
    )
    return items.rename(columns={"classification_id": "cpv_code"})


def strip_check_digit(items: pd.DataFrame) -> int:
    """Turn the long CPV notation "NNNNNNNN-C" into "NNNNNNNN". Returns how many codes were changed.

    The official list writes a CPV code with a check digit after a hyphen ("33100000-1"). The tender data
    normally has only the 8 digits, but one item in the 2020 file has the long form. The 8 digits are the
    code; the last digit only checks it. ONLY this exact form is changed - anything else that is not
    8 digits still stops the script (see check_codes). In 2021-2024 no code has this form.
    """
    long_form = items["cpv_code"].str.fullmatch(r"\d{8}-\d").fillna(False)
    # .str[:8] keeps the first 8 characters, as text, so leading zeros stay.
    items.loc[long_form, "cpv_code"] = items.loc[long_form, "cpv_code"].str[:8]
    return int(long_form.sum())


def check_codes(items: pd.DataFrame) -> None:
    """Stop with a clear error if any CPV code is not exactly 8 digits."""
    # str.fullmatch(r"\d{8}") is True only if the WHOLE text is exactly 8 digits.
    is_valid = items["cpv_code"].str.fullmatch(r"\d{8}")
    # fillna(False): a missing code gives NaN, which must count as invalid.
    # astype(bool): if EVERY code is missing the column is not True/False yet, and ~ would give wrong numbers.
    bad = (~is_valid.fillna(False).astype(bool)).sum()
    if bad > 0:
        raise ValueError(f"{bad:,} CPV codes are not exactly 8 digits - check the raw file.")


def derive_cpv_division(cpv_code: pd.Series) -> pd.Series:
    """Return the CPV division (the first 2 digits) for every code.

    Example: "03111000" -> "03", "45233120" -> "45".
    The result must be a text column (not numbers), so "03" keeps its zero.

    Hint: a pandas text column has a ".str" helper. Slicing works like on a normal
    Python string: "03111000"[:2] gives "03". Try the same with cpv_code.str[...].
    """
    # .str[:2] takes the first 2 characters of every text value in the column.
    return cpv_code.str[:2]


def choose_one_cpv_per_tender(items: pd.DataFrame) -> pd.DataFrame:
    """Return one row per tender: cpv_code, cpv_division, n_cpv_codes, cpv_mixed."""
    # Remember the original order of rows in the file; we need it for the tie-break.
    items = items.reset_index(drop=True)
    items["position"] = items.index

    # Division of every item (this is where your function is used).
    items["division"] = derive_cpv_division(items["cpv_code"])
    if not (items["division"].str.len() == 2).all():
        raise ValueError("derive_cpv_division must return exactly 2 characters for every code.")

    # Step 1: for each (tender, code) pair count the items and remember where it first appears.
    # groupby(...).agg(...) makes one row per group; named aggregation = new_name=(column, function).
    counts = (
        items.groupby(["main_ocid", "cpv_code"])
        .agg(n_items=("position", "size"), first_position=("position", "min"))
        .reset_index()
    )

    # Step 2: sort so the best code of each tender is on top:
    # more items first (ascending=False), then the one that appears earlier in the file.
    counts = counts.sort_values(
        ["main_ocid", "n_items", "first_position"], ascending=[True, False, True]
    )

    # Step 3: keep only the first (= best) row of every tender.
    chosen = counts.drop_duplicates(subset="main_ocid", keep="first")[["main_ocid", "cpv_code"]]

    # Step 4: extra facts about each tender. nunique() = number of different values.
    extra = (
        items.groupby("main_ocid")
        .agg(n_cpv_codes=("cpv_code", "nunique"), n_divisions=("division", "nunique"))
        .reset_index()
    )

    # Step 5: put everything together (merge = join two tables on main_ocid).
    result = chosen.merge(extra, on="main_ocid", how="left")
    result["cpv_division"] = derive_cpv_division(result["cpv_code"])
    result["cpv_mixed"] = result["n_divisions"] > 1

    columns = ["main_ocid", "cpv_code", "cpv_division", "n_cpv_codes", "cpv_mixed"]
    return result[columns].sort_values("main_ocid").reset_index(drop=True)


def clean_year(year: int) -> None:
    items = read_items(year)
    print(f"Item rows read: {len(items):,}")
    n_long = strip_check_digit(items)
    print(f"Codes written with a check digit (NNNNNNNN-C), check digit removed: {n_long:,}")
    check_codes(items)
    print("Codes that are not 8 digits: 0")

    result = choose_one_cpv_per_tender(items)

    # Safety checks: exactly one row per tender, and nothing missing.
    assert result["main_ocid"].is_unique, "a tender appears more than once"
    assert result["main_ocid"].nunique() == items["main_ocid"].nunique(), "a tender got lost"
    assert result["cpv_code"].notna().all(), "a tender has no cpv_code"

    print(f"\nTenders (rows in result): {len(result):,}")
    print(f"Tenders with a missing cpv_code: {result['cpv_code'].isna().sum():,}")
    print(f"Tenders with 1 code:  {(result['n_cpv_codes'] == 1).sum():,}")
    print(f"Tenders with 2+ codes: {(result['n_cpv_codes'] > 1).sum():,}")
    print(f"Mixed-division tenders: {result['cpv_mixed'].sum():,}")
    print(f"Distinct cpv_code values: {result['cpv_code'].nunique():,}")
    print(f"Distinct cpv_division values: {result['cpv_division'].nunique():,}")

    output_path = processed_dir(year) / "tender_cpv.csv"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(output_path, index=False)
    print(f"\nSaved: {output_path}")


def main() -> None:
    for year in years_from_command_line("Choose one CPV code per tender."):
        print(f"\n===== {year} =====")
        clean_year(year)


if __name__ == "__main__":
    main()
