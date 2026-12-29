"""Tests of the 32 px checks in lint_icons.py. Needs ImageMagick 7, like the script.

    cd icons && uv run --with pillow python -m unittest test_lint_icons
"""

import contextlib
import io
from pathlib import Path
import shutil
import tempfile
import unittest

import lint_icons
import render_icons

PROJECTS = Path(__file__).resolve().parent / "projects"
SVG = ('<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">'
       + render_icons.PLATE_RECT + '<g id="glyph" fill="#A9B7C6" fill-rule="evenodd">{glyph}</g></svg>')


class Check32(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)

    def check(self, glyph: str) -> dict:
        svg = self.folder / "mark-32.svg"
        svg.write_text(SVG.format(glyph=glyph), encoding="utf-8")
        return lint_icons.check_32(svg)

    def test_glyph_that_fills_the_limit_passes(self):
        result = self.check('<path d="M 192,192 H 832 V 832 H 192 Z"/>')
        self.assertEqual((result["bounds"], result["outside"], result["off_grid"]), ((192, 192, 832, 832), False, []))

    def test_edge_outside_the_limit_is_found(self):
        self.assertTrue(self.check('<path d="M 160,192 H 832 V 832 H 160 Z"/>')["outside"])

    def test_curve_that_bulges_outside_is_found(self):
        self.assertTrue(self.check('<path d="M 224,224 C 0,400 0,600 224,800 H 800 V 224 Z"/>')["outside"])

    def test_edges_off_the_grid_are_found(self):
        result = self.check('<path d="M 200,256 H 768 V 760 L 200,760 Z"/>')
        self.assertEqual(result["off_grid"], ["x=200", "y=760"])

    def test_short_pieces_of_a_curve_and_slanted_edges_are_ignored(self):
        self.assertEqual(self.check('<path d="M 256,256 H 768 L 700,500 V 505 L 768,768 H 256 Z"/>')["off_grid"], [])

    def test_unsupported_elements_stop_the_check(self):
        with self.assertRaises(SystemExit):
            self.check('<circle cx="512" cy="512" r="200"/>')
        with self.assertRaises(SystemExit):
            self.check('<path d="m 256,256 h 100 v 100 z"/>')


class Strict(unittest.TestCase):
    def run_strict(self, folder: Path) -> int:
        with contextlib.redirect_stdout(io.StringIO()):
            return lint_icons.main(["--strict", str(folder)])

    def test_strict_fails_on_a_new_mark_and_accepts_the_listed_one(self):
        with tempfile.TemporaryDirectory() as temporary:
            copy = Path(temporary) / "new-mark"
            shutil.copytree(PROJECTS / "win-gui-mcp", copy)
            self.assertEqual(self.run_strict(copy), 1)
        self.assertEqual(self.run_strict(PROJECTS / "win-gui-mcp"), 0)


if __name__ == "__main__":
    unittest.main()
