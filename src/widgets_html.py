"""Small HTML pieces for the app (cards, bar chart, donut, dot plot, table), built from numbers and texts.

Why HTML: Streamlit's own charts cannot be made to look like the design mockup (docs/design/mockup_overview.html)
or to use Lithuanian number style on their axes. These functions only BUILD text; they contain no Streamlit
and no visible sentences: every text comes in as an argument (the app takes them from ui_texts.py).

Safety: every text that comes in is passed through html.escape, so a name from the data can never become HTML.
Each function returns ONE line without blank lines (st.markdown would cut an HTML block at a blank line).
The CSS classes used here are in src/style.css.
"""

import html
import math

from formatting import EMPTY_TEXT, lt_number

DONUT_COLOURS = ["#5745b4", "#31a99a", "#8271d9", "#b1a5ee", "#d1c9f5", "#e0a96b", "#eceaf5"]
DOT_COLOUR_DIRECT = "direct"


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def kpi_cards(cards: list[dict]) -> str:
    """Cards with a small title, a '?' with an explanation (hover), a big value and a foot line.

    Each card: {"label", "help", "value", "foot"}.
    """
    parts = []
    for card in cards:
        parts.append(
            f'<article class="card kpi"><div class="kpi-top">{esc(card["label"])} '
            f'<span class="info" title="{esc(card["help"])}">?</span></div>'
            f'<div class="kpi-value">{esc(card["value"])}</div><div class="kpi-foot">{esc(card["foot"])}</div></article>')
    return f'<div class="kpis">{"".join(parts)}</div>'


def note_box(title: str, items: list[str]) -> str:
    """The yellow box with a title and short bullet points."""
    bullets = "".join(f"<li>{esc(item)}</li>" for item in items)
    return (f'<div class="note"><div class="note-icon">i</div><div><h3>{esc(title)}</h3><ul>{bullets}</ul></div></div>')


def topline(left_label: str, current: str, right_text: str) -> str:
    """Breadcrumb on the left ('Pagrindinis / <b>Apžvalga</b>') and a small status text on the right."""
    return (f'<div class="topline"><div class="breadcrumb">{esc(left_label)} / <b>{esc(current)}</b></div>'
            f'<div class="updated">{esc(right_text)}</div></div>')


def hero(title: str, text: str, small: bool = False) -> str:
    return f'<div class="hero{" hero-small" if small else ""}"><h1>{esc(title)}</h1><p>{esc(text)}</p></div>'


def nice_top(value: float) -> float:
    """The top of a scale with 5 equal steps that are round numbers (1, 2 or 5 times a power of ten).

    Example: 481 -> 500 (steps of 100); 43 -> 50 (steps of 10); 7 -> 10 (steps of 2). At least 5.
    """
    value = max(value, 5.0)
    magnitude = 10 ** math.floor(math.log10(value))
    candidates = [5 * step * 10 ** k for k in (-1, 0, 1) for step in (1, 2, 5) if 5 * step * 10 ** k * magnitude >= value]
    return min(candidates) * magnitude


def bar_chart(bars: list[tuple[str, float]], title: str, subtitle: str) -> str:
    """A column chart in a card. `bars` = [(label under the bar, value)]. Bar height = value / top of the scale.

    The scale starts at 0 and ends at a round number above the largest value, so the heights are honest.
    """
    top = nice_top(max([value for _, value in bars] + [0]))
    lines = "".join(f'<i class="gl" style="top:{pos}%"></i>' for pos in (0, 20, 40, 60, 80, 100))
    ylabels = "".join(f'<span class="yl" style="top:{pos}%">{lt_number(top * (100 - pos) / 100, 0)}</span>'
                      for pos in (0, 20, 40, 60, 80, 100))
    columns = []
    for label, value in bars:
        height = 100 * value / top
        columns.append(f'<div class="bar" style="height:{height:.2f}%" data-v="{lt_number(value, 0)}" '
                       f'title="{esc(label)}: {lt_number(value, 0)}"><span class="month">{esc(label)}</span></div>')
    return (f'<article class="card panel"><div class="panel-head"><h2>{esc(title)}</h2>'
            f'<span class="subtle">{esc(subtitle)}</span></div><div class="chart-area"><div class="plot">'
            f'{lines}{ylabels}<div class="bars">{"".join(columns)}</div></div></div></article>')


