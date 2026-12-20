"""Tests for thai_polish.py with a fake agy (no network)."""

from __future__ import annotations

import io
import os
import stat
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plain-writing" / "scripts"))

import thai_polish

STIFF = "ทีมงานได้ทำการตรวจสอบระบบ 1,250 เครื่อง ซึ่งพบปัญหา 3 จุด ดูที่ https://example.com/r\n"


class PolishTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.bin = self.dir / "bin"
        self.bin.mkdir()
        self.src = self.dir / "draft.md"
        self.src.write_text(STIFF, encoding="utf-8")

    def fake_agy(self, reply: str, code: int = 0) -> None:
        path = self.bin / "agy"
        body = (
            f'#!/bin/sh\necho "$@" > "$(dirname "$0")/args"\n'
            f"cat <<'EOF'\n{reply}\nEOF\nexit {code}\n"
        )
        path.write_text(body, encoding="utf-8")
        path.chmod(path.stat().st_mode | stat.S_IEXEC)

    def run_main(self, *args: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        env = {"PATH": os.pathsep.join([str(self.bin), "/usr/bin", "/bin"])}
        with (
            mock.patch.dict(os.environ, env),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            code = thai_polish.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_refuses_without_public(self) -> None:
        self.fake_agy("x")
        code, _, err = self.run_main(str(self.src))
        self.assertEqual(code, 2)
        self.assertIn("--public", err)
        self.assertFalse(
            (self.bin / "args").exists(), "nothing may be sent without --public"
        )

    def test_writes_polished_file_in_plan_mode(self) -> None:
        self.fake_agy(
            "```\nทีมตรวจระบบ 1250 เครื่องแล้ว พบปัญหา 3 จุด ดูที่ https://example.com/r\n```"
        )
        code, out, _ = self.run_main(str(self.src), "--public", "--type", "status")
        self.assertEqual(code, 0, out)
        polished = (self.dir / "draft.polished.md").read_text(encoding="utf-8")
        self.assertTrue(polished.startswith("ทีมตรวจระบบ"))
        self.assertNotIn("```", polished)
        args = (self.bin / "args").read_text(encoding="utf-8")
        self.assertIn("--mode plan", args)
        self.assertIn("ทำการ", args, "the Thai house rules travel in the prompt")

    def test_reports_lost_numbers_and_links(self) -> None:
        self.fake_agy("ทีมตรวจระบบแล้ว พบปัญหาสามจุด")
        code, out, _ = self.run_main(str(self.src), "--public")
        self.assertEqual(code, 1)
        for lost in ("1,250", "3", "https://example.com/r"):
            self.assertIn(lost, out)

    def test_agy_failure_and_missing(self) -> None:
        self.fake_agy("", code=4)
        self.assertEqual(self.run_main(str(self.src), "--public")[0], 3)
        (self.bin / "agy").unlink()
        code, _, err = self.run_main(str(self.src), "--public")
        self.assertEqual(code, 3)
        self.assertIn("Mac", err)

    def test_prompt_forbids_new_facts(self) -> None:
        prompt = thai_polish.build_prompt("ข้อความ", "post", "rules")
        self.assertIn("Add no fact", prompt)
        self.assertIn("<text>\nข้อความ\n</text>", prompt)


if __name__ == "__main__":
    unittest.main()
