# Public Money X-Ray

**Live demo: <https://lt-procurement-xray-muwx4umkaezdwyfrksta3e.streamlit.app/>** (the interface is in Lithuanian) · Source code: <https://github.com/mariusatk/lt-procurement-xray>

> The demo runs on Streamlit Community Cloud's free tier: after a few hours without visitors it goes to sleep, so the first visit may need a few seconds (sometimes longer) to wake it up. The app then shows "Kraunama..." while it loads.

A learning/portfolio project that analyzes Lithuanian public procurement data (OpenTender, OCDS format), years
2020-2024. It describes what the data contains and how complete it is, and it looks for **statistical anomalies**.
An anomaly is a pattern that differs from the rest of the data; it says nothing about the reasons behind it.

**A statistical anomaly is not evidence of wrongdoing, error or illegality** by any buyer or supplier, and no buyer is named in
connection with one. This is a free, **non-commercial demonstration project** (no advertising, no payments).

**Status:** Phases 1-4 (download, clean and load into SQLite, basic analysis, Streamlit app) are done for 2020-2024.
2024 is flagged as lower coverage (see [Data limits](#data-limits)). Phase 5 has started: a method for finding
statistically unusual contract values is built, evaluated, audited and shown on one app page, see [Unusual contract values](#unusual-contract-values-phase-5).
Phase 6 has started: pytest tests and a clean-rebuild check exist (see [Tests](#tests-and-the-rebuild-check)); the public database, licences and publishing steps are prepared (see [Publishing](#publishing)); it is not deployed yet. The app interface is in Lithuanian; code, comments and documentation are in English.

## Contents

- [Data source, licence and personal data](#data-source-licence-and-personal-data)
- [Data limits](#data-limits)
- [Rebuild everything from a clean checkout](#rebuild-everything-from-a-clean-checkout)
- [What each step makes](#what-each-step-makes)
- [The database](#the-database)
- [Analysis reports](#analysis-reports)
- [Unusual contract values (Phase 5)](#unusual-contract-values-phase-5)
- [Tests and the rebuild check](#tests-and-the-rebuild-check)
- [The Streamlit app](#the-streamlit-app)
- [Documentation](#documentation)
- [Project phases](#project-phases)

## Data source, licence and personal data

- **Data:** OpenTender Lithuania, published through the Open Contracting Partnership data registry:
  https://data.open-contracting.org/en/publication/68 (underlying sources: TED for contracts above the EU thresholds
  and the national portal CVP IS for contracts below them). Yearly files `<year>.csv.tar.gz`, years 2020-2024,
  downloaded on 2026-12-14.
- **Licences of this repository:** code (`src/`, `tests/`) is MIT (`LICENSE`); the data, the public database and the reports are
  CC BY-NC-SA 4.0 with attribution and a description of our changes: see [DATA_LICENSE.md](DATA_LICENSE.md).
- **Licence of the source data:** [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) - attribution required,
  non-commercial use only, derivatives must use the same licence. Every page of the app shows the source and licence.
- **CPV division names** (`data/reference/cpv_divisions.csv`) come from the official CPV 2008 classification
  (Regulation (EC) No 213/2008, (c) European Union), a different dataset with its own terms; see
  [docs/data_sources.md](docs/data_sources.md).
- **Not in the repository:** `data/raw`, `data/unpacked` and `data/processed` are in `.gitignore`. Everything is
  rebuilt from the source with the steps below. Raw files are never changed by any script.
- **Personal data (GDPR):** no supplier or winner data is loaded or shown anywhere. The free-text columns of tenders
  (`tender_title`, `tender_description`) may contain names of people; they are not shown in the app or the reports,
  there is no free-text search, and the app does not even load them. The text itself was not checked, so decide how to
  handle those columns before publishing the database. Buyer names are names of public bodies; whether any buyer is a
  natural person was not checked.
- **Wording:** results are statistical descriptions. They do not explain why a number is what it is.

## Data limits

Coverage per year (share of all tenders of the year that have the field):

| Year | Tenders | With contract value | With electronic bid data | With tender end date |
|---|---|---|---|---|
| 2020 | 4,392 | 72.7% | 40.5% | 87.1% |
| 2021 | 4,559 | 70.6% | 42.8% | 91.4% |
| 2022 | 4,990 | 71.9% | 44.1% | 90.8% |
| 2023 | 4,854 | 71.7% | 40.5% | 91.3% |
| **2024 (flagged)** | 4,801 | **62.8%** | **26.2%** | **74.4%** |

- **Every figure about values or bids describes only the tenders that have that data**, not all tenders. A "single-bid"
  share, for example, can be computed on the 40-44% of tenders with bid data (26% in 2024) and says nothing about the
  rest. Missing data is not spread evenly between procurement methods and categories.
- **2024 has lower coverage, and the file shows a break at the end of the year.** The registry says the dataset ends in
  December 2024 and is "no longer updated by the publisher". The national system (CVP IS) changed on 2024-12-01 (a date
  named by the project owner, not stated on the registry page). In the 2024 file: 623 tenders are recorded in November
  and 747 in December (234-456 in the other months of 2024; 290-532 in any month of 2020-2023); a tender end date
  exists for only 27.6% of December tenders; the share with a contract value falls from 80.7% in January to 45.9% in
  December; bid data is already low in January (28.5%, against 47.1% in January 2023). **The data does not say why.**
  One hypothesis (late records never got their awards and bids added) was not tested. Lots with several awards of
  different values, where the contract-value rule is weaker, are also more frequent in 2024 (45, against 2-12 in other
  years). Therefore 2024 is loaded but flagged (`low_coverage_year = 1`): the app shows a warning with its coverage on
  every page, the reports mark it, and it is kept out of cross-year comparisons and conclusions.
- `electronicBids` counts electronic bids only; whether this equals all bids was not verified.
- The meaning of `record_date` and `tender_end_date` is not documented in the data. Months are record months, not
  publication months, and no durations are computed.
- Contract value is in EUR only (no currency conversion). Very large values are kept and treated as statistical
  outliers, not as known errors.
- One `buyer_id` (`e51ee39f-...`) stands for two different organisations in different years in the source, so
  buyer-level comparisons across years are not made.
- Groups with fewer than 30 tenders are flagged, and no competition indicator is shown for them.

How the numbers are computed (one CPV code per tender, contract value as the largest per lot and then the sum, the
single-bid share and its 95% interval): [docs/methodology.md](docs/methodology.md).

## Rebuild everything from a clean checkout

Needs Windows PowerShell (any shell works; only the activation line differs), **Python 3.12 or newer** and an internet
connection (about 5.5 MB per year; 28 MB for 2020-2024). Run everything from the project folder, in this order:

```powershell
# 1. Once: an isolated Python environment with the libraries
python -m venv .venv
.venv\Scripts\Activate.ps1          # Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt   # rebuilding the data and the tests; the app alone needs only requirements.txt

# 2. Download and unpack the raw data (all years in src/years.py)
python src\download.py              # data\raw\<year>.csv.tar.gz  (an existing file is never overwritten)
python src\unpack.py                # data\unpacked\<year>\       (a year whose folder exists is skipped)

# 3. Clean, one script per kind of data (each runs for every year; the order among them does not matter)
python src\clean_cpv.py             # data\processed\<year>\tender_cpv.csv
python src\clean_awards.py          # data\processed\<year>\tender_awards.csv
python src\clean_main.py            # data\processed\<year>\tenders_main.csv, buyers.csv
python src\clean_bids.py            # data\processed\<year>\lot_bids.csv, tender_bids.csv

# 4. Build the database (needs all four cleaning steps)
python src\build_database.py        # data\processed\public_money.db

# 5. Analysis reports (needs the database)
python src\analysis.py              # docs\analysis\<year>\ and docs\analysis\comparison.md

# 6. Unusual contract values (needs the database; adds three tables to it - run both again after every build_database,
#    in this order: audit_flagged.py needs the tables written by anomalies.py)
python src\anomalies.py             # data\processed\anomalies\*.csv and tables value_anomaly_groups, value_anomalies
python src\audit_flagged.py         # docs\anomalies\ audit files and table value_anomaly_audit
python src\evaluate_anomalies.py    # docs\anomalies\method_and_evaluation.md and manual_review_sample.csv

# 7. The small PUBLIC database (the public app reads only this file; commit it)
python src\build_public_db.py       # data\public\public_money_public.db (about 5 MB), checked by the script itself

# 8. The web app: public mode by default (reads data\public\ only)
streamlit run src\app.py            # opens http://localhost:8501; stop with Ctrl+C
```

- If PowerShell refuses to run `Activate.ps1` (execution policy), skip the activation and put
  `.venv\Scripts\python.exe` in front of every command, for example `.venv\Scripts\python.exe src\download.py` and
  `.venv\Scripts\python.exe -m streamlit run src\app.py`.
- **Run the scripts without Python's `-I` flag**: they import the shared list of years from `src/years.py`.
- **One year or several** instead of all: `python src\download.py 2024` and `python src\unpack.py 2024` take the years as
  plain arguments; `clean_*.py` and `analysis.py` take `--year`, for example `python src\clean_cpv.py --year 2022 2023`.
  The list of years is `YEARS` in `src/years.py`. The comparison file is rewritten only when `analysis.py` runs for all
  years.
- Every script prints only aggregates (counts, shares) and stops with a message when a self-check fails. If a number
  in this README does not match, something has changed: find out why before continuing.
- Optional, not needed for the steps above: `python src\build_cpv_names.py` rebuilds `data/reference/cpv_divisions.csv`
  (CPV division names; the file is already in git; the script downloads the official CPV list from TED and reads it
  with `openpyxl`). `python src\compare_years.py` prints a read-only comparison of the raw yearly files.
- **Checked:** these steps were run in this order on a fresh copy of the committed files. The result had
  byte-identical raw files, cleaned CSV files and `docs/analysis`, and the same database content (row counts and
  content hashes of every table).

## What each step makes

| Script | Reads | Writes | Rule in short |
|---|---|---|---|
| `download.py` | the registry | `data/raw/<year>.csv.tar.gz` | file size checked against the size the registry reported |
| `unpack.py` | `data/raw` | `data/unpacked/<year>/` | 13 CSV tables per year |
| `clean_cpv.py` | `tender_items.csv` | `tender_cpv.csv` | one CPV code per tender (the most frequent); division = first 2 digits |
| `clean_awards.py` | `awards.csv` | `tender_awards.csv` | one EUR contract value per tender (largest per lot, then the sum); empty if unknown |
| `clean_main.py` | `main.csv` | `tenders_main.csv`, `buyers.csv` | one row per tender, dates as text, estimated value kept separate |
| `clean_bids.py` | `bids_statistics.csv`, `tender_lots.csv` | `lot_bids.csv`, `tender_bids.csv` | electronic bids per lot and per tender, with a `bids_status` |
| `build_database.py` | `data/processed/<year>/*.csv` | `public_money.db` | one SQLite file, all years, checks before and after loading |
| `analysis.py` | `public_money.db` (read-only) | `docs/analysis/` | eight descriptive questions per year, plus a comparison |
| `anomalies.py` | `public_money.db` | `data/processed/anomalies/`, two tables in the database | unusual contract values, 2020-2023 (see below) |
| `audit_flagged.py` | `public_money.db`, raw CSVs | `docs/anomalies/data_quality_audit.md`, `flagged_audit.csv`, table `value_anomaly_audit` | checks the flagged tenders for data-quality patterns |
| `evaluate_anomalies.py` | `public_money.db` (read-only) | `docs/anomalies/` | how stable and how sensitive that method is |
| `app.py` | `public_money.db` (read-only), `docs/*.md` (read-only) | nothing | interactive pages with a year selector |
| `formatting.py`, `widgets_html.py`, `group_stats.py`, `trend_stats.py`, `view_state.py` | - | - | helpers of the app (number style, HTML pieces, group tables and CSV text, share-link parameters); imported, not run |

Details of every rule and every check: [docs/data_sources.md](docs/data_sources.md) and
[docs/methodology.md](docs/methodology.md).

## The database

`data/processed/public_money.db` (SQLite, all years 2020-2024) is rebuilt from scratch on every run of
`build_database.py`:

| Table | Rows | One row is | Key |
|---|---|---|---|
| `tenders` | 23,596 | one tender (a wide table: main data + CPV + contract value + bids) | `main_ocid` (unique over all years) |
| `buyers` | 663 | one buyer, one table for all years | `buyer_id` |
| `buyer_names_by_year` | 1,750 | the name of a buyer in the source file of one year | `buyer_id` + `source_year` |
| `lot_bids` | 26,138 | one lot with a number of electronic bids | `main_ocid` + `lot_id` |

Every tender (and lot) has `source_year` (the year of the source file; checked to equal the year of `record_date`).
`tenders.low_coverage_year` is 1 for 2024 and 0 for the other years. A question about one year is asked with
`WHERE source_year = 2023`.

Per year (tenders / with contract value / sum of contract values, EUR / with bid data):

| Year | Tenders | With value | Value sum | With bid data |
|---|---|---|---|---|
| 2020 | 4,392 | 3,193 | 2,881,989,961 | 1,778 |
| 2021 | 4,559 | 3,217 | 2,889,961,057 | 1,953 |
| 2022 | 4,990 | 3,587 | 4,246,565,123 | 2,203 |
| 2023 | 4,854 | 3,479 | 4,580,065,294 | 1,967 |
| 2024 (flagged) | 4,801 | 3,014 | 6,261,576,406 | 1,256 |

`build_database.py` checks itself: no `main_ocid` appears twice (inside or between years), the year of `record_date`
equals `source_year`, buyers with different names in different years are printed (one case), row counts, 0 foreign
key violations, all `cpv_code` values exactly 8 characters, and every per-year figure is compared with the CSV
files and with the numbers printed by the cleaning scripts.

## Analysis reports

`src/analysis.py` answers eight descriptive questions for every year: coverage of values and bid data, tenders by
month, largest buyers, CPV divisions, distribution of contract values, number of electronic bids, single-bid share by
procurement method and category, and contract value compared with estimated value.

```powershell
python src\analysis.py               # every year, then the comparison
python src\analysis.py --year 2023   # one year only (the comparison is then left as it was)
```

- The database is opened **read-only**; the script never changes it. All files are overwritten on every run, so do not
  edit them by hand.
- Per year: `docs/analysis/<year>/report.md` (for example [2023](docs/analysis/2023/report.md)) and one CSV per table
  (`docs/analysis/<year>/qNN_*.csv`). Each report starts with a "Summary of findings and limits" - read that first.
  **The 2024 report starts with a warning** about lower data coverage.
- [docs/analysis/comparison.md](docs/analysis/comparison.md) puts the years side by side: coverage, tenders per month,
  single-bid share (with 95% intervals) by procurement method, median contract value, and a plain-language section on
  what is comparable and what is not. 2024 appears only in separate tables marked "not for comparison".
- Results are descriptive. Every table shows the number of tenders (`n`) behind a figure, and groups with fewer than
  30 tenders are flagged.

## Unusual contract values (Phase 5)

`src/anomalies.py` finds contract values that are **statistically unusual** compared with comparable tenders. It does
not say why a value is unusual, and no result is a score.

- **Data:** the years 2020-2023 only (2024 is excluded because of its lower coverage); tenders with a known contract
  value (13,476 of 18,795).
- **Groups:** same CPV division, same main category, and the same kind of procedure (direct award, or competitive =
  open or selective). Groups of at least 30 tenders are used: 40 groups with 12,791 tenders (the groups are made from
  all four years together).
- **Method:** the median and the MAD of the log10 value in the group give a robust z-score; |z| above 3.5 is
  "unusually high" or "unusually low". Every tender also gets its percentile in the group and its fold difference from
  the group median. A tender with no value, an empty category or method, or a too small group is "not scored" (never
  "normal").
- **Result:** 53 of 12,791 scored tenders (0.41%) are flagged (26 high, 27 low). Learning the groups from 2020-2022 and
  applying them to 2023 flags 21 of 3,278 (0.64%), against 0.35% in the learning years.
- **Where:** tables `value_anomaly_groups` and `value_anomalies` in the database (written by `anomalies.py`, the only
  script that writes to it after `build_database.py`), and CSV copies in `data/processed/anomalies/`.
- **Evaluation and limits:** [docs/anomalies/method_and_evaluation.md](docs/anomalies/method_and_evaluation.md) (generated):
  stability across years, sensitivity to the threshold, group size and CPV depth, overlap with a simple percentile
  method, and the limits (no labels, no causes, year drift of about 17.5%, 12% of tenders with mixed CPV divisions).
  `docs/anomalies/manual_review_sample.csv` (local only, not in git) is a blind sample of 30 flagged and 30 unflagged tenders (ids and numbers
  only, no titles or buyer names) for a manual check. The check was done by rules, not by a person (see below). `src/prepare_review.py` turns it
  into a blind sheet `docs/anomalies/manual_review_sheet.csv` (60 rows in random order, no flag column, `;` separator,
  utf-8-sig; fill in `my_verdict` with `looks plausible` / `looks like data error` / `unsure`). The answer key stays in
  `data/processed/anomalies/manual_review_key.csv` (not in git). `src/score_review.py` then counts your verdicts for
  flagged tenders and for controls. `src/prepare_review_facts.py` adds `docs/anomalies/manual_review_facts.csv`: the same
  60 rows in the same order with objective facts only (estimate, lots, award rows, distinct award values, same value across
  lots, round thousand, method, category); no titles, names or flag marker, and it does not touch the sheet.
  **Rule-based review (not an independent expert review).** The project owner cannot judge procurement values by hand, so
  `src/rule_review.py` fills `my_verdict` and `my_note` of the sheet from five explicit rules on numbers only (a multiple of
  the estimate with as many lots; the same amount in several lots; a value below 1,000 EUR without support from the estimate;
  within 0.5-2x of the estimate or of the group median; otherwise unsure). It never reads the answer key; the original blind
  sheet is kept as `manual_review_sheet_original.csv`. `src/score_review.py` then compares the verdicts with the key. Result:
  2 of 30 flagged and 1 of 30 control tenders 'look like data error'; 8 flagged and 17 controls 'look plausible'; 20 flagged and
  12 controls 'unsure'. Limits: the rules come from the same project as the method and partly restate it (a flagged value is
  never within 2x of its group median, so that route to 'plausible' is closed by construction); the estimate is missing for
  most tenders; 30 per side is a small sample, so the differences may be chance; 'unsure' is the largest group and no share
  is an error rate. A human spot check of 10 random rows (printed by `rule_review.py`) is planned and **not yet done**. Details:
  section 4.4 of [docs/anomalies/method_and_evaluation.md](docs/anomalies/method_and_evaluation.md).
- **Data-quality audit:** [docs/anomalies/data_quality_audit.md](docs/anomalies/data_quality_audit.md) checks the 53
  flagged tenders against the raw award, lot and estimate rows (ids, values and currencies only). 30 of them show a
  pattern consistent with a data-entry issue (a value repeated per supplier and summed, or a small value possibly in
  other units); 23 show none. The result is stored in table `value_anomaly_audit` (CHECK constraints, foreign key to
  `value_anomalies`). It describes patterns only, not causes.
- **In the app:** the page "Statistiniai nuokrypiai" (see below), as aggregates only in the public version. Flags are not shown on the search or buyer pages. **Known limits of that:** the search page lists every tender id of the chosen year (flagged ones are not marked, but they are in the list and in its CSV; kept as it is by decision), and the numbers in the cards and in the line under them are exact, so a hidden small count in a table can be worked out from them. The files that list tender ids are not in git any more (see "Files that stay local"), but commits made before that still contain them: history was not rewritten.

## The Streamlit app

`src/app.py` is a web app over `public_money.db` (opened read-only; nothing is written). Streamlit turns the Python
script into an interactive page, so there is no HTML or JavaScript in the project. Start it with
`streamlit run src\app.py` (see the rebuild steps above; the database must exist first).

**Year selector.** Under each page header, year pills ("Metai", 2020-2024, default 2023) select the year. Every page, number and chart shows the
chosen year only. **A year flagged as lower coverage (2024) shows a warning at the top of every page** with its own
coverage numbers next to those of the other years. CSV downloads carry the year in the file name (for example
`pirkimai_2024.csv`).

**Look.** The design reference is an HTML mock-up (`docs/design/mockup_overview.html`, kept in the private working copy, not in the public repository); the app follows it as
closely as Streamlit allows (see "What differs from the mockup" below). Pages (chosen in the sidebar):

1. **Overview** - key numbers, tenders per record month, known contract value by CPV division, the single-bid share
   among tenders with bid data (a dot with its 95% range per procurement method; direct awards in their own colour),
   a table of the ten buyers with the most tenders (ordered by n only, with the share of tenders that have a value and
   the known value; no competition or anomaly indicator), the key data limits, a small year comparison table
   ("Metų palyginimas": coverage and single-bid share by year, with n; 2024 marked as not comparable) and coverage
   tables.
2. **Tender search** - filters (buyer, CPV division, method, category, record month, contract value range) and a table
   of tenders with n and coverage. No search in tender titles or descriptions.
3. **Buyer profile** - counts, known value and CPV mix of one buyer. Buyers are not ranked by any indicator. Below the
   current-year numbers a section **"Pirkėjo raida per metus"** shows the same buyer over 2020-2024: tenders per year, known contract
   value and bid-data coverage with n, and the procurement-method and CPV-division composition per year (share only where the
   buyer has at least 30 tenders that year; 2024 marked as lower coverage), plus a bar chart of the known value per year. Under it
   a **portfolio by CPV division** (2020-2023 together; 2024 is left out because of its lower coverage) shows, per division, the
   tenders, the tenders with a contract value (coverage), the known value and its share of the buyer's known value, sorted by
   tender count or by value. Divisions with fewer than 10 tenders are merged into "other CPV divisions". Hidden values still count
   in the denominator, so the shares shown can add up to less than 100 %. If one `buyer_id` has different names in different years
   (the source uses one id for two organisations), the page shows a warning with the names and no portfolio. It describes
   observed composition only and has its own CSV download.
4. **CPV division** - one row per 2-digit division. The single-bid share is computed only where at least 30 non-direct
   tenders have bid data; direct awards are excluded from it.
5. **Statistiniai nuokrypiai** (statistical anomalies) - the method summary and a limits box, number cards (tenders
   with a value, scored, unusually high, unusually low), a switch for all of 2020-2023 together (53 flagged: 26 high,
   27 low; 23 without and 30 with a data-quality pattern), and **aggregate tables**: counts by year and direction, by
   audit class and direction, by group (only groups with a flagged tender; ordered by code, not a ranking) and by method,
   plus a collapsible table of the groups. A year flagged as lower coverage (2024) shows only a notice. If the anomaly
   tables are missing, the page tells you which scripts to run.
   **Public mode (default) and full local mode.** The public version shows only the counts above: no tender id, no row
   per tender, no CSV download, and a short Lithuanian note says why. The environment variable `PUBLIC_MODE` is the
   switch (`src/public_view.py`): not set, empty or any value other than `0` / `false` / `no` / `off` = public.
   In public mode every count below 3 in the summary tables (zero too) is shown as `<3`, and the share of a row with a hidden
   count as an en dash; the groups table shows only the median and the group size, not the lower / upper bound or the
   spread (they would let a reader find the flagged values). The local full mode shows exact counts and all columns.
   **Two rules for small numbers apply to every page in public mode** (cards, tables, captions, bar charts and CSV downloads;
   `src/public_view.py`, `docs/methodology.md` section 8): a count below 3 (zero too) is shown as `<3`, and a value (sum of
   contract values) is shown only when at least **10 tenders with a value** stand behind it, otherwise it is an en dash (the
   count of tenders stays visible). The tender search lists one row per tender and is the one exception; its summary cards follow
   the rules. Local mode shows exact numbers.
   In public mode the page does not even keep the id column in memory (`load_anomalies(with_ids=False)` drops it right
   after reading). With `PUBLIC_MODE=0` the page also shows the two tender-level tables (without and with a pattern; ids
   and numbers only, no buyer names or titles, ordered by year and id) and the CSV download.
   See "Run locally in full mode" below.
   **Which database:** public mode reads only `data/public/public_money_public.db` (built by `src/build_public_db.py`; it opens
   without the full database being on the machine). It has the tenders (no titles, no descriptions), buyer names per year, the groups
   with median and size only, and summary tables of the anomalies in which every count below 3 is already the text `<3`; it has
   no anomaly rows, no z-scores, no bounds. Tender ids are in it (the search page lists them) but nothing says which are flagged.
   The cards show the exact totals for the chosen year(s), so a `<3` can be worked out from them by subtraction.
   Local full mode (`PUBLIC_MODE=0`) reads `data/processed/public_money.db`.
6. **Aprėptis ir kokybė** (coverage and quality) - for each year, CPV division and procurement method: how many tenders have
   a contract value, an estimated value, bid data, a method and a category (n and share). Groups under 30 tenders show no share.
7. **Vertės pasiskirstymas** (value distribution) - median, quartiles and the 10th-90th percentile range of known contract
   values by CPV division (inside one category) or by category, a box plot and a histogram. One year at a time, no inflation
   adjustment, no minimum or maximum shown.
8. **Konkurencijos palyginimas** (competition comparison) - the single-bid share with its 95 % Wilson interval by CPV
   division, by method and by year (2024 not compared; direct awards excluded unless switched on). Groups under 30 tenders
   with bid data show "maža imtis".
9. **Žodynėlis** (glossary) - plain-language explanations of the terms (CPV, median, quartiles, confidence interval, robust z-score,
   statistical anomaly, coverage, `<3` and others). Each entry separates the official legal meaning (or says we do not examine
   it) from how this app uses the word. Small "ⓘ" buttons next to key terms on the other pages open a short explanation and
   link here.
10. **Sezoniškumas** (seasonality) - tenders per month and year by *record date* (the source field `record_date`, whose meaning
    the source does not document: it is not stated to be the purchase, contract or spending date), optionally for one CPV
    division or method. Cells show n and the month's share of that year's tenders in the selected group.
11. **Numatoma ir sutarties vertė** (estimated vs contract value) - only tenders with both values above 0 (n and share of all
    tenders shown). A scatter plot made of grid cells (single tenders are never drawn; cells under 3 tenders are hidden in
    public mode) with the equality line, bands of the percentage difference `(contract - estimated) / estimated`, and median and
    quartiles by CPV division and method (groups under 30 such tenders: "maža imtis"). Repeated lot values and scope changes can
    affect the difference; the data do not say why values differ.
12. **Duomenų istorijos** (data stories) - five short stories computed from the data (tenders and value coverage per year, method
    mix, share of known value by CPV division, how often bid data exists, goods/services/works mix). Each has a question, chart,
    explanation, n and coverage, limitation and source line. Cross-year stories use 2020-2023 only.
13. **Metodika** (methodology) and 14. **Duomenų šaltiniai** (data sources) - the two project documents
   [docs/methodology.md](docs/methodology.md) and [docs/data_sources.md](docs/data_sources.md), shown read-only (never
   edited by the app). The documents are **English only**; the page has a short Lithuanian summary and says so. Links
   to other files inside the documents are shown as plain text because they would not work in the app.

**Starting points, share links and CSV exports.**
- The overview has "Klausimai, nuo kurių galite pradėti": ten buttons that open the right page with the year, division, method or
  category already chosen. The numbers, coverage and limits stay visible on the target page.
- **Share links:** the page, the year and the main filters are kept in the address (`?year=2022&direct=1` and similar), so a copied
  link opens the same view. Only these choices are stored; nothing else (no search text, no buyer names, no ids). Unknown or
  invalid values are ignored and the defaults are used. A "Dalintis šiuo vaizdu" button under each page shows the link.
- **CSV exports** (pages 6-8 and 10-12, and the buyer timeline): an aggregated download with `;` as separator, UTF-8 with BOM. The first lines give the page, date,
  period, selected filters, n and coverage of the year, source and licence, method note, limits and the small-count rule;
  the tables follow. No tender ids. In public mode counts below 3 are written `<3` and their share is left empty.

The app shows only numbers from the database: no scores, no supplier names, no map. All visible texts are in one file,
`src/ui_texts.py` (a dictionary per language; to add a language, copy the `"lt"` block and translate the values).
Colours are set in `.streamlit/config.toml` and `src/style.css`; `.streamlit/config.toml` also switches off Streamlit's
usage statistics. Numbers follow Lithuanian style (space between thousands, decimal comma, written in
`src/formatting.py`), empty values show as "–", numbers in on-screen tables are right-aligned, and on-screen tables
sort as text (the CSV downloads keep real numbers: UTF-8 with a byte-order mark, `;` as separator, so Excel shows
Lithuanian letters correctly). CPV divisions use their official Lithuanian names; a division without a
name is shown as its code only.

**Code layout of the app.** `src/app.py` (pages and data loading), `src/ui_texts.py` (all visible words),
`src/formatting.py` (number and empty-value style; no Streamlit, tested), `src/group_stats.py` (group tables for pages 6-8 and the CSV text; no Streamlit, tested), `src/trend_stats.py` (buyer timeline, seasonality, estimated-vs-contract and story calculations; no Streamlit, tested), `src/view_state.py` (reads and writes the share-link parameters safely; no Streamlit, tested), `src/widgets_html.py` (cards, column chart,
share bars, dot plot and table as small HTML pieces; every text is escaped; tested), `src/style.css`.

**What differs from the mockup.** The mockup has no language switch in the app: there is none, because only Lithuanian
texts exist and a selector that changes nothing would be misleading (to add English, translate the `"lt"` block in
`ui_texts.py` as a new `"en"` block and then add a selector). The mockup's sample numbers (monthly values, buyer
A-E, share values) are replaced by values from the database. Streamlit has no way to draw the mockup's exact sidebar
and top bar, so they are approximated with CSS that depends on Streamlit's internal element names and may need
adjusting after a Streamlit upgrade.

### Files that stay local (tender ids)

These files in `docs/anomalies/` list tender ids, so they are in `.gitignore` and not tracked by git. They stay on your
machine and are regenerated by the scripts (nothing needs them to be in git; the tests and the app do not read them):

| File | Made by |
|---|---|
| `flagged_audit.csv` | `src/audit_flagged.py` |
| `manual_review_sample.csv` | `src/evaluate_anomalies.py` (the answer key goes to `data/processed/anomalies/`, also ignored) |
| `manual_review_sheet.csv`, `manual_review_sheet_original.csv` | `src/prepare_review.py`, then `src/rule_review.py` (fills the sheet and keeps the original) |
| `manual_review_facts.csv` | `src/prepare_review_facts.py` |

Order after the database is built: `audit_flagged.py`, `evaluate_anomalies.py`, `prepare_review.py`,
`prepare_review_facts.py`, `rule_review.py`, then `evaluate_anomalies.py` once more (it writes the review result into
section 4.4 of `method_and_evaluation.md` when the filled sheet exists) and `score_review.py`. Checked: with the five files
removed, the tests pass and the scripts recreate all five byte for byte. The generated `.md` documents in that folder
hold counts only and stay in git. Do not run `prepare_review.py` after filling the sheet by hand: it recreates an empty sheet.

### Run locally in full mode

The app starts in public mode. For the full local view of the anomalies page (tender-level tables and CSV download):

```
# PowerShell
$env:PUBLIC_MODE = "0"; streamlit run src\app.py

# Git Bash
PUBLIC_MODE=0 streamlit run src/app.py
```

Do not set `PUBLIC_MODE` (or set it to `1`) on a public deployment. The tests cover both modes
(`tests/test_public_mode.py`, `tests/test_public_db.py`); tests that need the full database skip themselves when it is absent.

### Publishing

The app is live at <https://lt-procurement-xray-muwx4umkaezdwyfrksta3e.streamlit.app/>; the public repository is <https://github.com/mariusatk/lt-procurement-xray>. Later changes are pushed to that repository as ordinary commits (history is never rewritten): see "Updating the public repo later" in [docs/PUBLISHING.md](docs/PUBLISHING.md).

Public deployment (Streamlit Community Cloud) is done from a NEW repository with one commit, never from this history.
`python src\prepare_public_repo.py <new folder>` copies the public files (not `CLAUDE.md`, not `docs/design/`, no `data/` except
`data/public/` and `data/reference/`) and scans the copy for tender ids, private strings and development packages;
`--init` makes the one commit with the GitHub noreply address. It never pushes. The steps in order: [docs/PUBLISHING.md](docs/PUBLISHING.md).

## Tests and the rebuild check

Two different safety nets (both need `pip install -r requirements-dev.txt`; pytest is listed there for this reason only):

```powershell
python -m pytest tests              # rules only: tiny made-up examples, no real data, takes about a second
python src\rebuild_check.py         # the whole chain on the real raw files, in a temporary folder, a few minutes at most
```

- **`tests/`** checks the pure rules: one CPV code per tender and 8-digit codes (leading zero kept, 7 digits rejected);
  the contract value rule (EUR only, largest per lot, then the sum, empty and never 0); the identical-value tolerance
  (0.005 EUR); the single-bid share and its Wilson interval; the robust z-score, the group rule (n >= 30, MAD > 0) and
  the 3.5 threshold; which years count as low coverage; the Lithuanian number style, "–" for empty values and
  the HTML pieces of the app (escaping, bar heights, share bars). The examples are written in the test files, so a test never
  depends on `data/`.
- **`src/rebuild_check.py`** copies `src/` and the raw archives `data/raw/<year>.csv.tar.gz` into a temporary folder,
  runs unpack, clean, build, anomalies and audit there, and compares the result with the expected numbers (2023: 4,854
  tenders, 3,479 with a value, 4,580,065,294 EUR, 1,967 with bid data; 23,596 tenders overall; 53 unusual values =
  26 high + 27 low; audit 23 without / 30 with a pattern) and the new cleaned CSV files with yours byte by byte. Any
  difference prints `DIFFERENT` and the script exits with code 1. Your own `data/` folders are only read. It needs the
  raw archives (run `src\download.py` first). If a number changes **on purpose** (a new rule, a new year), update
  `EXPECTED` in that file in the same commit and say why.
- A passing run means the code still gives the numbers written in the docs; it does not prove that the numbers are
  right about the world (see the data limits above).

## Documentation

- [docs/data_sources.md](docs/data_sources.md) - every dataset (source, download date, licence) and everything verified
  about the data: table inspection, the cleaning rules with their checks, the year-by-year comparison, the 2024
  findings, the database and app steps.
- [docs/methodology.md](docs/methodology.md) - how the numbers are made, in plain words, and the known limits.
- [docs/analysis/](docs/analysis/) - generated reports and tables (see above).
- [docs/anomalies/method_and_evaluation.md](docs/anomalies/method_and_evaluation.md) - the unusual-value method and its
  evaluation (generated).
- [docs/anomalies/data_quality_audit.md](docs/anomalies/data_quality_audit.md) - data-quality audit of the flagged tenders.

## Project phases

1. Download and inspect data - done (now 2020-2024)
2. Clean and load into SQLite - done
3. Basic analysis - done
4. Streamlit app - done
5. Unusual contract values with evaluation - method and evaluation built; manual review of the sample and the app pages follow
6. Deployment, README, tests - tests and rebuild check built; deployment follows
7. Optional: "Ask Lithuania AI"
