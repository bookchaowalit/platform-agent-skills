#!/usr/bin/env python3
"""The plugin as a machine gets it: a copy of the tracked files in a throwaway folder, run
through the commands it declares (hooks.json, .mcp.json) and through the check commands.

Nothing here reaches GitHub, Infisical or the tool hub: HOME is empty, ``infisical`` and ``gh``
are stand-ins, and the GitHub status of the UI review gate is off.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
NOT_SKILLS = {
    "DOCPACK",
    "scripts",
    "tests",
    "docs",
    "node_modules",
    "vendor",
    "hooks",
    "agents",
}


def tracked() -> list[str]:
    listed = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "ls-files", "-z"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return [name for name in listed.split("\0") if name]


class InstalledPluginTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = Path(folder.name)
        # A space in the path: the declared commands must quote ${CLAUDE_PLUGIN_ROOT}.
        self.plugin = base / "plugin cache" / "solo"
        for name in tracked():
            target = self.plugin / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO_ROOT / name, target, follow_symlinks=False)
        self.base = base
        self.home = base / "home"
        self.bin = base / "bin"
        self.home.mkdir()
        self.bin.mkdir()
        (self.bin / "python3").symlink_to(sys.executable)
        self.stand_in("infisical", "exit 1")
        self.stand_in("gh", "exit 1")
        self.env = {
            "PATH": f"{self.bin}{os.pathsep}{os.environ.get('PATH', '')}",
            "HOME": str(self.home),
            "CLAUDE_PLUGIN_ROOT": str(self.plugin),
            "UI_REVIEW_STATE_DIR": str(base / "state"),
            "UI_REVIEW_GITHUB_STATUS": "off",
            "SOLO_ARCHITECTURE_ROOT": str(base / "no-architecture"),
            "PYTHONDONTWRITEBYTECODE": "1",
        }

    def stand_in(self, name: str, script: str) -> None:
        path = self.bin / name
        path.write_text(f"#!/bin/sh\n{script}\n", encoding="utf-8")
        path.chmod(0o755)

    def run_in_plugin(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, *args],
            cwd=self.plugin,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )

    def declared(self, command: str, stdin: str = "") -> str:
        """A command string from a plugin manifest, run by a shell as Claude Code runs it."""
        done = subprocess.run(
            ["sh", "-c", command],
            cwd=self.base,
            env=self.env,
            input=stdin,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn("Traceback", done.stderr)
        self.assertNotIn(
            "skipped (", done.stderr
        )  # the gate lets a command pass when it breaks
        return done.stdout.strip()

    # -- the two check commands on the installed copy ------------------------------------

    def audit(self) -> dict:
        done = self.run_in_plugin("scripts/skill_governance.py", "--json")
        result = json.loads(done.stdout)
        self.assertEqual(
            done.returncode, 0 if result["status"] == "ok" else 1, done.stderr
        )
        return result

    def test_both_checks_accept_the_installed_copy(self) -> None:
        check = self.run_in_plugin("scripts/check_skills.py")
        self.assertEqual(check.returncode, 0, check.stderr)
        result = self.audit()
        self.assertEqual(result["status"], "ok", result["errors"])
        folders = {
            path.parent.name
            for path in self.plugin.glob("*/SKILL.md")
            if path.parent.name not in NOT_SKILLS
        }
        self.assertEqual({skill["name"] for skill in result["skills"]}, folders)

    def test_a_skill_made_from_the_template_is_checked_until_it_is_complete(
        self,
    ) -> None:
        new = self.plugin / "parcel-tracking"
        (new / "agents").mkdir(parents=True)
        template = (self.plugin / "skill-template" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        skill = new / "SKILL.md"

        # Copied and not filled in: both commands refuse it, each by name.
        skill.write_text(template, encoding="utf-8")
        check = self.run_in_plugin("scripts/check_skills.py")
        self.assertEqual(check.returncode, 1)
        self.assertIn(
            "parcel-tracking: frontmatter name 'skill-template'", check.stderr
        )
        errors = "\n".join(self.audit()["errors"])
        self.assertIn(
            "parcel-tracking/SKILL.md: contract still holds a placeholder", errors
        )
        self.assertIn("parcel-tracking: missing agents/openai.yaml", errors)

        head, contract = template.split("## Skill contract")
        head = head.replace("name: skill-template", "name: parcel-tracking")
        contract = "".join(
            f"- **{field}:** a made-up value that is long enough for this field\n"
            for field in ("Inputs", "Tools", "Outputs", "Validation", "Permissions")
        )
        skill.write_text(
            f"{head}## Skill contract\n\n{contract}- **Examples:** “Where is parcel 7?” · “Which parcels are late?”\n",
            encoding="utf-8",
        )
        (new / "agents" / "openai.yaml").write_text(
            "interface:\n"
            "  display_name: Parcel tracking\n"
            "  short_description: Find a parcel and say when it arrives\n"
            "  default_prompt: Use $parcel-tracking to find my parcel.\n",
            encoding="utf-8",
        )
        self.assertEqual(self.run_in_plugin("scripts/check_skills.py").returncode, 0)
        # Complete, but not yet in the README inventory.
        self.assertEqual(
            self.audit()["errors"],
            ["README.md is missing inventory entry: parcel-tracking"],
        )
        with (self.plugin / "README.md").open("a", encoding="utf-8") as readme:
            readme.write("\n- parcel-tracking — made-up package for this test\n")
        result = self.audit()
        self.assertEqual(result["status"], "ok", result["errors"])

    # -- the declared hook ----------------------------------------------------------------

    def git(self, repo: Path, *args: str) -> str:
        identity = ["-c", "user.email=t@example.com", "-c", "user.name=t"]
        return subprocess.run(
            ["git", "-C", str(repo), *identity, *args],
            env=self.env,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    def commit(self, repo: Path, path: str) -> None:
        file = repo / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(f"{path}\n", encoding="utf-8")
        self.git(repo, "add", "-A")
        self.git(repo, "commit", "-q", "-m", path)

    def gate(self, repo: Path, command: str) -> str:
        hooks = json.loads(
            (self.plugin / "hooks" / "hooks.json").read_text(encoding="utf-8")
        )
        (entry,) = hooks["hooks"]["PreToolUse"]
        self.assertEqual(entry["matcher"], "Bash")
        (hook,) = entry["hooks"]
        payload = {
            "tool_name": "Bash",
            "tool_input": {"command": command},
            "cwd": str(repo),
        }
        return self.declared(hook["command"], json.dumps(payload))

    def test_the_declared_hook_stops_a_ui_push_until_the_installed_signoff_is_run(
        self,
    ) -> None:
        repo = self.base / "shop"
        repo.mkdir()
        self.git(repo, "init", "-q", "-b", "main")
        self.git(repo, "remote", "add", "origin", "https://github.com/example/shop.git")
        self.commit(repo, "src/page.tsx")
        self.git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")

        self.commit(repo, "docs/notes.md")
        self.assertEqual(self.gate(repo, "git push origin main"), "")
        self.commit(repo, "src/cart.tsx")
        answer = json.loads(self.gate(repo, "git push origin main"))[
            "hookSpecificOutput"
        ]
        self.assertEqual(answer["permissionDecision"], "deny")
        self.assertIn("src/cart.tsx", answer["permissionDecisionReason"])

        report = self.base / "report.json"
        pages = [
            {"url": "https://shop.example.test/", "width": width}
            for width in (375, 1440)
        ]
        report.write_text(
            json.dumps({"counts": {"blocker": 0}, "pages": pages}), encoding="utf-8"
        )
        signed = self.run_in_plugin(
            "qa-testing/scripts/ui_signoff.py",
            *("--repo", str(repo), "--report", str(report), "--reviewer", "test"),
            *("--verdict", "pass", "--notes", "made-up review", "--no-github-status"),
        )
        self.assertEqual(signed.returncode, 0, signed.stderr)
        self.assertEqual(self.gate(repo, "git push origin main"), "")
        # The sign-off covers that commit, not the next change of the page.
        (repo / "src" / "cart.tsx").write_text("changed\n", encoding="utf-8")
        self.git(repo, "commit", "-q", "-am", "change the cart")
        self.assertIn('"deny"', self.gate(repo, "git push origin main"))

    # -- the declared headers helper ------------------------------------------------------

    def header(self) -> dict:
        servers = json.loads((self.plugin / ".mcp.json").read_text(encoding="utf-8"))
        return json.loads(
            self.declared(servers["mcpServers"]["solo-empire"]["headersHelper"])
        )

    def test_the_declared_headers_helper_reads_the_login_of_this_home(self) -> None:
        self.assertEqual(self.header(), {})
        config = self.home / ".config" / "solo-empire"
        config.mkdir(parents=True)
        (config / "environment.sh").write_text(
            'export INFISICAL_PROJECT_ID="made-up-project"\n', encoding="utf-8"
        )
        self.assertEqual(self.header(), {})  # a project, but the CLI is not logged in
        self.stand_in(
            "infisical",
            'case "$*" in *"SOLO_MCP_REMOTE_TOKEN --projectId made-up-project"*) echo made-up-token;; *) exit 1;; esac',
        )
        self.assertEqual(self.header(), {"Authorization": "Bearer made-up-token"})


if __name__ == "__main__":
    unittest.main()
