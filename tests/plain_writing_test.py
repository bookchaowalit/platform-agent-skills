"""Tests for the plain-writing checker (scripts are plain stdlib, no network)."""

from __future__ import annotations

import io
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plain-writing" / "scripts"))

import check_writing

FIXTURES = ROOT / "tests" / "fixtures" / "plain-writing"


def rules(report: check_writing.Report) -> set[str]:
    return {f.rule for f in report.findings}


def check(text: str, doc_type: str = "generic") -> check_writing.Report:
    return check_writing.check_text(text, doc_type)


class FixtureTests(unittest.TestCase):
    def test_machine_thai_report_is_flagged(self) -> None:
        report = check((FIXTURES / "ai_thai.md").read_text(encoding="utf-8"), "report")
        self.assertEqual(report.verdict, "revise")
        self.assertLess(report.score, 50)
        expected = {
            "residue",
            "cliche",
            "thai-translationese",
            "thai-punctuation",
            "thai-politeness",
            "emoji-heading",
            "bold-label-list",
            "missing-section",
        }
        self.assertTrue(expected <= rules(report), expected - rules(report))

    def test_machine_english_text_is_flagged(self) -> None:
        report = check(
            (FIXTURES / "ai_english.md").read_text(encoding="utf-8"), "report"
        )
        self.assertEqual(report.verdict, "revise")
        self.assertTrue(
            {"residue", "cliche", "not-x-but-y", "em-dash", "overused-word"}
            <= rules(report)
        )

    def test_plain_thai_report_passes(self) -> None:
        report = check(
            (FIXTURES / "human_thai.md").read_text(encoding="utf-8"), "report"
        )
        self.assertEqual(report.verdict, "ready", [f.message for f in report.findings])
        self.assertEqual([f for f in report.findings if f.severity != "low"], [])


class RuleTests(unittest.TestCase):
    def test_placeholders_block_sending_but_not_templates(self) -> None:
        text = "Dear [Client name],\n\nThe fee is TBD.\n"
        self.assertIn("placeholder", rules(check(text, "email")))
        self.assertNotIn("placeholder", rules(check(text, "template")))

    def test_thai_and_date_brackets_are_placeholders(self) -> None:
        for text in (
            "ถ่ายทำที่ร้าน [วันที่ถ่าย] ใช้เวลาหนึ่งวัน",
            "ราคารวม [จำนวนเงิน] บาท ชำระภายในสามสิบวัน",
            "The shoot is on [date] at the shop.",
            "Send the files to [insert email] by Friday.",
        ):
            with self.subTest(text=text):
                self.assertIn("placeholder", rules(check(text, "email")))

    def test_ordinary_brackets_are_not_placeholders(self) -> None:
        for text in (
            "ผลสำรวจล่าสุดยืนยันตัวเลขนี้ [1] และทีมใช้ข้อมูลชุดเดียวกันทั้งปี",
            "อ้างอิงตามข้อ [๓] ของสัญญาฉบับเดิม",
            "- [x] ส่งไฟล์ให้ลูกค้าแล้ว",
            "ดูรายละเอียดใน [คู่มือการติดตั้ง](docs/install.md) ก่อนเริ่มงาน",
            "Revenue grew 12% [Q3 report] and costs stayed flat.",
        ):
            with self.subTest(text=text):
                self.assertNotIn("placeholder", rules(check(text, "email")))

    def test_markdown_links_are_not_placeholders(self) -> None:
        text = "See [DOC-MAINTENANCE.md](docs/DOC-MAINTENANCE.md) for the steps.\n"
        self.assertNotIn("placeholder", rules(check(text)))

    def test_code_and_frontmatter_are_ignored(self) -> None:
        text = "---\ntitle: x\ndescription: I hope this helps\n---\n\n```\nlet me know if you have questions\n```\n\nThe backup ran at 02:00.\n"
        self.assertEqual(check(text).findings, [])

    def test_thai_comma_before_and(self) -> None:
        report = check(
            "ระบบนี้มีสามส่วน คือส่วนรับข้อมูล, ส่วนประมวลผล, และส่วนรายงาน ทีมดูแลทั้งสามส่วนทุกวันและตรวจผลทุกเช้าก่อนเริ่มงาน",
            "report",
        )
        self.assertIn("thai-punctuation", rules(report))

    def test_style_habits_are_low_in_internal_notes(self) -> None:
        text = "- **Speed:** faster\n- **Cost:** lower\n- **Risk:** smaller\n"
        internal = [f for f in check(text).findings if f.rule == "bold-label-list"]
        outward = [
            f for f in check(text, "memo").findings if f.rule == "bold-label-list"
        ]
        self.assertEqual(internal[0].severity, "low")
        self.assertEqual(outward[0].severity, "medium")

    def test_overused_words_need_three_uses(self) -> None:
        self.assertNotIn(
            "overused-word", rules(check("We leverage caching. We leverage queues."))
        )
        self.assertIn(
            "overused-word",
            rules(check("We leverage caching. We leverage queues. We leverage logs.")),
        )

    def test_email_shape(self) -> None:
        text = "## Update\n\n**Hi Anna**, " + "word " * 300
        found = rules(check(text, "email"))
        self.assertTrue({"markdown-residue", "too-long"} <= found)

    def test_proposal_sections(self) -> None:
        text = "\n\n".join(
            f"## {title}\n\nเนื้อหาของส่วนนี้มีรายละเอียดที่ลูกค้าต้องรู้ก่อนตัดสินใจ"
            for title in ["สรุป", "ขอบเขตงาน", "ระยะเวลา", "ราคา", "เงื่อนไข", "ขั้นตอนถัดไป"]
        )
        self.assertNotIn("missing-section", rules(check(text, "proposal")))
        self.assertIn(
            "missing-section",
            rules(check(text.replace("## ราคา", "## อื่น ๆ"), "proposal")),
        )

    def test_summary_must_come_first_in_report(self) -> None:
        body = "ข้อความยาวพอสมควรเพื่อให้มีเนื้อหาในส่วนนี้ " * 3
        text = f"## ผลที่พบ\n\n{body}\n\n## ข้อเสนอแนะ\n\n{body}\n\n## รายละเอียดอื่น\n\n{body}\n\n## สรุป\n\n{body}\n"
        self.assertIn("summary-late", rules(check(text, "report")))


