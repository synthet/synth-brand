"""Lint the Synth-family icon masters for 16 px legibility.

Reports, for each project folder under icons/projects/ (or the folders given):

- grid: coordinates in mark-16.svg that are off the 64-unit grid (1 px at 16 px). Segment end points,
  rect edges and circle extents are checked; arc radii and curve control points are not.
- blur: the share of glyph pixels at 16 px that are partly covered (anti-aliased) rather than solid.
- similar: pairs of marks whose glyphs overlap by --max-overlap or more at 16, 24 or 32 px (shared silver / combined
  silver, 0..1). The plate is left out, because every mark shares it. Mirror images count too: a mark that is only
  another one flipped is not a different mark.

Usage::

    uv run --with pillow python icons/lint_icons.py [--strict] [--json OUT] [--max-overlap 0.75] [--max-blur 0.5]
        [--extra DIR ...] [DIR ...]

--extra adds marks from other repos to the comparison, so that a new mark is checked against the whole fleet.

Without --strict it only reports and exits 0. With --strict it exits 1 when any mark has off-grid
coordinates, a blur share above --max-blur, or a too-similar pair. Needs ImageMagick 7 (magick), like
render_icons.py.
"""

from __future__ import annotations

import argparse
import itertools
import json
import re
from pathlib import Path
import sys

from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_icons as ri  # noqa: E402

GRID = 64
PAIR_SIZES = (16, 24, 32)
SILVER_LUM = 181  # flat silver #A9B7C6; the plate is about 17
PLATE_LUM = 17
# Marks that share a base shape on purpose and differ by the glyph inside it. Their pairs are listed, not flagged.
SUB_FAMILIES = ({"birdweather-telegram-bot", "cursor-telegram-bot"},)
NUM = r"-?\d+(?:\.\d+)?"


def _on_grid(v: float) -> bool:
    return abs(v / GRID - round(v / GRID)) < 1e-6


def path_points(d: str) -> list[float]:
    """End-point coordinates of an absolute-command path (relative commands are reported, not checked)."""
    coords: list[float] = []
    for cmd, args in re.findall(r"([MLHVACQSTZmlhvacqstz])([^MLHVACQSTZmlhvacqstz]*)", d):
        nums = [float(n) for n in re.findall(NUM, args)]
        if cmd.islower() and cmd != "z":
            raise ValueError(f"relative command {cmd!r}")
        if cmd in "ML":
            coords += nums
        elif cmd in "HV":
            coords += nums
        elif cmd == "A":
            for i in range(0, len(nums) - 6, 7):
                coords += nums[i + 5:i + 7]
        elif cmd in "CSQT":
            step = {"C": 6, "S": 4, "Q": 4, "T": 2}[cmd]
            for i in range(0, len(nums), step):
                coords += nums[i + step - 2:i + step]
    return coords


def grid_offenders(svg: Path) -> tuple[int, int, list[str]]:
    text = svg.read_text(encoding="utf-8")
    glyph = text.split('id="glyph"', 1)[1] if 'id="glyph"' in text else text
    checked = 0
    off: list[float] = []
    notes: list[str] = []
    for d in re.findall(r'\bd="([^"]+)"', glyph):
        try:
            pts = path_points(d)
        except ValueError as e:
            notes.append(str(e))
            continue
        checked += len(pts)
        off += [p for p in pts if not _on_grid(p)]
    for tag in re.findall(r"<rect\b[^>]*>", glyph):
        a = {k: float(v) for k, v in re.findall(r'\b(x|y|width|height)="(' + NUM + ')"', tag)}
        edges = [a.get("x", 0), a.get("y", 0), a.get("x", 0) + a.get("width", 0), a.get("y", 0) + a.get("height", 0)]
        checked += 4
        off += [e for e in edges if not _on_grid(e)]
    for tag in re.findall(r"<circle\b[^>]*>", glyph):
        a = {k: float(v) for k, v in re.findall(r'\b(cx|cy|r)="(' + NUM + ')"', tag)}
        edges = [a["cx"] - a["r"], a["cx"] + a["r"], a["cy"] - a["r"], a["cy"] + a["r"]]
        checked += 4
        off += [e for e in edges if not _on_grid(e)]
    examples = sorted({f"{v:g}" for v in off})[:6]
    return len(off), checked, examples + notes


def _pixels(img: Image.Image):
    """Pixel values; get_flattened_data replaces the deprecated getdata in Pillow 12+."""
    return getattr(img, "get_flattened_data", img.getdata)()


def render16(folder: Path) -> Image.Image:
    return ri.render_svg(ri.source_for(folder, 16), 16).convert("RGBA")


