"""Lint the Synth-family icon masters for legibility at 16, 24 and 32 px.

Reports, for each project folder under icons/projects/ (or the folders given):

- grid: coordinates in mark-16.svg that are off the 64-unit grid (1 px at 16 px). Segment end points,
  rect edges and circle extents are checked; arc radii and curve control points are not.
- 32 px bounds: a mark-32.svg glyph that leaves x/y 192..832, the part the 24 px frame shows with a margin.
  Measured on the rendered glyph, so curves count too.
- 32 px grid: straight horizontal and vertical edges in mark-32.svg that are off the 32-unit grid (1 px at 32 px).
  Edges shorter than one grid step are pieces of a curve and are not checked.
- blur: the share of glyph pixels at 16 px that are partly covered (anti-aliased) rather than solid.
- similar: pairs of marks whose glyphs overlap by --max-overlap or more at 16, 24 or 32 px (shared silver / combined
  silver, 0..1). The plate is left out, because every mark shares it. Mirror images count too: a mark that is only
  another one flipped is not a different mark.

Usage::

    uv run --with pillow python icons/lint_icons.py [--strict] [--json OUT] [--max-overlap 0.75] [--max-blur 0.5]
        [--extra DIR ...] [DIR ...]

--extra adds marks from other repos to the comparison, so that a new mark is checked against the whole fleet.

Without --strict it only reports and exits 0. With --strict it exits 1 when any mark has off-grid
coordinates, a mark-32.svg outside its bounds or off its grid, a blur share above --max-blur, or a too-similar
pair. Marks listed in BOUNDS_32_EXCEPTIONS and GRID_32_EXCEPTIONS are reported, not flagged. Needs ImageMagick 7 (magick), like
render_icons.py.
"""

from __future__ import annotations

import argparse
import io
import itertools
import json
import re
from pathlib import Path
import subprocess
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
GRID_32 = 32
# mark-32.svg may use x/y 192..832: the 24 px frame shows 128..896 of it with the plate at 160..864.
BOUNDS_32 = (192, 832)
# Accepted as they ship. Remove a name when its mark is redrawn; a new mark must not be added here to pass the lint.
BOUNDS_32_EXCEPTIONS = {
    "lightroom-desktop-mcp": "the cloud is 175..835 wide",
    "win-gui-mcp": "the dark edge around the pointer reaches x 848, y 864",
}
GRID_32_EXCEPTIONS = {
    "nwn-modules": "battlements and tower sides on an 8-unit grid",
    "synth-agent-ssh": "the key shaft is x 464..560",
    "synthet-code-framework": "brace stems",
    "vexlum-scoring": "aperture blade edges",
    "win-gui-mcp": "the dark edge around the pointer ends at x 848",
}
NUM = r"-?\d+(?:\.\d+)?"


def _on_grid(v: float, grid: int = GRID) -> bool:
    return abs(v / grid - round(v / grid)) < 1e-6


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


def _glyph_markup(svg: Path) -> str:
    text = svg.read_text(encoding="utf-8")
    if text.count('id="glyph"') != 1:
        raise SystemExit(f"{svg}: expected one group with id=\"glyph\"")
    return text.split('id="glyph"', 1)[1]


def straight_edges(d: str) -> list[tuple[str, float, float]]:
    """Horizontal and vertical edges of an absolute-command path as (axis, coordinate, length); axis is the fixed one."""
    edges: list[tuple[str, float, float]] = []
    x = y = start_x = start_y = 0.0

    def line_to(nx: float, ny: float) -> None:
        nonlocal x, y
        if ny == y and nx != x:
            edges.append(("y", y, abs(nx - x)))
        elif nx == x and ny != y:
            edges.append(("x", x, abs(ny - y)))
        x, y = nx, ny

    for cmd, args in re.findall(r"([A-Za-z])([^A-Za-z]*)", d):
        nums = [float(n) for n in re.findall(NUM, args)]
        if cmd == "M":
            x, y = start_x, start_y = nums[0], nums[1]
            for i in range(2, len(nums), 2):
                line_to(nums[i], nums[i + 1])
        elif cmd == "L":
            for i in range(0, len(nums), 2):
                line_to(nums[i], nums[i + 1])
        elif cmd == "H":
            for v in nums:
                line_to(v, y)
        elif cmd == "V":
            for v in nums:
                line_to(x, v)
        elif cmd in "Zz":
            line_to(start_x, start_y)
        elif cmd in "ACSQT":
            x, y = nums[-2], nums[-1]
        else:
            raise ValueError(f"unsupported path command {cmd!r}")
    return edges


