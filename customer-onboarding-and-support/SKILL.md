---
name: customer-onboarding-and-support
description: Get a paying customer or trial user to their first useful result, then handle what they report — onboarding plans and guides, first-value checks, support tickets (ตั๋วแจ้งปัญหา), type and P1–P4 priority, reply drafts, hand-over to the owning process, closing and repeat-problem reviews. Use when a new customer starts (ลูกค้าใหม่เริ่มใช้งาน), an onboarding guide is needed, a customer reports a problem or asks a question, or support needs a review. Not for planning the delivery project or its acceptance (project-management), selling or scoping (client-discovery-and-proposals), refunds and invoices (finance-and-legal), or fixing the outage itself (operations-platform).
---

# Customer Onboarding and Support

A customer stays when they get one real result early and every problem they
report has an owner, a time and an honest answer.

## Sources

Read these from the hosted knowledge store (MCP `knowledge.store.get`) or its
local snapshot under `~/.cache/solo-empire/`, and say so when the snapshot is
stale. If neither is reachable, use the steps below and mark response times
`[ต้องยืนยัน]`.

| Need | Space and path |
|---|---|
| Ticket steps SUP-01 to SUP-07, types, priority, times, fields | `knowledge-base`: `roles/SUPPORT-ISSUE-TO-RESOLUTION-FLOW.md` |
| Wrong charge, refund, dispute | `knowledge-base`: `roles/MONEY-EXCEPTION-FLOW.md` |
| Kickoff and handoff records | `architecture-docs`: `templates/roles/engagement-delivery/` |
| Launch, training and support plan of a product | `architecture-docs`: `templates/sdlc/launch-gtm-plan.md` |

A signed contract with its own response times wins over the default table.

## Workflow

Do part A for a new customer, part B for a report. Do not run both when only
one was asked for. When both are, an open P1 is answered before the
onboarding message goes out.

### A. Onboarding

1. **Know the start.** Take the promised outcome, users, contacts, access
   needed and limits from the sale or handoff record. A promise that is not in
   the record goes to the owner as a question.
2. **Name the first value.** One sentence: "within [time], [who] has done
   [real task] with their own data". Signing in is not first value.
3. **Cut the path.** List the fewest steps to it, each with a time, what the
   customer sees when it worked, and what to do when it did not. Move
   everything else to "later".
4. **Prepare.** Check that each step works with a test account, on staging
   when a step saves data, sends a message or charges; on production look only,
   unless the owner allows that exact write. Check that access is granted by the right person, and help, data export and
   cancellation are explained. With no access to the product, mark every step
   not tried and screen names `[ต้องยืนยัน]`; do not send the guide yet.
5. **Follow through.** Plan the check-ins (the start day, then 7 and 30 days after it,
   moved to the next business day, unless agreed otherwise), each with one question that shows real use. Record reached, not
   reached and why.
6. **Hand to support.** Give the customer the channel and hours, and record
   known limits so the first ticket is not a surprise.

### B. Support

1. **Record.** Open one ticket per issue with channel, customer, received time
   and the original words. Remove card numbers, passwords and tokens from the
   copy, note that you did, and ask the customer to delete them from the chat.
   Fill the other required fields of the flow document. An open ticket on the
   same issue is continued.
2. **Classify.** Choose the type (`question`, `defect`, `outage`,
   `change-request`, `billing`, `privacy`, `security`, `complaint`) and the
   priority P1 to P4 from the flow document. `security`, `outage` and a wrong
   charge start at P1.
3. **Set the clock.** Work out the first-reply and fix targets in business
   hours, counted from when the message arrived, and show the dates. One
   business day is one full working day of hours (Friday 17:20 → Monday
   17:20). Skip public holidays only when the contract or the owner says so;
   otherwise flag them.
4. **Draft the first reply.** Say it was received, the ticket number, the
   urgency, when the next update comes and our business hours. Ask for all missing facts in one
   round. Do not promise a fix date before the cause is known.
5. **Hand over.** Send it to the process that owns it (operations, security,
   finance, change control) and link both records. The ticket stays open here.
6. **Resolve and confirm.** Attach the evidence of the fix or answer, draft
   the closing message, and close on the customer's confirmation or after the
   waiting time in the flow document.
7. **Learn.** For P1, P2 or a third repeat, write the cause and one
   prevention task with an owner and a date.

## Decision rules

- The customer wants something new, not something broken → `change-request`;
  never promise it as a free fix. Give a workaround and a decision date, not a
  fix date.
- The customer cites a promise that is not in the sale record → do not confirm
  or deny it; say it is being checked and give it to the owner.
- One message holds several issues → one ticket each, one reply for all. An
  angry tone alone is a note on the ticket; a `complaint` ticket is for a
  complaint about the service itself.
- The priority drops only after a check, with the reason written down.
- The same report from several customers → link the tickets and treat it as an
  operations incident.
- A request to see or delete personal data → verify who is asking first, then
  hand it to `security-and-privacy`.
- An angry message → answer the facts, do not argue or admit legal fault; the
  owner decides on compensation.
- A step in onboarding fails for two customers → fix the product or the guide
  before the third.

## Handoff

Report the first value and whether it was reached, tickets by type, priority
and status with their due dates, drafts waiting for approval, hand-overs with
links, and repeat problems with their prevention task.

## Skill contract

- **Inputs:** the customer or sale record, product address and limits, agreed response
  times, and for a report the original message with the time it arrived.
- **Tools:** the tasks store (project `support`), the flow document and templates above,
  `flow-video` for a walkthrough and `plain-writing` for texts. Without the tasks store,
  leave the ticket as a complete record in the answer and say it was not saved.
- **Outputs:** an onboarding plan and guide, or a ticket record with type, priority and due
  dates, plus reply drafts and prevention tasks.
- **Validation:** each onboarding step was tried on the product or is marked not tried, due
  dates recompute from the arrival time and business hours, and no reply holds a secret or
  an unapproved promise.
- **Permissions:** drafts and internal tickets are free; every message to a customer,
  refund, discount, account change and data deletion needs the owner's yes.
- **Examples:** “ลูกค้าใหม่เริ่มใช้ระบบวันจันทร์ ช่วยทำแผนเริ่มใช้งาน 7 วัน” ·
  “ลูกค้าแจ้งว่าออกบิลไม่ได้ ช่วยเปิดเรื่องและร่างคำตอบ” · “Which support issues keep coming back?”
