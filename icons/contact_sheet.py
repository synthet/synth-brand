"""Render a 16 px grayscale contact sheet of the Synth-family marks.

Each mark is rasterised directly at 16 px from its mark-16.svg (as render_icons.py does), turned to
grayscale on white, and shown twice: at 1:1 and enlarged with nearest-neighbour scaling so every pixel
stays visible. Colour never differentiates marks, so the sheet is grayscale only.

Usage::

    uv run --with pillow python icons/contact_sheet.py --out docs/review/sheet.png [--highlight a,b] [--extra DIR ...] [DIR ...]

DIR defaults to every folder under icons/projects/. --extra adds folders from outside the repo (for
example the Synth Code and Synth Term masters, which live in their own forks). --highlight frames the
named marks so a reviewer finds the ones under review. Needs ImageMagick 7 (magick).
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_icons as ri  # noqa: E402

SCALE = 6
COLS = 8
CELL_W = 150
CELL_H = 150


def grey16(folder: Path) -> Image.Image:
    img = ri.render_svg(ri.source_for(folder, 16), 16).convert("RGBA")
    bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
    return ImageOps.grayscale(Image.alpha_composite(bg, img).convert("RGB"))


def font(size: int):
    for name in ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def sheet(folders: list[tuple[str, Path]], highlight: set[str], title: str) -> Image.Image:
    rows = (len(folders) + COLS - 1) // COLS
    head = 44
    out = Image.new("L", (COLS * CELL_W, head + rows * CELL_H), 255)
    d = ImageDraw.Draw(out)
    d.text((12, 12), title, fill=0, font=font(18))
    small = font(12)
    for i, (name, folder) in enumerate(folders):
        x0, y0 = (i % COLS) * CELL_W, head + (i // COLS) * CELL_H
        g = grey16(folder)
        big = g.resize((16 * SCALE, 16 * SCALE), Image.NEAREST)
        out.paste(big, (x0 + 10, y0 + 8))
        out.paste(g, (x0 + 10 + 16 * SCALE + 12, y0 + 8 + 16 * SCALE - 16))
        if name in highlight:
            d.rectangle((x0 + 4, y0 + 2, x0 + CELL_W - 4, y0 + CELL_H - 6), outline=0, width=3)
        label = name if len(name) <= 22 else name[:21] + "…"
        d.text((x0 + 10, y0 + 16 * SCALE + 16), label, fill=0, font=small)
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="16 px grayscale contact sheet of the Synth-family marks.")
    p.add_argument("dirs", nargs="*", type=Path, help="project folders (default: icons/projects/*)")
    p.add_argument("--extra", nargs="*", type=Path, default=[], help="more mark folders, e.g. from the zed and warp forks")
    p.add_argument("--highlight", default="", help="comma-separated folder names to frame")
    p.add_argument("--title", default="Synth icon family: every mark at 16 px, grayscale (1:1 at the right of each enlargement)")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args(argv)
    dirs = args.dirs or sorted(d for d in (Path(__file__).resolve().parent / "projects").iterdir() if d.is_dir())
    folders = [(d.name, d) for d in [*dirs, *args.extra]]
    img = sheet(folders, {h for h in args.highlight.split(",") if h}, args.title)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    img.save(args.out, optimize=True)
    print(f"wrote {args.out} ({len(folders)} marks)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
