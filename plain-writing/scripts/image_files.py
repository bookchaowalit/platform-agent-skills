"""Sizes of PNG, JPEG and SVG files, read without an image library."""

from __future__ import annotations

import re
import struct
from pathlib import Path
from xml.etree import ElementTree


def image_size(data: bytes) -> tuple[int, int] | None:
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        width, height = struct.unpack(">II", data[16:24])
        return int(width), int(height)
    if data[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            length = struct.unpack(">H", data[i + 2 : i + 4])[0]
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                height, width = struct.unpack(">HH", data[i + 5 : i + 9])
                return int(width), int(height)
            i += 2 + length
    return None


SVG_NUMBER = r"-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"


def logo_ratio(path: Path) -> float | None:
    """Width divided by height."""
    if path.suffix.lower() != ".svg":
        size = image_size(path.read_bytes())
        return size[0] / size[1] if size and all(size) else None
    try:
        root = ElementTree.fromstring(path.read_bytes())
    except ElementTree.ParseError:
        return None
    box = re.findall(SVG_NUMBER, root.get("viewBox", ""))
    if len(box) != 4:
        box = ["0", "0"] + [
            m.group() if (m := re.match(SVG_NUMBER, root.get(side, ""))) else "0"
            for side in ("width", "height")
        ]
    width, height = float(box[2]), float(box[3])
    return width / height if width > 0 and height > 0 else None
