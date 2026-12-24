#!/usr/bin/env python3
"""Tests for the skill governance audit (standalone: no registry hub required)."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from skill_governance import (
    CONTRACT_FIELDS,
    architecture_root,
    audit,
    validate_contract,
    validate_skill_package,
)


class SkillGovernanceTest(unittest.TestCase):
    def test_tool_selection_policy_is_capability_first_and_context_bounded(self):
        skill = (REPO_ROOT / "ai-agent-workflows" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        section_heading = "## Tool selection and context efficiency"
        self.assertIn(section_heading, skill)
        start = skill.index(section_heading)
        end = skill.index("## Core workflow", start)
        policy = " ".join(skill[start:end].lower().split())
        for required_rule in (
            "choose one best interface",
            "do not call each available interface in sequence",
            "for solo empire local data",
            "structured output",
            "purpose-built mcp/api",
            "tool order is a tie-breaker only",
            "web search",
            "browser ui",
            "signed-in or site-specific",
            "context tokens",
            "full page trees",
            "does not guarantee lower provider billing",
        ):
            with self.subTest(rule=required_rule):
                self.assertIn(required_rule, policy)
        agent_skill = (REPO_ROOT / "ai-agents" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("skills/ai-agent-workflows/SKILL.md", agent_skill)

    def test_repository_skill_system_passes(self):
        result = audit()
        self.assertEqual(result["status"], "ok", result["errors"])
        self.assertGreaterEqual(result["skill_count"], 13)
        self.assertEqual(result["warnings"], [])

    def test_product_documentation_is_not_a_skill_package(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            for name in ("DOCPACK", "new-skill"):
                (repo / name).mkdir()

            result = audit(repo)
            self.assertNotIn("DOCPACK: missing SKILL.md", result["errors"])
            self.assertNotIn(
                "README.md is missing inventory entry: DOCPACK", result["errors"]
            )
            self.assertIn("new-skill: missing SKILL.md", result["errors"])

    def test_role_coverage_candidates_when_architecture_is_present(self):
        architecture = architecture_root(REPO_ROOT)
        if not (architecture / "docs/registries/ROLE-COVERAGE.yaml").is_file():
            self.skipTest("architecture documents not present")
        result = audit()
        self.assertEqual(
            {item["id"] for item in result["role_coverage"]["candidate_skill_gaps"]},
            {"engagement-delivery", "operations-platform", "finance-and-legal"},
        )

    def test_router_audit_is_skipped_without_router_path(self):
        old = os.environ.pop("SOLO_ROUTER_PATH", None)
        try:
            self.assertIn("skipped", audit()["router"])
        finally:
            if old is not None:
                os.environ["SOLO_ROUTER_PATH"] = old

    def test_package_validator_rejects_missing_metadata_and_large_body(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            skill_dir = Path(temp_dir) / "oversized-skill"
            skill_dir.mkdir()
            body = "\n".join("instruction" for _ in range(501))
            (skill_dir / "SKILL.md").write_text(
                "---\n"
                "name: oversized-skill\n"
                "description: Validate that an oversized test package is rejected safely.\n"
                "---\n"
                "# Oversized Skill\n"
                f"{body}\n",
                encoding="utf-8",
            )
            _summary, errors = validate_skill_package(skill_dir)
            self.assertTrue(any("exceeds 500" in error for error in errors))
            self.assertTrue(
                any("missing agents/openai.yaml" in error for error in errors)
            )


GOOD_DESCRIPTION = "Do a job well. Use when the job comes up."
GOOD_BODY = """
# Good

## Workflow

1. Read the request.
2. Do the work.
3. Check the result.

## Skill contract

- **Inputs:** the request and the file it is about.
- **Tools:** the repository's own check script and git.
- **Outputs:** the changed file and a short report
  that continues on a second line.
