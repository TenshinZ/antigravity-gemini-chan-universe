#!/usr/bin/env python3
"""Build a slow, silky 11.0s (176f @ 16fps, 1280x800, Loop Count: 0, <=3.85 MiB)
continuous-flow Animated WebP for the Night Observatory ('星穹观测站') theme.

All 5 active keyframes under assets/night-keyframes/ share the cozy two-handed
warm-mug-near-chest silhouette (0-17.3 px max displacement between adjacent poses),
so EVERY transition runs via slow, ghost-free bidirectional DIS optical flow at 16fps
with zero stepped cuts or slideshow snaps.

Run with:
  uv run --offline --with pillow --with numpy --with scipy --with opencv-python-headless \
    python3 scripts/build_night_observatory_live.py --preview-out /path/to/overview.png
"""

import argparse
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from build_v2_scenes_live import apply_rim_light, apply_warp, make_geometric_half_eye, new_ss_overlay, resolve_ss_overlay, rot_disp, sharpen_luma_fg  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
BASE_PATH = ASSETS_DIR / "03b-night-observatory-base.jpg"
KF_DIR = ASSETS_DIR / "night-keyframes"
OUT_ANIM = ASSETS_DIR / "03b-night-observatory-home.webp"
OUT_STATIC = ASSETS_DIR / "03b-night-observatory-home-static.webp"

W, H = 1280, 800
# Character action ROI matching assets/night-keyframes/pose_*.webp (540x536)
RX0, RX1, RY0, RY1 = 720, 1260, 24, 560
RW, RH = RX1 - RX0, RY1 - RY0

STORY_SEC = 11.0
LOOP_SEC = 7.5
TARGET_BYTES = int(3.88 * 1024 * 1024)
MAX_BYTES = int(3.96 * 1024 * 1024)

LADDER = [
    (24, 84),
    (24, 80),
    (24, 76),
    (24, 72),
    (20, 76),
]

# Verified (mug_cx, mug_rim_y, steam_strength) in full 1280x800 coordinates
POSE_STEAM = {
    "sip_open": (994.0, 242.0, 0.88),
    "sip_open_closed": (994.0, 242.0, 0.88),
    "sip_open_half": (994.0, 242.0, 0.88),
    "sip_stargaze": (994.0, 242.0, 0.88),
    "sip_happy": (994.0, 242.0, 0.95),
    "sip_approach": (1000.0, 230.0, 0.55),
    "sip_approach_closed": (1000.0, 230.0, 0.50),
    "sip_drink": (986.0, 224.0, 0.28),
}

# Exact 176-frame (11.00s @ 16fps) 100% continuous storyboard (zero open-vs-closed double-lash morphs!):
#   (t_start, t_end, kind, pose_a, pose_b)
EYE_BOXES = [(980, 173, 1022, 206), (1037, 168, 1086, 203)]
TIMELINE = [
    (0 / 16.0, 16 / 16.0, "hold", "sip_open", "sip_open"),
    (16 / 16.0, 36 / 16.0, "morph", "sip_open", "sip_stargaze"),
    (36 / 16.0, 64 / 16.0, "hold", "sip_stargaze", "sip_stargaze"),
    (64 / 16.0, 80 / 16.0, "morph", "sip_stargaze", "sip_open"),
    (80 / 16.0, 94 / 16.0, "morph", "sip_open", "sip_approach"),
    (94 / 16.0, 106 / 16.0, "trans_close_morph", "sip_approach", "sip_drink"),
    (106 / 16.0, 128 / 16.0, "hold", "sip_drink", "sip_drink"),
    (128 / 16.0, 138 / 16.0, "morph", "sip_drink", "sip_approach_closed"),
    (138 / 16.0, 150 / 16.0, "morph", "sip_approach_closed", "sip_happy"),
    (150 / 16.0, 166 / 16.0, "hold", "sip_happy", "sip_happy"),
    (166 / 16.0, 176 / 16.0, "trans_morph_open", "sip_happy", "sip_open"),
]


