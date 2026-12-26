---
name: verify-work
description: Prove that a finished change really works before calling it done — run it the way its user would (web page in a browser, API call, command, scheduled job, document, media file), compare with what was asked, and report evidence. Use when a code, config, content or automation change is finished, when asked "ตรวจงานให้หน่อย", "ใช้ได้จริงไหม", "verify this", "does it work", or before opening a pull request, merging or saying a task is finished. Not for planning a test strategy or UAT (qa-testing), a whole-product UX audit (ux-review) or reviewing somebody's diff.
---

# Verify Work

Tests passing is a claim about the tests. This skill checks the thing itself: use it
once as its user would, look at the result, and say what was seen.

## Workflow

1. **Write down what must be true.** Turn the request into 1–5 checks, each with an
   observable result ("the form shows the new total", not "the total logic is right").
   Include one case that should fail or be refused, and one thing next to the change
   that must still work.
2. **Run the repository's own checks** on the files as they are now: tests, lint, type
   check, build. Find the commands in its `AGENTS.md`, `README.md`, `Taskfile.yml`,
   `package.json` or `pyproject.toml`; do not invent them.
3. **Use the real thing** with the row of the table below that fits. A change that
   touches two rows is checked in both.
4. **Prove the check can fail.** For a bug fix, see the failure on the old code or with
   the fix taken out. For a new guard, feed it one bad input. A check that cannot fail
   proves nothing.
5. **Fix and repeat** from step 2 when something is wrong. After any edit, earlier
   evidence for that part is void. After three rounds on the same failure, stop and
   report what was tried. When asked only to check, change nothing: finish the other
   checks and report what is wrong.
6. **Report** in the form under Handoff.

## How to use the real thing

| What changed | Do this | Look at |
|---|---|---|
| Web page or component | Start the app, open the page in a browser, click through the changed path | The screenshot itself at 375 and 1440 px, console errors, failed requests |
| UI going to release | The above, then the UI gate in `qa-testing` | Every screenshot slice, the sign-off |
| API or backend | Call the running endpoint: one good, one bad, one unauthorised request | Status, body, and the stored row or side effect |
| Command or script | Run it for real or with its dry run, then once with bad input | Output, exit code, the files it wrote |
| Scheduled job, hook or agent loop | Before the merge: a dry run or test run of the changed version. After it is installed: one run by hand from that place, once the version there is confirmed | Its log, its result, the next run time |
| Data or migration | Run on a copy or branch database | Row counts before and after, one record by hand |
| Document, slides, print | Export it and open the exported file | Pages as pictures, missing fonts, leftover placeholders |
| Picture, video, sound | Play or open the output file | Length, size, first and last seconds, the part that changed |
| Skill or prompt | Give it to a fresh agent with a realistic request | Whether it was picked, and what it produced |
| Live site or service after a deploy | Open the public address | Health answer, the change itself, the version running |

## Decision rules

- Read the output. An exit code of 0, "no errors" or a sub-agent's summary is not
  evidence that the right thing happened.
- A screenshot nobody looked at does not count.
- What cannot be run here (missing login, paid step, real device, production data) is
  written as **not verified**, with the reason and how to check it. Never as passed.
- A failure that was there before the change is named as such, with proof from the base
  branch; it is not hidden and not silently fixed.
- Never weaken, skip or delete a check to get a pass.
- Match the effort to the risk: a typo needs one look; money, sign-in, permissions or
  stored data need the failing case and the neighbour checks as well.
- Use test data. Real payments, messages to people, publishing and production writes
  need the owner's yes, also when they are "only a test".
- Stop servers and remove test records that this check started.

## Handoff

```
Result: works | works except … | does not work | not verified
- <check> — <what was run> → <what was seen>
Wrong: <what> — <how to see it again> — <real case or made up>
Not verified: <what> — <why> — <how to check>
```

Lead with the result. It is **not verified** as long as a main check could not be run,
however many others passed. For a person, say it in plain words in their language and keep
commands for the pull request. For another agent, include the commit that was checked.

## Skill contract

- **Inputs:** the request in the user's words, the change (branch, files or address),
  and how the thing is started.
- **Tools:** the repository's own checks, a browser, `curl`, the job runner's logs, and
  the capture scripts of `qa-testing` for screens.
- **Outputs:** a short result with one line of evidence for each check, and a list of
  what was not verified.
- **Validation:** every check names what was run and what was seen on the files as they
  are now, and at least one check was shown able to fail (a wording or typo change is
  exempt).
- **Permissions:** local runs, test data and reading live pages are free; production
  writes, payments, publishing and messages are not.
- **Examples:** “แก้หน้าสั่งซื้อเสร็จแล้ว ตรวจให้หน่อยว่าใช้ได้จริง” · “Verify the new
  weekly job works before you open the PR.”
