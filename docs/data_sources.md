# Data sources

Notes on where data comes from and what was verified about it. Only facts verified from the source are recorded.
How the numbers are computed, in plain words: [methodology.md](methodology.md). How to rebuild everything:
[README.md](../README.md).

Reading guide: the sections up to "CPV division names" were written in Phases 1-2 for the year **2023**, so their
figures are 2023 figures and their file paths (`data/processed/tender_cpv.csv`, ...) are now
`data/processed/<year>/...`. The sections "Several years: ..." (multi-year steps 1-5) cover 2020-2024.
The folders `data/raw` and `data/processed` exist only in the local copy of the project, not in the public repository.

## Datasets used

| Dataset | Source | Saved as | Download date | Licence |
|---|---|---|---|---|
| OpenTender Lithuania, 2020 | https://data.open-contracting.org/en/publication/68/download?name=2020.csv.tar.gz | `data/raw/2020.csv.tar.gz` (5,210,831 bytes) | 2026-12-14 | CC BY-NC-SA 4.0 |
| OpenTender Lithuania, 2021 | same URL pattern, `name=2021.csv.tar.gz` | `data/raw/2021.csv.tar.gz` (5,396,103 bytes) | 2026-12-14 | CC BY-NC-SA 4.0 |
| OpenTender Lithuania, 2022 | same URL pattern, `name=2022.csv.tar.gz` | `data/raw/2022.csv.tar.gz` (5,725,672 bytes) | 2026-12-14 | CC BY-NC-SA 4.0 |
| OpenTender Lithuania, 2023 | same URL pattern, `name=2023.csv.tar.gz` | `data/raw/2023.csv.tar.gz` (5,782,503 bytes) | 2026-12-14 | CC BY-NC-SA 4.0 |
| OpenTender Lithuania, 2024 (flagged: lower coverage) | same URL pattern, `name=2024.csv.tar.gz` | `data/raw/2024.csv.tar.gz` (5,635,275 bytes) | 2026-12-14 | CC BY-NC-SA 4.0 |
| Official CPV 2008 classification, Excel list (`cpv_2008_ver_2013.xlsx` inside the zip) | https://ted.europa.eu/documents/d/ted/cpv_2008_xls (page https://ted.europa.eu/en/simap/cpv) | `data/raw/cpv_2008/cpv_2008_xls.zip` (3,616,147 bytes) | 2026-12-14 | no licence stated on the file's page; European Commission reuse policy, attribution given (see "CPV division names") |
| CPV division names (derived from the file above) | made by `src/build_cpv_names.py` | `data/reference/cpv_divisions.csv` (committed to git) | 2026-12-14 | as the CPV list; kept separate from the tender data |

- The yearly files are saved exactly as received; the size of each is checked against the size the registry reported
  (`EXPECTED_BYTES` in `src/download.py`). The registry says its own last retrieval of the data was on 2026-06-27.
- The 2023 file was the first one downloaded (Phase 1); the other four and the CPV list followed on the same date.
- Nothing else is used: no supplier data, no other portal. The tender data and the CPV names are two datasets with two
  sets of terms; they are never mixed in one file.

## OpenTender Lithuania (via Open Contracting Partnership data registry)

- Registry page: https://data.open-contracting.org/en/publication/68 ("Lithuania: OpenTender")
- Registry says the data was retrieved from: https://opentender.eu/lt
  (opentender.eu/download itself returned HTTP 403 when checked, so it was not used.)
- Publisher / platform: OpenTender, run by the Government Transparency Institute (as described on the registry page)
- Underlying sources: TED (above EU thresholds) and the national portal CVP IS (below thresholds)
- Format of the dataset: OCDS, OCID prefix `ocds-70d2nz`
- License: CC BY-NC-SA 4.0 - https://creativecommons.org/licenses/by-nc-sa/4.0/
  - Attribution required, non-commercial use only, derivatives must use the same license.
- Coverage: Jan 2006 - Dec 2024. The registry says the dataset is "no longer updated by the publisher"
  (it also lists "Weekly" update frequency; the page does not reconcile the two).
- Data quality: the registry says no data quality summary exists yet.
- Personal data: the registry says nothing about it. Natural-person suppliers may appear (GDPR); supplier data is therefore not loaded (see README).

## First file (Phase 1)

- Year: 2023
- Format: CSV, archived as `.csv.tar.gz` (about 6 MB compressed, per the registry page)
- Download URL: https://data.open-contracting.org/en/publication/68/download?name=2023.csv.tar.gz
- Saved as: `data/raw/2023.csv.tar.gz` (by `src/download.py`)
- Download date: 2026-12-14 (size on disk about 5.5 MB)
- Why 2023 / CSV: complete year; CSV tables link via `main_ocid` and map well to pandas and SQLite.

## Inspection of 2023 tables (Phase 1)

All numbers below come from `src/inspect_tables.py` and ad-hoc counting on the unpacked 2023 CSVs.
`main.csv`: 4,854 tenders (one row per tender), 26 columns, dates 2023-01-02 .. 2023-12-29, 350 distinct buyers.
Every `main.csv` row has `tag = compiled`.

