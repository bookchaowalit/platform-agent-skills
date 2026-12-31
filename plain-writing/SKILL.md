---
name: plain-writing
description: Write and review Thai or English documents so they read as written by a person and are ready to send - reports, proposals, memos, emails, status updates, client packs and posts. Use when drafting or editing any text other people will read, when asked to make text sound less like AI, natural, human or plain, when checking whether a document is ready to send, or before exporting a document to DOCX or PDF. Runs a checker for stock phrases, chatbot leftovers, translated-sounding Thai, punctuation habits, list and heading shape, missing sections and leftover placeholders. Not for code comments or internal agent notes.
---

# Plain Writing

## Overview

Text people receive from us should read like one careful person wrote it for
them: the point first, real numbers and names, short and long sentences mixed,
no padding. This skill gives the rules and a checker that finds the habits
that make text read as machine-written, plus the sections each document type
needs before it goes out.

## Workflow

1. Name the reader and what they should know, decide or do after reading.
   Pick the document type: `report`, `proposal`, `memo`, `email`, `status`,
   `post`, `invoice`, `contract`, `case-study`, or `generic`.
2. Draft with the shape for that type in `references/document-shapes.md`.
3. Write with the rules below and the language file:
   `references/thai.md` for Thai, `references/english.md` for English.
4. Run the checker on the draft (Markdown, text or DOCX):

   ```bash
   python3 plain-writing/scripts/check_writing.py draft.md --type report
   python3 plain-writing/scripts/check_writing.py draft.docx --type proposal --json
   ```

   Exit 0 means ready; 1 means at least one `high` finding (change the bar
   with `--fail-on medium|low|never`); 2 is a read or usage error.
5. Fix every `ต้องแก้` (high) finding and most `ควรแก้` (medium) ones by
   rewriting the sentence, not by swapping in a synonym that the next reader
   will spot the same way. Run the checker again.
   For Thai text that may be public (posts, captions, the owner's own
   documents), a Gemini pass usually reads more natural than a hand fix; on
   the Mac run `python3 plain-writing/scripts/thai_polish.py draft.md --public
   --type post` and read the `.polished` file it writes.
6. Read the result once as the reader. The checker cannot judge facts, tone
   for this reader, or whether the ask is clear; that part is yours.
7. To send it as a file, export it; the exporter runs the checker first and
   stops on any `high` finding:

   ```bash
   python3 plain-writing/scripts/export_doc.py report.md            # PDF + DOCX
   python3 plain-writing/scripts/export_doc.py memo.md --to docx --brand "Book Dev"
   python3 plain-writing/scripts/brand_kit.py                       # brands with a kit
   ```

   The PDF can carry a logo, number cards and charts, and its layout is
   checked by itself (exit 4: fix before sending). Still look at the pages.
   Layouts, frontmatter keys, cards, charts and limits are in
   `references/export.md`.
8. Report the score, what you changed, the files written, and any finding you
   kept on purpose with the reason.

## Core rules

- Lead with the point: the answer, the result or the ask in the first two
  sentences. Background comes after, and only what the reader needs.
- Say who does what. Prefer "ทีมตรวจระบบแล้ว" to "ได้มีการตรวจสอบระบบ" and
  "we fixed it" to "it was addressed".
- Use specifics: numbers, dates, names, amounts, file names. Replace any
  adjective you cannot back with a fact.
- Mix sentence lengths. One short sentence after a long one is fine.
- Use bullets for real lists (steps, items, options). Write reasons,
  findings and recommendations as sentences.
- Headings only where the reader needs to jump. No emoji in headings.
- End with the next step, the decision needed, or nothing. No summary of what
  was just said, no offer to help more.
- Keep one voice: in Thai one politeness particle for the whole document; in
  English one person (we or I) throughout.
- No leftover template text: every `[placeholder]`, TODO or TBD is filled or
  written as not applicable with a reason.

## Decision rules

- Text written by an AI (including you) for other people → always run the
  checker before handing it over.
- A finding is wrong for this context (a quoted phrase, a product name, a
  technical term such as "deep dive" as a section label) → keep it and say why;
  do not contort the sentence to silence the checker.
- Checker says `ready` but the text still sounds generic → apply
  `references/thai.md` or `references/english.md` by hand; the checker only
  finds known patterns.
- Internal notes, ADRs and agent instructions → use `--type generic`; style
  habits are reported as low there. Client- or public-facing → use the real type.
- Copying a template from the knowledge store → fill it, then run with its
  real type; use `--type template` only to check a blank template itself.
- Exporting to DOCX or PDF → use `scripts/export_doc.py`, never a hand-made
  converter; it checks the source and re-checks the DOCX it wrote. Use
  `--force` only when the owner accepts a known `high` finding, and say so.
- A blank template to fill in Word → `--type template` (or `status: template`
  in frontmatter); placeholders are allowed and the header says it is a
  template.
- Thai polish with `thai_polish.py` sends the text to Google (Antigravity
  `agy`): only text that may be public or is the owner's own, never client
  data, company (NexaTech) material, keys or personal records. Exit 1 means a
  number or link went missing: put it back by hand. Run the checker on the
  result and read it as the reader before using it.
- An invoice, contract or case study → start from `templates/`. Issuing an invoice,
  signing, and publishing a client's story are the owner's call; never fill
  `legal_reviewed_*`, `client_approved_*` or `vat_registered` without the real fact.
- Sending, uploading or posting the exported file is the owner's call.

## Resources

- `scripts/check_writing.py` — run on any draft before it goes out.
- `scripts/thai_polish.py` — Gemini rewrites Thai so it reads natural, keeps
  every number and link (Mac only, `--public` required).
- `scripts/brand_kit.py` — list or check the brand kits (colour, fonts, logo)
  that `brand:` in a document picks up.
- `scripts/export_doc.py` — turn a checked Markdown document or template into
  DOCX and PDF with the layout of its type (`doc_model.py` reads the Markdown,
  `doc_charts.py` draws the cards and charts).
- `scripts/check_pdf.py` — layout check the exporter runs on each PDF; also runs
  alone on any PDF.
- `templates/` — blank invoice, contract and case study, Thai and English; copy,
  fill, export. The totals are worked out by the exporter.
- `references/export.md` — read before exporting: layouts, frontmatter keys,
  what each format supports.
- `references/thai.md` — read when writing or fixing Thai text.
- `references/english.md` — read when writing or fixing English text.
- `references/document-shapes.md` — read when choosing the structure,
  sections and length of a document.

## Skill contract

- **Inputs:** the reader, what they should do after reading, the document type, the
  facts and the language.
- **Tools:** `scripts/check_writing.py`, `scripts/export_doc.py`,
  `scripts/thai_polish.py` (public text only) and the references above.
- **Outputs:** the finished text, its checker score, exported files when asked, and
  findings kept on purpose.
- **Validation:** the checker and the layout check find nothing to fix, every number and link matches the source, and
  exported pages were looked at.
- **Permissions:** writing is free; client or private text never goes to an outside
  model, and sending is the owner's call.
- **Examples:** “ช่วยแก้รายงานนี้ให้อ่านเหมือนคนเขียน” · “Turn these notes into a
  one-page memo as DOCX.”
