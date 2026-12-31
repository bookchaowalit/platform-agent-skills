#!/usr/bin/env python3
"""Draw the number cards and charts of a document as HTML/SVG.

doc_model.py parses the ```kpi and ```chart blocks; this module draws them for
the PDF, and turns them into plain tables for the DOCX, so both files carry the
same numbers. Every bar shows its value, and a line chart shows its highest,
lowest and last value, so nothing depends on colour alone. Standard library only.
"""

from __future__ import annotations

import html
import math
import unicodedata

from doc_model import Block, Chart, Kpi, Paragraph, Span, Table, plain

INK, MUTED, GRID = "#1f1f1d", "#5d5c58", "#d9dce2"
PAST = "#a3adaa"  # the earlier period in a before/after chart
# First three slots of a palette checked for colour-blind readers in any pairing.
SERIES = ("#257de0", "#f47230", "#00b894")
WIDTH = 680.0
LABEL_GUTTER_MAX = 230.0
BAR = 14.0
NARROW = 0.88  # Sarabun against the wide estimate; refuse only what cannot fit


def text_width(text: str, size: float) -> float:
    """Estimate the printed width; Thai marks above and below take no room.

    On the wide side, so a wider fallback font still fits.
    """
    width = 0.0
    for ch in unicodedata.normalize("NFC", text):
        if unicodedata.category(ch) in ("Mn", "Me", "Cf"):
            continue
        # Chinese, Japanese and Korean letters fill a full square
        full = unicodedata.east_asian_width(ch) in ("W", "F")
        width += 1.15 if full else 0.66
    return width * size


def series_colors(chart: Chart, brand: str) -> list[str]:
    count = len(chart.names)
    if count == 1:
        return [brand]
    if chart.compare:
        return [PAST, brand]
    return list(SERIES[:count])


def number(value: float) -> str:
    return f"{value:,.10g}"


def ticks(low: float, high: float) -> list[float]:
    """Round axis steps that always include zero."""
    low, high = min(0.0, low), max(0.0, high)
    if low == high:  # every value is zero
        high = 1.0
    span = high - low
    raw = span / 4
    base = 10.0 ** math.floor(math.log10(raw))
    step = next(base * m for m in (1, 2, 2.5, 5, 10) if base * m >= raw * 0.999)
    first, last = math.floor(low / step), math.ceil(high / step)
    return [round(i * step, 10) for i in range(first, last + 1)]


def _text(
    x: float,
    y: float,
    value: str,
    size: float = 12,
    fill: str = INK,
    anchor: str = "start",
    bold: bool = False,
) -> str:
    weight = ' font-weight="700"' if bold else ""
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size:g}" fill="{fill}" '
        f'text-anchor="{anchor}"{weight}>{html.escape(value)}</text>'
    )


def _hline(x1: float, x2: float, y: float, color: str = GRID) -> str:
    return f'<line x1="{x1:.1f}" x2="{x2:.1f}" y1="{y:.1f}" y2="{y:.1f}" stroke="{color}"/>'


def _axis_line(x: float, y1: float, y2: float) -> str:
    return f'<line x1="{x + 0.5:.1f}" x2="{x + 0.5:.1f}" y1="{y1:.1f}" y2="{y2:.1f}" stroke="{PAST}"/>'


def _svg(height: float, parts: list[str], label: str) -> str:
    return (
        f'<svg class="chart-svg" viewBox="0 0 {WIDTH:g} {height:g}" role="img" '
        f'aria-label="{html.escape(label, quote=True)}">{"".join(parts)}</svg>'
    )


