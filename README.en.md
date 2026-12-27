# Gemini-Chan Universe (Gemini娘 · 全套星穹宇宙)

[中文](README.md) | English

[![CI](https://github.com/thorzhu/antigravity-gemini-chan-universe/actions/workflows/ci.yml/badge.svg)](https://github.com/thorzhu/antigravity-gemini-chan-universe/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/thorzhu/antigravity-gemini-chan-universe)](https://github.com/thorzhu/antigravity-gemini-chan-universe/releases/latest)
[![Code License: MIT](https://img.shields.io/badge/code-MIT-5561E0.svg)](LICENSE)
[![Assets License: CC BY-NC 4.0](https://img.shields.io/badge/assets-CC%20BY--NC%204.0-FF66A8.svg)](ASSETS-LICENSE.md)

An open-source animated UI theme plugin for Google Antigravity (**32 / 32 Full-Capacity Edition · v0.7.2 Zero-Ghost Zero-Tear Audit**): **17 animated presets plus 15 static power-saving variants**, featuring 15 full-bleed ghost-free looping Animated WebP Home wallpapers (**`03b` & `05–16` upgraded with ghost-proof inpainting, wide-feathered rigid `SO(2)` craniums, root-projected ear cones & aperture-gated 3-layer eyelids with zero double lashes**; `05–16` at 1:1 8.0s 16fps, `03b` continuous 11.0s optical flow), 2 full-effect SVG Home wallpapers, **gravity-eased 11-frame composer-top Q-chibi pets** in Chat, and unobstructed, WCAG AA high-contrast code views.

> Tested with: Antigravity desktop app `2.42.0` / `agy` CLI `1.5.30` · 🌐 [Try all 32 presets live](https://thorzhu.github.io/antigravity-gemini-chan-universe/) · 📖 [Authoring Guide (EN)](docs/GUIDE.md) / [中文](docs/GUIDE.zh-CN.md)

## Live previews

All 15 ghost-free looping Animated WebP wallpapers play directly on GitHub:

| Overclock Rhythm Pod (Dark) | Day Terrace (Light) | Night Observatory (Dark) |
| --- | --- | --- |
| ![Overclock Animated WebP](assets/04-overclock-home.webp) | ![Day Terrace Animated WebP](assets/03a-day-terrace-home.webp) | ![Night Observatory Animated WebP](assets/03b-night-observatory-home.webp) |

| Rainy Cafe Overhead (Warm Dark) | Sunset Coastal Train (Dusk Dark) | Sakura Marumado Study (Warm Light) |
| --- | --- | --- |
| ![Rainy Cafe Animated WebP](assets/05-rainy-cafe-home.webp) | ![Sunset Train Animated WebP](assets/06-sunset-train-home.webp) | ![Sakura Study Animated WebP](assets/07-sakura-study-home.webp) |

| Cyber Rain Rooftop (Cyber Dark) | Morning Sunlight Bed (Warm Light) | Velvet Rose Boudoir (Rose-Plum Dark) |
| --- | --- | --- |
| ![Cyber Rain Animated WebP](assets/08-cyber-rain-home.webp) | ![Morning Bed Animated WebP](assets/09-morning-bed-home.webp) | ![Velvet Boudoir Animated WebP](assets/10-velvet-boudoir-home.webp) |

| Champagne Vanity Mirror (Amber Dark) | Starry Canopy Daybed (Canopy Dark) | Rose Bubble Bath (Pearl Light) |
| --- | --- | --- |
| ![Vanity Mirror Animated WebP](assets/11-vanity-mirror-home.webp) | ![Gamer Canopy Animated WebP](assets/12-gamer-canopy-home.webp) | ![Rose Bubble Bath Animated WebP](assets/13-rose-bubble-bath-home.webp) |

| Moonlit Hinoki Onsen (Emerald Dark) | Penthouse Neon Spa (Neon Dark) | Steamy Glass Heart-Trace (Dual-Tone Dark) |
| --- | --- | --- |
| ![Moonlit Onsen Animated WebP](assets/14-moonlit-onsen-home.webp) | ![Penthouse Neon Spa Animated WebP](assets/15-penthouse-neon-spa-home.webp) | ![Steamy Mirror Animated WebP](assets/16-steamy-mirror-home.webp) |

## Install

**No Git and no Node.js / `npx` required.** Pick either option below.

### Option 1 (Recommended): Ask Antigravity to install it

Copy the prompt below and paste it directly into an Antigravity chat:

```text
Please install the Antigravity theme plugin from https://github.com/thorzhu/antigravity-gemini-chan-universe :
follow the repository README's standard install instructions (install only plugin.json, themes/, assets/, README.md, LICENSE, and ASSETS-LICENSE.md),
verify the installed files, and tell me how to apply a preset on the plugin page.
```

<details>
<summary>Standard instructions for AI agents</summary>

When installing `https://github.com/thorzhu/antigravity-gemini-chan-universe` for a user:

1. Run the official one-line installer (no Git or Node.js required):
   - **macOS / Linux:**
     ```bash
     curl -fsSL https://raw.githubusercontent.com/thorzhu/antigravity-gemini-chan-universe/main/install.sh | bash
     ```
   - **Windows (PowerShell):**
     ```powershell
     irm https://raw.githubusercontent.com/thorzhu/antigravity-gemini-chan-universe/main/install.ps1 | iex
     ```
2. If copying files manually, copy **only** `plugin.json`, `themes/`, `assets/`, `README.md`, `LICENSE`, and `ASSETS-LICENSE.md` into `~/.gemini/config/plugins/antigravity-gemini-chan-universe` (Windows: `%USERPROFILE%\.gemini\config\plugins\antigravity-gemini-chan-universe`). Do **not** copy `docs/`, `scripts/`, `marketplace/`, or `.git/`.
3. Verify `plugin.json`, `themes/` (32 `.json` files), and `assets/` exist. If `agy` is available, `agy plugin list` should show `antigravity-gemini-chan-universe`.
4. Reply with `[Gemini娘 · 全套星穹宇宙 (Gemini-Chan Universe)](customization://antigravity-gemini-chan-universe)` and tell the user to open **Themes**, click **Apply**, and refresh or restart Antigravity if needed.

</details>

### Option 2: One-line installer

**macOS / Linux:**

```bash
curl -fsSL https://raw.githubusercontent.com/thorzhu/antigravity-gemini-chan-universe/main/install.sh | bash
```

**Windows (PowerShell):**

```powershell
irm https://raw.githubusercontent.com/thorzhu/antigravity-gemini-chan-universe/main/install.ps1 | iex
```

> Uninstall anytime:
> - macOS / Linux: `curl -fsSL https://raw.githubusercontent.com/thorzhu/antigravity-gemini-chan-universe/main/install.sh | bash -s -- --uninstall`
> - Windows PowerShell: `& ([scriptblock]::Create((irm 'https://raw.githubusercontent.com/thorzhu/antigravity-gemini-chan-universe/main/install.ps1'))) -Uninstall`

> To pin a release tag (for example `v0.7.2`), pass `--ref v0.7.2` or download the runtime-only ZIP from [Releases](https://github.com/thorzhu/antigravity-gemini-chan-universe/releases/latest).

## Activate a preset (3 steps)

1. Open **Customizations / Plugins** in Antigravity and select **Gemini娘 · 全套星穹宇宙 (Gemini-Chan Universe)**.
2. Open **Themes** and click **Apply** on any preset.
3. Open **New chat** to preview the Home wallpaper. Switch presets or revert to `Default` anytime under **Settings → Appearance → Preset**.

> Refresh or restart Antigravity if the plugin does not appear immediately.

## Included presets (32/32 full capacity: 17 animated + 15 static)

| Preset ID | Mode | Home wallpaper | Chat & composer-top companion | Reduced motion / battery |
| --- | --- | --- | --- | --- |
| `01-gemini-hologram-dark` | Dark | Holographic radar rings & scanlines (SVG) | Clean corner + 11-frame composer-top Q-chibi runner & holo snow | Native `prefers-reduced-motion` |
| `02-gemini-twin-theater-dark` | Dark | 4-frame chibi sprite theater (SVG) | Clean corner + 11-frame composer-top Q-chibi runner & pixel snow | Native `prefers-reduced-motion` |
| `03a-gemini-day-terrace-light` | Light | `1280×800` 16:10 daylight terrace Animated WebP (`1.55 MiB`, 108f @ 16 fps, ping-pong) | Full-bleed WebP (`opacity: 0.3`) + 11-frame composer-top Q-chibi runner & sakura petals | Use `-static` variant below |
| `03a-gemini-day-terrace-light-static` | Light | Frame-1 still WebP (`52.8 KiB`) | Static corner SVG (`16%`) + prism rail (no composer pet) | Static Home + reduced-motion Chat |
| `03b-gemini-night-observatory-dark` | Dark | **`1280×800` 16:10 11.0s 16 fps continuous DIS loop** (`3.41 MiB`, 176f, `seam=0.96`, `max MAE=1.04`): 3-layer blink + zero double-lash transitions, stargaze + Meteor #1, warm coffee sip nod, blissful `^_^` blush + toe-tap + Meteor #2, live mug-tracking steam | Full-bleed WebP (`opacity: 0.3`) + 11-frame composer-top Q-chibi runner & winter snow | Use `-static` variant below |
| `03b-gemini-night-observatory-dark-static` | Dark | Frame-1 still WebP (`48.4 KiB`) | Static corner SVG (`15%`) + meridian rail (no composer pet) | Static Home + reduced-motion Chat |
| `04-gemini-overclock-dark` | Dark | `1280×720` cosmic stage Animated WebP (`2.97 MiB`, 105f @ 16 fps): nebula, vortex, fireworks, vinyl, ECC+DIS ghost-free loop bridge | Full-bleed WebP (`opacity: 0.22`) + 11-frame composer-top Q-chibi runner & starlight snow | Use `-static` variant below |
| `04-gemini-overclock-dark-static` | Dark | Frame-1 still WebP (`36.7 KiB`) | Static corner SVG (`18%`) + energy conduit rail (no composer pet) | Static Home + reduced-motion Chat |
| `05-gemini-rainy-cafe-dark` | Warm Dark | **`1280×800` 30° overhead café · `8.0s` kawaii 3-act + steam-heart** (`3.68 MiB`, 128f @ 16 fps, `seam=0.56`): 3-layer blink + **3D book flip** + `piku` ear twitch → **regenerated `05_window_gaze` (`cc=0.99587`)** + headlight sweep → **`^_^` rosy blush + cheek-nuzzle + `petan` ears + steam-heart** | Full-bleed WebP (`opacity: 0.28`) + 11-frame Q-chibi runner & warm café bokeh | Use `-static` variant below |
| `05-gemini-rainy-cafe-dark-static` | Warm Dark | Frame-1 still WebP (`68.4 KiB`) | Static WebP (`opacity: 0.18`) + amber rain rail | Static Home + reduced-motion Chat |
| `06-gemini-sunset-train-dark` | Dusk Dark | **`1280×800` 1-pt corridor train · `8.0s` planted stance + `♪ ♫` groove** (`3.57 MiB`, 128f @ 16 fps, `seam=1.71`): **wave shimmer, clouds & passing utility poles**, 8 swaying straps, **rigid headphone cranium + tear-free twin buns + planted stance** + silky breeze → **`^_^` rosy blush + `kashige` tilt + floating `♪ ♫`** | Full-bleed WebP (`opacity: 0.24`) + 11-frame Q-chibi runner & starlight sparkles | Use `-static` variant below |
| `06-gemini-sunset-train-dark-static` | Dusk Dark | Frame-1 still WebP (`79.8 KiB`) | Static WebP (`opacity: 0.16`) + dusk rail | Static Home + reduced-motion Chat |
| `07-gemini-sakura-study-light` | Warm Light | **`1280×800` circular `marumado` · `8.0s` halo-free catch + leg rhythm** (`3.31 MiB`, 128f @ 16 fps, `seam=0.78`): **attentive leg pause** while catching hero petal → **6-petal burst + `^_^` rosy blush + `petan` ears + joyful bouncing leg kicks** (moving wall shadows) | Full-bleed WebP (`opacity: 0.26`) + 11-frame Q-chibi runner & sakura petals | Use `-static` variant below |
| `07-gemini-sakura-study-light-static` | Warm Light | Frame-1 still WebP (`54.3 KiB`) | Static WebP (`opacity: 0.16`) + shoji sakura rail | Static Home + reduced-motion Chat |
| `08-gemini-cyber-rain-dark` | Cyber Dark | **`1152×720` 20° low-angle cyber rooftop · `8.0s` silky storm + constellation** (`3.82 MiB`, 128f @ 16 fps, `seam=1.56`): **parent-tracked sweeping forearm** drawing Gemini constellation + rotating astrolabe HUD + star-wonder gaze & sparkle + silky coat wave → **`^_^` rosy blush + `kashige` smile** | Full-bleed WebP (`opacity: 0.26`) + 11-frame Q-chibi runner & holo particles | Use `-static` variant below |
| `08-gemini-cyber-rain-dark-static` | Cyber Dark | Frame-1 still WebP (`87.1 KiB`) | Static WebP (`opacity: 0.16`) + cyan/magenta rail | Static Home + reduced-motion Chat |
| `09-gemini-morning-bed-light` | Warm Light | **`1280×800` 35° overhead bed · `8.0s` sleepy `"o"` yawn + `C⁰` crossed-calf curl → `u_u` doze + `"z Z"`** (`3.05 MiB`, 128f @ 16 fps, `seam=0.42`) | Full-bleed WebP (`opacity: 0.24`) + 11-frame Q-chibi runner & sakura petals | Use `-static` variant below |
| `09-gemini-morning-bed-light-static` | Warm Light | Frame-1 still WebP (`70.5 KiB`) | Static WebP (`opacity: 0.16`) + peach-rose rail | Static Home + reduced-motion Chat |
| `10-gemini-velvet-boudoir-dark` | Rose-Plum Dark | **`1280×800` fairy-light boudoir · `8.0s` shy fluster + `3×` ribbon fidget → `> <` blush squeeze + soft plushie lift + `//`** (`2.70 MiB`, 128f @ 16 fps, `seam=0.54`) | Full-bleed WebP (`opacity: 0.26`) + 11-frame Q-chibi runner & starlight sparkles | Use `-static` variant below |
| `10-gemini-velvet-boudoir-dark-static` | Rose-Plum Dark | Frame-1 still WebP (`61.2 KiB`) | Static WebP (`opacity: 0.16`) + rose-amber bulb rail | Static Home + reduced-motion Chat |
| `11-gemini-vanity-mirror-dark` | Amber Dark | **`1280×800` champagne vanity · `8.0s` half-lidded alluring smirk + hair sweep → serene close + perfume sparkles** (`3.70 MiB`, 128f @ 16 fps, `seam=0.69`) | Full-bleed WebP (`opacity: 0.25`) + 11-frame Q-chibi runner & warm bokeh | Use `-static` variant below |
| `11-gemini-vanity-mirror-dark-static` | Amber Dark | Frame-1 still WebP (`79.8 KiB`) | Static WebP (`opacity: 0.16`) + champagne chase rail | Static Home + reduced-motion Chat |
| `12-gemini-gamer-canopy-dark` | Canopy Dark | **`1280×800` fully remade neon canopy bed · `8.0s` 2-handed console mash/dual meteors → wide-eyed impish `blep` + pixel-star burst** (`3.80 MiB`, 128f @ 16 fps, `q=68`, `seam=0.63`, `city=0.00`) | Full-bleed WebP (`opacity: 0.27`) + 11-frame Q-chibi runner & holo particles | Use `-static` variant below |
| `12-gemini-gamer-canopy-dark-static` | Canopy Dark | Frame-1 still WebP (`78.7 KiB`) | Static WebP (`opacity: 0.16`) + canopy cyan/pink rail | Static Home + reduced-motion Chat |
| `13-gemini-rose-bubble-bath-light` | Pearl Light | **`1280×800` Parisian clawfoot bath · `8.0s` `"o"` bubble-blow stream → radiant `:D` laugh + prism stars** (`3.29 MiB`, 128f @ 16 fps, `seam=0.57`) | Full-bleed WebP (`opacity: 0.24`) + 11-frame Q-chibi runner & sakura petals | Use `-static` variant below |
| `13-gemini-rose-bubble-bath-light-static` | Pearl Light | Frame-1 still WebP (`96.6 KiB`) | Static WebP (`opacity: 0.16`) + pearl bubble rail | Static Home + reduced-motion Chat |
| `14-gemini-moonlit-onsen-dark` | Emerald Dark | **`1280×800` moonlit hinoki onsen · `8.0s` `"aah"` steamy bliss → moon-gazing wonder + bamboo fireflies (zero ear/bun ghosts)** (`3.60 MiB`, 128f @ 16 fps, `seam=0.94`) | Full-bleed WebP (`opacity: 0.26`) + 11-frame Q-chibi runner & mist snow | Use `-static` variant below |
| `14-gemini-moonlit-onsen-dark-static` | Emerald Dark | Frame-1 still WebP (`69.7 KiB`) | Static WebP (`opacity: 0.16`) + jade steam rail | Static Home + reduced-motion Chat |
| `15-gemini-penthouse-neon-spa-dark` | Neon Dark | **`1280×800` 60th-fl neon spa · `8.0s` cocky smirk → full-glass `yaeba` fang toast + fizz starburst** (`3.62 MiB`, 128f @ 16 fps, `seam=0.65`) | Full-bleed WebP (`opacity: 0.26`) + 11-frame Q-chibi runner & holo particles | Use `-static` variant below |
| `15-gemini-penthouse-neon-spa-dark-static` | Neon Dark | Frame-1 still WebP (`79.1 KiB`) | Static WebP (`opacity: 0.16`) + neon magenta/cyan rail | Static Home + reduced-motion Chat |
| `16-gemini-steamy-mirror-dark` | Dual-Tone Dark | **`1280×800` steamy glass POV · `8.0s` `"caught!"` `"o"` startle jolt → tender gaze + intact fingertip heart glow** (`3.84 MiB`, 128f @ 16 fps, `q=76`, `seam=0.70`) | Full-bleed WebP (`opacity: 0.26`) + 11-frame Q-chibi runner & starlight sparkles | Use `-static` variant below |
| `16-gemini-steamy-mirror-dark-static` | Dual-Tone Dark | Frame-1 still WebP (`67.6 KiB`) | Static WebP (`opacity: 0.16`) + coral/sapphire mist rail | Static Home + reduced-motion Chat |

![17-preset animated Home overview](docs/preview-home.png)

![17-preset animated Chat plus chatColumn overview](docs/preview-chat.png)

## FAQ

- **Why no `npx` installer?** `npx` requires Node.js. A one-sentence Antigravity prompt or a zero-dependency script works out of the box for everyone.
- **Are the scripts safe?** Both [install.sh](install.sh) and [install.ps1](install.ps1) are open source, write **only** to `~/.gemini/config/plugins/antigravity-gemini-chan-universe` (Windows: `%USERPROFILE%\.gemini\config\plugins\antigravity-gemini-chan-universe`), collect no telemetry, and verify archive contents before overwriting. See [SECURITY.md](SECURITY.md).
- **How do I update or uninstall?** Re-run the installer to update (it prints old and new versions). Use `--uninstall` / `-Uninstall` or delete the plugin folder to uninstall, then switch back to `Default`.
- **Download failed or slow?** Grab the runtime-only ZIP (~`53.75 MiB`, 104 files, no source PNGs or docs) from [Releases](https://github.com/thorzhu/antigravity-gemini-chan-universe/releases/latest), extract it to the plugin folder above, and restart Antigravity.

## License & Disclaimer

- **Code, scripts, theme JSONs, and SVG structure/animation code:** [MIT License](LICENSE).
- **Character artwork and video-derived visual assets** (`assets/*.png`, `assets/chibi-frames/*.png`, `assets/*.webp`, raster art embedded inside SVGs, and preview images): [CC BY-NC 4.0](ASSETS-LICENSE.md) (attribution: `Gemini-Chan Universe by thorzhu`, non-commercial use only).
- Character illustrations and animated video assets were created by the project author or generated with AI tools.
- Unofficial community/fan theme, not affiliated with or endorsed by Google. "Gemini" and "Antigravity" are trademarks of their respective owners.

## Contributing

Contributions are welcome, and you can click **Use this template** to build your own character theme:

- [CONTRIBUTING.md](CONTRIBUTING.md)
- [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- [SECURITY.md](SECURITY.md)
- [CHANGELOG.md](CHANGELOG.md)

<details>
<summary>Developer docs (local validation, reproducible builds, color table, layout)</summary>

```bash
git clone https://github.com/thorzhu/antigravity-gemini-chan-universe.git
cd antigravity-gemini-chan-universe
bash install.sh                              # or pwsh -File install.ps1
python3 scripts/validate_plugin.py           # Schema, SVG, WebP, and WCAG AA validator
agy plugin validate --strict .               # Official Antigravity strict validator
python3 scripts/build_release.py             # Deterministic runtime-only ZIP + SHA-256
```

Regenerate artifacts from source:

```bash
python3 scripts/extract_chibi_frames.py      # Clean chroma-key extractor for 2x2 chibi sheets
python3 scripts/rebuild_chibi_sheet.py       # Lossless 4-equal-cell chibi sprite sheet
python3 scripts/build_theme.py               # SVGs, 15 static WebPs, and 32 theme JSONs
python3 scripts/build_column_pets.py         # 17 composer-top 11-frame Q-chibi + ambient particle SVGs
uv run --with pillow --with numpy --with scipy --with opencv-python-headless \
  python3 scripts/build_v2_scenes_live.py    # 8.0s 3-act 2.5D Live2D + rigid limbs + DIS WebPs (05-08)
uv run --with pillow --with numpy --with scipy --with opencv-python-headless \
  python3 scripts/build_bedroom_scenes_live.py # 8.0s 16fps 3-act KyoAni Live2D WebPs (09-12)
uv run --with pillow --with numpy --with scipy --with opencv-python-headless \
  python3 scripts/build_bathroom_scenes_live.py # 8.0s 16fps 3-act KyoAni Live2D WebPs (13-16)
python3 scripts/build_video_wallpapers.py \
  --day-night-video <day-night.mp4> \
  --overclock-video <overclock.mp4>          # Source videos are not distributed in git
uv run --with pillow --with numpy --with opencv-python-headless \
  python3 scripts/upgrade_overclock_home.py --video <overclock.mp4>
                                             # Cosmic stage + ECC/DIS ghost-free loop bridge for 04
uv run --with pillow --with numpy --with scipy --with opencv-python-headless \
  python3 scripts/build_night_observatory_live.py
                                             # 11.0s 16fps continuous DIS Night Observatory loop
```

> `marketplace/marketplace.json` is prepared for future Marketplace submission validation. The `agy` CLI does not currently expose a command to add a custom marketplace directly, so use the install options above.

Read [docs/GUIDE.md](docs/GUIDE.md) ([中文版](docs/GUIDE.zh-CN.md)) for platform boundaries, SVG 3D/SMIL recipes, undistorted `chatColumn` layout, static power-saving presets, and video conversion steps.

After clicking **Use this template** to build your own character theme, scaffold plugin IDs and repo links in one command:

```bash
python3 scripts/init_template.py \
  --name my-char-theme \
  --display-name "My Character Theme" \
  --author your-github-username
```

</details>
