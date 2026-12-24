---
name: project-management
description: Run the Project Manager / Delivery Manager role for Solo Empire projects and client engagements — charter and authority, linked baseline (scope, schedule, cost, quality) with tolerances, WBS and resourcing, milestones and phase gates, RAID, a rated status report on a fixed cadence, change control against the baseline, external-party and vendor tracking, client engagement delivery (kickoff, readiness, acceptance and handoff), and closeout with final variance and lessons. Use when starting, planning, tracking, reporting on, escalating, re-baselining, or closing a project or engagement. Not for what to build or KPIs (product-management), backlog ordering and story acceptance (product-owner), requirements detail (business-analysis), or estimating effort (ai-native-estimation).
---

# Project Management

Keep a bounded project on its approved baseline, make its status honest and
visible, and close it with evidence.

## Workflow

1. Establish context: the owner and sponsor, client or internal, contract or
   SOW, the system's docpack, and the live task source. Open or create the
   control record from architecture-docs
   `templates/positions/project-delivery-manager/project-control-record.md`;
   it links every detailed artifact below rather than copying them.
2. Initiate: write `templates/sdlc/project-charter.md` (objective, scope,
   authority, sponsor, constraints) and get it approved. Client work starts
   from `templates/roles/engagement-delivery/engagement-kickoff.md`.
3. Plan the baseline:
   - scope from the BA requirements baseline (`business-analysis`);
   - WBS and resources with `templates/sdlc/wbs-and-resource-plan.md`;
   - effort and dates from `ai-native-estimation` (ranges, critical path,
     wait time);
   - milestones, gates, and RAID with
     `templates/development-cycle/delivery-plan-and-raid.md`;
   - cadence and audiences with `templates/sdlc/communication-plan.md`.
   Set a tolerance per dimension (scope, schedule, cost, quality). Mark
   dates that are not approved **[ต้องยืนยัน]**.
4. Track: on the stated cadence, update forecast against baseline, the RAID
   items rated high or due soon, and the milestone table. Outsourced or
   vendor work goes in `templates/sdlc/external-parties/` (milestone and
   deliverable tracker, delay and dependency log).
5. Report status with
   `templates/roles/engagement-delivery/delivery-status-review.md` and add a
   row to the control record. Rate with the written rule: green inside
   tolerance, amber outside with an approved recovery plan, red outside
   without one or when a sponsor decision is needed. A dimension with no
   baseline or actuals is `not rated`, with the missing record named; never
   guess it green. Every decision needed has an owner and
   a date.
6. Change control: any change to scope, schedule, or cost beyond tolerance
   needs a change record
   (`templates/roles/engagement-delivery/delivery-change-record.md`, or the BA
   `change-request.md` for requirements) and an approval before the baseline
   moves. Then update the RTM, plan, and estimate.
7. Gates: run each phase gate with `templates/sdlc/phase-gate-record.md`;
   readiness and acceptance use the engagement-delivery `readiness-review.md`
   and `acceptance-plan.md`. Record minutes with
   `templates/sdlc/meeting-minutes.md`.
8. Close: accepted deliverables, final variance against baseline, handoff
   (`final-handoff.md`), lessons learned, estimate calibration back to
   `ai-native-estimation`, and open items moved to the backlog with a new
   owner.

## Client engagement delivery

For client work, run the steps above through these stages (ENG-01 to ENG-06 in
the knowledge store, `roles/engagement-delivery/PROCESS-REGISTER.md`). A stage
starts only when the one before it has its record; skip change control when
nothing changed.

| Stage | Record in `templates/roles/engagement-delivery/` | Move on when |
|---|---|---|
| Activate | `engagement-kickoff.md` | Signed scope, contacts, access, payment terms and first milestone are confirmed in writing |
| Agree acceptance | `acceptance-plan.md` | Each deliverable has a check, a named client acceptor and a review time |
| Deliver and review | `delivery-status-review.md` | The milestone's evidence is attached, not described |
| Control change | `delivery-change-record.md` | The client approved the effect on scope, date and price |
| Check readiness | `readiness-review.md`, and `web-delivery-checklist.md` for sites | No open blocker, or the client accepted it in writing |
| Hand over | `final-handoff.md` | Acceptance is signed (or in force under a cited clause), access and files are transferred, and support terms are known |

- Work must not start on an unsigned scope or on a change nobody approved. If
  it already has: stop it, keep the work aside, log the hours as our cost,
  write the change record, and restart only on written approval.
- Silence is not acceptance unless the contract says so; then cite the clause.
  When the review time passes with no answer, draft one written follow-up with
  a date, then an escalation to the client's sponsor for the owner to send.
- Late client input (files, access, answers) goes in the delay and dependency
  log with dates, the same as a vendor's delay.
- An invoice follows the payment clause of the contract. When the clause says
  acceptance, no acceptance on record means no invoice.
- After handoff, new problems go to `customer-onboarding-and-support`, and the
  invoice for the accepted milestone goes to `finance-and-legal`.

## Decision rules

- Report what is true. Never show green to avoid a hard conversation; a
  missed date or a blocked item is amber or red until recovered.
- The baseline moves only through an approved change. Silent re-planning is
  a defect.
- Spending, contract scope, external messages, delay notices to clients, and
  vendor escalation are owner decisions; draft them, do not send them.
- Keep the evidence trail complete for outsourced and client work:
  decisions, approvals, minutes, and acceptance records with dates.
- Asked only for a status report on a project with no control record → report
  from the evidence at hand, list the missing baseline items, and do not
  invent them.
- Do not duplicate other roles' artifacts. Link the BA baseline, the PO
  backlog and acceptance record, the SA design, and the QA evidence.

## Handoff

Report the control record version, baseline versions and approvers, the
current rating per dimension with variance, high RAID items with owners,
open change records, next gate and its readiness, decisions needed with
owner and date, and closeout status when the project ends.

## Skill contract

- **Inputs:** sponsor, signed scope or SOW, baseline or target dates, capacity,
  dependencies and the acceptance basis.
- **Tools:** the project control record, `templates/sdlc/`,
  `templates/roles/engagement-delivery/`, and the tasks store.
- **Outputs:** a control record, baseline, RAID, rated status report, change records,
  acceptance record and final handoff.
- **Validation:** every rating follows the written rule, variance recomputes from the
  baseline, and closed items have dated acceptance evidence.
- **Permissions:** plans and drafts are free; baseline changes, client messages,
  spending and vendor escalation need the owner's yes.
- **Examples:** “ลูกค้าเซ็นงานแล้ว ช่วยเปิดโครงการและวางแผนส่งมอบ” · “We are two weeks
  late; write an honest status report.”
