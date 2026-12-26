---
name: saas-launch
description: Take a working app to a subscription product (SaaS) that strangers can sign up to, pay for and leave — demand evidence, plans and unit cost, tenant isolation, sign-up, billing lifecycle, limits, backup and restore proof, legal pages, closed launch, staged opening and the readiness verdict. Use when turning an internal tool into a product for sale (ทำแอปขายรายเดือน), adding plans or subscriptions, or asking whether a SaaS is ready to open (พร้อมเปิดขายหรือยัง). Not for the PRD, KPIs or marketing plan (product-management), building an AI feature (ai-product-delivery), system design (solution-architecture), or helping customers after they join (customer-onboarding-and-support).
---

# SaaS Launch

A SaaS is ready when a stranger can sign up, use only their own data, pay the
right amount, get help, and leave with their data, and we can undo a bad
release. A page that loads is not readiness.

## Workflow

Asked only whether a product is ready → do steps 1, 2, 4 and 8 from the evidence
at hand, mark what was not run as `not checked`, and change nothing.

1. **Check the demand.** Record who asked, who paid or left a contact, and
   what they use today. With no evidence, propose the cheapest test (a landing
   page, a demo tenant, ten conversations) before more building.
2. **Set the offer.** For each plan: buyer, limits that map to cost, price,
   trial, refund and what happens at the limit. Work out fixed cost, variable
   cost per customer, payment fee and tax, then margin and the number of
   customers that covers fixed cost. Prices stay a proposal until approved.
3. **Choose what is shared.** Reuse existing identity, billing, notification
   and file services when they fit. Extract a new shared service only when two
   real products need it.
4. **Close the gates.** Work through `references/launch-gates.md`. Each gate is
   `pass` with evidence, `fail`, `not checked` or `n/a` with a reason.
5. **Prove the money path in test mode.** Subscribe, renew, fail a payment,
   change plan, cancel, refund, and receive the same webhook twice. After each,
   compare the provider's record with ours.
6. **Deploy closed.** Put it live with sign-up, live payment and search
   indexing off, and a demo tenant with made-up data. Check health, sign-in,
   the main job, logs, alerts and rollback there.
7. **Open in stages.** Invited users → limited sign-up → public. Before each
   stage write the number that must hold (errors, activation, support load)
   and what sends it back a stage.
8. **Give the verdict** by the rule in the gates file: `READY`,
   `READY WITH LIMITS` or `NOT READY`, naming the gates. Separate what we can
   do from what only the owner can do. A switch or rollback step nobody
   recorded is reported as unknown.

## Decision rules

- Before opening to paying customers: have the result judged with `$taste-and-judgment` (gate `commercial-launch`), by someone
  other than its maker. Below the gate, fix the top gap or say so; never round a level up.
- Any `fail` or `not checked` on a gate marked hard (tenant isolation, sign-in,
  billing, restore, privacy) → `NOT READY` for paying customers, whatever else
  passes.
- A backup that was never restored counts as `not checked`.
- A test on the demo tenant does not prove isolation; try to read tenant B's
  record as tenant A through the API, files, exports and background jobs.
- The entitlement follows a verified provider event, never a redirect from the
  payment page.
- Unit margin is negative at the plan's limit → change limits or price before
  launch; do not count on volume. A limit the server does not enforce is not a
  limit, so the cost has no ceiling yet.
- A platform we depend on needs its own review (social networks, app stores,
  payment provider) → start it early and keep that feature off until approved.
- Evidence is from an older commit → check again on the commit that will ship.
- Closing the product later: stop sign-up, tell customers, offer export, stop
  billing, then delete by the written retention rule.

## Resources

- `references/launch-gates.md` — read at step 4: each gate, the evidence it
  needs and who may sign it off.
- `templates/sdlc/launch-gtm-plan.md` and `go-live-checklist.md` in the
  architecture documents — fill them at steps 6 and 7 for the launch itself.
- `plans/shared-platform/` in the private knowledge store — which central
  services exist and may be reused.

## Handoff

Report the verdict, the gate table with evidence links and the commit checked,
the unit-cost working, the current switches (sign-up, live payment, indexing),
owner-only items in order, and the rollback step.

## Skill contract

- **Inputs:** the running app and its repository, target customer, demand evidence, cost
  records, hosting and payment provider, and the commit to be launched.
- **Tools:** the repository's tests, the payment provider's test mode,
  `security-and-privacy` and `qa-testing` for their gates, `system-docpack` for documents,
  and read-only hosting tools. A gate whose tool is missing is `not checked`.
- **Outputs:** a gate table, plan and unit-cost sheet, staged launch plan, verdict and
  owner to-do list.
- **Validation:** every `pass` links to a test run, log or record (code gates: from the shipped commit),
  the cost figures recompute, and the verdict follows from the gate table.
- **Permissions:** tests, drafts and a closed test deployment that the project already
  allows are free; prices, live payments, new paid services, provider accounts, legal
  text, opening sign-up and any announcement need the owner's yes.
- **Examples:** “แอปนี้พร้อมเปิดขายรายเดือนหรือยัง” ·
  “อยากเอาเครื่องมือที่ใช้เองมาทำเป็น SaaS ต้องทำอะไรก่อน” ·
  “Set up plan limits and check that the numbers make money.”