def edges_off_grid_32(svg: Path) -> list[str]:
    """Straight edges of a mark-32.svg glyph off the 32-unit grid, for example "x=436"."""
    glyph = _glyph_markup(svg)
    other = sorted(set(re.findall(r"<([a-zA-Z]+)", glyph)) - {"path", "g"})
    if other or "transform=" in glyph:
        raise SystemExit(f"{svg}: the 32 px grid check reads plain <path> elements only, found {other or 'transform'}")
    off = set()
    for d in re.findall(r'\bd="([^"]+)"', glyph):
        try:
            edges = straight_edges(d)
        except ValueError as e:
            raise SystemExit(f"{svg}: {e}") from e
        off |= {(axis, at) for axis, at, length in edges if length >= GRID_32 and not _on_grid(at, GRID_32)}
    return [f"{axis}={at:g}" for axis, at in sorted(off)]


def glyph_bounds(svg: Path) -> tuple[int, int, int, int]:
    """Left, top, right and bottom of the glyph in canvas units, rendered at 1024 without the plate."""
    markup = svg.read_text(encoding="utf-8")
    if markup.count(ri.PLATE_RECT) != 1:
        raise SystemExit(f"{svg}: the family plate is missing, so the glyph can't be measured")
    result = subprocess.run(["magick", "-background", "none", "svg:-", "png32:-"],
                            input=markup.replace(ri.PLATE_RECT, "").encode("utf-8"), check=True, capture_output=True)
    alpha = Image.open(io.BytesIO(result.stdout)).convert("RGBA").getchannel("A")
    box = alpha.point([255 if v >= 128 else 0 for v in range(256)]).getbbox()
    if box is None:
        raise SystemExit(f"{svg}: the glyph is empty")
    return box


def check_32(svg: Path) -> dict:
    bounds = glyph_bounds(svg)
    low, high = BOUNDS_32
    return {"bounds": bounds, "outside": min(bounds) < low or max(bounds) > high, "off_grid": edges_off_grid_32(svg)}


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
    p = argparse.ArgumentParser(description="Lint Synth icon masters for legibility at 16, 24 and 32 px.")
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
        small = check_32(d / "mark-32.svg") if (d / "mark-32.svg").exists() else None
        marks[d.name] = {"grid_off": n_off, "grid_checked": n_checked, "grid_examples": ex, "blur": round(blur_share(img), 3),
                         "mark_32": small}

    pairs = similar_pairs(masks, args.max_overlap)

    flagged = False
    print(f"{'mark':28} {'grid off/checked':>17} {'blur':>6}  notes")
    for name, m in marks.items():
        bad = m["grid_off"] > 0 or m["blur"] > args.max_blur
        flagged |= bad
        print(f"{name:28} {m['grid_off']:>8}/{m['grid_checked']:<8} {m['blur']:>6.2f}  {'FLAG ' if bad else ''}{', '.join(m['grid_examples'])}")
    print(f"\nmark-32.svg: glyph inside x/y {BOUNDS_32[0]}..{BOUNDS_32[1]}, straight edges on the {GRID_32}-unit grid")
    for name, m in marks.items():
        small = m["mark_32"]
        if small is None:
            print(f"{name:28} no mark-32.svg")
            continue
        for bad, what, accepted in (
            (small["outside"], f"bounds {small['bounds']}", BOUNDS_32_EXCEPTIONS),
            (bool(small["off_grid"]), f"off the grid: {', '.join(small['off_grid'])}", GRID_32_EXCEPTIONS),
        ):
            if bad:
                flagged |= name not in accepted
                print(f"{name:28} {what}  {'accepted: ' + accepted[name] if name in accepted else 'FLAG'}")
    print(f"  {sum(1 for m in marks.values() if m['mark_32'] and not m['mark_32']['outside'] and not m['mark_32']['off_grid'])}"
          f" of {len(marks)} marks have nothing to report")
    print(f"\nsimilar pairs at {', '.join(map(str, PAIR_SIZES))} px (overlap >= {args.max_overlap}):")
    for x in pairs:
        print(f"  {x['a']} ~ {x['b']} at {x['size']} px: {x['overlap']}{' (mirrored)' if x['mirrored'] else ''}"
              f"{' (sub-family, not flagged)' if x['sub_family'] else ''}")
    if not pairs:
        print("  none")
    flagged |= any(not x["sub_family"] for x in pairs)

    if args.json:
        report = {"marks": marks, "similar_pairs": pairs,
                  "thresholds": {"max_overlap": args.max_overlap, "max_blur": args.max_blur, "grid": GRID,
                                 "grid_32": GRID_32, "bounds_32": BOUNDS_32}}
        args.json.write_text(json.dumps(report, indent=1), encoding="utf-8")
    return 1 if (args.strict and flagged) else 0


if __name__ == "__main__":
    raise SystemExit(main())
