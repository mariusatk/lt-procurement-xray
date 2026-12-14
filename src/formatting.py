"""Number and empty-value formatting for what the app shows (Lithuanian style). No Streamlit here, so it can be tested.

Style: a (non-breaking) space between thousands, a comma as the decimal sign, "–" for an empty value.
"""

import pandas as pd

EMPTY_TEXT = "–"  # shown instead of an empty value (never "None" or "nan")
NBSP = "\u00a0"   # a space that never breaks over two lines

# Which table columns hold which kind of number (database names). Used by format_numbers().
WHOLE_NUMBER_COLUMNS = ["n_tenders", "n_with_value", "n_with_bid_data", "n_competitive_with_bid_data",
                        "known_value_eur", "contract_value_eur", "estimated_value_eur", "electronic_bids_total",
                        "group_median_eur", "group_n", "median_eur", "low_threshold_eur", "high_threshold_eur",
                        "n_buyer_tenders", "n_scored", "n_high", "n_low"]
ONE_DECIMAL_COLUMNS = ["pct_with_value", "pct_with_bid_data", "pct_of_buyer_tenders", "pct_single_bid",
                       "range_low", "range_high", "median_total_bids", "percentile_in_group"]
TWO_DECIMAL_COLUMNS = ["fold_vs_group_median", "z_score", "robust_sigma_log10", "pct_flagged"]
YEAR_COLUMNS = ["year", "source_year"]  # shown as plain text: 2023, never "2 023"
NUMBER_COLUMNS = WHOLE_NUMBER_COLUMNS + ONE_DECIMAL_COLUMNS + TWO_DECIMAL_COLUMNS


def lt_number(value: float, decimals: int = 0) -> str:
    """Lithuanian number style: 1234567.8 -> '1 234 568' (decimals=0) or '1 234 567,8' (decimals=1).

    An empty value gives "–".
    """
    if pd.isna(value):
        return EMPTY_TEXT
    text = f"{value:,.{decimals}f}"  # English style first: 1,234,567.8
    # Swap in two steps: commas -> spaces, then the point -> comma. (The order matters.)
    return text.replace(",", NBSP).replace(".", ",")


def whole(number: float) -> str:
    """12345.6 -> '12 346'."""
    return lt_number(number, 0)


def pct_text(value: float) -> str:
    """71.7 -> '71,7 %' (one decimal, a space before the percent sign)."""
    return lt_number(value, 1) + NBSP + "%" if pd.notna(value) else EMPTY_TEXT


def format_numbers(table: pd.DataFrame) -> pd.DataFrame:
    """Turn numbers into Lithuanian-style text and empty values into "–" (for ON-SCREEN tables only).

    Columns named in the lists above get a fixed number of decimals. Any OTHER column that holds numbers
    is formatted too (whole numbers without decimals, others with one), so a number is never shown in
    English style ("1,234.5") by accident. Text columns: an empty cell ("" or missing) becomes "–".
    The columns become text, so clicking a header sorts them as text; the CSV downloads keep real numbers.
    A value that is already text (for example "<3" in the public tables) is left as it is.
    """
    shown = table.copy()
    for column in shown.columns:
        if column in WHOLE_NUMBER_COLUMNS:
            shown[column] = shown[column].map(lambda value: value if isinstance(value, str) else lt_number(value, 0))
        elif column in ONE_DECIMAL_COLUMNS:
            shown[column] = shown[column].map(lambda value: value if isinstance(value, str) else lt_number(value, 1))
        elif column in TWO_DECIMAL_COLUMNS:
            shown[column] = shown[column].map(lambda value: value if isinstance(value, str) else lt_number(value, 2))
        elif column in YEAR_COLUMNS:
            shown[column] = shown[column].map(lambda value: EMPTY_TEXT if pd.isna(value) else str(int(value)))
        elif pd.api.types.is_numeric_dtype(shown[column]) and not pd.api.types.is_bool_dtype(shown[column]):
            values = shown[column].dropna()
            decimals = 0 if (values == values.round(0)).all() else 1
            shown[column] = shown[column].map(lambda value: lt_number(value, decimals))
        else:
            shown[column] = shown[column].map(lambda value: EMPTY_TEXT if pd.isna(value) or value == "" else value)
    return shown
