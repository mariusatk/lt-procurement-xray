"""Download yearly Lithuanian OpenTender data (CSV) into data/raw.

Source page: https://data.open-contracting.org/en/publication/68
Each file is saved exactly as received. Nothing is changed or unpacked here.
An existing file is never overwritten. The size of every new file is checked against the size
the registry reported (EXPECTED_BYTES); a different size stops the script.

Run for the years in src/years.py:  python src/download.py
Run for chosen years only:         python src/download.py 2024
"""

import sys
from datetime import date
from pathlib import Path
from urllib.request import Request, urlopen

from years import YEARS

# Size in bytes that the registry reported (HTTP header Content-Length) on 2026-12-14.
# 2023 was downloaded earlier; its size matches this number too.
EXPECTED_BYTES = {
    2020: 5_210_831,
    2021: 5_396_103,
    2022: 5_725_672,
    2023: 5_782_503,
    2024: 5_635_275,
}

# data/raw relative to this file (src/download.py -> project root -> data/raw)
RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"


def download(year: int) -> Path:
    file_name = f"{year}.csv.tar.gz"
    url = f"https://data.open-contracting.org/en/publication/68/download?name={file_name}"
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    target = RAW_DIR / file_name

    # Raw data must stay untouched, so never overwrite an existing file.
    if target.exists():
        print(f"[{year}] Already exists, not downloading again: {target.name} ({target.stat().st_size:,} bytes)")
        return target

    print(f"[{year}] Downloading {url}")
    request = Request(url, headers={"User-Agent": "public-money-xray-learning-project"})

    # Save to a temporary name first, so a broken download never looks like a finished file.
    temp = target.with_name(file_name + ".part")
    with urlopen(request, timeout=60) as response, open(temp, "wb") as out_file:
        while True:
            chunk = response.read(1024 * 256)  # read 256 KB at a time
            if not chunk:
                break
            out_file.write(chunk)

    size = temp.stat().st_size
    expected = EXPECTED_BYTES.get(year)
    if expected is not None and size != expected:
        raise SystemExit(f"[{year}] Size differs: got {size:,} bytes, the registry reported {expected:,}. "
                         f"The partial file is kept as {temp.name} for inspection; nothing was renamed.")
    temp.rename(target)

    print(f"[{year}] Saved: {target.name}  {size:,} bytes ({size / (1024 * 1024):.1f} MiB)"
          + ("  - matches the registry size" if expected is not None else ""))
    print(f"[{year}] Download date: {date.today().isoformat()}")
    return target


if __name__ == "__main__":
    chosen = [int(argument) for argument in sys.argv[1:]] or YEARS
    for chosen_year in chosen:
        download(chosen_year)
