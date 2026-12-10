#!/usr/bin/env python3
"""Read the Markdown our documents and templates use into blocks.

One model feeds both exporters in export_doc.py, so the DOCX and the PDF of a
document always carry the same headings, lists and tables. Covers YAML
frontmatter (flat keys and lists), ATX headings, paragraphs, nested bullet,
numbered and task lists, pipe tables, block quotes, fenced code (mermaid
kept as a diagram), images on their own line, rules and page breaks
(<!-- pagebreak -->). Inline: bold, italic, code, links and line breaks.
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

INLINE = re.compile(
    r"(?P<code>`+)(?P<codetext>.+?)(?P=code)"
    r"|!\[(?P<imgalt>[^\]]*)\]\([^)]*\)"
    r"|\[(?P<ltext>[^\]]+)\]\((?P<lurl><[^>]*>|[^)\s]+)(?:\s+\"[^\"]*\")?\)"
    r"|<(?P<auto>(?:https?://|mailto:)[^>\s]+)>"
    r"|(?P<b>\*\*|__)(?P<btext>\S(?:.*?\S)?)(?P=b)"
    r"|\*(?P<itext>[^*\s](?:[^*]*?[^*\s])?)\*"
    r"|(?<![A-Za-z0-9_])_(?P<utext>[^_\s](?:[^_]*?[^_\s])?)_(?![A-Za-z0-9_])"
    r"|~~(?P<strike>.+?)~~"
    r"|(?P<br><br\s*/?>)"
    r"|\\(?P<esc>[\\`*_{}\[\]()#+\-.!|~<>])"
    r"|(?P<html></?[A-Za-z][^>]*>)"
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
            add(m.group("auto"), link=m.group("auto"))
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


def split_row(line: str) -> list[str]:
    s = line.strip()
    s = s.removeprefix("|")
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    cells: list[str] = []
    buf: list[str] = []
    in_code = False
    i = 0
    while i < len(s):
        ch = s[i]
        if ch == "\\" and s[i + 1 : i + 2] == "|":
            buf.append("|")
            i += 2
            continue
        if ch == "`":
            in_code = not in_code
        if ch == "|" and not in_code:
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


def parse_blocks(body: str) -> list[Block]:
    body = re.sub(
        r"<!--\s*page-?break\s*-->|^\s*\\(?:newpage|pagebreak)\s*$",
        "\n" + BREAK + "\n",
        body,
        flags=re.IGNORECASE | re.MULTILINE,
    )
    body = re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL)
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
            while i < n and not lines[i].strip().startswith(mark):
                code.append(lines[i])
                i += 1
            blocks.append(Code("\n".join(code), lang))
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
    return "\n".join(out)


def language(text: str) -> str:
    """Return "th" when Thai carries a real share of the text, else "en"."""
    thai = len(THAI_CHAR.findall(text))
    latin = len(LATIN_WORD.findall(text))
    return "th" if thai >= 200 or thai / 4 > latin / 2 else "en"
