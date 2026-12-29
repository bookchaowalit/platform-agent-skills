"""Tests for invoices, contracts and case studies: the sums, the rules and the templates."""

from __future__ import annotations

import base64
import io
import json
import re
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plain-writing" / "scripts"))

import check_writing
import doc_business
import doc_model
import export_doc

TEMPLATES = ROOT / "plain-writing" / "templates"
INVOICE = """---
doc_type: invoice
lang: en
title: Invoice
doc_id: INV-2027-001
date: 2027-01-05
due: 2027-01-12
seller: [Example Studio, 1 Sample Road]
client: [Sample Shop, 2 Sample Road]
payment: [Sample Bank, Account 000-0]
{extra}---

# Invoice

```items
{items}
```

Thank you. Send the slip to the shop.
"""
CASE = """---
doc_type: case-study
lang: en
title: Orders are packed the same day
client: a sample shop
{approved}
---

# Orders are packed the same day

## The problem

Orders were copied by hand.

## What we did

We joined the shop and the packing list.

## The result

Packing now takes one hour.

## Where the numbers come from

The shop's own packing log. This is the evidence for the hour above.
"""


def run(text: str, *args: str) -> tuple[int, dict, str, str]:
    """Exit code, JSON summary, page HTML and the error text of one export."""
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "doc.md"
        source.write_text(text, encoding="utf-8")
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = export_doc.main([str(source), "--to", "html,docx", "--json", *args])
        page = Path(folder) / "doc.html"
        shown = page.read_text(encoding="utf-8") if page.is_file() else ""
        word = Path(folder) / "doc.docx"
        if word.is_file():
            shown += "\nWORD\n" + check_writing.read_docx(word)
        return code, json.loads(out.getvalue() or "{}"), shown, err.getvalue()


def bill(text: str, lang: str = "en") -> doc_business.Bill:
    return doc_business.bill(doc_model.parse_items(text), lang)


def invoice(items: str = "Site | 1 | 100", extra: str = "") -> str:
    return INVOICE.format(items=items, extra=extra)


