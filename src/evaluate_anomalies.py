"""Evaluation of the unusual-value method (Phase 5): how stable, how sensitive, how different from a simpler method.

There are no labels (nobody has told us which tenders are "really" wrong), so we cannot measure how often the method is
right. What we CAN measure is whether it behaves sensibly:
  1. Stability over time: learn the groups from 2020-2022 only, apply them to 2023. Is the share of unusual values
     in 2023 similar to the share in the years the groups were learned from?
  2. Sensitivity: how much do the results change when the threshold (2.5 / 3.0 / 3.5 / 4.0), the smallest group size
     (30 / 50 / 100) or the depth of the CPV code (2 / 3 digits) change?
  3. Overlap with the simple percentile method (lowest / highest 1% of every group).
  4. A small sample to look at by hand: 30 flagged and 30 unflagged tenders, in a file WITHOUT any title, buyer name or
     the flag (so that the review is blind). The key that says which is which is saved separately.
  5. Year drift: are the values of 2023 higher than those of earlier years in the same groups?

Reads:  data/processed/public_money.db (read-only)
Writes: docs/anomalies/manual_review_sample.csv                  (tender id, year, value, estimated value, lots, ...)
        data/processed/anomalies/manual_review_key.csv          (which sampled tender was flagged; NOT in git)
        docs/anomalies/method_and_evaluation.md                  (generated: method, checks, results, limits)

Run:    python src/evaluate_anomalies.py       (without -I; run src/anomalies.py first only if you want the tables
        in the database - this script computes everything itself and does not need them)
Only aggregates are printed.
"""

import numpy as np
import pandas as pd

from analysis import MIN_GROUP_SIZE, open_database, to_markdown_table
from anomalies import (GROUP_KEYS, OUTPUT_DIR, STATUS_HIGH, STATUS_LOW, STATUS_NONE, STATUS_OK, Z_THRESHOLD,
                       add_group_columns, fit_groups, load_tenders, percentile_flag, score_tenders)
from anomalies import PROJECT_DIR
import rule_review
import score_review

DOCS_DIR = PROJECT_DIR / "docs" / "anomalies"
THRESHOLDS = [2.5, 3.0, 3.5, 4.0]
GROUP_SIZES = [30, 50, 100]
SAMPLE_SIZE = 30          # tenders per side of the manual-review sample
SAMPLE_SEED = 20261214    # fixed, so that the same sample is drawn every time the script runs
FLAGGED = [STATUS_HIGH, STATUS_LOW]


def pct(part: float, whole: float, digits: int = 2) -> str:
    """'0.41%' (or an empty text when the whole is 0)."""
    return "" if whole == 0 else f"{100 * part / whole:.{digits}f}%"


def count_flags(scores: pd.DataFrame) -> dict:
    """Numbers of scored and flagged tenders in a scores table."""
    scored = int((scores["status"] != STATUS_NONE).sum())
    high, low = int((scores["status"] == STATUS_HIGH).sum()), int((scores["status"] == STATUS_LOW).sum())
    return {"scored": scored, "high": high, "low": low, "flagged": high + low}


def fit_and_score(frame: pd.DataFrame, keys: list, min_n: int = MIN_GROUP_SIZE, z: float = Z_THRESHOLD):
    """Learn the groups from `frame` and score the same tenders. Returns (stats, values, scores)."""
    stats, values = fit_groups(frame, keys, min_n)
    return stats, values, score_tenders(frame, stats, values, keys, z)


# ------------------------------------------------------------------------------ the parts of the evaluation


