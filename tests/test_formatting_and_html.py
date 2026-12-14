"""Lithuanian number style, empty values as an en dash, and the small HTML builders."""
import math

import pandas as pd

import formatting
import widgets_html as w

NBSP = "\u00a0"


def test_thousands_are_spaces_and_decimals_are_commas():
    assert formatting.lt_number(1234567.8, 1) == f"1{NBSP}234{NBSP}567,8"
    assert formatting.lt_number(1234567.8, 0) == f"1{NBSP}234{NBSP}568"
    assert formatting.lt_number(999, 0) == "999"
    assert formatting.lt_number(0.5, 2) == "0,50"


def test_empty_values_show_an_en_dash_never_zero_or_nan():
    assert formatting.lt_number(float("nan")) == "–"
    assert formatting.lt_number(None) == "–"
    assert formatting.pct_text(float("nan")) == "–"
    assert formatting.pct_text(71.7) == f"71,7{NBSP}%"


def test_table_formatting_known_unknown_and_text_columns():
    table = pd.DataFrame({"n_tenders": [4854, 12], "pct_with_value": [71.74, float("nan")],
                          "z_score": [3.567, -4.0], "other_count": [1500, 20], "other_share": [1.25, 3.0],
                          "year": [2023, 2024], "name": ["A", ""], "note": [None, "x"]})
    shown = formatting.format_numbers(table)
    assert shown["n_tenders"].tolist() == [f"4{NBSP}854", "12"]
    assert shown["pct_with_value"].tolist() == ["71,7", "–"]
    assert shown["z_score"].tolist() == ["3,57", "-4,00"]
    assert shown["other_count"].tolist() == [f"1{NBSP}500", "20"]        # an unlisted whole-number column
    assert shown["other_share"].tolist() == ["1,2", "3,0"]               # an unlisted decimal column
    assert shown["year"].tolist() == ["2023", "2024"]                    # a year is never "2 023"
    assert shown["name"].tolist() == ["A", "–"] and shown["note"].tolist() == ["–", "x"]


def test_no_english_style_number_is_left_in_a_formatted_table():
    shown = formatting.format_numbers(pd.DataFrame({"a_count": [1234567], "b": [1234.5]}))
    assert shown["a_count"].iloc[0] == f"1{NBSP}234{NBSP}567"          # no 1,234,567
    assert shown["b"].iloc[0] == f"1{NBSP}234,5"                        # no 1,234.5


def test_html_texts_are_escaped():
    card = w.kpi_cards([{"label": "<b>x</b>", "help": 'a"b', "value": "1", "foot": "<script>"}])
    assert "<script>" not in card and "&lt;script&gt;" in card and "&lt;b&gt;" in card and "&quot;" in card
    assert "\n" not in card                                  # one line: no blank line to cut the HTML block


def test_nice_top_is_at_or_above_value_and_round():
    for value in (7, 42, 380, 481, 1234, 90_000):
        top = w.nice_top(value)
        assert top >= value and top <= 2.6 * value
        step = top / 5                                        # five equal steps ...
        assert step / 10 ** math.floor(math.log10(step)) in (1, 2, 5)   # ... of 1, 2 or 5 times a power of ten
    assert w.nice_top(481) == 500 and w.nice_top(43) == 50 and w.nice_top(7) == 10 and w.nice_top(0) == 5


def test_bar_heights_are_relative_to_the_scale_top():
    chart = w.bar_chart([("Sau", 250), ("Vas", 500)], "T", "S")
    assert "height:50.00%" in chart and "height:100.00%" in chart       # 250 and 500 on a 0-500 scale


def test_donut_shares_make_a_full_circle_and_names_are_escaped():
    chart = w.donut([("A <i>", 60.0), ("B", 40.0)], "100 %", "x", "t", "s", "f")
    assert "#5745b4 0.000% 60.000%" in chart and "#31a99a 60.000% 100.000%" in chart
    assert "<i>" not in chart.replace('<i class="swatch"', "")


def test_dot_plot_marks_small_groups_without_a_dot():
    rows = [{"label": "big", "n_text": "n = 100", "value_text": "40,0 %", "share": 40.0, "low": 30.0, "high": 50.0,
             "direct": False, "small_text": ""},
            {"label": "small", "n_text": "n = 5", "value_text": "", "share": math.nan, "low": math.nan,
             "high": math.nan, "direct": True, "small_text": "n < 30"}]
    plot = w.dot_plot(rows, ("a", "b", "c"), ["0 %", "100 %"], "t", "s", "i", "n")
    assert plot.count('<span class="dot') == 1 and "n &lt; 30" in plot
    assert 'left:30.00%;width:20.00%' in plot


def test_html_table_aligns_numbers_and_shows_dash_for_empty():
    table = w.html_table(["Name", "n"], [["A", "5"], ["B", ""]], [False, True], "t", "s")
    assert '<th class="num">n</th>' in table and '<td class="num">–</td>' in table


def test_format_numbers_leaves_text_in_a_number_column_alone():
    table = pd.DataFrame({"n_high": ["<3", "14"], "n_scored": ["3 029", "120"]})
    shown = formatting.format_numbers(table)
    assert shown["n_high"].tolist() == ["<3", "14"] and shown["n_scored"].tolist() == ["3 029", "120"]
