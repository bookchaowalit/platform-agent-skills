# Work Activity Record standard

Every change to a system leaves one Work Activity Record, so any person or AI agent can answer later:
why it was done, who did and checked it, what changed, before and after, what it touched, what proves it
worked, and which requirement it traces to. The As-Is / To-Be file (`as-is-to-be.md`) shows where a system
*is*; the records show *how it got there*, one change at a time.

For a routine push to `main` that a Git integration deploys by itself, this record is the release evidence:
no separate go/no-go is written. A planned release, or a risky or out-of-band production change (migration,
production data fix, model or prompt users see, money or auth logic, infrastructure config, manual deploy or
rollback), still gets the SDLC `release-go-no-go.md` record, which lists the `ACT-` IDs it ships (owner
decision 2026-11-30). A routine push that has no record (the review hook was off, or the work came from
another machine) has no release evidence: write the short form of `release-go-no-go.md` for it instead.

Records are data, not documents. Most fields are filled automatically from facts that already exist
(git, the review, the As-Is file); the agent or owner adds only what a machine cannot know. Records are
append-only: a correction is a new note, never an edit, so the history stays readable.

## One record = one reviewed change set

A change set is a range of commits on one branch that one review covered (the owner's Codex review Stop hook
reviews every session's own commits). The record ID is `ACT-` plus 12 hex characters of a hash of
`<git dir>:<ref>:<base>..<head>`, so the same change set always gets the same ID.

## Fields

| Field | Filled by | Source / rule |
|---|---|---|
| `id`, `repo`, `ref`, `base`, `head` | auto | the reviewed range |
| `time` | auto | latest commit time in the range |
| `activity_type` | auto | `feature`, `fix`, `docs`, `tests`, `config`, `change` from commit subjects and changed paths |
| `objective` | auto | latest commit subject — write subjects that state the goal |
| `why` | auto, or note | commit message body (first 300 characters); a note overrides it |
| `actor` | auto | `claude-code` + session, or the human who committed |
| `reviewer`, `review.verdict`, `review.findings` | auto | review report: model, pass / findings, each finding's severity, title, file:line |
| `commits`, `files`, `lines_added`, `lines_deleted`, `types` | auto | git log / diff (capped: 10 commits, 60 files; totals kept) |
| `as_is.gap_changes` | auto | rows of the first table under `## Gap` in `docs/diagrams/01-business-process.md` with the contract header, read with the As-Is report's own rule (escaped `\|` kept, an unknown status or `done` without evidence counts as `todo`) whose status changed: `{gap, before, after}`; a root commit compares with an empty tree |
| `related_ids` | auto + note | IDs named anywhere in every commit message of the range (read before commits are trimmed): `OBJ-`, `CR-`, `FR-`, `BR-`, `UC-`, `US-`, `SPEC-`, `ADR-`, `TASK-`, `TC-`, `REL-`, `KPI-`, `EXP-`, `OR-`, `DQ-`, `MDL-`, `INC-`, `PRB-`, project `PRJ-<AREA>-<n>`, gate `G<n>`, owner decision `D<n>` |
| `gate` | auto | `G8-reviewed` (review passed) or `G8-findings` |
| `before`, `after` | note | behaviour before and after, in words, when the As-Is gap change does not already say it |
| `impact` | note | systems, users, data, business process affected |
| `decision` | note | ADR / decision-log IDs that justify the change |
| `evidence` | auto + note | review report and commits are automatic; CI check runs and GitHub deployments of the head commit are added from GitHub (an empty answer is rechecked for a day); add screenshots, manual checks, or a deploy GitHub never reports (CLI deploys) in a note |
| `validation` | auto + note | CI on the head commit counts only when at least one check really succeeded and none failed (skipped or neutral checks prove nothing); a note adds manual checks |
| `approver` | note | the owner (or a client signatory) when the change needs an approval gate |
| `rollback` | note | how to undo it, when the change is risky |
| `assumption`, `constraint` | note | what was assumed or limited |

A field that does not apply is marked `N/A` with a reason (`--na rollback="docs only"`), never left blank
silently — the same rule as the SDLC templates ("ทำครบทุกงาน").

## What agents do

1. Write commit messages that carry the record: the subject states the objective, the body says why, and both
   name the IDs the work traces to (`fix(api): reject empty amount (FR-07, TC-12)`).
2. When the change moves an As-Is gap, change the gap row in the same commit; the record picks up the
   before → after status by itself.
3. After the review passes, add a note for what git cannot say — at least `impact`, and `before`/`after` for
   behaviour changes, `rollback` for risky ones, `approver` when a gate needed approval. The collector runs
   hourly; run it once first if the record is not there yet. Both scripts live in the owner's private
   `ai-stack` checkout on the empire workstation (`activity/`), so run them from there:

   ```bash
   python3 activity/collect.py          # make sure the record exists
   python3 activity/notes.py add <ACT-id or any commit sha in the range> --role dev \
     --impact "checkout API only" --before "empty amount saved as 0" --after "rejected with 422" \
     --rollback "revert the commit; no migration"
   ```
4. On the empire workstation a Stop hook asks once per activity when a change set reviewed in this session has
   no note yet; answer it with a note or with `--na FIELD=REASON` for the fields that do not apply.
   When a review ends with findings you disputed or left open, the note says so (`--validation` or
   `--decision` naming the dispute), since the record otherwise shows only the first review's findings.
5. Never put secrets, personal data, client payloads or raw prompts in a record or note.

## Ledger and board

- The collector keeps the ledger as JSON Lines and copies it to the hosted knowledge store (space
  `knowledge-base`, `activity/ledger/<yyyy-mm-dd>.jsonl` and `activity/notes.jsonl`); the store keeps every
  version.
- The Change Timeline board shows every record with the field checklist (auto / note / N/A / missing), the
  trace index (ID → change sets), the As-Is before → after list, and a per-repository gate view (As-Is
  standard, open gaps, first-pass review rate, notes coverage).
- Only checkouts inside the empire clone folder or its worktrees, whose `origin` belongs to an exact empire
  owner (the owner's account and the `bookchaowalit-*` empire organizations, never `bookchaowalit-freelance`),
  enter the ledger. Client, freelance and company repositories, and any checkout outside the empire folder
  (for example `~/freelance-hub`), never do, whatever account hosts them.
- Free text (commit messages, review summaries and finding titles) passes a redactor for tokens, keys,
  `password=`-style values and e-mail addresses before it is written.

## Known gaps

- Only change sets the Codex review Stop hook recorded become records; changes that were never reviewed
  (hook switched off, other machines, work done outside Claude Code) have no record.
- The reminder runs beside the review hook, so a change set reviewed during a stop is asked about on the next
  stop, up to one turn late.
- A linked worktree outside the empire folder is excluded only while it still exists; one already removed
  cannot be told apart from an empire worktree (no such workspace exists on the empire workstation).
- Only the root As-Is file is read. A repository with sub-system files
  (`<subdir>/docs/diagrams/01-business-process.md`, see `as-is-to-be.md`) gets no gap before → after for
  them: name the sub-system with the moved gap in the commit message (`apps/billing G3`) and add a note with
  `--before`/`--after`, since a bare `G3` cannot say which file's gap it is.
- `before`/`after`/`impact` exist only where someone wrote a note; the board shows them as missing.
- The board reads G1–G11 from each SDLC project's `phase-gate-records.md` (first table with `Gate` and
  `Status` columns) and links a project to change sets through the GitHub repositories it names or its
  `PRJ-` ID; a project that names no repository and whose ID no commit mentions shows no change sets.
