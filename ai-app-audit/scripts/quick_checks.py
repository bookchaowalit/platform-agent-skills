#!/usr/bin/env python3
"""Read-only first look at the source of an AI-built app. Prints JSON.

It covers faults that secret and package scanners do not report: tables without row level security,
policies open to everyone, keys named so that the build puts them in the browser, env files in the
source, and a missing lockfile. It never runs the app. It prints names and places, not values; keep the
output as private as the source all the same, since odd text can look like a name.

A clean result is not proof of safety: rules set in a dashboard, and SQL inside functions, DO blocks or
strings, are not seen. A workspace lockfile is taken to cover every package under it.
The order of statements is followed simply: read chains of renames and "if exists", and
comments inside comments, by hand.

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
PUBLIC_NAME = r"(?:NEXT_PUBLIC|NUXT_PUBLIC|EXPO_PUBLIC|REACT_APP|VITE|PUBLIC)_\w+"
# Read as env.NAME, env["NAME"], or { NAME } from env. Other text could be a value: leave it alone.
IN_CODE = re.compile(
    rf"(?:\benv\s*(?:\?\.|\.|\[\s*[\"'])|[{{,]\s*)(?P<name>{PUBLIC_NAME})(?=\W)"
)
# In an env file only the name before "=" is read, so a value can never be printed.
IN_ENV = re.compile(
    rf"^[ \t]*(?:export[ \t]+)?(?P<name>{PUBLIC_NAME})[ \t]*=", re.MULTILINE
)
SENSITIVE = re.compile(r"SERVICE_ROLE|SECRET|PRIVATE_KEY|PASSWORD")
IDENT = r'(?:"[^"]+"|\w+)'
NAME = rf"{IDENT}(?:\s*\.\s*{IDENT})?"
TABLE = rf"(?P<table>{NAME})"
ALTER = rf"\balter\s+table\s+(?:if\s+exists\s+)?(?:only\s+)?{TABLE}\s+"
STEPS = {
    kind: re.compile(pattern, re.IGNORECASE)
    for kind, pattern in {
        "create": rf"\bcreate\s+(?:unlogged\s+)?table\s+(?:if\s+not\s+exists\s+)?{TABLE}",
        "drop": rf"\bdrop\s+table\s+(?:if\s+exists\s+)?{TABLE}(?P<more>(?:\s*,\s*{NAME})*)",
        "rename": rf"{ALTER}rename\s+to\s+(?P<new>{IDENT})",
        "enable": rf"{ALTER}(?:[^;]*?,\s*)?enable\s+row\s+level\s+security",
        "disable": rf"{ALTER}(?:[^;]*?,\s*)?disable\s+row\s+level\s+security",
        "policy": rf"\b(?P<verb>create|alter|drop)\s+policy\s+(?:if\s+exists\s+)?"
        rf"(?P<name>{IDENT})\s+on\s+{TABLE}(?P<rest>[^;]*)",
    }.items()
}
# At the start of a statement only: inside a function definition it changes nothing here.
SEARCH_PATH = re.compile(
    r"(?:\A|;)\s*set\s+(?:session\s+|local\s+)?search_path\b(?!\s*(?:=|to)\s*public\s*;)",
    re.IGNORECASE,
)
RULE = r"\s*\(\s*\(?\s*(?P<open>true\s*\)?\s*\))?"
USING = re.compile(rf"\busing{RULE}", re.IGNORECASE)
WITH_CHECK = re.compile(rf"\bwith\s+check{RULE}", re.IGNORECASE)
IF_EXISTS = re.compile(r"\bif\s+exists\b", re.IGNORECASE)
RENAME = re.compile(rf"^\s*rename\s+to\s+(?P<new>{IDENT})", re.IGNORECASE)
RESTRICTIVE = re.compile(r"^\s*as\s+restrictive\b", re.IGNORECASE)
# Quoted names are matched first and kept; comments, strings and $$ bodies are blanked.
SQL_TEXT = re.compile(
    r'"[^"]*"|--[^\n]*|/\*.*?\*/|\'(?:\'\'|[^\'])*\'|(?P<tag>\$\w*\$).*?(?P=tag)',
    re.DOTALL,
)

Finding = dict[str, str | int]
Place = tuple[str, int]


def files(root: Path, unlisted: list[OSError]) -> list[Path]:
    found = []
    for folder, names, entries in os.walk(root, onerror=unlisted.append):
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
    created: bool = False  # False: made by the host, or outside this group of files
    locked: bool | None = None  # None: the files do not say
    doubtful: bool = False  # Known only from "alter table if exists"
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


def sql_groups(root: Path, paths: list[Path]) -> list[list[Path]]:
    """One group per migrations folder, and one for the rest: a file outside a project's
    migrations (test data, a second project, a schema export) must not change its result."""
    groups: dict[str, list[Path]] = {}
    for path in sorted(p for p in paths if p.suffix.lower() == ".sql"):
        folder, found, _ = path.relative_to(root).as_posix().rpartition("migrations/")
        groups.setdefault(folder + found, []).append(path)
    return list(groups.values())


def read_tables(root: Path, sql: list[Path]) -> dict[str, Table]:
    tables: dict[str, Table] = {}
    for path in sql:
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
                if name in tables and tables[name].doubtful:
                    del tables[name]  # the table was not there, so nothing was changed
                tables.setdefault(name, Table(place)).created = True
            elif kind == "drop":
                for dropped in [name, *map(full_name, re.findall(NAME, step["more"]))]:
                    tables.pop(dropped, None)
            elif kind == "rename":
                if name in tables and not tables[name].doubtful:
                    schema = name.split(".", 1)[0]
                    tables[f"{schema}.{plain(step['new'])}"] = tables.pop(name)
            elif kind == "policy":
                table = tables.setdefault(name, Table(place))
                if step["verb"].lower() != "drop":
                    table.doubtful = False
                apply_policy(table, step, place)
            else:
                table = tables.setdefault(name, Table(place, doubtful=True))
                if not IF_EXISTS.search(step.group()):
                    table.doubtful = False
                table.locked = kind == "enable"
    return tables


def check_sql(root: Path, paths: list[Path]) -> list[Finding]:
    findings = []
    for path in paths:
        if path.suffix.lower() == ".sql":
            text = SQL_TEXT.sub(blank, read(path))
            for match in SEARCH_PATH.finditer(text):
                place = (path.relative_to(root).as_posix(), line_of(text, match.end()))
                detail = "search_path changes here; read the tables after it by hand"
                findings.append(finding("not-read", place, detail))
    groups = [read_tables(root, sql) for sql in sql_groups(root, paths)]
    for name, table in [item for tables in groups for item in tables.items()]:
        if table.locked is False or (table.created and not table.locked):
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
    findings = []
    for match in (IN_ENV if env_file else IN_CODE).finditer(text):
        variable = match["name"]
        place = (name, line_of(text, match.start("name")))
        if SENSITIVE.search(variable):
            detail = f"{variable}: this name puts its value in the page anyone can open"
            findings.append(finding("secret-in-browser", place, detail))
        elif "API_KEY" in variable:
            detail = f"{variable}: anyone can read it; confirm it is meant to be public"
            findings.append(finding("api-key-in-browser", place, detail))
    return findings


def declares_workspaces(manifest: Path) -> bool:
    """Only the top-level field counts: a script or package may have the same name."""
    if not manifest.is_file():
        return False
    try:
        # Only the keys matter, and int() refuses very long numbers.
        data = json.loads(read(manifest).removeprefix("\ufeff"), parse_int=str)
    except json.JSONDecodeError:
        return False
    return isinstance(data, dict) and "workspaces" in data


def has_lockfile(folder: Path, root: Path) -> bool:
    """A lockfile beside the package, or at the top of a workspace that holds it."""
    if any((folder / name).is_file() for name in LOCKFILES):
        return True
    for parent in folder.parents:
        if not parent.is_relative_to(root):
            break
        workspace = (parent / "pnpm-workspace.yaml").is_file() or declares_workspaces(
            parent / "package.json"
        )
        if workspace and any((parent / name).is_file() for name in LOCKFILES):
            return True
    return False


def check(root: Path) -> list[Finding]:
    findings, paths = [], []
    unlisted: list[OSError] = []
    found = files(root, unlisted)
    for error in unlisted:
        name = Path(error.filename).relative_to(root).as_posix()
        detail = "folder cannot be listed, so nothing in it was checked"
        findings.append(finding("not-read", (name, 1), detail))
    for path in found:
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
