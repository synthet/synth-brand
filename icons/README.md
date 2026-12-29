# Icons

Synth app icon family: templates, tokens, fleet masters and the renderer. Rules and wiring:
[`../docs/ICON_FAMILY.md`](../docs/ICON_FAMILY.md).

```
icons/
  tokens.json            plate, silver, tints, sizes
  templates/             mark-1024.svg, mark-32.svg, mark-16.svg (family masters);
                         mark-macos-1024.svg, mark-macos-32.svg (golden macOS 824/832 px templates)
  projects/<app>/        mark.svg, mark-32.svg, mark-16.svg for each fleet app
  render_icons.py        masters -> PNG sizes, favicon.ico, app.ico, favicon.svg, touch/manifest icons;
                         --macos adds an .icns and PNGs on Apple's smaller tile
  lint_icons.py          grid and blur at 16 px, bounds and grid of the 32 px masters, look-alike pairs at 16, 24 and 32 px
  test_lint_icons.py     tests of the 32 px checks
  contact_sheet.py       every mark at 16 px in grayscale on one sheet (design review images)
```

New mark:

1. Copy the three templates into `icons/projects/<app>/` and rename `mark-1024.svg` to `mark.svg`.
2. Replace the `glyph` paths: one idea inside x/y 224..800, legible in grayscale; simplify by hand for 32 and 16.
   At 16 px snap every edge to the 64-unit grid (256..768 or 192..832; 224 and 800 are half pixels) and keep only
   the element that tells the mark apart from its siblings.
3. Render and verify (needs ImageMagick 7 `magick`):

   ```
   uv run --with pillow python icons/render_icons.py --masters icons/projects/<app> --out <output dir>
   ```

4. Check legibility at 16, 24 and 32 px: `uv run --with pillow python icons/lint_icons.py icons/projects/<app>`.
5. Wire the outputs as described in `docs/ICON_FAMILY.md` (link `favicon.ico`, not `favicon.svg`). For macOS app bundles, add `--macos` and follow [`../docs/MACOS_ICONS.md`](../docs/MACOS_ICONS.md).

The agent skill that walks through this lives in `synthet-code-framework` (`.claude/skills/app-icons`).