def pooled_results(frame: pd.DataFrame) -> dict:
    """The main result: groups from all of 2020-2023, applied to the same tenders."""
    stats, values, scores = fit_and_score(frame, GROUP_KEYS)
    scored = frame[scores["status"] != STATUS_NONE].join(scores)
    by_year = []
    for year, part in scored.groupby("source_year"):
        flags = count_flags(part)
        by_year.append({"year": str(year), "n_scored": flags["scored"], "unusually_high": flags["high"],
                        "unusually_low": flags["low"], "share_flagged": pct(flags["flagged"], flags["scored"])})
    by_class = []
    for method_class, part in scored.groupby("method_class"):
        flags = count_flags(part)
        by_class.append({"procedure": method_class, "n_scored": flags["scored"], "unusually_high": flags["high"],
                         "unusually_low": flags["low"], "share_flagged": pct(flags["flagged"], flags["scored"])})
    by_category = []
    for category, part in scored.groupby("main_category"):
        flags = count_flags(part)
        by_category.append({"main_category": category, "n_scored": flags["scored"], "unusually_high": flags["high"],
                            "unusually_low": flags["low"], "share_flagged": pct(flags["flagged"], flags["scored"])})
    flagged = scored[scored["status"].isin(FLAGGED)]
    typical = scored[~scored["status"].isin(FLAGGED)]
    # Things that a data error would often leave behind (counts only; the tenders are looked at in the manual review).
    hints = pd.DataFrame([
        {"property": "contract value below 1,000 EUR",
         "flagged": int((flagged["contract_value_eur"] < 1000).sum()), "not_flagged": int((typical["contract_value_eur"] < 1000).sum())},
        {"property": "a lot with several awards of different values (multi_award_lot)",
         "flagged": int(flagged["multi_award_lot"].fillna(0).astype(bool).sum()), "not_flagged": int(typical["multi_award_lot"].fillna(0).astype(bool).sum())},
        {"property": "items in more than one CPV division (cpv_mixed)",
         "flagged": int(flagged["cpv_mixed"].fillna(0).astype(bool).sum()), "not_flagged": int(typical["cpv_mixed"].fillna(0).astype(bool).sum())},
        {"property": "an estimated value exists",
         "flagged": int(flagged["estimated_value_eur"].notna().sum()), "not_flagged": int(typical["estimated_value_eur"].notna().sum())},
        {"property": "several lots (n_lots above 1)",
         "flagged": int((flagged["n_lots"] > 1).sum()), "not_flagged": int((typical["n_lots"] > 1).sum())},
    ])
    hints["flagged_share"] = [pct(a, len(flagged), 1) for a in hints["flagged"]]
    hints["not_flagged_share"] = [pct(a, len(typical), 1) for a in hints["not_flagged"]]
    return {"stats": stats, "values": values, "scores": scores, "scored": scored, "flags": count_flags(scores),
            "by_year": pd.DataFrame(by_year), "by_class": pd.DataFrame(by_class),
            "by_category": pd.DataFrame(by_category), "hints": hints,
            "n_flagged": len(flagged), "n_typical": len(typical)}


def train_test(frame: pd.DataFrame, pooled: dict) -> dict:
    """Learn the groups from 2020-2022, apply them to 2023 (and, for comparison, to the learning years themselves)."""
    train, test = frame[frame["source_year"] <= 2022], frame[frame["source_year"] == 2023]
    stats, values = fit_groups(train, GROUP_KEYS)
    rows = []
    for z in THRESHOLDS:
        own = count_flags(score_tenders(train, stats, values, GROUP_KEYS, z))
        new = count_flags(score_tenders(test, stats, values, GROUP_KEYS, z))
        rows.append({"threshold": z, "learning_years_scored": own["scored"], "learning_years_flagged": own["flagged"],
                     "learning_years_share": pct(own["flagged"], own["scored"]),
                     "2023_scored": new["scored"], "2023_flagged": new["flagged"], "2023_high": new["high"],
                     "2023_low": new["low"], "2023_share": pct(new["flagged"], new["scored"])})
    main = count_flags(score_tenders(test, stats, values, GROUP_KEYS))
    n_value_2023 = int(test["contract_value_eur"].notna().sum())

    # The check against step 1: there the 2020-2022 statistics were also used for groups with fewer than 30 learning
    # tenders, as long as the group has 30 or more tenders over 2020-2023. Reproduce exactly that.
    loose_stats, loose_values = fit_groups(train, GROUP_KEYS, min_n=1)
    loose = score_tenders(test, loose_stats, loose_values, GROUP_KEYS)
    usable_pooled = set(map(tuple, pooled["stats"].loc[pooled["stats"]["usable"], GROUP_KEYS].to_numpy()))
    in_pooled_groups = test[GROUP_KEYS].apply(tuple, axis=1).isin(usable_pooled) & (loose["status"] != STATUS_NONE)
    step1 = count_flags(loose[in_pooled_groups])

    # Year drift: how far are the values of each year from the group medians (all years pooled)? In log10 units.
    scored = pooled["scored"].copy()
    stats_p = pooled["stats"].set_index(GROUP_KEYS)["median_log10"]
    scored["deviation"] = scored["log_value"] - stats_p.reindex(pd.MultiIndex.from_frame(scored[GROUP_KEYS])).to_numpy()
    drift_by_year = scored.groupby("source_year")["deviation"].median()
    early = scored[scored["source_year"] <= 2022]["deviation"].median()
    late = scored[scored["source_year"] == 2023]["deviation"].median()
    return {"table": pd.DataFrame(rows), "usable_groups": int(stats["usable"].sum()), "main": main,
            "n_value_2023": n_value_2023, "n_test": len(test), "step1": step1,
            "drift_by_year": drift_by_year, "drift_fold": 10 ** (late - early) - 1}


