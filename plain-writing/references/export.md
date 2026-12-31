# Exporting documents to DOCX and PDF

`scripts/export_doc.py` turns one Markdown file into a Word file and a PDF
with the same content. Both come from one parsed copy of the document, so a
heading, list or table that is in one is in the other.

```bash
python3 plain-writing/scripts/export_doc.py report.md                 # PDF + DOCX next to the source
python3 plain-writing/scripts/export_doc.py proposal.md --to pdf --out dist/
python3 plain-writing/scripts/export_doc.py 01-prd.md --type template --to docx
python3 plain-writing/scripts/export_doc.py report.md --json          # summary for scripts
```

Exit codes: 0 exported, 1 stopped by the checker (nothing written), 2 usage or
read error (also a wrong logo, card or chart), 3 one format failed (the others
were written; the message says why), 4 the PDF was written but the layout check
found something to fix before sending.

## Layout by type

The type comes from `--type`, else frontmatter `doc_type` (or `type`), else
`generic`. `status: template` always means the template layout.

| Type | Page 1 | Then | Checker type |
|---|---|---|---|
| `report`, `proposal` | Cover: brand, subtitle, title, details table, draft note | Contents (long documents), body, signatures | same |
| any document-pack type (`prd`, `architecture`, `runbook`, ...) | Cover | as above | `generic` |
| `template` | Cover, labelled template | as above; `[placeholders]` allowed | `template` |
| `memo`, `status` | Memo heading: To, From, CC, Date, Subject | body, no cover | same |
| `generic` | Title | body | `generic` |
| `invoice`, `contract` | Number, dates, both sides | body, signatures | same; `template` when `status: template` |
| `case-study` | Title, client details | body | as above |

`email` and `post` are not exported; they are sent as text.

Every page after the first carries the short title (top left), document ID,
version and a draft or template label (top right), the footer text (bottom
left) and "หน้า X / Y" or "Page X / Y" (bottom right). Labels are Thai when the
document is mostly Thai, English otherwise; `lang: th|en` overrides.

The contents page appears when the document has at least three main sections
and about four pages of text (`toc: true` or `toc: false` overrides). The
whole document turns landscape when it has three or more tables of eight or
more columns, or with `orientation: landscape`.

## Frontmatter keys

| Key | Used for |
|---|---|
| `title` | Cover and header; else the only `#` heading |
| `subtitle` or `description` | Line under the brand on the cover |
| `doc_id`, `version`, `date` (or `updated`), `status` | Cover details and header |
| `client` (or `prepared_for`), `author` (or `prepared_by`, `owner`) | Cover details; `author` is also the DOCX author |
| `to`, `from`, `cc`, `subject` | Memo heading |
| `brand`, `color`, `footer` | Brand line, accent colour (`#1f4e79` default), footer text; `--brand`, `--color`, `--footer` override. A `brand` that has a kit brings its own colour, fonts, logo and footer, see Brand kits |
| `logo` | PNG, JPEG or SVG file, path from the document; `--logo` overrides. On the cover or above the title, and small in the page header after page 1 (PDF). A wrong path stops the export |
| `signoff: [ผู้จัดทำ, ผู้อนุมัติ]` | Signature boxes at the end, two per row |
| `note` | Replaces the draft or template note on the cover |
| `toc`, `orientation`, `lang` | Overrides described above |

`status: draft`, `review` or `proposed` adds the draft label and the cover note
"not binding until signed".

## Brand kits

