"""Tests of render_icons.py that don't need ImageMagick: render_svg is replaced by a recorder.

    cd icons && uv run --with pillow python -m unittest test_render_icons
"""

from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock

from PIL import Image

import render_icons

MASTERS = Path(__file__).resolve().parent / "projects" / "agent-flow"
TINT = "#CC7832"


class ExpoTint(unittest.TestCase):
    def setUp(self):
        self.out = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.out)

    def render(self, tint):
        calls = []

        def fake_render_svg(source, size, tint=None):
            calls.append((Path(source).read_text(encoding="utf-8"), size, tint))
            image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
            if len(calls) == 1:  # icon.png: opaque, as iOS needs
                image = Image.new("RGBA", (size, size), (16, 16, 20, 255))
            return image

        with mock.patch.object(render_icons, "render_svg", fake_render_svg):
            render_icons.render_expo(MASTERS, self.out, tint)
        return dict(zip(("icon", "adaptive", "monochrome", "splash", "favicon"), calls))

    def test_tint_reaches_every_expo_asset_but_monochrome(self):
        calls = self.render(TINT)
        for name in ("icon", "adaptive", "splash", "favicon"):
            self.assertEqual(calls[name][2], TINT, name)
        markup, _, tint = calls["monochrome"]
        self.assertIsNone(tint)
        self.assertIn('fill="#FFFFFF"', markup)
        self.assertNotIn(render_icons.SILVER_FILL, markup)

    def test_untinted_expo_is_unchanged(self):
        calls = self.render(None)
        self.assertEqual({call[2] for call in calls.values()}, {None})

    def test_main_passes_the_tint_to_expo(self):
        with mock.patch.object(render_icons, "render", return_value=[]), \
             mock.patch.object(render_icons, "render_expo", return_value=[]) as expo:
            render_icons.main(["--masters", str(MASTERS), "--out", str(self.out), "--tint", TINT, "--expo"])
        expo.assert_called_once_with(MASTERS, self.out, TINT)


if __name__ == "__main__":
    unittest.main()