def sensitivity(raw: pd.DataFrame, frame: pd.DataFrame, pooled: dict) -> dict:
    """Change one setting at a time: threshold, smallest group, CPV depth."""
    rows = []
    for z in THRESHOLDS:
        flags = count_flags(score_tenders(frame, pooled["stats"], pooled["values"], GROUP_KEYS, z))
        rows.append({"threshold": z, "scored": flags["scored"], "flagged": flags["flagged"], "high": flags["high"],
                     "low": flags["low"], "share_flagged": pct(flags["flagged"], flags["scored"])})
    thresholds = pd.DataFrame(rows)

    rows, base_ids = [], set(pooled["scored"].loc[pooled["scored"]["status"].isin(FLAGGED), "main_ocid"])
    for n in GROUP_SIZES:
        stats, values, scores = fit_and_score(frame, GROUP_KEYS, min_n=n)
        flags = count_flags(scores)
        ids = set(frame.loc[scores["status"].isin(FLAGGED), "main_ocid"])
        rows.append({"smallest_group": n, "usable_groups": int(stats["usable"].sum()), "scored": flags["scored"],
                     "flagged": flags["flagged"], "share_flagged": pct(flags["flagged"], flags["scored"]),
                     "flagged_also_with_n30": f"{len(ids & base_ids)} of {len(ids)}"})
    group_size = pd.DataFrame(rows)

    # CPV depth 3: finer groups (more alike, but smaller). The keys use `cpv_group` instead of `cpv_division`.
    keys3 = ["cpv_group", "main_category", "method_class"]
    frame3 = add_group_columns(raw, 3)
    stats3, values3, scores3 = fit_and_score(frame3, keys3)
    flags3 = count_flags(scores3)
    ids3 = set(frame3.loc[scores3["status"].isin(FLAGGED), "main_ocid"])
    scored3 = set(frame3.loc[scores3["status"] != STATUS_NONE, "main_ocid"])
    base_in_3 = base_ids & scored3        # flagged in the main run AND scored with 3 digits
    depth = pd.DataFrame([
        {"cpv_depth": "2 digits (division, used)", "usable_groups": int(pooled["stats"]["usable"].sum()),
         "scored": pooled["flags"]["scored"], "flagged": pooled["flags"]["flagged"],
         "share_flagged": pct(pooled["flags"]["flagged"], pooled["flags"]["scored"])},
        {"cpv_depth": "3 digits", "usable_groups": int(stats3["usable"].sum()), "scored": flags3["scored"],
         "flagged": flags3["flagged"], "share_flagged": pct(flags3["flagged"], flags3["scored"])},
    ])
    return {"thresholds": thresholds, "group_size": group_size, "depth": depth,
            "depth_overlap": (len(base_in_3 & ids3), len(base_in_3), len(base_ids)),
            "depth_flagged_also_in_base": (len(ids3 & base_ids), len(ids3))}


def percentile_overlap(pooled: dict) -> pd.DataFrame:
    """How the z-score method and the simple percentile method agree (on the tenders both can score)."""
    scores = pooled["scores"]
    scored = scores["status"] != STATUS_NONE
    z_flag = scores["status"].isin(FLAGGED)
    rows = []
    for cut in (1.0, 0.5):
        p_flag = percentile_flag(scores, cut) & scored
        both = int((z_flag & p_flag).sum())
        rows.append({"percentile_method": f"lowest and highest {cut:g}% of each group",
                     "percentile_flagged": int(p_flag.sum()), "z_flagged": int(z_flag.sum()),
                     "flagged_by_both": both,
                     "z_flagged_also_by_percentile": f"{both} of {int(z_flag.sum())}",
                     "percentile_flagged_also_by_z": f"{both} of {int(p_flag.sum())}"})
    return pd.DataFrame(rows)


