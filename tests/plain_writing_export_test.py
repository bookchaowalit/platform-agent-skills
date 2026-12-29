"""Tests for the plain-writing DOCX/PDF exporter (stdlib; PDF only when a browser exists)."""

from __future__ import annotations

import io
import json
import struct
import sys
import tempfile
import unittest
import zipfile
import zlib
from contextlib import redirect_stdout
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plain-writing" / "scripts"))

import check_writing
import doc_model
import export_doc

FIXTURES = ROOT / "tests" / "fixtures" / "plain-writing"
REPORT = FIXTURES / "export_report.md"


def run(*argv: str) -> tuple[int, dict[str, object]]:
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = export_doc.main([*argv, "--json"])
    return code, json.loads(buffer.getvalue())


def docx_parts(path: Path) -> dict[str, str]:
    with zipfile.ZipFile(path) as archive:
        return {
            name: archive.read(name).decode("utf-8")
            for name in archive.namelist()
            if name.endswith((".xml", ".rels"))
        }


def tiny_png() -> bytes:
    raw = b"\x00\xff\x00\x00"  # filter byte, then one red pixel

    def chunk(kind: bytes, data: bytes) -> bytes:
        crc = struct.pack(">I", zlib.crc32(kind + data))
        return struct.pack(">I", len(data)) + kind + data + crc

    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


class ModelTests(unittest.TestCase):
    def test_inline_styles_and_links(self) -> None:
        spans = doc_model.parse_inline("a **b** *c* `d|e` [f](https://x.test) g\\*")
        self.assertEqual(doc_model.plain(spans), "a b c d|e f g*")
        self.assertEqual([s.text for s in spans if s.bold], ["b"])
        self.assertTrue(any(s.italic and s.text == "c" for s in spans))
        self.assertTrue(any(s.code and s.text == "d|e" for s in spans))
        self.assertTrue(any(s.link == "https://x.test" for s in spans))

    def test_nested_lists_tasks_and_tables(self) -> None:
        doc = doc_model.parse_document(
            "1. one\n2. two\n   - child\n   - [x] done\n3. three\n\n"
            "| a | b \\| c | d |\n|:--|:-:|--:|\n| 1 | 2 | 3 |\n"
        )
        lst, table = doc.blocks
        assert isinstance(lst, doc_model.ListBlock)
        assert isinstance(table, doc_model.Table)
        self.assertTrue(lst.ordered)
        self.assertEqual(len(lst.items), 3)
        child = lst.items[1].children[0]
        self.assertFalse(child.ordered)
        self.assertTrue(child.items[1].checked)
        self.assertEqual(table.align, ["left", "center", "right"])
        self.assertEqual(doc_model.plain(table.header[1]), "b | c")

    def test_frontmatter_breaks_quotes_and_thai_lines(self) -> None:
        doc = doc_model.parse_document(
            '---\ntitle: "ชื่อ"\nsignoff: [ผู้จัดทำ, ผู้อนุมัติ]\ntags:\n  - a\n  - b\n---\n'
            "บรรทัดแรก\nบรรทัดสอง\n\n<!-- pagebreak -->\n\n> คำเตือน\n> ต่อ\n\n![ภาพ](x.png)\n"
        )
        self.assertEqual(doc.title, "ชื่อ")
        self.assertEqual(doc.meta_list("signoff"), ["ผู้จัดทำ", "ผู้อนุมัติ"])
        self.assertEqual(doc.meta_list("tags"), ["a", "b"])
        kinds = [type(b).__name__ for b in doc.blocks]
        self.assertEqual(kinds, ["Paragraph", "PageBreak", "Quote", "Image"])
        para = doc.blocks[0]
        assert isinstance(para, doc_model.Paragraph)
        self.assertEqual(doc_model.plain(para.spans), "บรรทัดแรก บรรทัดสอง")

    def test_type_resolution(self) -> None:
        template = doc_model.parse_document(
            "---\nstatus: template\ndoc_type: prd\n---\n# T\n"
        )
        self.assertEqual(
            export_doc.resolve_types(template, None), ("template", "template")
        )
        pack = doc_model.parse_document("---\nstatus: draft\ndoc_type: prd\n---\n# T\n")
        self.assertEqual(export_doc.resolve_types(pack, None), ("pack", "generic"))
        self.assertEqual(export_doc.resolve_types(pack, "memo"), ("memo", "memo"))
        with self.assertRaises(ValueError):
            export_doc.resolve_types(pack, "email")


class DocxTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write(self, name: str, text: str) -> Path:
        path = self.out / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_report_docx_is_well_formed_and_reads_back(self) -> None:
        code, result = run(str(REPORT), "--to", "docx", "--out", str(self.out))
        self.assertEqual(code, 0, result)
        self.assertEqual(result["layout"], "report")
        self.assertEqual(result["language"], "th")
        path = self.out / "export_report.docx"
        parts = docx_parts(path)
        for name in (
            "[Content_Types].xml",
            "word/document.xml",
            "word/styles.xml",
            "word/numbering.xml",
            "word/header1.xml",
            "word/footer1.xml",
            "word/_rels/document.xml.rels",
        ):
            self.assertIn(name, parts)
        for text in parts.values():
            ElementTree.fromstring(text.encode("utf-8"))
        document = parts["word/document.xml"]
        self.assertIn('w:val="Heading1"', document)
        self.assertIn("<w:tblHeader/>", document)
        self.assertIn("<w:numPr>", document)
        self.assertIn("<w:titlePg/>", document)
        self.assertIn("ผู้อนุมัติฝั่งคลินิก", document)  # signoff block
        self.assertIn('TargetMode="External"', parts["word/_rels/document.xml.rels"])
        self.assertIn("NUMPAGES", parts["word/footer1.xml"])
        self.assertIn("ฉบับร่าง", parts["word/header1.xml"])
        readback = check_writing.read_docx(path)
        self.assertIn("## สรุป", readback)
        self.assertIn("## ขั้นต่อไป", readback)
        outputs = result["outputs"]
        assert isinstance(outputs, list)
        self.assertGreaterEqual(int(outputs[0]["check_score"]), 85)

    def test_placeholders_block_export_until_forced(self) -> None:
        source = self.write(
            "proposal.md",
            "---\ntitle: ข้อเสนอ\ndoc_type: proposal\n---\n# ข้อเสนอ\n\n## สรุป\n\nเรียน [ชื่อลูกค้า]\n",
        )
        code, result = run(str(source), "--to", "docx", "--out", str(self.out))
        self.assertEqual(code, 1)
        self.assertTrue(result["blocked"])
        self.assertFalse((self.out / "proposal.docx").exists())
        code, result = run(
            str(source), "--to", "docx", "--out", str(self.out), "--force"
        )
        self.assertEqual(code, 0)
        self.assertTrue((self.out / "proposal.docx").exists())

    def test_blank_template_exports_with_label(self) -> None:
        source = self.write(
            "tpl.md",
            "---\ntitle: แม่แบบรายงาน\nstatus: template\ndoc_type: report\n---\n# แม่แบบรายงาน\n\n"
            "## สรุป\n\n[ใส่ผลลัพธ์และตัวเลขที่สำคัญที่สุด]\n",
        )
        code, result = run(str(source), "--to", "docx", "--out", str(self.out))
        self.assertEqual(code, 0, result)
        self.assertEqual(result["layout"], "template")
        parts = docx_parts(self.out / "tpl.docx")
        self.assertIn("แม่แบบ", parts["word/header1.xml"])
        self.assertIn("[ใส่ผลลัพธ์", parts["word/document.xml"])

    def test_memo_layout_has_heading_block_and_no_cover(self) -> None:
        source = self.write(
            "memo.md",
            "---\ntitle: Move the release to Friday\ndoc_type: memo\nto: Product team\nfrom: Book\n"
            "date: 2026-12-10\n---\n\nWe move the release to Friday 12 December so QA can finish the payment tests.\n",
        )
        code, result = run(str(source), "--to", "docx,html", "--out", str(self.out))
        self.assertEqual(code, 0, result)
        self.assertEqual(result["language"], "en")
        document = docx_parts(self.out / "memo.docx")["word/document.xml"]
        self.assertIn("Product team", document)
        self.assertNotIn('w:type="page"', document)
        page = (self.out / "memo.html").read_text(encoding="utf-8")
        self.assertIn('class="memo-meta"', page)
        self.assertNotIn('class="cover"', page)

    def test_contents_only_for_long_documents_and_landscape_for_wide_tables(
        self,
    ) -> None:
        sections = "".join(
            f"## ส่วนที่ {n}\n\n"
            + ("ทีมตรวจระบบแล้วพบว่าคิวช่วงเช้าเต็มเร็วกว่าที่คาด " * 30)
            + "\n\n"
            for n in range(1, 6)
        )
        wide = (
            "| "
            + " | ".join(f"c{i}" for i in range(8))
            + " |\n|"
            + "---|" * 8
            + "\n| "
            + " | ".join("1" * 8)
            + " |\n\n"
        )
        long_doc = self.write(
            "long.md",
            f"---\ntitle: ยาว\ndoc_type: report\n---\n# ยาว\n\n{sections}{wide * 3}",
        )
        code, result = run(
            str(long_doc), "--to", "docx", "--out", str(self.out), "--force"
        )
        self.assertEqual(code, 0, result)
        document = docx_parts(self.out / "long.docx")["word/document.xml"]
        self.assertIn('w:val="TOC1"', document)
        self.assertIn('fldCharType="begin"', document)
        self.assertIn('w:orient="landscape"', document)
        code, _ = run(str(REPORT), "--to", "docx", "--out", str(self.out))
        self.assertNotIn(
            'w:val="TOC1"',
            docx_parts(self.out / "export_report.docx")["word/document.xml"],
        )

    def test_images_are_embedded(self) -> None:
        (self.out / "dot.png").write_bytes(tiny_png())
        source = self.write(
            "img.md",
            "# ภาพประกอบ\n\nภาพด้านล่างคือจุดทดสอบ\n\n![จุดสีแดง](dot.png)\n\n![ไม่มี](missing.png)\n",
        )
        code, result = run(str(source), "--to", "docx,html", "--out", str(self.out))
        self.assertEqual(code, 0, result)
        with zipfile.ZipFile(self.out / "img.docx") as archive:
            self.assertIn("word/media/image1.png", archive.namelist())
        document = docx_parts(self.out / "img.docx")["word/document.xml"]
        self.assertIn("<a:blip", document)
        self.assertIn("ไม่พบภาพ", document)
        self.assertIn(
            (self.out / "dot.png").resolve().as_uri(),
            (self.out / "img.html").read_text(encoding="utf-8"),
        )


@unittest.skipUnless(
    export_doc.find_chrome(), "no Chromium-based browser on this machine"
)
class PdfTests(unittest.TestCase):
    def test_report_pdf_has_cover_and_body_pages(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            _, result = run(str(REPORT), "--to", "pdf", "--out", tmp)
            outputs = result["outputs"]
            assert isinstance(outputs, list)
            found = {f["rule"] for f in outputs[0]["layout"]["findings"]}
            # A machine without a Thai font (CI) reports that, and nothing else.
            self.assertEqual(found - {"missing-letter"}, set())
            data = (Path(tmp) / "export_report.pdf").read_bytes()
            self.assertTrue(data.startswith(b"%PDF"))
            self.assertGreaterEqual(export_doc.pdf_pages(data), 2)


if __name__ == "__main__":
    unittest.main()
