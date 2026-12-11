"""No skill may tell an agent to serve a folder on every network interface.

`python -m http.server --bind 0.0.0.0` (or with no --bind, which also listens on
all interfaces) shares the whole served folder with the LAN and tailnet.
"""

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SERVER = re.compile(r"http\.server[^\n]*")


class PreviewBindTest(unittest.TestCase):
    def test_http_server_binds_loopback_only(self):
        offenders = []
        for path in ROOT.rglob("*.md"):
            if any(part in {"node_modules", ".git", ".venv"} for part in path.parts):
                continue
            for line in SERVER.findall(
                path.read_text(encoding="utf-8", errors="replace")
            ):
                if "python" not in line:
                    continue
                if "--bind 127.0.0.1" not in line and "--bind localhost" not in line:
                    offenders.append(f"{path.relative_to(ROOT)}: {line.strip()}")
        self.assertEqual(offenders, [], "\n".join(offenders))

    def test_predictingthepast_dashboard_not_in_shared_tmp(self):
        text = (ROOT / "vendor/predictingthepast/SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("HTML_FILE=/tmp/dashboard.html", text)
        self.assertNotIn("--bind 0.0.0.0", text)
        self.assertIn("--bind 127.0.0.1", text)


if __name__ == "__main__":
    unittest.main()
