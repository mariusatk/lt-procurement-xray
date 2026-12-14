# Data licence and attribution

**The data, the public database and the reports in this repository are licensed under
[Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International (CC BY-NC-SA 4.0)](https://creativecommons.org/licenses/by-nc-sa/4.0/).**
The code (`src/`, `tests/`, configuration files) is under the MIT licence (see `LICENSE`).

| Path | Licence |
|---|---|
| `data/public/` (the public database) | CC BY-NC-SA 4.0 |
| `docs/` (reports and documents generated from the data) | CC BY-NC-SA 4.0 |
| `data/reference/cpv_divisions.csv` | Official CPV 2008 names, (c) European Union (Regulation (EC) No 213/2008), reused with attribution |
| `src/`, `tests/`, `.streamlit/`, `requirements*.txt` | MIT |

## Source (attribution)

The contract data comes from **OpenTender Lithuania** (underlying sources: TED for contracts above the EU thresholds and the
national portal CVP IS for contracts below them), published through the
**Open Contracting Partnership data registry**: <https://data.open-contracting.org/en/publication/68>
(licence CC BY-NC-SA 4.0, years 2020-2024 downloaded on 2026-12-14). This project is not affiliated with, and is not endorsed by,
the publishers of the data.

## What we changed (adaptation)

The data in this repository is **an adaptation** of the source files. We:
- kept five years (2020-2024) and, per tender, only the fields listed in `src/build_public_db.py`;
- removed supplier and award details, and the free-text title and description of every tender;
- cleaned and combined fields (one CPV division per tender, one contract value per tender: the largest value per lot, then the sum,
  in EUR only; electronic-bid counts per tender; buyer names per year);
- calculated indicators (shares, intervals, statistical anomalies by a robust z-score within groups of similar tenders);
- replaced the anomaly results by summary counts (counts below 3 are shown as "<3").

Because of the ShareAlike term, anything you build from these files must be shared under the same licence.

## Non-commercial demonstration project

This is a free, non-commercial demonstration and learning project. It has no advertising, no payments and no paid service.
Please respect the NonCommercial term of the licence.

## Not evidence of wrongdoing

The numbers describe statistics. A "statistical anomaly" is a value that is unusual compared with similar tenders; it is **not
evidence of wrongdoing, error or illegality** by any buyer or supplier, and no buyer is named in connection with it.
Data gaps, rounding, units and how values were entered can all produce unusual numbers. No warranty is given.
