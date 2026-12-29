"""Tests for logos, number cards, charts and the PDF layout checker (PDF parts need a browser)."""

from __future__ import annotations

import io
import json
import struct
import sys
import tempfile
import unicodedata
import unittest
import zipfile
import zlib
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plain-writing" / "scripts"))

import check_pdf
import doc_charts
import doc_model
import export_doc

LABELS = export_doc.LABELS["en"]
SVG_LOGO = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 90 30"><rect width="90" height="30"/></svg>'


def png(width: int, height: int) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        crc = struct.pack(">I", zlib.crc32(kind + data))
        return struct.pack(">I", len(data)) + kind + data + crc

    raw = (b"\x00" + b"\x20\x60\x90" * width) * height
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


def chart(settings: str, *rows: str) -> str:
    cells = rows[0].count("|") - 1
    return "\n".join([settings, rows[0], "|" + "---|" * cells, *rows[1:]])


BARS = chart(
    "type: bar\ntitle: Clicks", "| Page | Clicks |", "| Home | 1,200 |", "| Shop | - |"
)
STRESS = [
    chart(
        "type: line\ntitle: Three lines that end together\nmark: d5 | A long remark that starts close to the right edge",
        "| Day | One | Two | Three |",
        "| d1 | 10 | 12 | -4 |",
        "| d2 | 11 | - | 3 |",
        "| d3 | 12 | 13 | 8 |",
        "| d4 | 12 | 13 | 12 |",
        "| d5 | 12.5 | 13 | 12 |",
    ),
    chart(
        "type: line\ntitle: One flat line",
        "| วัน | คลิก |",
        *[f"| {d} ธันวาคม 2026 | 5 |" for d in range(1, 32)],
    ),
    chart(
        "type: line\ntitle: Lowest first, highest last",
        "| m | v |",
        "| ม.ค. | 0 |",
        "| ก.พ. | 1,000,000 |",
        "| มี.ค. | 2,500,000 |",
    ),
    chart(
        "type: bar\ntitle: ชื่อยาวมาก",
        "| คำค้น | ก่อน | หลัง | ล่าสุด |",
        "| ร้านรับซื้อนาฬิกาแบรนด์เนมมือสองทุกยี่ห้อที่อยู่ใกล้ฉันและเปิดวันอาทิตย์ | 12 | 1,234,567 | 0 |",
        "| สั้น | 3 | 0.5 | 900,000 |",
    ),
    chart(
        "type: column\ntitle: Months",
        "| m | 2025 | 2026 |",
        *[
            f"| {m} | {n} | {n + 3} |"
            for n, m in enumerate(("Jan", "Feb", "Mar", "Apr", "May", "Jun"), 10)
        ],
    ),
]


def run(*argv: str) -> tuple[int, dict[str, object]]:
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = export_doc.main([*argv, "--json"])
    return code, json.loads(buffer.getvalue())


def layout(result: dict[str, object]) -> dict[str, object]:
    outputs = result["outputs"]
    assert isinstance(outputs, list)
    found = next(o["layout"] for o in outputs if o["format"] == "pdf")
    assert isinstance(found, dict)
    return found


def rules(result: dict[str, object]) -> list[str]:
    findings = layout(result)["findings"]
    assert isinstance(findings, list)
    return [f["rule"] for f in findings]