def blur_share(img: Image.Image) -> float:
    solid = partial = 0
    for r, g, b, a in _pixels(img):
        if a <= 200:
            continue
        lum = (r + g + b) / 3
        if lum > 110:
            solid += 1
        elif lum > 40:
            partial += 1
    return partial / (solid + partial) if solid + partial else 0.0


def glyph_mask(folder: Path, size: int) -> Image.Image:
    """How much silver covers each pixel, 0..255, without the plate."""
    image = ri.render_svg(ri.source_for(folder, size), size).convert("RGBA")
    grey = ImageOps.grayscale(Image.alpha_composite(Image.new("RGBA", image.size, (0, 0, 0, 255)), image).convert("RGB"))
    return grey.point([max(0, min(255, round((v - PLATE_LUM) * 255 / (SILVER_LUM - PLATE_LUM)))) for v in range(256)])


def overlap(a: Image.Image, b: Image.Image) -> float:
    """Shared silver divided by combined silver: 1 is the same glyph, 0 has nothing in common."""
    pairs = list(zip(_pixels(a), _pixels(b)))
    combined = sum(max(p) for p in pairs)
    return sum(min(p) for p in pairs) / combined if combined else 1.0


def similar_pairs(masks: dict[str, dict[int, Image.Image]], limit: float) -> list[dict]:
    pairs = []
    for a, b in itertools.combinations(masks, 2):
        for size in PAIR_SIZES:
            straight = overlap(masks[a][size], masks[b][size])
            mirrored = overlap(masks[a][size], ImageOps.mirror(masks[b][size]))
            score = max(straight, mirrored)
            if score >= limit:
                pairs.append({"a": a, "b": b, "size": size, "overlap": round(score, 3), "mirrored": mirrored > straight,
                              "sub_family": any({a, b} <= family for family in SUB_FAMILIES)})
    return sorted(pairs, key=lambda x: -x["overlap"])


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Lint Synth icon masters for 16 px legibility.")
    p.add_argument("dirs", nargs="*", type=Path, help="project folders (default: icons/projects/*)")
    p.add_argument("--extra", nargs="*", type=Path, default=[], help="mark folders from other repos to compare with")
    p.add_argument("--max-overlap", type=float, default=0.75, help="flag pairs whose glyphs overlap this much or more")
    p.add_argument("--max-blur", type=float, default=0.5, help="flag marks whose 16 px blur share is above this")
    p.add_argument("--strict", action="store_true", help="exit 1 when anything is flagged")
    p.add_argument("--json", type=Path, help="also write the report as JSON")
    args = p.parse_args(argv)
    dirs = args.dirs or sorted(d for d in (Path(__file__).resolve().parent / "projects").iterdir() if d.is_dir())

    marks = {}
    masks = {}
    for d in [*dirs, *args.extra]:
        masks[d.name] = {size: glyph_mask(d, size) for size in PAIR_SIZES}
        img = render16(d)
        n_off, n_checked, ex = grid_offenders(d / "mark-16.svg") if (d / "mark-16.svg").exists() else (0, 0, ["no mark-16.svg"])
        marks[d.name] = {"grid_off": n_off, "grid_checked": n_checked, "grid_examples": ex, "blur": round(blur_share(img), 3)}

    pairs = similar_pairs(masks, args.max_overlap)

    flagged = False
    print(f"{'mark':28} {'grid off/checked':>17} {'blur':>6}  notes")
    for name, m in marks.items():
        bad = m["grid_off"] > 0 or m["blur"] > args.max_blur
        flagged |= bad
        print(f"{name:28} {m['grid_off']:>8}/{m['grid_checked']:<8} {m['blur']:>6.2f}  {'FLAG ' if bad else ''}{', '.join(m['grid_examples'])}")
    print(f"\nsimilar pairs at {', '.join(map(str, PAIR_SIZES))} px (overlap >= {args.max_overlap}):")
    for x in pairs:
        print(f"  {x['a']} ~ {x['b']} at {x['size']} px: {x['overlap']}{' (mirrored)' if x['mirrored'] else ''}"
              f"{' (sub-family, not flagged)' if x['sub_family'] else ''}")
    if not pairs:
        print("  none")
    flagged |= any(not x["sub_family"] for x in pairs)

    if args.json:
        report = {"marks": marks, "similar_pairs": pairs,
                  "thresholds": {"max_overlap": args.max_overlap, "max_blur": args.max_blur, "grid": GRID}}
        args.json.write_text(json.dumps(report, indent=1), encoding="utf-8")
    return 1 if (args.strict and flagged) else 0


if __name__ == "__main__":
    raise SystemExit(main())
