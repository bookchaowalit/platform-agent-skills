"""Tests for brand kits: finding, checking and applying them (made-up brands only)."""

from __future__ import annotations

import io
import json
import os
import struct
import sys
import tempfile
import unittest
import zipfile
import zlib
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plain-writing" / "scripts"))

import argparse

import brand_kit
import export_doc

SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 30 30"><rect width="30" height="30"/></svg>'
DOC = "---\ntitle: Quarter plan\nbrand: {brand}\n{extra}---\n\n## Result\n\nWe sold 12 tables in May.\n"


def png() -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        crc = struct.pack(">I", zlib.crc32(kind + data))
        return struct.pack(">I", len(data)) + kind + data + crc

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(b"\x00\x20\x60\x90"))
        + chunk(b"IEND", b"")
    )


TTF = (
    b"\x00\x01\x00\x00\x00\x01"
    + bytes(6)
    + b"glyf"
    + struct.pack(">III", 0, 28, 4)
    + b"font"
)
WOFF2 = b"wOF2" + b"\x00\x01\x00\x00" + (12).to_bytes(4, "big")


class BrandKitTest(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "brands"
        self.root.mkdir()
        self.work = Path(temp.name) / "work"
        self.work.mkdir()
        env = mock.patch.dict(os.environ, {brand_kit.ENV: str(self.root)})
        env.start()
        self.addCleanup(env.stop)
        fonts = self.root / "_fonts"
        fonts.mkdir()
        (fonts / "Head.woff2").write_bytes(WOFF2)
        (fonts / "Body.ttf").write_bytes(TTF)
        self.kit()

    def kit(self, folder: str = "example-shop", **changes: object) -> Path:
        path = self.root / folder
        path.mkdir(exist_ok=True)
        (path / "logo.svg").write_text(SVG, encoding="utf-8")
        (path / "logo.png").write_bytes(png())
        data: dict[str, object] = {
            "name": "Example Shop",
            "aliases": ["ร้านตัวอย่าง"],
            "color": "#1D3F91",
            "accent": "#FFC629",
            "logo": "logo.svg",
            "logo_docx": "logo.png",
            "footer": "Example Shop · example.com",
            "body": ["Body Latin", "Body Thai"],
            "heading": ["Head Latin", "Body Thai"],
            "font_files": [
                {"family": "Body Latin", "file": "../_fonts/Body.ttf"},
                {
                    "family": "Body Thai",
                    "file": "../_fonts/Body.ttf",
                    "weight": "700",
                    "range": "U+0E01-0E5B, U+25CC",
                },
                {"family": "Head Latin", "file": "../_fonts/Head.woff2"},
            ],
        }
        data.update(changes)
        kept = {k: v for k, v in data.items() if v is not None}
        (path / "kit.json").write_text(json.dumps(kept), encoding="utf-8")
        return path

    def options(self, extra: str = "", brand: str = "example-shop", **args: object):
        source = self.work / "doc.md"
        text = DOC.format(brand=brand, extra=extra)
        source.write_text(text, encoding="utf-8")
        values: dict[str, object] = dict.fromkeys(
            ("doc_type", "color", "brand", "footer", "font_dir", "logo")
        )
        values.update(args)
        doc = export_doc.parse_document(text)
        return doc, export_doc.build_options(doc, argparse.Namespace(**values), source)

    def test_found_by_id_name_and_alias(self) -> None:
        for name in ("example-shop", "EXAMPLE SHOP", "ร้านตัวอย่าง"):
            kit = brand_kit.find(name)
            assert kit is not None
            self.assertEqual(kit.id, "example-shop")
        self.assertIsNone(brand_kit.find("Somebody Else"))
        self.assertIsNone(brand_kit.find(""))

    def test_document_takes_the_kit(self) -> None:
        doc, opts = self.options()
        self.assertEqual(opts.brand, "Example Shop")
        self.assertEqual(opts.color, "#1d3f91")
        self.assertEqual(opts.footer, "Example Shop · example.com")
        page = export_doc.render_html(export_doc.prepare(doc, opts))
        self.assertIn("@font-face{font-family:'Head Latin';src:url('file://", page)
        self.assertIn("body{font-family:'Body Latin','Body Thai','Sarabun'", page)
        self.assertIn("h4{font-family:'Head Latin','Body Thai','Sarabun'", page)
        self.assertIn("logo.svg", page)
        self.assertIn("unicode-range:U+0E01-0E5B, U+25CC}", page)
        self.assertIn("--brand:#1d3f91;--accent:#ffc629;", page)

    def test_document_settings_win_over_the_kit(self) -> None:
        (self.work / "own.svg").write_text(SVG, encoding="utf-8")
        _, opts = self.options("color: '#7a1f1f'\nlogo: own.svg\nfooter: Mine\n")
        self.assertEqual(opts.color, "#7a1f1f")
        self.assertEqual(opts.footer, "Mine")
        assert opts.logo is not None
        self.assertEqual(opts.logo.name, "own.svg")
        self.assertIsNone(opts.logo_docx)
        _, opts = self.options(color="#102030", brand="example-shop")
        self.assertEqual((opts.color, opts.accent), ("#102030", "#102030"))

    def test_plain_brand_line_still_works(self) -> None:
        doc, opts = self.options(brand="Somebody Else")
        self.assertIsNone(opts.kit)
        self.assertEqual(opts.brand, "Somebody Else")
        self.assertEqual(opts.color, export_doc.DEFAULT_COLOR)
        page = export_doc.render_html(export_doc.prepare(doc, opts))
        self.assertNotIn("@font-face", page)
        self.assertIn("body{font-family:'Sarabun'", page)

    def test_thai_brand_line_is_not_spread_out(self) -> None:
        for brand, spacing in (("ร้านไม้ไทย", "0px"), ("Somebody Else", "3px")):
            doc, opts = self.options(brand=brand)
            page = export_doc.render_html(export_doc.prepare(doc, opts))
            self.assertIn(f"letter-spacing:{spacing};font-size:11pt", page)

    def test_word_file_gets_fonts_and_png_logo(self) -> None:
        doc, opts = self.options("doc_type: report\n")
        out = self.work / "doc.docx"
        export_doc.write_docx(export_doc.prepare(doc, opts), out)
        with zipfile.ZipFile(out) as archive:
            styles = archive.read("word/styles.xml").decode()
            body = archive.read("word/document.xml").decode()
            media = [n for n in archive.namelist() if n.startswith("word/media/")]
        self.assertIn('w:ascii="Body Latin" w:hAnsi="Body Latin" w:cs="Body T', styles)
        self.assertIn('w:ascii="Head Latin"', styles)
        self.assertEqual(len(media), 1)
        self.assertIn('w:fill="FFC629"', body)

    def test_broken_kits_stop_with_the_reason(self) -> None:
        outside = self.work / "secret.png"
        outside.write_bytes(png())
        cases: list[tuple[dict[str, object], str]] = [
            ({"color": "#ffc629"}, "too light"),
            ({"color": "blue"}, "must look like"),
            ({"accent": "red"}, "accent must look like"),
            ({"name": ""}, "name is missing"),
            ({"colour": "#000000"}, "unknown key"),
            ({"logo": "gone.svg"}, "not found"),
            ({"logo": "../../work/secret.png"}, "outside the brands folder"),
            ({"logo_docx": "logo.svg"}, "must be one of"),
            ({"body": ["No File"]}, "has no file"),
            ({"body": ["x'};body{display:none"]}, "cannot be used"),
            ({"body": "Body Thai"}, "list of names"),
            (
                {
                    "font_files": [
                        {
                            "family": "A",
                            "file": "../_fonts/Body.ttf",
                            "weight": "100 900",
                        }
                    ]
                },
                "wrong weight",
            ),
        ]
        for changes, reason in cases:
            with self.subTest(reason=reason):
                self.kit("example-shop", **changes)
                with self.assertRaisesRegex(ValueError, reason):
                    brand_kit.find("example-shop")
        self.kit(color="#ffc629")
        with self.assertRaisesRegex(ValueError, "too light"):
            brand_kit.find("Example Shop")
        (self.root / "example-shop" / "kit.json").write_text("{", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "brand kit example-shop"):
            brand_kit.find("example-shop")
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertIsNone(brand_kit.find("Example Shop"))
        self.assertIn("example-shop", err.getvalue())

    def test_logo_files_are_read_before_use(self) -> None:
        self.kit(logo=None)
        with self.assertRaisesRegex(ValueError, "needs a logo"):
            brand_kit.find("example-shop")
        folder = self.kit()
        for data in (b"not a picture", png()[:30]):
            (folder / "logo.png").write_bytes(data)
            with self.assertRaisesRegex(ValueError, "logo_docx is damaged"):
                brand_kit.find("example-shop")
        folder = self.kit()
        (folder / "logo.svg").write_text("<svg/>", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "cannot read the size of logo"):
            brand_kit.find("example-shop")
        self.kit()
        body = self.root / "_fonts" / "Body.ttf"
        for cut in (4, 20, len(TTF) - 1):
            body.write_bytes(TTF[:cut])
            with self.assertRaisesRegex(ValueError, "font file is damaged"):
                brand_kit.find("example-shop")
        body.write_bytes(TTF)
        pointer = b"version https://git-lfs.github.com/spec/v1"
        (self.root / "_fonts" / "Head.woff2").write_bytes(pointer)
        with self.assertRaisesRegex(ValueError, "font file is damaged"):
            brand_kit.find("example-shop")

    def test_the_example_in_the_docstring_works(self) -> None:
        text = (brand_kit.__doc__ or "").split("kit.json:\n", 1)[1]
        data = json.JSONDecoder().raw_decode(text[text.index("{") :])[0]
        for font in data["font_files"]:
            (self.root / "_fonts" / Path(font["file"]).name).write_bytes(WOFF2)
        self.kit(**data)
        self.assertIsNotNone(brand_kit.find("example-shop"))

    def test_two_kits_with_one_name(self) -> None:
        self.kit("other-shop")
        with self.assertRaisesRegex(ValueError, "more than one kit"):
            brand_kit.find("Example Shop")

    def test_command_lists_and_checks(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(brand_kit.main(["check"]), 0)
            self.kit("pale-shop", name="Pale", aliases=[], color="#eeeeee")
            self.assertEqual(brand_kit.main([]), 0)
            self.assertEqual(brand_kit.main(["check"]), 1)
        self.assertIn("example-shop", out.getvalue())
        self.assertIn("pale-shop", err.getvalue())


if __name__ == "__main__":
    unittest.main()