class ParseTests(unittest.TestCase):
    def test_kpi_cards(self) -> None:
        block = doc_model.parse_kpi(
            "623 | clicks | down 27% | bad\n17 of 33 | terms up\n"
        )
        self.assertEqual(block.cards[0].tone, "bad")
        self.assertEqual(block.cards[1].change, "")
        for wrong in (
            "623",
            " | label",
            "1 | a | b | great",
            "\n".join(["1 | a"] * 9),
            "",
        ):
            with self.subTest(wrong), self.assertRaises(ValueError):
                doc_model.parse_kpi(wrong)

    def test_chart_numbers_and_gaps(self) -> None:
        block = doc_model.parse_chart(BARS)
        self.assertEqual(block.values, [[1200.0], [None]])
        self.assertEqual(block.cells, [["1,200"], ["-"]])

    def test_wrong_charts_say_what_is_wrong(self) -> None:
        head = "| a | b |"
        cases = {
            "type": chart("title: t", head, "| x | 1 |"),
            "title": chart("type: bar", head, "| x | 1 |"),
            "setting": chart("type: bar\ntitle: t\ncolour: red", head, "| x | 1 |"),
            "not a number": chart("type: bar\ntitle: t", head, "| x | about 5 |"),
            "negative": chart("type: bar\ntitle: t", head, "| x | -5 |"),
            "empty": chart("type: bar\ntitle: t", head, "| x | - |"),
            "two rows": chart("type: line\ntitle: t", head, "| x | 1 |"),
            "cells": chart("type: bar\ntitle: t", head, "| x | 1 | 2 |"),
            "needs 2 cells": chart("type: bar\ntitle: t", head, "| x | 1 |") + "\nmore",
            "exactly two": chart(
                "type: bar\ntitle: t\ncompare: true", head, "| x | 1 |"
            ),
            "row name": chart(
                "type: line\ntitle: t\nmark: z | m", head, "| x | 1 |", "| y | 2 |"
            ),
        }
        for expected, text in cases.items():
            with self.subTest(expected), self.assertRaisesRegex(ValueError, expected):
                doc_model.parse_chart(text)

    def test_ticks_are_round_and_hold_zero(self) -> None:
        self.assertEqual(doc_charts.ticks(83, 144), [0, 50, 100, 150])
        self.assertEqual(doc_charts.ticks(0, 0), [0, 0.25, 0.5, 0.75, 1])
        low = doc_charts.ticks(-4, 13)
        self.assertLessEqual(low[0], -4)
        self.assertIn(0, low)

    def test_columns_that_do_not_fit_are_refused(self) -> None:
        rows = [f"| a long month name {n} | 1,000,000 | 2,000,000 |" for n in range(12)]
        block = doc_model.parse_chart(
            chart("type: column\ntitle: t", "| m | a | b |", *rows)
        )
        with self.assertRaisesRegex(ValueError, "type: bar"):
            doc_charts.chart_html(block, "#1f4e79", LABELS)

    def test_wide_values_and_a_table_without_outer_pipes(self) -> None:
        for text in (
            chart("type: column\ntitle: t", "| m | a | b |", "| Jan | 1,000 | 2,000 |"),
            chart("type: line\ntitle: t", "| m | a |", "| Jan | 0 |", "| Feb | 0 |"),
            chart(
                "type: column\ntitle: Jan",
                "| w | a |",
                *[f"| Week {n:02} | 1 |" for n in range(1, 13)],
            ),
            "type: bar\ntitle: t\nMonth | Count\n--- | ---\nJan | 1",
        ):
            block = doc_model.parse_chart(text)
            self.assertIn("Jan", doc_charts.chart_html(block, "#1f4e79", LABELS))

    def test_split_letters_are_as_wide_as_whole_ones(self) -> None:
        split = unicodedata.normalize("NFD", "한글")
        self.assertEqual(
            doc_charts.text_width(split, 10), doc_charts.text_width("한글", 10)
        )

    def test_full_width_names_that_cannot_fit_are_refused(self) -> None:
        rows = ["| 東京都千代田区 | 1 |" for _ in range(12)]
        block = doc_model.parse_chart(
            chart("type: column\ntitle: t", "| w | a |", *rows)
        )
        with self.assertRaises(ValueError):
            doc_charts.chart_html(block, "#1f4e79", LABELS)

    def test_text_is_escaped(self) -> None:
        block = doc_model.parse_chart(
            chart("type: bar\ntitle: A <b> & c", "| a | b |", "| <script> | 1 |")
        )
        drawn = doc_charts.chart_html(block, "#1f4e79", LABELS)
        self.assertNotIn("<script>", drawn)
        self.assertIn("A &lt;b&gt; &amp; c", drawn)


class ExportTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = Path(folder.name)

    def write(self, body: str, meta: str = "") -> str:
        path = self.out / "doc.md"
        path.write_text(f"---\ntitle: Test\n{meta}---\n\n{body}\n", encoding="utf-8")
        return str(path)

    def test_docx_carries_the_same_numbers_and_the_logo(self) -> None:
        (self.out / "logo.png").write_bytes(png(90, 30))
        source = self.write(
            f"```kpi\n623 | clicks | down 27%\n```\n\n```chart\n{BARS}\n```",
            "logo: logo.png\n",
        )
        code, result = run(source, "--to", "docx")
        self.assertEqual(code, 0, result)
        with zipfile.ZipFile(self.out / "doc.docx") as archive:
            document = archive.read("word/document.xml").decode("utf-8")
            self.assertIn("word/media/image1.png", archive.namelist())
        for text in ("623", "down 27%", "1,200", "Clicks"):
            self.assertIn(text, document)

    def test_missing_or_unreadable_logo_stops_the_export(self) -> None:
        (self.out / "bad.svg").write_text("<svg", encoding="utf-8")
        for name in ("none.png", "bad.svg", "logo.gif"):
            with self.subTest(name), redirect_stderr(io.StringIO()):
                self.assertEqual(
                    export_doc.main([self.write("Hello.", f"logo: {name}\n")]), 2
                )
        self.assertFalse((self.out / "doc.pdf").exists())

    def test_leftover_placeholder_in_a_card_stops_the_export(self) -> None:
        source = self.write("```kpi\nTBD | clicks\n```")
        code, result = run(source, "--to", "docx")
        self.assertEqual(code, 1, result)
        check = result["check"]
        assert isinstance(check, dict)
        self.assertLess(check["score"], 100)

    def test_logo_ratio(self) -> None:
        for text in (
            SVG_LOGO,
            '<svg xmlns="http://www.w3.org/2000/svg" width="90px" height="30px"/>',
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1.5e2 50"/>',
        ):
            path = self.out / "a.svg"
            path.write_text(text, encoding="utf-8")
            self.assertEqual(export_doc.logo_ratio(path), 3.0)


def latin(text: str) -> str:
    """Thai letters become n; the marks above and below take no room and go."""
    return "".join(
        ""
        if unicodedata.category(c) == "Mn"
        else "n"
        if "\u0e01" <= c <= "\u0e5b"
        else c
        for c in text
    )


