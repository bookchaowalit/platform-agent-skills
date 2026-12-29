# Document shapes: sections, order and proportions

Lengths are in words; for Thai the checker counts about four Thai characters
as one word. Percentages are shares of the whole document. The checker reads
section names from headings (Thai or English keywords shown in brackets) and
reports missing ones as `high`.

For delivery work, the central document pack in the knowledge store
(`templates/document-pack/`) sets which documents a work item needs. This file
covers how each one reads; it does not replace the pack.

## report

Monthly reports, findings, audits, analysis for a decision maker.

| Order | Section (heading keywords) | Share |
|---|---|---|
| 1 | Summary (summary, overview, สรุป, ภาพรวม) | 5-15%: result, the number that matters, the decision needed |
| 2 | Findings (findings, results, analysis, ผล, สิ่งที่พบ, รายละเอียด) | 50-70% |
| 3 | Next steps (next steps, recommendations, actions, ข้อเสนอแนะ, สิ่งที่ต้องทำ, ขั้นต่อไป) | 10-20%: owner and date for each |
| 4 | Appendix (optional) | data, method, sources |

The summary must be the first or second heading. Findings are written as
sentences; tables for numbers.

## proposal

Client proposals and quotes with scope (see also `client-discovery-and-proposals`).

| Order | Section (heading keywords) | Note |
|---|---|---|
| 1 | Summary (summary, overview, สรุป, ภาพรวม, ที่มา) | Their problem and the outcome, in their words |
| 2 | Scope (scope, deliverables, ขอบเขต, สิ่งที่ส่งมอบ) | What is included |
| 3 | Timeline (timeline, schedule, milestones, ระยะเวลา, แผนงาน, กำหนดการ) | Dates or weeks per milestone |
| 4 | Price (price, fee, cost, ราคา, ค่าใช้จ่าย, ค่าบริการ) | Amount, payment milestones, VAT and withholding |
| 5 | Terms (assumptions, exclusions, ไม่รวม, เงื่อนไข) | What is not included, client responsibilities |
| 6 | Next step (next steps, acceptance, validity, ขั้นตอนถัดไป, ยืนยัน) | How to accept, valid until |

Usually 400-1,200 words. Price and dates are never left as placeholders.

## invoice, contract, case-study

Start from `templates/`; `references/export.md` has the settings and rules.

| Type | Sections the checker looks for |
|---|---|
| `invoice` | None; the exporter needs `payment` at the top and one `items` block. One page |
| `contract` | Scope, payment, acceptance, ownership of the work, confidentiality, liability, termination, law and disputes. Clauses are numbered in the text (1.1, 1.2) so a reference stays right |
| `case-study` | Problem, what we did, result, where the numbers come from. One or two pages |

## memo

Internal note asking for a decision or informing a change. At most 600 words.
First paragraph: what is asked or decided, by whom, by when. Then reasons,
options with cost, and the recommendation. At most five headings.

## email

At most 250 words, no headings, no Markdown (`**`, `#`). First two sentences
carry the ask or the news. One clear next step with a date. Sign-off with a
name; no "hope this helps" or offers to help further.

## status

Weekly or project status, at most 400 words.

| Section (heading keywords) | Note |
|---|---|
| Done (done, completed, progress, ทำแล้ว, เสร็จ, ความคืบหน้า) | Facts with dates and evidence links |
| Next (next, plan, ต่อไป, แผน) | Owner and date |
| Blockers (blockers, risks, issues, ติดขัด, ปัญหา, ความเสี่ยง) | What is needed from whom; write "none" if none |

## post

Social posts. At most 450 words (shorter per channel limits), no headings,
no Markdown. One idea, one concrete example or number, one call to action.
Exclamation marks allowed but rare. Check hooks against the "X isn't A. It's
B." and "Here's why" patterns; they are the most common AI tells in posts.

## generic

Anything else, including internal notes. Language checks only; style habits
are reported as low.
