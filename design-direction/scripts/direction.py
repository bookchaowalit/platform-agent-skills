#!/usr/bin/env python3
"""Starting points for a design direction, and a check that a brief holds real alternatives.

  direction.py list [languages|domains|roles|patterns]
  direction.py suggest --domain erp --role warehouse [--role accountant] [--seed WORK]
  direction.py check brief.yaml

`check` exits 1 and names each problem. Domains, roles, languages and patterns outside the
lists are allowed: the lists are starting points.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml

REFERENCES = Path(__file__).resolve().parents[1] / "references"
AXES = ("language", "layout", "type", "colour", "imagery", "motion", "density")
STRUCTURE = ("layout", "imagery")  # the same in both means a recolour
MIN_DIFFERENT = 3
SCOPES = ("new", "redesign", "extend")
NEEDED = ("work", "domain", "job", "flow", "states", "chosen", "why")
NEEDED_LISTS = ("roles", "patterns")
KINDS = ("languages", "domains", "roles", "patterns")
QUESTIONS = (
    "What must the first screen answer for this person?",
    "What goes wrong, and for whom, if they misread it?",
    "How often do they come back, and on which device?",
    "Which actions repeat, and which cannot be undone?",
    "What do they use today, and what do they like about it?",
)


def load(name: str) -> dict[str, Any]:
    return yaml.safe_load((REFERENCES / name).read_text(encoding="utf-8"))


def norm(value: Any) -> str:
    """Letters, marks and digits: a full stop, a hyphen or a space is not a difference.

    Between two digits it is one: "1-2 cards" is not "12 cards".
    """
    text = re.sub(
        r"(?<=\d),(?=\d{3}(?!\d))",
        "",
        unicodedata.normalize("NFC", str(value or "").lower()),
    )  # 1,000 is 1000
    text = re.sub(r"(?<=\d)\W+(?=\d)", "|", text)
    # by category, since a word pattern would drop Thai vowel and tone marks
    return "".join(c for c in text if c == "|" or unicodedata.category(c)[0] in "LMN")


def same_page(url: Any) -> str:
    """The url without what cannot matter: scheme and host case, and a closing slash."""
    parts = urlsplit(str(url).strip())
    return parts._replace(
        netloc=parts.netloc.lower(), path=parts.path.rstrip("/")
    ).geturl()


def is_text(value: Any) -> bool:
    return isinstance(value, str) and bool(norm(value))


def differing(a: dict[str, Any], b: dict[str, Any]) -> list[str]:
    return [axis for axis in AXES if norm(a.get(axis)) != norm(b.get(axis))]


def too_close(diff: list[str]) -> bool:
    return len(diff) < MIN_DIFFERENT or not set(diff) & set(STRUCTURE)


def outsider(languages: dict[str, Any], usual: list[str], seed: str) -> str:
    """One language outside the usual set; the same work always gets the same one."""
    rest = sorted(set(languages) - set(usual))
    return rest[int(hashlib.sha256(seed.encode()).hexdigest(), 16) % len(rest)]


def _dicts(value: Any) -> list[dict[str, Any]]:
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def _check_directions(directions: list[dict[str, Any]], scope: str) -> list[str]:
    errors: list[str] = []
    least = 1 if scope == "extend" else 2
    if not least <= len(directions) <= 3:
        errors.append(f"needs {least} to 3 directions, has {len(directions)}")
    names = [norm(d.get("name")) for d in directions]
    if len(set(names)) != len(names):
        errors.append("two directions share a name")
    for d in directions:
        gaps = [k for k in ("name", "idea", "gives_up", *AXES) if not is_text(d.get(k))]
        if gaps:
            errors.append(f"direction {d.get('name')!r}: missing {', '.join(gaps)}")
    for i, a in enumerate(directions):
        for b in directions[i + 1 :]:
            diff = differing(a, b)
            if too_close(diff):
                errors.append(
                    f"{a.get('name')!r} and {b.get('name')!r} are one direction in two coats: "
                    f"they differ only in {', '.join(diff) or 'nothing'}"
                )
    return errors


def _check_references(references: list[dict[str, Any]]) -> list[str]:
    errors = []
    if len(references) < 3:
        errors.append(f"needs 3 references that were opened, has {len(references)}")
    errors += [
        f"reference {ref.get('name')!r}: write its principle and its fault"
        for ref in references
        if not (is_text(ref.get("principle")) and is_text(ref.get("fault")))
    ]
    names = [norm(ref.get("name")) for ref in references]
    if not all(names) or len(set(names)) != len(names):
        errors.append("each reference needs its own name")
    urls = [same_page(ref["url"]) for ref in references if ref.get("url")]
    if len(set(urls)) != len(urls):
        errors.append("two references share a url")
    return errors


def _check_choice(
    brief: dict[str, Any], directions: list[dict[str, Any]], scope: str
) -> list[str]:
    chosen = next(
        (d for d in directions if norm(d.get("name")) == norm(brief["chosen"])), None
    )
    if chosen is None:
        return [f"chosen {brief['chosen']!r} is not one of the directions"]
    raw = brief.get("rejected")
    rejected = (
        {norm(k) for k, v in raw.items() if is_text(v)}
        if isinstance(raw, dict)
        else set()
    )
    errors = [
        f"say why {d.get('name')!r} was not chosen"
        for d in directions
        if d is not chosen and norm(d.get("name")) not in rejected
    ]
    if norm(chosen.get("name")) in rejected:
        errors.append(f"{brief['chosen']!r} is both chosen and rejected")
    if scope != "extend":
        errors += [
            f"sibling {sibling.get('name')!r}: fill in all of {', '.join(AXES)} to compare it"
            for sibling in _dicts(brief.get("siblings"))
            if not all(is_text(sibling.get(axis)) for axis in AXES)
        ]
        errors += [
            f"the choice repeats the sibling {sibling.get('name')!r}"
            for sibling in _dicts(brief.get("siblings"))
            if too_close(differing(chosen, sibling))
        ]
    return errors


def check(brief: Any) -> list[str]:
    if not isinstance(brief, dict):
        return ["the brief is not a mapping"]
    errors = [f"missing: {key}" for key in NEEDED if not is_text(brief.get(key))]
    for key in NEEDED_LISTS:
        items = brief.get(key)
        if not (
            isinstance(items, list) and items and all(is_text(item) for item in items)
        ):
            errors.append(f"missing: {key} (a list of names)")
    screens = brief.get("first_screens")
    screens = screens if isinstance(screens, dict) else {}
    roles = brief.get("roles")
    errors += [
        f"first_screens: say what {role} sees and does first"
        for role in (roles if isinstance(roles, list) else [])
        if is_text(role) and not is_text(screens.get(role))
    ]
    scope = brief.get("scope", "new")
    if scope not in SCOPES:
        errors.append(f"scope must be one of {', '.join(SCOPES)}")
    for key in ("directions", "references", "siblings"):
        value = brief.get(key) or []
        if not isinstance(value, list) or len(_dicts(value)) != len(value):
            errors.append(f"{key}: every entry must be a mapping in a list")
    directions = _dicts(brief.get("directions"))
    errors += _check_directions(directions, scope)
    if scope == "extend":
        if not is_text(brief.get("stays")):
            errors.append("scope extend: say what stays (stays)")
    else:
        errors += _check_references(_dicts(brief.get("references")))
    if is_text(brief.get("chosen")):
        errors += _check_choice(brief, directions, scope)
    return errors


def suggest(domain: str, roles: list[str], seed: str) -> str:
    contexts = load("contexts.yaml")
    languages = load("visual-languages.yaml")
    patterns = load("patterns.yaml")
    out: list[str] = []
    context = contexts["domains"].get(domain)
    usual: list[str] = []
    if context:
        usual = context["languages"]
        out += [
            f"Domain {domain}",
            f"  first screen answers: {context['first']}",
            f"  protect: {context['protect']}",
            f"  avoid: {context['avoid']}",
            "Patterns that often fit",
        ]
        for name in context["patterns"]:
            p = patterns[name]
            out.append(
                f"  {name}: {p['job']} | not when {p['not_when']} | watch {p['watch']}"
            )
    else:
        out.append(
            f"Domain {domain!r} is not in the list. Answer these for the real user:"
        )
        out += [f"  - {q}" for q in QUESTIONS]
        out.append(f"  Read the nearest of: {', '.join(contexts['domains'])}")
    for name in roles:
        role = contexts["roles"].get(name)
        if role:
            out.append(
                f"Role {name}: sees {role['sees']} | density {role['density']} | {role['device']}"
            )
        else:
            out.append(
                f"Role {name!r} is not in the list: watch one real person do the job first."
            )
    if len(roles) > 1:
        out.append("  Give each role its own first screen; share data and components.")
    extra = outsider(languages, usual, f"{domain}|{seed}")
    out.append(
        "Languages that often fit"
        if usual
        else "One language to test your habit against"
    )
    for name in [*usual, extra]:
        entry = languages[name]
        mark = " (from outside the usual set)" if usual and name == extra else ""
        out.append(
            f"  {name}{mark}: {entry['feeling']} | breaks when {entry['breaks_when']}"
        )
    out.append("Now write two or three directions; form: references/brief-example.yaml")
    return "\n".join(out)


def show(kinds: tuple[str, ...]) -> None:
    contexts = load("contexts.yaml")
    tables = {
        "languages": (load("visual-languages.yaml"), "feeling"),
        "domains": (contexts["domains"], "first"),
        "roles": (contexts["roles"], "sees"),
        "patterns": (load("patterns.yaml"), "job"),
    }
    for kind in kinds:
        table, field = tables[kind]
        print(f"{kind} ({len(table)})")
        for name, entry in table.items():
            print(f"  {name}: {entry[field]}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list").add_argument("kind", nargs="?", choices=KINDS)
    adviser = sub.add_parser("suggest")
    adviser.add_argument("--domain", required=True)
    adviser.add_argument("--role", action="append", default=[])
    adviser.add_argument(
        "--seed", default="", help="name of the work; changes the outside language"
    )
    sub.add_parser("check").add_argument("brief", type=Path)
    args = parser.parse_args(argv)

    if args.command == "suggest":
        print(suggest(args.domain, args.role, args.seed))
        return 0
    if args.command == "list":
        show((args.kind,) if args.kind else KINDS)
        return 0
    try:
        brief = yaml.safe_load(args.brief.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        print(f"error: cannot read the brief: {exc}", file=sys.stderr)
        return 1
    problems = check(brief)
    for problem in problems:
        print(f"error: {problem}", file=sys.stderr)
    print(f"design brief: {'FAIL' if problems else 'ok'} ({len(problems)} problem(s))")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
