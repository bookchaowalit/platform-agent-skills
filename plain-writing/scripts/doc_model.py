#!/usr/bin/env python3
"""Read the Markdown our documents and templates use into blocks.

One model feeds both exporters in export_doc.py, so the DOCX and the PDF of a
document always carry the same headings, lists and tables. Covers YAML
frontmatter (flat keys and lists), ATX headings, paragraphs, nested bullet,
numbered and task lists, pipe tables, block quotes, fenced code (mermaid
kept as a diagram, kpi and chart as number cards and charts, items as a bill), images on their
own line, rules and page breaks (<!-- pagebreak -->). Inline: bold, italic, code, links and line breaks.
Standard library only.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

THAI_CHAR = re.compile(r"[฀-๿]")
LATIN_WORD = re.compile(r"[A-Za-z][A-Za-z'-]*")


@dataclass
class Span:
    text: str
    bold: bool = False
    italic: bool = False
    code: bool = False
    link: str = ""


class Block:
    """Base class of every block the parser returns."""


@dataclass
class Heading(Block):
    level: int
    spans: list[Span]
    anchor: str = ""

    @property
    def text(self) -> str:
        return plain(self.spans)


@dataclass
class Paragraph(Block):
    spans: list[Span]


@dataclass
class ListItem:
    spans: list[Span]
    children: list[ListBlock] = field(default_factory=list)
    checked: bool | None = None


@dataclass
class ListBlock(Block):
    ordered: bool
    items: list[ListItem] = field(default_factory=list)
    start: int = 1


@dataclass
class Table(Block):
    header: list[list[Span]]
    rows: list[list[list[Span]]]
    align: list[str]


@dataclass
class Quote(Block):
    paragraphs: list[list[Span]]


@dataclass
class Code(Block):
    text: str
    lang: str = ""


@dataclass
class Card:
    value: str
    label: str
    change: str = ""
    tone: str = ""  # "good", "bad" or nothing


@dataclass
class Kpi(Block):
    cards: list[Card]


@dataclass
class Chart(Block):
    kind: str
    title: str
    table: Table
    values: list[list[float | None]]
    unit: str = ""
    note: str = ""
    compare: bool = False
    mark_from: str = ""
    mark_text: str = ""

    @property
    def names(self) -> list[str]:
        return [plain(cell) for cell in self.table.header[1:]]

    @property
    def labels(self) -> list[str]:
        return [plain(row[0]) for row in self.table.rows]

    @property
    def cells(self) -> list[list[str]]:
        return [[plain(cell) or "-" for cell in row[1:]] for row in self.table.rows]


@dataclass
class Image(Block):
    src: str
    alt: str


@dataclass
class Rule(Block):
    pass


@dataclass
class PageBreak(Block):
    pass


@dataclass
class Items(Block):
    """What is charged for; doc_business.py works out the amounts."""

    rows: list[tuple[str, str, str]]  # description, quantity, price of one
    settings: dict[str, str]


@dataclass
class Document:
    meta: dict[str, str | list[str]]
    blocks: list[Block]
    title: str

    def meta_str(self, *keys: str) -> str:
        for key in keys:
            value = self.meta.get(key)
            if isinstance(value, list):
                value = ", ".join(v for v in value if v)
            if value:
                return value
        return ""

    def meta_list(self, key: str) -> list[str]:
        value = self.meta.get(key)
        if isinstance(value, list):
            return [v for v in value if v]
        return [v.strip() for v in value.split(",") if v.strip()] if value else []


# --- Frontmatter -------------------------------------------------------------


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        return value[1:-1]
    return re.sub(r"\s+#.*$", "", value)


def _split_commas(value: str) -> list[str]:
    parts, buf, quote = [], [], ""
    for ch in value:
        if quote:
            buf.append(ch)
            quote = "" if ch == quote else quote
        elif ch in "'\"":
            quote = ch
            buf.append(ch)
        elif ch == ",":
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    parts.append("".join(buf))
    return [_unquote(p) for p in parts if p.strip()]


def parse_frontmatter(text: str) -> tuple[dict[str, str | list[str]], str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    end = next(
        (i for i in range(1, len(lines)) if lines[i].strip() in ("---", "...")), 0
    )
    if not end:
        return {}, text
    meta: dict[str, str | list[str]] = {}
    key = ""
    for raw in lines[1:end]:
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        item = re.match(r"\s*-\s+(.*)", raw)
        if item and key and isinstance(meta.get(key), list):
            values = meta[key]
            assert isinstance(values, list)
            values.append(_unquote(item.group(1)))
            continue
        pair = re.match(r"([A-Za-z_][\w-]*)\s*:\s*(.*)", raw)
        if not pair:
            continue
        key, value = pair.group(1).lower(), pair.group(2).strip()
        if value.startswith("[") and value.endswith("]"):
            meta[key] = _split_commas(value[1:-1])
        elif value == "":
            meta[key] = []
        elif value in ("|", ">", "|-", ">-"):
            meta[key] = ""
        else:
            meta[key] = _unquote(value)
    return meta, "\n".join(lines[end + 1 :])


# --- Inline --------------------------------------------------------------------

# Tags left out of the page. Anything else, such as <XL>, is the writer's own words.
HTML_TAGS = "|".join(
    [
        "a",
        "abbr",
        "acronym",
        "address",
        "area",
        "article",
        "aside",
        "audio",
        "b",
        "base",
        "bdi",
        "bdo",
        "big",
        "blockquote",
        "body",
        "button",
        "canvas",
        "caption",
        "center",
        "cite",
        "code",
        "col",
        "colgroup",
        "data",
        "datalist",
        "dd",
        "del",
        "details",
        "dfn",
        "dialog",
        "div",
        "dl",
        "dt",
        "em",
        "embed",
        "fieldset",
        "figcaption",
        "figure",
        "font",
        "footer",
        "form",
        "h[1-6]",
        "head",
        "header",
        "hgroup",
        "hr",
        "html",
        "i",
        "iframe",
        "img",
        "input",
        "ins",
        "kbd",
        "label",
        "legend",
        "li",
        "link",
        "main",
        "map",
        "mark",
        "math",
        "menu",
        "meta",
        "meter",
        "nav",
        "noscript",
        "object",
        "ol",
        "optgroup",
        "option",
        "output",
        "p",
        "param",
        "picture",
        "pre",
        "progress",
        "q",
        "rp",
        "rt",
        "ruby",
        "s",
        "samp",
        "script",
        "search",
        "section",
        "select",
        "slot",
        "small",
        "source",
        "span",
        "strike",
        "strong",
        "style",
        "sub",
        "summary",
        "sup",
        "svg",
        "table",
        "tbody",
        "td",
        "template",
        "textarea",
        "tfoot",
        "th",
        "thead",
        "time",
        "title",
        "tr",
        "track",
        "tt",
        "u",
        "ul",
        "var",
        "video",
        "wbr",
    ]
)
INLINE = re.compile(
    r"(?P<code>(?<!`)`+(?!`))(?P<codetext>.+?)(?<!`)(?P=code)(?!`)"
    r"|!\[(?P<imgalt>[^\]]*)\]\([^)]*\)"
    r"|\[(?P<ltext>[^\]]+)\]\((?P<lurl><[^>]*>|[^)\s]+)(?:\s+\"[^\"]*\")?\)"
    r"|<(?P<auto>(?:https?://|mailto:)[^>\s]+|[^@<>\s]+@[^@<>\s]+)>"
    r"|(?P<b>\*\*|__)(?P<btext>\S(?:.*?\S)?)(?P=b)"
    r"|\*(?P<itext>[^*\s](?:[^*]*?[^*\s])?)\*"
    r"|(?<![A-Za-z0-9_])_(?P<utext>[^_\s](?:[^_]*?[^_\s])?)_(?![A-Za-z0-9_])"
    r"|~~(?P<strike>.+?)~~"
    r"|(?P<br><(?i:br)(?:\s[^>]*)?/?>)"
    r"|\\(?P<esc>[\\`*_{}\[\]()#+\-.!|~<>])"
    rf"|(?P<html></?(?i:{HTML_TAGS})(?=[\s/>])[^>]*>)"
)


def parse_inline(
    text: str, bold: bool = False, italic: bool = False, link: str = ""
) -> list[Span]:
    spans: list[Span] = []
    pos = 0

    def add(value: str, **style: object) -> None:
        if value:
            spans.append(
                Span(
                    value,
                    bool(style.get("bold", bold)),
                    bool(style.get("italic", italic)),
                    bool(style.get("code", False)),
                    str(style.get("link", link)),
                )
            )

    for m in INLINE.finditer(text):
        add(text[pos : m.start()])
        pos = m.end()
        if m.group("code") is not None:
            value = m.group("codetext")
            if value.startswith(" ") and value.endswith(" ") and value.strip():
                value = value[1:-1]
            add(value, code=True)
        elif m.group("imgalt") is not None:
            add(m.group("imgalt"))
        elif m.group("ltext") is not None:
            url = m.group("lurl").strip("<>")
            spans.extend(parse_inline(m.group("ltext"), bold, italic, url))
        elif m.group("auto") is not None:
            auto = m.group("auto")
            bare = ":" not in auto  # an address like name@example.com
            add(auto, link=f"mailto:{auto}" if bare else auto)
        elif m.group("btext") is not None:
            spans.extend(parse_inline(m.group("btext"), True, italic, link))
        elif m.group("itext") is not None or m.group("utext") is not None:
            inner = m.group("itext") or m.group("utext")
            spans.extend(parse_inline(inner, bold, True, link))
        elif m.group("strike") is not None:
            spans.extend(parse_inline(m.group("strike"), bold, italic, link))
        elif m.group("br") is not None:
            add("\n")
        elif m.group("esc") is not None:
            add(m.group("esc"))
    add(text[pos:])
    merged: list[Span] = []
    for span in spans:
        last = merged[-1] if merged else None
        if last and (last.bold, last.italic, last.code, last.link) == (
            span.bold,
            span.italic,
            span.code,
            span.link,
        ):
            last.text += span.text
        else:
            merged.append(span)
    return merged


def plain(spans: list[Span]) -> str:
    return "".join(span.text for span in spans)


# --- Blocks --------------------------------------------------------------------

FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})\s*([\w+-]*)")
HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
LIST_ITEM = re.compile(r"^(\s*)([-*+]|\d{1,9}[.)])\s+(.*)$")
TABLE_SEP = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
RULE = re.compile(r"^\s{0,3}([-*_])(\s*\1){2,}\s*$")
IMAGE_LINE = re.compile(
    r"^\s*!\[(?P<alt>[^\]]*)\]\(\s*<?(?P<src>[^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)\s*$"
)
BREAK = "\u2063pagebreak\u2063"  # survives str.strip(), unlike \f


def _is_block_start(line: str, next_line: str = "") -> bool:
    return bool(
        not line.strip()
        or FENCE.match(line)
        or HEADING.match(line)
        or RULE.match(line)
        or line.lstrip().startswith(">")
        or LIST_ITEM.match(line)
        or line.strip() == BREAK
        or _table_start(line, next_line)
    )


def _table_start(line: str, next_line: str) -> bool:
    return "|" in line and "|" in next_line and bool(TABLE_SEP.match(next_line))


def _join(lines: list[str]) -> str:
    out = ""
    for i, line in enumerate(lines):
        stripped = line.strip()
        hard = line.endswith("  ") or stripped.endswith("\\")
        if stripped.endswith("\\"):
            stripped = stripped[:-1].rstrip()
        out += stripped
        if i < len(lines) - 1:
            out += "<br>" if hard else " "
    return out


def split_row(line: str, table: bool = True) -> list[str]:
    s = line.strip()
    s = s.removeprefix("|")
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    cells: list[str] = []
    buf: list[str] = []
    fence = ""  # the backticks that opened a code span
    i = 0
    while i < len(s):
        ch = s[i]
        if s.startswith("\\\\", i) and not table and not fence:
            buf.append("\\\\")  # a written backslash, so the next bar is a bar
            i += 2
            continue
        # In a table \| is a bar even inside code; a bill keeps its code as written.
        if s.startswith("\\|", i) and (table or not fence):
            buf.append("|")
            i += 2
            continue
        if s.startswith("\\`", i) and not fence:
            buf.append("\\`")
            i += 2
            continue
        if ch == "`":
            ticks = s[i : len(s) - len(s[i:].lstrip("`"))]
            closed = re.search(rf"(?<!`){ticks}(?!`)", s[i + len(ticks) :])
            if fence == ticks:
                fence = ""
            elif not fence and closed:  # a lone backtick opens nothing
                fence = ticks
            buf.append(ticks)
            i += len(ticks)
            continue
        if ch == "|" and not fence:
            cells.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
        i += 1
    cells.append("".join(buf).strip())
    return cells


def _list_block(marker: str) -> ListBlock:
    number = re.match(r"\d+", marker)
    return ListBlock(bool(number), [], int(number.group()) if number else 1)


def _item(text: str) -> ListItem:
    task = re.match(r"\[([ xX])\]\s+(.*)", text)
    if task:
        return ListItem(parse_inline(task.group(2)), [], task.group(1) != " ")
    return ListItem(parse_inline(text))


def _parse_list(lines: list[str], i: int) -> tuple[ListBlock, int]:
    raw: list[tuple[int, str, str]] = []  # (indent, marker, text)
    n = len(lines)
    while i < n:
        line = lines[i]
        m = LIST_ITEM.match(line)
        if m and not RULE.match(line):
            raw.append((len(m.group(1).expandtabs(4)), m.group(2), m.group(3).strip()))
            i += 1
            continue
        if not line.strip():
            j = i + 1
            while j < n and not lines[j].strip():
                j += 1
            if j < n and (
                LIST_ITEM.match(lines[j]) or lines[j].startswith(("  ", "\t"))
            ):
                i = j
                continue
            break
        nxt = lines[i + 1] if i + 1 < n else ""
        if raw and (line.startswith((" ", "\t")) or not _is_block_start(line, nxt)):
            indent, marker, text = raw[-1]
            raw[-1] = (indent, marker, f"{text} {line.strip()}")
            i += 1
            continue
        break
    root = _list_block(raw[0][1])
    stack: list[tuple[int, ListBlock]] = [(raw[0][0], root)]
    for indent, marker, text in raw:
        while len(stack) > 1 and indent < stack[-1][0]:
            stack.pop()
        level_indent, block = stack[-1]
        if indent > level_indent and block.items:
            child = _list_block(marker)
            block.items[-1].children.append(child)
            stack.append((indent, child))
            block = child
        block.items.append(_item(text))
    return root, i


def _parse_table(lines: list[str], i: int) -> tuple[Table, int]:
    header = split_row(lines[i])
    align = []
    for cell in split_row(lines[i + 1]):
        cell = cell.strip()
        if cell.startswith(":") and cell.endswith(":"):
            align.append("center")
        elif cell.endswith(":"):
            align.append("right")
        else:
            align.append("left")
    width = len(header)
    align = (align + ["left"] * width)[:width]
    rows: list[list[list[Span]]] = []
    i += 2
    while i < len(lines) and lines[i].strip() and "|" in lines[i]:
        cells = (split_row(lines[i]) + [""] * width)[:width]
        rows.append([parse_inline(c) for c in cells])
        i += 1
    return Table([parse_inline(c) for c in header], rows, align), i


CHART_KINDS = ("bar", "column", "line")
CHART_KEYS = ("type", "title", "unit", "note", "compare", "mark")
ITEM_KEYS = ("currency", "discount", "vat", "withholding", "paid")
NO_VALUE = ("", "-", "\u2013", "\u2014")


def parse_kpi(text: str) -> Kpi:
    """One card a line: value | label | change | good or bad (the last two optional)."""
    cards = []
    for line in text.splitlines():
        if not line.strip():
            continue
        cells = split_row(line)
        if not 2 <= len(cells) <= 4 or not cells[0] or not cells[1]:
            raise ValueError(f"kpi line needs 'value | label | change', got {line!r}")
        cells += [""] * (4 - len(cells))
        if cells[3] not in ("", "good", "bad"):
            raise ValueError(f"kpi tone must be good or bad, got {cells[3]!r}")
        cards.append(Card(*cells))
    if not 1 <= len(cards) <= 8:
        raise ValueError(f"a kpi block takes 1 to 8 cards, got {len(cards)}")
    return Kpi(cards)


def parse_items(text: str) -> Items:
    """Settings (vat: 7), then one line each: description | quantity | unit price."""
    settings: dict[str, str] = {}
    rows = []
    for line in text.splitlines():
        if not line.strip():
            continue
        pair = re.fullmatch(r"\s*([a-z_]+)\s*:\s*([^|]+?)\s*", line)
        if pair:
            key = pair.group(1)
            if key not in ITEM_KEYS or key in settings:
                raise ValueError(f"items setting {key!r} is unknown or given twice")
            settings[key] = pair.group(2)
            continue
        words = re.sub(r"(?<!`)(`+)(?!`).+?(?<!`)\1(?!`)|\\.", "x", line)
        tag = re.search(rf"</?(?i:{HTML_TAGS})(?=[\s/>])[^>]*>", words)
        if tag:  # it would be left out of the bill without a word
            raise ValueError(f"items: write \\< for a real <, got {tag.group(0)!r}")
        if re.search(r"~~.+?~~", words):
            raise ValueError(f"items: take out the struck-out words, got {line!r}")
        cells = split_row(line, table=False)
        # Only the words may carry marks: a struck-out price is not a price.
        cells[0] = plain(parse_inline(cells[0]))
        if len(cells) != 3 or not all(cells):
            raise ValueError(
                f"items line needs 'description | quantity | unit price', got {line!r}"
            )
        rows.append((cells[0], cells[1], cells[2]))
    if not rows:
        raise ValueError("items block has no lines")
    return Items(rows, settings)


def _chart_number(cell: str, title: str) -> float | None:
    raw = cell.strip()
    if raw in NO_VALUE:
        return None
    if not re.fullmatch(r"-?(\d+|\d{1,3}(,\d{3})+)(\.\d+)?\s*%?", raw):
        raise ValueError(f"chart {title!r}: {cell!r} is not a number")
    return float(raw.rstrip("% ").replace(",", ""))


def parse_chart(text: str) -> Chart:
    """Settings as 'key: value' lines, then a pipe table: names first, numbers after."""
    options: dict[str, str] = {}
    lines = [line for line in text.splitlines() if line.strip()]
    while lines and not (len(lines) > 1 and _table_start(lines[0], lines[1])):
        key, colon, value = lines.pop(0).partition(":")
        key = key.strip().lower()
        if not colon or key not in CHART_KEYS:
            raise ValueError(
                f"chart setting must be one of {', '.join(CHART_KEYS)}, got {key!r}"
            )
        options[key] = value.strip()
    kind, title = options.get("type", ""), options.get("title", "")
    if kind not in CHART_KINDS:
        raise ValueError(
            f"chart type must be one of {', '.join(CHART_KINDS)}, got {kind!r}"
        )
    if not title:
        raise ValueError("a chart needs a title")
    if len(lines) < 3 or not _table_start(lines[0], lines[1]):
        raise ValueError(f"chart {title!r} needs a table with a header and rows")
    width = len(split_row(lines[0]))
    if any(len(split_row(line)) != width for line in lines[2:]):
        raise ValueError(f"chart {title!r}: every row needs {width} cells")
    table, _ = _parse_table(lines, 0)
    table.align = ["left"] + ["right"] * (width - 1)
    values = [[_chart_number(plain(c), title) for c in row[1:]] for row in table.rows]
    chart = Chart(
        kind, title, table, values, options.get("unit", ""), options.get("note", "")
    )
    series = len(chart.names)
    if not 1 <= series <= 3:
        raise ValueError(f"chart {title!r} takes 1 to 3 number columns, got {series}")
    if any(all(row[s] is None for row in values) for s in range(series)):
        raise ValueError(f"chart {title!r}: a number column is empty")
    if kind == "line" and len(values) < 2:
        raise ValueError(f"chart {title!r}: a line needs at least two rows")
    if kind != "line" and any(v is not None and v < 0 for row in values for v in row):
        raise ValueError(
            f"chart {title!r}: only a line chart can show negative numbers"
        )
    chart.compare = options.get("compare", "").lower() in ("true", "yes", "1")
    if chart.compare and series != 2:
        raise ValueError(f"chart {title!r}: compare needs exactly two number columns")
    if options.get("mark"):
        start, bar, words = options["mark"].partition("|")
        chart.mark_from, chart.mark_text = start.strip(), words.strip()
        if kind != "line" or not bar or not chart.mark_text:
            raise ValueError(
                f"chart {title!r}: mark is 'first name | words', on a line chart"
            )
        if chart.mark_from not in chart.labels:
            raise ValueError(
                f"chart {title!r}: mark {chart.mark_from!r} is not a row name"
            )
    return chart


def parse_blocks(body: str) -> list[Block]:
    body = re.sub(
        r"<!--\s*page-?break\s*-->|^\s*\\(?:newpage|pagebreak)\s*$",
        "\n" + BREAK + "\n",
        body,
        flags=re.IGNORECASE | re.MULTILINE,
    )
    body = re.sub(  # a remark goes, `<!-- x -->` stays
        r"(?<!`)(?P<t>`+)(?!`)[^\n]+?(?<!`)(?P=t)(?!`)|<!--.*?-->",
        lambda m: m.group() if m.group("t") else "",
        body,
        flags=re.DOTALL,
    )
    lines = body.splitlines()
    blocks: list[Block] = []
    i, n = 0, len(lines)
    while i < n:
        line = lines[i]
        nxt = lines[i + 1] if i + 1 < n else ""
        fence = FENCE.match(line)
        heading = HEADING.match(line)
        if not line.strip():
            i += 1
        elif fence:
            mark, lang = fence.group(1), fence.group(2).lower()
            code: list[str] = []
            i += 1
            closing = re.compile(rf"\s*{mark}[{mark[0]}]*\s*")
            while i < n and not closing.fullmatch(lines[i]):
                code.append(lines[i])
                i += 1
            text = "\n".join(code)
            if lang == "kpi":
                blocks.append(parse_kpi(text))
            elif lang == "chart":
                blocks.append(parse_chart(text))
            elif lang == "items":
                blocks.append(parse_items(text))
            else:
                blocks.append(Code(text, lang))
            i += 1
        elif line.strip() == BREAK:
            blocks.append(PageBreak())
            i += 1
        elif heading:
            blocks.append(
                Heading(len(heading.group(1)), parse_inline(heading.group(2)))
            )
            i += 1
        elif RULE.match(line):
            blocks.append(Rule())
            i += 1
        elif _table_start(line, nxt):
            table, i = _parse_table(lines, i)
            blocks.append(table)
        elif line.lstrip().startswith(">"):
            quoted: list[str] = []
            while i < n and lines[i].strip():
                if not lines[i].lstrip().startswith(">") and _is_block_start(lines[i]):
                    break
                quoted.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            paragraphs: list[list[Span]] = []
            chunk: list[str] = []
            for q in [*quoted, ""]:
                if q.strip():
                    chunk.append(re.sub(r"^\[!(\w+)\]\s*$", r"**\1**", q.strip()))
                elif chunk:
                    paragraphs.append(parse_inline(_join(chunk)))
                    chunk = []
            blocks.append(Quote(paragraphs))
        elif LIST_ITEM.match(line):
            list_block, i = _parse_list(lines, i)
            blocks.append(list_block)
        elif IMAGE_LINE.match(line):
            m = IMAGE_LINE.match(line)
            assert m is not None
            blocks.append(Image(m.group("src"), m.group("alt")))
            i += 1
        else:
            para = [line]
            i += 1
            while i < n and not _is_block_start(
                lines[i], lines[i + 1] if i + 1 < n else ""
            ):
                para.append(lines[i])
                i += 1
            blocks.append(Paragraph(parse_inline(_join(para))))
    seen: dict[str, int] = {}
    for block in blocks:
        if isinstance(block, Heading):
            slug = re.sub(r"[^\w฀-๿ -]", "", block.text.lower()).strip()
            slug = re.sub(r"\s+", "-", slug) or "section"
            count = seen.get(slug, 0)
            seen[slug] = count + 1
            block.anchor = f"{slug}-{count}" if count else slug
    return blocks


def parse_document(text: str) -> Document:
    meta, body = parse_frontmatter(text.replace("\r\n", "\n"))
    blocks = parse_blocks(body)
    h1 = [b for b in blocks if isinstance(b, Heading) and b.level == 1]
    title = ""
    raw_title = meta.get("title")
    if isinstance(raw_title, str):
        title = raw_title
    if not title and h1:
        title = h1[0].text
    return Document(meta, blocks, title)


def block_text(blocks: list[Block]) -> str:
    out: list[str] = []

    def walk_list(block: ListBlock) -> None:
        for item in block.items:
            out.append(plain(item.spans))
            for child in item.children:
                walk_list(child)

    for block in blocks:
        if isinstance(block, (Heading, Paragraph)):
            out.append(plain(block.spans))
        elif isinstance(block, ListBlock):
            walk_list(block)
        elif isinstance(block, Table):
            out.extend(plain(c) for c in block.header)
            out.extend(plain(c) for row in block.rows for c in row)
        elif isinstance(block, Quote):
            out.extend(plain(p) for p in block.paragraphs)
        elif isinstance(block, Kpi):
            out.extend(f"{c.value} {c.label} {c.change}" for c in block.cards)
        elif isinstance(block, Chart):
            out.extend([block.title, block.note, *block.labels, *block.names])
        elif isinstance(block, Items):
            out.extend(cell for row in block.rows for cell in row)
            out.extend(block.settings.values())
    return "\n".join(out)


def language(text: str) -> str:
    """Return "th" when Thai carries a real share of the text, else "en"."""
    thai = len(THAI_CHAR.findall(text))
    latin = len(LATIN_WORD.findall(text))
    return "th" if thai >= 200 or thai / 4 > latin / 2 else "en"
