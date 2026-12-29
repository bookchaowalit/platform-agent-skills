#!/usr/bin/env python3
"""Invoices, contracts and case studies: the sums, the page head and the rules.

Used by export_doc.py. The writer gives quantities, prices and rates in an
``items`` block; every amount and total is worked out here, so a total can never
disagree with its lines. Each type also has one rule that a layout cannot show:
an invoice never charges VAT unless the seller is registered, a contract stays a
draft until a lawyer has read it, and a case study stays a draft until the
client has said yes. Standard library only.
"""

from __future__ import annotations

import datetime as dt
import html
import re
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from check_writing import FIELD as LEFTOVER
from doc_model import Block, Document, Heading, Items, Paragraph, Span, Table

TYPES = ("invoice", "contract", "case-study")
# ISO 4217: the codes in use, so a typo such as TBH stops the export.
CODES = """
AED AFN ALL AMD AOA ARS AUD AWG AZN BAM BBD BDT BGN BHD BIF BMD BND BOB BRL BSD BTN BWP
BYN BZD CAD CDF CHF CLF CLP CNY COP CRC CUP CVE CZK DJF DKK DOP DZD EGP ERN ETB EUR FJD
FKP GBP GEL GHS GIP GMD GNF GTQ GYD HKD HNL HTG HUF IDR ILS INR IQD IRR ISK JMD JOD JPY
KES KGS KHR KMF KPW KRW KWD KYD KZT LAK LBP LKR LRD LSL LYD MAD MDL MGA MKD MMK MNT MOP
MRU MUR MVR MWK MXN MYR MZN NAD NGN NIO NOK NPR NZD OMR PAB PEN PGK PHP PKR PLN PYG QAR
RON RSD RUB RWF SAR SBD SCR SDG SEK SGD SHP SLE SOS SRD SSP STN SVC SYP SZL THB TJS TMT
TND TOP TRY TTD TWD TZS UAH UGX USD UYI UYU UYW UZS VED VES VND VUV WST XAF XCD XCG XOF
XPF YER ZAR ZMW ZWG
"""
CURRENCIES = set(re.findall(r"\w+", CODES))
# Currencies without cents, then those with three and four decimals.
WHOLE = "BIF CLP DJF GNF ISK JPY KMF KRW PYG RWF UGX UYI VND VUV XAF XOF XPF"
DECIMALS = dict.fromkeys(re.findall(r"\w+", WHOLE), 0)
DECIMALS |= dict.fromkeys(("BHD", "IQD", "JOD", "KWD", "LYD", "OMR", "TND"), 3)
DECIMALS |= {"CLF": 4, "UYW": 4}
NUMBER = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+")
# A number, then one word for the unit, without digits or a number word. "1 000", "1/2", "2 x 3", "1e3", "50%", "3k" and
# "2 hours 30 minutes" are more than one plain number.
COUNTS = r"(?:half|quarter|dozen|doz|dz|gross|hundred|thousand|lakh|crore|[mbtr]+illion|[mbt]l?n|mil)s?(?![\w-])"
THAI_COUNTS = "ครึ่ง|โหล|(?<!ส)ร้อย|พัน(?!ธ)|หมื่น|แสน|ล้าน"
# On purpose: 3m is refused, as it is read as three million too; metres are written 3 m.
QUANTITY = re.compile(
    rf"([\d,.]+)(?:(?!\s*[kKMB](?![\w/])|m(?![\w/])|(?i:[\s(]*(?:{COUNTS})|.*(?:{THAI_COUNTS})))\s*(?:[^\W\d_]|\()[^\s\d]*)?"
)
# The ways a client can say yes. A list, so that "email sent, no reply" is not one of them.
WAYS = {
    "email",
    "line",
    "chat",
    "message",
    "letter",
    "signed",
    "phone",
    "meeting",
    "contract",
    "อีเมล",
    "ไลน์",
    "แชท",
    "ข้อความ",
    "จดหมาย",
    "หนังสือ",
    "ลงนาม",
    "โทรศัพท์",
    "ประชุม",
    "สัญญา",
}
# Words for an answer that is not there yet.
NOBODY = re.compile(
    r"(?i)\W*(?:n\W?a|(?:none|no)\b.*|yes|nobody|unknown|anonymous|some ?(?:one|body)|(?:pending|a?waiting|not|to be)\b.*|tb[acd]|ไม่.*|ยังไม่.*|รอ(?:\s|ลูกค้า|ทนาย|ตรวจ|ตอบ|คำตอบ|อนุมัติ|ยืนยัน|ผล).*|รอ)\W*"
)
# Nothing else: a tax invoice or a receipt has its own legal form.
INVOICE_TITLES = ("invoice", "ใบแจ้งหนี้", "ใบแจ้งหนี้ / invoice", "invoice / ใบแจ้งหนี้")
YES = {"yes", "true", "1"}
SCALARS = ("title", "doc_id", "date", "due", "vat_registered")
# The day, then who, then (for a client) how. Each has a line of its own to fill in.
GATES = {
    "contract": ("legal_reviewed_on", "legal_reviewed_by"),
    "case-study": ("client_approved_on", "client_approved_by", "client_approved_how"),
}

