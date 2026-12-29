# macOS app icons — changes & golden template

macOS does not shrink an app icon's dark plate to match system guidelines. An icon drawn on the Synth family
plate (`896 × 896` on a `1024 × 1024` canvas, 87.5% wide) renders roughly **9% larger** than neighbouring apps in
the Dock, Finder and Launchpad, which follow Apple's `824 × 824` icon grid (80.5% wide).

This document records the fleet-wide migration to Apple's grid and defines the **golden template** for every
macOS app icon in the Synth family.

## 1. Specification (Apple grid vs. Synth family plate)

All values come from [`../icons/tokens.json`](../icons/tokens.json) and
[`ICON_FAMILY.md`](ICON_FAMILY.md).

| Surface | Canvas | Plate inset (`x`, `y`) | Plate size | Corner radius (`rx`) | Glyph transform | Shadow |
|---|---|---|---|---|---|---|
| Family (Windows, Linux, web) | `1024` | `64` | `896` (87.5%) | `184` | none (`224..800` safe box) | none |
| **macOS (64–1024 px)** | `1024` | **`100`** | **`824`** (80.5%) | **`185`** | `translate(41.143 41.143) scale(0.919643)` | **none** |
| **macOS (32 px)** | `1024` | **`96`** | **`832`** (26 px at 32 px) | **`187`** | none (stays on 32-unit whole-pixel grid) | **none** |

Design notes:

- **Scale factor:** `824 / 896 = 0.919642857…` (`0.919643`), centred at `512 × (1 − 824/896) = 41.142857…` (`41.143`).
- **No 16 px `.icns` frame:** `render_icons.py --macos` writes `[32, 64, 128, 256, 512, 1024]`. The hand-tuned 16 px
  family mark has no room on the smaller tile; macOS scales down cleanly from 32 px.
- **Flat plate by design:** Synth icons have no drop shadow, rim, bevel or plate gradient. Third-party apps often
  bake a soft shadow into their PNG/ICNS; Synth apps omit it deliberately per [`ICON_FAMILY.md`](ICON_FAMILY.md).

## 2. Fleet rollout record (Dec 2026)

All public repos that ship macOS `.app` bundles migrated to the 824 px tile on 2026-12-22 / 2026-12-23 UTC:

| Product | Repository | Fix commit / PR | Merged (UTC) | What changed |
|---|---|---|---|---|
| **Synth Brand** (renderer & rules) | `synthet/synth-brand` | `af1dcf5` (PR #7) | 2026-12-22 22:29 | Added `macos` tokens, `render_icons.py --macos` (`macos/app.icns`, `512.png`, `1024.png`) and `check_macos_tile` verification |
| **Synth Term** (*Synth Warp* bundle) | `synthet/synth-term` | `ad2fd09` (PR #42) | 2026-12-22 23:26 | Added `assets/branding/synth-term/synth-term-macos.svg`, rendered `app/channels/oss/icon/macos/512x512{,@2x}.png`, wired `app/Cargo.toml` `[package.metadata.bundle.bin.warp-oss]` and `apply_branding_icons.py --check` |
| **Synth Code** | `synthet/synth-code` | `f87852a` / `251daf8` (PR #27) | 2026-12-23 00:15 | Updated `assets/branding/jetbrains-darcula-concepts/zed-macos.svg` to the 824 px plate and regenerated `crates/zed/resources/app-icon*{,@2x}.png` for all four channels (`stable`, `preview`, `nightly`, `dev`) |
| **Synth Mux** | `synthet/herdr-app` | `4d8797b` (PR #6) | 2026-12-23 01:06 | Added `assets/icons/synth-mux-macos.svg` and regenerated `assets/icons/SynthMux.icns` (32–1024 px frames verified on Apple's grid) |

Apps rendered directly with `render_icons.py --macos` already ship with the 824 px tile.

> **Why already-installed Macs can still look oversized:** macOS `.app` bundles built before the commits above
> keep their old 896 px `.icns` inside `Contents/Resources/` until the app is rebuilt or its icon is replaced and
> re-signed (see [Section 5](#5-replacing-icons-in-already-installed-macos-apps)).

## 3. Golden template for macOS app icons

### 3.1 Choose the master layout

1. **Preferred — standard Synth projects (single source of truth):**
   Keep only the three family masters (`mark.svg`, `mark-32.svg`, `mark-16.svg` on the 896 px plate) and let the
   shared renderer generate macOS assets automatically:

   ```sh
   uv run --with pillow python icons/render_icons.py \
     --masters icons/projects/<app> \
     --out <out-dir> \
     --macos
   uv run --with pillow python icons/render_icons.py --check <out-dir>
   ```

   Outputs written under `<out-dir>/macos/`:
   - `app.icns` (`32, 64, 128, 256, 512, 1024` px frames; written with Pillow so it works on Windows, Linux and macOS)
   - `512.png` (`412 × 412` tile at `50..462`)
   - `1024.png` (`824 × 824` tile at `100..924`)

2. **Forks / repos with a repo-local icon script:**
   Start from the canonical golden SVG templates in [`../icons/templates/`](../icons/templates/):
   - [`../icons/templates/mark-macos-1024.svg`](../icons/templates/mark-macos-1024.svg) — 64–1024 px renders
   - [`../icons/templates/mark-macos-32.svg`](../icons/templates/mark-macos-32.svg) — 32 px render (whole-pixel plate, unscaled glyph)

   Paste the exact `<path>` elements from `mark.svg` inside `<g id="glyph" transform="translate(41.143 41.143) scale(0.919643)" fill="url(#silver)">`
   without scaling path coordinates by hand. This keeps the macOS master pixel-for-pixel identical to
   `render_icons.py --macos`.

### 3.2 Packaging wiring templates

#### Rust (`cargo-bundle`)

Point `[package.metadata.bundle]` at the **macOS** 512/1024 PNGs — never at the 896 px Windows/Linux PNGs:

```toml
[package.metadata.bundle]
name = "Synth Example"
identifier = "io.github.synthet.example"
icon = ["assets/icons/macos/1024.png", "assets/icons/macos/512.png"]
```

*(For per-binary channels, use `[package.metadata.bundle.bin.<bin>]` as in `synthet/synth-term` `app/Cargo.toml`.)*

#### Direct `.app` assembly script (custom packager)

Copy the verified `.icns` into `Contents/Resources/` and match `CFBundleIconFile` in `Contents/Info.plist`:

```sh
cp assets/icons/macos/app.icns "$app/Contents/Resources/AppIcon.icns"
```

```xml
<key>CFBundleIconFile</key>
<string>AppIcon</string>
```

#### Electron (`electron-builder`)

```json
{
  "mac": { "icon": "assets/icons/macos/app.icns" },
  "win": { "icon": "assets/icons/app.ico" },
  "linux": { "icon": "assets/icons/png/512.png" }
}
```

## 4. Verification gate (preventing regressions)

Every repo that commits macOS icon assets must verify tile bounds in its `--check` script — checking only for a
transparent border passes the wrong 896 px tile.

- Using `synth-brand`'s renderer directly:

  ```sh
  uv run --with pillow python icons/render_icons.py --check <out-dir>
  ```

- Inline check pattern for repo-local scripts (matches `check_macos_tile` in `icons/render_icons.py`):

  ```python
  def check_macos_tile(image, label: str) -> None:
      w, h = image.size
      # Transparent surround check + alpha bbox measurement
      box = image.convert("RGBA").getchannel("A").point(lambda a: 255 if a >= 128 else 0).getbbox()
      expected = (832 if w <= 32 else 824) / 1024 * w
      if box is None or abs((box[2] - box[0]) - expected) > 1 or abs((box[3] - box[1]) - expected) > 1:
          raise SystemExit(f"{label}: tile bounds {box}, expected ~{expected:.0f}px")
  ```

Acceptance checklist before merging any macOS icon PR:

- [ ] 1024 px asset measures `824 × 824` at `box=(100, 100, 924, 924)` (and 512 px measures `412 × 412` at `50..462`).
- [ ] `.icns` contains sizes `32, 64, 128, 256, 512, 1024` (no 16 px frame) and every frame passes `check_macos_tile`.
- [ ] Windows `.ico` and Linux/web PNGs remain on the 896 px family plate and are unchanged unless intended.
- [ ] `Cargo.toml` / `Info.plist` / packaging scripts point at the macOS asset, not the family PNG.

## 5. Replacing icons in already-installed macOS apps

When updating an already-installed `.app` bundle without a full rebuild:

1. **Close the app first** if it is running (avoid replacing an active app bundle out from under a running session).
2. **Back up** the existing `.icns` outside the `.app` bundle before overwriting it.
3. **Replace** the exact file referenced by `CFBundleIconFile` in `Contents/Info.plist` with the 824 px `.icns`.
4. **Re-sign** the bundle (for local ad-hoc builds, `codesign --force --sign -`; preserve entitlements when present)
   and confirm with `codesign --verify --deep --strict "$app"`.
5. **Refresh macOS icon caches:** `touch "$app"`, run LaunchServices `lsregister -f "$app"`, and restart the Dock
   (`killall Dock`).

> **Permissions caveat:** changing a bundle's signature can cause macOS to re-prompt for TCC permissions such as
> Accessibility, Screen Recording, Microphone or Automation.

Reference helper for macOS:

```bash
# Inspect current signature and icon filename
codesign -dvv "$app" 2>&1 | grep -E 'Authority|Signature|TeamIdentifier'
icon_name=$(/usr/libexec/PlistBuddy -c "Print :CFBundleIconFile" "$app/Contents/Info.plist")
[[ "$icon_name" == *.icns ]] || icon_name="${icon_name}.icns"

# 1) Back up existing icon outside the bundle
cp "$app/Contents/Resources/$icon_name" "/tmp/$(basename "$app" .app)-${icon_name}.bak"

# 2) Swap in the verified 824 px .icns
cp "$new_icns" "$app/Contents/Resources/$icon_name"

# 3) Re-sign (use your Developer ID instead of "-" if signed with a cert;
#    drop --preserve-metadata=entitlements if the app has no entitlements)
codesign --force --preserve-metadata=entitlements --sign - "$app"
codesign --verify --deep --strict "$app"

# 4) Refresh Finder / Dock icon cache
touch "$app"
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -f "$app"
killall Dock
```