| File | Rows | Columns | Columns with missing values |
|---|---|---|---|
| `awards.csv` | 10,768 | 8 | `date` 2,085 (19.4%); `value_amount` and `value_currency` 261 each (2.4%) |
| `tender_items.csv` | 34,210 | 7 | `relatedLot` 5,330 (15.6%) |
| `bids_statistics.csv` | 11,391 | 6 | none |

Column types (as read by pandas, text columns are `str`):

- `awards.csv`: id (str), date (str), relatedLots (str), relatedBid (str), value_amount (float64), value_currency (str), main_ocid (str), main_id (str)
- `tender_items.csv`: id (str), classification_id (int64), classification_scheme (str), main_ocid (str), main_id (str), tender_id (str), relatedLot (str)
- `bids_statistics.csv`: id (str), value (int64), measure (str), relatedLot (str), main_ocid (str), main_id (str)

### 1. Contract value and currency

- Awarded value: `awards.csv` -> `value_amount` + `value_currency`. One row per award (a tender can have many; max 259).
- 3,605 of 4,854 tenders (74.3%) have at least one award row; 3,482 (71.7%) have at least one award with a value.
  - 10,507 of 10,768 award rows have a value; all are > 0 (min 100, median ~39,680, max ~199.5 million).
  - Currency: EUR 10,496 rows, DKK 7, BGN 4, missing 261 (same rows as missing amount). Non-EUR rows must not be summed with EUR.
- A second value exists in `main.csv` -> `tender_value_amount` + `tender_value_currency`, but only 1,359 tenders (28.0%) have it. By OCDS convention this is the tender (estimated) value, not the contract price - to be confirmed against the OpenTender documentation before it is used.
- `awards.id` is NOT unique (10,509 duplicate values), so it cannot be a primary key on its own.

### 2. CPV code

- `tender_items.csv` -> `classification_id` (numeric, no leading zeros kept by pandas), `classification_scheme` is `CPV` in all 34,210 rows.
- All 4,854 tenders (100%) have at least one item with a CPV code; 2,051 distinct codes in total.
- Code length: read as a number, 33,686 rows have 8 digits and 524 rows have 7 digits. Verified in Phase 2: read as
  text, all 34,210 codes have exactly 8 digits. The 7-digit values are an artefact of pandas reading the column as
  a number (leading zero dropped; divisions 03 and 09 start with 0). Cleaning must read `classification_id` as text.
- A tender can have several items with different codes (median 1, max 94 distinct codes). A single "tender CPV" needs a rule (e.g. most frequent, or first) - to be decided in Phase 2.
- `main.csv` has no CPV column.

### 3. Number of bids

- `bids_statistics.csv` -> `value` (count) with `measure` saying what is counted, per lot (`relatedLot`).
  - `electronicBids`: 5,083 rows, 1,967 tenders
  - `smeBids`: 4,281 rows, 1,723 tenders
  - `foreignBidsFromEU`: 2,024 rows, 952 tenders
  - `bids`: only 3 rows (2 tenders), all with value 0
- There is no clean "total number of bids" measure. `electronicBids` is the closest, but it counts electronic bids only - whether this equals all bids is not verified.
- Only 2,243 tenders (46.2%) have any bids statistics row.
- Not used: `bids_details.csv` (exists in the folder, not inspected yet; may allow counting bidders per tender).

### 4. Links to `main.csv`

- All three files carry `main_ocid` and `main_id`.
- `main_ocid` = `main.csv` -> `ocid`, `main_id` = `main.csv` -> `id`. Both are unique in `main.csv` (4,854 each); every row in all three files matches a tender in `main.csv` (no orphans).
- Relationship is one tender to many rows (awards, items, statistics). Plan: join on `main_ocid`, aggregate the child table to one row per tender first, to avoid duplicating tenders.
- Inside a tender, lots are linked by `relatedLot` / `relatedLots`.

## CPV rule: one code per tender (Phase 2, `src/clean_cpv.py`)

Output: `data/processed/tender_cpv.csv`, one row per tender (4,854 rows), columns:
`main_ocid`, `cpv_code`, `cpv_division`, `n_cpv_codes`, `cpv_mixed`.

Rule:

- `cpv_code` = the most frequent 8-digit code among the tender's items in `tender_items.csv`.
  Ties are broken by the code that appears first in the file (deterministic, but the order in the file carries
  no meaning, so the tie-break is arbitrary by design).
- `cpv_division` = first 2 digits of `cpv_code` (44 distinct divisions).
- `n_cpv_codes` = number of different codes among the tender's items; `cpv_mixed` = items span more than one division.
- Why: keeps the exact code, and the coarse group is derived separately, so the coarseness can be chosen later.

Results of the run (all matched the numbers from the Phase 1 counts):