- **Validation:** the check script exits with zero.
- **Permissions:** drafts are free; sending needs a yes.
- **Examples:** “Do the job for this file” · “ช่วยทำงานนี้ให้หน่อย”
"""


class SkillContractTest(unittest.TestCase):
    def check(self, body=GOOD_BODY, description=GOOD_DESCRIPTION, name="good-skill"):
        return validate_contract(name, description, body)

    def test_complete_contract_passes(self):
        self.assertEqual(self.check(), [])

    def test_each_missing_field_is_named(self):
        for field in CONTRACT_FIELDS:
            with self.subTest(field=field):
                body = GOOD_BODY.replace(f"- **{field}:**", "- ")
                self.assertTrue(any(field in e for e in self.check(body)))

    def test_description_needs_activation_criteria(self):
        errors = self.check(description="Does a job for the people who need that job.")
        self.assertTrue(any("when to use it" in e for e in errors))

    def test_missing_section_and_workflow_are_reported(self):
        errors = self.check("\n# Good\n\nOnly prose.\n")
        self.assertTrue(any("missing '## Skill contract'" in e for e in errors))
        self.assertTrue(any("workflow" in e for e in errors))

    def test_contract_inside_a_code_block_does_not_count(self):
        fenced = (
            GOOD_BODY.replace("## Skill contract", "```md\n## Skill contract") + "```\n"
        )
        self.assertTrue(
            any("missing '## Skill contract'" in e for e in self.check(fenced))
        )

    def test_indented_and_unclosed_fences_do_not_count(self):
        for fence in ("  ```md\n", "~~~\n", "````md\n```\n"):
            with self.subTest(fence=fence):
                body = GOOD_BODY.replace(
                    "## Skill contract", fence + "## Skill contract"
                )
                self.assertTrue(
                    any("missing '## Skill contract'" in e for e in self.check(body))
                )

    def test_text_after_a_closed_fence_still_counts(self):
        body = GOOD_BODY.replace(
            "## Skill contract", "```\nx\n```\n\n## Skill contract"
        )
        self.assertEqual(self.check(body), [])

    def test_an_empty_field_does_not_borrow_the_next_paragraph(self):
        body = GOOD_BODY.replace(
            "**Permissions:** drafts are free; sending needs a yes.",
            "**Permissions:**\n\nA long paragraph that belongs to nothing at all.\n",
        )
        self.assertTrue(any("Permissions" in e for e in self.check(body)))

    def test_a_link_is_not_a_placeholder_and_a_late_placeholder_is(self):
        old = "the request and the file it is about."
        link = GOOD_BODY.replace(old, "[The request form](form.md) and its file.")
        self.assertEqual(self.check(link), [])
        late = GOOD_BODY.replace(old, "the request and [What the skill needs to start]")
        self.assertTrue(any("placeholder" in e for e in self.check(late)))

    def test_a_package_with_an_empty_body_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            skill = Path(directory) / "empty-skill"
            skill.mkdir()
            (skill / "SKILL.md").write_text(
                f"---\nname: empty-skill\ndescription: {GOOD_DESCRIPTION}\n---\n",
                encoding="utf-8",
            )
            _summary, errors = validate_skill_package(skill)
            self.assertTrue(any("Skill contract" in e for e in errors))

    def test_fields_after_the_section_do_not_count(self):
        body = GOOD_BODY.replace("- **Examples:**", "## Other\n\n- **Examples:**")
        self.assertTrue(any("Examples" in e for e in self.check(body)))

    def test_one_example_is_not_enough(self):
        body = GOOD_BODY.replace(" · “ช่วยทำงานนี้ให้หน่อย”", "")
        self.assertTrue(any("quoted examples" in e for e in self.check(body)))

    def test_placeholders_only_pass_in_the_template(self):
        body = GOOD_BODY.replace(
            "the request and the file it is about.", "[What the skill needs to start]"
        )
        self.assertTrue(any("placeholder" in e for e in self.check(body)))
        self.assertEqual(self.check(body, name="skill-template"), [])


if __name__ == "__main__":
    unittest.main()
