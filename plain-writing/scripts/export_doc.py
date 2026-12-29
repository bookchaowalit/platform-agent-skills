#!/usr/bin/env python3
"""Export a Markdown document or template to DOCX and PDF, laid out by type.

Runs check_writing.py first and refuses to export while it reports a `high`
finding (leftover placeholders, chatbot text, missing sections), unless
--force. Both files come from one parsed model (doc_model.py), so they carry
the same content. Layouts:

  report, proposal, pack  cover page, contents, running header, page X / Y
  memo, status            memo heading (to, from, date, subject), no cover
  generic                 title, then the body
  template                as pack, labelled as a template; placeholders allowed

DOCX needs only the standard library. PDF needs a Chromium-based browser:
CHROME_BIN, Playwright's chrome-headless-shell, Google Chrome or chromium.

    python3 export_doc.py report.md
    python3 export_doc.py proposal.md --to pdf --brand "Book Dev" --out dist/
    python3 export_doc.py templates/01-prd.md --type template --to docx

Exit codes: 0 exported, 1 blocked by the checker, 2 usage or read error,
3 a format could not be built (the others were still written), 4 the PDF was
written but check_pdf.py found a layout problem to fix before sending.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parent))

import brand_kit
import check_pdf
import check_writing
import doc_business
import doc_charts
from doc_model import (
    Block,
    Chart,
    Code,
    Document,
    Heading,
    Image,
    Items,
    Kpi,
    ListBlock,
    PageBreak,
    Paragraph,
    Quote,
    Rule,
    Span,
    Table,
    block_text,
    language,
    parse_document,
    plain,
)
from image_files import image_size, logo_ratio

LAYOUT_TYPES = (
    "report",
    "proposal",
    "pack",
    "memo",
    "status",
    "generic",
    *doc_business.TYPES,
    "template",
)
COVER_TYPES = {"report", "proposal", "pack", "template"}
MEMO_TYPES = {"memo", "status"}
DEFAULT_COLOR = "#1f4e79"
TOC_MIN_UNITS = 1200  # about four pages; shorter documents get no contents page
FONT_STACK = (
    "'Sarabun','TH Sarabun New','Noto Sans Thai','Leelawadee UI','Tahoma',sans-serif"
)

LABELS = {
    "th": {
        "contents": "สารบัญ",
        "page": "หน้า",
        "doc_id": "รหัสเอกสาร",
        "version": "ฉบับ",
        "date": "วันที่",
        "status": "สถานะ",
        "client": "จัดทำสำหรับ",
        "author": "จัดทำโดย",
        "to": "ถึง",
        "from": "จาก",
        "cc": "สำเนาถึง",
        "subject": "เรื่อง",
        "draft": "ฉบับร่าง",
        "template": "แม่แบบ",
        "sign": "ลงชื่อ",
        "diagram": "แผนภาพนี้ดูได้ในฉบับ PDF",
        "missing_image": "ไม่พบภาพ",
        "item": "รายการ",
        "value": "ค่า",
        "change": "เปลี่ยนแปลง",
        "latest": "ล่าสุด",
        "draft_note": "เอกสารฉบับร่างเพื่อพิจารณา ยังไม่ถือเป็นข้อตกลงจนกว่าจะลงนามรับรอง",
        "template_note": "แม่แบบ: กรอกทุกช่องในวงเล็บเหลี่ยมก่อนนำไปใช้",
    },
    "en": {
        "contents": "Contents",
        "page": "Page",
        "doc_id": "Document ID",
        "version": "Version",
        "date": "Date",
        "status": "Status",
        "client": "Prepared for",
        "author": "Prepared by",
        "to": "To",
        "from": "From",
        "cc": "CC",
        "subject": "Subject",
        "draft": "DRAFT",
        "template": "TEMPLATE",
        "sign": "Signed",
        "diagram": "This diagram is shown in the PDF edition",
        "missing_image": "Image not found",
        "item": "Item",
        "value": "Value",
        "change": "Change",
        "latest": "latest",
        "draft_note": "Draft for review. Not binding until signed.",
        "template_note": "Template: fill in every bracketed field before use.",
    },
}
DRAFT_STATUSES = {"draft", "review", "in review", "proposed", "ร่าง", "ฉบับร่าง"}


# --- Options and layout --------------------------------------------------------


@dataclass
class Options:
    layout: str
    check_type: str
    brand: str
    color: str
    footer: str
    lang: str
    font_dir: Path | None = None
    base_dir: Path = Path(".")
    logo: Path | None = None
    kit: brand_kit.Kit | None = None
    logo_docx: Path | None = None
    accent: str = ""
    fields_left: bool = False  # exported with --force while a [field] is still open

    def font_stack(self, part: str = "body") -> str:
        """The kit's fonts first, then the ones every document falls back to."""
        families = getattr(self.kit, part) if self.kit else []
        return "".join(f"'{f}'," for f in families) + FONT_STACK


@dataclass
class Prepared:
    """What both renderers need: blocks to draw, section levels, page furniture."""

    doc: Document
    opts: Options
    body: list[Block]
    shift: int
    title: str
    short_title: str
    labels: dict[str, str]
    header_right: str
    note: str
    meta_rows: list[tuple[str, str]]
    memo_rows: list[tuple[str, str]]
    signoff: list[str]
    landscape: bool
    toc: list[Heading] = field(default_factory=list)

    def section_level(self, heading: Heading) -> int:
        return min(3, max(1, heading.level - self.shift))


def resolve_types(doc: Document, requested: str | None) -> tuple[str, str]:
    """Return (layout, checker type) from --type, then frontmatter."""
    status = doc.meta_str("status").lower()
    own = doc.meta_str("doc_type", "type").lower()
    value = (requested or own).lower()
    if value in doc_business.TYPES:
        return value, "template" if status == "template" else value
    if requested == "template" and own in doc_business.TYPES:
        return own, "template"
    if requested == "template" or (not requested and status == "template"):
        return "template", "template"
    if value in ("email", "post"):
        raise ValueError(
            f"type {value!r} is sent as text, not exported; use --type generic"
        )
    if value in ("report", "proposal", "memo", "status", "generic"):
        return value, value
    if value == "pack":
        return "pack", "generic"
    if value:  # a document-pack type such as prd, architecture, runbook
        return "pack", "generic"
    return "generic", "generic"


def prepare(doc: Document, opts: Options) -> Prepared:
    labels = LABELS[opts.lang]
    h1 = [b for b in doc.blocks if isinstance(b, Heading) and b.level == 1]
    shift = 1 if len(h1) <= 1 else 0
    body = list(doc.blocks)
    if len(h1) == 1:
        body.remove(h1[0])
    if opts.layout == "invoice":
        body = doc_business.with_payment(doc, body, opts.lang)
    title = doc.title or "Untitled"
    short = re.sub(r"^.{1,60}?\s+[\u2014-]\s+", "", title, count=1)
    status = doc.meta_str("status")
    label = ""
    is_draft = status.lower() in DRAFT_STATUSES
    held = ""  # why a contract, invoice or case study may not go out yet
    if opts.layout in doc_business.TYPES:
        held = doc_business.draft_note(doc, opts.layout, opts.lang, is_draft)
    if opts.check_type == "template":
        label = labels["template"]
    elif is_draft or held:
        label = labels["draft"]
    doc_id = doc.meta_str("doc_id", "document_id", "id")
    version = re.sub(r"^[vV](?=\d)", "", doc.meta_str("version"))
    edition = f"v{version}" if version[:1].isdigit() else version
    right = "  \u00b7  ".join(p for p in (doc_id, edition, label) if p)
    note = doc.meta_str("note")
    if opts.check_type == "template" and (not note or held):
        note = labels["template_note"]
    elif held:
        note = held
    elif not note and label == labels["draft"]:
        note = labels["draft_note"]
    meta_rows = [
        (labels[key], value)
        for key, value in (
            ("doc_id", doc_id),
            ("version", version),
            ("date", doc.meta_str("date", "updated", "created")),
            ("status", status),
            ("client", doc.meta_str("client", "prepared_for", "customer")),
            ("author", doc.meta_str("author", "prepared_by", "owner")),
        )
        if value
    ]
    memo_rows = [
        (labels[key], value)
        for key, value in (
            ("to", doc.meta_str("to", "recipient")),
            ("from", doc.meta_str("from", "author", "sender")),
            ("cc", doc.meta_str("cc")),
            ("date", doc.meta_str("date", "updated")),
            ("subject", doc.meta_str("subject") or title),
        )
        if value
    ]
    tables = [b for b in body if isinstance(b, Table)]
    landscape = doc.meta_str("orientation").lower() == "landscape" or (
        sum(1 for t in tables if len(t.header) >= 8) >= 3
    )
    prepared = Prepared(
        doc,
        opts,
        body,
        shift,
        title,
        short,
        labels,
        right,
        note,
        meta_rows,
        memo_rows,
        doc.meta_list("signoff"),
        landscape,
    )
    wanted = doc.meta_str("toc").lower()
    sections = [
        b for b in body if isinstance(b, Heading) and prepared.section_level(b) <= 2
    ]
    top = sum(1 for h in sections if prepared.section_level(h) == 1)
    long_enough = check_writing.units(block_text(body)) >= TOC_MIN_UNITS
    if wanted in ("true", "yes", "1") or (
        wanted not in ("false", "no", "0")
        and opts.layout in COVER_TYPES
        and top >= 3
        and long_enough
    ):
        prepared.toc = sections
    return prepared


