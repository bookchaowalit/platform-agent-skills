---
name: ai-app-audit
description: Audit an app that was mostly written with AI tools (Lovable, Bolt, Replit, Cursor, Claude Code and similar) and report what must be fixed before real users, payments or personal data. Use when an app owner asks whether an AI-built app is safe or ready to launch, or wants a fixed-scope review of one. Read-only, and only with the owner's written permission.
---

# AI App Audit

Tell the owner of an AI-built app what is unsafe, what will break, and what to fix first, with proof
for each point. This is a bounded review of source code and settings, not a penetration test.
`security-and-privacy` holds the general threat and data rules; this skill adds the order of work, the
faults that are common in AI-built apps, and the client report.

## Workflow

1. **Get permission in writing.** Record who owns the app, which repository, commit, hosting and
   database project are in scope, who may read the report, and the end date. Without it, stop.
2. **Take the least access that works.** Ask for a read-only copy of the source and a schema export with
   no rows. Do not take passwords, production keys or customer data. If a key arrives by mistake, tell
   the owner to rotate it and do not use it.
3. **Map the app in one page.** List pages, server functions, tables, sign-in method, outside services and
   what personal or payment data is held. Mark what the code shows and what the owner said.
4. **Run the quick checks** on the copy, from a folder of your own and never from inside the app's: a
   `trivy.yaml` there would be loaded as your settings. They read files only:

   ```bash
   python3 ai-app-audit/scripts/quick_checks.py <app-folder>
   gitleaks dir --redact --ignore-gitleaks-allow <app-folder>
   trivy fs --scanners vuln <app-folder>
   ```

   Trivy's `misconfig` scan is left out because it can fetch modules from addresses the app names.

   Each result is a place to look, not yet a finding. `no-row-level-security` is a fault whenever the
   database can be reached from outside the server, even if the app's own pages never do it: on Supabase the
   Data API is one such way, so ask for proof that it is off or that its roles have no rights on the table.
   Where nothing but the server can connect, check instead that every query is limited to the signed-in
   customer.

   Read any `.gitleaks.toml`, `.gitleaksignore` or `.trivyignore` in the folder first: they can hide
   findings. To look at the history, make your own clone from the hosting address and run
   `gitleaks git --redact --ignore-gitleaks-allow --log-opts="-m <commit>" <own-clone>`. Never run a Git command inside a folder that
   arrived with its own `.git`: the settings in it can start programs on your machine.

   Do not install or run the app's own packages for this step. A tool that is missing or fails goes into
   the report under "not checked".
5. **Go through [the checklist](references/checklist.md) by hand.** Tools miss broken rules about who may
   see what, which is where these apps fail most. Read each rule against each table and server function.
6. **Prove each finding.** Name the file and line, setting or migration. Say what a stranger, a signed-in
   user or another customer could do. Mark a suspicion as a suspicion. Behaviour may be tried only on a
   local or test copy that the owner approved, with made-up accounts.
7. **Rate and order.** Use the severity table in the checklist. The first page holds at most five fixes, in
   the order to do them.
8. **Write the report** from [the template](references/report-template.md) in the owner's language. State
   the commit, the date, what was not checked, and that no review finds everything.
9. **Check it before sending.** Every finding has proof and a fix, no secret or personal value appears, and
   a second person or model has read the critical and high findings against the code.

## Tool licences

- Gitleaks is MIT and Trivy is Apache-2.0: both may be used in paid work.
- **Do not use rules under the Semgrep Rules License in work for a client.** That
  [licence](https://semgrep.dev/legal/rules-license/) allows internal business use only. The registry also
  holds rules by others under their own licences, and rules you wrote yourself are fine.
- Read the licence of any other rule set or scanner before using it on someone else's app.

## Worked example

`example/app` is a small made-up app with planted faults. `example/expected.json` holds what the quick
checks must report for it, and `tests/ai_app_audit_test.py` compares the two:

```bash
python3 ai-app-audit/scripts/quick_checks.py ai-app-audit/example/app
```

The example also shows the limit of tools. `src/orders.js` takes the customer id from the request, so one
customer can read another's orders. No quick check reports it; step 5 does.

## Stop conditions

Stop and ask the owner when ownership is unclear, the scope would need a production login, the work would
touch a live system, real customer data turns up, or there are signs that someone already broke in. In the
last case, follow the incident step in `security-and-privacy` before anything else.

## Skill contract

- **Inputs:** written permission, the source at a named commit, a schema export with no rows, the hosting
  and database settings the owner can show, and the launch plan.
- **Tools:** `scripts/quick_checks.py` (Python only), Gitleaks and Trivy. When one is missing, do that part
  by hand from the checklist and list it as not checked.
- **Outputs:** a one-page map of the app, and a report in Thai or English with ordered findings, proof,
  fixes, what was not checked, and the limits of the review.
- **Validation:** every finding names a file and line or a setting, critical and high findings were read
  twice, and the report holds no secret or personal value.
- **Permissions:** reading the approved copy is free. Trying anything on a running system, changing the
  app, contacting its users or sending the report needs the owner's yes.
- **Examples:** “ช่วยตรวจแอปที่ทำด้วย Lovable ก่อนเปิดให้ลูกค้าใช้” · “I built this with Cursor and want to
  take payments next week. What must I fix first?”
