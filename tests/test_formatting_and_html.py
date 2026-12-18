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


def test_share_bars_show_full_names_escaped_and_length_equals_share():
    chart = w.share_bars([("A <i> very long division name that must not be cut", 60.0), ("Other", 40.0)], "t", "s", "f")
    assert "very long division name that must not be cut" in chart and "…" not in chart
    assert "width:60.00%" in chart and "hfill rest" in chart            # the last row is the grey "other" row
    assert "<i>" not in chart.replace('<i class="hfill', "")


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


def test_log_position_is_logarithmic_and_box_plot_escapes_text():
    assert w.log_position(1_000, 1_000, 1_000_000) == 0.0 and w.log_position(1_000_000, 1_000, 1_000_000) == 100.0
    assert abs(w.log_position(31_622.7766, 1_000, 1_000_000) - 50.0) < 0.01          # the middle of 3 decades
    row = {"label": "A <b>", "n_text": "n = 40", "value_text": "10 000", "p10": 2_000, "q1": 5_000, "median": 10_000,
           "q3": 40_000, "p90": 200_000}
    chart = w.box_plot([row], {3: "1 tūkst.", 4: "10 tūkst.", 5: "100 tūkst.", 6: "1 mln."}, ("a", "b", "c"), "t", "s", "n")
    assert "A &lt;b&gt;" in chart and "<b>10 000</b>" in chart and "bx-med" in chart


def test_count_bars_scale_to_the_largest_count_and_skip_hidden_bins():
    chart = w.count_bars([("a", 50, "50"), ("b", 25, "25"), ("c", None, "<3")], "t", "s", "f")
    assert "width:100.00%" in chart and "width:50.00%" in chart and "width:0.00%" in chart and "&lt;3" in chart


def test_grid_scatter_draws_cells_escapes_texts_and_has_a_text_summary():
    import widgets_html as w
    html_text = w.grid_scatter([(0, 0, 5), (2, 3, 40)], 4, [(0, "100"), (2, "<b>")], "Title <x>", "sub", "X", "Y", "note",
                               "summary text")
    assert html_text.count('class="gcell"') == 2 and html_text.count("\n") == 0
    assert "<b>" not in html_text and "&lt;b&gt;" in html_text and "Title &lt;x&gt;" in html_text
    assert 'class="sr-only">summary text' in html_text and 'class="gdiag"' in html_text


def test_stacked_bars_escape_texts_skip_nothing_and_list_numbers_for_screen_readers():
    import widgets_html as w
    html_text = w.stacked_bars([("2022", [("A <i>", 70.0), ("B", 30.0)])], ["A <i>", "B"], "T", "s", "foot")
    assert html_text.count('class="seg"') == 2 and html_text.count("\n") == 0
    assert "<i>" not in html_text.replace('<i class="seg"', "").replace('<i style=', "").replace("</i>", "")
    assert "2022: A &lt;i&gt; 70,0 %, B 30,0 %" in html_text