# --- HTML / PDF ----------------------------------------------------------------


def _soft(color: str, share: float = 0.1) -> str:
    rgb = [int(color[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(255 - (255 - c) * share):02x}" for c in rgb)


def html_spans(spans: list[Span]) -> str:
    out = []
    for span in spans:
        text = html.escape(span.text).replace("\n", "<br>")
        if span.code:
            text = f"<code>{text}</code>"
        if span.italic:
            text = f"<em>{text}</em>"
        if span.bold:
            text = f"<strong>{text}</strong>"
        if span.link and re.match(r"(https?:|mailto:|#)", span.link):
            text = f'<a href="{html.escape(span.link, quote=True)}">{text}</a>'
        out.append(text)
    return "".join(out)


def _pairs(cells: list[list[Span]], align: list[str]) -> list[tuple[list[Span], str]]:
    # rows are padded to the header width by the parser; zip(strict=) needs 3.10
    return [(cells[i], align[i]) for i in range(len(cells))]


def _triples(
    cells: list[list[Span]], widths: list[int], align: list[str]
) -> list[tuple[list[Span], int, str]]:
    return [(cells[i], widths[i], align[i]) for i in range(len(cells))]


def _html_list(block: ListBlock) -> str:
    items = []
    for item in block.items:
        box = ""
        if item.checked is not None:
            box = "\u2611 " if item.checked else "\u2610 "
        children = "".join(_html_list(c) for c in item.children)
        items.append(f"<li>{box}{html_spans(item.spans)}{children}</li>")
    if block.ordered:
        start = f' start="{block.start}"' if block.start != 1 else ""
        return f"<ol{start}>{''.join(items)}</ol>"
    return f"<ul>{''.join(items)}</ul>"


def html_block(block: Block, p: Prepared, state: dict[str, bool]) -> str:
    if isinstance(block, Heading):
        level = p.section_level(block) + 1
        return f'<h{level} id="{html.escape(block.anchor)}">{html_spans(block.spans)}</h{level}>'
    if isinstance(block, Paragraph):
        return f"<p>{html_spans(block.spans)}</p>"
    if isinstance(block, ListBlock):
        return _html_list(block)
    if isinstance(block, Table):
        cols = len(block.header)
        cls = "t-wide" if cols >= 8 else ("t-mid" if cols >= 6 else "")
        head = "".join(
            f'<th style="text-align:{a}">{html_spans(c)}</th>'
            for c, a in _pairs(block.header, block.align)
        )
        rows = "".join(
            "<tr>"
            + "".join(
                f'<td style="text-align:{a}">{html_spans(c)}</td>'
                for c, a in _pairs(row, block.align)
            )
            + "</tr>"
            for row in block.rows
        )
        return f'<div class="tbl {cls}"><table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>'
    if isinstance(block, Quote):
        inner = "".join(f"<p>{html_spans(par)}</p>" for par in block.paragraphs)
        return f"<blockquote>{inner}</blockquote>"
    if isinstance(block, Kpi):
        return doc_charts.kpi_html(block)
    if isinstance(block, Chart):
        return doc_charts.chart_html(block, p.opts.color, p.labels)
    if isinstance(block, Items):
        return doc_business.items_html(block, p.opts.lang)
    if isinstance(block, Code):
        if block.lang == "mermaid":
            state["mermaid"] = True
            return f'<figure class="diagram"><pre class="mermaid">{html.escape(block.text)}</pre></figure>'
        return f"<pre><code>{html.escape(block.text)}</code></pre>"
    if isinstance(block, Image):
        path = image_path(block, p.opts.base_dir)
        if path is None:
            return f'<p class="missing">[{p.labels["missing_image"]}: {html.escape(block.alt or block.src)}]</p>'
        caption = (
            f"<figcaption>{html.escape(block.alt)}</figcaption>" if block.alt else ""
        )
        return f'<figure><img src="{path.as_uri()}" alt="{html.escape(block.alt, quote=True)}">{caption}</figure>'
    if isinstance(block, Rule):
        return "<hr>"
    if isinstance(block, PageBreak):
        return '<div class="pb"></div>'
    return ""


def image_path(block: Image, base: Path) -> Path | None:
    if re.match(r"[a-z]+:", block.src) and not block.src.startswith("file:"):
        return None
    path = Path(block.src.removeprefix("file://"))
    path = path if path.is_absolute() else (base / path)
    return path.resolve() if path.is_file() else None


def find_logo(value: str, base: Path) -> Path | None:
    """The logo file; a wrong path stops the export, so no file goes out without it."""
    if not value:
        return None
    path = (base / Path(value).expanduser()).resolve()
    if path.suffix.lower() not in (".png", ".jpg", ".jpeg", ".svg"):
        raise ValueError(f"logo must be a PNG, JPEG or SVG file, got {value!r}")
    if not path.is_file():
        raise ValueError(f"logo not found: {path}")
    if logo_ratio(path) is None:
        raise ValueError(f"cannot read the size of the logo {path}")
    return path


def logo_header_css(path: Path) -> str:
    """The logo in the left corner of the running header, 6 mm high at most."""
    ratio = logo_ratio(path) or 1.0
    width = min(6 * ratio, 30.0)
    return (
        f"padding-left:{width + 3:.1f}mm;background:url('{path.as_uri()}') "
        f"no-repeat left center/{width:.1f}mm {width / ratio:.1f}mm;"
    )


def brand_spacing(brand: str) -> int:
    """Wide letters suit a Latin brand line; Thai words fall apart with them."""
    return 0 if re.search("[\u0e00-\u0e7f]", brand) else 3


def _css_str(value: str) -> str:
    return value.replace("\\", "\\\\").replace("'", "\\'").replace("\n", " ")


def render_html(p: Prepared) -> str:
    opts, labels = p.opts, p.labels
    color = opts.color
    state = {"mermaid": False}
    body = "".join(html_block(b, p, state) for b in p.body)
    parts: list[str] = []
    brand = f'<div class="brand">{html.escape(opts.brand)}</div>' if opts.brand else ""
    if opts.logo:
        alt = html.escape(opts.brand or "logo", quote=True)
        brand = f'<img class="logo" src="{opts.logo.as_uri()}" alt="{alt}">{brand}'
    if opts.layout in COVER_TYPES:
        subtitle = p.doc.meta_str("subtitle", "description")
        sub = f'<div class="sub">{html.escape(subtitle)}</div>' if subtitle else ""
        rows = "".join(
            f"<tr><th>{html.escape(k)}</th><td>{html.escape(v)}</td></tr>"
            for k, v in p.meta_rows
        )
        meta = f'<table class="meta">{rows}</table>' if rows else ""
        note = f'<p class="note">{html.escape(p.note)}</p>' if p.note else ""
        parts.append(
            f'<section class="cover"><div class="band"></div>{brand}{sub}'
            f'<h1 class="ct">{html.escape(p.short_title)}</h1>{meta}{note}</section>'
        )
    elif opts.layout in MEMO_TYPES:
        rows = "".join(
            f"<tr><th>{html.escape(k)}</th><td>{html.escape(v)}</td></tr>"
            for k, v in p.memo_rows
        )
        parts.append(
            f'<header class="memo">{brand}<h1 class="doc-h1">{html.escape(p.title)}</h1>'
            f'<table class="memo-meta">{rows}</table></header>'
        )
    elif opts.layout in doc_business.TYPES:
        parts.append(
            doc_business.head_html(
                p.doc, opts.layout, opts.lang, p.title, brand, p.note
            )
        )
    else:
        parts.append(f'{brand}<h1 class="doc-h1">{html.escape(p.title)}</h1>')
    if p.toc:
        entries = "".join(
            f'<li class="l{p.section_level(h)}"><a href="#{html.escape(h.anchor)}">{html_spans(h.spans)}</a></li>'
            for h in p.toc
        )
        parts.append(
            f'<section class="toc"><h2 class="toch">{labels["contents"]}</h2><ul>{entries}</ul></section>'
        )
    parts.append(body)
    if p.signoff:
        boxes = "".join(
            f'<div class="sig"><div class="line">{labels["sign"]} ..........................................</div>'
            f'<div>( .......................................... )</div><div class="role">{html.escape(role)}</div>'
            f"<div>{labels['date']} ........ / ........ / ........</div></div>"
            for role in p.signoff
        )
        signatures = f'<section class="signoff">{boxes}</section>'
        if opts.layout == "contract":
            # The last sentence and the signatures never stand on different pages.
            last = html_block(p.body[-1], p, state)
            parts[-1] = body.removesuffix(last)
            signatures = f'<div class="closing">{last}{signatures}</div>'
        parts.append(signatures)
    fonts = opts.kit.font_css() if opts.kit else ""
    if opts.font_dir:
        for weight, name in ((400, "Sarabun-Regular.ttf"), (700, "Sarabun-Bold.ttf")):
            font = opts.font_dir / name
            if font.is_file():
                fonts += f"@font-face{{font-family:Sarabun;src:url('{font.resolve().as_uri()}');font-weight:{weight}}}\n"
    size = "A4 landscape" if p.landscape else "A4"
    first = (
        "@page:first{@top-left{content:none}@top-right{content:none}@bottom-left{content:none}@bottom-right{content:none}}"
        if opts.layout in COVER_TYPES
        else "@page:first{@top-left{content:none}@top-right{content:none}}"
    )
    muted = "font-family:" + opts.font_stack() + ";font-size:8pt;color:#8a8984"
    head_logo = logo_header_css(opts.logo) if opts.logo else ""
    # Without this the first page of a cover layout would still paint the logo.
    first = first.replace(
        "@top-left{content:none}", "@top-left{content:none;background:none}"
    )
    css = f"""{fonts}
@page{{size:{size};margin:20mm 20mm 20mm;
 @top-left{{content:'{_css_str(p.short_title)}';{muted};{head_logo}}}
 @top-right{{content:'{_css_str(p.header_right)}';{muted}}}
 @bottom-left{{content:'{_css_str(opts.footer)}';{muted}}}
 @bottom-right{{content:'{labels["page"]} ' counter(page) ' / ' counter(pages);{muted}}}}}
{first}
:root{{--ink:#1f1f1d;--muted:#5d5c58;--brand:{color};--accent:{opts.accent or color};--brand-soft:{_soft(color)};--line:#d9dce2}}
body{{font-family:{opts.font_stack()};font-size:11pt;line-height:1.65;color:var(--ink);background:#fff;margin:0}}
p,li{{orphans:3;widows:3}}
h1,h2,h3,h4{{font-family:{opts.font_stack("heading")}}}
h1.doc-h1{{font-size:20pt;color:var(--brand);margin:0 0 12px;border-bottom:3px solid var(--accent);padding-bottom:6px}}
h2{{font-size:15.5pt;color:var(--brand);margin:26px 0 8px;padding-bottom:4px;border-bottom:1px solid var(--line);break-after:avoid}}
h3{{font-size:12.5pt;margin:18px 0 6px;break-after:avoid}}
h4{{font-size:11.5pt;color:var(--muted);margin:14px 0 4px;break-after:avoid}}
ul,ol{{padding-left:22px;margin:6px 0 10px}} li{{margin:2px 0}}
.tbl{{margin:8px 0 14px}}
table{{border-collapse:collapse;width:100%;font-size:9.5pt;line-height:1.45}}
.t-mid table{{font-size:8.8pt}} .t-wide table{{font-size:8.2pt}}
thead{{display:table-header-group}} tr{{break-inside:avoid}}
th{{background:var(--brand);color:#fff;font-weight:700;padding:5px 6px;border:1px solid var(--brand)}}
td{{padding:4px 6px;border:1px solid var(--line);vertical-align:top;overflow-wrap:break-word}}
tbody tr:nth-child(even) td{{background:#f6f8fa}}
code{{font-family:Menlo,Consolas,'Courier New',monospace;font-size:0.85em;background:#eef1f5;padding:0 3px;border-radius:3px;overflow-wrap:anywhere}}
pre{{background:#f4f5f7;padding:10px;font-size:8.5pt;white-space:pre-wrap;border-radius:6px;break-inside:avoid}}
pre code{{background:none;padding:0}}
blockquote{{margin:12px 0;padding:8px 14px;background:var(--brand-soft);border-left:4px solid var(--brand);border-radius:0 6px 6px 0}}
blockquote p{{margin:4px 0}}
figure{{margin:14px 0;break-inside:avoid;text-align:center}} figure img{{max-width:100%;max-height:200mm}}
figcaption{{font-size:9pt;color:var(--muted);margin-top:6px}}
pre.mermaid{{background:none;text-align:center;padding:0}} pre.mermaid svg{{max-width:100%!important;height:auto}}
hr{{border:none;border-top:1px solid var(--line);margin:18px 0}}
.pb{{break-after:page}}
.missing{{color:#a33}}
.cover{{break-after:page}}
.band{{height:5mm;background:var(--accent);margin-bottom:58mm}}
.brand{{color:var(--brand);font-weight:700;letter-spacing:{brand_spacing(opts.brand)}px;font-size:11pt}}
.sub{{color:var(--muted);font-size:10.5pt;margin-top:4px;max-width:140mm}}
.ct{{font-size:26pt;line-height:1.3;color:var(--ink);margin:14px 0 26px}}
.meta{{width:auto;min-width:95mm;font-size:10.5pt}} .meta th{{width:36mm;background:var(--brand-soft);color:var(--ink);border-color:var(--line);text-align:left}}
.note{{margin-top:40px;color:var(--muted);font-size:9.5pt;max-width:140mm}}
.memo .brand{{margin-bottom:6px}}
.memo-meta{{width:auto;font-size:10.5pt;margin:0 0 18px}} .memo-meta th,.memo-meta td{{background:none;color:var(--ink);border:none;padding:2px 14px 2px 0;text-align:left}}
.memo-meta th{{color:var(--muted);font-weight:700;min-width:22mm}}
.toc{{break-after:page}} .toch{{border:none}} .toc ul{{list-style:none;padding-left:0}}
.toc li{{padding:5px 0;border-bottom:1px dotted var(--line)}} .toc li.l2{{padding-left:18px;font-size:10pt}}
.toc a{{color:var(--ink);text-decoration:none}}
.signoff{{display:grid;grid-template-columns:1fr 1fr;gap:8mm 12mm;margin-top:16px;break-inside:avoid}}
.sig div{{margin:4px 0}} .sig .line{{margin-top:10mm}} .sig .role{{font-weight:700}}
a{{color:var(--brand)}}
.logo{{display:block;height:auto;width:auto;max-height:20mm;max-width:70mm;margin-bottom:10px}}
{doc_charts.CSS}{doc_business.CSS}"""
    mermaid = ""
    if state["mermaid"]:
        mermaid = (
            '<script src="https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"></script>'
            '<script>mermaid.initialize({startOnLoad:true,theme:"base",fontFamily:"'
            + opts.font_stack()
            + '",'
            'themeVariables:{primaryColor:"#eef2f7",primaryBorderColor:"'
            + color
            + '",lineColor:"#52514e"}});</script>'
        )
    lang = "th" if opts.lang == "th" else "en"
    return (
        f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8">'
        f"<title>{html.escape(p.short_title)}</title><style>{css}</style>{mermaid}</head>"
        f"<body>{''.join(parts)}</body></html>"
    )


def find_chrome() -> str | None:
    candidates: list[str] = []
    if os.environ.get("CHROME_BIN"):
        candidates.append(os.environ["CHROME_BIN"])
    for cache in (
        Path.home() / ".cache" / "ms-playwright",
        Path.home() / "Library" / "Caches" / "ms-playwright",
    ):
        for pattern in (
            "chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell",
            "chromium-*/chrome-linux*/chrome",
            "chromium-*/chrome-mac*/Chromium.app/Contents/MacOS/Chromium",
        ):
            candidates.extend(str(p) for p in sorted(cache.glob(pattern), reverse=True))
    candidates += [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
    ]
    for name in (
        "chromium",
        "chromium-browser",
        "google-chrome",
        "google-chrome-stable",
    ):
        found = shutil.which(name)
        if found:
            candidates.append(found)
    return next(
        (c for c in candidates if Path(c).is_file() and os.access(c, os.X_OK)), None
    )


def pdf_pages(data: bytes) -> int:
    return len(re.findall(rb"/Type\s*/Page(?![s\w])", data))


def write_pdf(page: str, out: Path, mermaid: bool) -> int:
    chrome = find_chrome()
    if not chrome:
        raise RuntimeError(
            "no Chromium-based browser found; set CHROME_BIN or run: npx playwright install chromium-headless-shell"
        )
    with tempfile.TemporaryDirectory(prefix="export-doc-") as tmp:
        source = Path(tmp) / "page.html"
        source.write_text(page, encoding="utf-8")
        out.unlink(missing_ok=True)
        cmd = [
            chrome,
            "--headless",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            "--no-first-run",
            "--no-default-browser-check",
            "--no-pdf-header-footer",
            f"--user-data-dir={Path(tmp) / 'profile'}",
            f"--virtual-time-budget={20000 if mermaid else 4000}",
            f"--print-to-pdf={out}",
            source.as_uri(),
        ]
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=240, check=False
        )
    data = out.read_bytes() if out.is_file() else b""
    if not data.startswith(b"%PDF"):
        detail = (result.stderr or result.stdout or "").strip().splitlines()[-1:] or [
            ""
        ]
        raise RuntimeError(f"browser did not write a PDF ({detail[0]})")
    return pdf_pages(data)


# --- DOCX ----------------------------------------------------------------------

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = (
    'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
    'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
    'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
    'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"'
)
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
TWIP_PER_MM = 56.7
MARGIN = 1134  # 20 mm
EMU_PER_TWIP = 635
DEFAULT_STYLES = {"Normal", "DefaultParagraphFont", "TableNormal"}


def x(text: str) -> str:
    return html.escape(text, quote=True)


class DocxWriter:
    def __init__(self, p: Prepared) -> None:
        self.p = p
        kit = p.opts.kit
        # Word takes one font for Latin and one for Thai: the ends of the stack.
        self.fonts = (
            (kit.body[0], kit.body[-1]) if kit and kit.body else ("Sarabun",) * 2
        )
        self.heads = (
            (kit.heading[0], kit.heading[-1]) if kit and kit.heading else self.fonts
        )
        self.font = self.fonts[1]
        self.color = p.opts.color.lstrip("#").upper()
        self.soft = _soft(p.opts.color).lstrip("#").upper()
        self.rels: list[tuple[str, str, str, bool]] = []  # id, type, target, external
        self.media: list[tuple[str, bytes]] = []
        self.numbering: list[tuple[int, int, int]] = []  # numId, abstractId, start
        self.bookmarks: dict[str, str] = {}
        self.page_w, self.page_h = (16838, 11906) if p.landscape else (11906, 16838)
        self.text_w = self.page_w - 2 * MARGIN
        self.next_id = 1

    # relationships and ids
    def rel(self, kind: str, target: str, external: bool = False) -> str:
        rid = f"rId{len(self.rels) + 1}"
        self.rels.append((rid, kind, target, external))
        return rid

    def uid(self) -> int:
        self.next_id += 1
        return self.next_id

    # runs and paragraphs
    def run(
        self,
        text: str,
        bold: bool = False,
        italic: bool = False,
        code: bool = False,
        color: str = "",
        size: int = 0,
        style: str = "",
        spacing: int = 0,
    ) -> str:
        props = ""
        if style:
            props += f'<w:rStyle w:val="{style}"/>'
        if code:
            props += f'<w:rFonts w:ascii="Courier New" w:hAnsi="Courier New" w:cs="{self.font}" w:eastAsia="{self.font}"/>'
        if bold:
            props += "<w:b/><w:bCs/>"
        if italic:
            props += "<w:i/><w:iCs/>"
        if color:
            props += f'<w:color w:val="{color}"/>'
        if spacing:
            props += f'<w:spacing w:val="{spacing}"/>'
        if size:
            props += f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>'
        if code:
            props += '<w:shd w:val="clear" w:color="auto" w:fill="EEF1F5"/>'
        rpr = f"<w:rPr>{props}</w:rPr>" if props else ""
        pieces = []
        for i, line in enumerate(text.split("\n")):
            if i:
                pieces.append("<w:br/>")
            for j, chunk in enumerate(line.split("\t")):
                if j:
                    pieces.append("<w:tab/>")
                # A bracket in a finished document is text, not a field to fill in.
                # On its own in the run it looks the same, and read_docx() can tell.
                final = (
                    self.p.opts.check_type != "template" and not self.p.opts.fields_left
                )
                parts = re.split(r"(\[)", chunk) if final else [chunk]
                pieces += [
                    f'<w:t xml:space="preserve">{x(part)}</w:t>'
                    for part in parts
                    if part or chunk == "["  # never alone, so it can be told apart
                ]
        return f"<w:r>{rpr}{''.join(pieces)}</w:r>"

    def spans(self, spans: list[Span], **base: object) -> str:
        out = []
        for span in spans:
            bold = bool(base.get("bold")) or span.bold
            color = str(base.get("color", ""))
            size = int(str(base.get("size", 0)))
            if span.link and re.match(r"(https?:|mailto:)", span.link):
                rid = self.rel(f"{REL}/hyperlink", span.link, external=True)
                out.append(
                    f'<w:hyperlink r:id="{rid}" w:history="1">'
                    + self.run(
                        span.text,
                        bold,
                        span.italic,
                        span.code,
                        size=size,
                        style="Hyperlink",
                    )
                    + "</w:hyperlink>"
                )
            else:
                out.append(
                    self.run(span.text, bold, span.italic, span.code, color, size)
                )
        return "".join(out)

    def para(self, content: str, style: str = "", extra: str = "") -> str:
        ppr = (f'<w:pStyle w:val="{style}"/>' if style else "") + extra
        return f"<w:p>{f'<w:pPr>{ppr}</w:pPr>' if ppr else ''}{content}</w:p>"

    def page_break(self) -> str:
        return '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'

    # blocks
    def heading(self, block: Heading) -> str:
        level = self.p.section_level(block)
        name = self.bookmarks.setdefault(
            block.anchor, f"_Toc{len(self.bookmarks) + 1:06d}"
        )
        bid = self.uid()
        return self.para(
            f'<w:bookmarkStart w:id="{bid}" w:name="{name}"/>'
            + self.spans(block.spans)
            + f'<w:bookmarkEnd w:id="{bid}"/>',
            f"Heading{level}",
        )

    def list_block(self, block: ListBlock, depth: int = 0) -> str:
        if block.ordered:
            num_id = len(self.numbering) + 2
            self.numbering.append((num_id, 1, block.start))
        else:
            num_id = 1
        out = []
        for item in block.items:
            box = ""
            if item.checked is not None:
                box = "\u2611 " if item.checked else "\u2610 "
            content = (self.run(box) if box else "") + self.spans(item.spans)
            out.append(
                self.para(
                    content,
                    "ListParagraph",
                    f'<w:numPr><w:ilvl w:val="{min(depth, 3)}"/><w:numId w:val="{num_id}"/></w:numPr>',
                )
            )
            out.extend(self.list_block(child, depth + 1) for child in item.children)
        return "".join(out)

    def table(self, block: Table) -> str:
        cols = len(block.header)
        size = 17 if cols >= 6 else 19
        weights = []
        for c in range(cols):
            texts = [plain(block.header[c])] + [plain(row[c]) for row in block.rows]
            longest = max(len(t) for t in texts) if texts else 4
            weights.append(min(max(longest, 4), 40) + 4)
        total = sum(weights) or 1
        widths = [max(600, round(self.text_w * w / total)) for w in weights]
        scale = self.text_w / sum(widths)
        widths = [round(w * scale) for w in widths]
        grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
        jc = {"center": "center", "right": "right"}

        def cell(
            spans: list[Span], width: int, align: str, header: bool, shade: str
        ) -> str:
            ppr = f'<w:jc w:val="{jc[align]}"/>' if align in jc else ""
            content = self.spans(
                spans, bold=header, color="FFFFFF" if header else "", size=size
            )
            fill = (
                f'<w:shd w:val="clear" w:color="auto" w:fill="{shade}"/>'
                if shade
                else ""
            )
            return (
                f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/>{fill}</w:tcPr>'
                + self.para(content, "TableText", ppr)
                + "</w:tc>"
            )

        rows = [
            "<w:tr><w:trPr><w:cantSplit/><w:tblHeader/></w:trPr>"
            + "".join(
                cell(c, w, a, True, self.color)
                for c, w, a in _triples(block.header, widths, block.align)
            )
            + "</w:tr>"
        ]
        for index, row in enumerate(block.rows):
            shade = "F6F8FA" if index % 2 else ""
            rows.append(
                "<w:tr><w:trPr><w:cantSplit/></w:trPr>"
                + "".join(
                    cell(c, w, a, False, shade)
                    for c, w, a in _triples(row, widths, block.align)
                )
                + "</w:tr>"
            )
        borders = "".join(
            f'<w:{side} w:val="single" w:sz="4" w:space="0" w:color="D9DCE2"/>'
            for side in ("top", "left", "bottom", "right", "insideH", "insideV")
        )
        return (
            '<w:tbl><w:tblPr><w:tblW w:w="5000" w:type="pct"/>'
            f"<w:tblBorders>{borders}</w:tblBorders>"
            '<w:tblLayout w:type="fixed"/>'
            '<w:tblCellMar><w:top w:w="40" w:type="dxa"/><w:left w:w="90" w:type="dxa"/>'
            '<w:bottom w:w="40" w:type="dxa"/><w:right w:w="90" w:type="dxa"/></w:tblCellMar>'
            '<w:tblLook w:val="04A0" w:firstRow="1" w:lastRow="0" w:firstColumn="0" w:lastColumn="0" w:noHBand="0" w:noVBand="1"/>'
            f"</w:tblPr><w:tblGrid>{grid}</w:tblGrid>{''.join(rows)}</w:tbl>"
            + self.para("", "Spacer")
        )

    def image(self, block: Image) -> str:
        path = image_path(block, self.p.opts.base_dir)
        data = path.read_bytes() if path else b""
        size = image_size(data) if data else None
        if not path or not size:
            label = (
                self.p.labels["missing_image"] if not path else block.alt or path.name
            )
            return self.para(
                self.run(f"[{label}: {block.alt or block.src}]", italic=True), "Caption"
            )
        ext = "png" if data[:4] == b"\x89PNG" else "jpeg"
        max_h = round((self.page_h - 2 * MARGIN) * EMU_PER_TWIP * 0.8)
        drawing = self.drawing(
            data, ext, size, block.alt, self.text_w * EMU_PER_TWIP, max_h
        )
        out = self.para(drawing, "Figure")
        if block.alt:
            out += self.para(self.run(block.alt), "Caption")
        return out

    def drawing(
        self,
        data: bytes,
        ext: str,
        size: tuple[int, int],
        alt: str,
        max_w: int,
        max_h: int,
    ) -> str:
        name = f"image{len(self.media) + 1}.{ext}"
        self.media.append((name, data))
        rid = self.rel(f"{REL}/image", f"media/{name}")
        cx, cy = size[0] * 9525, size[1] * 9525
        if cx > max_w:
            cx, cy = max_w, round(cy * max_w / cx)
        if cy > max_h:
            cx, cy = round(cx * max_h / cy), max_h
        pid = self.uid()
        return (
            f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
            f'<wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="{pid}" name="Picture {pid}" descr="{x(alt)}"/>'
            '<wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr>'
            '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            f'<pic:pic><pic:nvPicPr><pic:cNvPr id="{pid}" name="{name}"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>'
            "</a:graphicData></a:graphic></wp:inline></w:drawing></w:r>"
        )

    def logo(self) -> str:
        """The logo above the brand line; Word cannot take the SVG, so that one is left out."""
        path = self.p.opts.logo_docx or self.p.opts.logo
        if not path or path.suffix.lower() == ".svg":
            return ""
        data = path.read_bytes()
        size = image_size(data)
        if not size:
            return ""
        ext = "png" if data[:4] == b"\x89PNG" else "jpeg"
        mm = 36000  # EMU
        return self.para(
            self.drawing(data, ext, size, self.p.opts.brand or "logo", 70 * mm, 20 * mm)
        )

    def block(self, block: Block) -> str:
        if isinstance(block, Heading):
            return self.heading(block)
        if isinstance(block, Paragraph):
            # The signatures must not stand on a page without the contract's words.
            last = self.p.signoff and block is self.p.body[-1]
            return self.para(
                self.spans(block.spans), "", "<w:keepNext/>" if last else ""
            )
        if isinstance(block, ListBlock):
            return self.list_block(block)
        if isinstance(block, Table):
            return self.table(block)
        if isinstance(block, (Kpi, Chart)):
            return "".join(
                self.block(b) for b in doc_charts.as_blocks(block, self.p.labels)
            )
        if isinstance(block, Items):
            table, said = doc_business.items_table(block, self.p.opts.lang)
            words = self.para(self.run(said), "", '<w:jc w:val="right"/>')
            return self.table(table) + (words if said else "")
        if isinstance(block, Quote):
            return "".join(
                self.para(self.spans(par), "Quote") for par in block.paragraphs
            )
        if isinstance(block, Code):
            if block.lang == "mermaid":
                return self.para(
                    self.run(f"({self.p.labels['diagram']})", italic=True), "Caption"
                )
            return self.para(self.run(block.text, code=False), "Code")
        if isinstance(block, Image):
            return self.image(block)
        if isinstance(block, Rule):
            return self.para("", "Rule")
        if isinstance(block, PageBreak):
            return self.page_break()
        return ""

    # front matter of the page
    def kv_table(
        self, rows: list[tuple[str, str]], label_w: int, value_w: int, boxed: bool
    ) -> str:
        border = (
            "".join(
                f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="D9DCE2"/>'
                for s in ("top", "left", "bottom", "right", "insideH", "insideV")
            )
            if boxed
            else "".join(
                f'<w:{s} w:val="nil"/>'
                for s in ("top", "left", "bottom", "right", "insideH", "insideV")
            )
        )
        body = ""
        for label, value in rows:
            shade = (
                f'<w:shd w:val="clear" w:color="auto" w:fill="{self.soft}"/>'
                if boxed
                else ""
            )
            label_color = "" if boxed else "5D5C58"
            body += (
                "<w:tr>"
                f'<w:tc><w:tcPr><w:tcW w:w="{label_w}" w:type="dxa"/>{shade}</w:tcPr>'
                + self.para(self.run(label, bold=True, color=label_color), "TableText")
                + f'</w:tc><w:tc><w:tcPr><w:tcW w:w="{value_w}" w:type="dxa"/></w:tcPr>'
                + self.para(self.run(value), "TableText")
                + "</w:tc></w:tr>"
            )
        return (
            f'<w:tbl><w:tblPr><w:tblW w:w="{label_w + value_w}" w:type="dxa"/>'
            f"<w:tblBorders>{border}</w:tblBorders>"
            '<w:tblLayout w:type="fixed"/>'
            '<w:tblCellMar><w:top w:w="50" w:type="dxa"/><w:left w:w="90" w:type="dxa"/>'
            '<w:bottom w:w="50" w:type="dxa"/><w:right w:w="90" w:type="dxa"/></w:tblCellMar>'
            '<w:tblLook w:val="0000" w:firstRow="0" w:lastRow="0" w:firstColumn="0" w:lastColumn="0" w:noHBand="1" w:noVBand="1"/>'
            f'</w:tblPr><w:tblGrid><w:gridCol w:w="{label_w}"/><w:gridCol w:w="{value_w}"/></w:tblGrid>'
            f"{body}</w:tbl>"
        )

    def front(self) -> str:
        p, opts = self.p, self.p.opts
        out = []
        if opts.layout in COVER_TYPES:
            accent = (opts.accent or opts.color).lstrip("#").upper()
            band = f'<w:shd w:val="clear" w:color="auto" w:fill="{accent}"/>'
            out.append(
                self.para(
                    self.run(" ", size=14),
                    "",
                    band + '<w:spacing w:before="0" w:after="0"/>',
                )
            )
            out.append(self.para("", "", '<w:spacing w:before="2600" w:after="0"/>'))
            out.append(self.logo())
            if opts.brand:
                out.append(
                    self.para(
                        self.run(
                            opts.brand,
                            bold=True,
                            color=self.color,
                            spacing=brand_spacing(opts.brand) * 13,
                        ),
                        "CoverBrand",
                    )
                )
            subtitle = p.doc.meta_str("subtitle", "description")
            if subtitle:
                out.append(self.para(self.run(subtitle), "Subtitle"))
            out.append(
                self.para(
                    self.run(p.short_title),
                    "Title",
                    '<w:spacing w:before="240" w:after="480"/>',
                )
            )
            if p.meta_rows:
                out.append(self.kv_table(p.meta_rows, 2100, 4200, True))
            if p.note:
                out.append(
                    self.para(
                        self.run(p.note, color="5D5C58", size=19),
                        "",
                        '<w:spacing w:before="800"/>',
                    )
                )
            out.append(self.page_break())
        elif opts.layout in MEMO_TYPES:
            out.append(self.logo())
            if opts.brand:
                out.append(
                    self.para(
                        self.run(
                            opts.brand,
                            bold=True,
                            color=self.color,
                            spacing=brand_spacing(opts.brand) * 13,
                        ),
                        "CoverBrand",
                    )
                )
            out.append(self.para(self.run(p.title), "Title"))
            if p.memo_rows:
                out.append(self.kv_table(p.memo_rows, 1500, self.text_w - 1500, False))
            out.append(self.para("", "Rule"))
        else:
            business = opts.layout in doc_business.TYPES
            out.append(self.logo())
            if opts.brand:
                out.append(
                    self.para(
                        self.run(
                            opts.brand,
                            bold=True,
                            color=self.color,
                            spacing=brand_spacing(opts.brand) * 13,
                        ),
                        "CoverBrand",
                    )
                )
            out.append(self.para(self.run(p.title), "Title"))
            if business:
                out.append(self.business_head())
        if p.toc:
            out.append(self.para(self.run(p.labels["contents"]), "TOCHeading"))
            for index, heading in enumerate(p.toc):
                name = self.bookmarks.setdefault(
                    heading.anchor, f"_Toc{len(self.bookmarks) + 1:06d}"
                )
                begin = ""
                if index == 0:
                    begin = (
                        '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
                        '<w:r><w:instrText xml:space="preserve"> TOC \\o "1-2" \\h \\z \\u </w:instrText></w:r>'
                        '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
                    )
                end = (
                    '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
                    if index == len(p.toc) - 1
                    else ""
                )
                link = f'<w:hyperlink w:anchor="{name}" w:history="1">{self.spans(heading.spans)}</w:hyperlink>'
                out.append(
                    self.para(begin + link + end, f"TOC{p.section_level(heading)}")
                )
            out.append(self.page_break())
        return "".join(out)

    def business_head(self) -> str:
        """Number, dates and the two sides of an invoice or a contract."""
        p, layout, lang = self.p, self.p.opts.layout, self.p.opts.lang
        out = []
        subtitle = p.doc.meta_str("subtitle", "description")
        if subtitle:
            out.append(self.para(self.run(subtitle), "Subtitle"))
        rows = doc_business.head_rows(p.doc, layout, lang)
        if rows:
            out.append(self.kv_table(rows, 2100, self.text_w - 2100, False))
        if p.note:
            out.append(self.para(self.run(p.note, bold=True, color="B42318")))
        for label, lines in doc_business.parties(p.doc, layout, lang):
            out.append(self.para("", "Spacer"))
            sides = [(label, lines[0]), *(("", line) for line in lines[1:])]
            out.append(self.kv_table(sides, 2100, self.text_w - 2100, False))
        out.append(self.para("", "Rule"))
        return "".join(out)

    def signoff(self) -> str:
        roles = self.p.signoff
        if not roles:
            return ""
        labels = self.p.labels
        half = self.text_w // 2
        rows = ""
        for i in range(0, len(roles), 2):
            cells = ""
            for role in [*roles[i : i + 2], ""][:2]:
                content = ""
                if role:
                    content = (
                        self.para("", "TableText", '<w:spacing w:before="600"/>')
                        + self.para(
                            self.run(
                                f"{labels['sign']} ......................................"
                            ),
                            "TableText",
                        )
                        + self.para(
                            self.run("( ...................................... )"),
                            "TableText",
                        )
                        + self.para(self.run(role, bold=True), "TableText")
                        + self.para(
                            self.run(f"{labels['date']} ......../......../........"),
                            "TableText",
                        )
                    )
                cells += f'<w:tc><w:tcPr><w:tcW w:w="{half}" w:type="dxa"/></w:tcPr>{content or self.para("", "TableText")}</w:tc>'
            if i + 2 < len(roles):  # all signatures on one page
                name = '<w:pStyle w:val="TableText"/>'
                cells = cells.replace(name, name + "<w:keepNext/>")
            rows += f"<w:tr><w:trPr><w:cantSplit/></w:trPr>{cells}</w:tr>"
        nil = "".join(
            f'<w:{s} w:val="nil"/>'
            for s in ("top", "left", "bottom", "right", "insideH", "insideV")
        )
        return (
            self.para("", "Spacer", "<w:keepNext/>")
            + f'<w:tbl><w:tblPr><w:tblW w:w="{half * 2}" w:type="dxa"/><w:tblBorders>{nil}</w:tblBorders>'
            f'<w:tblLayout w:type="fixed"/><w:tblCaption w:val="{check_writing.SIGNATURES}"/></w:tblPr>'
            f'<w:tblGrid><w:gridCol w:w="{half}"/><w:gridCol w:w="{half}"/></w:tblGrid>{rows}</w:tbl>'
            + self.para("", "Spacer")
        )

    # package parts
    def header_xml(self, empty: bool) -> str:
        content = ""
        if not empty:
            content = self.run(self.p.short_title) + (
                self.run("\t" + self.p.header_right) if self.p.header_right else ""
            )
        body = self.para(content, "Header", self.tabs()) if content else "<w:p/>"
        return f"<w:hdr {NS}>{body}</w:hdr>"

    def footer_xml(self, empty: bool) -> str:
        content = ""
        if not empty:
            field_page = (
                '<w:fldSimple w:instr=" PAGE "><w:r><w:t>1</w:t></w:r></w:fldSimple>'
            )
            field_total = '<w:fldSimple w:instr=" NUMPAGES "><w:r><w:t>1</w:t></w:r></w:fldSimple>'
            content = (
                self.run(self.p.opts.footer)
                + self.run(f"\t{self.p.labels['page']} ")
                + field_page
                + self.run(" / ")
                + field_total
            )
        body = self.para(content, "Footer", self.tabs()) if content else "<w:p/>"
        return f"<w:ftr {NS}>{body}</w:ftr>"

    def tabs(self) -> str:
        return f'<w:tabs><w:tab w:val="right" w:pos="{self.text_w}"/></w:tabs>'

    def styles_xml(self) -> str:

        def rfonts(pair: tuple[str, ...]) -> str:
            latin, thai = pair
            return (
                f'<w:rFonts w:ascii="{latin}" w:hAnsi="{latin}" '
                f'w:cs="{thai}" w:eastAsia="{thai}"/>'
            )

        fonts, heads = rfonts(self.fonts), rfonts(self.heads)

        def style(
            sid: str,
            name: str,
            ppr: str = "",
            rpr: str = "",
            kind: str = "paragraph",
            based: str = "Normal",
            extra: str = "",
        ) -> str:
            base = f'<w:basedOn w:val="{based}"/>' if based and sid != based else ""
            default = ' w:default="1"' if sid in DEFAULT_STYLES else ""
            return (
                f'<w:style w:type="{kind}"{default} w:styleId="{sid}"><w:name w:val="{name}"/>{base}{extra}'
                + (f"<w:pPr>{ppr}</w:pPr>" if ppr else "")
                + (f"<w:rPr>{rpr}</w:rPr>" if rpr else "")
                + "</w:style>"
            )

        c = self.color
        heading_border = '<w:pBdr><w:bottom w:val="single" w:sz="4" w:space="2" w:color="D9DCE2"/></w:pBdr>'
        styles = [
            style(
                "DefaultParagraphFont",
                "Default Paragraph Font",
                kind="character",
                based="",
                extra='<w:uiPriority w:val="1"/><w:semiHidden/>',
            ),
            style(
                "TableNormal",
                "Normal Table",
                kind="table",
                based="",
                extra='<w:uiPriority w:val="99"/><w:semiHidden/>'
                '<w:tblPr><w:tblInd w:w="0" w:type="dxa"/><w:tblCellMar>'
                '<w:top w:w="0" w:type="dxa"/><w:left w:w="108" w:type="dxa"/>'
                '<w:bottom w:w="0" w:type="dxa"/><w:right w:w="108" w:type="dxa"/>'
                "</w:tblCellMar></w:tblPr>",
            ),
            style(
                "Normal",
                "Normal",
                '<w:spacing w:after="120" w:line="300" w:lineRule="auto"/>',
                based="",
                extra="<w:qFormat/>",
            ),
            style(
                "Title",
                "Title",
                '<w:keepNext/><w:spacing w:before="0" w:after="200"/>',
                f'{heads}<w:b/><w:bCs/><w:color w:val="{c}"/><w:sz w:val="40"/><w:szCs w:val="40"/>',
                extra="<w:qFormat/>",
            ),
            style(
                "Subtitle",
                "Subtitle",
                '<w:spacing w:after="80"/>',
                '<w:color w:val="5D5C58"/><w:sz w:val="22"/><w:szCs w:val="22"/>',
                extra="<w:qFormat/>",
            ),
            style(
                "CoverBrand", "Cover Brand", '<w:spacing w:after="60"/>', "", extra=""
            ),
            style(
                "Heading1",
                "heading 1",
                f'<w:keepNext/><w:keepLines/>{heading_border}<w:spacing w:before="400" w:after="120"/><w:outlineLvl w:val="0"/>',
                f'{heads}<w:b/><w:bCs/><w:color w:val="{c}"/><w:sz w:val="31"/><w:szCs w:val="31"/>',
                extra='<w:next w:val="Normal"/><w:qFormat/>',
            ),
            style(
                "Heading2",
                "heading 2",
                '<w:keepNext/><w:keepLines/><w:spacing w:before="280" w:after="80"/><w:outlineLvl w:val="1"/>',
                f'{heads}<w:b/><w:bCs/><w:sz w:val="25"/><w:szCs w:val="25"/>',
                extra='<w:next w:val="Normal"/><w:qFormat/>',
            ),
            style(
                "Heading3",
                "heading 3",
                '<w:keepNext/><w:keepLines/><w:spacing w:before="200" w:after="60"/><w:outlineLvl w:val="2"/>',
                f'{heads}<w:b/><w:bCs/><w:color w:val="5D5C58"/><w:sz w:val="23"/><w:szCs w:val="23"/>',
                extra='<w:next w:val="Normal"/><w:qFormat/>',
            ),
            style(
                "ListParagraph",
                "List Paragraph",
                '<w:spacing w:after="40"/><w:contextualSpacing/>',
            ),
            style(
                "Quote",
                "Quote",
                f'<w:pBdr><w:left w:val="single" w:sz="24" w:space="8" w:color="{c}"/></w:pBdr>'
                f'<w:shd w:val="clear" w:color="auto" w:fill="{self.soft}"/><w:spacing w:before="60" w:after="60"/><w:ind w:left="284" w:right="113"/>',
            ),
            style(
                "Code",
                "Code",
                '<w:shd w:val="clear" w:color="auto" w:fill="F4F5F7"/><w:spacing w:after="160" w:line="240" w:lineRule="auto"/>',
                f'<w:rFonts w:ascii="Courier New" w:hAnsi="Courier New" w:cs="{self.font}" w:eastAsia="{self.font}"/><w:sz w:val="17"/><w:szCs w:val="17"/>',
            ),
            style(
                "TableText",
                "Table Text",
                '<w:spacing w:before="0" w:after="0" w:line="264" w:lineRule="auto"/>',
                '<w:sz w:val="19"/><w:szCs w:val="19"/>',
            ),
            style(
                "Spacer",
                "Spacer",
                '<w:spacing w:before="0" w:after="120"/>',
                '<w:sz w:val="12"/><w:szCs w:val="12"/>',
            ),
            style(
                "Rule",
                "Rule",
                '<w:pBdr><w:bottom w:val="single" w:sz="6" w:space="1" w:color="D9DCE2"/></w:pBdr><w:spacing w:after="240"/>',
                '<w:sz w:val="8"/><w:szCs w:val="8"/>',
            ),
            style(
                "Figure",
                "Figure",
                '<w:keepNext/><w:spacing w:before="120" w:after="60"/><w:jc w:val="center"/>',
            ),
            style(
                "Caption",
                "caption",
                '<w:spacing w:after="200"/><w:jc w:val="center"/>',
                '<w:i/><w:iCs/><w:color w:val="5D5C58"/><w:sz w:val="18"/><w:szCs w:val="18"/>',
            ),
            style(
                "TOCHeading",
                "TOC Heading",
                '<w:spacing w:before="0" w:after="240"/>',
                f'{heads}<w:b/><w:bCs/><w:color w:val="{c}"/><w:sz w:val="31"/><w:szCs w:val="31"/>',
            ),
            style(
                "TOC1",
                "toc 1",
                '<w:pBdr><w:bottom w:val="dotted" w:sz="4" w:space="3" w:color="D9DCE2"/></w:pBdr><w:spacing w:before="60" w:after="60"/>',
            ),
            style(
                "TOC2",
                "toc 2",
                '<w:spacing w:before="20" w:after="20"/><w:ind w:left="400"/>',
                '<w:sz w:val="20"/><w:szCs w:val="20"/>',
            ),
            style("TOC3", "toc 3", '<w:ind w:left="800"/>'),
            style(
                "Header",
                "header",
                heading_border,
                '<w:color w:val="8A8984"/><w:sz w:val="16"/><w:szCs w:val="16"/>',
            ),
            style(
                "Footer",
                "footer",
                "",
                '<w:color w:val="8A8984"/><w:sz w:val="16"/><w:szCs w:val="16"/>',
            ),
            style(
                "Hyperlink",
                "Hyperlink",
                "",
                f'<w:color w:val="{c}"/><w:u w:val="single"/>',
                kind="character",
                based="",
            ),
        ]
        defaults = (
            f'<w:docDefaults><w:rPrDefault><w:rPr>{fonts}<w:color w:val="1F1F1D"/>'
            '<w:sz w:val="22"/><w:szCs w:val="22"/><w:lang w:val="en-US" w:eastAsia="en-US" w:bidi="th-TH"/>'
            "</w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:widowControl/></w:pPr></w:pPrDefault></w:docDefaults>"
        )
        return f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles {NS}>{defaults}{"".join(styles)}</w:styles>'

    def numbering_xml(self) -> str:
        bullets = ["\u2022", "\u25e6", "\u25aa", "\u2022"]
        formats = [
            ("decimal", "%1."),
            ("lowerLetter", "%2."),
            ("lowerRoman", "%3."),
            ("decimal", "%4."),
        ]

        def level(i: int, fmt: str, text: str) -> str:
            return (
                f'<w:lvl w:ilvl="{i}"><w:start w:val="1"/><w:numFmt w:val="{fmt}"/>'
                f'<w:lvlText w:val="{text}"/><w:lvlJc w:val="left"/>'
                f'<w:pPr><w:ind w:left="{454 * (i + 1)}" w:hanging="300"/></w:pPr></w:lvl>'
            )

        abstract = (
            '<w:abstractNum w:abstractNumId="0"><w:multiLevelType w:val="hybridMultilevel"/>'
            + "".join(level(i, "bullet", b) for i, b in enumerate(bullets))
            + '</w:abstractNum><w:abstractNum w:abstractNumId="1"><w:multiLevelType w:val="hybridMultilevel"/>'
            + "".join(level(i, f, t) for i, (f, t) in enumerate(formats))
            + "</w:abstractNum>"
        )
        nums = '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>'
        for num_id, abstract_id, start in self.numbering:
            nums += (
                f'<w:num w:numId="{num_id}"><w:abstractNumId w:val="{abstract_id}"/>'
                + "".join(
                    f'<w:lvlOverride w:ilvl="{i}"><w:startOverride w:val="{start if i == 0 else 1}"/></w:lvlOverride>'
                    for i in range(4)
                )
                + "</w:num>"
            )
        return f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:numbering {NS}>{abstract}{nums}</w:numbering>'

    def build(self) -> dict[str, bytes]:
        p = self.p
        # the body first, so hyperlinks, images and lists register their parts
        main = self.front() + "".join(self.block(b) for b in p.body) + self.signoff()
        styles = self.rel(f"{REL}/styles", "styles.xml")
        numbering = self.rel(f"{REL}/numbering", "numbering.xml")
        settings = self.rel(f"{REL}/settings", "settings.xml")
        h_default = self.rel(f"{REL}/header", "header1.xml")
        h_first = self.rel(f"{REL}/header", "header2.xml")
        f_default = self.rel(f"{REL}/footer", "footer1.xml")
        f_first = self.rel(f"{REL}/footer", "footer2.xml")
        del styles, numbering, settings
        orient = ' w:orient="landscape"' if p.landscape else ""
        sect = (
            f'<w:sectPr><w:headerReference w:type="default" r:id="{h_default}"/>'
            f'<w:headerReference w:type="first" r:id="{h_first}"/>'
            f'<w:footerReference w:type="default" r:id="{f_default}"/>'
            f'<w:footerReference w:type="first" r:id="{f_first}"/>'
            f'<w:pgSz w:w="{self.page_w}" w:h="{self.page_h}"{orient}/>'
            f'<w:pgMar w:top="{MARGIN}" w:right="{MARGIN}" w:bottom="{MARGIN}" w:left="{MARGIN}" '
            'w:header="567" w:footer="567" w:gutter="0"/><w:cols w:space="708"/>'
            '<w:titlePg/><w:docGrid w:linePitch="360"/></w:sectPr>'
        )
        document = f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {NS}><w:body>{main}{sect}</w:body></w:document>'
        cover = p.opts.layout in COVER_TYPES
        xml_head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        rels = "".join(
            f'<Relationship Id="{rid}" Type="{kind}" Target="{x(target)}"'
            + (' TargetMode="External"' if external else "")
            + "/>"
            for rid, kind, target, external in self.rels
        )
        lang = "th-TH" if p.opts.lang == "th" else "en-US"
        settings_xml = (
            f'{xml_head}<w:settings {NS}><w:defaultTabStop w:val="708"/>'
            '<w:characterSpacingControl w:val="doNotCompress"/>'
            '<w:themeFontLang w:val="en-US" w:bidi="th-TH"/></w:settings>'
        )
        created = p.doc.meta_str("date", "updated", "created")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", created):
            created = time.strftime("%Y-%m-%d", time.gmtime())
        creator = (
            p.doc.meta_str("author", "prepared_by", "owner")
            or p.opts.brand
            or "plain-writing"
        )
        core = (
            f'{xml_head}<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
            'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            f"<dc:title>{x(p.title)}</dc:title><dc:creator>{x(creator)}</dc:creator>"
            f"<dc:language>{lang}</dc:language>"
            f'<dcterms:created xsi:type="dcterms:W3CDTF">{created}T00:00:00Z</dcterms:created>'
            f'<dcterms:modified xsi:type="dcterms:W3CDTF">{created}T00:00:00Z</dcterms:modified>'
            "</cp:coreProperties>"
        )
        app = (
            f'{xml_head}<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
            "<Application>plain-writing export_doc</Application></Properties>"
        )
        types = (
            f'{xml_head}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Default Extension="png" ContentType="image/png"/>'
            '<Default Extension="jpeg" ContentType="image/jpeg"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
            '<Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>'
            '<Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/>'
            + "".join(
                f'<Override PartName="/word/{part}.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.{kind}+xml"/>'
                for part, kind in (
                    ("header1", "header"),
                    ("header2", "header"),
                    ("footer1", "footer"),
                    ("footer2", "footer"),
                )
            )
            + '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
            '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>'
            "</Types>"
        )
        root_rels = (
            f'{xml_head}<Relationships xmlns="{PKG_REL}">'
            f'<Relationship Id="rId1" Type="{REL}/officeDocument" Target="word/document.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
            f'<Relationship Id="rId3" Type="{REL}/extended-properties" Target="docProps/app.xml"/>'
            "</Relationships>"
        )
        parts = {
            "[Content_Types].xml": types,
            "_rels/.rels": root_rels,
            "docProps/core.xml": core,
            "docProps/app.xml": app,
            "word/document.xml": document,
            "word/styles.xml": self.styles_xml(),
            "word/numbering.xml": self.numbering_xml(),
            "word/settings.xml": settings_xml,
            "word/header1.xml": xml_head + self.header_xml(empty=False),
            "word/header2.xml": xml_head + self.header_xml(empty=True),
            "word/footer1.xml": xml_head + self.footer_xml(empty=False),
            "word/footer2.xml": xml_head + self.footer_xml(empty=cover),
            "word/_rels/document.xml.rels": f'{xml_head}<Relationships xmlns="{PKG_REL}">{rels}</Relationships>',
        }
        files = {name: text.encode("utf-8") for name, text in parts.items()}
        for name, data in self.media:
            files[f"word/media/{name}"] = data
        return files


def write_docx(p: Prepared, out: Path) -> None:
    files = DocxWriter(p).build()
    for name, data in files.items():
        if name.endswith((".xml", ".rels")):
            ElementTree.fromstring(data)  # a broken part fails here, not in Word
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            info = zipfile.ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)