def donut(slices: list[tuple[str, float]], center_big: str, center_small: str, title: str, subtitle: str,
          foot: str) -> str:
    """A donut of shares. `slices` = [(label, share in percent)], shares add up to about 100. Legend on the right."""
    stops, start = [], 0.0
    for index, (_, share) in enumerate(slices):
        colour = DONUT_COLOURS[index % len(DONUT_COLOURS)]
        end = min(start + share, 100.0)
        stops.append(f"{colour} {start:.3f}% {end:.3f}%")
        start = end
    rows = "".join(
        f'<div class="legend-row"><i class="swatch" style="background:{DONUT_COLOURS[i % len(DONUT_COLOURS)]}"></i>'
        f'<span class="legend-label">{esc(label)}</span> <b>{lt_number(share, 1)}\u00a0%</b></div>'
        for i, (label, share) in enumerate(slices))
    return (f'<article class="card panel"><div class="panel-head"><h2>{esc(title)}</h2>'
            f'<span class="subtle">{esc(subtitle)}</span></div><div class="donut-layout">'
            f'<div class="donut" style="background:conic-gradient({", ".join(stops)})"><div class="donut-center">'
            f'<strong>{esc(center_big)}</strong><span>{esc(center_small)}</span></div></div>'
            f'<div class="legend">{rows}</div></div><div class="coverage">{esc(foot)}</div></article>')


def dot_plot(rows: list[dict], head: tuple[str, str, str], axis_labels: list[str], title: str, subtitle: str,
             intro: str, note: str) -> str:
    """Share with its 95% range per row. Each row: {"label", "n_text", "value_text", "share", "low", "high",
    "direct": bool, "small_text": str}. A row without a share (too few tenders) shows `small_text` instead of a dot.
    """
    body = []
    for row in rows:
        if row["share"] is None or math.isnan(row["share"]):
            track = f'<div class="track"><span class="plot-small">{esc(row["small_text"])}</span></div>'
            value = ""
        else:
            width = max(row["high"] - row["low"], 0.0)
            kind = " direct" if row["direct"] else ""
            track = (f'<div class="track"><span class="ci" style="left:{row["low"]:.2f}%;width:{width:.2f}%"></span>'
                     f'<span class="dot{kind}" style="left:{row["share"]:.2f}%"></span></div>')
            value = esc(row["value_text"])
        body.append(f'<div class="plot-row"><span class="plot-label">{esc(row["label"])}</span>{track}'
                    f'<span class="plot-n"><b>{value}</b>{esc(row["n_text"])}</span></div>')
    axis = "".join(f"<span>{esc(label)}</span>" for label in axis_labels)
    return (f'<article class="card panel wide"><div class="panel-head"><h2>{esc(title)}</h2>'
            f'<span class="subtle">{esc(subtitle)}</span></div><p class="plot-intro">{esc(intro)}</p>'
            f'<div class="dot-plot"><div class="plot-head"><span>{esc(head[0])}</span><span>{esc(head[1])}</span>'
            f'<span style="text-align:right">{esc(head[2])}</span></div>{"".join(body)}'
            f'<div class="axis">{axis}</div></div><p class="plot-note">{esc(note)}</p></article>')


def html_table(headers: list[str], rows: list[list[str]], numeric: list[bool], title: str, subtitle: str,
               foot: str = "") -> str:
    """A card with a table. Cells are text (already formatted); numeric columns are right-aligned.
    An empty cell shows "–".
    """
    head = "".join(f'<th class="{"num" if is_num else ""}">{esc(h)}</th>' for h, is_num in zip(headers, numeric))
    body = "".join(
        "<tr>" + "".join(f'<td class="{"num" if is_num else ""}">{esc(cell) if str(cell) != "" else EMPTY_TEXT}</td>'
                         for cell, is_num in zip(row, numeric)) + "</tr>" for row in rows)
    foot_html = f'<div class="coverage">{esc(foot)}</div>' if foot else ""
    return (f'<article class="card panel"><div class="panel-head"><h2>{esc(title)}</h2>'
            f'<span class="subtle">{esc(subtitle)}</span></div><div class="table-wrap"><table><thead><tr>{head}</tr>'
            f'</thead><tbody>{body}</tbody></table></div>{foot_html}</article>')