LABELS = {
    "th": {
        "number": "เลขที่",
        "contract_number": "เลขที่สัญญา",
        "date": "วันที่",
        "due": "ครบกำหนดชำระ",
        "payment": "การชำระเงิน",
        "version": "ฉบับ",
        "invoice_seller": "ผู้ออกใบแจ้งหนี้",
        "invoice_client": "เรียกเก็บจาก",
        "contract_seller": "ผู้ให้บริการ",
        "contract_client": "ผู้ว่าจ้าง",
        "client": "ลูกค้า",
        "industry": "ธุรกิจ",
        "service": "งานที่ทำ",
        "period": "ช่วงเวลา",
        "description": "รายการ",
        "quantity": "จำนวน",
        "price": "ราคาต่อหน่วย",
        "amount": "จำนวนเงิน",
        "subtotal": "รวมเป็นเงิน",
        "discount": "ส่วนลด",
        "net": "ยอดหลังหักส่วนลด",
        "vat": "ภาษีมูลค่าเพิ่ม",
        "total": "รวมทั้งสิ้น",
        "paid": "ชำระแล้ว",
        "balance": "ยอดที่ต้องชำระ",
        "withholding": "หัก ณ ที่จ่าย",
        "transfer": "ยอดโอนสุทธิ",
        "auto": "คิดให้อัตโนมัติ",
        "invoice_draft": "ฉบับร่าง ยังไม่ใช่ใบแจ้งหนี้ที่ออกแล้ว",
        "contract_draft": "ฉบับร่างเพื่อพิจารณา ยังไม่ผ่านการตรวจทางกฎหมาย และยังไม่มีผลจนกว่าจะลงนาม",
        "contract_review": "ฉบับร่างเพื่อพิจารณา ยังไม่มีผลจนกว่าจะลงนาม",
        "case-study_draft": "ฉบับร่าง รอลูกค้าอนุญาต ห้ามเผยแพร่",
        "case-study_review": "ฉบับร่าง ห้ามเผยแพร่",
    },
    "en": {
        "number": "Number",
        "contract_number": "Contract number",
        "date": "Date",
        "due": "Payment due",
        "payment": "How to pay",
        "version": "Version",
        "invoice_seller": "From",
        "invoice_client": "Bill to",
        "contract_seller": "Service provider",
        "contract_client": "Client",
        "client": "Client",
        "industry": "Business",
        "service": "Work",
        "period": "Period",
        "description": "Description",
        "quantity": "Quantity",
        "price": "Unit price",
        "amount": "Amount",
        "subtotal": "Subtotal",
        "discount": "Discount",
        "net": "After discount",
        "vat": "VAT",
        "total": "Total",
        "paid": "Already paid",
        "balance": "Amount due",
        "withholding": "Withholding tax",
        "transfer": "Net transfer",
        "auto": "worked out for you",
        "invoice_draft": "Draft. This invoice has not been issued.",
        "contract_draft": "Draft for review. No legal review yet. Not binding until signed.",
        "contract_review": "Draft for review. Not binding until signed.",
        "case-study_draft": "Draft. Waiting for the client's permission. Do not publish.",
        "case-study_review": "Draft. Do not publish.",
    },
}
MONTHS = {
    "th": [
        "มกราคม",
        "กุมภาพันธ์",
        "มีนาคม",
        "เมษายน",
        "พฤษภาคม",
        "มิถุนายน",
        "กรกฎาคม",
        "สิงหาคม",
        "กันยายน",
        "ตุลาคม",
        "พฤศจิกายน",
        "ธันวาคม",
    ],
    "en": [
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ],
}


