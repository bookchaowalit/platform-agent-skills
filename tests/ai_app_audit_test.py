#!/usr/bin/env python3
"""Tests for ai-app-audit/scripts/quick_checks.py: the worked example and the cases it must get right."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "ai-app-audit"
SCRIPT = SKILL / "scripts" / "quick_checks.py"
EXAMPLE = SKILL / "example" / "app"
LOCK = "alter table notes enable row level security;"


def run(folder: Path) -> list[dict[str, object]]:
    done = subprocess.run(
        [sys.executable, str(SCRIPT), str(folder)],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(done.stdout)


def run_files(contents: dict[str, str]) -> list[dict[str, object]]:
    with tempfile.TemporaryDirectory() as tmp:
        for name, text in contents.items():
            path = Path(tmp, name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        return run(Path(tmp))


class QuickChecks(unittest.TestCase):
    def test_worked_example_reports_the_planted_faults(self) -> None:
        expected = json.loads((SKILL / "example" / "expected.json").read_text("utf-8"))
        self.assertEqual(run(EXAMPLE), expected)

    def test_fault_that_needs_a_person_is_not_claimed(self) -> None:
        self.assertTrue((EXAMPLE / "src" / "orders.js").is_file())
        self.assertNotIn("src/orders.js", {f["file"] for f in run(EXAMPLE)})

    def test_later_migration_decides(self) -> None:
        first = f"create table notes (id int);\n{LOCK}"
        off = 'ALTER TABLE ONLY "public"."notes" DISABLE ROW LEVEL SECURITY;'
        self.assertEqual(run_files({"1.sql": first}), [])
        found = run_files({"1.sql": first, "2.sql": off})
        self.assertEqual([f["check"] for f in found], ["no-row-level-security"])
        dropped = "create table notes (id int); drop table notes;"
        self.assertEqual(run_files({"1.sql": dropped}), [])

    def test_commented_out_lock_does_not_count(self) -> None:
        sql = f"/* first\nline */\ncreate table notes (id int);\n-- {LOCK}"
        found = run_files({"1.sql": sql})
        self.assertEqual(
            [(f["check"], f["line"]) for f in found], [("no-row-level-security", 3)]
        )

    def test_other_schema_is_left_alone(self) -> None:
        self.assertEqual(
            run_files({"1.sql": "create table private.notes (id int);"}), []
        )

    def test_env_value_is_never_printed(self) -> None:
        marker = "not-a-real-value"
        line = "=".join(["VITE_SERVICE_ROLE_NOTE", marker])
        found = run_files({".env": line, ".env.example": line})
        self.assertNotIn(marker, json.dumps(found))
        self.assertEqual(
            [(f["check"], f["file"]) for f in found],
            [
                ("env-file-in-source", ".env"),
                ("secret-in-browser", ".env"),
                ("secret-in-browser", ".env.example"),
            ],
        )

    def test_lockfile_at_the_top_covers_a_workspace(self) -> None:
        workspace = {"package.json": "{}", "yarn.lock": "", "web/package.json": "{}"}
        self.assertEqual(run_files(workspace), [])
        found = run_files({"package.json": "{}"})
        self.assertEqual([f["check"] for f in found], ["no-lockfile"])

    def test_missing_folder_is_an_error(self) -> None:
        done = subprocess.run(
            [sys.executable, str(SCRIPT), "/no/such/app"],
            capture_output=True,
            check=False,
        )
        self.assertEqual(done.returncode, 2)


if __name__ == "__main__":
    unittest.main()
