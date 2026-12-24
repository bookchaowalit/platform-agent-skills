---
name: operations-platform
description: Run live Solo Empire services safely — plan a production change with checks and rollback, verify it afterwards, respond to an outage or failed job, prove a backup by restoring it, and review reliability, capacity and cost. Use when something is down, slow or failing (ระบบล่ม, งานล้ม), before or after a risky deploy, migration or host change, when writing an operating runbook, or when planning a restore drill or service review. Not for designing the architecture (solution-architecture), a suspected leak or intrusion (security-and-privacy first), data pipeline failures, replays or data-product releases (data-engineering), or choosing which Solo Empire tool to call (ai-agents).
---

# Operations and Platform

Change live services in a way that can be checked and undone, and bring them
back quickly when they break.

## Sources

| Need | Where |
|---|---|
| Steps and gates (OPS-01 to OPS-06) | knowledge store, space `knowledge-base`: `roles/operations-platform/PROCESS-REGISTER.md` |
| Record templates | space `architecture-docs`: `templates/roles/operations-platform/` |
| Existing runbooks | space `architecture-docs`: `operations/runbooks/`, `operations/platform/` |
| What runs where, and its health URL | the hub registry (`repository-catalog/`) |
| How to work on a host | that host's own agent manual (`AGENTS.md`, or the one the hub names), read before the first command |

If no runbook covers the service, say so and write one from
`runbook.md` as part of the work.

## Pick the path

- Users are affected now → **Incident**.
- You are about to alter something live → **Change**.
- Nobody has restored this backup lately → **Restore drill**.
- Asked how a service is doing → **Service review**.

## Change

1. Name the service, owner, affected users, dependencies and data touched.
2. Write in `change-plan.md`: checks before, exact steps, the test that proves
   it worked, the stop condition, the rollback command or version, the time window, and
   how long to watch it afterwards. Tell users ahead if they may notice; messages
   to clients need the owner's yes.
3. Confirm the rollback is possible. A change that cannot be undone (dropped or
   rewritten data, DNS, billing) needs the owner's yes, and a backup that has
   been verified first.
4. Have approval before executing: a standing owner rule that covers this kind of
   change, or a yes for this one. Add specialist review when it touches security
   or data. In an incident, the incident lead may approve containment.
5. Record the state before: version, health, key figures.
6. Make one change at a time. Run long remote work detached so a lost
   connection cannot stop it halfway.
7. Verify what a user would see: the health URL, a main page or a real request,
   the logs, and the data. An exit code of zero is not proof. Keep watching
   until the agreed time ends before closing the change.
8. If the stop condition is met, stop. Roll back first and investigate
   afterwards; when there is no way back, contain it and escalate to the owner.
   Write the result in `post-change-record.md`.

## Incident

1. Confirm it from outside the service. Note the start time, who is affected
   and what still works. Set the severity, and name the incident lead, the
   service owner and how often to report.
2. Look at what changed last: deploys, config, certificates, expired tokens,
   quotas, disk, and the provider's status page.
3. Save the logs and the state before restarting anything.
4. Contain with the smallest step that can be undone: roll back, turn off the
   feature, limit traffic, or restart. If the service was already down before
   the latest deploy, a rollback will not fix it.
5. Keep facts, guesses and actions apart in a timeline with times.
6. Verify recovery the same way as a change, then watch it for an agreed time.
7. Fill in `incident-review.md` without blame: impact, cause or best guess, why
   it was not caught earlier, and follow-ups with an owner and a date.

If data may have leaked or someone got in, stop and use
`security-and-privacy` before cleaning anything up.

## Restore drill

1. State the scenario, how much data may be lost, and how long recovery may
   take. Mark missing targets `[ต้องยืนยัน]`.
2. Restore into an isolated, approved environment, never over the live service.
   Cut its access to live databases, queues, email and payments before starting
   the application. Keep evidence that shows systems or data restricted.
3. Check integrity, record counts, the newest record, and that the application
   can use the data.
4. Record the backup used, actual time taken, actual data loss and gaps in
   `recovery-drill.md`. A backup job that succeeded is not a tested backup.
5. Remove the restored copy when it is no longer needed and only after
   confirming it is the copy.

## Service review

Use `service-review.md`. Cover availability, incidents, failed jobs, alert
noise, capacity, cost, access, backup age and last restore. End with a few
actions ranked by user impact and likelihood, each with an owner and a date.

## Decision rules

- Diagnose read-only first. Do not try fixes at random on a live service.
- After two failed attempts at the same fix, stop, restore the last good state
  and look at the evidence again.
- A failing check is fixed, not skipped or silenced.
- An alert nobody acts on may only lack an owner. Raise it with the operations
  owner; change or retire it only with an approved record.
- Never print secrets or client data in logs, records or chat.

## Owner approval

No recorded approval for a production change means ask. Always ask before
spending money, deleting data that has no verified backup, changes
that cannot be undone, turning off a security control, or messages to clients
about an outage. The owning repository's release rules apply as well.

## Handoff

Report the service and its current state, what was changed with times, the
evidence that it works, the rollback point, the cause with how sure you are,
what was not checked, and follow-ups with owners and dates.

## Skill contract

- **Inputs:** the service, its owner and health URL, what changed last, the symptom or
  planned change, and the backup in question.
- **Tools:** the registry, the host's manual and runbooks above, read-only logs and
  metrics, and the record templates.
- **Outputs:** a change plan and result, an incident timeline and review, a drill
  record, or a ranked service review.
- **Validation:** a real request or page was checked from outside after the action, and
  a restore was compared by count and newest record.
- **Permissions:** read-only diagnosis is free; changes need a standing rule or a yes,
  and the items under Owner approval always need one.
- **Examples:** “เว็บล่ม ช่วยดูว่าเกิดอะไรขึ้น” · “Plan this database upgrade with a
  rollback we can trust.”
