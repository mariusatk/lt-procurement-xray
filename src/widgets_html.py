"""Small HTML pieces for the app (cards, bar chart, share bars, dot plot, table), built from numbers and texts.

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
    summary = f"{title}. {subtitle}: " + "; ".join(f"{label} {lt_number(value, 0)}" for label, value in bars) + "."
    return (f'<article class="card panel"><div class="panel-head"><h2>{esc(title)}</h2>'
            f'<span class="subtle">{esc(subtitle)}</span></div><p class="sr-only">{esc(summary)}</p>'
            f'<div class="chart-area" aria-hidden="true"><div class="plot">'
            f'{lines}{ylabels}<div class="bars">{"".join(columns)}</div></div></div></article>')


def share_bars(rows: list[tuple[str, float]], title: str, subtitle: str, foot: str, grey_last: bool = True) -> str:
    """Horizontal bars of shares with FULL names. `rows` = [(label, share in percent)].
    Each name sits above its bar (so it can wrap instead of being cut off) and the percentage is written at its right.
    Bar length = share on a 0-100 % scale. The last row ("other") is drawn in grey (grey_last=False: all rows alike)."""
    body = []
    for index, (label, share) in enumerate(rows):
        width = max(min(share, 100.0), 0.0)
        grey = " rest" if grey_last and index == len(rows) - 1 and len(rows) > 1 else ""
        body.append(f'<div class="hrow"><div class="hlabel"><span>{esc(label)}</span><b>{lt_number(share, 1)}\u00a0%</b></div>'
                    f'<div class="htrack"><i class="hfill{grey}" style="width:{width:.2f}%"></i></div></div>')
    return (f'<article class="card panel"><div class="panel-head"><h2>{esc(title)}</h2>'
            f'<span class="subtle">{esc(subtitle)}</span></div><div class="hbars">{"".join(body)}</div>'
            f'<div class="coverage">{esc(foot)}</div></article>')


def count_bars(rows: list[tuple[str, float | None, str]], title: str, subtitle: str, foot: str) -> str:
    """Horizontal bars of COUNTS (a histogram). `rows` = [(label, count or None, text at the right)].
    Bar length = count / largest count. A row without a count (None, e.g. fewer than 3 tenders) has no bar."""
    biggest = max([count for _, count, _ in rows if count is not None] + [1])
    body = []
    for label, count, text in rows:
        width = 0.0 if count is None else 100.0 * count / biggest
        body.append(f'<div class="hrow"><div class="hlabel"><span>{esc(label)}</span><b>{esc(text)}</b></div>'
                    f'<div class="htrack"><i class="hfill" style="width:{width:.2f}%"></i></div></div>')
    return (f'<article class="card panel"><div class="panel-head"><h2>{esc(title)}</h2>'
            f'<span class="subtle">{esc(subtitle)}</span></div><div class="hbars">{"".join(body)}</div>'
            f'<div class="coverage">{esc(foot)}</div></article>')


def log_position(value: float, low: float, high: float) -> float:
    """Position (0-100 %) of `value` on a logarithmic axis from `low` to `high`."""
    return 100.0 * (math.log10(value) - math.log10(low)) / (math.log10(high) - math.log10(low))


def box_plot(rows: list[dict], tick_labels: dict, head: tuple[str, str, str], title: str, subtitle: str,
             note: str) -> str:
    """A box plot per row on a shared LOGARITHMIC axis. Each row: {"label", "n_text", "value_text", "p10", "q1",
    "median", "q3", "p90"} (EUR). Box = quartiles, line = median, whiskers = 10th and 90th percentile.
    tick_labels = {power of ten: text}; the axis runs from the smallest to the largest power of ten given."""
    powers = sorted(tick_labels)
    low, high = 10.0 ** powers[0], 10.0 ** powers[-1]
    body = []
    for row in rows:
        p10, q1, med, q3, p90 = (log_position(row[k], low, high) for k in ("p10", "q1", "median", "q3", "p90"))
        track = (f'<div class="track" aria-hidden="true"><span class="ci" style="left:{p10:.2f}%;width:{max(p90 - p10, 0):.2f}%"></span>'
                 f'<span class="bx-box" style="left:{q1:.2f}%;width:{max(q3 - q1, 0):.2f}%"></span>'
                 f'<span class="bx-med" style="left:{med:.2f}%"></span></div>')
        body.append(f'<div class="plot-row"><span class="plot-label">{esc(row["label"])}</span>{track}'
                    f'<span class="plot-n"><b>{esc(row["value_text"])}</b>{esc(row["n_text"])}</span></div>')
    # Each tick label sits exactly under its power of ten (the axis is logarithmic, so the ticks are evenly spaced).
    axis = "".join(f'<span style="left:{log_position(10.0 ** p, low, high):.2f}%">{esc(tick_labels[p])}</span>'
                   for p in powers)
    return (f'<article class="card panel wide"><div class="panel-head"><h2>{esc(title)}</h2>'
            f'<span class="subtle">{esc(subtitle)}</span></div>'
            f'<div class="dot-plot"><div class="plot-head"><span>{esc(head[0])}</span><span>{esc(head[1])}</span>'
            f'<span style="text-align:right">{esc(head[2])}</span></div>{"".join(body)}'
            f'<div class="axis-log" aria-hidden="true"><div class="axis-log-inner">{axis}</div></div></div><p class="plot-note">{esc(note)}</p></article>')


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
            track = (f'<div class="track" aria-hidden="true"><span class="ci" style="left:{row["low"]:.2f}%;width:{width:.2f}%"></span>'
                     f'<span class="dot{kind}" style="left:{row["share"]:.2f}%"></span></div>')
            value = esc(row["value_text"])
        body.append(f'<div class="plot-row"><span class="plot-label">{esc(row["label"])}</span>{track}'
                    f'<span class="plot-n"><b>{value}</b>{esc(row["n_text"])}</span></div>')
    axis = "".join(f"<span>{esc(label)}</span>" for label in axis_labels)
    return (f'<article class="card panel wide"><div class="panel-head"><h2>{esc(title)}</h2>'
            f'<span class="subtle">{esc(subtitle)}</span></div><p class="plot-intro">{esc(intro)}</p>'
            f'<div class="dot-plot"><div class="plot-head"><span>{esc(head[0])}</span><span>{esc(head[1])}</span>'
            f'<span style="text-align:right">{esc(head[2])}</span></div>{"".join(body)}'
            f'<div class="axis" aria-hidden="true">{axis}</div></div><p class="plot-note">{esc(note)}</p></article>')


def html_table(headers: list[str], rows: list[list[str]], numeric: list[bool], title: str, subtitle: str,
               foot: str = "", scroll_hint: str = "") -> str:
    """A card with a table. Cells are text (already formatted); numeric columns are right-aligned.
    An empty cell shows "–".
    """
    head = "".join(f'<th class="{"num" if is_num else ""}">{esc(h)}</th>' for h, is_num in zip(headers, numeric))
    body = "".join(
        "<tr>" + "".join(f'<td class="{"num" if is_num else ""}">{esc(cell) if str(cell) != "" else EMPTY_TEXT}</td>'
                         for cell, is_num in zip(row, numeric)) + "</tr>" for row in rows)
    foot_html = f'<div class="coverage">{esc(foot)}</div>' if foot else ""
    hint = f'<p class="scroll-hint">{esc(scroll_hint)}</p>' if scroll_hint else ""  # shown on narrow screens only (CSS)
    return (f'<article class="card panel"><div class="panel-head"><h2>{esc(title)}</h2>'
            f'<span class="subtle">{esc(subtitle)}</span></div>{hint}<div class="table-wrap"><table><thead><tr>{head}</tr>'
            f'</thead><tbody>{body}</tbody></table></div>{foot_html}</article>')


def grid_scatter(cells: list[tuple[int, int, int]], n_bins: int, ticks: list[tuple[int, str]], title: str, subtitle: str,
                 x_title: str, y_title: str, note: str, summary: str) -> str:
    """A scatter plot made of CELLS: `cells` = [(x bin, y bin, number of tenders)], both axes have the same n_bins bins.

    The darker a cell, the more tenders it holds. The diagonal line is "both values equal". Single tenders are never drawn as
    points: the caller drops the small cells. `ticks` = [(edge number, text)] label both axes at the edges of the bins.
    """
    biggest = max([n for _, _, n in cells] + [1])
    size = 100.0 / n_bins
    squares = "".join(
        f'<i class="gcell" style="left:{x * size:.3f}%;bottom:{y * size:.3f}%;width:{size:.3f}%;height:{size:.3f}%;'
        f'opacity:{0.18 + 0.82 * math.sqrt(n / biggest):.2f}" title="{lt_number(n, 0)}"></i>' for x, y, n in cells)
    xticks = "".join(f'<span style="left:{pos * size:.3f}%">{esc(text)}</span>' for pos, text in ticks)
    yticks = "".join(f'<span style="bottom:{pos * size:.3f}%">{esc(text)}</span>' for pos, text in ticks)
    return (f'<article class="card panel"><div class="panel-head"><h2>{esc(title)}</h2>'
            f'<span class="subtle">{esc(subtitle)}</span></div><p class="sr-only">{esc(summary)}</p>'
            f'<div class="gridplot" aria-hidden="true"><span class="gy-title">{esc(y_title)}</span>'
            f'<div class="gy-ticks">{yticks}</div><div class="gframe"><i class="gdiag"></i>{squares}</div>'
            f'<div class="gx-ticks">{xticks}</div><span class="gx-title">{esc(x_title)}</span></div>'
            f'<p class="plot-note">{esc(note)}</p></article>')


STACK_COLOURS = ["#5745b4", "#269b8c", "#e0a82e", "#c4568a", "#8f8aa6"]   # the last one (grey) is for "other / missing"


def stacked_bars(rows: list[tuple[str, list[tuple[str, float]]]], legend: list[str], title: str, subtitle: str,
                 foot: str) -> str:
    """One horizontal bar per row (for example a year), cut into segments. `rows` = [(row label, [(segment name, percent)])];
    `legend` = the segment names in colour order. A segment that is missing from a row (hidden small count) is simply not drawn.
    The numbers are also written out for screen readers; the segments carry their percentage as text when wide enough."""
    colour = {name: STACK_COLOURS[min(i, len(STACK_COLOURS) - 1)] for i, name in enumerate(legend)}
    body, spoken = [], []
    for label, segments in rows:
        parts = []
        for name, share in segments:
            width = max(min(share, 100.0), 0.0)
            text = f"{lt_number(share, 0)}" if width >= 8 else ""
            parts.append(f'<i class="seg" style="width:{width:.2f}%;background:{colour.get(name, STACK_COLOURS[-1])}" '
                         f'title="{esc(name)}: {lt_number(share, 1)} %">{esc(text)}</i>')
        spoken.append(f"{label}: " + ", ".join(f"{name} {lt_number(share, 1)} %" for name, share in segments))
        body.append(f'<div class="stack-row"><span class="stack-label">{esc(label)}</span><div class="stack-bar">{"".join(parts)}</div></div>')
    keys = "".join(f'<span class="stack-key"><i style="background:{colour[name]}"></i>{esc(name)}</span>' for name in legend)
    return (f'<article class="card panel"><div class="panel-head"><h2>{esc(title)}</h2>'
            f'<span class="subtle">{esc(subtitle)}</span></div><p class="sr-only">{esc(title + ". " + "; ".join(spoken) + ".")}</p>'
            f'<div class="stack" aria-hidden="true">{"".join(body)}</div><div class="stack-keys" aria-hidden="true">{keys}</div>'
            f'<div class="coverage">{esc(foot)}</div></article>')