- 34,210 item rows, all codes exactly 8 digits; 4,854 tenders, none without a code.
- 3,632 tenders with one code, 1,222 with several; 664 mixed-division tenders (14% of tenders).
- 1,245 distinct chosen `cpv_code` values (the 2,051 distinct codes in the items table include codes that are never the
  tender's main code); 44 divisions.
- Caveat: for tenders with several codes the chosen code can represent only a small share of the items
  (median share of the top code is about 50%; 684 of the 1,222 multi-code tenders had a tie for the top code).
  Use `cpv_mixed` / `n_cpv_codes` to exclude or separate them in the analysis.

Leading-zero finding:

- `classification_id` is a code, not a number. pandas reads it as `int64` by default and drops the leading zero of
  divisions 03 and 09, giving 524 seven-digit values. Read as text (`dtype=str`) all codes have 8 digits.
- The same applies to `tender_cpv.csv`: read `cpv_code` and `cpv_division` with `dtype=str`, otherwise pandas
  drops the zeros again (the file itself keeps them). Do the same when loading into SQLite (use TEXT columns).

## Contract value rule: one EUR value per tender (Phase 2, `src/clean_awards.py`)

Output: `data/processed/tender_awards.csv`, one row for EVERY tender in `main.csv` (4,854 rows), columns:
`main_ocid`, `contract_value_eur`, `value_status`, `n_awards`, `multi_award_lot`.

Rule:

1. Only award rows with an amount and currency `EUR` are used. DKK / BGN rows are not converted and not added up.
2. Inside each lot (`main_ocid` + `relatedLots`) take the largest value; then add the lots of the tender up.
3. A tender without a usable value gets an empty `contract_value_eur` (never 0, never filled in). It stays in the table
   with a `value_status`, so the reason is visible.
4. `tender_value_amount` (the estimate in `main.csv`) is not used as a contract value.

`value_status` (counts in 2023):

| Status | Meaning | Tenders |
|---|---|---|
| `ok` | every award row has an EUR value | 3,470 |
| `partial` | some award rows have an EUR value, some do not (8 have a row without amount, 1 has a non-EUR row) | 9 |
| `non_eur_only` | awards exist, all in DKK/BGN | 3 |
| `missing_value` | awards exist, none has an amount | 123 |
| `no_award` | no row in `awards.csv` | 1,249 |

Results: 3,479 tenders (71.7%) have a value, 1,375 (28.3%) do not. Sum of `contract_value_eur` = 4,580,065,294 EUR;
largest single tender value = 199,480,000 EUR. 1,279 tenders have more than one award row; 151 have a lot with more than one award.

Why not simply add all awards (finding: repeated values):

- 153 lots have more than one award. In 136 of the 148 of them that have values, ALL awards carry exactly the same value.
- Adding everything gives 11.7 billion EUR in total, the lot rule gives 4.58 billion; the largest tender would be
  5.7 billion instead of 72 million. 179 tenders are affected (13 of them by more than 10 million EUR).
- Check against the estimate `tender_value_amount` (959 tenders have both, EUR): contract value is within 0.5-2x of
  the estimate for 86.3% of tenders with the lot rule, 83.7% with the plain sum, 79.4% with the single largest award.
  Contract values more than 10x the estimate: 11 (lot rule) vs 26 (plain sum).

Limits (be honest about these):

- **The explanation of the repeated values is a guess.** "One total value repeated for every supplier" (e.g. a
  framework agreement) fits the numbers, but was not confirmed in the OpenTender documentation.
- **12 lots have several awards with DIFFERENT values.** The rule takes the largest there. If those are separate
  contracts, their sum would be right and the rule undervalues them. Alternative rules (sum when values differ) change
  only 11 tenders and match the estimate equally well (86.4%), so the choice is not critical, but it is a choice.
- 28.3% of tenders have no value: 1,249 have no award row at all (the data does not say why - do not assume),
  126 have awards without a usable EUR value. Price analysis must use the 3,479 and say so.
- The 959 tenders with an estimate are the only ones where the value was cross-checked; for the rest the check is not possible.
- Large values (e.g. the 199.48 million EUR tender) are not corrected here. They are statistical outliers to be
  looked at in Phase 3, not errors or anything else that is known.
- `awards.id` (`award-1`, `award-2`, ...) is only a sequence number inside a tender, so it was not used.
  `(main_ocid, relatedBid)` is unique and can link an award to `bids_details`.

## Cleaning main.csv: tenders and buyers (Phase 2, `src/clean_main.py`)

Outputs: `data/processed/tenders_main.csv` (4,854 rows, one per tender) and `data/processed/buyers.csv` (350 rows).

`tenders_main.csv` columns: `main_ocid`, `record_date`, `buyer_id`, `source_tender_id`, `tender_title`,
`tender_description`, `procurement_method`, `procurement_method_details`, `main_category`, `award_criteria`,
`tender_end_date`, `estimated_value_eur`.
`buyers.csv` columns: `buyer_id`, `buyer_name`, `n_names_in_source`.

What was dropped (stays in the raw file) and why:

- No information: `tag` (always `compiled`), `initiationType` (always `tender`), `bids_url` (one and the same link),
  `tender_procuringEntity_id/name` (1 value in 4,854 rows).
- Almost empty: `tender_submissionMethod` (99.6% missing), `tender_contractPeriod_endDate` (99.9%),
  `tender_contractPeriod_durationInDays` (94.3%), `tender_submissionMethodDetails` (94.2%).
- Not needed: `id` (the key is `ocid`; child tables carry both), `language`, `tender_awardCriteriaDetails`.

Rules and results:

- Dates are saved as text `YYYY-MM-DD` (the time part is always midnight). 0 unreadable dates.
  `record_date` (from `main.csv` `date`) runs 2023-01-02 .. 2023-12-29.
  `tender_end_date` runs 2019-04-23 .. 2024-12-25 and is missing for 424 tenders (8.7%); 469 end dates fall before 2023
  and 191 after it.
- **Meaning of the dates is not known.** 2,107 of the 4,430 tenders with an end date have it earlier than `date`, so `date`
  is not a "published before the deadline" date. Do not compute durations or deadlines from these two columns until
  the OpenTender documentation explains them.
- `estimated_value_eur` = `tender_value_amount` only where the currency is EUR: 1,355 tenders (27.9%). The 4 tenders with
  BGN / DKK / SEK are left empty (no conversion). It is the estimated value of the tender, not the contract price
  (that is `contract_value_eur` in `tender_awards.csv`). Largest value 927,621,000 EUR: a statistical outlier to
  look at in Phase 3, not a known error.
- Missing categories stay empty: `main_category` 41, `procurement_method` 32, `award_criteria` 116. Nothing is imputed.
- Buyers: 350 `buyer_id`, each with exactly one name in the output.
  - In the source, one `buyer_id` has two names (39 tenders): the most frequent name is used (tie: first in the file).
  - In the source, one name belongs to two `buyer_id` values (29 tenders). They were NOT merged: whether they are the
    same institution was not verified. For counts per buyer this may split one institution into two.
  - `buyer_id` is a 36-character identifier from OpenTender, not a Lithuanian company code, so it cannot be joined to
    outside registers.
  - Buyers are public institutions, so showing their names is not a personal-data issue in itself (a buyer that is a
    natural person was not looked for).

GDPR flag: `tender_title` and `tender_description` are free text (descriptions are cut at 2,000 characters; 1 hits the
limit) and may contain names of people. Not checked. Decide before publishing the database or showing the text in the app.

## Cleaning electronic bids: lots and tenders (Phase 2, `src/clean_bids.py`)

Sources: `bids_statistics.csv` (measure `electronicBids` only) and `tender_lots.csv` (25,852 lots, 4,844 tenders; the
number of lots of each tender). `bids_details*.csv` is not used (it mostly holds winning bids, see above).

Outputs:

- `data/processed/lot_bids.csv` - 5,083 rows, one per lot with an `electronicBids` number:
  `main_ocid`, `lot_id`, `electronic_bids`. `(main_ocid, lot_id)` is unique and every lot exists in `tender_lots.csv`.
- `data/processed/tender_bids.csv` - 4,854 rows, one per tender: `main_ocid`, `n_lots`, `n_lots_with_bid_data`,
  `electronic_bids_total` (sum over lots), `electronic_bids_min_lot`, `electronic_bids_max_lot`, `bids_status`.

Rules:

- Why per lot and not only a tender total: the statistics cover only SOME lots for many tenders, so a plain sum would
  silently undercount them. `bids_status` says which case a tender is in:

| bids_status | Meaning | Tenders |
|---|---|---|
| `all_lots` | bid numbers exist for every lot of the tender | 1,500 |
| `some_lots` | bid numbers for only some lots; `electronic_bids_total` is then a lower bound | 467 |
| `no_electronic_data` | no `electronicBids` number at all | 2,887 |

- `no_electronic_data` = 276 tenders with other statistics only (`smeBids` / `foreignBidsFromEU`) + 2,611 tenders with no
  statistics at all. For these, all bid columns are EMPTY - "no data" is not "zero bids". 10 tenders have no rows in
  `tender_lots.csv`, so their `n_lots` is empty (none of them has bid data).
- Totals: 18,571 electronic bids in 5,083 lots; largest single lot 90; 39 lots with 0 bids; 15 tenders with a total of 0.

Single-bid indicator (not stored, derived from the columns):

- `electronic_bids_max_lot == 1` (every lot with data has exactly one bid): 782 tenders.
- `electronic_bids_min_lot == 1` (at least one lot with data has exactly one bid): 1,006 tenders.
- **Limit: this only exists for the 1,967 tenders (40.5% of 4,854) that have electronic bid data.** For the other 2,887
  tenders competition is unknown - they must not be counted as "competitive" or as "single-bid". Any share of
  single-bid tenders has to be computed on the 1,967, and for the 467 `some_lots` tenders it describes only the lots with data.
- It is a statistical indicator of low competition, nothing more. `electronicBids` counts electronic bids only; whether it
  equals the total number of bids was not verified. A lot with one electronic bid may have had other bids that are not counted.
- Not examined: whether bid numbers differ between kinds of tenders (e.g. `procurement_method`), which would bias any
  comparison between groups, since the data is missing for 59.5% of tenders.

## Inspection of bids_details tables (2023)

Numbers from `src/inspect_tables.py` and `src/check_bidders.py`.

| File | Rows | Columns | Columns with missing values |
|---|---|---|---|
| `bids_details.csv` | 10,785 | 6 | `value_amount` and `value_currency` 1,981 each (18.4%) |
| `bids_details_tenderers.csv` | 10,890 | 5 | none |

Column types:

- `bids_details.csv`: id (str), relatedLots (str), value_amount (float64), value_currency (str), main_ocid (str), main_id (str)
- `bids_details_tenderers.csv`: id (str), name (str), main_ocid (str), main_id (str), bids_details_id (str)

Keys:

- Both files carry `main_ocid` / `main_id` and every row matches a tender in `main.csv` (no orphans).
- `bids_details.id` is NOT unique on its own; `(main_ocid, id)` is unique. Same pattern as `awards.id`.
- `bids_details_tenderers.bids_details_id` points to `bids_details.id` within the same `main_ocid`.
  All tenderer rows match a bid; 99.7% of bids have at least one tenderer (almost always exactly one, max 6).
- Each bid names exactly one lot (`relatedLots`); no bid spans several lots.

### Can the number of bidders per tender be counted?

**No - not reliably.** `bids_details` appears to contain (almost only) the *winning* bids:

- 10,768 of 10,785 bid rows (99.8%) are the `relatedBid` of a row in `awards.csv`; only 17 bid rows (12 tenders) are not.
- Bid rows per tender equal award rows per tender in 99.8% of tenders (8 tenders have more bids than awards, none fewer).
- So counting rows or distinct tenderers per tender gives roughly "number of awards / winners", not "number of bidders".
  (Raw counts exist: 3,609 tenders (74.4%) have a bids_details row and 3,576 (73.7%) a tenderers row. Those are the same tenders that have awards, plus 4.)
- This is an inference from counting; the OpenTender documentation was not checked.

### Is it better than `electronicBids`?

**No, `electronicBids` stays the better (still imperfect) signal for competition.**

- Compared lot by lot on the 5,083 lots that have `electronicBids` (all of them also exist in `bids_details`):
  `electronicBids` is higher than the number of bid rows in 3,167 lots, equal in 1,874, lower in only 42.
- `electronicBids` covers 1,967 tenders (40.5%) against 3,609 (74.4%) for bids_details, but bids_details coverage is
  coverage of winners, not of bidders.
- Every tender that has `electronicBids` is also in `bids_details`; 1,245 tenders (25.6%) have neither.
- Consequence for the project: the number of bids is known for at most 1,967 tenders (40.5% of 4,854) and
  with caveats (electronic bids only). A "single-bidder" indicator is only possible on that subset.
- Correction: the earlier note that `bids_details.csv` "may allow counting bidders per tender" was too optimistic.

### Other useful content

- `bids_details.value_amount` is the bid value (8,804 rows; EUR 8,798, BGN 4, DKK 2). For winning bids it can be
  compared with the award value - not examined yet.

### GDPR flag

- `bids_details_tenderers.name` holds supplier names (10,890 rows, 3,133 distinct names). Some suppliers may be
  natural persons (e.g. sole traders). Not checked and not printed. Before showing names in the app or
  publishing a database, decide how to handle them (e.g. show only legal-entity names / aggregate).

## CPV division names (Phase 4, `src/build_cpv_names.py`)

The tender data holds only CPV codes. The app shows names for the 2-digit divisions, copied from the official list.

- **Source:** the official CPV 2008 classification (adopted by Regulation (EC) No 213/2008,
  https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32008R0213). File: `cpv_2008_xls.zip` ->
  `cpv_2008_ver_2013.xlsx`, sheet `CPV codes`, columns `CODE`, `EN`, `LT` (and 22 other languages).
  Downloaded from https://ted.europa.eu/documents/d/ted/cpv_2008_xls - the "XLS" link under "Current CPV codes" on
  the TED page https://ted.europa.eu/en/simap/cpv (checked on 2026-12-14). The zip is stored untouched in
  `data/raw/cpv_2008/` (not in git).
- **What is kept:** codes of the form `NN000000-C` (a division). The file has 45 of them; the divisions used by the
  tenders of 2020-2024 (45 in the database; 44 in 2023 alone) are all in it. Result: `data/reference/cpv_divisions.csv` (columns `cpv_division`, `cpv_code`,
  `name_lt`, `name_en`; committed to git, it is small). Codes are text (`03`, not `3`).
- **Names are copied exactly as in the file.** Nothing is translated or shortened by us. Known oddity: division `41`
  is `Surinktas ir išvalytas` in the Lithuanian column (the English column says "Collected and purified water"),
  so the Lithuanian text in the source looks incomplete. It is kept as published; 1 tender (2023) is in that division.
- **Licence:** the TED page of the CPV files does not state a licence for the file itself. The TED legal notice
  (https://ted.europa.eu/en/legal-notice, checked 2026-12-14) says that the European Commission's reuse policy
  applies (Commission Decision of 12 December 2011 on the reuse of Commission documents) and that the editorial
  content of the SIMAP websites is under CC BY 4.0 (credit must be given, changes indicated). We treat the names as
  reusable with attribution: the app footer credits the CPV 2008 classification, (c) European Union, with a link.
  This is our reading of the notice, not legal advice.
- The CSV in `data/reference` is a different dataset from the tender data (CC BY-NC-SA 4.0); the two licences are not
  mixed in one file.

## Several years: registry facts and the 2022 / 2024 check (multi-year step 1)

Checked on 2026-12-14. Script: `src/compare_years.py` (read-only, prints aggregates only; it recomputes the known 2023
figures 4,854 / 3,479 / 1,967 / 4,580,065,294 EUR and stops if they differ - they matched).

### What the registry page says (https://data.open-contracting.org/en/publication/68)

- Yearly CSV files exist for 2007-2024 plus `full.csv.tar.gz` (all years, about 160 MB). Same URL pattern as 2023:
  `.../download?name=<year>.csv.tar.gz`. There is no 2025 file.
- **"Data date range: Jan 2006 - Dec 2024 (This dataset is no longer updated by the publisher)"**; last retrieved
  2026-06-27 (by Kingfisher Collect). The page gives no reason and says nothing about a change of system.
  The page also says: "We have not yet prepared a data quality summary for this dataset."
- Sources (from the page): TED for contracts above the EU thresholds (adjusted for inflation every 2 years) and the
  national portal CVP IS for contracts below them.
- Downloaded and size-checked against the registry's `Content-Length`: 2022 = 5,725,672 bytes, 2024 = 5,635,275 bytes
  (both matched exactly); the 2023 file we already had = 5,782,503 bytes (matched). 2020 = 5,210,831 and
  2021 = 5,396,103 bytes exist (downloaded and compared later, see "2020 and 2021" below).

### Same in 2022, 2023 and 2024

- The same 13 files in every year. Columns are identical except: 2024 `main.csv` has no `tender_procuringEntity_id` /
  `tender_procuringEntity_name`; 2022 `main.csv` has no `tender_submissionMethodDetails`. Our cleaning scripts use
  none of these three columns.
- ocid: one prefix (`ocds-70d2nz`) in all years; unique inside each year; **no ocid appears in two yearly files**
  (0 overlap for every pair of years). All record dates lie inside the file's own year (0 exceptions).
- Rows in `main.csv` (tenders): 4,990 (2022), 4,854 (2023), 4,801 (2024). CPV codes are always 8 characters.
- Buyers: 373 / 350 / 337 distinct `buyer_id`. About 96% of the tenders in 2022 and 2024 have a buyer id that also
  exists in 2023. For ids present in both years the name text is identical (0 differences) and no name appears under
  a different id (0 cases). So buyer ids look stable across the years checked.
- Awards: 97.5-99.1% of award rows have an EUR value, no value is 0 or negative; the share of lots with more than one
  award is 1.2-2.4%.
- Among tenders that have electronic bid data, the share where every lot has exactly 1 bid: 39.9% / 39.8% / 37.8%;
  the median of total electronic bids is 2 in every year.
- 2022 and 2023 are very close in every measure below (contract value known 71.9% / 71.7%; bid data 44.1% / 40.5%).

### Different in 2024 (large differences)

| Measure | 2022 | 2023 | 2024 |
|---|---|---|---|
| Tenders with a contract value (EUR) | 71.9% | 71.7% | **62.8%** |
| Tenders with electronic bid data | 44.1% | 40.5% | **26.2%** (1,256 tenders) |
| Tenders with a tender end date | 90.8% | 91.3% | **74.4%** |
| `selective` procurement method | 6.2% | 8.6% | **16.0%** |
| `works` category | 3.9% | 4.5% | 6.5% |
| Award criteria empty | 2.7% | 2.4% | 0.1% |
| Largest contract value, EUR | 364,000,000 | 199,480,000 | **1,062,000,000** |
| Sum of known contract values, EUR | 4.25 bn | 4.58 bn | 6.26 bn (3,014 tenders) |
| Rows of `bids_statistics.csv` | 11,827 | 11,391 | 5,877 |
| Rows of `awards_documents.csv` | 19,020 | 39,145 | 76,362 |

- `bids_statistics.csv`: the rows with `measure = electronicBids` stay about the same (5,469 / 5,083 / 5,146), but
  `foreignBidsFromEU` fell from 2,024 (2023) to 130 and `smeBids` from 4,281 to 579. We only use `electronicBids`.
- The shape of `tender_id` changed: in 2022 all ids have the shape `9999/S 999-999999` (it looks like a TED notice
  number; this is a reading of the shape, not verified), in 2023 94.3% do, in 2024 only 3.3%; 96.7% of the 2024 ids
  have the shape `99999999-9999`. `tender_id` is stored as `source_tender_id` and is not used in any analysis.
- Part of the 2024 contract-value sum comes from one tender above 1 bn EUR. This was not investigated; it is a
  statistical outlier, not a verified error.

### Does the CVP IS change of 2024-12-01 show up? (the date is a possible break named by the project owner; not on the page)

Yes, in the last two months, and some differences start earlier. By record month (2024 vs 2023):

- Tenders per month: November 623 vs 319, December 747 vs 353 (2022: 465 / 532). Tenders per ISO week: weeks 48 and 49
  have 298 and 300 (2023: 83 and 75); there are 120 records on 2024-11-29 and 184 on 2024-12-02 (typical day: 20-50).
- Tender end date present: November 68.2%, **December 27.6%** (2023: 94.7%, 96.6%; Jan-Oct 2024: 76-89%).
- Contract value known: falls through the year, January 80.7% -> September 61.2% -> October 53.5% -> November 50.2%
  -> December 45.9% (2023: 65-80% in every month).
- Electronic bid data: already low in January 2024 (28.5% vs 47.1%), lowest in December (19.1%).
- Estimated value present: not clearly different in December (39.6%, 2023: 38.0%).

What the data cannot say: why. One hypothesis that fits "no longer updated by the publisher": records from late 2024
were collected but the later awards and bids were never added, so they look less complete than late-2022 / late-2023
records, which were updated later. This was NOT tested. The low bid-data share from January 2024 shows that
differences also exist far from the switch date, so the system change is not the only thing that differs.

### 2020 and 2021 (downloaded and compared the same way)

Sizes matched the registry exactly (2020 = 5,210,831 bytes, 2021 = 5,396,103 bytes). They look like 2022 and 2023:

- Same 13 files; columns identical to 2023 except `parties.csv` 2020 has no `address_region` (not used by us).
- `tender_id` is a TED-style number in 100% of tenders; one ocid prefix; no ocid in two years; every record date is inside
  its file's year; buyer ids stable (1 shared id has a different name text in each of 2020 and 2021, and no name has
  a different id).
- Coverage is in the same range as 2022 / 2023: contract value known 72.7% / 70.6% (2022: 71.9%, 2023: 71.7%), electronic
  bid data 40.5% / 42.8% (44.1%, 40.5%), tender end date 87.1% / 91.4% (90.8%, 91.3%). No month-to-month break in autumn.
- Small differences, not breaks: 2020 has more direct awards (9.1% vs 3-5%); the share of tenders with an estimated value
  grows slowly from 19.5% (2020) to 28.0% (2023); the share of single-bid tenders among those with bid data grows from
  31.8% (2020) to 36.7% (2021) and 39.9% / 39.8% (2022 / 2023); April 2020 has only 57.9% tenders with an end date
  (about 90% in other months). The reasons were not investigated.

### Decision (project owner, 2026-12-14)

- **2020-2023:** loaded normally.
- **2022:** loaded normally.
- **2024:** loaded too, but **flagged as lower coverage**: a visible warning and its coverage next to every 2024 figure;
  **kept out of cross-year comparisons and out of the Phase 5 (price-anomaly model) training data**. Its November-December
  records are especially affected (see above).
- Reports are separate per year, plus a `comparison.md` (see the multi-year plan); the year column is `source_year`
  (the year of the file), checked against the year of `record_date`.

## Several years: cleaning scripts (multi-year step 2)

The `clean_*.py` scripts now take `--year` (one or more) and, without it, run for every year in `src/years.py`
(`YEARS`). Output goes to `data/processed/<year>/` (`tender_cpv.csv`, `tender_awards.csv`, `tenders_main.csv`,
`buyers.csv`, `lot_bids.csv`, `tender_bids.csv`). The cleaning rules were not changed.

- **Check:** the six 2023 files are byte-identical (SHA-256) to the files made before the refactoring.
- **Results** for 2020, 2021, 2022 and 2024 match the figures of `src/compare_years.py` exactly (tenders, tenders with a
  contract value, sum of contract values, tenders with bid data, buyers). All the scripts' own checks passed.
- **One new rule, found by running 2020:** one item row in the 2020 `tender_items.csv` has its CPV code in the long form
  with a check digit (`NNNNNNNN-C`, as in the official list). `clean_cpv.py` now removes the check digit **only** from
  exactly this form and prints how many codes it changed (2020: 1; 2021-2024 and 2023: 0). Any other code that is not
  8 digits still stops the script.
- **A weaker assumption in 2024:** the contract-value rule (largest value per lot) assumes that several awards of one lot
  usually repeat one value. Lots with several awards of DIFFERENT values: 12 in 2023 (151 tenders have a lot with several
  awards), but 7 / 7 / 2 in 2020 / 2021 / 2022 and **45 in 2024 (238 tenders)**. For those lots the largest value may
  understate the contract value. This is one more reason to flag 2024.
- `build_database.py` became multi-year in the next step (below).

## Several years: the database (multi-year step 3)

`src/build_database.py` loads all years of `YEARS` into one SQLite file (rebuilt from scratch every run).

- **Years:** `tenders` and `lot_bids` have `source_year INTEGER NOT NULL` (CHECK >= 2006). `tenders.low_coverage_year`
  (0/1, CHECK) is 1 for 2024 (`LOW_COVERAGE_YEARS` in the script). `tenders` also has
  `CHECK (year of record_date = source_year)` and `UNIQUE (main_ocid, source_year)`; `lot_bids` references
  `tenders (main_ocid, source_year)` with a composite foreign key. `main_ocid` stays the primary key.
- **Checks before inserting:** `main_ocid` duplicates: **0** (23,596 rows, 23,596 distinct, also none between years);
  `record_date` year different from `source_year`: **0**. A violation stops the script.
- **Buyers:** one table `buyers` (663 distinct `buyer_id`). `buyer_names_by_year` keeps the name as it is in each
  year's file (and the number of names of that id that year), so the 2023 report is reproduced exactly.
- **One buyer_id with two different names:** `e51ee39f-da46-4a18-af69-fa43f745285a` is "Lietuvos Respublikos valstybės
  saugumo departamentas" in 2020, 2022, 2023, 2024 and "Lietuvos Respublikos ryšių reguliavimo tarnyba" in 2021
  (6 tenders in 2020 and in 2021). It looks like one id used for two different organisations in the source. Rule: the
  name with most tenders over all years is kept in `buyers` (here the first one); the other stays visible in
  `buyer_names_by_year`. Buyer-level figures for this id across years should not be trusted.
- **Result:** tenders 23,596; buyers 663; lot_bids 26,138; buyer_names_by_year 1,750; foreign key violations 0;
  every per-year figure equals the CSV files and the cleaning-script figures; `source_year = 2023` gives
  4,854 / 3,479 / 4,580,065,294 EUR / 1,967.
- **Temporary bridge (used in steps 3-4 only):** `analysis.py` opened the database through TEMP views `tenders`,
  `lot_bids`, `buyers` filtered to one year, so that the 2023 report stayed identical. The app no longer uses it (step 5);
  `analysis.py` still uses the views, but once per year (`connect_read_only(year)`, no default year).

## Several years: the analysis (multi-year step 4)

`src/analysis.py` runs the eight questions once per year and writes `docs/analysis/<year>/` (report + CSV files), then
`docs/analysis/comparison.md`.

- **2023 unchanged:** all 24 CSV files of 2023 are byte-identical to the files made before; in `report.md` only sentences
  about "one year" and the file paths differ.
- **Per-year texts:** the number of tenders whose end date is before the record date is now computed for each year
  (2023: 2,107 of 4,430, as before). The number of lots with several awards of different values (used in the question 5
  limits) is not in the database; it is taken from `compare_years.py`: 7 / 7 / 2 / 12 / 45 for 2020-2024.
- **2024:** its report starts with a warning block (coverage figures computed from the data). In `comparison.md` it
  is in the coverage table (that table is the reason for the flag) and in separate tables marked "not for comparison";
  none of the statements in the "what is comparable" section uses it.
- **Checks:** the script stops if tenders / tenders with a value / tenders with bid data of any year differ from the
  figures of the cleaning scripts.
- **Single-bid share (every lot with data has one electronic bid), all methods, 2020-2023:** 31.8%, 36.7%, 39.9%, 39.8%
  (n with bid data 1,778 / 1,953 / 2,203 / 1,967). The 95% ranges of 2020 and 2022 do not overlap. This is a difference
  in the recorded data; the data does not say why, and the share of tenders with bid data also differs (40.5%-44.1%).

## Several years: the app (multi-year step 5)

- **Year selector** in the sidebar (2020-2024, default 2023). All queries of the app filter on `source_year` (the year is
  passed as a query parameter, not pasted into the SQL text). The `ANALYSIS_YEAR` bridge is gone.
- **Flagged year:** the flag comes from the database (`low_coverage_year`), not from a list in the app. For a flagged year
  every page starts with a warning that gives the year's own coverage (contract value, bid data, tender end date) and the
  range of the other years. In the year comparison table the row is marked "nepalyginama: mažesnė aprėptis".
- **Buyer names** come from `buyer_names_by_year` (the name in that year's file), so the one `buyer_id` that stands for two
  organisations (see above) shows the right name in each year.
- **Checks:** for every year the app's number of tenders, share with a contract value and share with bid data, and its
  year comparison table (counts, shares, single-bid share and 95% range), equal the tables of `docs/analysis/comparison.md`.

## Notes

- Raw files stay in `data/raw` (a folder that exists only in the local copy of the project) and are never edited by hand.
- README must credit the source and license.
- Not yet covered anywhere in these notes: the text of `tender_title` / `tender_description` (possible personal data) was
  not read or checked; supplier data is not loaded.