# --- Money ---------------------------------------------------------------------


def _decimal(value: str, what: str, most: int | None = None) -> Decimal | None:
    """The number, or None for a [placeholder] in a blank template."""
    if LEFTOVER.search(value):
        return None
    if not NUMBER.fullmatch(value):
        raise ValueError(f"items: {what} must be a plain number, got {value!r}")
    number = Decimal(value.replace(",", ""))
    if most is not None and number > most:
        raise ValueError(f"items: {what} is over {most}, got {value!r}")
    return number


@dataclass
class Line:
    description: str
    quantity: str
    price: str
    amount: str


@dataclass
class Bill:
    currency: str
    lines: list[Line]
    totals: list[tuple[str, str]] = field(default_factory=list)  # label, amount
    due: Decimal | None = None  # what the client owes; None in a blank template
    charges_vat: bool = False


def bill(block: Items, lang: str) -> Bill:
    """Work out every amount from the quantities, prices and rates."""
    words = LABELS[lang]
    settings = block.settings
    currency = settings.get("currency", "THB").upper()
    if currency not in CURRENCIES and not LEFTOVER.search(currency):
        raise ValueError(
            f"items: currency must be an ISO code like THB, got {currency!r}"
        )
    cent = Decimal(1).scaleb(-DECIMALS.get(currency, 2))

    def money(value: Decimal) -> Decimal:
        return value.quantize(cent, rounding=ROUND_HALF_UP)

    def show(value: Decimal | None) -> str:
        return words["auto"] if value is None else f"{value:,}"

    lines, amounts = [], []
    for description, quantity, price in block.rows:
        count = QUANTITY.fullmatch(quantity)
        if (
            count
            and any(
                c.isnumeric() and c not in "\u00b2\u00b3"  # square and cubic metres
                for c in quantity[count.end(1) :]
            )
        ):
            count = None  # 3\u00bd hours
        if not count and not LEFTOVER.search(quantity):
            raise ValueError(
                f"items: quantity must be one number and a unit, like 3 pages or 3 m, got {quantity!r}"
            )
        many = _decimal(count.group(1), "quantity") if count else None
        each = _decimal(price, "price")
        amount = None if many is None or each is None else money(many * each)
        amounts.append(amount)
        shown = price if each is None else f"{each:,}"
        if each is not None and each == money(each):
            shown = f"{money(each):,}"
        lines.append(Line(description, quantity, shown, show(amount)))

    def setting(name: str, most: int | None = None) -> Decimal | None:
        return _decimal(settings.get(name, "0"), name, most)

    discount, paid = setting("discount"), setting("paid")
    vat, withholding = setting("vat", 100), setting("withholding", 100)
    result = Bill(currency, lines, charges_vat=vat is None or vat > 0)
    known = [a for a in amounts if a is not None]
    if (
        len(known) < len(amounts)
        or discount is None
        or paid is None
        or vat is None
        or withholding is None
    ):
        result.totals = [(words["total"], words["auto"])]
        return result
    subtotal = sum(known, Decimal(0))
    discount, paid = money(discount), money(paid)
    net = subtotal - discount
    tax = money(net * vat / 100)
    total = net + tax
    balance = total - paid
    if net < 0 or balance < 0:
        raise ValueError(
            f"items: discount or paid is over the bill (total {total:,}, already paid {paid:,})"
        )
    # Tax is withheld from this payment only, on its part before VAT.
    # Divide last: a rounded share would lose a cent.
    held = money(net * balance * withholding / (total * 100)) if total else total
    rows = result.totals
    if discount or tax:
        rows.append((words["subtotal"], show(subtotal)))
    if discount:
        rows.append((words["discount"], f"-{discount:,}"))
        if tax:
            rows.append((words["net"], show(net)))
    if tax:
        rows.append((f"{words['vat']} {vat.normalize():f}%", show(tax)))
    rows.append((words["total"], show(total)))
    if paid:
        rows.append((words["paid"], f"-{paid:,}"))
        rows.append((words["balance"], show(balance)))
    if held:
        rows.append(
            (f"{words['withholding']} {withholding.normalize():f}%", f"-{held:,}")
        )
        rows.append((words["transfer"], show(balance - held)))
    result.due = balance
    return result


