"""Settings shared by every script that works with several years of data.

Why a small shared file: the list of years and the folder layout must be the same everywhere,
so they are written down once here.

Layout (one folder per year):
    data/raw/<year>.csv.tar.gz           downloaded archive (never changed)
    data/unpacked/<year>/                unpacked CSV files (never changed)
    data/processed/<year>/               cleaned CSV files made by the clean_*.py scripts

Command line used by the clean_*.py scripts:
    python src/clean_cpv.py                 all years in YEARS
    python src/clean_cpv.py --year 2023     one year
    python src/clean_cpv.py --year 2022 2024
"""

import argparse
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent

# Years that were downloaded and compared (see docs/data_sources.md). A script run without --year
# works on all of them. To add a year later: download it, check it, then add it here.
YEARS = [2020, 2021, 2022, 2023, 2024]


def unpacked_dir(year: int) -> Path:
    return PROJECT_DIR / "data" / "unpacked" / str(year)


def processed_dir(year: int) -> Path:
    return PROJECT_DIR / "data" / "processed" / str(year)


def years_from_command_line(description: str) -> list[int]:
    """Read --year from the command line; without it, return every year in YEARS."""
    parser = argparse.ArgumentParser(description=description)
    # choices=YEARS: a typo such as --year 2203 is refused with a clear message.
    parser.add_argument("--year", type=int, nargs="+", choices=YEARS, metavar="YEAR",
                        help=f"one or more of {YEARS}; default: all of them")
    arguments = parser.parse_args()
    return arguments.year or YEARS
