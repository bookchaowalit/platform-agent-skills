#!/usr/bin/env python3
"""Polish Thai text with Gemini (through Antigravity's `agy`), then check that no fact was lost.

Gemini writes natural Thai better than most models, so this is the second pass after
`check_writing.py`: it rewrites stiff or translated-sounding Thai with the rules in
`references/thai.md`, keeps meaning, numbers, names, links, code and Markdown, and adds no facts.

Google may keep and train on what goes through agy. Use it only for text that may be public
or is the owner's own (posts, captions, the owner's documents), never client data, company
(NexaTech) material, keys or personal records. `--public` states that the text may go out.

    python3 plain-writing/scripts/thai_polish.py draft.md --public            # writes draft.polished.md
    python3 plain-writing/scripts/thai_polish.py post.txt --public --type post --out post.th.txt

Exit 0: written, every number and link kept. 1: written, but a number or link went missing
(read the list and fix by hand). 2: usage error or refused. 3: agy missing or failed.
Model: THAI_POLISH_MODEL (default gemini-4-neon-high). agy runs read-only (`--mode plan`).
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_writing  # noqa: E402

DEFAULT_MODEL = "gemini-4-neon-high"
RULES = HERE.parent / "references" / "thai.md"
TYPES = ("report", "proposal", "memo", "email", "status", "post", "generic")

NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
URL = re.compile(r"https?://[^\s)>\]]+")
FENCE = re.compile(r"^```[a-zA-Z]*\n(.*)\n```\s*$", re.DOTALL)


def build_prompt(text: str, doc_type: str, rules: str) -> str:
    return (
        "You are a Thai editor. Rewrite the Thai text below so it reads as written by a careful Thai "
        "person for this reader, not translated from English and not written by an AI.\n\n"
        f"Document type: {doc_type}.\n\n"
        "Hard rules:\n"
        "- Keep the meaning. Add no fact, number, name, promise or claim that is not in the text.\n"
        "- Keep every number, date, amount, name, product name, URL, file path, command and code block "
        "exactly as written.\n"
        "- Keep the Markdown structure: headings, lists, tables, links and their order.\n"
        "- Keep English text that is already English (terms, quotes, product names).\n"
        "- Keep one politeness particle for the whole text, the one the text already uses.\n"
        "- Shorter is better when nothing is lost.\n"
        "- Answer with the rewritten text only: no preface, no notes, no code fence around it.\n\n"
        "House style for Thai (follow it):\n\n"
        f"<rules>\n{rules.strip()}\n</rules>\n\n"
        f"<text>\n{text.strip()}\n</text>\n"
    )


def clean_output(out: str) -> str:
    out = out.strip()
    m = FENCE.match(out)
    return (m.group(1) if m else out).strip() + "\n"


def lost_facts(before: str, after: str) -> list[str]:
    """Numbers and links in the original that the rewrite no longer has (thousands commas ignored)."""
    norm = lambda s: s.replace(",", "")  # noqa: E731
    after_numbers = {norm(n) for n in NUMBER.findall(after)}
    after_urls = set(URL.findall(after))
    lost = [u for u in dict.fromkeys(URL.findall(before)) if u not in after_urls]
    text_wo_urls = URL.sub(" ", before)
    lost += [
        n
        for n in dict.fromkeys(NUMBER.findall(text_wo_urls))
        if norm(n) not in after_numbers
    ]
    return lost


def run_agy(prompt: str, model: str, timeout: int) -> str:
    agy = shutil.which("agy")
    if not agy:
        raise FileNotFoundError(
            "agy is not on PATH: run this on the Mac, where Antigravity is logged in"
        )
    r = subprocess.run(
        [
            agy,
            "--mode",
            "plan",
            "--model",
            model,
            "--output-format",
            "text",
            "-p",
            prompt,
        ],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
        encoding="utf-8",
    )
    if r.returncode != 0 or not r.stdout.strip():
        raise RuntimeError(
            f"agy exited {r.returncode}: {(r.stderr or r.stdout).strip()[-400:]}"
        )
    return r.stdout


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("source", type=Path, help="Markdown or text file in Thai")
    ap.add_argument(
        "--public",
        action="store_true",
        help="the text may go to Google (no client, company or private data)",
    )
    ap.add_argument("--type", choices=TYPES, default="generic")
    ap.add_argument(
        "--out", type=Path, help="default: <name>.polished<suffix> beside the source"
    )
    ap.add_argument("--timeout", type=int, default=600)
    a = ap.parse_args(argv)
    if not a.public:
        print(
            "ไม่ส่ง: ข้อความจะไปที่ Google (agy) ใส่ --public เมื่อข้อความเผยแพร่ได้ "
            "และไม่มีข้อมูลลูกค้า ข้อมูลบริษัท หรือข้อมูลส่วนตัว",
            file=sys.stderr,
        )
        return 2
    try:
        text = a.source.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        print(f"อ่านไฟล์ไม่ได้: {exc}", file=sys.stderr)
        return 2
    if not text.strip():
        print("ไฟล์ว่าง", file=sys.stderr)
        return 2
    rules = RULES.read_text(encoding="utf-8") if RULES.is_file() else ""
    model = os.environ.get("THAI_POLISH_MODEL", "").strip() or DEFAULT_MODEL
    try:
        polished = clean_output(
            run_agy(build_prompt(text, a.type, rules), model, a.timeout)
        )
    except (FileNotFoundError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(str(exc), file=sys.stderr)
        return 3
    out = a.out or a.source.with_name(
        f"{a.source.stem}.polished{a.source.suffix or '.md'}"
    )
    out.write_text(polished, encoding="utf-8")
    before = check_writing.check_text(text, a.type, str(a.source))
    after = check_writing.check_text(polished, a.type, str(out))
    print(f"เขียน {out}")
    print(f"คะแนน check_writing: {before.score} -> {after.score} ({after.verdict})")
    lost = lost_facts(text, polished)
    if lost:
        print("ตัวเลขหรือลิงก์ที่หายไป (แก้เองก่อนใช้): " + ", ".join(lost[:20]))
        return 1
    print("ตัวเลขและลิงก์ครบ อ่านทวนก่อนใช้: Gemini อาจเปลี่ยนน้ำเสียง")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
