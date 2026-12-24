---
name: skill-template
description: Scaffold-only starting template for a new portable Solo Empire AI skill package; copy it into skills/<name>/ and fill in the placeholders. Use only when you need the blank SKILL.md structure. Not for auditing, de-duplicating, updating, retiring, or validating skills — use govern-ai-skills.
---

# [Skill name]

## Overview

[State what this skill enables and the kind of task it handles. Keep this
section short; the frontmatter description is the trigger contract.]

## Workflow

1. Read the relevant repository guidance and current source of truth.
2. [First task-specific step]
3. [Next task-specific step]
4. Verify the result with the narrowest relevant check.

## Decision rules

- [Condition] → [Action]
- [Condition] → [Action]

## Resources

- `references/<file>.md` — [Read when ...]
- `scripts/<file>` — [Run when ...]
- `assets/<file>` — [Use when ...]

[Delete unused resource entries and this instruction before publishing the
skill. Fill every line of the contract below; the governance check rejects a
package that misses one or still holds a placeholder. Do not add a README, changelog, or installation guide inside a skill.]

## Skill contract

- **Inputs:** [What the skill needs before it can start]
- **Tools:** [Commands, scripts, templates and MCP tools it uses, and what happens when
  one is missing]
- **Outputs:** [The files, records or answer it leaves behind]
- **Validation:** [How to prove the output is right, as checks someone can run]
- **Permissions:** [What is free, and what needs the owner's yes]
- **Examples:** “[A real request in the owner's words]” · “[A second request that should
  also pick this skill]”
