"""Compare the filled manual-review sheet with the answer key, in plain words.

Reads:  docs/anomalies/manual_review_sheet.csv                 your filled sheet (";" separated, utf-8-sig)
        data/processed/anomalies/manual_review_key.csv         the answer key (flagged value statuses vs unflagged controls)
Writes: nothing. It only prints.

Reports, for the 30 flagged tenders and the 30 unflagged controls separately: how many you judged
"looks like data error", "looks plausible", "unsure" (and how many rows are still empty).
It says nothing about causes. A verdict is your reading of ids and numbers only.

Run:    python src/score_review.py            (or: python src/score_review.py C:/path/to/your_sheet.csv)
"""

import sys
from pathlib import Path

import pandas as pd

from prepare_review import KEY_PATH, SHEET_PATH

ERROR, PLAUSIBLE, UNSURE, EMPTY = "looks like data error", "looks plausible", "unsure", "(not filled in)"
VERDICT_ORDER = [ERROR, PLAUSIBLE, UNSURE, EMPTY]
FLAGGED, CONTROL = "flagged", "control"
FLAGGED_STATUSES = {"unusually_high", "unusually_low"}


def read_sheet(path: Path) -> pd.DataFrame:
    """Read the sheet. Excel may save it as utf-8 (with or without BOM) or in a Windows code page."""
    for encoding in ("utf-8-sig", "cp1257", "cp1252"):
        try:
            return pd.read_csv(path, sep=";", encoding=encoding, dtype=str, keep_default_na=False)
        except UnicodeDecodeError:
            continue
    raise SystemExit(f"STOP: cannot read {path} as text")


def normalise_verdict(text: str) -> str:
    """Map what was typed to one of the three verdicts. Empty -> EMPTY. Anything else -> the text itself (reported)."""
    cleaned = " ".join(str(text).strip().lower().split())
    if cleaned == "":
        return EMPTY
    if cleaned in (ERROR, "data error", "error"):
        return ERROR
    if cleaned in (PLAUSIBLE, "plausible"):
        return PLAUSIBLE
    if cleaned in (UNSURE, "not sure"):
        return UNSURE
    return cleaned  # unknown wording: shown in the report, counted as its own row


def score(sheet: pd.DataFrame, key: pd.DataFrame) -> dict:
    """Join sheet and key; return counts per group and verdict, plus problems found."""
    problems = []
    sheet = sheet.copy()
    sheet["verdict"] = sheet["my_verdict"].map(normalise_verdict)
    key = key.assign(group=key["status"].map(lambda s: FLAGGED if s in FLAGGED_STATUSES else CONTROL))

    missing = set(key["main_ocid"]) - set(sheet["tender_id"])
    extra = set(sheet["tender_id"]) - set(key["main_ocid"])
    if missing:
        problems.append(f"{len(missing)} tenders from the key are not in your sheet")
    if extra:
        problems.append(f"{len(extra)} ids in your sheet are not in the key")
    if sheet["tender_id"].duplicated().any():
        problems.append("some tender ids appear twice in your sheet")
    unknown = sorted(set(sheet["verdict"]) - set(VERDICT_ORDER))
    if unknown:
        problems.append("verdicts not recognised (counted separately): " + ", ".join(f"'{u}'" for u in unknown))

    merged = sheet.merge(key[["main_ocid", "group"]], left_on="tender_id", right_on="main_ocid", how="inner")
    counts = pd.crosstab(merged["group"], merged["verdict"]).reindex(index=[FLAGGED, CONTROL], fill_value=0)
    for column in VERDICT_ORDER:
        if column not in counts.columns:
            counts[column] = 0
    other = [c for c in counts.columns if c not in VERDICT_ORDER]
    return {"counts": counts[VERDICT_ORDER + other], "problems": problems}


def sentence(group_name: str, row: pd.Series) -> str:
    """One plain sentence for one group."""
    total = int(row.sum())
    judged = total - int(row[EMPTY])
    if judged == 0:
        return f"{group_name}: {total} tenders, none judged yet."
    text = (f"{group_name}: of {total} tenders, {int(row[ERROR])} judged 'looks like data error', "
            f"{int(row[PLAUSIBLE])} 'looks plausible', {int(row[UNSURE])} 'unsure'")
    if row[EMPTY]:
        text += f", {int(row[EMPTY])} not filled in yet"
    return text + "."


def report(result: dict) -> str:
    counts = result["counts"]
    lines = ["Manual review result (your verdicts against the answer key)", ""]
    lines.append(sentence("Flagged tenders (statistical anomalies)", counts.loc[FLAGGED]))
    lines.append(sentence("Unflagged controls", counts.loc[CONTROL]))
    flagged, control = counts.loc[FLAGGED], counts.loc[CONTROL]
    if flagged[ERROR] + flagged[PLAUSIBLE] + flagged[UNSURE] and control[ERROR] + control[PLAUSIBLE] + control[UNSURE]:
        lines += ["", f"Judged 'looks like data error': {int(flagged[ERROR])} of {int(flagged.sum())} flagged "
                      f"against {int(control[ERROR])} of {int(control.sum())} controls."]
    lines += ["", "Table (rows: group, columns: your verdict):", counts.to_string()]
    lines += ["", "How to read this: with 30 tenders per group, a difference of a few tenders can easily be chance.",
              "A verdict is a reading of ids and numbers, not a finding about what happened in any procurement.",
              "If controls were judged 'looks like data error' about as often as flagged tenders, the flag does not separate them."]
    if result["problems"]:
        lines += ["", "Problems found in the sheet:"] + [f"  - {p}" for p in result["problems"]]
    return "\n".join(lines)


def main() -> None:
    sheet_path = Path(sys.argv[1]) if len(sys.argv) > 1 else SHEET_PATH
    sheet = read_sheet(sheet_path)
    needed = {"tender_id", "my_verdict"}
    if not needed <= set(sheet.columns):
        raise SystemExit(f"STOP: the sheet needs the columns {sorted(needed)}; found {list(sheet.columns)}")
    key = pd.read_csv(KEY_PATH)
    print(report(score(sheet, key)))


if __name__ == "__main__":
    main()