class Sums(unittest.TestCase):
    def test_every_total_comes_from_the_lines(self) -> None:
        result = bill(
            "discount: 500\nvat: 7\nwithholding: 3\nDesign | 1 job | 12,000\nPages | 3 | 1,500.50"
        )
        self.assertEqual([x.amount for x in result.lines], ["12,000.00", "4,501.50"])
        self.assertEqual(
            result.totals,
            [
                ("Subtotal", "16,501.50"),
                ("Discount", "-500.00"),
                ("After discount", "16,001.50"),
                ("VAT 7%", "1,120.11"),
                ("Total", "17,121.61"),
                ("Withholding tax 3%", "-480.05"),
                ("Net transfer", "16,641.56"),
            ],
        )

    def test_withholding_counts_only_what_is_paid_now(self) -> None:
        result = bill("paid: 5350\nvat: 7\nwithholding: 3\nWork | 1 | 10,000")
        self.assertEqual(result.due, Decimal("5350.00"))
        self.assertIn(("Withholding tax 3%", "-150.00"), result.totals)

    def test_withholding_uses_the_amount_before_vat_not_the_rounded_total(self) -> None:
        result = bill("vat: 7\nwithholding: 5\nWork | 1 | 100.30")
        self.assertIn(("Withholding tax 5%", "-5.02"), result.totals)

    def test_a_bill_already_paid_in_full_shows_zero(self) -> None:
        result = bill("paid: 100\nwithholding: 3\nWork | 1 | 100")
        self.assertEqual(result.totals[-1], ("Amount due", "0.00"))
        free = bill("discount: 100\nwithholding: 3\nWork | 1 | 100")
        self.assertEqual(free.due, Decimal("0.00"))

    def test_half_may_be_written_without_a_zero(self) -> None:
        self.assertEqual(bill("Work | .5 hours | 100").due, Decimal("50.00"))
        self.assertEqual(bill("Work | 2 | .50").due, Decimal("1.00"))

    def test_blank_words_are_not_an_answer(self) -> None:
        for key in ("payment", "seller", "client"):
            text = re.sub(rf"(?m)^{key}:.*$", f'{key}: " "', invoice())
            with self.subTest(key=key):
                code, _, _, err = run(text)
                self.assertEqual((code, key in err), (2, True))

    def test_a_currency_that_does_not_exist_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "ISO code"):
            bill("currency: TBH\nWork | 1 | 100")

    def test_withholding_after_a_deposit_keeps_the_last_cent(self) -> None:
        result = bill("paid: 3067.50\nwithholding: 3\nWork | 1 | 3,100")
        self.assertIn(("Withholding tax 3%", "-0.98"), result.totals)

    def test_a_quantity_may_carry_its_unit(self) -> None:
        for quantity in (
            "3",
            "3 pages",
            "3 m\u00b2",
            "3งวด",
            "3kg",
            "3g",
            "3 m",
            "3 งวด",
            "3 (sets)",
            "3 xylophones",
            "3 half-days",
            "3 พันธุ์",
            "3 สร้อย",
            "3m/s",
            "3 mm",
            "3 tons",
            "3 bins",
        ):
            with self.subTest(quantity=quantity):
                self.assertEqual(bill(f"Work | {quantity} | 10").due, Decimal("30.00"))

    def test_half_a_cent_rounds_up_and_yen_has_no_cents(self) -> None:
        self.assertEqual(bill("Hours | 1.5 | 0.35").due, Decimal("0.53"))
        self.assertEqual(
            bill("currency: KWD\nWork | 1 | 10.125").due, Decimal("10.125")
        )
        self.assertEqual(
            bill("currency: CLF\nWork | 1 | 1.2345").due, Decimal("1.2345")
        )
        self.assertEqual(bill("currency: JPY\nWork | 3 | 1000").due, Decimal(3000))

    def test_a_blank_line_shows_no_total(self) -> None:
        result = bill("Work | 2 | [price]\nMore | 1 | 100")
        self.assertIsNone(result.due)
        self.assertEqual(result.totals, [("Total", "worked out for you")])

    def test_wrong_input_is_refused(self) -> None:
        for text in (
            "Work | 1 | twelve",
            "Work | one | 100",
            "Work | 1 000 units | 100",
            "Work | 1/2 hour | 100",
            "Work | 10-12 hours | 100",
            "Work | 2 x 3 pages | 100",
            "Work | 1e3 units | 100",
            "Work | 2E+3 | 100",
            "Work | 3k | 100",
            "Work | 3 K | 100",
            "Work | 1 and a half hours | 100",
            "Work | 1 Dozen | 100",
            "Work | 1 (dozen) | 100",
            "Work | 1 doz | 100",
            "Work | 3 bn | 100",
            "Work | 1 | ~~100~~150",
            "Work | ~~1~~2 | 100",
            "Work | 3 billion | 100",
            "Work | 3 trillions | 100",
            "Work | 3B | 100",
            "Work | 3mn | 100",
            "Work | 3 mln | 100",
            "Work | 2 แสนคำ | 100",
            "Work | 3\u00bd hours | 100",
            "Work | 1 | 1,00",
            "Work | 1",
            "vat: 107\nWork | 1 | 100",
            "tax: 7\nWork | 1 | 100",
            "vat: 7\nvat: 7\nWork | 1 | 100",
            "discount: 200\nWork | 1 | 100",
            "paid: 101\nWork | 1 | 100",
            "Work | 50% | 100",
            "Work | 2 hours 30 minutes | 100",
            "vat: 7",
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                bill(text)

    def test_baht_in_words(self) -> None:
        for amount, words in (
            ("1", "หนึ่งบาทถ้วน"),
            ("11", "สิบเอ็ดบาทถ้วน"),
            ("21.50", "ยี่สิบเอ็ดบาทห้าสิบสตางค์"),
            ("101", "หนึ่งร้อยเอ็ดบาทถ้วน"),
            ("12500", "หนึ่งหมื่นสองพันห้าร้อยบาทถ้วน"),
            ("1000001", "หนึ่งล้านเอ็ดบาทถ้วน"),
            ("11000000", "สิบเอ็ดล้านบาทถ้วน"),
            ("0.25", "ยี่สิบห้าสตางค์"),
        ):
            with self.subTest(amount=amount):
                self.assertEqual(doc_business.baht_text(Decimal(amount)), words)


class Invoice(unittest.TestCase):
    def test_pdf_page_and_word_carry_the_same_amounts(self) -> None:
        code, result, shown, err = run(invoice("Site & shop | 2 | 1,250"))
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(result["layout"], "invoice")
        page, word = shown.split("\nWORD\n")
        for text in ("INV-2027-001", "12 January 2027", "Sample Shop", "2,500.00"):
            self.assertIn(text, page)
            self.assertIn(text, word)
        self.assertIn("Site &amp; shop", page)

    def test_a_size_in_angle_brackets_is_kept(self) -> None:
        for size in ("XL", "blue"):
            _, _, shown, _ = run(invoice(f"T-shirt <{size}> | 1 | 100"))
            self.assertIn(f"T-shirt &lt;{size}&gt;", shown)
            self.assertIn(f"T-shirt <{size}>", shown.split("\nWORD\n")[1])

    def test_a_tag_in_a_line_is_never_dropped_in_silence(self) -> None:
        for words in ("T-shirt <small>", "**T-shirt <small>**"):
            code, _, _, err = run(invoice(f"{words} | 1 | 100"))
            self.assertEqual((code, "<small>" in err), (2, True))
        _, _, shown, _ = run(invoice("T-shirt \\<small\\> | 1 | 100"))
        self.assertIn("T-shirt &lt;small&gt;", shown)

    def test_struck_out_words_are_not_billed(self) -> None:
        for words in ("~~Yearly~~ Monthly", "~~`Starter plan`~~"):
            code, _, _, err = run(invoice(f"{words} | 1 | 100"))
            self.assertEqual((code, "struck-out" in err), (2, True))

    def test_a_bar_inside_code_does_not_split_a_line(self) -> None:
        _, _, shown, _ = run(invoice("The \\` key | 1 | 100"))
        self.assertEqual(shown.count("The ` key"), 2)
        _, _, shown, _ = run(invoice("Type `` to start | 1 | 100"))
        self.assertEqual(shown.count("Type `` to start"), 2)
        self.assertEqual(run(invoice("Fix `orders[id]` | 1 | 100"))[0], 0)
        _, _, shown, _ = run(invoice("Remove `<!-- tag -->` | 1 | 100 <!-- gone -->"))
        self.assertIn("Remove &lt;!-- tag --&gt;", shown)
        self.assertNotIn("gone", shown)
        self.assertEqual(run(invoice("Replace `a``<small>` | 1 | 100"))[0], 0)
        _, _, shown, _ = run(invoice("Update `a``b | c` | 1 | 100"))
        self.assertEqual(shown.count("a``b | c"), 2)
        _, _, shown, _ = run(invoice("Match `cat\\|dog` | 1 | 100"))
        self.assertEqual(shown.count("cat\\|dog"), 2)
        row = "Site | 1 | 100\n```deploy``` setup | 1 | 200"
        self.assertIn("300.00", run(invoice(row))[2])
        self.assertIn("Copy C:\\", run(invoice("Copy C:\\\\|1|100"))[2])
        for code in ("`build | deploy`", "``build | deploy``"):
            _, _, shown, _ = run(invoice(f"Configure {code} | 1 | 100"))
            self.assertEqual(shown.count("Configure build | deploy"), 2)

    def test_an_address_in_a_line_is_kept(self) -> None:
        _, _, shown, _ = run(invoice("Mailbox <billing@example.com> | 1 | 100"))
        self.assertEqual(shown.count("Mailbox billing@example.com"), 2)

    def test_thai_shows_the_buddhist_year_and_words(self) -> None:
        code, _, shown, err = run(invoice().replace("lang: en", "lang: th"))
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(shown.count("12 มกราคม 2570"), 2)
        self.assertEqual(shown.count("รวมทั้งสิ้น: หนึ่งร้อยบาทถ้วน"), 2)

    def test_vat_needs_a_registered_seller(self) -> None:
        code, _, _, err = run(invoice("vat: 7\nSite | 1 | 100"))
        self.assertEqual(code, 2)
        self.assertIn("VAT-registered", err)
        extra = "vat_registered: yes\n"
        self.assertEqual(run(invoice("vat: 7\nSite | 1 | 100", extra))[0], 0)

    def test_missing_or_wrong_facts_stop_it(self) -> None:
        good = invoice()
        for old, new, reason in (
            ("doc_id: INV-2027-001\n", "", "doc_id"),
            ("payment: [Sample Bank, Account 000-0]\n", "", "payment"),
            ("Sample Bank, Account 000-0", "Sample Bank", "PromptPay"),
            ("due: 2027-01-12", "due: 2027-01-01", "before"),
            ("due: 2027-01-12", "due: 12/01/2027", "2027-01-31"),
            ("doc_id: INV-2027-001", "doc_id: [INV-1]", "quotes"),
            ("title: Invoice", "title: Tax Invoice", "legal form"),
            ("title: Invoice", "title: Invoice / Official Receipt", "legal form"),
            ("```items", "```text", "items block"),
        ):
            with self.subTest(new=new):
                code, _, shown, err = run(good.replace(old, new))
                self.assertEqual((code, shown), (2, ""))
                self.assertIn(reason, err)

    def test_payment_lines_stand_under_the_bill(self) -> None:
        code, _, shown, _ = run(invoice())
        self.assertEqual(code, 0)
        page, word = shown.split("\nWORD\n")
        self.assertIn("Sample Bank<br>Account 000-0", page)
        self.assertIn("How to pay", word)
        self.assertIn("Account 000-0", word)

    def test_the_work_is_named_under_the_title(self) -> None:
        extra = "subtitle: Receipt printer installation\n"
        code, _, shown, _ = run(invoice(extra=extra))
        self.assertEqual(code, 0)
        self.assertEqual(shown.count("Receipt printer installation"), 2)

    def test_a_field_left_in_any_place_blocks_it(self) -> None:
        for old, new in (
            ("Sample Shop", '"[ชื่อลูกค้า]"'),
            ("Site | 1 | 100", "[งาน] | 1 | 100"),
            ("Account 000-0", '"[เลขที่บัญชี]"'),
        ):
            with self.subTest(new=new):
                code, result, shown, _ = run(invoice().replace(old, new))
                self.assertEqual((code, shown), (1, ""))
                self.assertTrue(result["blocked"])


class Gates(unittest.TestCase):
    def test_all_signatures_stay_on_one_page_in_word(self) -> None:
        text = invoice(extra="signoff: [A, B, C, D]\n")
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "doc.md"
            source.write_text(text, encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                export_doc.main([str(source), "--to", "docx"])
            with zipfile.ZipFile(source.with_suffix(".docx")) as archive:
                page = archive.read("word/document.xml").decode("utf-8")
        first, second = page.split("<w:tr>")[-2:]
        self.assertIn("keepNext", first)
        self.assertNotIn("keepNext", second)

    def test_case_study_is_a_draft_until_the_client_agrees(self) -> None:
        whole = {"on": "2020-01-02", "by": "Ms A", "how": "email"}

        def lines(**change: str) -> str:
            said = whole | change
            return "\n".join(f'client_approved_{k}: "{v}"' for k, v in said.items())

        for value in (
            "",
            "client_approved: yes",
            lines(on="2999-01-01"),
            lines(on=""),
            lines(on="yes"),
            lines(by=""),
            lines(by="-"),
            lines(by="N/A"),
            lines(how="No approval yet"),
            lines(how="Email sent, awaiting reply"),
            lines(by="Ms A, awaiting reply"),
            lines(by="ไม่ทราบ"),
            lines(by="Pending client approval"),
            lines(by="Awaiting reply"),
            lines(by="รอลูกค้าตอบ"),
            lines(how=""),
        ):
            with self.subTest(value=value):
                code, _, shown, _ = run(CASE.format(approved=value))
                self.assertEqual(code, 0)
                self.assertEqual(shown.count("Do not publish"), 2)
        code, _, shown, _ = run(CASE.format(approved=lines()))
        self.assertEqual(code, 0)
        self.assertNotIn("Do not publish", shown)
        self.assertNotIn("Ms A", shown)

    def test_a_source_number_is_fine_but_an_unfinished_link_is_not(self) -> None:
        self.assertEqual(run(CASE.format(approved="") + "\nSee log [1].\n")[0], 0)
        link = "\n[Report](https://example.com/[report-id])\n"
        self.assertEqual(run(CASE.format(approved="") + link)[0], 1)

    def test_case_study_without_a_source_is_blocked(self) -> None:
        text = CASE.format(approved="").split("## Where the numbers")[0]
        self.assertEqual(run(text)[0], 1)

    def test_contract_is_a_draft_until_a_lawyer_has_read_it(self) -> None:
        text = (TEMPLATES / "contract.en.md").read_text(encoding="utf-8")
        text = text.replace("status: template\n", "")
        text = re.sub(r'date: "\[[^"]*"', "date: 2027-01-05", text)
        text = re.sub(r"\[(?!Service provider)[^\]\n]+\]", "ten", text)
        code, _, shown, err = run(text)
        self.assertEqual((code, err), (0, ""))
        self.assertIn("No legal review yet", shown)
        closing = shown.split('<div class="closing">')[1].split("</section>")[0]
        self.assertIn("the others still apply", closing)
        self.assertEqual(closing.count('class="sig"'), 2)
        self.assertEqual(shown.split("\nWORD\n")[0].count("the others still apply"), 1)
        law = text.replace(
            "Governing law and disputes", "Applicable Law and Jurisdiction"
        )
        self.assertEqual(run(law)[0], 0)
        fees, rest = text.split("## 3. Fees and payment")
        after = rest[rest.index("## 4. ") :]
        clause = "## 3. Fees and payment\n\n### Acceptance\n\nTested in 7 days.\n\n"
        self.assertEqual(run(fees + clause + after)[0], 1)
        clause = "## 3. Fees and payment\n\n### Price\n\nTen baht.\n\n"
        self.assertEqual(run(fees + clause + after)[0], 0)
        talk = text.replace("Fees and payment", "Feedback")
        self.assertEqual(run(talk)[0], 1)
        half = text.replace('legal_reviewed_on: ""', "legal_reviewed_on: 2020-01-04")
        self.assertIn("No legal review yet", run(half)[2])
        for who in ("รอน", "ทนาย ก"):
            whole = half.replace('legal_reviewed_by: ""', f"legal_reviewed_by: {who}")
            code, _, shown, _ = run(whole)
            self.assertNotIn("No legal review yet", shown)
        self.assertEqual(code, 0)
        self.assertNotIn("Draft for review", shown)
        code, _, _, err = run(text.split("# Service Agreement")[0])
        self.assertEqual((code, "signatures" in err), (2, True))
        code, _, _, err = run(text + "\n- one more thing\n")
        self.assertEqual(code, 2)
        self.assertIn("signatures", err)
        code, _, _, err = run(re.sub(r"signoff: .*\n", "", text))
        self.assertEqual(code, 2)
        self.assertIn("signoff", err)


class Templates(unittest.TestCase):
    def test_every_blank_template_exports_with_its_own_layout(self) -> None:
        names = sorted(p.name for p in TEMPLATES.glob("*.md"))
        self.assertEqual(len(names), 6)
        for name in names:
            with self.subTest(name=name):
                text = (TEMPLATES / name).read_text(encoding="utf-8")
                code, result, shown, err = run(text)
                self.assertEqual((code, err), (0, ""))
                self.assertEqual(result["layout"], name.split(".")[0])
                self.assertEqual(result["check"]["type"], "template")
                label = "แม่แบบ:" if ".th." in name else "Template:"
                self.assertEqual(shown.count(label), 2)

    def test_every_template_has_the_sections_its_type_needs(self) -> None:
        for path in sorted(TEMPLATES.glob("*.md")):
            with self.subTest(name=path.name):
                text = path.read_text(encoding="utf-8")
                report = check_writing.check_text(text, path.name.split(".")[0])
                rules = {f.rule for f in report.findings}
                self.assertNotIn("missing-section", rules)

    def test_the_checker_alone_finds_a_field_too(self) -> None:
        for old, new in (
            ("Account 000-0", '"[number]"'),
            ("Site | 1 | 100", "[work] | 1 | 100"),
        ):
            with self.subTest(new=new):
                text = invoice().replace(old, new)
                report = check_writing.check_text(text, "invoice")
                self.assertEqual(report.verdict, "revise")
        report = check_writing.check_text(invoice(), "invoice")
        self.assertEqual(report.verdict, "ready")

    def test_a_file_with_only_settings_and_a_bill_is_checked(self) -> None:
        text = invoice("Site | 1 | [price]").split("# Invoice")[0]
        report = check_writing.check_text(
            text + "```items\nA | 1 | [b]\n```\n", "invoice"
        )
        self.assertEqual(report.verdict, "revise")

    def test_a_file_with_only_settings_is_not_a_document(self) -> None:
        for name in ("contract", "case-study"):
            with self.subTest(name=name):
                report = check_writing.check_text("---\ntitle: A\n---\n", name)
                self.assertEqual(report.verdict, "revise")

    def test_the_word_version_is_kept(self) -> None:
        for value in ("Version 2", "v2"):
            with self.subTest(value=value):
                shown = run(invoice(extra=f"version: {value}\n"))[2]
                self.assertIn(value, shown)
                self.assertNotIn(">ersion", shown)
                self.assertNotIn("vVersion", shown)

    def test_a_picture_alone_fills_a_section_in_word(self) -> None:
        png = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
            "YPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
        )
        text = CASE.format(approved="").split("The shop's own packing log")[0]
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "doc.md"
            source.with_name("log.png").write_bytes(png)
            source.write_text(text + "![](log.png)\n", encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                export_doc.main([str(source), "--to", "docx"])
            word = check_writing.read_docx(source.with_suffix(".docx"))
            source.with_name("empty.png").write_bytes(b"")
            for name in ("lost.png", "empty.png"):
                source.write_text(text + f"![]({name})\n", encoding="utf-8")
                shown = io.StringIO()
                with redirect_stderr(shown), redirect_stdout(io.StringIO()):
                    code = export_doc.main([str(source), "--to", "docx"])
                self.assertEqual((code, name in shown.getvalue()), (2, True))
            drawing = '<svg xmlns="http://www.w3.org/2000/svg" width="9" height="9"/>'
            source.with_name("log.svg").write_text(drawing, encoding="utf-8")
            source.write_text(text + "![](log.svg)\n", encoding="utf-8")
            with redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()):
                code = export_doc.main([str(source), "--to", "html,docx"])
                code_page = export_doc.main([str(source), "--to", "html"])
            self.assertTrue(source.with_suffix(".html").is_file())
        self.assertEqual((code, code_page), (3, 0))
        self.assertIn("![](picture)", word)
        self.assertEqual(check_writing.check_text(word, "case-study").verdict, "ready")

    def test_words_that_mean_not_yet_block_an_invoice(self) -> None:
        for word in (
            "TBD",
            "TODO",
            "{{account}}",
            "`{{order}}`",
            "`[SKU]`",
            "`PO [id]`",
            "`TODO`",
        ):
            with self.subTest(word=word):
                for text in (
                    invoice(f"Work {word} | 1 | 100"),
                    invoice(extra=f"note: {word}\n"),
                ):
                    report = check_writing.check_text(text, "invoice")
                    self.assertEqual(report.verdict, "revise")

    def test_a_table_emptied_in_word_is_not_a_source(self) -> None:
        text = CASE.format(approved="").split("The shop's own packing log")[0]
        text += "| | From |\n|---|---|\n| 12 | Log |\n"
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "doc.md"
            source.write_text(text, encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                export_doc.main([str(source), "--to", "docx"])
            full = source.with_suffix(".docx")
            with zipfile.ZipFile(full) as old:
                page = old.read("word/document.xml").decode("utf-8")
            start = page.rindex("<w:tr>")
            end = page.index("</w:tr>", start) + len("</w:tr>")
            blank = re.sub(r"(<w:t[ >][^<]*>|<w:t>)[^<]*", r"\1", page[start:end])
            words = [check_writing.read_docx(full)]
            shot = blank.replace("</w:p>", "<w:r><w:drawing/></w:r></w:p>", 1)
            for row in ("", blank, shot):  # deleted, only its words, a picture instead
                cut = Path(folder) / "cut.docx"
                with zipfile.ZipFile(cut, "w") as new:
                    new.writestr("word/document.xml", page[:start] + row + page[end:])
                words.append(check_writing.read_docx(cut))
        found = [check_writing.check_text(w, "case-study").verdict for w in words]
        self.assertEqual(found, ["ready", "revise", "revise", "ready"])

    def test_real_brackets_can_be_written(self) -> None:
        text = CASE.format(approved="") + "\n> \\[The list\\] saves us an hour.\n"
        code, _, shown, _ = run(text)
        self.assertEqual(code, 0)
        self.assertIn("[The list] saves", shown)
        for words in ("company name", "TODO"):
            code, _, shown, _ = run(text.replace("The list", words))
            self.assertEqual(code, 0)
            word = shown.split("\nWORD\n")[1]
            report = check_writing.check_text(word, "case-study")
            self.assertEqual(report.verdict, "ready")
        diagram = "\n```mermaid\nflowchart LR\nA[Checkout] --> B[Payment]\n```\n"
        code, result, _, _ = run(text + diagram)
        self.assertEqual(code, 0)
        self.assertGreaterEqual(result["outputs"][1]["check_score"], 85)
        address = "\n[Log](https://example.com/log?filter[status]=done)\n"
        self.assertEqual(run(text + address)[0], 0)
        unfinished = address.replace("done", "[report-id]")
        self.assertEqual(run(text + unfinished)[0], 1)
        sample = "\nWe read `rows[index]`.\n\n```\nrows[index]\n```\n"
        _, _, shown, _ = run(CASE.format(approved="") + sample)
        word = shown.split("\nWORD\n")[1]
        self.assertEqual(check_writing.check_text(word, "case-study").verdict, "ready")
        self.assertEqual(run(text + "\n~~~\ndeploy [options]\n~~~\n")[0], 0)
        self.assertEqual(run(text + "\nWe read `items[id]` first.\n")[0], 0)
        self.assertEqual(run(text + "\nUse order `[PO number]` here.\n")[0], 1)
        array = """\nIt sends `["paid", "shipped"]` and `["name", "email"]`.\n"""
        self.assertEqual(run(text + array)[0], 0)
        nested = "\n````markdown\n```sh\n# Run it\n```\n````\n"
        self.assertEqual(run(text + nested)[0], 0)
        self.assertEqual(run(text + "\nFor `[client's name]`.\n")[0], 1)
        bad = "\n[Log](https://example.com/[TODO])\n"
        self.assertEqual(run(text + bad)[0], 1)
        host = "\n[Log](https://[2001:db8::1]/log)\n"
        self.assertEqual(run(text + host)[0], 0)
        inline = "\n```code``` starts it.\n\nAsk [contact].\n\n```\nls\n```\n"
        self.assertEqual(run(text + inline)[0], 1)
        self.assertEqual(run(text + "\nQuote `PO [number]`.\n")[0], 1)
        self.assertEqual(run(text + "\nRun `deploy [options]`.\n")[0], 0)
        self.assertEqual(run(text + "\nQuote `PO-[number]`.\n")[0], 1)
        self.assertEqual(run(text + "\nSee `sftp://[client]/in`.\n")[0], 1)
        link = "\n[List](https://example.com/TODO.md?status=TODO), `a@example.com`.\n"
        link += "\n```\ndeploy [options]\n````\n"
        self.assertEqual(run(text + link)[0], 0)
        spans = "\nUse `[0]` first. Ask [contact] to check `packing.csv`.\n"
        self.assertEqual(run(text + spans)[0], 1)
        for tag in ("<BR>", '<br class="x">'):
            self.assertNotIn("&lt;", run(text + f"\nOne{tag}two\n")[2])
        for tag in ("DIV", "address", "time"):
            self.assertNotIn(f"&lt;{tag}", run(text + f"\n<{tag}>Notes</{tag}>\n")[2])
        card = "\n```kpi\n[number] | Orders\n```\n"
        self.assertEqual(run(text + diagram + card)[0], 1)

    def test_a_heading_without_words_is_not_a_section(self) -> None:
        text = CASE.format(approved="")
        empty = text.split("The shop's own packing log")[0]
        self.assertEqual(run(empty)[0], 1)
        for nothing in (
            "---",
            "- [ ]",
            ">",
            "1.",
            "+",
            "<BR>",
            '<br class="x">',
            "<p></p>",
        ):
            self.assertEqual(run(empty + nothing + "\n")[0], 1, nothing)
        self.assertEqual(run(empty + "<https://example.com/log>\n")[0], 0)
        nested = text.replace("Packing now takes one hour.\n", "")
        nested = nested.replace("## Where the numbers", "### Where the numbers")
        self.assertEqual(run(nested)[0], 1)
        deeper = nested.replace("The shop's own", "#### Log\n\nThe shop's own")
        self.assertEqual(run(deeper)[0], 1)
        between = nested.replace("### Where", "### After launch\n\n#### Where")
        self.assertEqual(run(between)[0], 1)
        nested = nested.replace("Where the numbers come from", "Source: packing logs")
        self.assertEqual(run(nested)[0], 1)
        parts = text.replace("Packing now", "### Results by month\n\nPacking now")
        self.assertEqual(run(parts)[0], 0)
        self.assertEqual(run(parts.replace("Results by month", "Measured time"))[0], 0)
        moved = empty.replace("## Where the numbers", "  ## Where the numbers")
        self.assertEqual(run(moved)[0], 1)
        self.assertEqual(run(empty + "```text\n```\n")[0], 1)
        xml = empty + '```xml\n<measurement before="3h" after="1h"/>\n```\n'
        self.assertEqual(run(xml)[0], 0)
        example = (
            text.split("## Where the numbers")[0] + "````markdown\n```sh\nls\n```\n"
        )
        example += "## Where the numbers come from\n\nLog\n````\n"
        self.assertEqual(run(example)[0], 1)
        table = empty + "| Number | From |\n|---|---|\n"
        self.assertEqual(run(table)[0], 1)
        self.assertEqual(run(table + "| 12 | Packing log |\n")[0], 0)
        for title in (
            "Source: packing logs",
            "**Source**",
            "Source \u2014 logs",
            "Source and dates",
            "Packing log source",
            "แหล่งข้อมูล",
        ):
            named = text.replace("Where the numbers come from", title)
            self.assertEqual(run(named)[0], 0)
        for title in ("Open-source tools", "Resources", "Source code"):
            other = text.replace("Where the numbers come from", title)
            self.assertEqual(run(other)[0], 1)
        self.assertEqual(run(empty + "```kpi\n1 | log\n```\n")[0], 0)

    def test_word_file_keeps_real_brackets_apart_from_fields(self) -> None:
        text = CASE.format(approved="") + "\n> \\[company name\\] saves an hour.\n"
        _, _, shown, _ = run(text)
        word = shown.split("\nWORD\n")[1]
        self.assertEqual(check_writing.check_text(word, "case-study").verdict, "ready")
        _, _, shown, _ = run(text.replace("company name", "**company name**"))
        word = shown.split("\nWORD\n")[1]
        self.assertEqual(check_writing.check_text(word, "case-study").verdict, "ready")
        blank = (TEMPLATES / "case-study.en.md").read_text(encoding="utf-8")
        word = run(blank)[2].split("\nWORD\n")[1]
        self.assertEqual(check_writing.check_text(word, "case-study").verdict, "revise")

    def test_a_field_forced_through_is_still_found_in_word(self) -> None:
        text = CASE.format(approved="") + "\nAsk [contact] about it.\n"
        code, _, shown, _ = run(text, "--force")
        self.assertEqual(code, 0)
        word = shown.split("\nWORD\n")[1]
        self.assertEqual(check_writing.check_text(word, "case-study").verdict, "revise")

    def test_signature_boxes_are_not_the_words_of_a_clause(self) -> None:
        text = CASE.format(approved="").replace(
            "---\n", "---\nsignoff: [Client, Us]\n", 1
        )
        code, _, shown, _ = run(text)
        page, word = shown.split("\nWORD\n")
        self.assertEqual((code, page.count('class="sig"')), (0, 2))
        self.assertNotIn("......", word)
        text = text.replace("[Client, Us]", '["[Client name]", Us]')
        word = run(text, "--force")[2].split("\nWORD\n")[1]
        self.assertEqual(check_writing.check_text(word, "case-study").verdict, "revise")

    def test_a_field_in_the_address_of_a_word_link_is_found(self) -> None:
        for end, verdict in (
            ("[report-id]", "revise"),
            ("7?filter[a]=b", "ready"),
            ("a%5Bfinal%5D.pdf", "ready"),
        ):
            text = CASE.format(approved="") + f"\n[Log](https://example.com/{end})\n"
            _, _, shown, _ = run(text, "--force")
            word = shown.split("\nWORD\n")[1]
            report = check_writing.check_text(word, "case-study")
            self.assertEqual(report.verdict, verdict)
        emptied = word.split("The shop's own packing log")[0]
        report = check_writing.check_text(emptied, "case-study")
        self.assertEqual(report.verdict, "revise")

    def test_one_heading_is_one_section_of_a_case_study(self) -> None:
        text = CASE.format(approved="").replace(
            "## The problem", "## Results before launch"
        )
        self.assertEqual(run(text)[0], 0)
        self.assertEqual(run(text.replace("## The result", "## Thanks"))[0], 1)
        both = CASE.format(approved="").replace("## The result", "## Thanks")
        both = both.replace(
            "## The problem", "## Results before and after\n\nFaster.\n\n## The problem"
        )
        self.assertEqual(run(both)[0], 0)

    def test_sections_may_be_top_level_headings(self) -> None:
        text = CASE.format(approved="")
        text = text.replace("# Orders are packed the same day\n", "", 1)
        self.assertEqual(run(text.replace("## ", "# "))[0], 0)

    def test_a_template_cannot_go_out_unfilled(self) -> None:
        for path in sorted(TEMPLATES.glob("*.md")):
            with self.subTest(name=path.name):
                text = path.read_text(encoding="utf-8")
                code, _, shown, _ = run(text.replace("status: template\n", ""))
                self.assertIn(code, (1, 2))
                self.assertEqual(shown, "")


if __name__ == "__main__":
    unittest.main()