# --- Command line --------------------------------------------------------------


def build_options(doc: Document, args: argparse.Namespace, source: Path) -> Options:
    layout, check_type = resolve_types(doc, args.doc_type)
    brand = args.brand if args.brand is not None else doc.meta_str("brand")
    kit = brand_kit.find(brand)
    color = args.color or doc.meta_str("color") or (kit.color if kit else DEFAULT_COLOR)
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        raise ValueError(f"color must look like #1f4e79, got {color!r}")
    # A colour chosen for this document also replaces the kit's decoration colour.
    accent = kit.accent if kit and color == kit.color else color
    if kit:
        brand = kit.name
    footer = (
        args.footer
        if args.footer is not None
        else (doc.meta_str("footer") or (kit.footer if kit else brand))
    )
    lang = doc.meta_str("lang", "language").lower()[:2]
    if lang not in LABELS:
        lang = language(doc.title + "\n" + block_text(doc.blocks))
    font_dir = Path(args.font_dir) if args.font_dir else None
    logo = (
        find_logo(args.logo, Path.cwd())
        if args.logo
        else find_logo(doc.meta_str("logo"), source.resolve().parent)
    )
    logo_docx = None
    if kit and not logo and kit.logo:
        logo = find_logo(str(kit.logo), Path.cwd())
        logo_docx = kit.logo_docx
    return Options(
        layout,
        check_type,
        brand,
        color.lower(),
        footer,
        lang,
        font_dir,
        source.parent,
        logo,
        kit,
        logo_docx,
        accent.lower(),
    )


