---
name: taste-and-judgment
description: Make work good enough to compete, and judge honestly whether it is. Loads the taste profile, rubric and brand of the domain (32 domains, from UI and code to music, research and law), then runs research, direction, options, critique, refine and independent evaluation until the gate is met. Use when starting anything people will see, use or pay for; when asked if a work is good, better than a competitor, ready to sell, ready for the portfolio or too generic; when choosing between versions; or when recording a quality score. Not for finding bugs in code (qa-testing), a screen-by-screen UX audit (ux-review) or wording alone (plain-writing).
---

# Taste and Judgment

## Overview

Good work here means: it does its job, it holds up beside the best in its
field, and someone other than its maker says so with evidence. The standard is
one set of documents in the hosted knowledge store (space `knowledge-base`,
folder `knowledge/taste/`). This skill is how to use it. It adds no standard of
its own: when the two differ, the store is right.

| Document | What it gives |
|---|---|
| `taxonomy.yaml` | the 32 domains, and which one covers a workspace, field or industry |
| `profiles/<domain>.yaml` | principles, sourced standards, references, rubric, faults, done |
| `brands/<brand>.yaml` | how one brand looks and sounds; brands differ on purpose |
| `owner.yaml` | what the owner chose, praised and turned down |
| `levels.yaml` | levels L0 to L5, and the level each gate needs |
| `history/<work>.yaml` | every assessment of a work, with its evidence |

In the hub folder one command reads them all: `python3 infra/scripts/utils/taste.py`
(`match`, `brief`, `rubric`, `score`, `gate`, `due`). Elsewhere read the
documents with the `knowledge.store.get` tool.

## Workflow

1. **Name the domain and the job.** One main domain, at most two more
   (`match "<request>"`). Write down who it is for, what they should do or
   feel, and which gate it must pass.
2. **Load the standard before making anything.** `brief <domain> --brand
   <brand>`: its principles, faults, done list and bars. Read the other skill
   for the craft itself (graphic-design, media-production, plain-writing ...).
3. **Research.** Look at two or more real works from the profile's references
   that do the same job. Note the principle that makes each work, not its
   surface. Do not copy.
4. **Set a direction.** One sentence: what this will be known for and what it
   gives up for that. If the sentence would fit any competitor, it is not a
   direction yet.
5. **Make options where taste decides.** Two or three that differ in idea, not
   in colour. Choose one and write why, against the job and the profile.
6. **Critique as a stranger.** Go through the profile's faults one by one, then
   the signs of generic AI work below. Look at the real result (open the page,
   play the sound, run the program), never at the plan.
7. **Refine and look again** until no fault is left that a buyer would notice.
   Stop when a round changes nothing a buyer would see, and say what is left.
8. **Have it judged by someone else.** Give the rubric, the work and the job to
   a judge that did not make it and does not know your opinion: another
   session, another model, better a client or a practitioner. For L3 and up,
   add a blind comparison with two named competitors: pictures or files under
   letters, in mixed order.
9. **Record and gate.** Save the assessment to `history/<work>.yaml` (read it
   first and pass `if_version`), then `gate <work> --for <gate>`. Below the
   gate: fix the top gap and go back to step 6, or say plainly that it is not
   there.

## Signs of generic AI work

Each is a question to answer, not a ban.

- Could a competitor put their name on it with nothing else changed?
- Rows of equal cards, one icon each, three words of praise each?
- Claims with no number, name, picture or thing to open?
- Decoration that says nothing about the subject (gradients, blobs, sparkles)?
- Every part the same size and loudness, so nothing leads?
- Text that announces what it will say, or Thai that reads as translated?
- Labels meant for the team, not the reader?
- Safe middle everywhere: no choice a person could disagree with?

## Decision rules

- Three things are kept apart in every judgment: objective quality (measured),
  taste (argued, with a reason), and preference (the owner's or the client's,
  named as such). Preference never raises a quality score.
- A level is worked out from evidence. Nobody types it, and a missing proof
  means the lower level. Maker's own score: L1 at most. AI judge: L3 at most.
- Scores within half a point of each other are the same score.
- A strong work with one broken basic (a dead link, unreadable text, a false
  claim) fails its gate until that is fixed.
- The brand wins over the trend; the reader's task wins over the brand.
- Internal tools need L1. Do not polish what nobody will see.

| Gate | Needs |
|---|---|
| internal use | L1 |
| production, client delivery, public content | L2 |
| commercial launch | L3 |
| portfolio | L3 and the profile's portfolio bar |
| premium price | L4 and the profile's premium bar |

## Failure handling

- The store cannot be reached: use the snapshot under
  `~/.cache/solo-empire/knowledge-base`, say how old it is, and do not record.
- No profile fits: use the nearest one, name the misfit in the assessment, and
  propose the change; do not make up a private standard.
- No independent judge is free: hand over at L1 for internal use only, and say
  so. For every other gate report "gate not met: no independent judge" and hold
  the work until it is judged or the owner accepts the exception.
- Judges disagree by more than one point on a criterion: compare their
  evidence, not their numbers; get a third look or keep the lower score.
- A reference has changed or died: replace it and raise the profile's version.

## Skill contract

- **Inputs:** the work or the request, who it is for, the brand, and the gate it
  must pass.
- **Tools:** the knowledge store documents above or `taste.py` in the hub; the
  craft skill of the domain; a judge that did not make the work. Missing
  store: the local snapshot, and nothing is recorded.
- **Outputs:** the chosen direction with its reason, the finished work, the
  assessment (scores, evidence, confidence, gaps) and the gate's answer.
- **Validation:** every score names evidence that can be opened again, the judge is
  not the maker, and `taste.py check` accepts the saved file.
- **Permissions:** judging is read-only; saving an assessment is free; publishing,
  sending, spending and changing a brand stay with the owner. Client work is
  recorded without client names or private content.
- **Examples:** “งานนี้ดีพอจะขายหรือยัง เทียบกับเจ้าอื่นแล้วเป็นยังไง” · “Make the
  landing page for this product, and prove it holds up beside two competitors.”
