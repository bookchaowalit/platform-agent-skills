---
name: finance-and-legal
description: Prepare and control the money and contract records of Solo Empire client work and products — quotes (ใบเสนอราคา) and margin checks, contract intake and obligation lists, invoices (ใบแจ้งหนี้), payment reconciliation (กระทบยอด), overdue follow-up, compliance deadlines, and renewal or close. Use when pricing a job, drafting or checking a quote, contract or invoice, matching money received to what was billed, chasing a late payment, or listing tax and legal deadlines. Not for scoping and writing the proposal (client-discovery-and-proposals), running the delivery (project-management), or legal, tax, accounting or investment advice.
---

# Finance and Legal

Keep price, contract, invoice and cash telling the same story, with evidence
for each figure. This skill prepares and checks records. It does not give
legal or tax advice, and it does not move money.

## Sources

Read what the request needs from the hosted knowledge store (MCP
`knowledge.store.get`) or its local snapshot, and say so when the snapshot is
stale.

| Need | Space and path |
|---|---|
| Steps, gates and exceptions per stage (FIN-01 to FIN-06) | `knowledge-base`: `roles/finance-and-legal/PROCESS-REGISTER.md` |
| Payment terms, warranty, rates, cancellation | `knowledge-base`: `roles/finance-and-legal/SERVICE-TERMS.md` |
| The quote form and how to rebuild it | `knowledge-base`: `roles/finance-and-legal/quote/README.md` |
| Money exceptions (wrong amount, refund, dispute) | `knowledge-base`: `roles/MONEY-EXCEPTION-FLOW.md` |
| Record templates | `architecture-docs`: `templates/roles/finance-and-legal/` |

Rates, percentages and day counts live in the service terms, not in this skill.
A new quote uses the current terms. Work already agreed uses the version the
client accepted, so read that version from the engagement record.

## Workflow

Start at the stage the request is about, and check that the stage before it
has its record.

1. **Quote.** Take scope, exclusions and acceptance basis from
   `client-discovery-and-proposals`, and effort from `ai-native-estimation`.
   Work out cost, margin, currency, tax inputs, payment milestones and expiry
   in `pricing-and-quote.md`. The owner approves the price before it goes into a
   proposal or negotiation. Fill the generated quote form, which carries the
   client copy of the terms; never send the source `SERVICE-TERMS.md`, which has
   internal notes. The form prints a deposit and fixed installments: check the
   printed schedule against the approved terms, and hold an hourly or monthly
   quote until it shows month-end billing.
2. **Contract.** List parties, scope, fees, acceptance, IP, confidentiality,
   personal data, liability, warranty, termination, law and renewal in
   `contract-review.md`. Compare each with the approved quote. Give every
   difference and obligation an owner and a date.
3. **Invoice.** Name the billing event the agreement sets (deposit, delivery for
   testing, acceptance or month end) and its evidence. Check price, tax inputs,
   recipient, invoice number and due date in `invoice-control.md`. No evidence
   of that event, no invoice. The delivery owner confirms the event and the
   finance owner approves issue.
4. **Reconcile.** Send a marketplace payout that combines sales, fees and
   refunds through MX-08 in `MONEY-EXCEPTION-FLOW.md`. Otherwise match each receipt to one invoice by customer, currency,
   amount, date and reference in `payment-reconciliation.md`. Show expected, billed,
   received, withheld tax, fees, disputed and overdue as separate figures.
   For late items, follow the reminder dates, status change and escalation in
   `MONEY-EXCEPTION-FLOW.md`, and draft the reminder.
5. **Compliance.** List each obligation with jurisdiction, trigger, owner, due
   date, evidence and adviser in `compliance-review.md`. Put open ones in the
   task system. Raise a missed or unclear one with the owner at once.
6. **Renew or close.** Confirm the balance, open obligations, access removal,
   data return or deletion, and retention in `renewal-close.md`.

## Decision rules

- Recalculate every total from its lines, and show the working. If two sources
  disagree, report both figures and which record is likely wrong.
- A missing figure is `[ต้องยืนยัน]`, never an estimate shown as fact.
- When a quote or contract differs from the service terms, the quote or
  contract wins. Name the difference.
- An issued invoice is not edited or backdated. Correct it with a credit and a
  new invoice. A payment extension agreed in writing is not a correction: update
  the due date in the ledger as MX-01 says.
- Uncertain money stays unallocated until someone confirms what it is for.
- Clauses on IP, confidentiality, personal data and liability, and any tax
  treatment, go to a qualified professional. Give the question to ask, not the
  answer. While the service terms are marked draft or still await legal review,
  hold the client copy and tell the owner what is missing.
- Look up current tax rates, thresholds and filing dates at the official source
  and give the link and the date read.

## Owner approval

Stop with a finished draft and ask before any of these: sending a quote,
contract, invoice or reminder; agreeing a discount, refund, write-off or
changed term; signing; paying or charging; answering a chargeback, whether by sending
evidence or accepting it. Say whether each record is draft,
approved, sent or paid, and never report a step without its evidence.

## Privacy

Client names, contracts, slips, bank details and real amounts stay in the
approved private finance or client boundary. Never put them in a public
repository, test data, a prompt to an outside service, or a general note.
Leave account numbers and identity documents out of summaries.

## Handoff

Report the stage, records made or checked, the figures with their sources,
differences found, items marked `[ต้องยืนยัน]`, questions for a professional,
the next due date, and the one decision the owner needs to make. Accepted
scope goes to `project-management`.

## Skill contract

- **Inputs:** the stage asked about, approved scope and price, contract and service
  terms, and the ledger or bank record for the period.
- **Tools:** the sources and record templates above; without access to them, list what
  is missing instead of filling it in.
- **Outputs:** the record for the stage, a list of differences, dated obligations, and
  drafts ready for approval.
- **Validation:** totals recompute from their lines, each receipt matches one invoice or
  stays unallocated, and every figure names its source.
- **Permissions:** reading, checking and drafting are free; everything under Owner
  approval needs the owner's yes.
- **Examples:** “ลูกค้าโอนมาแล้ว ช่วยเช็กว่าตรงกับใบแจ้งหนี้ไหม” · “Check this contract
  against the quote we sent.”
