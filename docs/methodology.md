# Methodology

How the numbers in this project are made, in plain words. The exact rules and the checks behind them are in
[data_sources.md](data_sources.md); the code is in `src/`. Everything here describes the data as it is: it says nothing
about the reasons behind a number.

## 1. What one row is

One row of the table `tenders` is one **tender** (one `main_ocid` in the source). Every tender belongs to one year,
`source_year`: the year of the file it came from. The scripts check that this equals the year of its `record_date`.

## 2. One CPV code per tender

CPV is the EU's classification of what is bought (goods, services, works). A tender can list several items, each with
its own CPV code. The analysis needs one code per tender, so:

1. Look at all items of the tender (`tender_items.csv`) and count how often each 8-digit code appears.
2. Take the code that appears **most often**.
3. If two codes are equally frequent, take the one that appears **first in the file**. The order in the file means
   nothing, so this tie-break is arbitrary, but it is always the same.
4. The **CPV division** is the first two digits of that code (for example `33` for medical equipment). It is the coarse
   group used in the charts and tables.

Two helper columns tell how well one code describes the tender: `n_cpv_codes` (how many different codes its items
have) and `cpv_mixed` (the items belong to more than one division). In 2023, 14% of tenders are mixed. For them the
division describes only part of the purchase.

CPV codes are always handled as **text**, never as numbers: as numbers the leading zero of divisions such as `03` and
`09` would be lost.

## 3. Contract value per tender (largest per lot, then the sum)

The contract value of a tender comes from its award rows (`awards.csv`), in euros only.

1. Keep only award rows that have an amount **and** the currency EUR. Other currencies (a few in DKK or BGN) are not
   converted and are left out.
2. Group the awards by **lot** (the same tender and the same `relatedLots`). Inside each lot take the **largest** value.
3. **Add up** the lots of the tender. This is the tender's `contract_value_eur`.
4. A tender without any usable value keeps an **empty** value (never 0), together with a `value_status` that says why
   it is empty (for example `no_award`: the source has no award row for it).

Why the largest per lot and not the plain sum: when a lot has several awards, in most of those lots every award carries
exactly the same amount. That looks like one total value repeated once for each supplier. Adding them would count the
same money several times (for 2023 it would give 11.7 billion EUR instead of 4.58 billion). This explanation is a
reading of the numbers, not something the source documents.

The estimated value (`estimated_value_eur`, from `main.csv`) is a different number: the estimate made when the
tender was announced. It is kept in its own column and is never used as a contract value.

## 4. Electronic bids and the single-bid share

The source gives, per lot, the number of **electronic** bids (`electronicBids`). Whether this equals all bids was not
verified. From it each tender gets `bids_status`:

- `all_lots`: a bid number exists for every lot of the tender;
- `some_lots`: it exists for only some lots (the tender total is then a lower bound);
- `no_electronic_data`: no bid number at all. For these tenders the level of competition is **unknown**. They are not
  counted as "competitive" or as "single-bid".

**Single bid** (the indicator used everywhere): the tender has bid data, and **every lot that has data has exactly one
electronic bid** (the largest bid number over its lots is 1).

**Single-bid share** of a group = tenders with a single bid / tenders **with bid data** in the group. It is measured only
on tenders with bid data, so every table shows that count (`n`) next to the share. Direct awards are shown on their
own, because a direct award is not a competitive procedure and "one bid" means something different there.

**Interval.** A share measured on few tenders is uncertain, so every share comes with a **95% interval** (the Wilson
interval): a range of values that is plausible for the true share given the number of tenders. With about 30 tenders the
range is wide, with 2,000 it is narrow. The calculation is plain arithmetic (`wilson_interval` in `src/analysis.py`)
with z = 1.96. If the intervals of two groups or two years overlap, the difference between them cannot be told apart
from chance at this sample size. Where fewer than 30 tenders have bid data, the share is not computed at all.

## 5. Median and size classes

For contract values the **median** (the middle value) is used instead of the mean: a few very large tenders move the
mean a lot (the 10 largest tenders hold between 26% and 43% of the known contract value, depending on the year). Very large values are treated as
statistical outliers. They are not corrected or removed, and they are not known to be errors.

## 6. Coverage and how years are compared

**Coverage** = the share of tenders that have the field at all: a contract value, electronic bid data, a tender end
date. Every figure about values or bids describes only the tenders that have that data, not all tenders.

Years can be put next to each other (2020-2023) when their coverage is similar, with `n` and the 95% interval next to
every share. **2024 is flagged as lower coverage** (`low_coverage_year = 1`): much less of its data has a contract
value, bid data and an end date, and its last two months look different from the rest of the year (coverage and
numbers in [data_sources.md](data_sources.md)). The data does not say why. It is shown with a warning, kept out of the
conclusions in `docs/analysis/comparison.md`, and not compared with the other years.

## 7. Known limits

- **Missing data is not random.** Coverage differs between procurement methods and categories, so a difference between
  groups can reflect what is recorded and not only what happens.
- **Dates.** `record_date` and `tender_end_date` have no documented meaning. Months in the reports are record months,
  not publication or award months, and no durations are computed.
- **One code per tender** hides the other items of a mixed tender.
- **A weaker assumption in some years.** The "largest value per lot" rule assumes that several awards of one lot usually
  repeat one value. Lots with several awards of different values are few in 2020-2023 (2 to 12 per year) but 45 in 2024;
  for them the rule may understate the contract value.
- **Small groups.** Groups with fewer than 30 tenders are flagged, and no competition indicator is shown for them.
- **No explanations.** A pattern in the data is described, never explained. A difference between a contract value and
  an estimated value, or a single electronic bid, is not evidence of anything by itself.
- **Buyers.** `buyer_id` is an identifier of the source, not a company code. One `buyer_id` stands for two different
  organisations in different years, and buyers are not ranked by any competition indicator (samples per buyer are too
  small).
- **Personal data (GDPR).** No supplier data is loaded. The free-text columns of tenders (title, description) may
  contain names of people and are not shown anywhere in the app or the reports.

## 8. Small numbers in the public version

The public app (public mode, the default) reads only the small public database. To keep groups of a few tenders from being
read one by one, two rules apply to every table, card, caption and chart that counts or sums tenders:

- **Counts below 3 are shown as "<3".** This includes zero. A share that would give the hidden count back (the
  count divided by a known total) is left empty ("-"). Bar charts draw no bar for a value below 3.
- **A value (a sum of contract values) is shown only when at least 10 tenders of the group have a value.** The sum of a
  few values is close to one single contract. The count of tenders stays visible, so the reader can see why the value is
  missing. Shares of the known value use the whole known value of the buyer as the denominator, including hidden
  values, so the shares that are shown can add up to less than 100 %.

The same threshold of 10 decides which CPV divisions of a buyer get their own row: divisions with fewer than 10 tenders
are merged into "other CPV divisions" (their counts still add up). The buyer portfolio covers 2020-2023 together; 2024 is
shown only in the yearly timeline because its coverage is lower (see section 6).

Local mode (`PUBLIC_MODE=0`, full database on one's own machine) shows exact numbers. The tender search lists one row per
tender and is not masked, because one row is one tender; its summary cards follow the rules above. The anomaly page shows
its overall totals exact (aggregate only) and masks the counts of single groups.

These rules describe what is shown, not what is true: they hide small numbers, they do not correct them. A buyer's
portfolio is a description of recorded tenders, not an assessment of the buyer.

