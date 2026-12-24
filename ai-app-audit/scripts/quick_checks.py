#!/usr/bin/env python3
"""Read-only first look at the source of an AI-built app. Prints JSON.

It covers faults that secret and package scanners do not report: tables without row level security,
policies open to everyone, server secrets named so that the build puts them in the browser, env files in
the source, and a missing lockfile. It never runs the app and never prints a value, only names and places.

A clean result is not proof of safety: rules set in a dashboard, or by SQL built at run time, are not seen.

Usage: quick_checks.py <app-folder>     (exit 0: checked, 2: not a folder)
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

SKIP = {".git", "node_modules", ".next", ".venv", "venv", "dist", "build", "vendor"}
CODE = {
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".mjs",
    ".cjs",
    ".vue",
    ".svelte",
    ".astro",
    ".html",
}
MAX_BYTES = 2_000_000
LOCKFILES = {
    "package-lock.json",
    "npm-shrinkwrap.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "bun.lock",
    "bun.lockb",
}
PUBLIC_SECRET = re.compile(
    r"\b(?:NEXT_PUBLIC|VITE|EXPO_PUBLIC|REACT_APP)_\w*"
    r"(?:SERVICE_ROLE|SECRET|PRIVATE_KEY|PASSWORD)\w*"
)
IDENT = r'(?:"[^"]+"|\w+)'
TABLE = rf"(?P<table>{IDENT}(?:\s*\.\s*{IDENT})?)"
CREATE = re.compile(
    rf"\bcreate\s+(?:unlogged\s+)?table\s+(?:if\s+not\s+exists\s+)?{TABLE}",
    re.IGNORECASE,
)
DROP = re.compile(rf"\bdrop\s+table\s+(?:if\s+exists\s+)?{TABLE}", re.IGNORECASE)
RLS = re.compile(
    rf"\balter\s+table\s+(?:if\s+exists\s+)?(?:only\s+)?{TABLE}\s+"
    r"(?P<state>enable|disable)\s+row\s+level\s+security",
    re.IGNORECASE,
)
POLICY = re.compile(r"\bcreate\s+policy\b[^;]*", re.IGNORECASE)
OPEN_RULE = re.compile(
    r"\b(?:using|with\s+check)\s*\(\s*\(?\s*true\s*\)?\s*\)", re.IGNORECASE
)
SQL_COMMENT = re.compile(r"--[^\n]*|/\*.*?\*/", re.DOTALL)


def files(root: Path) -> list[Path]:
    found = []
    for folder, names, entries in os.walk(root):
        names[:] = sorted(n for n in names if n not in SKIP)
        paths = [Path(folder, entry) for entry in sorted(entries)]
        found += [path for path in paths if not path.is_symlink()]
    return found


def read(path: Path) -> str:
    try:
        if path.stat().st_size > MAX_BYTES:
            return ""
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def table_name(raw: str) -> str | None:
    """The table without quotes, or None when it is not in the public schema."""
    parts = [
        p[1:-1] if p.startswith('"') else p.lower() for p in re.findall(IDENT, raw)
    ]
    if len(parts) == 2 and parts[0] != "public":
        return None
    return parts[-1]


def line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def check_sql(root: Path, paths: list[Path]) -> list[dict[str, object]]:
    findings: list[dict[str, object]] = []
    tables: dict[str, tuple[str, int]] = {}
    locked: set[str] = set()
    # Migrations run in name order, so the last statement about a table decides its state.
    for path in sorted(p for p in paths if p.suffix.lower() == ".sql"):
        name = path.relative_to(root).as_posix()
        # Blank comments out but keep the newlines, so line numbers stay right.
        text = SQL_COMMENT.sub(lambda m: re.sub(r"[^\n]", " ", m.group()), read(path))
        steps = [(m.start(), "create", m) for m in CREATE.finditer(text)]
        steps += [(m.start(), "drop", m) for m in DROP.finditer(text)]
        steps += [(m.start(), m["state"].lower(), m) for m in RLS.finditer(text)]
        for offset, kind, match in sorted(steps, key=lambda s: s[0]):
            table = table_name(match["table"])
            if table is None:
                continue
            if kind == "create":
                tables.setdefault(table, (name, line_of(text, offset)))
            elif kind == "drop":
                tables.pop(table, None)
                locked.discard(table)
            elif kind == "enable":
                locked.add(table)
            else:
                locked.discard(table)
        findings += [
            {
                "check": "open-policy",
                "file": name,
                "line": line_of(text, m.start()),
                "detail": "policy lets every caller it names through; confirm this is meant",
            }
            for m in POLICY.finditer(text)
            if OPEN_RULE.search(m.group())
        ]
    findings += [
        {
            "check": "no-row-level-security",
            "file": name,
            "line": line,
            "detail": f"table {table}: row level security is not on in the SQL files",
        }
        for table, (name, line) in tables.items()
        if table not in locked
    ]
    return findings


def check(root: Path) -> list[dict[str, object]]:
    paths = files(root)
    findings = check_sql(root, paths)
    for path in paths:
        name = path.relative_to(root).as_posix()
        env_file = path.name == ".env" or path.name.startswith(".env.")
        sample = path.name.endswith((".example", ".sample", ".template"))
        if env_file and not sample:
            findings.append(
                {
                    "check": "env-file-in-source",
                    "file": name,
                    "line": 1,
                    "detail": "env file in the source; if it was shared, rotate its keys",
                }
            )
        if env_file or path.suffix.lower() in CODE:
            text = read(path)
            findings += [
                {
                    "check": "secret-in-browser",
                    "file": name,
                    "line": line_of(text, m.start()),
                    "detail": f"{m.group()} is built into the page anyone can open",
                }
                for m in PUBLIC_SECRET.finditer(text)
            ]
    # A workspace keeps one lockfile at its top, so one at or above the package counts.
    lock_dirs = {p.parent for p in paths if p.name in LOCKFILES}
    findings += [
        {
            "check": "no-lockfile",
            "file": p.relative_to(root).as_posix(),
            "line": 1,
            "detail": "package versions are not pinned by a lockfile",
        }
        for p in paths
        if p.name == "package.json" and not lock_dirs & {p.parent, *p.parent.parents}
    ]
    return sorted(
        findings, key=lambda f: (f["file"], f["line"], f["check"], f["detail"])
    )


def main(argv: list[str]) -> int:
    if len(argv) != 2 or not Path(argv[1]).is_dir():
        print("usage: quick_checks.py <app-folder>", file=sys.stderr)
        return 2
    print(json.dumps(check(Path(argv[1]).resolve()), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
