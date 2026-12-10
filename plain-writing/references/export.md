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
read error, 3 one format failed (the others were written; the message says why).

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
| `brand`, `color`, `footer` | Brand line, accent colour (`#1f4e79` default), footer text; `--brand`, `--color`, `--footer` override |
| `signoff: [ผู้จัดทำ, ผู้อนุมัติ]` | Signature boxes at the end, two per row |
| `note` | Replaces the draft or template note on the cover |
| `toc`, `orientation`, `lang` | Overrides described above |

`status: draft`, `review` or `proposed` adds the draft label and the cover note
"not binding until signed".

## Markdown that is supported

Headings `#` to `####`, paragraphs, **bold**, *italic*, `code`, links, line
breaks (`<br>` or two trailing spaces), bullet, numbered and task lists nested
to four levels, pipe tables with alignment, block quotes, fenced code, images
on their own line (PNG or JPEG for DOCX; any browser format for PDF), `---`
rules and page breaks (`<!-- pagebreak -->`). HTML comments are dropped.

Not supported: footnotes, raw HTML blocks, merged table cells, images inside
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
