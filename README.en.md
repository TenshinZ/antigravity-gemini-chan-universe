# Gemini-Chan Universe (Gemini娘 · 全套星穹宇宙)

[中文](README.md) | English

[![CI](https://github.com/thorzhu/antigravity-gemini-chan-universe/actions/workflows/ci.yml/badge.svg)](https://github.com/thorzhu/antigravity-gemini-chan-universe/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/thorzhu/antigravity-gemini-chan-universe)](https://github.com/thorzhu/antigravity-gemini-chan-universe/releases/latest)
[![Code License: MIT](https://img.shields.io/badge/code-MIT-5561E0.svg)](LICENSE)
[![Assets License: CC BY-NC 4.0](https://img.shields.io/badge/assets-CC%20BY--NC%204.0-FF66A8.svg)](ASSETS-LICENSE.md)

An open-source animated UI theme plugin for Google Antigravity (**32 / 32 Full-Capacity Edition · v0.8.1**): **17 full-bleed Animated WebP presets plus 15 static power-saving variants**, featuring upgraded `30 fps` Kling 4.5 Preview takes for `01`/`02`, ghost-free looping 2.5D Live2D / continuous optical-flow Home wallpapers (`03b`/`05–16`), **150-frame `30 fps` transparent sitting typing pets** in Chat (with `prefers-reduced-motion` static fallback), and unobstructed WCAG AA high-contrast code views.

> Tested with: Antigravity desktop app `2.42.0` / `agy` CLI `1.5.30` · 🌐 [Try all 32 presets live](https://thorzhu.github.io/antigravity-gemini-chan-universe/) · 📖 [Authoring Guide (EN)](docs/GUIDE.md) / [中文](docs/GUIDE.zh-CN.md)

## Live previews

All 17 ghost-free looping Animated WebP wallpapers play directly on GitHub:

| Hologram Command Pod (Dark · 30fps) | Twin Theater Micro-World (Dark · 30fps) | Overclock Rhythm Pod (Dark) |
| --- | --- | --- |
| ![Hologram Animated WebP](assets/01-hologram-home.webp) | ![Twin Theater Animated WebP](assets/02-twin-theater-home.webp) | ![Overclock Animated WebP](assets/04-overclock-home.webp) |

| Day Terrace (Light) | Night Observatory (Dark) | Rainy Cafe Overhead (Warm Dark) |
| --- | --- | --- |
| ![Day Terrace Animated WebP](assets/03a-day-terrace-home.webp) | ![Night Observatory Animated WebP](assets/03b-night-observatory-home.webp) | ![Rainy Cafe Animated WebP](assets/05-rainy-cafe-home.webp) |

| Sunset Coastal Train (Dusk Dark) | Sakura Marumado Study (Warm Light) | Cyber Rain Rooftop (Cyber Dark) |
| --- | --- | --- |
| ![Sunset Train Animated WebP](assets/06-sunset-train-home.webp) | ![Sakura Study Animated WebP](assets/07-sakura-study-home.webp) | ![Cyber Rain Animated WebP](assets/08-cyber-rain-home.webp) |

| Morning Sunlight Bed (Warm Light) | Velvet Rose Boudoir (Rose-Plum Dark) | Champagne Vanity Mirror (Amber Dark) |
| --- | --- | --- |
| ![Morning Bed Animated WebP](assets/09-morning-bed-home.webp) | ![Velvet Boudoir Animated WebP](assets/10-velvet-boudoir-home.webp) | ![Vanity Mirror Animated WebP](assets/11-vanity-mirror-home.webp) |

| Starry Canopy Daybed (Canopy Dark) | Rose Bubble Bath (Pearl Light) | Moonlit Hinoki Onsen (Emerald Dark) |
| --- | --- | --- |
| ![Gamer Canopy Animated WebP](assets/12-gamer-canopy-home.webp) | ![Rose Bubble Bath Animated WebP](assets/13-rose-bubble-bath-home.webp) | ![Moonlit Onsen Animated WebP](assets/14-moonlit-onsen-home.webp) |

| Penthouse Neon Spa (Neon Dark) | Steamy Glass Heart-Trace (Dual-Tone Dark) |  |
| --- | --- | --- |
| ![Penthouse Neon Spa Animated WebP](assets/15-penthouse-neon-spa-home.webp) | ![Steamy Mirror Animated WebP](assets/16-steamy-mirror-home.webp) |  |

## Install

**No Git and no Node.js / `npx` required.** Pick either option below.

### Option 1 (Recommended): Ask Antigravity to install it

Copy the prompt below and paste it directly into an Antigravity chat:

```text
Please install the Antigravity theme plugin from https://github.com/thorzhu/antigravity-gemini-chan-universe :
follow the repository README's standard install instructions (install only plugin.json, themes/, assets/*.svg and *.webp, README.md, LICENSE, and ASSETS-LICENSE.md),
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
2. If copying files manually, copy **only** `plugin.json`, `themes/` (32 `.json` files), top-level runtime `assets/*.svg` and `assets/*.webp` (68 files; skip `*.png`, `*-base.jpg`, `chibi-frames/`, and `*-keyframes/`), `README.md`, `LICENSE`, and `ASSETS-LICENSE.md` (104 files total) into `~/.gemini/config/plugins/antigravity-gemini-chan-universe` (Windows: `%USERPROFILE%\.gemini\config\plugins\antigravity-gemini-chan-universe`). Do **not** copy `docs/`, `scripts/`, `marketplace/`, or `.git/`.
3. Verify `plugin.json`, `themes/` (32 `.json` files), and `assets/` (68 `.svg`/`.webp` files) exist. If `agy` is available, `agy plugin list` should show `antigravity-gemini-chan-universe`.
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

> To pin a release tag (for example `v0.8.1`), pass `--ref v0.8.1` (Windows: `-Ref v0.8.1`) or download the runtime-only ZIP from [Releases](https://github.com/thorzhu/antigravity-gemini-chan-universe/releases/latest).

## Activate a preset (3 steps)

1. Open **Customizations / Plugins** in Antigravity and select **Gemini娘 · 全套星穹宇宙 (Gemini-Chan Universe)**.
2. Open **Themes** and click **Apply** on any preset.
3. Open **New chat** to preview the Home wallpaper. Switch presets or revert to `Default` anytime under **Settings → Appearance → Preset**.

> Refresh or restart Antigravity if the plugin does not appear immediately.

## Included presets (32/32 full capacity: 17 animated + 15 static)

| Preset ID | Mode | Home wallpaper | Chat & composer-top companion | Reduced motion / battery |
| --- | --- | --- | --- | --- |
| `01-gemini-hologram-dark` | Dark | `1280×800` `6.0s` full-body star-cradling Animated WebP (`3.92 MiB`, 180f @ 30 fps, Kling 4.5 + RIFE 4.6) | Full-bleed WebP (`opacity: 0.24`) + 150-frame `30 fps` transparent typing pet & holo snow | Pet freezes via `prefers-reduced-motion`; WebP Home loops |
| `02-gemini-twin-theater-dark` | Dark | `1280×800` `6.0s` twin star-toss relay Animated WebP (`3.54 MiB`, 180f @ 30 fps, Kling 4.5 + RIFE 4.6) | Full-bleed WebP (`opacity: 0.24`) + 150-frame `30 fps` transparent typing pet & pixel snow | Pet freezes via `prefers-reduced-motion`; WebP Home loops |
| `03a-gemini-day-terrace-light` | Light | `1280×800` daylight terrace Animated WebP (`1.55 MiB`, 108f @ 16 fps, ping-pong) | Full-bleed WebP (`opacity: 0.3`) + 150-frame `30 fps` typing pet & sakura petals | Use `-static` variant below |
| `03a-gemini-day-terrace-light-static` | Light | Frame-1 still WebP (`52.8 KiB`) | Static corner SVG (`16%`) + prism rail (no composer pet) | Static Home + reduced-motion Chat |
| `03b-gemini-night-observatory-dark` | Dark | `1280×800` `11.0s` continuous optical-flow loop (`3.50 MiB`, 176f @ 16 fps): gentle blink, stargaze + Meteor #1, coffee sip nod, blissful `^_^` blush + toe-tap + Meteor #2, live mug steam | Full-bleed WebP (`opacity: 0.3`) + 150-frame `30 fps` typing pet & winter snow | Use `-static` variant below |
| `03b-gemini-night-observatory-dark-static` | Dark | Frame-1 still WebP (`48.7 KiB`) | Static corner SVG (`15%`) + meridian rail (no composer pet) | Static Home + reduced-motion Chat |
| `04-gemini-overclock-dark` | Dark | `1280×720` cosmic stage Animated WebP (`2.97 MiB`, 105f @ 16 fps): nebula, vortex, fireworks & vinyl | Full-bleed WebP (`opacity: 0.22`) + 150-frame `30 fps` typing pet & starlight snow | Use `-static` variant below |
| `04-gemini-overclock-dark-static` | Dark | Frame-1 still WebP (`36.7 KiB`) | Static corner SVG (`18%`) + energy conduit rail (no composer pet) | Static Home + reduced-motion Chat |
| `05-gemini-rainy-cafe-dark` | Warm Dark | `1280×800` 30° overhead café · `8.0s` (`3.45 MiB`, 128f @ 16 fps): blink & ear twitch → window gaze & headlight sweep → `^_^` blush cheek-nuzzle & steam-heart | Full-bleed WebP (`opacity: 0.28`) + 150-frame `30 fps` typing pet & warm café bokeh | Use `-static` variant below |
| `05-gemini-rainy-cafe-dark-static` | Warm Dark | Frame-1 still WebP (`69.3 KiB`) | Static WebP (`opacity: 0.18`) + amber rain rail | Static Home + reduced-motion Chat |
| `06-gemini-sunset-train-dark` | Dusk Dark | `1280×800` 1-pt corridor train · `8.0s` (`3.47 MiB`, 128f @ 16 fps): wave shimmer, clouds, passing utility poles, 8 swaying straps & silky breeze → `^_^` tilt + floating `♪ ♫` | Full-bleed WebP (`opacity: 0.24`) + 150-frame `30 fps` typing pet & starlight sparkles | Use `-static` variant below |
| `06-gemini-sunset-train-dark-static` | Dusk Dark | Frame-1 still WebP (`80.9 KiB`) | Static WebP (`opacity: 0.16`) + dusk rail | Static Home + reduced-motion Chat |
| `07-gemini-sakura-study-light` | Warm Light | `1280×800` circular `marumado` · `8.0s` (`3.09 MiB`, 128f @ 16 fps): attentive petal catch → 6-petal swirl, `^_^` blush & gentle knee-below sway | Full-bleed WebP (`opacity: 0.26`) + 150-frame `30 fps` typing pet & sakura petals | Use `-static` variant below |
| `07-gemini-sakura-study-light-static` | Warm Light | Frame-1 still WebP (`55.3 KiB`) | Static WebP (`opacity: 0.16`) + shoji sakura rail | Static Home + reduced-motion Chat |
| `08-gemini-cyber-rain-dark` | Cyber Dark | `1280×800` 20° low-angle cyber rooftop · `8.0s` (`3.53 MiB`, 128f @ 16 fps): sweeping fingertip draws Gemini constellation & astrolabe HUD, coat wave → `^_^` smile | Full-bleed WebP (`opacity: 0.26`) + 150-frame `30 fps` typing pet & holo particles | Use `-static` variant below |
| `08-gemini-cyber-rain-dark-static` | Cyber Dark | Frame-1 still WebP (`102.4 KiB`) | Static WebP (`opacity: 0.16`) + cyan/magenta rail | Static Home + reduced-motion Chat |
| `09-gemini-morning-bed-light` | Warm Light | `1280×800` 35° overhead bed · `8.0s` (`2.83 MiB`, 128f @ 16 fps): sleepy `"o"` yawn & stretch → `u_u` doze + floating `"z Z"` | Full-bleed WebP (`opacity: 0.24`) + 150-frame `30 fps` typing pet & sakura petals | Use `-static` variant below |
| `09-gemini-morning-bed-light-static` | Warm Light | Frame-1 still WebP (`73.2 KiB`) | Static WebP (`opacity: 0.16`) + peach-rose rail | Static Home + reduced-motion Chat |
| `10-gemini-velvet-boudoir-dark` | Rose-Plum Dark | `1280×800` fairy-light boudoir · `8.0s` (`2.56 MiB`, 128f @ 16 fps): shy fluster & ribbon fidget → `> <` blush plushie squeeze & `//` | Full-bleed WebP (`opacity: 0.26`) + 150-frame `30 fps` typing pet & starlight sparkles | Use `-static` variant below |
| `10-gemini-velvet-boudoir-dark-static` | Rose-Plum Dark | Frame-1 still WebP (`62.6 KiB`) | Static WebP (`opacity: 0.16`) + rose-amber bulb rail | Static Home + reduced-motion Chat |
| `11-gemini-vanity-mirror-dark` | Amber Dark | `1280×800` champagne vanity · `8.0s` (`3.38 MiB`, 128f @ 16 fps): half-lidded smirk & hair sweep → serene close + perfume sparkles | Full-bleed WebP (`opacity: 0.25`) + 150-frame `30 fps` typing pet & warm bokeh | Use `-static` variant below |
| `11-gemini-vanity-mirror-dark-static` | Amber Dark | Frame-1 still WebP (`79.7 KiB`) | Static WebP (`opacity: 0.16`) + champagne chase rail | Static Home + reduced-motion Chat |
| `12-gemini-gamer-canopy-dark` | Canopy Dark | `1280×800` neon canopy bed · `8.0s` (`3.68 MiB`, 128f @ 16 fps): 2-handed console mash & dual meteors → wide-eyed impish `blep` & pixel-star burst | Full-bleed WebP (`opacity: 0.27`) + 150-frame `30 fps` typing pet & holo particles | Use `-static` variant below |
| `12-gemini-gamer-canopy-dark-static` | Canopy Dark | Frame-1 still WebP (`83.9 KiB`) | Static WebP (`opacity: 0.16`) + canopy cyan/pink rail | Static Home + reduced-motion Chat |
| `13-gemini-rose-bubble-bath-light` | Pearl Light | `1280×800` Parisian clawfoot bath · `8.0s` (`3.01 MiB`, 128f @ 16 fps): `"o"` bubble-blow stream → radiant `:D` laugh + prism stars | Full-bleed WebP (`opacity: 0.24`) + 150-frame `30 fps` typing pet & sakura petals | Use `-static` variant below |
| `13-gemini-rose-bubble-bath-light-static` | Pearl Light | Frame-1 still WebP (`97.4 KiB`) | Static WebP (`opacity: 0.16`) + pearl bubble rail | Static Home + reduced-motion Chat |
| `14-gemini-moonlit-onsen-dark` | Emerald Dark | `1280×800` moonlit hinoki onsen · `8.0s` (`3.29 MiB`, 128f @ 16 fps): `"aah"` steamy bliss → moon-gazing wonder + bamboo fireflies | Full-bleed WebP (`opacity: 0.26`) + 150-frame `30 fps` typing pet & mist snow | Use `-static` variant below |
| `14-gemini-moonlit-onsen-dark-static` | Emerald Dark | Frame-1 still WebP (`70.9 KiB`) | Static WebP (`opacity: 0.16`) + jade steam rail | Static Home + reduced-motion Chat |
| `15-gemini-penthouse-neon-spa-dark` | Neon Dark | `1280×800` 60th-fl neon spa · `8.0s` (`3.64 MiB`, 128f @ 16 fps): cocky smirk → full-glass `yaeba` fang toast + soft rim glint | Full-bleed WebP (`opacity: 0.26`) + 150-frame `30 fps` typing pet & holo particles | Use `-static` variant below |
| `15-gemini-penthouse-neon-spa-dark-static` | Neon Dark | Frame-1 still WebP (`87.4 KiB`) | Static WebP (`opacity: 0.16`) + neon magenta/cyan rail | Static Home + reduced-motion Chat |
| `16-gemini-steamy-mirror-dark` | Dual-Tone Dark | `1280×800` steamy glass POV · `8.0s` (`3.40 MiB`, 128f @ 16 fps): `"caught!"` `"o"` startle jolt → tender gaze + fingertip heart glow | Full-bleed WebP (`opacity: 0.26`) + 150-frame `30 fps` typing pet & starlight sparkles | Use `-static` variant below |
| `16-gemini-steamy-mirror-dark-static` | Dual-Tone Dark | Frame-1 still WebP (`68.6 KiB`) | Static WebP (`opacity: 0.16`) + coral/sapphire mist rail | Static Home + reduced-motion Chat |

![17-preset animated Home overview](docs/preview-home.png)

![17-preset animated Chat plus chatColumn overview](docs/preview-chat.png)

## FAQ

- **Why no `npx` installer?** `npx` requires Node.js. A one-sentence Antigravity prompt or a zero-dependency script works out of the box for everyone.
- **Are the scripts safe?** Both [install.sh](install.sh) and [install.ps1](install.ps1) are open source, write **only** to `~/.gemini/config/plugins/antigravity-gemini-chan-universe` (Windows: `%USERPROFILE%\.gemini\config\plugins\antigravity-gemini-chan-universe`), copy only the 104 runtime files (skipping source images, scripts, and docs), collect no telemetry, and verify archive contents before overwriting. See [SECURITY.md](SECURITY.md).
- **What about reduced motion or laptop battery life?** All 17 composer-top pets and rail SVGs honor `prefers-reduced-motion: reduce` natively (pets switch automatically to `pet-still.webp`). Because Animated WebP frames are not paused by CSS media queries, all 15 `03a`–`16` scenes include paired `-static` power-saving presets selectable in **Themes** (`01`/`02` have no `-static` variants due to the `32`-preset plugin cap).
- **How do I update or uninstall?** Re-run the installer to update (it prints old and new versions). Use `--uninstall` / `-Uninstall` or delete the plugin folder to uninstall, then switch back to `Default`.
- **Download failed or slow?** Grab the runtime-only ZIP (~`62–64 MiB`, 104 files, no source PNGs or docs) from [Releases](https://github.com/thorzhu/antigravity-gemini-chan-universe/releases/latest), extract it to the plugin folder above, and restart Antigravity.

## License & Disclaimer

- **Code, scripts, theme JSONs, and SVG structure/animation code:** [MIT License](LICENSE).
- **Character artwork and video-derived visual assets** (`assets/*.png`, `assets/chibi-frames/*.png`, `assets/chibi-frames/*.webp`, `assets/*.webp`, raster art embedded inside SVGs, and preview images): [CC BY-NC 4.0](ASSETS-LICENSE.md) (attribution: `Gemini-Chan Universe by thorzhu`, non-commercial use only).
- Character illustrations and animated video assets were created by the project author or generated with AI tools; `01`/`02` Home takes and the sitting typing pet used Kling 4.5 Preview with local [RIFE 4.6](https://github.com/nihui/rife-ncnn-vulkan/releases/tag/20221029) interpolation.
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
python3 scripts/validate_plugin.py           # Schema, 0-orphan check, SVG, WebP, and WCAG AA validator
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
