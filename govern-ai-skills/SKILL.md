---
name: govern-ai-skills
description: Audit, add, update, de-duplicate, and retire repository-owned Solo Empire AI skill packages while keeping routing, UI metadata, documentation inventory, tests, and context size aligned. Use when asked what skill is missing, whether skills overlap, to create or improve a skill, or to validate the skill system without changing the existing model or token policy.
---

# Govern AI Skills

Keep the skill system small, discoverable, testable, and provider-neutral.

## Workflow

1. Read `../architecture-docs/docs/AI-AGENT-GUIDE.md` (or
   `SOLO_ARCHITECTURE_ROOT/docs/AI-AGENT-GUIDE.md`) and inspect the skill
   repository worktree status. Consult architecture and owning repository
   documentation for ownership. Preserve unrelated changes.
2. Run `task audit` for governance audit JSON and `task check` for complete
   skill-repository checks; treat their errors as
   evidence. Review `role_coverage.candidate_skill_gaps` as declared candidates;
   do not infer a missing capability from folder names alone.
3. Classify the request as one of: extend an existing skill, add a new skill,
   move repeated deterministic logic into `infra/`, or make no skill change.
4. Before adding a skill, define representative trigger prompts, inputs,
   output, owner, stop condition, approvals, failure cases, and verification.
   Record them in the package: the description says when to use it and when
   not to, and `## Skill contract` holds Inputs, Tools, Outputs, Validation,
   Permissions and Examples. `scripts/skill_governance.py` enforces this.
5. Use the active `skill-creator` scaffold for a new package. Keep reusable
   instructions in a skill package at this repository root; keep runtime code
   and operational commands in their owning repositories (`platform-ops-cli`
   for operations, `architecture-docs` for architecture documents). Add references or assets only when progressive disclosure needs
   them.
6. Keep `SKILL.md` concise, update `agents/openai.yaml` and this repository's
   `README.md`, and add a router entry only when short requests need a
   distinct deterministic route.
7. Preserve the existing context and token policy unless the user explicitly
   asks to change it. Never change model selection, cache policy, token
   budgets, or maximum context files as a side effect of skill maintenance.
8. Run the skill validator, focused tests, and repository documentation checks
   before handoff.
9. Try a new or changed skill before calling it done: give a fresh agent only
   the skill and a made-up but realistic request, tell it to save, send and
   change nothing outside a scratch folder or test project, compare the result with the
   Validation line, and check that similar requests still pick the neighbouring
   skill. Report what failed and what was not tried.

## Decision rules

- An existing skill covers the same user outcome → improve it instead of
  creating an overlapping package.
- Logic is repeated, deterministic, or failure-sensitive → implement it in an
  `infra/` script and keep only the operating procedure in the skill.
- The request is a one-off task with no reusable workflow → do not add a skill.
- A skill body exceeds 500 lines or 5,000 words → split optional detail into a
  directly linked reference before adding more context.
- Router keywords overlap → make priority intentional and add a regression
  test for the ambiguous prompt.
- Publishing, external writes, production changes, spending, or destructive
  actions → stop at an explicit approval gate.

## Handoff

Report the evidence-backed gap, whether a package was added or extended, files
changed, routing behavior, context/token policy values, tests run, warnings,
and the next safe action.

## Skill contract

- **Inputs:** the capability in question, evidence that it repeats, and the current
  skill inventory.
- **Tools:** `task audit`, `task check`, `scripts/skill_governance.py`, the role
  coverage registry, and `skill-template`.
- **Outputs:** a decision to extend, add, move to code or do nothing, with the changed
  package, README line and test results.
- **Validation:** `task check` passes, the contract section is complete, and
  representative prompts pick the right skill.
- **Permissions:** edits on a branch are free; model, token and cache policy, and
  removal of a skill in use, need the owner's yes.
- **Examples:** “เรายังขาด skill ด้านไหน” · “Do these two skills overlap, and which one
  should stay?”
