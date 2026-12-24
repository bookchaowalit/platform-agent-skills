#!/usr/bin/env python3
"""Read-only first look at the source of an AI-built app. Prints JSON.

It covers faults that secret and package scanners do not report: tables without row level security,
policies open to everyone, keys named so that the build puts them in the browser, env files in the
source, and a missing lockfile. It never runs the app and never prints a value, only names and places.

A clean result is not proof of safety: rules set in a dashboard, and SQL inside functions, DO blocks or
strings, are not seen.

Usage: quick_checks.py <app-folder>     (exit 0: checked, 2: not a folder)
"""

from __future__ import annotations

import json
import os
import re
import sys
from dataclasses import dataclass, field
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
PUBLIC_NAME = r"(?:NEXT_PUBLIC|VITE|EXPO_PUBLIC|REACT_APP)_\w+"
IN_CODE = re.compile(rf"\b{PUBLIC_NAME}")
# In an env file only the name before "=" is read, so a value can never be printed.
IN_ENV = re.compile(
    rf"^[ \t]*(?:export[ \t]+)?(?P<name>{PUBLIC_NAME})[ \t]*=", re.MULTILINE
)
SENSITIVE = re.compile(r"SERVICE_ROLE|SECRET|PRIVATE_KEY|PASSWORD")
IDENT = r'(?:"[^"]+"|\w+)'
TABLE = rf"(?P<table>{IDENT}(?:\s*\.\s*{IDENT})?)"
ALTER = rf"\balter\s+table\s+(?:if\s+exists\s+)?(?:only\s+)?{TABLE}\s+"
STEPS = {
    kind: re.compile(pattern, re.IGNORECASE)
    for kind, pattern in {
        "create": rf"\bcreate\s+(?:unlogged\s+)?table\s+(?:if\s+not\s+exists\s+)?{TABLE}",
        "drop": rf"\bdrop\s+table\s+(?:if\s+exists\s+)?{TABLE}",
        "rename": rf"{ALTER}rename\s+to\s+(?P<new>{IDENT})",
        "enable": rf"{ALTER}enable\s+row\s+level\s+security",
        "disable": rf"{ALTER}disable\s+row\s+level\s+security",
        "policy": rf"\b(?P<verb>create|alter|drop)\s+policy\s+(?:if\s+exists\s+)?"
        rf"(?P<name>{IDENT})\s+on\s+{TABLE}(?P<rest>[^;]*)",
    }.items()
}
RULE = r"\s*\(\s*\(?\s*(?P<open>true\s*\)?\s*\))?"
USING = re.compile(rf"\busing{RULE}", re.IGNORECASE)
WITH_CHECK = re.compile(rf"\bwith\s+check{RULE}", re.IGNORECASE)
RENAME = re.compile(rf"^\s*rename\s+to\s+(?P<new>{IDENT})", re.IGNORECASE)
RESTRICTIVE = re.compile(r"^\s*as\s+restrictive\b", re.IGNORECASE)
# Quoted names are matched first and kept; comments, strings and $$ bodies are blanked.
SQL_TEXT = re.compile(
    r'"[^"]*"|--[^\n]*|/\*.*?\*/|\'(?:\'\'|[^\'])*\'|(?P<tag>\$\w*\$).*?(?P=tag)',
    re.DOTALL,
)

Finding = dict[str, str | int]
Place = tuple[str, int]


def files(root: Path) -> list[Path]:
    found = []
    for folder, names, entries in os.walk(root):
        names[:] = sorted(n for n in names if n not in SKIP)
        paths = [Path(folder, entry) for entry in sorted(entries)]
        found += [path for path in paths if not path.is_symlink()]
    return found


def finding(check: str, place: Place, detail: str) -> Finding:
    return {"check": check, "file": place[0], "line": place[1], "detail": detail}


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def plain(name: str) -> str:
    return name[1:-1] if name.startswith('"') else name.lower()


def full_name(raw: str) -> str:
    parts = [plain(p) for p in re.findall(IDENT, raw)]
    return ".".join(parts if len(parts) == 2 else ["public", *parts])


def line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def blank(match: re.Match[str]) -> str:
    """Spaces instead of the text, with newlines kept so that line numbers stay right."""
    text = match.group()
    return text if text.startswith('"') else re.sub(r"[^\n]", " ", text)


@dataclass
class Table:
    place: Place
    locked: bool = False
    # Policy name -> where it was last changed, and which of its two rules are "true".
    policies: dict[str, tuple[Place, set[str]]] = field(default_factory=dict)


def apply_policy(table: Table, step: re.Match[str], place: Place) -> None:
    name, rest = plain(step["name"]), step["rest"]
    verb = step["verb"].lower()
    old = table.policies.pop(name, None)
    if verb == "drop" or (verb == "create" and RESTRICTIVE.match(rest)):
        return
    if verb == "alter":
        if old is None:  # restrictive, or created somewhere this scan cannot see
            return
        if renamed := RENAME.match(rest):
            table.policies[plain(renamed["new"])] = old
            return
    opened = set(old[1]) if old else set()
    for rule, pattern in (("using", USING), ("check", WITH_CHECK)):
        if found := pattern.search(rest):
            opened.discard(rule)
            if found["open"]:
                opened.add(rule)
    table.policies[name] = (place, opened)


