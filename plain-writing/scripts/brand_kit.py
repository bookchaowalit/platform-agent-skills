#!/usr/bin/env python3
"""Brand kits: the colour, fonts and logo a document takes from its `brand`.

A kit is a folder with a kit.json. Kits never live in this repository: they hold
client marks and names that must not be linked in public. They are read from
PLAIN_WRITING_BRANDS (a list of folders, like PATH), else ~/.config/plain-writing/brands
and ~/.config/plain-writing/brands-shared.

    python3 brand_kit.py            # list the kits on this machine
    python3 brand_kit.py check      # check every kit; exit 1 when one is broken

kit.json:

    {
      "name": "Example Shop",
      "aliases": ["ร้านตัวอย่าง"],
      "color": "#1d3f91",
      "accent": "#ffc629",
      "logo": "logo.svg",
      "logo_docx": "logo.png",
      "footer": "Example Shop · example.com",
      "body": ["Noto Sans Thai"],
      "heading": ["Noto Sans Thai"],
      "font_files": [
        {"family": "Noto Sans Thai", "file": "../_fonts/NotoSansThai-Regular.woff2", "weight": "400"},
        {"family": "Noto Sans Thai", "file": "../_fonts/NotoSansThai-Bold.woff2", "weight": "700"}
      ]
    }

`color` carries text, so it must be readable on white. `accent` is optional and only
decorates (the cover band and the title line), so it may be any colour. A font split
over several files (Latin, Thai) uses one family with a `range` in each entry.
Give one file per weight: the browser draws a variable font into the PDF as shapes
instead of embedding it, and the layout check then refuses the file.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from image_files import logo_ratio

ENV = "PLAIN_WRITING_BRANDS"
# The first is for kits kept on this machine, the second for a copy synced from a repository.
DEFAULT_DIRS = [
    Path.home() / ".config" / "plain-writing" / name
    for name in ("brands", "brands-shared")
]
KEYS = {
    "name",
    "aliases",
    "color",
    "accent",
    "logo",
    "logo_docx",
    "footer",
    "body",
    "heading",
    "font_files",
    "source",
}
FONT_KEYS = {"family", "file", "weight", "style", "range"}
FONT_TYPES = {
    ".ttf": "truetype",
    ".otf": "opentype",
    ".woff": "woff",
    ".woff2": "woff2",
}
LOGO_TYPES = (".png", ".jpg", ".jpeg", ".svg")
MIN_CONTRAST = 4.5  # WCAG AA: the colour is used for text and under white text
FAMILY = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _-]*")
WEIGHT = re.compile(r"[1-9]00")
COLOR = re.compile(r"#[0-9a-f]{6}")
_CODES = r"U\+[0-9A-Fa-f]{1,6}(-[0-9A-Fa-f]{1,6})?"
RANGE = re.compile(rf"{_CODES}(, ?{_CODES})*")


@dataclass
class Font:
    family: str
    file: Path
    weight: str
    style: str
    range: str = ""


@dataclass
class Kit:
    id: str
    name: str
    color: str
    accent: str
    footer: str
    aliases: list[str] = field(default_factory=list)
    logo: Path | None = None
    logo_docx: Path | None = None
    body: list[str] = field(default_factory=list)
    heading: list[str] = field(default_factory=list)
    fonts: list[Font] = field(default_factory=list)

    def names(self) -> set[str]:
        return {n.strip().casefold() for n in (self.id, self.name, *self.aliases)}

    def font_css(self) -> str:
        """@font-face rules, so the page looks the same on every machine."""
        return "".join(
            f"@font-face{{font-family:'{f.family}';src:url('{f.file.as_uri()}') "
            f"format('{FONT_TYPES[f.file.suffix.lower()]}');"
            f"font-weight:{f.weight};font-style:{f.style}"
            + (f";unicode-range:{f.range}" if f.range else "")
            + "}\n"
            for f in self.fonts
        )


def contrast_on_white(color: str) -> float:
    def linear(value: int) -> float:
        c = value / 255
        return c / 12.92 if c <= 0.04045 else float(((c + 0.055) / 1.055) ** 2.4)

    red, green, blue = (linear(int(color[i : i + 2], 16)) for i in (1, 3, 5))
    return 1.05 / (0.2126 * red + 0.7152 * green + 0.0722 * blue + 0.05)


def roots() -> list[Path]:
    value = os.environ.get(ENV, "")
    if value:
        return [Path(p).expanduser() for p in value.split(os.pathsep) if p]
    return list(DEFAULT_DIRS)


def kit_folders() -> list[Path]:
    """Every folder with a kit.json; the first of two with the same id wins."""
    found: dict[str, Path] = {}
    for root in roots():
        if root.is_dir():
            for path in sorted(root.glob("*/kit.json")):
                found.setdefault(path.parent.name, path.parent)
    return list(found.values())


def _text(data: dict[str, object], key: str) -> str:
    value = data.get(key, "")
    if not isinstance(value, str):
        raise ValueError(f"{key} must be text")
    return value.strip()


def _names(data: dict[str, object], key: str) -> list[str]:
    value = data.get(key, [])
    if not isinstance(value, list) or not all(
        isinstance(v, str) and v.strip() for v in value
    ):
        raise ValueError(f"{key} must be a list of names")
    return [str(v).strip() for v in value]


def _whole(path: Path) -> bool:
    """The file is what its name says and is not cut short (or a Git LFS pointer)."""
    data, kind = path.read_bytes(), path.suffix.lower()
    if kind in (".woff", ".woff2"):
        magic = b"wOFF" if kind == ".woff" else b"wOF2"
        return data[:4] == magic and int.from_bytes(data[8:12], "big") == len(data)
    if kind in (".ttf", ".otf"):
        tables = int.from_bytes(data[4:6], "big")
        # each 16-byte record ends with where its table starts and how long it is
        records = [data[12 + 16 * i : 28 + 16 * i] for i in range(tables)]
        return (
            data[:4] in (b"\x00\x01\x00\x00", b"true", b"OTTO")
            and tables > 0
            and all(
                len(r) == 16
                and int.from_bytes(r[8:12], "big") + int.from_bytes(r[12:], "big")
                <= len(data)
                for r in records
            )
        )
    if kind == ".png":
        return b"IEND" in data[-64:]
    if kind in (".jpg", ".jpeg"):
        return b"\xff\xd9" in data[-64:]
    return True


def _file(folder: Path, value: str, types: tuple[str, ...], key: str) -> Path:
    """A file of the kit; it may sit beside the kit folder (shared fonts), not further out."""
    path = (folder / value).resolve()
    if not path.is_relative_to(folder.resolve().parent):
        raise ValueError(f"{key} is outside the brands folder: {value}")
    if path.suffix.lower() not in types:
        raise ValueError(f"{key} must be one of {', '.join(types)}, got {value!r}")
    if not path.is_file():
        raise ValueError(f"{key} not found: {path}")
    if not _whole(path):
        raise ValueError(f"{key} is damaged: {value}")
    if types != tuple(FONT_TYPES) and logo_ratio(path) is None:
        raise ValueError(f"cannot read the size of {key}: {value}")
    return path


def _families(data: dict[str, object], key: str) -> list[str]:
    families = _names(data, key)
    for family in families:
        if not FAMILY.fullmatch(family):
            raise ValueError(f"{key} has a font name that cannot be used: {family!r}")
    return families


def _fonts(folder: Path, data: dict[str, object]) -> list[Font]:
    entries = data.get("font_files", [])
    if not isinstance(entries, list):
        raise ValueError("font_files must be a list")
    fonts = []
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) - FONT_KEYS:
            raise ValueError(f"font_files takes only {', '.join(sorted(FONT_KEYS))}")
        family = _text(entry, "family")
        weight = _text(entry, "weight") or "400"
        style = _text(entry, "style") or "normal"
        if not FAMILY.fullmatch(family):
            raise ValueError(f"font family cannot be used: {family!r}")
        if not WEIGHT.fullmatch(weight) or style not in ("normal", "italic"):
            raise ValueError(
                f"wrong weight or style for font {family}: one file per weight, like 400"
            )
        codes = _text(entry, "range")
        if codes and not RANGE.fullmatch(codes):
            raise ValueError(f"wrong range for font {family}: {codes!r}")
        file = _file(folder, _text(entry, "file"), tuple(FONT_TYPES), "font file")
        fonts.append(Font(family, file, weight, style, codes))
    return fonts


def load(folder: Path) -> Kit:
    """Read one kit; a broken kit stops the export, so no file goes out half branded."""
    try:
        data = json.loads((folder / "kit.json").read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("kit.json must hold an object")
        if unknown := set(data) - KEYS:
            raise ValueError(f"unknown key: {', '.join(sorted(unknown))}")
        name, color = _text(data, "name"), _text(data, "color").lower()
        if not name:
            raise ValueError("name is missing")
        accent = _text(data, "accent").lower() or color
        for key, value in (("color", color), ("accent", accent)):
            if not COLOR.fullmatch(value):
                raise ValueError(f"{key} must look like #1f4e79, got {value!r}")
        if (ratio := contrast_on_white(color)) < MIN_CONTRAST:
            raise ValueError(
                f"color {color} is too light to read on white ({ratio:.1f}, needs "
                f"{MIN_CONTRAST}); use the brand's darker colour"
            )
        logo, logo_docx = _text(data, "logo"), _text(data, "logo_docx")
        if logo_docx and not logo:
            raise ValueError("logo_docx needs a logo beside it")
        body = _families(data, "body")
        fonts = _fonts(folder, data)
        heading = _families(data, "heading") or body
        carried = {f.family for f in fonts}
        for family in [*body, *heading]:
            if family not in carried:
                raise ValueError(f"font {family} has no file in font_files")
        return Kit(
            id=folder.name,
            name=name,
            color=color,
            accent=accent,
            footer=_text(data, "footer") or name,
            aliases=_names(data, "aliases"),
            logo=_file(folder, logo, LOGO_TYPES, "logo") if logo else None,
            logo_docx=_file(folder, logo_docx, LOGO_TYPES[:3], "logo_docx")
            if logo_docx
            else None,
            body=body,
            heading=heading,
            fonts=fonts,
        )
    except (OSError, ValueError) as exc:
        raise ValueError(f"brand kit {folder.name}: {exc}") from exc


def _names_on_file(folder: Path) -> set[str] | None:
    """The names a kit answers to; None when its kit.json cannot be read."""
    names = {folder.name.casefold()}
    try:
        data = json.loads((folder / "kit.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    aliases = data.get("aliases")
    for value in [data.get("name"), *(aliases if isinstance(aliases, list) else [])]:
        if isinstance(value, str):
            names.add(value.strip().casefold())
    return names


def find(brand: str) -> Kit | None:
    """The kit whose id, name or alias is `brand`; None when it is only a brand line."""
    wanted = brand.strip().casefold()
    if not wanted:
        return None
    matches, unread = [], []
    for folder in kit_folders():
        names = _names_on_file(folder)
        if names is None:
            unread.append(folder)
        if wanted in (names or {folder.name.casefold()}):
            matches.append(folder)
    if len(matches) > 1:
        ids = ", ".join(f.name for f in matches)
        raise ValueError(f"brand {brand!r} matches more than one kit: {ids}")
    if matches:
        return load(matches[0])
    for folder in unread:  # this could be the brand that was asked for
        print(
            f"คำเตือน: อ่านชุดแบรนด์ {folder.name} ไม่ได้ และไม่พบชุดของ {brand!r} "
            "เอกสารนี้จึงใช้หน้าตาปกติ",
            file=sys.stderr,
        )
    return None


def check() -> tuple[list[Kit], list[str]]:
    kits: list[Kit] = []
    problems: list[str] = []
    seen: dict[str, str] = {}
    for folder in kit_folders():
        try:
            kit = load(folder)
        except ValueError as exc:
            problems.append(str(exc))
            continue
        for name in kit.names():
            if name in seen:
                problems.append(f"{kit.id} and {seen[name]} share the name {name!r}")
            seen[name] = kit.id
        kits.append(kit)
    return kits, problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="List or check the brand kits.")
    parser.add_argument("command", nargs="?", choices=("list", "check"), default="list")
    args = parser.parse_args(argv)
    kits, problems = check()
    for kit in kits:
        logo = kit.logo.name if kit.logo else "ไม่มีโลโก้"
        fonts = ", ".join(dict.fromkeys([*kit.heading, *kit.body])) or "Sarabun"
        print(f"{kit.id:<18} {kit.name} | {kit.color} | {fonts} | {logo}")
    for problem in problems:
        print(f"ต้องแก้: {problem}", file=sys.stderr)
    if not kits and not problems:
        print(f"ยังไม่มีชุดแบรนด์ใน {os.pathsep.join(map(str, roots()))}")
    return 1 if problems and args.command == "check" else 0


if __name__ == "__main__":
    sys.exit(main())