@unittest.skipUnless(
    export_doc.find_chrome(), "no Chromium-based browser on this machine"
)
class LayoutTests(ExportTests):
    def pdf(self, body: str, meta: str = "") -> tuple[int, dict[str, object]]:
        return run(self.write(body, meta), "--to", "pdf")

    def look(self, body: str) -> list[str]:
        page = f"<!doctype html><html><head><meta charset='utf-8'></head><body>{body}</body></html>"
        chrome = export_doc.find_chrome() or ""
        return [f.rule for f in check_pdf.look_at_page(page, chrome, 170)]

    def test_hard_charts_pass_in_both_orientations(self) -> None:
        body = "\n\n".join(f"```chart\n{text}\n```" for text in STRESS)
        cards = "\n".join(
            f"{n},000,000 | ตัวชี้วัดชื่อยาวพอสมควรที่ {n} | ▲ {n}%" for n in range(1, 9)
        )
        body += f"\n\n```kpi\n{cards}\n```"
        for meta in ("", "orientation: landscape\n"):
            # The same charts in Latin letters: every machine has a font for these.
            code, result = self.pdf(latin(body), meta)
            self.assertEqual((code, rules(result)), (0, []))
            _, result = self.pdf(body, meta)
            found = set(rules(result))
            if "missing-letter" in found:
                # No Thai font (CI): empty boxes stand in for the letters, and
                # their width says nothing about where real labels end.
                found -= {"missing-letter", "chart-label-cut", "chart-label-overlap"}
            self.assertEqual(found, set())

    def test_blank_page_is_found(self) -> None:
        code, result = self.pdf(
            "One.\n\n<!-- pagebreak -->\n\n<!-- pagebreak -->\n\nTwo."
        )
        self.assertEqual(code, 4)
        self.assertIn("blank-page", rules(result))
        self.assertIn("sparse-page", rules(result))
        self.assertTrue((self.out / "doc.pdf").exists())

    def test_picture_problems_are_found(self) -> None:
        (self.out / "small.png").write_bytes(png(40, 20))
        code, result = self.pdf("Text.\n\n![gone](none.png)\n\n![small](small.png)")
        self.assertEqual(code, 4)
        self.assertEqual(sorted(set(rules(result))), ["image-blurry", "image-missing"])

    def test_a_blurry_picture_alone_does_not_block(self) -> None:
        (self.out / "soft.png").write_bytes(png(500, 300))
        (self.out / "sharp.png").write_bytes(png(1600, 300))
        code, result = self.pdf("Text.\n\n![soft](soft.png)\n\n![sharp](sharp.png)")
        self.assertEqual((code, rules(result)), (0, ["image-blurry"]))

    def test_page_with_only_a_chart_is_not_blank(self) -> None:
        code, result = self.pdf(f"Text.\n\n<!-- pagebreak -->\n\n```chart\n{BARS}\n```")
        self.assertEqual((code, rules(result)), (0, []))

    def test_page_with_only_a_picture_is_not_blank(self) -> None:
        (self.out / "a.png").write_bytes(png(600, 300))
        code, result = self.pdf("Text.\n\n<!-- pagebreak -->\n\n![](a.png)")
        self.assertEqual(code, 0, result)
        self.assertNotIn("blank-page", rules(result))

    def test_logo_in_the_header_does_not_hide_a_blank_page(self) -> None:
        (self.out / "logo.png").write_bytes(png(300, 100))
        body = "One.\n\n<!-- pagebreak -->\n\n<!-- pagebreak -->\n\nTwo."
        _, result = self.pdf(body, "logo: logo.png\ndoc_type: prd\n")
        self.assertIn("blank-page", rules(result))

    def test_browser_look_finds_each_problem(self) -> None:
        self.assertEqual(self.look("<p>fine <a href='#'>top</a></p>"), [])
        self.assertEqual(self.look("<div style='width:300mm'>wide</div>"), ["overflow"])
        self.assertEqual(
            self.look(
                "<div style='width:20mm;white-space:nowrap'>words that spill out of the box</div>"
            ),
            ["overflow"],
        )
        self.assertEqual(self.look("<a href='#nowhere'>go</a>"), ["dead-jump"])
        text = "<svg class='chart-svg' viewBox='0 0 200 100' width='200'>{}</svg>"
        self.assertEqual(
            self.look(
                text.format(
                    "<text x='10' y='50'>first</text><text x='12' y='52'>second</text>"
                )
            ),
            ["chart-label-overlap"],
        )
        self.assertEqual(
            self.look(text.format("<text x='190' y='50'>cut off</text>")),
            ["chart-label-cut"],
        )

    def test_no_browser_is_never_a_pass(self) -> None:
        found = check_pdf.look_at_page("<body></body>", "/no/such/browser", 170)
        self.assertEqual(
            [(f.rule, f.severity) for f in found], [("not-checked", "high")]
        )

    def test_web_links_are_listed_and_said_to_be_unopened(self) -> None:
        _, result = self.pdf(
            "See [the site](https://example.com/a).\n\nMore text here for the reader."
        )
        report = layout(result)
        self.assertEqual(report["links"], ["https://example.com/a"])
        self.assertFalse(report["links_opened"])
        self.assertIn("--check-links", check_pdf.render_text(report))

    def test_logo_in_the_running_header_only_after_the_cover(self) -> None:
        (self.out / "logo.svg").write_text(SVG_LOGO, encoding="utf-8")
        source = self.write("Body text.", "doc_type: prd\nlogo: logo.svg\n")
        code, result = run(source, "--to", "pdf,html")
        self.assertEqual(code, 0, result)
        page = (self.out / "doc.html").read_text(encoding="utf-8")
        self.assertIn("background:none", page)
        self.assertIn("no-repeat left center/18.0mm 6.0mm", page)