def read_tables(root: Path, paths: list[Path]) -> dict[str, Table]:
    tables: dict[str, Table] = {}
    sql = [p for p in paths if p.suffix.lower() == ".sql"]
    # Test data and notes are not what the database runs, so migrations win when they exist.
    sql = [p for p in sql if "migrations" in p.relative_to(root).parts] or sql
    for path in sorted(sql):
        # Migrations run in name order, so the last statement decides the state.
        text = SQL_TEXT.sub(blank, read(path))
        steps = [
            (m.start(), kind, m)
            for kind, regex in STEPS.items()
            for m in regex.finditer(text)
        ]
        for offset, kind, step in sorted(steps, key=lambda s: s[0]):
            place = (path.relative_to(root).as_posix(), line_of(text, offset))
            name = full_name(step["table"])
            if kind == "create":
                tables.setdefault(name, Table(place))
            elif name not in tables:
                continue
            elif kind == "drop":
                del tables[name]
            elif kind == "rename":
                schema = name.split(".", 1)[0]
                tables[f"{schema}.{plain(step['new'])}"] = tables.pop(name)
            elif kind == "policy":
                apply_policy(tables[name], step, place)
            else:
                tables[name].locked = kind == "enable"
    return tables


def check_sql(root: Path, paths: list[Path]) -> list[Finding]:
    findings = []
    for name, table in read_tables(root, paths).items():
        if not table.locked:
            detail = f"table {name}: row level security is not on in the SQL files"
            if not name.startswith("public."):
                detail += "; confirm whether the API exposes this schema"
            findings.append(finding("no-row-level-security", table.place, detail))
        for place, opened in table.policies.values():
            if opened:
                detail = (
                    f"table {name}: a policy rule is always true; confirm this is meant"
                )
                findings.append(finding("open-policy", place, detail))
    return findings


def check_names(path: Path, name: str, env_file: bool) -> list[Finding]:
    text = read(path)
    if env_file:
        used = [(m.start("name"), m["name"]) for m in IN_ENV.finditer(text)]
    else:
        used = [(m.start(), m.group()) for m in IN_CODE.finditer(text)]
    findings = []
    for offset, variable in used:
        place = (name, line_of(text, offset))
        if SENSITIVE.search(variable):
            detail = f"{variable}: this name puts its value in the page anyone can open"
            findings.append(finding("secret-in-browser", place, detail))
        elif "API_KEY" in variable:
            detail = f"{variable}: anyone can read it; confirm it is meant to be public"
            findings.append(finding("api-key-in-browser", place, detail))
    return findings


def has_lockfile(folder: Path, root: Path) -> bool:
    """A lockfile beside the package, or at the top of a workspace that holds it."""
    if any((folder / name).is_file() for name in LOCKFILES):
        return True
    for parent in folder.parents:
        if not parent.is_relative_to(root):
            break
        manifest = parent / "package.json"
        workspace = (parent / "pnpm-workspace.yaml").is_file() or (
            manifest.is_file() and '"workspaces"' in read(manifest)
        )
        if workspace and any((parent / name).is_file() for name in LOCKFILES):
            return True
    return False


def check(root: Path) -> list[Finding]:
    findings, paths = [], []
    for path in files(root):
        name = path.relative_to(root).as_posix()
        suffix = path.suffix.lower()
        env_file = path.name == ".env" or path.name.startswith(".env.")
        sample = path.name.endswith((".example", ".sample", ".template"))
        if env_file and not sample:
            detail = "env file in the source; if it was shared, rotate its keys"
            findings.append(finding("env-file-in-source", (name, 1), detail))
        if path.name == "package.json" and not has_lockfile(path.parent, root):
            detail = "package versions are not pinned by a lockfile"
            findings.append(finding("no-lockfile", (name, 1), detail))
        if not (env_file or suffix in CODE or suffix == ".sql"):
            continue
        if path.stat().st_size > MAX_BYTES:
            detail = "file is too large for this scan; check it by hand"
            findings.append(finding("not-read", (name, 1), detail))
            continue
        paths.append(path)
        if suffix != ".sql":
            findings += check_names(path, name, env_file)
    findings += check_sql(root, paths)
    return sorted(
        findings,
        key=lambda f: (
            str(f["file"]),
            int(f["line"]),
            str(f["check"]),
            str(f["detail"]),
        ),
    )


def main(argv: list[str]) -> int:
    if len(argv) != 2 or not Path(argv[1]).is_dir():
        print("usage: quick_checks.py <app-folder>", file=sys.stderr)
        return 2
    print(json.dumps(check(Path(argv[1]).resolve()), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
