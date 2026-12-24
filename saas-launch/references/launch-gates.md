# SaaS launch gates

Copy the table into the launch record and fill Status (`pass`, `fail`,
`not checked`, `n/a` with a reason), Evidence and Commit. The five gates marked
**hard** block paying customers unless they pass.

How to fill Status:

- `pass` needs all of the evidence in the row. Code gates (G-03 to G-07, G-10,
  G-13, G-15) need it from the commit that will ship; the others need a dated
  record.
- `fail`: a known defect or a missing part. `not checked`: nothing known to be
  wrong, but some of the evidence is missing. When both apply, write `fail`.
- G-02 passes when the sheet is complete, every plan has a margin above zero at
  its limit, and the owner approved the price.

Verdict:

- `NOT READY`: any hard gate is not `pass`, G-02 is `fail` on margin, or G-09
  is `fail` because a secret is exposed (rotate it first).
- `READY WITH LIMITS`: every hard gate passes and another gate does not. Name
  each one, the limit that keeps it safe (a customer cap, a feature kept off)
  and the date it will be closed.
- `READY`: every gate is `pass` or `n/a`.

| ID | Gate | Evidence that passes it | Signed off by |
|---|---|---|---|
| G-01 | Demand | Named signals: payments, sign-ups, requests; no invented interest | Owner |
| G-02 | Plans and margin | Cost sheet per plan with fee, tax and break-even customers | Owner |
| G-03 | Tenant isolation (**hard**) | Tests where tenant A fails to read, change or export tenant B's rows, files and jobs | Security review |
| G-04 | Sign-in and accounts (**hard**) | Sign-up, reset, session expiry, roles and removal of a member tested; rate limit on sign-in | Security review |
| G-05 | Billing lifecycle (**hard**) | Test-mode run of subscribe, renew, failed payment, plan change, cancel, refund; access is granted by a verified provider event and not by the return page; repeated webhook has one effect; our record equals the provider's | QA |
| G-06 | Limits | Each plan limit stops use in the server, not only in the page, and says what to do next | QA |
| G-07 | Backup and restore (**hard**) | A dated restore into a separate database with row counts compared, and an off-site copy | Operations |
| G-08 | Privacy and terms (**hard**) | Privacy notice, terms, refund rule, consent, data map, export and deletion paths, reviewed by the owner | Owner |
| G-09 | Keys | No secret in code or logs; a rotation step exists for each key; loss of an encryption key is planned for | Security review |
| G-10 | Independent release | Deploys on its own, health check answers, rollback tried once | Operations |
| G-11 | Watching | Error tracking, uptime check and a cost alert reach a person | Operations |
| G-12 | Outside approvals | Reviews by platforms, app stores and the payment provider are granted, or the feature is off | Owner |
| G-13 | Core journey | A new user finishes the main job on phone and desktop without help | QA |
| G-14 | Support | Channel, hours, ticket flow and help page exist; see `customer-onboarding-and-support` | Owner |
| G-15 | Leaving | Cancel works without contacting us; export opens; deletion follows the retention rule | QA |

## Unit-cost working

```text
net price        = price - payment fee - tax included in the price
margin per plan  = net price - variable cost at the plan's limit
break-even       = fixed monthly cost / margin per plan   (round up; none when margin <= 0)
```

Tax included in a price is `price × rate / (100 + rate)`, so 7% VAT in 100 is
6.54; it is zero when the seller is not registered. Add tax charged on the
payment fee when there is any. Income tax and the owner's time are not in this
margin; say so.

Use the cost at the plan's limit, not at average use. Take fees and tax rates
from the provider's current page or the finance record and note the date.

## Stage record

| Stage | Who gets in | Number that must hold | Goes back when | Decided by, date |
|---|---|---|---|---|
| Closed | Team and demo tenant | | | |
| Invited | Named users | | | |
| Limited | Sign-up with a cap | | | |
| Public | Everyone | | | |