def check_visual_words(doc: Document, report: check_writing.Report, kind: str) -> None:
    """The writing checker skips fenced blocks; look for leftovers in cards and charts."""
    text = "\n".join(
        doc_charts.words(b) for b in doc.blocks if isinstance(b, (Kpi, Chart))
    )
    found: list[check_writing.Finding] = []
    check_writing.check_ready(check_writing.split_lines(text), found, kind)
    for finding in found:
        finding.line = 0
    if found:
        report.findings[:0] = found
        report.verdict = "revise"
        lost = len(found) * check_writing.SEVERITY_WEIGHT["high"]
        report.score = max(0, report.score - lost)


def export(args: argparse.Namespace) -> tuple[int, dict[str, object]]:
    source = Path(args.source)
    text = source.read_text(encoding="utf-8")
    doc = parse_document(text)
    opts = build_options(doc, args, source)
    result: dict[str, object] = {
        "source": str(source),
        "layout": opts.layout,
        "language": opts.lang,
        "brand_kit": opts.kit.id if opts.kit else None,
        "outputs": [],
    }
    pictures: list[Image] = []
    if opts.layout in doc_business.TYPES:
        doc_business.validate(
            doc, doc.blocks, opts.layout, opts.lang, opts.check_type == "template"
        )
        if opts.check_type != "template":
            pictures = [block for block in doc.blocks if isinstance(block, Image)]
        for block in pictures:
            path = image_path(block, source.parent)
            if not path or not path.stat().st_size:
                raise ValueError(f"picture not found or empty: {block.src}")
    report = check_writing.check_text(text, opts.check_type, str(source))
    check_visual_words(doc, report, opts.check_type)
    result["check"] = {
        "type": opts.check_type,
        "score": report.score,
        "verdict": report.verdict,
        "high": sum(1 for f in report.findings if f.severity == "high"),
    }
    high = [f for f in report.findings if f.severity == "high"]
    if not args.json:
        print(check_writing.render_text(report))
    if high and not args.force:
        result["blocked"] = True
        return 1, result
    opts.fields_left = any(f.rule == "placeholder" for f in high)
    prepared = prepare(doc, opts)
    out_dir = Path(args.out) if args.out else source.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = args.name or source.stem
    outputs: list[dict[str, object]] = []
    code = 0
    for fmt in [f.strip().lower() for f in args.to.split(",") if f.strip()]:
        target = out_dir / f"{stem}.{fmt}"
        try:
            if fmt == "docx":
                for block in pictures:
                    path = image_path(block, source.parent)
                    if not path or not image_size(path.read_bytes()):
                        raise RuntimeError(f"Word needs a PNG or JPEG: {block.src}")
                write_docx(prepared, target)
                recheck = check_writing.check_text(
                    check_writing.read_docx(target), opts.check_type, str(target)
                )
                outputs.append(
                    {
                        "format": "docx",
                        "path": str(target),
                        "bytes": target.stat().st_size,
                        "check_score": recheck.score,
                    }
                )
            elif fmt == "pdf":
                page = render_html(prepared)
                if args.keep_html:
                    target.with_suffix(".html").write_text(page, encoding="utf-8")
                pages = write_pdf(
                    page, target, "mermaid" in page and 'class="mermaid"' in page
                )
                layout = check_pdf.check_export(
                    page,
                    target,
                    find_chrome() or "",
                    257 if prepared.landscape else 170,
                    args.check_links,
                )
                if layout.blocking and code == 0:
                    code = 4
                outputs.append(
                    {
                        "format": "pdf",
                        "path": str(target),
                        "bytes": target.stat().st_size,
                        "pages": pages,
                        "layout": layout.as_dict(),
                    }
                )
            elif fmt == "html":
                target.write_text(render_html(prepared), encoding="utf-8")
                outputs.append(
                    {
                        "format": "html",
                        "path": str(target),
                        "bytes": target.stat().st_size,
                    }
                )
            else:
                raise ValueError(f"unknown format {fmt!r}; use pdf, docx or html")
        except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
            outputs.append({"format": fmt, "error": str(exc)})
            code = 3
    result["outputs"] = outputs
    return code, result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Export a Markdown document or template to DOCX and PDF, laid out by type."
    )
    parser.add_argument("source", help="Markdown file (frontmatter optional)")
    parser.add_argument("--to", default="pdf,docx", help="comma list: pdf, docx, html")
    parser.add_argument("--out", help="output folder (default: next to the source)")
    parser.add_argument("--name", help="output file name without extension")
    parser.add_argument(
        "--type",
        dest="doc_type",
        choices=LAYOUT_TYPES,
        help="layout; default from frontmatter doc_type/type",
    )
    parser.add_argument(
        "--brand",
        help="brand kit (see brand_kit.py), or a plain brand line for the cover and footer",
    )
    parser.add_argument(
        "--logo", help="PNG, JPEG or SVG logo for the cover and the page header"
    )
    parser.add_argument(
        "--check-links",
        action="store_true",
        help="also open every web link in the PDF to see that it answers",
    )
    parser.add_argument("--color", help="brand colour, e.g. #1f4e79")
    parser.add_argument("--footer", help="footer text (default: the brand)")
    parser.add_argument(
        "--font-dir",
        help="folder with Sarabun-Regular.ttf and Sarabun-Bold.ttf for the PDF",
    )
    parser.add_argument(
        "--force", action="store_true", help="export even with high findings"
    )
    parser.add_argument(
        "--keep-html",
        action="store_true",
        help="also keep the HTML the PDF was printed from",
    )
    parser.add_argument("--json", action="store_true", help="print a JSON summary")
    args = parser.parse_args(argv)
    try:
        code, result = export(args)
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return code
    if result.get("blocked"):
        print("\nยังไม่ส่งออก: แก้จุด [ต้องแก้] ก่อน หรือใส่ --force ถ้าตั้งใจส่งทั้งที่ยังมีจุดนี้")
        return code
    if result["brand_kit"]:
        print(f"\nชุดแบรนด์: {result['brand_kit']}")
    outputs = result["outputs"]
    assert isinstance(outputs, list)
    for item in outputs:
        if "error" in item:
            print(f"\n{item['format']}: ทำไม่สำเร็จ ({item['error']})")
        else:
            extra = f", {item['pages']} หน้า" if "pages" in item else ""
            print(
                f"\n{item['format']}: {item['path']} ({round(int(item['bytes']) / 1024)} KB{extra})"
            )
            if "layout" in item:
                print(check_pdf.render_text(item["layout"]))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