class ClosingLineTests(unittest.TestCase):
    """Chatbot closing lines are residue; ordinary "hope" sentences are not."""

    CLOSINGS = (
        "หวังว่าข้อเสนอนี้จะเป็นประโยชน์",
        "หวังว่าข้อมูลนี้จะเป็นประโยชน์นะครับ",
        "หวังเป็นอย่างยิ่งว่าข้อมูลข้างต้นจะเป็นประโยชน์",
        "หวังว่าเอกสารฉบับนี้จะช่วยให้ทีมตัดสินใจได้ง่ายขึ้น",
        "หวังว่าใบเสนอราคานี้จะเป็นประโยชน์ต่อการพิจารณา",
        "หวังว่ารายงานทั้งหมดนี้จะมีประโยชน์",
        "หวังว่าจะเป็นประโยชน์ค่ะ",
        "ขอให้ข้อมูลนี้เป็นประโยชน์",
        "Hope this helps!",
        "I hope this helps.",
        "I hope this proposal is helpful.",
        "I hope the information above will be useful.",
    )
    ORDINARY = (
        "ทีมหวังว่าจะช่วยลูกค้าได้เร็วขึ้นในไตรมาสหน้า",
        "หวังว่าข้อเสนอนี้จะได้รับการพิจารณาภายในเดือนนี้",
        "หวังว่าระบบใหม่จะช่วยลดเวลารอคิวลงครึ่งหนึ่ง",
        "ขอให้ข้อมูลเพิ่มเติมภายในวันศุกร์",
        "We hope to finish the migration by Friday.",
        "I hope to see the new numbers next week.",
    )

    def test_closing_lines_are_residue(self) -> None:
        for line in self.CLOSINGS:
            with self.subTest(line=line):
                self.assertIn(
                    "residue", rules(check(f"ยอดขายเดือนนี้ 120 ชิ้น\n\n{line}\n"))
                )

    def test_ordinary_hope_sentences_pass(self) -> None:
        for line in self.ORDINARY:
            with self.subTest(line=line):
                self.assertNotIn("residue", rules(check(f"{line}\n")))


class InterfaceTests(unittest.TestCase):
    def test_docx_headings_and_text_are_read(self) -> None:
        document = (
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
            '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Summary</w:t></w:r></w:p>'
            "<w:p><w:r><w:t>I hope this helps.</w:t></w:r></w:p>"
            "</w:body></w:document>"
        )
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "draft.docx"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("word/document.xml", document)
            text = check_writing.read_input(str(path))
        self.assertIn("## Summary", text)
        self.assertIn("residue", rules(check(text)))

    def test_cli_exit_codes_and_json(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            bad = Path(folder) / "bad.md"
            bad.write_text("Great question! Here is the plan.\n", encoding="utf-8")
            good = Path(folder) / "good.md"
            good.write_text(
                "The backup ran at 02:00 and took 14 minutes.\n", encoding="utf-8"
            )
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(check_writing.main([str(bad)]), 1)
                self.assertEqual(check_writing.main([str(good), "--json"]), 0)
                self.assertEqual(
                    check_writing.main([str(bad), "--fail-on", "never"]), 0
                )
            self.assertIn('"verdict": "ready"', out.getvalue())
            with redirect_stdout(io.StringIO()):
                self.assertEqual(
                    check_writing.main([str(Path(folder) / "missing.md")]), 2
                )


if __name__ == "__main__":
    unittest.main()
