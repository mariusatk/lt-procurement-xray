"""Rule-based review of the 60 sampled tenders: a verdict and a reason code for every row, from explicit rules.

This is NOT an independent expert review. A fixed set of rules (below) is applied to numbers only. The rules
are our own reading of what a data problem often leaves behind, so they are not neutral towards the anomaly method
that they are meant to check (some of the same signs were used in audit_flagged.py).

Reads:  docs/anomalies/manual_review_sheet_original.csv   the sheet as prepared (blind, verdicts empty); if this backup
                                                          does not exist yet, it is made from manual_review_sheet.csv
        docs/anomalies/manual_review_facts.csv            objective facts per tender id
        NEVER the answer key and NEVER any anomaly table: the rules cannot see which tender was flagged.
Writes: docs/anomalies/manual_review_sheet_original.csv   backup of the original sheet (made once, never overwritten)
        docs/anomalies/manual_review_sheet.csv            the sheet with my_verdict and my_note filled in by the rules
Prints: how many rows got which verdict and reason, and 10 random rows (fixed seed) for a human spot check.
Then run score_review.py to compare with the key.

The rules, in this order (the first one that applies decides):
  R1  multiple_of_estimate_equal_lots   value is a whole multiple m (2 or more) of the estimated value (within 1%) and the
                                        tender has exactly m lots                                   -> looks like data error
  R2  same_value_across_lots            one award amount appears in two or more different lots      -> looks like data error
  R3  small_value_no_estimate_support   value below 1,000 EUR and the estimated value is missing or does not support it
                                        (value / estimate outside 0.5 - 2)                          -> unsure
  R4  near_estimate / near_group_median value / estimate is within 0.5 - 2, or value / group median is within 0.5 - 2
                                                                                                    -> looks plausible
  R5  no_rule_applies                   everything else                                             -> unsure
The estimate is checked before the group median. Thresholds are the constants below; they were set before looking at any result.

Run:    python src/rule_review.py    (without -I: it imports prepare_review.py)
"""

import shutil

import pandas as pd

from anomalies import PROJECT_DIR
from prepare_review import SHEET_PATH

ORIGINAL_PATH = PROJECT_DIR / "docs" / "anomalies" / "manual_review_sheet_original.csv"
FACTS_PATH = PROJECT_DIR / "docs" / "anomalies" / "manual_review_facts.csv"

ERROR, PLAUSIBLE, UNSURE = "looks like data error", "looks plausible", "unsure"
SMALL_VALUE_EUR = 1000
SUPPORT_RANGE = (0.5, 2.0)      # value / reference inside this range = "within 0.5x-2x"
MULTIPLE_TOLERANCE = 0.01       # 1%
SPOT_CHECK_SIZE = 10
SPOT_CHECK_SEED = 20261215

RULE_TEXT = [
    ("R1", "multiple_of_estimate_equal_lots", ERROR,
     "the value is a whole multiple m (2 or more) of the estimated value, within 1%, and the tender has exactly m lots"),
    ("R2", "same_value_across_lots", ERROR, "one award amount appears in two or more different lots"),
    ("R3", "small_value_no_estimate_support", UNSURE,
     "the value is below 1,000 EUR and the estimated value is missing or does not support it (value / estimate outside 0.5-2)"),
    ("R4", "near_estimate / near_group_median", PLAUSIBLE,
     "value / estimated value is within 0.5-2, or else value / group median is within 0.5-2"),
    ("R5", "no_rule_applies", UNSURE, "everything else"),
]


def in_range(ratio: float) -> bool:
    return SUPPORT_RANGE[0] <= ratio <= SUPPORT_RANGE[1]


def classify(value: float, group_median: float, estimate: float, n_lots: float, same_value_across_lots: bool) -> tuple:
    """Apply the rules to one tender. Returns (verdict, reason_code, short_text). Numbers only; NaN means unknown."""
    has_estimate = pd.notna(estimate) and estimate > 0
    ratio = value / estimate if has_estimate else float("nan")

    if has_estimate and pd.notna(n_lots):
        multiple = round(ratio)
        if multiple >= 2 and multiple == int(n_lots) and abs(ratio - multiple) / multiple <= MULTIPLE_TOLERANCE:
            return ERROR, "multiple_of_estimate_equal_lots", f"value is {multiple}x the estimate and there are {multiple} lots"
    if same_value_across_lots:
        return ERROR, "same_value_across_lots", "the same award amount appears in different lots"
    if value < SMALL_VALUE_EUR and not (has_estimate and in_range(ratio)):
        why = "no estimated value" if not has_estimate else f"value is {ratio:.2f}x the estimate"
        return UNSURE, "small_value_no_estimate_support", f"value below {SMALL_VALUE_EUR:,} EUR; {why}"
    if has_estimate and in_range(ratio):
        return PLAUSIBLE, "near_estimate", f"value is {ratio:.2f}x the estimate"
    if group_median > 0 and in_range(value / group_median):
        return PLAUSIBLE, "near_group_median", f"value is {value / group_median:.2f}x the group median"
    return UNSURE, "no_rule_applies", "no rule applies"