class FileTests(unittest.TestCase):
    def test_printed_letters_are_counted(self) -> None:
        for text, count in (
            (b"(100% (done)) Tj (Quarterly) Tj", 20),
            (b"[(a]b) -20 <00470048>] TJ", 5),
            (b"(a\\)b\\051) Tj", 4),
            (b"% (gone) Tj\n(kept) Tj", 4),
            (b"(open <0047> Tj", 1),
            (b"BI /W 1 ID !( EI (Caption) Tj BI /W 1 ID !) EI", 7),
        ):
            self.assertEqual(check_pdf._glyphs(text), count, text)

    def test_words_on_a_painted_page_count(self) -> None:
        for text, expected in (
            (b"BT (Quarterly report) Tj ET", False),
            (b"BT (100% done) Tj ET", False),
            (b"% (Quarterly report) Tj", True),
            (b"", True),
        ):
            data = (
                b"%PDF-1.7\n1 0 obj\n<</Type /Page /Contents 2 0 R>>\nendobj\n"
                b"2 0 obj\n<<>>stream\n0.9 g 0 0 612 792 re f\n"
                + text
                + b"\nendstream\nendobj\n"
            )
            found = [f.rule for f in check_pdf.look_at_file(data).findings]
            self.assertEqual("no-words" in found, expected)
            self.assertNotIn("blank-page", found)

    def test_letters_the_font_does_not_have(self) -> None:
        for text, expected in (
            (b"<00470000> Tj", True),
            (b"<04700001> Tj", False),  # zeros across two letters
            (b"(Default <0000> value) Tj", False),
            (b"[(a) -20 <00470000>] TJ", True),
            (b"BI /W 4 ID\n( EI <0000>)\nEI\n(Caption) Tj", False),
        ):
            data = (
                b"%PDF-1.7\n1 0 obj\n<</Type /Page /Contents 2 0 R>>\nendobj\n"
                b"2 0 obj\n<<>>stream\nBT " + text + b" ET\nendstream\nendobj\n"
            )
            found = [f.rule for f in check_pdf.look_at_file(data).findings]
            self.assertEqual("missing-letter" in found, expected, text)

    def test_order_drawings_fonts_title_and_links(self) -> None:
        body = {
            1: b"<</Type /Catalog /Pages 2 0 R>>",
            2: b"<</Type /Pages /Kids [6 0 R 3 0 R]>>",
            3: b"<</Type /Page /Contents 4 0 R>>",  # second page, stored first: blank
            4: b"<<>>stream\n\nendstream",
            5: b"[7 0 R]",
            6: b"<</Type /Page /Contents 5 0 R>>",
            7: b"<<>>stream\n0 0 400 600 re f\nendstream",
            8: b"<</Type /Font /Subtype /Type1 /BaseFont /Helvetica>>",
            9: b"<</Title (Report)>>",
            10: b"<</URI <68747470733a2f2f6578616d706c652e636f6d>>>",
            11: b"<</URI (https://[broken)>>",
        }
        data = b"%PDF-1.7\n" + b"".join(
            b"%d 0 obj\n%s\nendobj\n" % (n, text) for n, text in body.items()
        )
        report = check_pdf.look_at_file(data + b"trailer <</Root 1 0 R /Info 9 0 R>>")
        self.assertEqual(
            [(f.rule, f.where) for f in report.findings],
            [
                ("no-words", "หน้า 1"),
                ("blank-page", "หน้า 2"),
                ("font-not-embedded", "Helvetica"),
            ],
        )
        self.assertEqual(report.links, ["https://[broken", "https://example.com"])
        later = (
            b"12 0 obj\n<</Type /Catalog /Pages 13 0 R>>\nendobj\n"
            b"13 0 obj\n<</Type /Pages /Kids [6 0 R 3 0 R 3 0 R 14 0 R]>>\nendobj\n"
            b"14 0 obj\n<</Type /Page>>\nendobj\ntrailer <</Root 12 0 R>>"
        )
        edited = data + b"trailer <</Root 1 0 R>>\n" + later
        self.assertEqual(check_pdf.look_at_file(edited).pages, 3)
        report.links = ["https://[broken"]
        check_pdf.open_links(report)
        self.assertEqual(report.findings[-1].rule, "link-unsure")

    def test_only_web_addresses_are_opened(self) -> None:
        with self.assertRaises(OSError):
            check_pdf.web_opener().open("file:///etc/hosts")
        with self.assertRaises(OSError):
            check_pdf.web_opener().open("ftp://localhost/x")

    def test_unreadable_files_are_errors(self) -> None:
        for data in (b"hello", b"%PDF-1.7\n", b"%PDF-1.7\ntrailer <</Encrypt 5 0 R>>"):
            with self.subTest(data), self.assertRaises(check_pdf.PdfReadError):
                check_pdf.look_at_file(data)

    def test_packed_objects_and_loose_fonts(self) -> None:
        first = b"<</Type/Page/Contents 9 0 R>>"
        second = b"<</Type/FontDescriptor/FontName/Loose>>"
        index = b"3 0 4 %d " % len(first)
        packed = zlib.compress(index + first + second)
        text = zlib.compress(b"BT (Hello there) Tj ET")
        data = (
            b"%PDF-1.5\n1 0 obj\n<</Type/ObjStm/N 2/First "
            + b"%d/Filter/FlateDecode>>stream\n" % len(index)
            + packed
            + b"\nendstream\nendobj\n9 0 obj\n<</Filter/FlateDecode>>stream\n"
            + text
            + b"\nendstream\nendobj\n"
        )
        report = check_pdf.look_at_file(data)
        self.assertEqual(report.pages, 1)
        self.assertEqual(
            {f.rule for f in report.findings}, {"font-not-embedded", "no-title"}
        )


if __name__ == "__main__":
    unittest.main()