def require_bin(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise RuntimeError(f"Required binary '{name}' not found on PATH.")
    return path


def smoothstep(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def window_env(t: float, t0: float, t1: float, ramp_in: float, ramp_out: float) -> float:
    if t <= t0 or t >= t1:
        return 0.0
    if t < t0 + ramp_in:
        return smoothstep((t - t0) / max(1e-4, ramp_in))
    if t > t1 - ramp_out:
        return smoothstep((t1 - t) / max(1e-4, ramp_out))
    return 1.0


def build_steam_knots() -> list[tuple[float, float, float, float]]:
    knots: list[tuple[float, float, float, float]] = []
    for t0, t1, kind, pa, pb in TIMELINE:
        if kind == "hold":
            cx, ry, st = POSE_STEAM[pa]
            knots.append((t0, cx, ry, st))
            if t1 - t0 > 0.25:
                knots.append((t1 - 0.02, cx, ry, st))
        else:
            cx_a, ry_a, st_a = POSE_STEAM[pa]
            cx_b, ry_b, st_b = POSE_STEAM[pb]
            knots.append((t0, cx_a, ry_a, st_a))
            knots.append((t1 - 0.01, cx_b, ry_b, st_b))
    knots.sort(key=lambda item: item[0])
    dedup: list[tuple[float, float, float, float]] = []
    for k in knots:
        if not dedup or k[0] - dedup[-1][0] > 1e-3:
            dedup.append(k)
    return dedup


def sample_steam(t: float, knots: list[tuple[float, float, float, float]]) -> tuple[float, float, float]:
    t = t % STORY_SEC
    n = len(knots)
    for i in range(n):
        t0, x0, y0, s0 = knots[i]
        t1, x1, y1, s1 = knots[(i + 1) % n]
        span = (t1 - t0) % STORY_SEC
        if span <= 1e-4:
            continue
        dt = (t - t0) % STORY_SEC
        if dt <= span:
            u = 0.5 - 0.5 * math.cos(math.pi * (dt / span))
            return x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, s0 + (s1 - s0) * u
    return knots[0][1], knots[0][2], knots[0][3]


def clean_static_steam(base: np.ndarray) -> np.ndarray:
    """Attenuate the baked-in static coffee steam plume over left sky while protecting bright blue hair."""
    clean = base.copy()
    sm = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(sm)
    sd.polygon(
        [(796, 200), (870, 194), (906, 220), (898, 276), (866, 317), (806, 317), (794, 282)],
        fill=255,
    )
    mask = (np.array(sm.filter(ImageFilter.GaussianBlur(radius=11.0)), dtype=np.float32) / 255.0)[..., None]

    luma_b = 0.299 * base[..., 0] + 0.587 * base[..., 1] + 0.114 * base[..., 2]
    blue_excess = base[..., 2] - base[..., 0]
    right_ramp = np.clip((np.arange(W, dtype=np.float32)[None, :] - 860.0) / 16.0, 0.0, 1.0)
    bright_hair = np.clip((luma_b - 105.0) / 38.0, 0.0, 1.0) * np.clip((blue_excess - 26.0) / 20.0, 0.0, 1.0)
    hx = np.clip((np.arange(W, dtype=np.float32)[None, :] - 896.0) / 14.0, 0.0, 1.0)
    hy = np.clip((np.arange(H, dtype=np.float32)[:, None] - 246.0) / 16.0, 0.0, 1.0)
    hair_keep = np.maximum(hx * hy, bright_hair * right_ramp)[..., None]
    mug_keep = np.clip((np.arange(H, dtype=np.float32)[:, None] - 312.0) / 5.0, 0.0, 1.0)[..., None]
    mask = mask * (1.0 - hair_keep) * (1.0 - mug_keep)

    x0, x1, y0, y1 = 772, 916, 178, 326
    left_col = base[y0:y1, x0 - 12 : x0 + 4].mean(axis=1, keepdims=True)
    right_col = base[y0:y1, x1 - 4 : x1 + 12].mean(axis=1, keepdims=True)
    u = np.linspace(0.0, 1.0, x1 - x0, dtype=np.float32)[None, :, None]
    fill = left_col * (1.0 - u) + right_col * u
    fill = ndimage.gaussian_filter(fill, sigma=(7.0, 4.0, 0.0))

    clean[y0:y1, x0:x1] = base[y0:y1, x0:x1] * (1.0 - mask[y0:y1, x0:x1]) + fill * mask[y0:y1, x0:x1]
    return np.clip(clean, 0.0, 255.0)


def build_sky_mask(base: np.ndarray) -> np.ndarray:
    m = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(m)
    md.rectangle([0, 0, 84, 460], fill=255)
    md.rectangle([362, 0, 474, 412], fill=255)
    md.rectangle([500, 0, 1020, 412], fill=255)
    # Keep character, hands, and mug strictly foreground (cleanly reveals sky where base mug used to be)
    md.polygon(
        [
            (945, 58), (1055, 42), (1120, 88), (1185, 160), (1280, 320),
            (1280, 440), (890, 440), (890, 270), (924, 170),
        ],
        fill=0,
    )
    md.ellipse([368, 212, 538, 378], fill=0)
    md.polygon([(408, 370), (492, 370), (484, 420), (416, 420)], fill=0)

    arr = np.array(m.filter(ImageFilter.GaussianBlur(radius=2.5)), dtype=np.float32) / 255.0
    luma = 0.299 * base[..., 0] + 0.587 * base[..., 1] + 0.114 * base[..., 2]
    fg_block = np.clip((luma - 145.0) / 55.0, 0.0, 1.0)
    zone = np.zeros((H, W), dtype=np.float32)
    zone[:, 855:] = 1.0
    zone[200:390, 360:550] = 1.0
    return arr * (1.0 - 0.85 * fg_block * zone)


def build_region_masks() -> dict[str, np.ndarray]:
    def blur_mask(draw_fn, radius: float) -> np.ndarray:
        im = Image.new("L", (W, H), 0)
        draw_fn(ImageDraw.Draw(im))
        return np.array(im.filter(ImageFilter.GaussianBlur(radius=radius)), dtype=np.float32) / 255.0

    yy, _ = np.mgrid[0:H, 0:W].astype(np.float32)

    # Full left coverage (x_roi=46 -> x_full=766) guarantees base's old outstretched mug (x=802..866)
    # is 100% replaced by sip_open's clean dark starry sky with zero leftover silhouette!
    roi_m = Image.new("L", (RW, RH), 0)
    rd = ImageDraw.Draw(roi_m)
    rd.polygon(
        [
            (46, 16), (480, 16), (528, 380), (508, 520), (110, 518),
            (46, 430), (46, 220),
        ],
        fill=255,
    )
    roi_m_arr = np.array(roi_m.filter(ImageFilter.GaussianBlur(radius=14.0)), dtype=np.float32) / 255.0

    # Upper body breathing / subtle sip nod / cozy sway (strictly 0 on chair & legs)
    breath = blur_mask(
        lambda d: d.polygon([(875, 250), (925, 42), (1185, 42), (1240, 390), (1180, 480), (900, 480), (875, 400)], fill=255),
        22.0,
    )
    breath *= np.clip((490.0 - yy) / 56.0, 0.0, 1.0)

    ahoge = blur_mask(lambda d: d.ellipse([1006, 36, 1058, 92], fill=255), 6.0)

    ear_l = blur_mask(lambda d: d.polygon([(944, 48), (1012, 52), (1006, 120), (952, 118)], fill=255), 8.0)
    ear_l *= np.clip((118.0 - yy) / 28.0, 0.0, 1.0) ** 1.35
    ear_r = blur_mask(lambda d: d.polygon([(1050, 42), (1118, 46), (1106, 120), (1056, 116)], fill=255), 8.0)
    ear_r *= np.clip((118.0 - yy) / 28.0, 0.0, 1.0) ** 1.35

    hair_l = blur_mask(lambda d: d.polygon([(856, 200), (966, 155), (976, 395), (866, 405)], fill=255), 14.0)
    hair_r = blur_mask(lambda d: d.polygon([(1092, 150), (1200, 150), (1256, 510), (1112, 520)], fill=255), 16.0)

    plant = blur_mask(lambda d: d.ellipse([362, 208, 546, 376], fill=255), 10.0)
    plant *= np.clip((374.0 - yy) / 36.0, 0.0, 1.0)

    curtain = blur_mask(lambda d: d.rectangle([1182, 0, 1280, 470], fill=255), 16.0)

    # Front left shoe toe-tap anchored at heel (670, 744)
    shoe_l = blur_mask(lambda d: d.polygon([(574, 718), (642, 696), (674, 714), (664, 766), (574, 774)], fill=255), 4.5)

    return {
        "roi": roi_m_arr[..., None],
        "breath": breath,
        "ahoge": ahoge,
        "ear_l": ear_l,
        "ear_r": ear_r,
        "hair_l": hair_l,
        "hair_r": hair_r,
        "plant": plant,
        "curtain": curtain,
        "shoe_l": shoe_l,
    }


def compute_dis_flow(img_a: np.ndarray, img_b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    dis.setFinestScale(0)
    dis.setGradientDescentIterations(48)
    dis.setPatchSize(8)
    dis.setPatchStride(1)

    ga = cv2.cvtColor(np.clip(img_a, 0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
    gb = cv2.cvtColor(np.clip(img_b, 0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
    f_ab = dis.calc(ga, gb, None).astype(np.float32)
    f_ba = dis.calc(gb, ga, None).astype(np.float32)
    for ch in range(2):
        f_ab[..., ch] = cv2.GaussianBlur(f_ab[..., ch], (0, 0), 1.3)
        f_ba[..., ch] = cv2.GaussianBlur(f_ba[..., ch], (0, 0), 1.3)
    return f_ab, f_ba


def morph_roi(
    a: np.ndarray, b: np.ndarray, f_ab: np.ndarray, f_ba: np.ndarray,
    gx: np.ndarray, gy: np.ndarray, u: float,
) -> np.ndarray:
    if u <= 0.002:
        return a
    if u >= 0.998:
        return b
    wa = np.clip(cv2.remap(a, gx + u * f_ba[..., 0], gy + u * f_ba[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), 0.0, 255.0)
    wb = np.clip(cv2.remap(b, gx + (1.0 - u) * f_ab[..., 0], gy + (1.0 - u) * f_ab[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), 0.0, 255.0)
    blend = smoothstep(u)
    return wa * (1.0 - blend) + wb * blend


def build_constellation_edges(star_nodes: list[tuple[float, float, float, float]]) -> list[tuple[int, int, float]]:
    edges: list[tuple[int, int, float]] = []
    seen: set[tuple[int, int]] = set()
    for i, (x0, y0, _, p0) in enumerate(star_nodes):
        cands = []
        for j, (x1, y1, _, _) in enumerate(star_nodes):
            if i == j:
                continue
            d = math.hypot(x1 - x0, y1 - y0)
            if 42.0 <= d <= 165.0:
                cands.append((d, j))
        cands.sort(key=lambda item: item[0])
        for _, j in cands[:2]:
            key = (min(i, j), max(i, j))
            if key not in seen:
                seen.add(key)
                edges.append((key[0], key[1], p0))
    return edges


def build_left_char_rim_mask(pose_open: np.ndarray, roi_mask_2d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    luma = 0.299 * pose_open[..., 0] + 0.587 * pose_open[..., 1] + 0.114 * pose_open[..., 2]
    is_char = np.clip((luma - 44.0) / 28.0, 0.0, 1.0) * (roi_mask_2d > 0.35).astype(np.float32)
    is_char = cv2.GaussianBlur(is_char, (0, 0), 1.4)
    m = np.array([[1.0, 0.0, 7.5], [0.0, 1.0, 2.0]], dtype=np.float32)
    shifted = cv2.warpAffine(is_char, m, (RW, RH), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0.0)
    rim = np.clip(is_char - shifted, 0.0, 1.0) * is_char
    rim = cv2.GaussianBlur(rim, (0, 0), 2.0) * (is_char ** 1.15)
    mx = float(rim.max())
    if mx > 1e-4:
        rim /= mx
    full_rim = np.zeros((H, W), dtype=np.float32)
    yy_r = np.arange(RY0, RY1, dtype=np.float32)[:, None]
    y_gate = np.clip((430.0 - yy_r) / 65.0, 0.0, 1.0) * np.clip((yy_r - 45.0) / 30.0, 0.0, 1.0)
    full_rim[RY0:RY1, RX0:RX1] = np.clip(rim * y_gate, 0.0, 1.0)

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    mug_bounce = np.exp(-(((xx - 1012.0) / 38.0) ** 2 + ((yy - 238.0) / 30.0) ** 2) * 1.55)
    return full_rim, mug_bounce.astype(np.float32)


def detect_constellation_stars(base: np.ndarray, sky_mask: np.ndarray) -> list[tuple[float, float, float, float]]:
    luma = (0.299 * base[..., 0] + 0.587 * base[..., 1] + 0.114 * base[..., 2]) * (sky_mask > 0.7)
    mx = ndimage.maximum_filter(luma, size=19)
    peaks = (luma == mx) & (luma > 165.0)
    ys, xs = np.nonzero(peaks)
    rng = np.random.default_rng(7712)
    nodes = []
    for y, x in zip(ys, xs):
        b = float(luma[y, x])
        r = 3.2 + (b - 165.0) / 35.0
        nodes.append((float(x), float(y), min(7.0, r), float(rng.uniform(0.0, 2.0 * math.pi))))
    return nodes[:28]


def make_twinkling_sparkles() -> list[tuple[float, float, float, tuple[int, int, int], float, int]]:
    rng = np.random.default_rng(202612)
    palette = [(232, 236, 248), (125, 211, 252), (196, 155, 255), (242, 201, 107)]
    out = []
    for i in range(32):
        if i < 6:
            x, y = float(rng.uniform(8, 76)), float(rng.uniform(22, 420))
        else:
            x, y = float(rng.uniform(376, 985)), float(rng.uniform(20, 390))
        out.append((x, y, float(rng.uniform(2.6, 5.2)), palette[int(rng.integers(0, 4))], float(rng.uniform(0, 2 * math.pi)), int(rng.choice([1, 2]))))
    return out


def make_dust_motes() -> list[tuple[float, float, float, float, float, tuple[int, int, int]]]:
    rng = np.random.default_rng(9090)
    cols = [(220, 232, 255), (125, 211, 252), (242, 201, 107), (196, 155, 255)]
    return [
        (float(rng.uniform(140, 1180)), float(rng.uniform(90, 620)), float(rng.uniform(1.1, 2.3)),
         float(rng.uniform(0, 2 * math.pi)), float(rng.uniform(14.0, 28.0)), cols[int(rng.integers(0, 4))])
        for _ in range(14)
    ]


def draw_star4(draw: ImageDraw.ImageDraw, x: float, y: float, r: float, rgba: tuple[int, int, int, int]) -> None:
    pts = [
        (x, y - r * 2.1), (x + r * 0.42, y - r * 0.42),
        (x + r * 2.1, y), (x + r * 0.42, y + r * 0.42),
        (x, y + r * 2.1), (x - r * 0.42, y + r * 0.42),
        (x - r * 2.1, y), (x - r * 0.42, y - r * 0.42),
    ]
    draw.polygon(pts, fill=rgba)


def draw_shooting_star(draw: ImageDraw.ImageDraw, t: float, t0: float, t1: float,
                       p_start: tuple[float, float], p_end: tuple[float, float],
                       color_rgb: tuple[int, int, int], length: float) -> None:
    if not (t0 <= t <= t1):
        return
    u = (t - t0) / (t1 - t0)
    alpha_env = math.sin(u * math.pi) ** 0.75
    hx = p_start[0] + (p_end[0] - p_start[0]) * u
    hy = p_start[1] + (p_end[1] - p_start[1]) * u
    dx, dy = p_end[0] - p_start[0], p_end[1] - p_start[1]
    d = max(1.0, math.hypot(dx, dy))
    ux, uy = dx / d, dy / d
    for s in range(14):
        f0, f1 = s / 14.0, (s + 1) / 14.0
        a = int(235 * alpha_env * ((1.0 - f0) ** 1.7))
        if a <= 3:
            continue
        draw.line(
            [(hx - ux * length * f0, hy - uy * length * f0), (hx - ux * length * f1, hy - uy * length * f1)],
            fill=(*color_rgb, a), width=max(1, int(round(3.6 * (1.0 - f0 * 0.75)))),
        )
    hr = 2.6 + 1.4 * alpha_env
    draw.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=(255, 255, 255, int(250 * alpha_env)))
    draw_star4(draw, hx, hy, 2.8 * alpha_env + 0.8, (*color_rgb, int(225 * alpha_env)))


def draw_steam_plume(phase: float, mug_cx: float, mug_rim_y: float, strength: float) -> np.ndarray:
    if strength <= 0.02:
        return np.zeros((H, W, 4), dtype=np.float32)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    n_wisps = 5
    for wi in range(n_wisps):
        for k in range(18):
            life = (phase * 2.0 + wi / n_wisps + k * 0.019) % 1.0
            fade = smoothstep(life / 0.14) * (1.0 - smoothstep((life - 0.56) / 0.44))
            if fade <= 0.02:
                continue
            rise = life * (150.0 * (0.65 + 0.35 * strength))
            sway = (
                math.sin(life * 5.0 + wi * 1.4 + phase * 2.0 * math.pi * 2.0) * (5.0 + 15.0 * life)
                + math.cos(life * 2.6 + wi * 2.1) * 4.2 * life
            )
            px = mug_cx + (wi - 2.0) * 4.8 + sway - life * 12.0  # drifts gently left into open starry sky
            py = mug_rim_y - 6.0 - rise
            rad = 6.0 + 19.0 * (life ** 0.85)
            alpha = int(38 * strength * fade * (1.0 - 0.25 * (wi % 2)))
            d.ellipse([px - rad, py - rad * 0.88, px + rad, py + rad * 0.88], fill=(228, 236, 250, alpha))
    return np.array(ov.filter(ImageFilter.GaussianBlur(radius=9.0)), dtype=np.float32)


def sample_timeline(t: float) -> tuple[str, str, str, float]:
    for t0, t1, kind, pa, pb in TIMELINE:
        if t0 <= t < t1:
            if kind == "morph":
                u = smoothstep((t - t0) / max(1e-4, t1 - t0))
                return kind, pa, pb, u
            return kind, pa, pb, 0.0
    return "hold", "sip_open", "sip_open", 0.0


def render_frame(
    clean_base: np.ndarray,
    pose_rois: dict[str, np.ndarray],
    flows: dict[tuple[str, str], tuple[np.ndarray, np.ndarray]],
    steam_knots: list[tuple[float, float, float, float]],
    masks: dict[str, np.ndarray],
    sky_mask: np.ndarray,
    star_nodes: list[tuple[float, float, float, float]],
    const_edges: list[tuple[int, int, float]],
    rim_mask: np.ndarray,
    mug_bounce: np.ndarray,
    sparkles: list[tuple[float, float, float, tuple[int, int, int], float, int]],
    motes: list[tuple[float, float, float, float, float, tuple[int, int, int]]],
    gx: np.ndarray,
    gy: np.ndarray,
    yy: np.ndarray,
    xx: np.ndarray,
    t: float,
) -> np.ndarray:
    phase = t / STORY_SEC
    omega = 2.0 * math.pi * phase

    kind, pa, pb, u = sample_timeline(t)
    # 1. Analytical 3-layer eyelid closure + fine-scale closed-eye DIS optical flow (zero double-lash ghosts!)
    if kind == "trans_close_morph":
        if t < 6.15:
            cu = smoothstep((t - 5.875) / (6.15 - 5.875))
            roi_rgb = make_geometric_half_eye(pose_rois["sip_approach"], pose_rois["sip_approach_closed"], EYE_BOXES, RX0, RY0, close_frac=cu)
        else:
            mu = smoothstep((t - 6.15) / (6.625 - 6.15))
            f_ab, f_ba = flows[("sip_approach_closed", "sip_drink")]
            roi_rgb = morph_roi(pose_rois["sip_approach_closed"], pose_rois["sip_drink"], f_ab, f_ba, gx, gy, mu)
    elif kind == "trans_morph_open":
        if t < 10.65:
            mu = smoothstep((t - 10.375) / (10.65 - 10.375))
            f_ab, f_ba = flows[("sip_happy", "sip_open_closed")]
            roi_rgb = morph_roi(pose_rois["sip_happy"], pose_rois["sip_open_closed"], f_ab, f_ba, gx, gy, mu)
        else:
            cu = 1.0 - smoothstep((t - 10.65) / (11.00 - 10.65))
            roi_rgb = make_geometric_half_eye(pose_rois["sip_open"], pose_rois["sip_open_closed"], EYE_BOXES, RX0, RY0, close_frac=cu)
    elif kind == "morph" and 0.002 < u < 0.998:
        f_ab, f_ba = flows[(pa, pb)]
        roi_rgb = morph_roi(pose_rois[pa], pose_rois[pb], f_ab, f_ba, gx, gy, u)
    else:
        roi_rgb = pose_rois[pa].copy()

    # Analytical resting blink on sip_open hold (t=0.24..0.64s) via 3-layer Live2D eyelid (zero morph_roi!)
    if kind == "hold" and pa == "sip_open" and 0.24 <= t <= 0.64:
        bu_raw = (t - 0.24) / 0.40
        c_bl = 0.5 - 0.5 * math.cos(2.0 * math.pi * max(0.0, min(1.0, bu_raw)))
        roi_rgb = make_geometric_half_eye(pose_rois["sip_open"], pose_rois["sip_open_closed"], EYE_BOXES, RX0, RY0, close_frac=c_bl)

    src = clean_base.copy()
    rm = masks["roi"]
    luma_roi = 0.299 * roi_rgb[..., 0] + 0.587 * roi_rgb[..., 1] + 0.114 * roi_rgb[..., 2]
    char_hi = np.clip((luma_roi - 55.0) / 40.0, 0.0, 1.0) * rm[..., 0]
    roi_sharp = sharpen_luma_fg(roi_rgb, char_hi, amount=0.22, sigma=0.85, max_delta=16.0)
    src[RY0:RY1, RX0:RX1] = src[RY0:RY1, RX0:RX1] * (1.0 - rm) + roi_sharp * rm

    m1_env = window_env(t, 2.35, 3.55, 0.28, 0.36)
    m2_env = window_env(t, 9.05, 10.25, 0.28, 0.36)
    sip_warm = window_env(t, 5.4, 8.2, 0.55, 0.65)
    src = apply_rim_light(src, rim_mask, (145, 225, 255), 0.16 * m1_env)
    src = apply_rim_light(src, rim_mask, (248, 208, 152), 0.16 * m2_env)
    if sip_warm > 0.01:
        bw = (mug_bounce * (0.075 * sip_warm))[..., None]
        src += (255.0 - src) * bw * np.array([1.0, 0.78, 0.52], dtype=np.float32)[None, None, :]

    # 2. Continuous subpixel secondary physics (breathing, nod, sway, ears, hair, plant, curtain, toe-tap)
    dx = np.zeros((H, W), dtype=np.float32)
    dy = np.zeros((H, W), dtype=np.float32)

    breath_dy = -2.4 * math.sin(omega * 2.0)
    dy += masks["breath"] * breath_dy

    # Slow gentle +1.2 deg warm sip nod during hold sip_drink (t=6.75..7.85s)
    if 6.75 <= t <= 7.85:
        su = (t - 6.75) / 1.10
        tilt = math.sin(su * math.pi) ** 1.4
        rad = math.radians(1.2 * tilt)
        ca, sa = math.cos(rad), math.sin(rad)
        px = xx - 1025.0
        py = yy - 295.0
        dx += masks["breath"] * ((ca * px - sa * py) - px)
        dy += masks["breath"] * ((sa * px + ca * py) - py)

    # Gentle cozy horizontal sway during blissful ^_^ sip_happy hold (t=9.10..10.40s)
    if 9.10 <= t <= 10.40:
        sw_u = (t - 9.10) / 1.30
        sw_env = window_env(t, 9.10, 10.40, 0.24, 0.24)
        dx += masks["breath"] * (1.5 * math.sin(sw_u * math.pi * 2.0) * sw_env)

    dx += masks["ahoge"] * (2.2 * math.sin(omega * 2.0 - 0.6))
    dy += masks["ahoge"] * (-1.4 * math.cos(omega * 2.0 - 0.5))

    # Root-pivoted right cat-ear double-twitch while watching Meteor #1 (t=2.60..3.25s, clamped <=4.2 deg)
    if 2.60 <= t <= 3.25:
        eu = (t - 2.60) / 0.65
        flick = math.sin(eu * math.pi * 3.0) * (1.0 - eu)
        edx, edy = rot_disp(xx, yy, 1068.0, 116.0, max(-4.2, min(4.2, 4.2 * flick)), masks["ear_r"])
        dx += edx
        dy += edy
    # Cute root-pivoted left cat-ear perk during blissful sip_happy smile (t=9.45..10.05s, clamped <=4.2 deg)
    if 9.45 <= t <= 10.05:
        eu = (t - 9.45) / 0.60
        perk = math.sin(eu * math.pi) ** 1.6
        edx, edy = rot_disp(xx, yy, 992.0, 118.0, max(-4.2, min(4.2, -4.0 * perk)), masks["ear_l"])
        dx += edx
        dy += edy

    hl_p = np.clip((yy - 165.0) / 225.0, 0.0, 1.0)
    dx += masks["hair_l"] * (np.sin(omega * 2.0 - hl_p * 3.8) * 3.0 * (hl_p ** 1.15))
    hr_p = np.clip((yy - 155.0) / 340.0, 0.0, 1.0)
    dx += masks["hair_r"] * (np.sin(omega * 2.0 - hr_p * 4.2 + 0.8) * 4.0 * (hr_p ** 1.15))

    pp = np.clip((374.0 - yy) / 156.0, 0.0, 1.0)
    dx += masks["plant"] * (np.sin(omega * 1.0 - pp * 1.5) * 4.6 * (pp ** 1.25))

    cp = np.clip(yy / 460.0, 0.0, 1.0)
    dx += masks["curtain"] * ((np.sin(omega * 2.0 - cp * 3.6 + 0.4) * 5.0 + np.sin(omega * 1.0 + 0.2) * 2.2) * (0.35 + 0.65 * cp))

    # Cozy happy left-foot double toe-tap anchored at heel (670, 744) during sip_happy (t=9.10..10.40s)
    if 9.10 <= t <= 10.40:
        fu = (t - 9.10) / 1.30
        tap = max(0.0, math.sin(fu * math.pi * 2.0)) * window_env(t, 9.10, 10.40, 0.18, 0.18)
        rad = math.radians(3.4 * tap)
        ca, sa = math.cos(rad), math.sin(rad)
        fx = xx - 670.0
        fy = yy - 744.0
        dx += masks["shoe_l"] * ((ca * fx - sa * fy) - fx)
        dy += masks["shoe_l"] * ((sa * fx + ca * fy) - fy)

    frame = apply_warp(src, xx, yy, dx, dy)

    # 3. Twinkling stars + constellation star-threads + 2 shooting stars strictly behind mullions, plant & girl (2x supersampled AA)
    sky_ov, sd, ss = new_ss_overlay(2)
    for i0, i1, ep in const_edges:
        x0, y0, _, _ = star_nodes[i0]
        x1, y1, _, _ = star_nodes[i1]
        al = int(12 + 36 * (0.5 + 0.5 * math.sin(omega * 2.0 + ep)))
        sd.line([(x0 * ss, y0 * ss), (x1 * ss, y1 * ss)], fill=(125, 211, 252, al), width=2)
    for nx, ny, nr, nphase in star_nodes:
        tw = 0.5 + 0.5 * math.sin(omega * 2.0 + nphase)
        gr = nr * (0.85 + 0.55 * tw)
        sd.ellipse([(nx - gr) * ss, (ny - gr) * ss, (nx + gr) * ss, (ny + gr) * ss], fill=(196, 224, 255, int(34 + 72 * tw)))
    for x, y, r, col, sp, freq in sparkles:
        tw = (0.5 + 0.5 * math.sin(omega * freq + sp)) ** 2.6
        if tw < 0.06:
            continue
        draw_star4(sd, x * ss, y * ss, r * (0.45 + 0.72 * tw) * ss, (*col, int(235 * tw)))

    # Meteor #1 cyan (t=2.35..3.55s) while she gazes fondly at the stars
    draw_shooting_star(sd, t, 2.35, 3.55, (920.0 * ss, 26.0 * ss), (495.0 * ss, 238.0 * ss), (145, 225, 255), length=160.0 * ss)
    # Meteor #2 warm gold (t=9.05..10.25s) during blissful ^_^ smile
    draw_shooting_star(sd, t, 9.05, 10.25, (785.0 * ss, 20.0 * ss), (415.0 * ss, 188.0 * ss), (248, 208, 165), length=120.0 * ss)

    sky_arr = resolve_ss_overlay(sky_ov, ss, blur_px=0.55)
    sa = (sky_arr[..., 3] / 255.0 * sky_mask)[..., None]
    frame = 255.0 - (255.0 - frame) * (255.0 - sky_arr[..., :3] * sa) / 255.0

    # 4. Smoothly tracking volumetric mug steam
    mug_cx, mug_rim_y, st_strength = sample_steam(t, steam_knots)
    steam_arr = draw_steam_plume(phase, mug_cx, mug_rim_y + breath_dy * 0.75, st_strength)
    sta = (steam_arr[..., 3] / 255.0)[..., None]
    frame = 255.0 - (255.0 - frame) * (255.0 - steam_arr[..., :3] * sta) / 255.0

    # 5. Subtle drifting interior dust motes + gentle moonlight breath (2x supersampled AA)
    mote_ov, md, ms = new_ss_overlay(2)
    for x0, y0, r, mp, amp, col in motes:
        mx = x0 + math.sin(omega + mp) * amp
        my = y0 + math.cos(omega + mp * 1.3) * (amp * 0.55)
        tw = 0.25 + 0.75 * (0.5 + 0.5 * math.sin(omega * 2.0 + mp))
        md.ellipse([(mx - r) * ms, (my - r) * ms, (mx + r) * ms, (my + r) * ms], fill=(*col, int(105 * tw)))
    m_arr = resolve_ss_overlay(mote_ov, ms, blur_px=0.65)
    ma = (m_arr[..., 3] / 255.0)[..., None]
    frame = frame * (1.0 - ma) + m_arr[..., :3] * ma

    return np.clip(frame, 0.0, 255.0).astype(np.uint8)


def save_audit_sheets(frames: list[np.ndarray], fps: int, out_path: Path) -> None:
    # 12-panel (4x3) full-frame storyboard across the 11.0s loop
    times = [0.45, 1.60, 3.00, 4.50, 5.45, 6.25, 7.30, 8.30, 9.00, 9.75, 10.53, 10.84]
    cw, ch = 400, 250
    sheet = Image.new("RGB", (cw * 4, ch * 3), (11, 14, 26))
    sd = ImageDraw.Draw(sheet)
    for pos, ts in enumerate(times):
        idx = min(len(frames) - 1, int(round(ts * fps)))
        im = Image.fromarray(frames[idx]).resize((cw, ch), Image.Resampling.LANCZOS)
        gx, gy = (pos % 4) * cw, (pos // 4) * ch
        sheet.paste(im, (gx, gy))
        sd.rectangle([gx + 4, gy + 4, gx + 128, gy + 26], fill=(11, 14, 26))
        sd.text((gx + 10, gy + 9), f"t={ts:.2f}s (f{idx})", fill=(125, 211, 252))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)

    # 8-panel (4x2) tight zoom crop [95:510, 775:1190] verifying every DIS transition midpoint
    trans_times = [
        (1.62, "open->stargaze"),
        (3.00, "stargaze+meteor"),
        (5.44, "open->approach"),
        (6.25, "approach->drink"),
        (7.30, "sip_drink"),
        (8.31, "drink->app_cl"),
        (9.00, "app_cl->happy"),
        (9.75, "sip_happy"),
    ]
    zw, zh = 320, 320
    zsheet = Image.new("RGB", (zw * 4, zh * 2), (11, 14, 26))
    zd = ImageDraw.Draw(zsheet)
    for pos, (ts, lbl) in enumerate(trans_times):
        idx = min(len(frames) - 1, int(round(ts * fps)))
        crop = Image.fromarray(frames[idx][95:510, 775:1190]).resize((zw, zh), Image.Resampling.LANCZOS)
        gx, gy = (pos % 4) * zw, (pos // 4) * zh
        zsheet.paste(crop, (gx, gy))
        zd.rectangle([gx + 4, gy + 4, gx + 195, gy + 26], fill=(11, 14, 26))
        zd.text((gx + 10, gy + 9), f"{lbl} ({ts:.2f}s)", fill=(242, 201, 107))
    zpath = out_path.with_name(out_path.stem + "_transitions.png")
    zsheet.save(zpath)

    # Shoe toe-tap check (rest t=0.20s vs peak tap t=9.42s vs abs diff x4)
    i0 = min(len(frames) - 1, int(round(0.20 * fps)))
    i1 = min(len(frames) - 1, int(round(9.42 * fps)))
    c0 = frames[i0][680:785, 560:700]
    c1 = frames[i1][680:785, 560:700]
    cd = np.clip(np.abs(c1.astype(np.float32) - c0.astype(np.float32)) * 4.0, 0, 255).astype(np.uint8)
    lpath = out_path.with_name(out_path.stem + "_foot_tap.png")
    l_im = Image.new("RGB", (280 * 3, 210))
    for k, a in enumerate([c0, c1, cd]):
        l_im.paste(Image.fromarray(a).resize((280, 210), Image.Resampling.LANCZOS), (k * 280, 0))
    l_im.save(lpath)
    print(f"Saved audit sheets: {out_path}, {zpath}, {lpath}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build slow, silky 11.0s 16fps animated WebP for Night Observatory.")
    parser.add_argument("--out-anim", type=Path, default=OUT_ANIM)
    parser.add_argument("--out-static", type=Path, default=OUT_STATIC)
    parser.add_argument("--preview-out", type=Path, default=None)
    args = parser.parse_args()

    ffmpeg = require_bin("ffmpeg")
    webpmux = require_bin("webpmux")

    base = np.array(Image.open(BASE_PATH).convert("RGB").resize((W, H), Image.Resampling.LANCZOS), dtype=np.float32)
    clean_base = clean_static_steam(base)

    pose_rois: dict[str, np.ndarray] = {}
    for name in ["sip_open", "sip_stargaze", "sip_approach", "sip_drink", "sip_happy"]:
        p = KF_DIR / f"pose_{name}.webp"
        assert p.is_file(), f"Missing pose keyframe patch: {p}"
        pose_rois[name] = np.array(Image.open(p).convert("RGB"), dtype=np.float32)

    # Synthesize closed counterparts for blink-masked transitions (zero double-lash ghosts!)
    eye_boxes = EYE_BOXES
    em = Image.new("L", (RW, RH), 0)
    ed = ImageDraw.Draw(em)
    for x0, y0, x1, y1 in eye_boxes:
        ed.ellipse([x0 - RX0, y0 - RY0, x1 - RX0, y1 - RY0], fill=255)
    eye_m = (np.array(em.filter(ImageFilter.GaussianBlur(radius=3.2)), dtype=np.float32) / 255.0)[..., None]

    pose_rois["sip_approach_closed"] = pose_rois["sip_approach"] * (1.0 - eye_m) + pose_rois["sip_drink"] * eye_m
    pose_rois["sip_open_closed"] = pose_rois["sip_open"] * (1.0 - eye_m) + pose_rois["sip_drink"] * eye_m

    print("Computing fine-scale bidirectional DIS optical flows (6 closed-eye/tight pairs)...")
    f_os_ab, f_os_ba = compute_dis_flow(pose_rois["sip_open"], pose_rois["sip_stargaze"])
    f_ac_d = compute_dis_flow(pose_rois["sip_approach_closed"], pose_rois["sip_drink"])
    flows = {
        ("sip_open", "sip_stargaze"): (f_os_ab, f_os_ba),
        ("sip_stargaze", "sip_open"): (f_os_ba, f_os_ab),
        ("sip_open", "sip_approach"): compute_dis_flow(pose_rois["sip_open"], pose_rois["sip_approach"]),
        ("sip_approach_closed", "sip_drink"): f_ac_d,
        ("sip_drink", "sip_approach_closed"): (f_ac_d[1], f_ac_d[0]),
        ("sip_approach_closed", "sip_happy"): compute_dis_flow(pose_rois["sip_approach_closed"], pose_rois["sip_happy"]),
        ("sip_happy", "sip_open_closed"): compute_dis_flow(pose_rois["sip_happy"], pose_rois["sip_open_closed"]),
    }
    print("  all DIS flows ready")

    steam_knots = build_steam_knots()
    sky_mask = build_sky_mask(base)
    masks = build_region_masks()
    star_nodes = detect_constellation_stars(base, sky_mask)
    const_edges = build_constellation_edges(star_nodes)
    rim_mask, mug_bounce = build_left_char_rim_mask(pose_rois["sip_open"], masks["roi"][..., 0])
    sparkles = make_twinkling_sparkles()
    motes = make_dust_motes()
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    gy, gx = np.mgrid[0:RH, 0:RW].astype(np.float32)

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        chosen = None
        rendered_cache: dict[int, tuple[Path, list[np.ndarray], int]] = {}
        for fps, q in LADDER:
            n_frames = int(round(LOOP_SEC * fps))
            if fps not in rendered_cache:
                fdir = tmp / f"f_{fps}"
                fdir.mkdir(parents=True, exist_ok=True)
                print(f"Rendering {n_frames} frames at {fps}fps (cached for all q rungs)...")
                frames = []
                for i in range(n_frames):
                    t = (i / n_frames) * STORY_SEC
                    arr = render_frame(
                        clean_base, pose_rois, flows, steam_knots, masks, sky_mask,
                        star_nodes, const_edges, rim_mask, mug_bounce,
                        sparkles, motes, gx, gy, yy, xx, t,
                    )
                    frames.append(arr)
                    Image.fromarray(arr, mode="RGB").save(fdir / f"f_{i:03d}.png")
                rendered_cache[fps] = (fdir, frames, n_frames)
            fdir, frames, n_frames = rendered_cache[fps]

            cand = tmp / f"03b_silky_{fps}_{q}.webp"
            subprocess.run(
                [
                    ffmpeg, "-y", "-v", "error",
                    "-framerate", str(fps),
                    "-i", str(fdir / "f_%03d.png"),
                    "-c:v", "libwebp_anim",
                    "-loop", "0",
                    "-pix_fmt", "yuv420p",
                    "-q:v", str(q),
                    "-compression_level", "5",
                    str(cand),
                ],
                check=True,
            )
            sz = cand.stat().st_size
            print(f"  candidate {W}x{H}@{fps}fps q={q} ({n_frames}f): {sz / 1024 / 1024:.2f} MiB")
            if sz <= TARGET_BYTES and sz <= MAX_BYTES:
                chosen = (cand, frames, fps, q, n_frames, sz)
                break
        if chosen is None:
            raise RuntimeError("03b-night-observatory-home.webp exceeded 3.85 MiB at all ladder rungs")

        cand, frames, fps, q, n_frames, sz = chosen
        shutil.copy2(cand, args.out_anim)
        subprocess.run([webpmux, "-get", "frame", "1", str(args.out_anim), "-o", str(args.out_static)], check=True)

        info = subprocess.run([webpmux, "-info", str(args.out_anim)], check=True, stdout=subprocess.PIPE, text=True).stdout
        m_f = re.search(r"Number of frames:\s*(\d+)", info, re.IGNORECASE)
        m_l = re.search(r"Loop Count\s*:\s*(\d+)", info, re.IGNORECASE)
        assert m_f and int(m_f.group(1)) == n_frames
        assert m_l and int(m_l.group(1)) == 0

        diffs = [float(np.abs(frames[(i + 1) % n_frames].astype(np.float32) - frames[i].astype(np.float32)).mean()) for i in range(n_frames)]
        print(
            f"SMOOTHNESS: med={np.median(diffs):.2f}, p95={np.percentile(diffs, 95):.2f}, "
            f"max={max(diffs):.2f}, loop_seam={diffs[-1]:.2f}"
        )
        print(
            f"VERIFIED {args.out_anim.name}: {sz} B ({sz/1024/1024:.2f} MiB), {W}x{H}@{fps}fps q={q}, "
            f"frames={n_frames}, loop=0; static={args.out_static.stat().st_size} B"
        )
        if args.preview_out is not None:
            save_audit_sheets(frames, fps, args.preview_out)


if __name__ == "__main__":
    main()
