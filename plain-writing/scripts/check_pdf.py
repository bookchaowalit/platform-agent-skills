#!/usr/bin/env python3
"""Check how an exported PDF looks before it goes to anyone.

export_doc.py runs this by itself after it writes a PDF. Two looks:

  the page in a browser   content wider than the page, cards and cells that
                          spill, missing or blurry pictures, dead jumps inside
                          the document, chart labels that are cut or overlap
  the PDF file            blank and nearly blank pages, fonts not embedded,
                          file size, title

    python3 check_pdf.py report.pdf                  # the file checks only
    python3 check_pdf.py report.pdf --check-links    # also open each web link

It does not judge taste, colours or whether the numbers are right: look at the
pages too. Standard library only. Exit codes: 0 nothing to fix, 1 a problem to
fix before sending, 2 usage or read error.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zlib
from dataclasses import asdict, dataclass, field
from pathlib import Path

MAX_MB = 10
SPARSE_GLYPHS = 60  # about one line of text on a page of its own
SEVERITY_TH = {"high": "ต้องแก้", "medium": "ควรดู"}


class PdfReadError(ValueError):
    """The file cannot be read, so nothing can be said about it."""


@dataclass
class Finding:
    rule: str
    severity: str
    message: str
    where: str = ""


@dataclass
class LayoutReport:
    findings: list[Finding] = field(default_factory=list)
    pages: int = 0
    links: list[str] = field(default_factory=list)
    links_opened: bool = False
    page_view: bool = False  # the browser look ran too

    @property
    def blocking(self) -> bool:
        return any(f.severity == "high" for f in self.findings)

    def as_dict(self) -> dict[str, object]:
        return {**asdict(self), "ok": not self.blocking}


# --- The page in a browser -------------------------------------------------------

PROBE = """
<style>html,body{width:%(width)smm!important}</style>
<script>
addEventListener('load', async () => {
  await document.fonts.ready;
  if (document.querySelector('pre.mermaid')) await new Promise(r => setTimeout(r, 3000));
  const out = [], add = (rule, severity, where) => out.push({rule, severity, where: (where || '').trim().slice(0, 80)});
  const page = document.body.getBoundingClientRect();
  const name = e => e.innerText || e.textContent || e.getAttribute('alt') || e.tagName;
  const wide = [];
  for (const e of document.body.querySelectorAll('*')) {
    if (e.closest('svg') && e.tagName.toLowerCase() !== 'svg') continue;
    const r = e.getBoundingClientRect();
    if (!r.width || !r.height) continue;
    const spills = r.right > page.right + 2 || r.left < page.left - 2;
    const inner = getComputedStyle(e).display !== 'inline' && e.scrollWidth > e.clientWidth + 2 && e.clientWidth > 0;
    if (spills || inner) wide.push(e);
  }
  for (const e of wide) if (!wide.some(o => o !== e && e.contains(o))) add('overflow', 'high', name(e));
  for (const img of document.images) {
    if (!img.naturalWidth) { add('image-missing', 'high', img.alt || img.src.split('/').pop()); continue; }
    const dpi = img.naturalWidth / (img.getBoundingClientRect().width / 96);
    if (!/\\.svg$|^data:image\\/svg/i.test(img.src) && dpi < 110) add('image-blurry', 'medium', (img.alt || img.src.split('/').pop()) + ' (' + Math.round(dpi) + ' dpi)');
  }
  for (const p of document.querySelectorAll('p.missing')) add('image-missing', 'high', p.innerText);
  for (const a of document.querySelectorAll('a[href^="#"]:not([href="#"])')) {
    let id = a.getAttribute('href').slice(1);
    try { id = decodeURIComponent(id); } catch (_) {}
    if (!document.getElementById(id)) add('dead-jump', 'high', a.innerText);
  }
  for (const p of document.querySelectorAll('pre.mermaid')) {
    if (!p.querySelector('svg') || /syntax error/i.test(p.textContent)) add('diagram-missing', 'high', p.textContent);
  }
  for (const svg of document.querySelectorAll('svg.chart-svg')) {
    const box = svg.getBoundingClientRect();
    const texts = [...svg.querySelectorAll('text')].map(t => [t.textContent, t.getBoundingClientRect()]);
    texts.forEach(([label, a], i) => {
      if (a.left < box.left - 1 || a.right > box.right + 1 || a.top < box.top - 1 || a.bottom > box.bottom + 1) add('chart-label-cut', 'high', label);
      for (const [other, b] of texts.slice(i + 1)) {
        const x = Math.min(a.right, b.right) - Math.max(a.left, b.left), y = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
        if (x > 1 && y > Math.min(a.height, b.height) * 0.35) add('chart-label-overlap', 'high', label + ' / ' + other);
      }
    });
  }
  const pre = document.createElement('pre');
  pre.id = 'layout-findings';
  pre.textContent = JSON.stringify(out);
  document.body.append(pre);
});
</script></body>"""

MESSAGES = {
    "overflow": "เนื้อหากว้างเกินหน้ากระดาษหรือเกินกรอบ",
    "image-missing": "ภาพไม่ขึ้น",
    "image-blurry": "ภาพเล็กเกินไป พิมพ์แล้วอาจเบลอ",
    "dead-jump": "ลิงก์ในเอกสารชี้ไปหัวข้อที่ไม่มี",
    "diagram-missing": "แผนภาพวาดไม่ขึ้น",
    "chart-label-cut": "ตัวหนังสือในกราฟถูกตัดขอบ",
    "chart-label-overlap": "ตัวหนังสือในกราฟทับกัน",
}


def look_at_page(page: str, chrome: str, width_mm: int) -> list[Finding]:
    """Open the print page at paper width and measure what is on it."""
    head, body_end, tail = page.rpartition("</body>")
    failed = Finding("not-checked", "high", "เปิดหน้าเพื่อตรวจไม่สำเร็จ ให้ดูทุกหน้าเองก่อนส่ง")
    if not body_end or not chrome:
        return [failed]
    slow = 'class="mermaid"' in page
    with tempfile.TemporaryDirectory(prefix="check-pdf-") as tmp:
        source = Path(tmp) / "page.html"
        source.write_text(head + PROBE % {"width": width_mm} + tail, encoding="utf-8")
        cmd = [
            chrome,
            "--headless",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            "--no-first-run",
            "--no-default-browser-check",
            "--window-size=1400,1000",
            f"--user-data-dir={Path(tmp) / 'profile'}",
            f"--virtual-time-budget={20000 if slow else 5000}",
            "--dump-dom",
            source.as_uri(),
        ]
        try:
            result = subprocess.run(
                cmd, capture_output=True, encoding="utf-8", timeout=120, check=False
            )
        except (OSError, subprocess.SubprocessError, UnicodeDecodeError):
            return [failed]
    match = re.search(
        r'<pre id="layout-findings">(.*?)</pre>', result.stdout, re.DOTALL
    )
    if not match:
        return [failed]
    return [
        Finding(item["rule"], item["severity"], MESSAGES[item["rule"]], item["where"])
        for item in json.loads(html.unescape(match.group(1)))
    ]


# --- The PDF file ------------------------------------------------------------------


def _inflate(body: bytes) -> bytes:
    start = re.search(rb"stream\r?\n", body)
    if not start:
        return b""
    raw = body[start.end() :]
    if b"/FlateDecode" not in body[: start.start()]:
        return raw.rpartition(b"endstream")[0]
    try:
        return zlib.decompressobj().decompress(raw)
    except zlib.error as exc:
        raise PdfReadError(f"broken stream: {exc}") from exc


def read_objects(data: bytes) -> dict[int, bytes]:
    if not data.startswith(b"%PDF"):
        raise PdfReadError("not a PDF file")
    if re.search(rb"/Encrypt\s+\d+\s+\d+\s+R", data):
        raise PdfReadError("the PDF is locked with a password")
    objects = {
        int(m.group(1)): m.group(2)
        for m in re.finditer(
            rb"(?<!\d)(\d+)\s+\d+\s+obj\b(.*?)\bendobj", data, re.DOTALL
        )
    }
    for body in list(objects.values()):  # objects packed in streams (PDF 1.5)
        if not re.search(rb"/Type\s*/ObjStm", body[:400]):
            continue
        first = re.search(rb"/First\s+(\d+)", body)
        if not first:
            continue
        text, offset = _inflate(body), int(first.group(1))
        index = [int(n) for n in text[:offset].split()]
        starts = [*index[1::2], len(text) - offset]
        for k, number in enumerate(index[::2]):
            objects[number] = text[offset + starts[k] : offset + starts[k + 1]]
    return objects


def page_content(page: bytes, objects: dict[int, bytes]) -> bytes:
    ref = re.search(rb"/Contents\s*(\[[^\]]*\]|\d+\s+\d+\s+R)", page)
    if not ref:
        return b""
    listed = ref.group(1)
    target = re.match(rb"\d+", listed)
    if target and (held := objects.get(int(target.group()), b"")).strip()[:1] == b"[":
        listed = held  # the list of streams is an object of its own
    numbers = re.findall(rb"(\d+)\s+\d+\s+R", listed)
    return b"\n".join(_inflate(objects.get(int(n), b"")) for n in numbers)


def pages_in_order(objects: dict[int, bytes], catalog: int) -> list[bytes]:
    """Follow the page tree; fall back to file order when it cannot be read."""
    is_page = re.compile(rb"/Type\s*/Page(?![A-Za-z])")
    tree = re.search(rb"/Pages\s+(\d+)\s+\d+\s+R", objects.get(catalog, b""))
    root = int(tree.group(1)) if tree else 0
    found: list[int] = []
    seen: set[int] = set()
    todo = [root]
    while todo:
        number = todo.pop()
        body = objects.get(number, b"")
        if number in seen:
            continue
        seen.add(number)
        if is_page.search(body):
            found.append(number)
        elif kids := re.search(rb"/Kids\s*\[([^\]]*)\]", body):
            refs = re.findall(rb"(\d+)\s+\d+\s+R", kids.group(1))
            todo.extend(int(n) for n in reversed(refs))
    every = [n for n, b in objects.items() if is_page.search(b)]
    return [objects[n] for n in (found or every)]


def web_links(objects: dict[int, bytes]) -> list[str]:
    urls = []
    for body in objects.values():
        for text, digits in re.findall(
            rb"/URI\s*(?:\(((?:\\.|[^\\()])*)\)|<([0-9A-Fa-f\s]+)>)", body
        ):
            raw = re.sub(rb"\\([()\\])", rb"\1", text)
            if digits:
                even = re.sub(rb"\s", b"", digits)
                raw = bytes.fromhex((even + b"0" * (len(even) % 2)).decode("ascii"))
            urls.append(raw.decode("latin-1"))
    return sorted({u for u in urls if u.lower().startswith(("http://", "https://"))})


def loose_fonts(objects: dict[int, bytes]) -> set[str]:
    """Fonts the file only names, so another machine may show a different one."""
    loose = set()
    for body in objects.values():
        described = re.search(rb"/Type\s*/FontDescriptor", body)
        simple = re.search(rb"/Type\s*/Font\b", body) and re.search(
            rb"/Subtype\s*/(Type1|TrueType|MMType1)\b", body
        )
        if (described and b"/FontFile" not in body) or (
            simple and b"/FontDescriptor" not in body
        ):
            name = re.search(rb"/(?:FontName|BaseFont)\s*/([^\s/<>\[\]]+)", body)
            loose.add(name.group(1).decode("latin-1") if name else "?")
    return loose


def _literal_pattern() -> bytes:
    """(text) as PDF writes it: escapes, and brackets in pairs, three deep."""
    inner = rb"(?:\\.|[^\\()])*"
    for _ in range(3):
        inner = rb"(?:\\.|[^\\()]|\(" + inner + rb"\))*"
    return rb"\(" + inner + rb"\)"


# (text), a comment, or a picture written inside the page (BI ... ID ... EI)
TEXT_OR_NOISE = re.compile(
    rb"("
    + _literal_pattern()
    + rb")|%[^\r\n]*|(?<!\S)BI\s[^()]{0,2000}?\sID\s.*?\sEI(?!\S)",
    re.DOTALL,
)


def glyph_codes(content: bytes) -> bytes:
    """Write (abc) as <...> with four digits a letter; drop comments and pictures."""

    def plain(match: re.Match[bytes]) -> bytes:
        if not match.group(1):
            return b""
        letters = re.sub(
            rb"\\(?:[0-7]{1,3}|.)", b"x", match.group(1)[1:-1], flags=re.DOTALL
        )
        return b"<" + b"0001" * len(letters) + b">"

    return TEXT_OR_NOISE.sub(plain, content)


def printed(content: bytes) -> list[bytes]:
    """The codes a page prints: <0047> Tj, (abc) Tj and arrays of both."""
    shown = re.findall(rb"(<[0-9A-Fa-f\s]*>|\[[^\]]*\])\s*T[jJ]", glyph_codes(content))
    return [h for s in shown for h in re.findall(rb"<([0-9A-Fa-f]+)>", s)]


def _glyphs(content: bytes) -> int:
    return sum(len(h) // 4 or 1 for h in printed(content))


def look_at_file(data: bytes) -> LayoutReport:
    objects = read_objects(data)
    # The last trailer counts: a PDF that was edited keeps its older ones.
    roots = re.findall(rb"/Root\s+(\d+)\s+\d+\s+R", data)
    pages = pages_in_order(objects, int(roots[-1]) if roots else 0)
    if not pages:
        raise PdfReadError("no pages found")
    report = LayoutReport(pages=len(pages))
    add = report.findings.append
    # Chrome marks the body of a page (MCID) and leaves the header and footer unmarked.
    tagged = bool(re.search(rb"/StructTreeRoot", b"".join(objects.values())))
    contents = [page_content(page, objects) for page in pages]
    pictures = [set(re.findall(rb"/(\S+)\s+Do\b", c)) for c in contents]
    for number, content in enumerate(contents, 1):
        body = content
        if tagged:
            marked = re.search(rb"/MCID\b", content)
            body = content[marked.start() :] if marked else b""
        # A picture without a caption is unmarked too; one that other pages
        # repeat is the logo in the header, not content.
        others = set().union(*pictures[: number - 1], *pictures[number:])
        if re.search(rb"/\S+\s+Do\b|/Figure\b", body) or pictures[number - 1] - others:
            continue
        glyphs = _glyphs(body)
        painted = not tagged and re.search(
            rb"(?:^|\s)(?:f\*?|F|S|s|B\*?|b\*?|sh|EI)(?=\s|$)", body
        )
        if painted and not glyphs:
            add(
                Finding(
                    "no-words",
                    "medium",
                    "หน้านี้มีแต่ภาพวาดหรือสีพื้น ไม่มีตัวหนังสือ ลองเปิดดู",
                    f"หน้า {number}",
                )
            )
        elif not glyphs:
            add(Finding("blank-page", "high", "หน้าว่าง ไม่มีเนื้อหา", f"หน้า {number}"))
        elif number > 1 and glyphs < SPARSE_GLYPHS:
            add(
                Finding(
                    "sparse-page",
                    "medium",
                    "หน้านี้แทบไม่มีเนื้อหา ลองย่อข้อความหรือย้ายจุดขึ้นหน้าใหม่",
                    f"หน้า {number}",
                )
            )
    for number, content in enumerate(contents, 1):
        # glyph 0 is the empty box a font draws for a letter it does not have
        if any(
            b"0000" in {h[i : i + 4] for i in range(0, len(h), 4)}
            for h in printed(content)
        ):
            add(
                Finding(
                    "missing-letter",
                    "high",
                    "มีตัวอักษรที่ฟอนต์แสดงไม่ได้ (เป็นกล่องว่าง) ลง Sarabun หรือใช้ --font-dir",
                    f"หน้า {number}",
                )
            )
    for name in sorted(loose_fonts(objects)):
        add(
            Finding(
                "font-not-embedded",
                "high",
                "ไม่ได้ฝังฟอนต์ เครื่องอื่นอาจเห็นเป็นฟอนต์อื่น",
                name,
            )
        )
    size = len(data) / 1024 / 1024
    if size > MAX_MB:
        add(Finding("big-file", "medium", "ไฟล์ใหญ่ อาจแนบอีเมลไม่ได้", f"{size:.1f} MB"))
    info = re.search(rb"/Info\s+(\d+)\s+\d+\s+R", data)
    about = objects.get(int(info.group(1)), b"") if info else b""
    if not re.search(rb"/Title\s*(?:\([^)]|<[0-9A-Fa-f])", about):
        add(Finding("no-title", "medium", "ไฟล์ไม่มีชื่อเรื่องในข้อมูลไฟล์"))
    report.links = web_links(objects)
    return report


def web_opener() -> urllib.request.OpenerDirector:
    """Opens web addresses only: no file:, ftp: or data:, also after a redirect."""
    opener = urllib.request.OpenerDirector()
    for handler in (
        urllib.request.HTTPHandler,
        urllib.request.HTTPSHandler,
        urllib.request.HTTPRedirectHandler,
        urllib.request.HTTPDefaultErrorHandler,
        urllib.request.HTTPErrorProcessor,
        urllib.request.UnknownHandler,
    ):
        opener.add_handler(handler())
    return opener


def open_links(report: LayoutReport) -> None:
    report.links_opened = True
    opener = web_opener()
    for url in report.links:
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with opener.open(request, timeout=15):
                continue
        except urllib.error.HTTPError as exc:
            gone = exc.code in (404, 410)
            detail = f"{url} ({exc.code})"
        except (OSError, ValueError) as exc:
            gone = False
            detail = f"{url} ({exc})"
        report.findings.append(
            Finding(
                "dead-link" if gone else "link-unsure",
                "high" if gone else "medium",
                "ลิงก์เสีย" if gone else "เปิดลิงก์เพื่อตรวจไม่ได้ ลองกดเอง",
                detail,
            )
        )


def check_export(
    page: str, pdf: Path, chrome: str, width_mm: int, links: bool = False
) -> LayoutReport:
    """Both looks, for a PDF that was just printed from `page`."""
    try:
        report = look_at_file(pdf.read_bytes())
    except PdfReadError as exc:
        report = LayoutReport([Finding("not-checked", "high", f"อ่าน PDF ไม่ได้: {exc}")])
    report.findings[:0] = look_at_page(page, chrome, width_mm)
    report.page_view = True
    if links:
        open_links(report)
    return report


def render_text(report: dict[str, object]) -> str:
    findings = report["findings"]
    links = report["links"]
    assert isinstance(findings, list)
    assert isinstance(links, list)
    out = ["ตรวจหน้าตา: ผ่าน" if not findings else f"ตรวจหน้าตา: พบ {len(findings)} จุด"]
    for f in findings:
        where = f" ({f['where']})" if f["where"] else ""
        out.append(f"  [{SEVERITY_TH[f['severity']]}] {f['message']}{where}")
    if not report["page_view"]:
        out.append("  ตรวจเฉพาะตัวไฟล์ ยังไม่ได้ตรวจข้อความล้นกรอบหรือทับกัน")
    if links and not report["links_opened"]:
        out.append(f"  ยังไม่ได้ลองเปิดลิงก์เว็บ {len(links)} ลิงก์ (ใส่ --check-links)")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check a PDF before it is sent.")
    parser.add_argument("pdf")
    parser.add_argument("--check-links", action="store_true", help="open each web link")
    parser.add_argument("--json", action="store_true", help="print a JSON report")
    args = parser.parse_args(argv)
    try:
        report = look_at_file(Path(args.pdf).read_bytes())
    except (OSError, PdfReadError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.check_links:
        open_links(report)
    data = report.as_dict()
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        print(f"{args.pdf}: {report.pages} หน้า")
        print(render_text(data))
    return 1 if report.blocking else 0


if __name__ == "__main__":
    raise SystemExit(main())