DIGITS = ["ศูนย์", "หนึ่ง", "สอง", "สาม", "สี่", "ห้า", "หก", "เจ็ด", "แปด", "เก้า"]
PLACES = ["", "สิบ", "ร้อย", "พัน", "หมื่น", "แสน"]


def _thai_number(number: int, after_million: bool = False) -> str:
    if number >= 1_000_000:
        rest = number % 1_000_000
        tail = _thai_number(rest, True) if rest else ""
        return _thai_number(number // 1_000_000) + "ล้าน" + tail
    out = ""
    text = str(number)
    for index, char in enumerate(text):
        digit, place = int(char), len(text) - 1 - index
        if not digit:
            continue
        if place == 1 and digit <= 2:
            out += "สิบ" if digit == 1 else "ยี่สิบ"
        elif place == 0 and digit == 1 and (number > 1 or after_million):
            out += "เอ็ด"
        else:
            out += DIGITS[digit] + PLACES[place]
    return out or DIGITS[0]


def baht_text(amount: Decimal) -> str:
    """12,500.50 as Thai words, the way Thai invoices repeat the total."""
    baht, satang = divmod(int((amount * 100).to_integral_value(ROUND_HALF_UP)), 100)
    words = f"{_thai_number(baht)}บาท" if baht or not satang else ""
    return words + (f"{_thai_number(satang)}สตางค์" if satang else "ถ้วน")


def in_words(result: Bill, lang: str) -> str:
    if result.due is None or result.currency != "THB" or lang != "th":
        return ""
    # Named, because the last figure in the bill may be the lower net transfer.
    paid = any(label == LABELS[lang]["balance"] for label, _ in result.totals)
    return f"{LABELS[lang]['balance' if paid else 'total']}: {baht_text(result.due)}"


def items_html(block: Items, lang: str) -> str:
    result, words = bill(block, lang), LABELS[lang]
    esc = html.escape
    rows = "".join(
        f"<tr><td>{esc(line.description)}</td><td>{esc(line.quantity)}</td>"
        f"<td>{esc(line.price)}</td><td>{esc(line.amount)}</td></tr>"
        for line in result.lines
    )
    heads = [words[k] for k in ("description", "quantity", "price")]
    heads.append(f"{words['amount']} ({result.currency})")
    head = "".join(f"<th>{esc(h)}</th>" for h in heads)
    totals = "".join(
        f"<tr><th>{esc(label)}</th><td>{esc(value)}</td></tr>"
        for label, value in result.totals
    )
    said = in_words(result, lang)
    said = f'<div class="in-words">{said}</div>' if said else ""
    return (
        f'<div class="tbl items"><table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>'
        f'<div class="totals"><table>{totals}</table>{said}</div>'
    )


def items_table(block: Items, lang: str) -> tuple[Table, str]:
    """The same amounts as one table for the DOCX, and the total in words."""
    result, words = bill(block, lang), LABELS[lang]
    heads = [words[k] for k in ("description", "quantity", "price")]
    heads.append(f"{words['amount']} ({result.currency})")
    rows = [
        [[Span(c)] for c in (x.description, x.quantity, x.price, x.amount)]
        for x in result.lines
    ]
    rows += [
        [[Span(label, bold=True)], [Span("")], [Span("")], [Span(value, bold=True)]]
        for label, value in result.totals
    ]
    table = Table([[Span(h)] for h in heads], rows, ["left", "right", "right", "right"])
    return table, in_words(result, lang)


# --- Page head -------------------------------------------------------------------


def _date(value: str) -> dt.date | None:
    try:
        return dt.date.fromisoformat(value.strip())
    except ValueError:
        return None


def show_date(value: str, lang: str) -> str:
    day = _date(value)
    if not day:
        return value
    year = day.year + 543 if lang == "th" else day.year
    return f"{day.day} {MONTHS[lang][day.month - 1]} {year}"


def approved(doc: Document, layout: str) -> bool:
    """Every gate key is filled in and the day is not in the future."""
    day, who, *how = (doc.meta_str(key).strip() for key in GATES[layout])
    on = _date(day)
    named = re.search(r"[^\W\d_]", who) and not NOBODY.fullmatch(who)
    waits = re.search(r"(?i)\b(?:pending|a?waiting|not|unknown|reply)\b", who)
    return bool(
        on
        and on <= dt.date.today()
        and named
        and not waits
        and all(way.lower() in WAYS for way in how)
    )


def draft_note(doc: Document, layout: str, lang: str, is_draft: bool) -> str:
    """The reason this file is still a draft; nothing when it is final."""
    if layout in GATES and not approved(doc, layout):
        return LABELS[lang][f"{layout}_draft"]
    if not is_draft:
        return ""
    return LABELS[lang]["invoice_draft" if layout == "invoice" else f"{layout}_review"]


def head_rows(doc: Document, layout: str, lang: str) -> list[tuple[str, str]]:
    words = LABELS[lang]
    if layout == "case-study":
        keys = ("client", "industry", "service", "period")
        pairs = [(words[k], doc.meta_str(k)) for k in keys]
    else:
        number = "number" if layout == "invoice" else "contract_number"
        pairs = [
            (words[number], doc.meta_str("doc_id")),
            (words["version"], re.sub(r"^[vV](?=\d)", "", doc.meta_str("version"))),
            (words["date"], show_date(doc.meta_str("date"), lang)),
            (words["due"], show_date(doc.meta_str("due"), lang)),
        ]
    return [(label, value) for label, value in pairs if value]


def parties(doc: Document, layout: str, lang: str) -> list[tuple[str, list[str]]]:
    if layout == "case-study":
        return []
    return [
        (LABELS[lang][f"{layout}_{side}"], party(doc, side))
        for side in ("seller", "client")
    ]


def party(doc: Document, side: str) -> list[str]:
    value = doc.meta.get(side)
    return [value] if isinstance(value, str) and value else doc.meta_list(side)


def with_payment(doc: Document, body: list[Block], lang: str) -> list[Block]:
    """The payment lines from the top of the file, placed right under the bill."""
    lines = party(doc, "payment")
    out: list[Block] = []
    for block in body:
        out.append(block)
        if isinstance(block, Items):
            out.append(Heading(2, [Span(LABELS[lang]["payment"])]))
            out.append(Paragraph([Span("\n".join(lines))]))
    return out


def head_html(
    doc: Document, layout: str, lang: str, title: str, brand: str, note: str
) -> str:
    esc = html.escape
    rows = "".join(
        f"<tr><th>{esc(k)}</th><td>{esc(v)}</td></tr>"
        for k, v in head_rows(doc, layout, lang)
    )
    sides = "".join(
        f'<div class="party"><div class="side">{esc(label)}</div>'
        + "".join(f"<div>{esc(line)}</div>" for line in lines)
        + "</div>"
        for label, lines in parties(doc, layout, lang)
    )
    sides = f'<div class="parties">{sides}</div>' if sides else ""
    subtitle = doc.meta_str("subtitle", "description")
    sub = f'<p class="biz-sub">{esc(subtitle)}</p>' if subtitle else ""
    warn = f'<p class="biz-note">{esc(note)}</p>' if note else ""
    return (
        f'<header class="biz {layout}"><div class="biz-top"><div class="biz-brand">{brand}</div>'
        f'<div class="biz-id"><h1>{esc(title)}</h1>{sub}<table>{rows}</table></div></div>{warn}{sides}</header>'
    )


CSS = """
.biz{margin-bottom:18px}
.biz-top{display:grid;grid-template-columns:1fr 1fr;gap:10mm;align-items:start;border-bottom:3px solid var(--accent);padding-bottom:12px}
.biz h1{font-size:22pt;line-height:1.3;color:var(--brand);margin:0 0 6px}
.biz-id table{width:auto;font-size:10pt} .biz-id th,.biz-id td,.biz-id tbody tr:nth-child(even) td{background:none;border:none;padding:2px 14px 2px 0;text-align:left;color:var(--ink)}
.biz-id th{color:var(--muted);font-weight:400;white-space:nowrap}
.contract .biz-top,.case-study .biz-top{display:block} .contract .biz-brand,.case-study .biz-brand{margin-bottom:8px}
.biz-sub{color:var(--muted);margin:0 0 10px;font-size:11.5pt}
.biz-note{border:1px solid #b42318;color:#b42318;font-weight:700;font-size:9.5pt;padding:5px 10px;margin:12px 0 0}
.contract~p,.contract~.closing p,.contract~.tbl{font-size:10.5pt;line-height:1.55;margin-top:5px;margin-bottom:7px}
.contract~h2,.case-study~h2{font-size:13pt;margin:15px 0 5px;padding-bottom:2px}
.closing{break-inside:avoid} .closing .signoff{gap:2mm 12mm;margin-top:6px}
.parties{display:grid;grid-template-columns:1fr 1fr;gap:10mm;margin-top:14px;font-size:10pt;line-height:1.5}
.party{overflow-wrap:break-word;min-width:0} .party div:nth-child(2){font-weight:700}
.party .side{color:var(--muted);font-size:9pt}
.items{margin-bottom:0} .items th:first-child,.items td:first-child{text-align:left;width:46%}
.items th,.items td{text-align:right} .items td{font-size:10pt}
.totals{margin:8px 0 18px auto;width:86mm;break-inside:avoid;break-before:avoid}
.totals th,.totals td,.totals tbody tr:nth-child(even) td{background:none;border:none;color:var(--ink);font-size:10pt;padding:3px 6px;font-weight:400}
.totals th{text-align:left} .totals td{text-align:right;white-space:nowrap}
.totals tr:last-child th,.totals tr:last-child td{font-weight:700;font-size:12.5pt;color:var(--brand)!important;border-top:2px solid var(--brand);padding-top:6px}
.in-words{text-align:right;font-size:9.5pt;color:var(--muted);padding:2px 6px}
"""


# --- Rules -----------------------------------------------------------------------


def validate(
    doc: Document, blocks: list[Block], layout: str, lang: str, blank: bool
) -> None:
    """Stop the export when a fact the document cannot do without is missing."""
    for key in SCALARS:
        if isinstance(doc.meta.get(key), list) and doc.meta[key]:
            raise ValueError(f"{key} is one value; put a [field] in quotes")
    if layout == "case-study":
        return
    needed = ["doc_id", "date", "seller", "client"]
    needed += ["due", "payment"] if layout == "invoice" else []
    missing = [key for key in needed if not re.search(r"\w", doc.meta_str(key))]
    if missing:
        raise ValueError(f"{layout} needs {', '.join(missing)} at the top of the file")
    pay = doc.meta_str("payment")
    if layout == "invoice" and not blank and not re.search(r"\d|@|://|\[", pay):
        raise ValueError(
            "payment needs an account or PromptPay number, or a link to pay at"
        )
    days = {}
    for key in ("date", "due"):
        value = doc.meta_str(key)
        days[key] = _date(value)
        if value and not days[key] and not (blank and LEFTOVER.search(value)):
            raise ValueError(f"{key} must look like 2027-01-31, got {value!r}")
    if layout == "contract":
        if len(doc.meta_list("signoff")) < 2:
            raise ValueError("contract needs signoff with both sides")
        if not blocks or not isinstance(blocks[-1], Paragraph):
            raise ValueError(
                "end the contract with a sentence, so the signatures stay with its words"
            )
        return
    if days["date"] and days["due"] and days["due"] < days["date"]:
        raise ValueError("due is before the invoice date")
    if doc.title.strip().lower() not in INVOICE_TITLES:
        raise ValueError(
            "the title of an invoice is Invoice or ใบแจ้งหนี้; name the work in subtitle "
            "(a tax invoice or a receipt has its own legal form)"
        )
    items = [b for b in blocks if isinstance(b, Items)]
    if len(items) != 1:
        raise ValueError(f"invoice needs exactly one items block, got {len(items)}")
    registered = doc.meta_str("vat_registered").lower() in YES
    if bill(items[0], lang).charges_vat and not registered:
        raise ValueError(
            "vat is only for a VAT-registered seller; remove it, or set vat_registered: yes when that is true"
        )