`brand: example-shop` (the kit's folder name, its `name` or an alias) gives the
document that brand's colour, fonts, logo and footer. `color`, `logo` and
`footer` in the document still win. A brand without a kit stays a plain brand
line in the default look. The run prints which kit it used; `brand_kit` in the
JSON summary is `null` when there was none.

```bash
python3 plain-writing/scripts/brand_kit.py          # the kits on this machine
python3 plain-writing/scripts/brand_kit.py check    # exit 1 when one is broken
```

Kits are folders with a `kit.json` in `~/.config/plain-writing/brands` (kept on
this machine) or `~/.config/plain-writing/brands-shared` (a synced copy), or in
the folders of `PLAIN_WRITING_BRANDS`. They are kept in a private repository, never
here: they name clients and brands that must not be linked in public. The fields
are listed at the top of `scripts/brand_kit.py`. Rules:

- `color` is used for headings and under white table text, so it needs a
  contrast of 4.5 on white. For a pale brand colour, use the brand's darker one and put the pale one in `accent`, which only decorates
  (cover band, title line).
- Every font named in `body` or `heading` needs a file in `font_files`, with a
  licence that allows embedding, one file per weight (no variable fonts). List the Latin font first and the Thai one last.
- A broken kit stops the export instead of sending a half-branded file.
- The DOCX names the kit's fonts but does not carry them: a reader without them
  sees a substitute. Send the PDF when the look matters. `logo_docx` is the PNG
  for Word, which cannot take the SVG.

## Invoices, contracts and case studies

Copy a blank one from `templates/` (`invoice`, `contract`, `case-study`, each
`.th.md` and `.en.md`), fill every `[field]`, delete `status: template`, export.
A `[field]` left anywhere, also in the settings at the top, blocks the file.
`payment` needs a number or a link to pay at, not only the name of a bank.
Words that really stand in brackets, as in a quote, are written `\[like this\]`.
Quote a field in the settings: `doc_id: "[number]"`.

| Key | Used for |
|---|---|
| `seller`, `client` | Lists, one line of the address block each; the first line is the name |
| `doc_id`, `date`, `due` | Number and dates, written `2027-01-31`; Thai files show the Buddhist year |
| `payment` | Invoice, required: a list with the bank, account name and number. Printed under the bill as How to pay |
| `vat_registered: yes` | Allows `vat` in the bill. Only for a seller who is registered |
| `legal_reviewed_on: 2027-01-04`, `legal_reviewed_by: A. Lawyer` | Contract: the day it was read and by whom. Without both the file says draft |
| `client_approved_on: 2027-01-04`, `client_approved_by: Ms A`, `client_approved_how: email` | Case study: the day, who allowed it and how, one word: email, line, chat, message, letter, signed, phone, meeting or contract (or the same in Thai). Without all three the file says do not publish. None of these is printed |
| `industry`, `service`, `period` | Case study details |

````markdown
```items
currency: THB
discount: 500
withholding: 3
Website, payment 1 of 3 (50%) | 1 job | 30,000
Extra pages | 3 pages | 1,500
```
````

`items`: settings first, then `description | quantity | unit price`. A quantity is one
plain number and one word for the unit: `2.5 hours`, not `2 hours 30 minutes`
or `1 and a half hours`. Metres need a space, `3 m`: `3m` is refused because it also
reads as three million. The export
works out every amount and total, so never type them. Settings, all optional:
`currency` (THB), `discount` and `paid` (amounts), `vat` and `withholding`
(percent). Withholding is taken on the part of this payment before VAT. Look the
rates up at the Revenue Department; the tool does not know them. For work paid
in stages, bill the stage as one line. Amounts typed into the DOCX afterwards are
not recalculated: change the Markdown and export again.

The title of an invoice is `Invoice` or `ใบแจ้งหนี้` and nothing else, because a tax
invoice and a receipt have their own legal form; name the work in `subtitle`. An issued invoice is not edited: cancel it and issue a new
number. The contract text is a starting point that a lawyer has not read. A case
study uses the client's real name, words and numbers only with permission, and
says where each number comes from.

## Number cards and charts

Write the numbers in the document; the PDF draws them and the DOCX shows the
same numbers as a table.

````markdown
```kpi
623 | คลิกต่อสัปดาห์ | ▼ 27% จาก 854 | bad
17 จาก 33 | คำค้นที่อันดับดีขึ้น
```

```chart
type: line
title: คลิกจาก Google รายวัน
note: ที่มา Google Search Console
| วัน | คลิก |
|---|---|
| 1 ธ.ค. | 125 |
| 2 ธ.ค. | 134 |
```
````

`kpi`: one card a line, 1 to 8 cards: value, label, then optional change and
`good` or `bad` (the colour; a fall can be good, so the writer says which).
Write the direction in the change text too, never by colour alone.

`chart`: settings first, then a table with names in the first column and 1 to 3
number columns.

| Setting | Meaning |
|---|---|
| `type` | `line` for change over time, `bar` to compare names (long names fit), `column` for a few short periods |
| `title` | Required. Say what is counted |
| `unit`, `note` | Unit after the title; source or remark under the chart |
| `compare: true` | Two columns, before and after: the earlier one grey, the later one in the brand colour |
| `mark: <row name> \| <words>` | Line only: shade from that row to the end, with a remark |

Axes start at zero. `-` or an empty cell means no value: a line shows a gap and
a bar shows `-`. Text that is not a number, a negative bar, or columns that do not
fit side by side stop the export with the reason. Rankings, where lower is
better, read better as a table.

## Layout check

Every PDF is checked right after it is written (`scripts/check_pdf.py`).

| Must fix (exit 4) | Worth a look |
|---|---|
| content wider than the page or its box; missing picture or diagram; chart text cut or overlapping; jump to a heading that is not there; blank page; font not embedded; letter the font does not have (no Thai font on the machine); web link answering 404 or 410 | picture under 110 dpi; page with about one line on it; file over 10 MB; no title in the file; web link that could not be opened |

Web links are opened only with `--check-links`; without it the result says how
many were not tried. `check_pdf.py any.pdf` checks a PDF from another tool, the
file part only. The check does not judge taste or whether the numbers are right:
still look at every page.

## Markdown that is supported

Headings `#` to `####`, paragraphs, **bold**, *italic*, `code`, links, line
breaks (`<br>` or two trailing spaces), bullet, numbered and task lists nested
to four levels, pipe tables with alignment, block quotes, fenced code, images
on their own line (PNG or JPEG for DOCX; any browser format for PDF), `---`
rules and page breaks (`<!-- pagebreak -->`). HTML comments are dropped.

Not supported: footnotes, reference links (`[words][name]`; write `[words](address)`), raw HTML blocks, merged table cells, images inside
a sentence (only their alt text is kept). Mermaid diagrams are drawn in the
PDF (needs internet for the diagram library); the DOCX shows a note pointing
to the PDF.

## Formats and machines

- DOCX needs only Python. Fonts: Sarabun; Word substitutes a Thai font where
  Sarabun is not installed, so send the PDF when exact layout matters.
- PDF needs a Chromium-based browser: `CHROME_BIN`, Playwright's
  `chrome-headless-shell`, Google Chrome or `chromium`. The PDF embeds the
  fonts it used. `--font-dir` points to `Sarabun-Regular.ttf` and
  `Sarabun-Bold.ttf` when the machine has no Sarabun.
- `--to html` (or `--keep-html` with PDF) keeps the print page for a browser
  preview.

The table of contents in the DOCX is a Word field with links; right-click it
and choose Update Field to add page numbers. The PDF contents list links to
each section.