def _bars(chart: Chart, colors: list[str], label: str) -> str:
    top = max((v for row in chart.values for v in row if v is not None), default=0.0)
    longest = max(text_width(name, 13) for name in chart.labels)
    above = longest > LABEL_GUTTER_MAX  # long names go on their own line
    left = 0.0 if above else longest + 14
    value_room = max(text_width(c, 12) for row in chart.cells for c in row) + 12
    scale = (WIDTH - left - value_room) / (top or 1.0)
    count = len(chart.names)
    group = count * BAR + (count - 1) * 2
    row_height = group + 14 + (20 if above else 0)
    parts = []
    for i, name in enumerate(chart.labels):
        y = 4 + i * row_height
        if above:
            parts.append(_text(0, y + 13, name, 13))
            y += 20
        else:
            parts.append(_text(left - 10, y + group / 2 + 4.5, name, 13, INK, "end"))
        for s, value in enumerate(chart.values[i]):
            by = y + s * (BAR + 2)
            width = (value or 0.0) * scale
            if width > 0:
                r = min(4.0, width)
                parts.append(
                    f'<path d="M{left:.1f},{by:.1f}h{width - r:.1f}q{r:g},0 {r:g},{r:g}'
                    f'v{BAR - 2 * r:g}q0,{r:g} -{r:g},{r:g}h-{width - r:.1f}z" fill="{colors[s]}"/>'
                )
            last = s == count - 1
            parts.append(
                _text(left + width + 7, by + 11.5, chart.cells[i][s], 12, bold=last)
            )
        if above:  # the axis stops at each name instead of crossing it
            parts.append(_axis_line(left, y - 2, y + group + 2))
    height = 4 + len(chart.labels) * row_height
    if not above:
        parts.append(_axis_line(left, 0, height - 10))
    return _svg(height, parts, label)


def _axis(
    chart: Chart, top: float, bottom: float
) -> tuple[list[str], float, float, float]:
    """Grid lines and tick labels; returns them with the left edge, low and high."""
    numbers = [v for row in chart.values for v in row if v is not None]
    marks = ticks(min(numbers), max(numbers))
    low, high = marks[0], marks[-1]
    left = max(text_width(number(v), 11) for v in marks) + 10
    parts = []
    for v in marks:
        y = top + (bottom - top) * (high - v) / (high - low)
        parts.append(_hline(left, WIDTH - 14, y, PAST if v == 0 else GRID))
        parts.append(_text(left - 7, y + 4, number(v), 11, MUTED, "end"))
    return parts, left, low, high


def _columns(chart: Chart, colors: list[str], label: str) -> str:
    height, top, bottom = 250.0, 20.0, 220.0
    parts, left, low, high = _axis(chart, top, bottom)
    slot = (WIDTH - 14 - left) / len(chart.labels)
    count = len(chart.names)
    bar = min(24.0, (slot * 0.8 - 2 * (count - 1)) / count)
    widest = max(text_width(c, 11.5) for row in chart.cells for c in row)
    pitch = max(bar + 2, widest + 3) if count > 1 else bar
    group = (count - 1) * pitch + bar
    names = max(text_width(n, 11.5) for n in chart.labels)
    if bar < 4 or group - bar + widest * NARROW > slot - 4 or names * NARROW > slot - 4:
        raise ValueError(
            f"chart {chart.title!r}: the names or values do not fit side by side; use type: bar"
        )
    for i, name in enumerate(chart.labels):
        middle = left + slot * (i + 0.5)
        parts.append(_text(middle, height - 11, name, 11.5, MUTED, "middle"))
        for s, value in enumerate(chart.values[i]):
            x = middle - group / 2 + s * pitch
            tall = (bottom - top) * (value or 0.0) / (high - low)
            if tall > 0:
                r = min(4.0, tall, bar / 2)
                parts.append(
                    f'<path d="M{x:.1f},{bottom:g}v-{tall - r:.1f}q0,-{r:g} {r:g},-{r:g}'
                    f'h{bar - 2 * r:.1f}q{r:g},0 {r:g},{r:g}v{tall - r:.1f}z" fill="{colors[s]}"/>'
                )
            parts.append(
                _text(
                    x + bar / 2,
                    bottom - tall - 6,
                    chart.cells[i][s],
                    11.5,
                    INK,
                    "middle",
                    True,
                )
            )
    return _svg(height, parts, label)


