#!/usr/bin/env python3
"""Tests for ai-app-audit/scripts/quick_checks.py: the worked example and the cases it must get right."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "ai-app-audit"
SCRIPT = SKILL / "scripts" / "quick_checks.py"
EXAMPLE = SKILL / "example" / "app"
TABLE = "create table notes (id int);"
LOCK = "alter table notes enable row level security;"
OPEN = ["no-row-level-security"]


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


def checks(contents: dict[str, str]) -> list[object]:
    return [f["check"] for f in run_files(contents)]


class QuickChecks(unittest.TestCase):
    def test_worked_example_reports_the_planted_faults(self) -> None:
        expected = json.loads((SKILL / "example" / "expected.json").read_text("utf-8"))
        self.assertEqual(run(EXAMPLE), expected)

    def test_later_migration_decides(self) -> None:
        off = 'ALTER TABLE ONLY "public"."notes" DISABLE ROW LEVEL SECURITY;'
        self.assertEqual(checks({"1.sql": TABLE + LOCK}), [])
        self.assertEqual(checks({"1.sql": TABLE + LOCK, "2.sql": off}), OPEN)
        self.assertEqual(checks({"1.sql": TABLE + "drop table notes;"}), [])
        both = "alter table notes add column a int, disable row level security;"
        self.assertEqual(checks({"1.sql": TABLE + LOCK + both}), OPEN)
        made_again = TABLE + LOCK + "drop table scratch, public.notes;" + TABLE
        self.assertEqual(checks({"1.sql": made_again}), OPEN)

    def test_commented_out_lock_does_not_count(self) -> None:
        sql = f"/* first\nline */\n{TABLE}\n-- {LOCK}"
        found = run_files({"1.sql": sql})
        self.assertEqual([(f["check"], f["line"]) for f in found], [(OPEN[0], 3)])

    def test_text_in_a_string_is_not_a_statement(self) -> None:
        sql = f"{TABLE} comment on table notes is '{LOCK}';"
        self.assertEqual(checks({"1.sql": sql}), OPEN)

    def test_test_data_does_not_hide_a_migration(self) -> None:
        app = {"db/migrations/1.sql": TABLE, "test/9.sql": LOCK}
        self.assertEqual(checks(app), OPEN)

    def test_two_projects_and_an_export_are_read_apart(self) -> None:
        first, second = "a/migrations/1.sql", "b/migrations/1.sql"
        found = run_files({first: TABLE, second: TABLE + LOCK, "schema.sql": TABLE})
        self.assertEqual([f["file"] for f in found], [first, "schema.sql"])

    def test_search_path_is_left_to_a_person(self) -> None:
        sql = f"{TABLE}{LOCK}\nset search_path to internal;"
        self.assertEqual(checks({"1.sql": sql}), ["not-read"])
        self.assertEqual(checks({"1.sql": "set search_path = public;"}), [])

    def test_renamed_table_keeps_its_state(self) -> None:
        sql = TABLE + LOCK + "alter table notes rename to memos;"
        off = "alter table memos disable row level security;"
        self.assertEqual(checks({"1.sql": sql}), [])
        self.assertEqual(checks({"1.sql": sql, "2.sql": off}), OPEN)
        again = "alter table if exists notes rename to memos;"
        self.assertEqual(checks({"1.sql": TABLE + again + again}), OPEN)

    def test_lock_before_the_table_exists_does_not_count(self) -> None:
        skipped = LOCK.replace("table", "table if exists")
        self.assertEqual(checks({"1.sql": skipped + TABLE}), OPEN)
        drop = "drop policy if exists p on notes;"
        self.assertEqual(checks({"1.sql": skipped + drop + TABLE}), OPEN)
        moved = "alter table notes rename to memos;"
        again = skipped + moved.replace("table", "table if exists")
        self.assertEqual(checks({"1.sql": TABLE + moved + again}), OPEN)

    def test_create_that_is_skipped_keeps_what_was_set(self) -> None:
        policy = "create policy p on notes using (true);"
        create = TABLE.replace("table", "table if not exists")
        self.assertEqual(checks({"1.sql": LOCK + policy + create}), ["open-policy"])
        off = "alter table if exists notes disable row level security;"
        self.assertEqual(checks({"1.sql": off + LOCK + create}), [])

    def test_table_in_another_schema_is_named_with_it(self) -> None:
        found = run_files({"1.sql": "create table api.orders (id int);"})
        self.assertEqual([f["check"] for f in found], OPEN)
        self.assertIn("table api.orders", str(found[0]["detail"]))

    def test_last_change_to_a_policy_decides(self) -> None:
        own = TABLE + LOCK + "create policy p on notes using (id = 1);"
        wide = own.replace("id = 1", "true")
        widen = "alter policy p on notes using (true);"
        narrow = "alter policy p on notes using (id = 1);"
        drop = "drop policy if exists p on notes;"
        self.assertEqual(checks({"1.sql": own}), [])
        self.assertEqual(checks({"1.sql": wide}), ["open-policy"])
        self.assertEqual(checks({"1.sql": own, "2.sql": widen}), ["open-policy"])
        self.assertEqual(checks({"1.sql": wide, "2.sql": narrow}), [])
        self.assertEqual(checks({"1.sql": wide, "2.sql": drop}), [])

    def test_restrictive_policy_does_not_open_rows(self) -> None:
        policy = "create policy p on notes as restrictive using (true);"
        self.assertEqual(checks({"1.sql": TABLE + LOCK + policy}), [])

    def test_table_made_by_the_host_is_followed(self) -> None:
        policy = "create policy p on storage.objects for select using (true);"
        self.assertEqual(checks({"1.sql": policy}), ["open-policy"])
        named = policy.replace("policy p", 'policy "read if exists"')
        self.assertEqual(checks({"1.sql": named}), ["open-policy"])
        off = "alter table storage.objects disable row level security;"
        self.assertEqual(checks({"1.sql": off}), OPEN)
        maybe = off.replace("table", "table if exists")
        self.assertEqual(checks({"1.sql": maybe}), OPEN)
        later = "create policy p on notes using (id = 1);" + TABLE
        self.assertEqual(checks({"1.sql": later}), OPEN)

    def test_env_value_is_never_printed(self) -> None:
        marker = "VITE_PRIVATE_KEY_MADE_UP"
        lines = ["=".join([n, marker]) for n in ("OTHER", "VITE_SERVICE_ROLE_NOTE")]
        found = run_files({".env": "\n".join(lines)})
        self.assertNotIn(marker, json.dumps(found))
        self.assertEqual(
            [(f["check"], f["line"]) for f in found],
            [("env-file-in-source", 1), ("secret-in-browser", 2)],
        )

    def test_api_key_in_browser_is_a_question(self) -> None:
        for code in (
            "start(import.meta.env.VITE_OPENAI_API_KEY);",
            'start(process.env["NEXT_PUBLIC_MAP_API_KEY"]);',
            "const { PUBLIC_MAP_API_KEY } = import.meta.env;",
            '<Map :access="env.VITE_MAP_API_KEY" />',
        ):
            with self.subTest(code):
                self.assertEqual(checks({"a.ts": code}), ["api-key-in-browser"])

    def test_text_in_code_is_not_printed(self) -> None:
        self.assertEqual(run_files({"a.ts": 'open("VITE_PASSWORD_MADE_UP");'}), [])

    def test_lockfile_covers_only_its_own_workspace(self) -> None:
        app = {"package.json": "{}", "yarn.lock": "", "web/package.json": "{}"}
        self.assertEqual([f["file"] for f in run_files(app)], ["web/package.json"])
        app["package.json"] = '{"workspaces": ["web"]}'
        self.assertEqual(run_files(app), [])

    def test_script_named_workspaces_is_not_a_workspace(self) -> None:
        manifest = '{"scripts": {"workspaces": "x"}}'
        app = {"package.json": manifest, "yarn.lock": "", "web/package.json": "{}"}
        self.assertEqual([f["file"] for f in run_files(app)], ["web/package.json"])

    def test_long_number_in_a_manifest_does_not_stop_the_scan(self) -> None:
        manifest = '{"workspaces": ["web"], "n": ' + "1" * 5000 + "}"
        app = {"package.json": manifest, "yarn.lock": "", "web/package.json": "{}"}
        self.assertEqual(run_files(app), [])

    @unittest.skipIf(
        not hasattr(os, "geteuid") or os.geteuid() == 0, "needs a user without root"
    )
    def test_folder_that_cannot_be_listed_is_named_as_not_read(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            locked = Path(tmp, "locked")
            locked.mkdir(mode=0)
            try:
                found = run(Path(tmp))
            finally:
                locked.chmod(0o700)
        self.assertEqual(
            [(f["check"], f["file"]) for f in found], [("not-read", "locked")]
        )

    def test_large_file_is_named_as_not_read(self) -> None:
        self.assertEqual(checks({"dump.sql": " " * 2_000_001}), ["not-read"])

    def test_missing_folder_is_an_error(self) -> None:
        done = subprocess.run(
            [sys.executable, str(SCRIPT), "/no/such/app"],
            capture_output=True,
            check=False,
        )
        self.assertEqual(done.returncode, 2)


if __name__ == "__main__":
    unittest.main()