def number(text: str) -> float:
    """Sheet and facts use a decimal comma and empty text for 'missing'."""
    text = str(text).strip()
    return float(text.replace(",", ".")) if text else float("nan")


def apply_rules(sheet: pd.DataFrame, facts: pd.DataFrame) -> pd.DataFrame:
    """sheet and facts hold text (as read with dtype=str). Returns the sheet with my_verdict, my_note and a column 'reason'."""
    if list(sheet["tender_id"]) != list(facts["tender_id"]):
        raise SystemExit("STOP: the sheet and the facts file do not have the same tender ids in the same order")
    result = sheet.copy()
    verdicts, codes, notes = [], [], []
    for row, fact in zip(sheet.itertuples(), facts.itertuples()):
        verdict, code, text = classify(
            value=number(row.value_eur), group_median=number(row.group_median_eur),
            estimate=number(fact.estimated_value_eur), n_lots=number(fact.n_lots),
            same_value_across_lots=fact.same_value_across_lots == "yes")
        verdicts.append(verdict)
        codes.append(code)
        notes.append(f"rule-based: {code} ({text})")
    result["my_verdict"], result["my_note"], result["reason"] = verdicts, notes, codes
    return result


def spot_check(result: pd.DataFrame, facts: pd.DataFrame) -> str:
    """10 random rows (fixed seed) with the numbers, the facts, the verdict and the reason, for a human check."""
    chosen = result.sample(SPOT_CHECK_SIZE, random_state=SPOT_CHECK_SEED)
    by_id = facts.set_index("tender_id")
    blocks = []
    for number_, row in enumerate(chosen.itertuples(), 1):
        f = by_id.loc[row.tender_id]
        blocks.append(
            f"{number_:>2}. {row.tender_id}  (year {row.year})\n"
            f"    value {row.value_eur} EUR, group median {row.group_median_eur} EUR, fold from median {row.fold_from_median}\n"
            f"    estimate {f.estimated_value_eur or '-'} EUR, lots {f.n_lots}, award rows {f.n_award_rows}, "
            f"distinct award values {f.n_distinct_award_values}, same value across lots {f.same_value_across_lots}, "
            f"round thousand {f.value_round_thousand}, method {f.procurement_method or '-'} ({f.procurement_method_code or '-'}), "
            f"category {f.main_category or '-'}\n"
            f"    RULE VERDICT: {row.my_verdict}   reason: {row.reason}")
    return "\n".join(blocks)


def read_text_table(path) -> pd.DataFrame:
    return pd.read_csv(path, sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False)


def main() -> None:
    if not ORIGINAL_PATH.exists():
        current = read_text_table(SHEET_PATH)
        if (current["my_verdict"] != "").any() or (current["my_note"] != "").any():
            raise SystemExit("STOP: the sheet already has verdicts or notes and there is no backup; "
                             "refusing to overwrite them. Save a copy first.")
        shutil.copyfile(SHEET_PATH, ORIGINAL_PATH)
        print(f"Backup of the original sheet: {ORIGINAL_PATH.relative_to(PROJECT_DIR)}")
    original = read_text_table(ORIGINAL_PATH)
    facts = read_text_table(FACTS_PATH)

    result = apply_rules(original, facts)
    result.drop(columns="reason").to_csv(SHEET_PATH, index=False, sep=";", encoding="utf-8-sig")
    print(f"Filled my_verdict and my_note in {SHEET_PATH.relative_to(PROJECT_DIR)} ({len(result)} rows)\n")
    print("Verdicts and reasons (all 60 rows together; the rules do not know which tenders were flagged):")
    print(result.groupby(["my_verdict", "reason"]).size().to_string())
    print(f"\nSpot check: {SPOT_CHECK_SIZE} random rows (seed {SPOT_CHECK_SEED})\n")
    print(spot_check(result, facts))


if __name__ == "__main__":
    main()