def _shown_ticks(chart: Chart, room: float) -> list[int]:
    """Which x labels to print: evenly spaced, always the first and the last."""
    count = len(chart.labels)
    # The first and last labels stand inside the chart, so they need half a label more.
    widest = max(text_width(n, 11) for n in chart.labels) * 1.5 + 12
    fit = max(2, int(room // widest) + 1)
    step = max(1, math.ceil((count - 1) / max(1, fit - 1)))
    shown = list(range(0, count, step))
    if shown[-1] != count - 1:
        # the last label replaces a neighbour that would touch it
        if (count - 1 - shown[-1]) * room / max(1, count - 1) < widest and len(
            shown
        ) > 1:
            shown.pop()
        shown.append(count - 1)
    return shown


def _lines(chart: Chart, colors: list[str], label: str) -> str:
    height, top, bottom = 262.0, 38.0, 230.0
    grid, left, low, high = _axis(chart, top, bottom)
    right = WIDTH - 14
    count = len(chart.labels)

    def px(i: int) -> float:
        return left + (right - left) * i / (count - 1)

    def py(v: float) -> float:
        return top + (bottom - top) * (high - v) / (high - low)

    parts: list[str] = []
    if chart.mark_from:
        x = px(chart.labels.index(chart.mark_from))
        wash = max(right - x, 2.0)
        parts.append(
            f'<rect x="{x:.1f}" y="{top:g}" width="{wash:.1f}" height="{bottom - top:g}" fill="#eef1f0"/>'
        )
        fits = x + text_width(chart.mark_text, 11.5) <= right
        parts.append(
            _text(
                x if fits else right,
                18,
                chart.mark_text,
                11.5,
                MUTED,
                "start" if fits else "end",
            )
        )
    parts.extend(grid)
    for s, color in enumerate(colors):
        points = [(i, row[s]) for i, row in enumerate(chart.values)]
        path, pen_down = "", False
        for i, v in points:  # an empty cell leaves a gap, never a guessed value
            if v is None:
                pen_down = False
                continue
            path += f"{'L' if pen_down else 'M'}{px(i):.1f},{py(v):.1f}"
            pen_down = True
        parts.append(
            f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2" '
            'stroke-linejoin="round" stroke-linecap="round"/>'
        )
        known = [(i, v) for i, v in points if v is not None]
        for k, (i, v) in enumerate(known):
            before = points[i - 1][1] if i else None
            after = points[i + 1][1] if i + 1 < count else None
            lone = before is None and after is None
            if lone and k != len(known) - 1:
                parts.append(
                    f'<circle cx="{px(i):.1f}" cy="{py(v):.1f}" r="3" fill="{color}"/>'
                )
        last = known[-1]
        chosen = {last[0]: last[1]}
        if len(colors) == 1:
            for i, v in (
                max(known, key=lambda p: p[1]),
                min(known, key=lambda p: p[1]),
            ):
                if all(abs(px(i) - px(j)) > 40 for j in chosen):
                    chosen[i] = v
        lowest = min(v for _, v in known)
        for i, v in chosen.items():
            parts.append(
                f'<circle cx="{px(i):.1f}" cy="{py(v):.1f}" r="4.5" fill="{color}" stroke="#fff" stroke-width="2"/>'
            )
            if len(colors) > 1:
                continue  # the legend carries the last values, so end labels cannot collide
            below = v == lowest and len(known) > 1 and py(v) + 19 < bottom
            anchor = "end" if i == count - 1 else "start" if i == 0 else "middle"
            parts.append(
                _text(
                    px(i),
                    py(v) + (19 if below else -9),
                    chart.cells[i][s],
                    12.5,
                    INK,
                    anchor,
                    True,
                )
            )
    for i in _shown_ticks(chart, right - left):
        anchor = "start" if i == 0 else "end" if i == count - 1 else "middle"
        parts.append(_text(px(i), height - 10, chart.labels[i], 11, MUTED, anchor))
    return _svg(height, parts, label)


def _legend(chart: Chart, colors: list[str], latest: str) -> str:
    if len(chart.names) < 2:
        return ""
    items = []
    for s, (name, color) in enumerate(zip(chart.names, colors, strict=True)):
        extra = ""
        if chart.kind == "line":
            cell = next(
                row[s]
                for row, values in zip(
                    reversed(chart.cells), reversed(chart.values), strict=True
                )
                if values[s] is not None
            )
            extra = f" <b>{html.escape(latest)} {html.escape(cell)}</b>"
        items.append(
            f'<span><i style="background:{color}"></i>{html.escape(name)}{extra}</span>'
        )
    return f'<div class="legend">{"".join(items)}</div>'


def chart_html(chart: Chart, brand: str, labels: dict[str, str]) -> str:
    colors = series_colors(chart, brand)
    summary = "; ".join(
        f"{name}: {', '.join(cells)}"
        for name, cells in zip(chart.labels, chart.cells, strict=True)
    )
    draw = {"bar": _bars, "column": _columns, "line": _lines}[chart.kind]
    unit = f" ({html.escape(chart.unit)})" if chart.unit else ""
    note = f"<figcaption>{html.escape(chart.note)}</figcaption>" if chart.note else ""
    return (
        f'<figure class="chart"><div class="chart-title">{html.escape(chart.title)}{unit}</div>'
        f"{_legend(chart, colors, labels['latest'])}"
        f"{draw(chart, colors, f'{chart.title}. {summary}')}{note}</figure>"
    )


def kpi_html(block: Kpi) -> str:
    count = len(block.cards)
    columns = count if count <= 4 else 3 if count <= 6 else 4
    cards = []
    for i, card in enumerate(block.cards):
        first = " first" if i % columns == 0 else ""
        tone = f" {card.tone}" if card.tone else ""
        change = (
            f'<div class="kpi-change{tone}">{html.escape(card.change)}</div>'
            if card.change
            else ""
        )
        cards.append(
            f'<div class="kpi{first}"><div class="kpi-value">{html.escape(card.value)}</div>'
            f'<div class="kpi-label">{html.escape(card.label)}</div>{change}</div>'
        )
    return (
        f'<div class="kpis" style="grid-template-columns:repeat({columns},minmax(0,1fr))">'
        f"{''.join(cards)}</div>"
    )


def as_blocks(block: Kpi | Chart, labels: dict[str, str]) -> list[Block]:
    """The same numbers as an ordinary table, for the DOCX."""
    if isinstance(block, Kpi):
        changed = any(card.change for card in block.cards)
        header = [labels["item"], labels["value"]]
        rows = [[card.label, card.value] for card in block.cards]
        if changed:
            header.append(labels["change"])
            for row, card in zip(rows, block.cards, strict=True):
                row.append(card.change)
        return [
            Table(
                [[Span(h)] for h in header],
                [[[Span(c)] for c in row] for row in rows],
                ["left", "right", "left"][: len(header)],
            )
        ]
    unit = f" ({block.unit})" if block.unit else ""
    out: list[Block] = [Paragraph([Span(block.title + unit, bold=True)]), block.table]
    if block.mark_from:
        out.append(Paragraph([Span(f"{block.mark_from}: {block.mark_text}")]))
    if block.note:
        out.append(Paragraph([Span(block.note, italic=True)]))
    return out


def words(block: Kpi | Chart) -> str:
    """Every word the reader sees, for the leftover-placeholder check."""
    if isinstance(block, Kpi):
        return "\n".join(f"{c.value} {c.label} {c.change}" for c in block.cards)
    cells = [plain(c) for c in block.table.header]
    cells += [plain(c) for row in block.table.rows for c in row]
    return "\n".join([block.title, block.unit, block.note, block.mark_text, *cells])


CSS = f"""
.kpis{{display:grid;margin:12px 0 16px;border-top:3px solid var(--brand);border-bottom:1px solid var(--line);break-inside:avoid;row-gap:4px}}
.kpi{{padding:10px 12px;border-left:1px solid var(--line);overflow-wrap:break-word;min-width:0}}
.kpi.first{{border-left:none}}
.kpi-value{{font-size:19pt;font-weight:700;line-height:1.25;color:var(--ink)}}
.kpi-label{{font-size:9.5pt;line-height:1.4}}
.kpi-change{{font-size:9pt;line-height:1.4;color:var(--muted);margin-top:2px}}
.kpi-change.good{{color:#1a7f37}} .kpi-change.bad{{color:#b42318}}
.chart{{text-align:left}} .chart-title{{font-weight:700;margin-bottom:6px;break-after:avoid}}
.chart-svg{{display:block;width:100%;max-width:170mm;height:auto;margin:0 auto}}
.legend{{font-size:9pt;color:{MUTED};margin-bottom:6px}} .legend span{{margin-right:18px}}
.legend i{{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:6px}} .legend b{{color:{INK}}}
"""
