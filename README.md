<img src="assets/icon-256.png" width="96" height="96" alt="Synth Brand icon">

# Synth Brand

The Synth family app icons: the shared visual system for the synthet tools and apps.

- **`docs/ICON_FAMILY.md`**: the family rules (1024 canvas, `#101014` plate inset 64 with radius 184, silver glyph, transparent surround, hand-simplified 32 and 16 px masters, release-channel tints), the registry of fleet marks, and the wiring for each surface (web, Gradio/FastAPI, Electron, Expo, Windows shortcuts).
- **`docs/MACOS_ICONS.md`**: macOS 824 px grid rules, fleet rollout record, golden templates, packaging wiring and installed-app update runbook.
- **`icons/projects/<project>/`**: each product's masters, `mark.svg`, `mark-32.svg` and `mark-16.svg`.
- **`icons/templates/`** and **`icons/tokens.json`**: the plate, palette, sizes and the 1024/32/16 (plus golden macOS) templates for new marks.
- **`icons/render_icons.py`**: renders PNG sizes, `favicon.ico`, `app.ico`, `favicon.svg`, touch and manifest icons, Expo assets and macOS icons from a project's masters.

```
uv run --with pillow python icons/render_icons.py --masters icons/projects/<project> --out <dir>
uv run --with pillow python icons/render_icons.py --check <dir>
```

The renderer needs ImageMagick 7 (`magick`) with SVG support.

This repo lists public products only. Private projects keep their marks in their own private repositories and render them with the same renderer and templates.

History: extracted from [synthet/synth-photo-design](https://github.com/synthet/synth-photo-design), named `image-scoring-ui` at the time (`icons/` and `docs/ICON_FAMILY.md`), with its history, so that the fleet-wide icon system no longer lives in a photo-specific design package.

## Licence

The templates, tokens, renderer and docs are under CC BY 4.0. The project marks in `icons/projects/` are all rights reserved. See [LICENSE.md](LICENSE.md).