def manual_sample(frame: pd.DataFrame, pooled: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """30 flagged and 30 unflagged scored tenders, mixed in random order, with NO flag, title or buyer in the file."""
    rng = np.random.default_rng(SAMPLE_SEED)
    scores = pooled["scores"]
    flagged_rows = np.flatnonzero(scores["status"].isin(FLAGGED).to_numpy())
    typical_rows = np.flatnonzero((scores["status"] == STATUS_OK).to_numpy())
    chosen = np.concatenate([rng.choice(flagged_rows, SAMPLE_SIZE, replace=False),
                             rng.choice(typical_rows, SAMPLE_SIZE, replace=False)])
    rng.shuffle(chosen)     # mixed order, so that the order does not tell which is which
    part = frame.iloc[chosen]
    sample = pd.DataFrame({
        "main_ocid": part["main_ocid"].to_numpy(), "year": part["source_year"].to_numpy(),
        "contract_value_eur": part["contract_value_eur"].round(2).to_numpy(),
        "estimated_value_eur": part["estimated_value_eur"].round(2).to_numpy(),
        "n_lots": part["n_lots"].to_numpy(), "multi_award_lot": part["multi_award_lot"].to_numpy(),
        "value_status": part["value_status"].to_numpy(),
        "group": (part["cpv_division"] + " | " + part["main_category"] + " | " + part["method_class"]).to_numpy(),
    })
    key = pd.DataFrame({"main_ocid": part["main_ocid"].to_numpy(),
                        "status": scores.iloc[chosen]["status"].to_numpy(),
                        "z_score": scores.iloc[chosen]["z_score"].to_numpy(),
                        "percentile_in_group": scores.iloc[chosen]["percentile_in_group"].to_numpy(),
                        "fold_vs_group_median": scores.iloc[chosen]["fold_vs_group_median"].to_numpy()})
    return sample, key


# ------------------------------------------------------------------------------ the written document


def review_section(counts) -> str:
    """The text about the review of the 60 sampled tenders. counts: the table of score_review.score, or None."""
    rules = "\n".join(f"  - **{number}** `{code}` -> {verdict}: {text}." for number, code, verdict, text in rule_review.RULE_TEXT)
    if counts is None:
        result = "The rule-based verdicts have not been filled into the sheet yet, so no result is reported here."
    else:
        c = counts.rename(columns={score_review.EMPTY: "not filled in"})
        table = to_markdown_table(c.reset_index().rename(columns={"group": "tenders"}))
        flagged, control = c.loc[score_review.FLAGGED], c.loc[score_review.CONTROL]
        result = (f"Result (`src/score_review.py`, rules compared with the key afterwards):\n\n{table}\n\n"
                  f"Judged 'looks like data error': {int(flagged[score_review.ERROR])} of {int(flagged.sum())} flagged tenders and "
                  f"{int(control[score_review.ERROR])} of {int(control.sum())} controls. Judged 'looks plausible': "
                  f"{int(flagged[score_review.PLAUSIBLE])} of {int(flagged.sum())} flagged and {int(control[score_review.PLAUSIBLE])} of "
                  f"{int(control.sum())} controls. 'unsure': {int(flagged[score_review.UNSURE])} and {int(control[score_review.UNSURE])}.")
    return f"""**What was done.** The person who owns the project cannot judge procurement values by hand, so the 60 tenders were
judged by explicit rules (`src/rule_review.py`), applied to numbers only: the sheet values, the group median and the
objective facts in `docs/anomalies/manual_review_facts.csv`. The rules never see the key. The first rule that applies decides:

{rules}

{result}

**What this is not.** It is not an independent expert review. A short human spot check of 10 random rows
(`python src/rule_review.py` prints them) is planned, but **it has not been done, so no result of it is reported**.

**Limits.**
- The rules were written by the same project as the method, and some of the same signs are used in the data-quality audit.
  They are not neutral towards the method that they check.
- "Looks plausible" because of the group median can **never** be the verdict for a flagged tender: a flagged value is far
  from its group median by definition, so that part of the comparison is built in.
- The rules measure only what the numbers can show (estimate, lots, repeated amounts, size). A value can pass them and
  still be wrong, and a correct value can fail them. 'Unsure' is a large share and is not a finding.
- The estimated value is missing for most tenders, so in many rows only the group median or the size can be used.
- Only 30 tenders per side: a difference of a few tenders can easily be chance. No share here is an error rate of the method.
- Nothing here says why a value is what it is, or anything about the people or organisations involved."""


def build_document(f: dict) -> str:
    """The text of docs/anomalies/method_and_evaluation.md. Every number comes from the results in `f`."""
    p, tt, s, ov = f["pooled"], f["train_test"], f["sens"], f["overlap"]
    fl, st = p["flags"], p["stats"]
    usable = st[st["usable"]]
    n_with_value, n_all = f["n_with_value"], f["n_all"]
    reasons = f["reasons"]
    main_row = tt["table"][tt["table"]["threshold"] == Z_THRESHOLD].iloc[0]
    drift = ", ".join(f"{y}: {d:+.3f}" for y, d in tt["drift_by_year"].items())
    sigma = usable["robust_sigma_log10"]
    n_both_1 = ov.iloc[0]["flagged_by_both"]
    return f"""# Unusual contract values: method and evaluation

_Generated by `src/evaluate_anomalies.py`. Do not edit by hand: the file is overwritten on every run._

**What this is.** A way of finding contract values that are **statistically unusual** compared with similar tenders
("statistical anomalies"). It describes how far a value is from the values of comparable tenders. It does **not** say
why a value is unusual, and a flagged tender is not a finding about any buyer or supplier.

## 1. Data

- Tenders of the years {f['years']} ({n_all:,} tenders). The year 2024 is **not used**: its data coverage is lower
  (see `docs/data_sources.md`).
- {n_with_value:,} of them ({pct(n_with_value, n_all, 1)}) have a known contract value. Only these can be assessed.
  Contract value is in EUR; for lots with several awards the largest value per lot is used, and the lots are added up
  (`docs/methodology.md`).
- Tender titles, descriptions, buyer names and supplier data are not used.

## 2. Method

1. **Groups.** Tenders are compared only with tenders of the same **CPV division** (first 2 digits of the CPV code),
   the same **main category** (goods, services, works) and the same **kind of procedure** (a direct award, or a
   competitive one = open or selective). {int(st['n_with_value'].count())} groups exist, {len(usable)} of them have at
   least {MIN_GROUP_SIZE} tenders with a value and are used. The groups are made from all years together.
2. **Typical value of a group.** The values are put on a log scale (a value ten times larger is one step, whatever the
   size). The **median** is the middle value of the group; the **MAD** is the typical distance from the median. Both are
   hardly changed by a few extreme values, which is why they are used instead of the mean and the standard deviation.
3. **z-score.** `z = 0.6745 × (log10 value − median) / MAD`. It says how many typical distances a value is from the
   median of its group. A value with **z above {Z_THRESHOLD} is called "unusually high"**, below **−{Z_THRESHOLD}
   "unusually low"**. The threshold {Z_THRESHOLD} is a convention (it is used for this kind of z-score); it was not tuned.
4. **Plain-language companions.** For every scored tender the tables also show its **percentile in the group** ("higher
   than 99% of the tenders in its group") and the **fold difference from the group median** ("3.2 times the median").
5. **Not scored.** A tender gets no score (and is **not** called normal) when it has no contract value
   ({reasons.get('no_value', 0):,}), its main category is empty ({reasons.get('missing_category', 0):,}), its procurement
   method is empty ({reasons.get('missing_method', 0):,}) or its group is too small
   ({reasons.get('small_group', 0):,}).

The results are in the database tables `value_anomaly_groups` (one row per group: n, median, MAD and the two values in
EUR where the threshold is reached) and `value_anomalies` (one row per tender: status, z-score, percentile, fold
difference, group size, and the reason when not scored). The same tables are in `data/processed/anomalies/`.

## 3. Result

Of {n_all:,} tenders, **{fl['scored']:,}** could be scored. **{fl['flagged']}** of them ({pct(fl['flagged'], fl['scored'])})
have an unusual value: **{fl['high']} unusually high and {fl['low']} unusually low**. The other
{fl['scored'] - fl['flagged']:,} are within the usual range of their group.

Spread of the groups: the typical distance between a value and its group's median (the "robust sigma", on the log10
scale) is {sigma.median():.2f} for the median group (from {sigma.min():.2f} to {sigma.max():.2f}); 0.60 means that one
typical distance is a factor of about 4 (10 to the power 0.6). The groups are therefore wide, and only values far from the median are
flagged.

By year (the groups are the same for all years):

{to_markdown_table(p['by_year'])}

The share flagged rises from {p['by_year'].iloc[0]['share_flagged']} in {p['by_year'].iloc[0]['year']} to
{p['by_year'].iloc[-1]['share_flagged']} in {p['by_year'].iloc[-1]['year']}, in line with the year drift described in section 4.1.

By kind of procedure:

{to_markdown_table(p['by_class'])}

By main category:

{to_markdown_table(p['by_category'])}

What the flagged tenders have in common (counts, flagged n = {p['n_flagged']}, not flagged n = {p['n_typical']:,}):

{to_markdown_table(p['hints'])}

The two clearest differences: flagged tenders much more often have a contract value **below 1,000 EUR**
({p['hints'].iloc[0]['flagged_share']}, against {p['hints'].iloc[0]['not_flagged_share']} of the others) and a **lot with several awards
of different values** ({p['hints'].iloc[1]['flagged_share']}, against {p['hints'].iloc[1]['not_flagged_share']}). These are patterns in the data;
they do not explain any single tender, but they are the first things to look at in the manual review (a value in
thousands instead of euros, or a value repeated or added up for a lot).

These are only counts. Whether any flagged value is an error or a real, very large or very small purchase can be
decided only by looking at the tender, see section 5.

## 4. How it was checked

There are **no labels**: nobody has marked which tenders are really wrong, so the method cannot be scored for how
often it is right. Instead its behaviour was checked.

### 4.1 Stability over time (learn from 2020-2022, apply to 2023)

The groups were learned from 2020-2022 only ({tt['usable_groups']} usable groups) and applied to 2023. {main_row['2023_scored']:,}
of the {tt['n_value_2023']:,} tenders of 2023 with a value ({pct(main_row['2023_scored'], tt['n_value_2023'], 1)}) fall into those
groups. At the threshold {Z_THRESHOLD}: **{main_row['2023_flagged']} of {main_row['2023_scored']:,} ({main_row['2023_share']})
are flagged in 2023** ({main_row['2023_high']} high, {main_row['2023_low']} low), against
{main_row['learning_years_flagged']} of {main_row['learning_years_scored']:,} ({main_row['learning_years_share']}) in the
years the groups were learned from.

{to_markdown_table(tt['table'][['threshold', 'learning_years_scored', 'learning_years_flagged', 'learning_years_share', '2023_scored', '2023_flagged', '2023_high', '2023_low', '2023_share']])}

Reading: the share flagged in 2023 is of the same small size as in the learning years, but higher at every threshold.
**Year drift:** values of 2023 are higher than those of earlier years in the same groups. The median distance from the
group median (log10, groups of all years) by year is {drift}; the difference between 2023 and 2020-2022 corresponds
to values about **{100 * tt['drift_fold']:.1f}% higher** in 2023. This fits the larger share of "unusually high" values in
2023 when the groups come from earlier years (the data does not show the reason for the drift). With groups made from all years together (the main result) the drift is
spread over all years.

Check against the planning figures of step 1: with the group statistics of 2020-2022 applied also to groups that had
fewer than {MIN_GROUP_SIZE} tenders in those years (but {MIN_GROUP_SIZE} or more over 2020-2023), the result is
**{tt['step1']['flagged']} of {tt['step1']['scored']:,}** tenders of 2023 flagged. The stricter figures above (groups
need {MIN_GROUP_SIZE} tenders in the learning years themselves) are the ones to use.

### 4.2 Sensitivity to the threshold, the group size and the CPV depth

Threshold (groups of all years, {fl['scored']:,} tenders scored):

{to_markdown_table(s['thresholds'])}

Smallest group size (a larger minimum leaves fewer groups and tenders; `flagged_also_with_n30` says how many of the
flagged tenders were also flagged with the minimum of {MIN_GROUP_SIZE}):

{to_markdown_table(s['group_size'])}

CPV depth (3 digits make more alike, but smaller groups):

{to_markdown_table(s['depth'])}

Of the {s['depth_overlap'][2]} tenders flagged with 2 digits, {s['depth_overlap'][1]} can also be scored with 3 digits,
and {s['depth_overlap'][0]} of those {s['depth_overlap'][1]} are flagged there as well. Of the {s['depth_flagged_also_in_base'][1]}
flagged with 3 digits, {s['depth_flagged_also_in_base'][0]} are also flagged with 2 digits.

### 4.3 Overlap with the simple percentile method

The simplest alternative is to flag the lowest and highest 1% (or 0.5%) of every group. It always flags the same share
of every group, however spread out the values are.

{to_markdown_table(ov[['percentile_method', 'percentile_flagged', 'z_flagged', 'flagged_by_both', 'z_flagged_also_by_percentile', 'percentile_flagged_also_by_z']])}

Reading: most tenders with an unusual z-score are also in the extreme percentiles of their group ({n_both_1} of
{fl['flagged']} at 1%). The other {fl['flagged'] - n_both_1} are in the lowest or highest {f['miss_extreme']:.1f}% of their group
(a z-score depends on how far a value is from the median relative to the group's spread, a percentile only on its
rank). The percentile method flags many more tenders (it always flags the same share of every group), and only a small
part of them is far from the median in terms of the group's own spread.

### 4.4 A sample to look at by hand: a rule-based review, not an expert review

`docs/anomalies/manual_review_sample.csv` has {SAMPLE_SIZE} flagged and {SAMPLE_SIZE} unflagged scored tenders in mixed
order (fixed random seed). It holds only the tender id, the year, the contract value, the estimated value, the number
of lots, `multi_award_lot`, `value_status` and the group, so it has **no title, buyer name or flag** and the review can be
blind. The key that says which is which is in `data/processed/anomalies/manual_review_key.csv` (not in git).

{review_section(f['review'])}

## 5. Limits: what can and cannot be said

- **No labels, no causes.** The method says that a value is unusual compared with similar tenders. It cannot say why,
  and it cannot say how often it is right, because nobody has marked the right answers.
- **Only the tenders with a value** (about 72%) can be assessed; the others are "not scored", not "normal". Groups with
  fewer than {MIN_GROUP_SIZE} tenders are not scored either ({reasons.get('small_group', 0):,} tenders).
- **The groups are wide.** A CPV division is a coarse group (one typical distance is a factor of about 4), so a value can look usual for its division and still be unusual for a narrower kind of purchase. {pct(int(f['n_mixed']), f['n_eligible'], 0)}
  of the tenders that took part have items in more than one CPV division, so their one CPV code describes only part of
  the purchase.
- **Year drift of about {100 * tt['drift_fold']:.1f}%.** Values of 2023 are higher than those of earlier years in the same
  groups. With groups from all years together a tender of 2023 is therefore a little more likely to be "unusually
  high" and one of 2020-2022 "unusually low". Prices were not adjusted for inflation.
- **The contract value is a computed number** (largest value per lot, then the sum). If that rule is wrong for a
  tender (for example several awards of different values in one lot), the value can be too small or too large.
- **The threshold is a convention.** Values flagged at {Z_THRESHOLD} are a small part of the data ({pct(fl['flagged'], fl['scored'])});
  with 3.0 or 2.5 the part is several times larger (section 4.2). The share is larger than a bell-shaped distribution
  would give (about 0.05%), which means that contract values have heavy tails; the log scale does not remove that.
- **2024 is not assessed** and was not used to build the groups.
- A flagged tender is a place to look, not a result. Nothing here says that a value is wrong, that a price is too high or
  too low for what was bought, or anything about the people or organisations involved.
"""


# ------------------------------------------------------------------------------ main


def review_counts(key: pd.DataFrame):
    """Verdicts of the filled sheet against the key (same code as score_review.py), or None while the sheet is empty."""
    sheet_path = DOCS_DIR / "manual_review_sheet.csv"
    if not sheet_path.exists():
        return None
    sheet = score_review.read_sheet(sheet_path)
    if (sheet["my_verdict"].str.strip() == "").all():
        return None
    return score_review.score(sheet, key[["main_ocid", "status"]])["counts"]


def main() -> None:
    connection = open_database()
    try:
        raw = load_tenders(connection)
    finally:
        connection.close()
    years = sorted(raw["source_year"].unique())
    frame = add_group_columns(raw)
    print(f"Tenders {years[0]}-{years[-1]}: {len(frame):,}")

    pooled = pooled_results(frame)
    print(f"Pooled: scored {pooled['flags']['scored']:,}, flagged {pooled['flags']['flagged']} "
          f"(high {pooled['flags']['high']}, low {pooled['flags']['low']})")
    expected = (12_791, 53, 26, 27)
    got = (pooled["flags"]["scored"], pooled["flags"]["flagged"], pooled["flags"]["high"], pooled["flags"]["low"])
    if got != expected:
        raise SystemExit(f"STOP: pooled result {got} differs from the step 1 figures {expected}")

    tt = train_test(frame, pooled)
    row = tt["table"][tt["table"]["threshold"] == Z_THRESHOLD].iloc[0]
    print(f"Train 2020-2022 -> 2023: usable groups {tt['usable_groups']}, 2023 scored {row['2023_scored']:,} "
          f"of {tt['n_value_2023']:,} with a value, flagged {row['2023_flagged']} ({row['2023_share']}); "
          f"learning years flagged {row['learning_years_flagged']} of {row['learning_years_scored']:,} ({row['learning_years_share']})")
    print(f"Step 1 reproduction (loose rule): {tt['step1']['flagged']} of {tt['step1']['scored']:,} flagged in 2023")
    print(f"Year drift 2023 vs 2020-2022: {100 * tt['drift_fold']:+.1f}%  (by year, log10: "
          + ", ".join(f"{y}: {d:+.3f}" for y, d in tt['drift_by_year'].items()) + ")")

    sens = sensitivity(raw, frame, pooled)
    print("\nThreshold sensitivity (pooled):\n" + sens["thresholds"].to_string(index=False))
    print("\nGroup size:\n" + sens["group_size"].to_string(index=False))
    print("\nCPV depth:\n" + sens["depth"].to_string(index=False))
    print("Depth overlap (base flagged scored at 3 digits, also flagged there, base flagged total):", sens["depth_overlap"])

    overlap = percentile_overlap(pooled)
    print("\nPercentile overlap:\n" + overlap.to_string(index=False))

    sample, key = manual_sample(frame, pooled)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    sample.to_csv(DOCS_DIR / "manual_review_sample.csv", index=False)
    key.to_csv(OUTPUT_DIR / "manual_review_key.csv", index=False)
    print(f"\nManual review sample: {len(sample)} tenders ({int(key['status'].isin(FLAGGED).sum())} flagged, "
          f"{int((key['status'] == STATUS_OK).sum())} not flagged); columns: {list(sample.columns)}")

    eligible = frame["contract_value_eur"].notna() & frame[GROUP_KEYS].notna().all(axis=1)
    # The z-flagged tenders that are NOT in the lowest / highest 1%: how extreme are they by rank? (closest end, in %)
    scores = pooled["scores"]
    outside = scores[scores["status"].isin(FLAGGED) & ~percentile_flag(scores, 1.0)]["percentile_in_group"]
    miss_extreme = float(np.minimum(outside, 100 - outside).max()) if len(outside) else 0.0
    facts = {"pooled": pooled, "train_test": tt, "sens": sens, "overlap": overlap, "years": f"{years[0]}-{years[-1]}",
             "n_all": len(frame), "n_with_value": int(frame["contract_value_eur"].notna().sum()),
             "reasons": pooled["scores"].loc[pooled["scores"]["status"] == STATUS_NONE, "not_scored_reason"].value_counts().to_dict(),
             "miss_extreme": miss_extreme,
             "n_mixed": int(frame.loc[eligible, "cpv_mixed"].fillna(0).sum()), "n_eligible": int(eligible.sum()),
             "review": review_counts(key)}
    (DOCS_DIR / "method_and_evaluation.md").write_text(build_document(facts), encoding="utf-8")
    print(f"Saved: {DOCS_DIR / 'method_and_evaluation.md'}")


if __name__ == "__main__":
    main()
