#!/usr/bin/env python3
"""Build silky 8.0s (128f @ 16fps / 112f @ 14fps, <=3.94 MiB, Loop Count: 0)
KyoAni 3-act 2.5D Live2D + independent rigid child limb sprites + AI keyframe DIS
optical-flow + root-pivoted kemonomimi physics & soulful facial micro-acting
WebPs for the 4-theme Bedroom Series (09-12):
  - 09-morning-bed-home.webp     (Warm Light: raised white-stockinged calves kicking playfully
                                  with cast duvet shadows, wink kf1, ^_^ blush cheek-nuzzle kf2,
                                  rising teacup steam-heart, golden morning dust motes)
  - 10-velvet-boudoir-home.webp  (Rose-Plum Dark: gentle stocking-ribbon tug forearm + plushie
                                  cuddle squeeze, teasing smile kf1, ^_^ blush kashige kf2,
                                  auto-detected amber fairy-light breathing & crescent moon glow)
  - 11-vanity-mirror-home.webp   (Amber Dark: graceful raised hair-tuck forearm synced with
                                  silky hair/chiffon robe wave, shy sidelong glance kf1, ^_^ kf2,
                                  auto-detected chasing brass vanity bulb shimmer & perfume glints)
  - 12-gamer-canopy-home.webp    (Canopy Dark: handheld console glow bounce + rising pixel-stars
                                  & hearts, cheeky wink kf1, ^_^ triumphant smile kf2, shooting
                                  star across starry bay window, canopy fairy-light shimmer)

Reuses core KyoAni engine helpers from scripts/build_v2_scenes_live.py without modifying it.
Reads ONLY repo-contained assets/09..12-*-base.jpg and assets/v3-keyframes/*.webp.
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

# Ensure sibling import works when invoked directly
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import build_v2_scenes_live as v2  # noqa: E402

ROOT = v2.ROOT
ASSETS_DIR = v2.ASSETS_DIR
KF_DIR = ASSETS_DIR / "v3-keyframes"

W, H = v2.W, v2.H
STORY_SEC = v2.STORY_SEC
LOOP_SEC = v2.LOOP_SEC
TARGET_BYTES = v2.TARGET_BYTES
MAX_BYTES = v2.MAX_BYTES
LADDER = v2.LADDER
TIMELINE = v2.TIMELINE

SCENES = ["09", "10", "11", "12"]

# Pixel-verified ROI boxes, keyframe stems, and eye ovals (1280x800, cross-checked against kf_align_audit.png)
CHAR_CONFIGS = {
    "09": {
        "roi": (150, 565, 50, 460),
        "kf1": "09_morning_wink",
        "kf2": "09_morning_smile",
        "eyes": [(276, 274, 342, 336), (364, 256, 430, 322)],
        "zoom": (235, 470, 96, 390),
        "prop_zoom": (685, 925, 76, 365),
    },
    "10": {
        "roi": (680, 1100, 20, 440),
        "kf1": "10_velvet_tease",
        "kf2": "10_velvet_smile",
        "eyes": [(812, 202, 876, 260), (890, 194, 954, 252)],
        "zoom": (760, 990, 48, 325),
        "prop_zoom": (720, 1020, 430, 680),
    },
    "11": {
        "roi": (650, 1080, 60, 480),
        "kf1": "11_vanity_glance",
        "kf2": "11_vanity_smile",
        "eyes": [(756, 224, 818, 286), (844, 226, 906, 288)],
        "zoom": (715, 965, 74, 355),
        "prop_zoom": (645, 790, 265, 535),
    },
    "12": {
        "roi": (120, 520, 40, 440),
        "kf1": "12_canopy_wink",
        "kf2": "12_canopy_smile",
        "eyes": [(260, 226, 322, 284), (332, 238, 390, 296)],
        "zoom": (220, 448, 86, 355),
        "prop_zoom": (360, 560, 320, 480),
    },
}

FACE_RIGS = {
    "09": {
        "ear_l": {"box": (206, 114, 290, 210), "root": (264.0, 184.0)},
        "ear_r": {"box": (382, 108, 456, 200), "root": (410.0, 178.0)},
        "ahoge": {"box": (292, 74, 356, 148), "root": (320.0, 138.0)},
        "irises": [(310.0, 308.0, 16.0), (398.0, 292.0, 16.0)],
        "brows": [(284, 254, 332, 276), (370, 240, 420, 260)],
        "cheeks": [(304.0, 336.0, 24.0, 14.0), (402.0, 324.0, 24.0, 14.0)],
    },
    "10": {
        "ear_l": {"box": (764, 58, 836, 140), "root": (812.0, 122.0)},
        "ear_r": {"box": (908, 46, 976, 134), "root": (932.0, 118.0)},
        "ahoge": {"box": (824, 34, 884, 102), "root": (856.0, 96.0)},
        "irises": [(844.0, 232.0, 15.0), (922.0, 224.0, 15.0)],
        "brows": [(820, 184, 862, 204), (898, 174, 942, 196)],
        "cheeks": [(840.0, 258.0, 23.0, 13.0), (924.0, 252.0, 23.0, 13.0)],
    },
    "11": {
        "ear_l": {"box": (744, 86, 816, 174), "root": (790.0, 154.0)},
        "ear_r": {"box": (894, 88, 974, 176), "root": (926.0, 154.0)},
        "ahoge": {"box": (826, 56, 892, 134), "root": (856.0, 124.0)},
        "irises": [(786.0, 256.0, 15.0), (874.0, 258.0, 15.0)],
        "brows": [(764, 206, 808, 226), (852, 206, 896, 228)],
        "cheeks": [(786.0, 284.0, 23.0, 13.0), (876.0, 286.0, 23.0, 13.0)],
    },
    "12": {
        "ear_l": {"box": (232, 92, 304, 174), "root": (282.0, 158.0)},
        "ear_r": {"box": (368, 104, 434, 184), "root": (390.0, 168.0)},
        "ahoge": {"box": (320, 88, 376, 148), "root": (346.0, 140.0)},
        "irises": [(290.0, 256.0, 14.0), (360.0, 268.0, 14.0)],
        "brows": [(270, 210, 312, 228), (344, 222, 386, 240)],
        "cheeks": [(284.0, 282.0, 22.0, 13.0), (362.0, 294.0, 22.0, 13.0)],
    },
}


def build_face_micro_data(key: str, fg_base: np.ndarray) -> dict:
    """Build tight kemonomimi/iris/brow/cheek masks using Bedroom FACE_RIGS."""
    cfg = FACE_RIGS[key]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    ear_l_m = v2.ellipse_mask(cfg["ear_l"]["box"], blur=5.0)
    ear_r_m = v2.ellipse_mask(cfg["ear_r"]["box"], blur=5.0)
    ahoge_m = v2.ellipse_mask(cfg["ahoge"]["box"], blur=5.0)

    luma = 0.299 * fg_base[..., 0] + 0.587 * fg_base[..., 1] + 0.114 * fg_base[..., 2]
    iris_field = np.zeros((H, W), dtype=np.float32)
    sparkle_field = np.zeros((H, W), dtype=np.float32)
    glint_dots: list[tuple[float, float, float]] = []
    for ix, iy, r in cfg["irises"]:
        d2 = (xx - ix) ** 2 + (yy - iy) ** 2
        sig = r * 0.65
        iris_field = np.maximum(iris_field, np.exp(-d2 / (2.0 * sig * sig)))
        in_r = (d2 <= (r * 1.05) ** 2).astype(np.float32)
        hi = np.clip((luma - 205.0) / 42.0, 0.0, 1.0) * in_r
        sparkle_field = np.maximum(sparkle_field, cv2.GaussianBlur(hi, (0, 0), 0.9))
        glint_dots.append((ix - r * 0.30, iy - r * 0.28, max(1.1, r * 0.11)))

    brow_m = np.zeros((H, W), dtype=np.float32)
    for bx0, by0, bx1, by1 in cfg["brows"]:
        brow_m = np.maximum(brow_m, v2.ellipse_mask((bx0, by0, bx1, by1), blur=4.0))

    all_x = [c[0] for c in cfg["irises"]] + [c[0] for c in cfg["cheeks"]] + [b[0] for b in cfg["brows"]] + [b[2] for b in cfg["brows"]]
    all_y = [c[1] for c in cfg["irises"]] + [c[1] for c in cfg["cheeks"]] + [b[1] for b in cfg["brows"]] + [b[3] for b in cfg["brows"]]
    fx0 = max(0, int(min(all_x) - 36))
    fx1 = min(W, int(max(all_x) + 36))
    fy0 = max(0, int(min(all_y) - 24))
    fy1 = min(H, int(max(all_y) + 28))

    cheek_m = np.zeros((H, W), dtype=np.float32)
    for cx, cy, rx, ry in cfg["cheeks"]:
        d2 = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
        cheek_m = np.maximum(cheek_m, np.exp(-d2 * 1.55))

    return {
        "ear_l_m": ear_l_m,
        "ear_l_root": cfg["ear_l"]["root"],
        "ear_r_m": ear_r_m,
        "ear_r_root": cfg["ear_r"]["root"],
        "ahoge_m": ahoge_m,
        "ahoge_root": cfg["ahoge"]["root"],
        "iris_sub": iris_field[fy0:fy1, fx0:fx1],
        "sparkle_sub": sparkle_field[fy0:fy1, fx0:fx1],
        "brow_sub": brow_m[fy0:fy1, fx0:fx1],
        "cheek_sub": cheek_m[fy0:fy1, fx0:fx1],
        "fbox": (fx0, fx1, fy0, fy1),
        "glint_dots": glint_dots,
    }


def build_char_rig(key: str, clean_base: np.ndarray) -> dict:
    cfg = CHAR_CONFIGS[key]
    rx0, rx1, ry0, ry1 = cfg["roi"]
    rw, rh = rx1 - rx0, ry1 - ry0

    p1 = KF_DIR / f"{cfg['kf1']}.webp"
    p2 = KF_DIR / f"{cfg['kf2']}.webp"
    assert p1.is_file() and p2.is_file(), f"Missing keyframes for scene {key}: {p1}, {p2}"

    roi_base = clean_base[ry0:ry1, rx0:rx1].copy()
    roi_kf1 = v2.load_keyframe_roi(p1, roi_base, rw, rh)
    roi_kf2 = v2.load_keyframe_roi(p2, roi_base, rw, rh)

    em = Image.new("L", (rw, rh), 0)
    ed = ImageDraw.Draw(em)
    for x0, y0, x1, y1 in cfg["eyes"]:
        ed.ellipse([x0 - rx0, y0 - ry0, x1 - rx0, y1 - ry0], fill=255)
    eye_m = (np.array(em.filter(ImageFilter.GaussianBlur(radius=3.5)), dtype=np.float32) / 255.0)[..., None]

    roi_closed = roi_base * (1.0 - eye_m) + roi_kf2 * eye_m
    roi_half = roi_base * (1.0 - eye_m * 0.52) + roi_kf2 * (eye_m * 0.52)

    poses = {"base": roi_base, "half": roi_half, "closed": roi_closed, "kf1": roi_kf1, "kf2": roi_kf2}
    print(f"[{key}] Computing bidirectional DIS flows ({rw}x{rh})...")
    f_b1_ab, f_b1_ba = v2.compute_dis_flow(roi_base, roi_kf1)
    f_b2_ab, f_b2_ba = v2.compute_dis_flow(roi_base, roi_kf2)
    f_bh_ab, f_bh_ba = v2.compute_dis_flow(roi_base, roi_half)
    f_hc_ab, f_hc_ba = v2.compute_dis_flow(roi_half, roi_closed)
    f_2h_ab, f_2h_ba = v2.compute_dis_flow(roi_kf2, roi_half)
    flows = {
        ("base", "kf1"): (f_b1_ab, f_b1_ba),
        ("kf1", "base"): (f_b1_ba, f_b1_ab),
        ("base", "kf2"): (f_b2_ab, f_b2_ba),
        ("kf2", "base"): (f_b2_ba, f_b2_ab),
        ("base", "half"): (f_bh_ab, f_bh_ba),
        ("half", "base"): (f_bh_ba, f_bh_ab),
        ("half", "closed"): (f_hc_ab, f_hc_ba),
        ("closed", "half"): (f_hc_ba, f_hc_ab),
        ("kf2", "half"): (f_2h_ab, f_2h_ba),
        ("half", "kf2"): (f_2h_ba, f_2h_ab),
    }

    rm = Image.new("L", (rw, rh), 0)
    ImageDraw.Draw(rm).rectangle([14, 14, rw - 14, rh - 14], fill=255)
    roi_alpha = (np.array(rm.filter(ImageFilter.GaussianBlur(radius=14.0)), dtype=np.float32) / 255.0)[..., None]
    gy, gx = np.mgrid[0:rh, 0:rw].astype(np.float32)
    return {
        "roi": (rx0, rx1, ry0, ry1),
        "poses": poses,
        "flows": flows,
        "alpha": roi_alpha,
        "gx": gx,
        "gy": gy,
        "zoom": cfg["zoom"],
        "prop_zoom": cfg["prop_zoom"],
    }


def detect_bright_bulbs(
    rgb: np.ndarray,
    region_mask: np.ndarray,
    luma_thresh: float = 215.0,
    min_area: int = 12,
    max_area: int = 650,
    max_count: int = 24,
) -> list[tuple[float, float, float]]:
    """Auto-detect exact warm glowing bulb centers so halos lock pixel-dead-center."""
    luma = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    warm = rgb[..., 0] - rgb[..., 2]
    bw = ((luma > luma_thresh) & (warm > 18.0) & (region_mask > 0.5)).astype(np.uint8)
    bw = cv2.morphologyEx(bw, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    num, _, stats, centroids = cv2.connectedComponentsWithStats(bw)
    bulbs: list[tuple[float, float, float]] = []
    for i in range(1, num):
        area = int(stats[i, cv2.CC_STAT_AREA])
        if min_area <= area <= max_area:
            cx, cy = float(centroids[i][0]), float(centroids[i][1])
            r = max(14.0, min(34.0, math.sqrt(area) * 1.9))
            bulbs.append((cx, cy, r))
    bulbs.sort(key=lambda b: (b[0], b[1]))
    return bulbs[:max_count]


def draw_pixel_heart(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, rgba: tuple[int, int, int, int]) -> None:
    pts = []
    for k in range(28):
        th = (k / 28.0) * 2.0 * math.pi
        hx = 16.0 * (math.sin(th) ** 3)
        hy = -(13.0 * math.cos(th) - 5.0 * math.cos(2.0 * th) - 2.0 * math.cos(3.0 * th) - math.cos(4.0 * th))
        pts.append((cx + (hx / 16.0) * r, cy + (hy / 16.0) * r))
    draw.polygon(pts, fill=rgba)


def draw_tinted_heart(
    buf: np.ndarray,
    cx: float,
    cy: float,
    size: float,
    angle: float,
    alpha_f: float,
    fill_rgb: tuple[int, int, int] = (255, 165, 198),
    line_rgb: tuple[int, int, int] = (255, 224, 236),
) -> None:
    if alpha_f <= 0.02:
        return
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    ca, sa = math.cos(angle), math.sin(angle)
    pts = []
    for k in range(36):
        th = (k / 36.0) * 2.0 * math.pi
        hx = 16.0 * (math.sin(th) ** 3)
        hy = -(13.0 * math.cos(th) - 5.0 * math.cos(2.0 * th) - 2.0 * math.cos(3.0 * th) - math.cos(4.0 * th))
        sx = (hx / 16.0) * size
        sy = (hy / 16.0) * size
        pts.append((cx + sx * ca - sy * sa, cy + sx * sa + sy * ca))
    d.polygon(pts, fill=(*fill_rgb, int(92 * alpha_f)))
    d.line(pts + [pts[0]], fill=(*line_rgb, int(152 * alpha_f)), width=2)
    arr = np.array(ov.filter(ImageFilter.GaussianBlur(radius=1.8)), dtype=np.float32)
    a = arr[..., 3:4] / 255.0
    buf[:] = buf * (1.0 - a) + arr[..., :3] * a


def make_soft_ellipse_field(box: tuple[float, float, float, float], blur: float = 16.0) -> np.ndarray:
    return v2.ellipse_mask(box, blur=blur)


# =============================================================================
# Scene 09: Morning Sunlight Cozy Bed (Light) — Raised Kicking White-Stockinged
#           Calves, Wink kf1, ^_^ Blush Cheek-Nuzzle kf2 & Teacup Steam-Heart
# =============================================================================

def build_morning_state(base: np.ndarray, build_rig: bool = True) -> dict:
    # Full silhouette enclosing head, twin buns, cardigan, pink shorts & BOTH raised calves
    char_poly = [[
        (292, 74), (356, 78), (370, 128), (434, 108), (456, 154), (496, 168), (512, 224),
        (482, 266), (522, 314), (602, 290), (674, 304), (736, 266), (728, 174), (734, 92),
        (768, 86), (788, 134), (786, 172), (836, 114), (888, 106), (904, 136), (870, 176),
        (826, 206), (886, 268), (918, 326), (888, 376), (812, 408), (748, 434), (694, 474),
        (618, 520), (546, 560), (470, 610), (382, 622), (288, 598), (222, 570), (226, 488),
        (194, 444), (224, 358), (206, 282), (206, 186), (222, 122), (274, 132),
    ]]
    force_fg = [
        [(235, 135), (455, 135), (495, 380), (470, 565), (255, 560), (230, 350)],
        [(565, 305), (710, 305), (725, 445), (565, 465)],
        # Front raised leg (foot left ~736,92 down-right to knee ~886,320)
        [(740, 94), (766, 94), (782, 152), (866, 288), (898, 320), (856, 336), (776, 198)],
        # Back raised leg (foot right ~872,116 down-left to knee ~730,295)
        [(882, 118), (898, 132), (854, 174), (768, 266), (744, 240), (826, 156)],
    ]
    force_bg = [
        [(540, 60), (720, 60), (720, 225), (540, 225)],
        [(915, 80), (1180, 80), (1180, 360), (915, 360)],
        # Tiny pure duvet gap right between crossed calves (narrowed to avoid clipping leg!)
        [(776, 200), (798, 200), (794, 224), (772, 224)],
    ]
    fg_alpha, bg_clean, fg_base = v2.extract_fg_bg(
        base, char_poly, force_fg_polys=force_fg, force_bg_polys=force_bg,
        erode_px=4, dilate_px=5, inpaint_dilate_px=6, soften_interior_sigma=1.6,
    )

    # Extract two independent rigid raised calves above the knees (clean separation on sunlit duvet!)
    leg_back_poly = [(726, 270), (776, 224), (826, 150), (886, 108), (906, 132), (874, 176), (824, 212), (766, 304)]
    leg_front_poly = [(732, 92), (770, 88), (788, 138), (794, 186), (882, 290), (906, 328), (856, 336), (766, 206), (726, 152)]
    leg_back_rgb, leg_back_a = v2.extract_sublayer_rgba(fg_base, fg_alpha, leg_back_poly, feather=2.2)
    leg_front_rgb, leg_front_a = v2.extract_sublayer_rgba(fg_base, fg_alpha, leg_front_poly, feather=2.2)

    # Softly remove both raised calves from main body so they swing independently without ghosting
    leg_cut = np.clip(
        v2.poly_mask([(720, 84), (912, 84), (912, 286), (812, 286), (720, 260)], blur=4.0),
        0.0, 1.0,
    )
    body_alpha = np.clip(fg_alpha * (1.0 - leg_cut), 0.0, 1.0)

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    bed_shadow_mask = v2.poly_mask([(620, 220), (1040, 220), (1040, 560), (620, 560)], blur=10.0)
    upper_w = np.clip((580.0 - yy) / 60.0, 0.0, 1.0)
    torso_w = v2.poly_mask([(190, 560), (225, 180), (540, 180), (595, 560)], blur=22.0) * upper_w
    head_w = v2.ellipse_mask((220, 110, 495, 395), blur=16.0)
    hair_r = v2.poly_mask([(420, 230), (610, 260), (600, 515), (415, 515)], blur=18.0) * upper_w
    hair_l = v2.poly_mask([(180, 250), (275, 250), (275, 500), (175, 500)], blur=14.0) * upper_w

    # Sunbeam rays streaming diagonally from upper-right lace curtains (confined to right half!)
    proj = (xx - 1020.0) * (-0.78) + (yy - 80.0) * 0.62
    perp = (xx - 1020.0) * 0.62 + (yy - 80.0) * 0.78
    ray1 = np.exp(-((perp + 20.0) / 88.0) ** 2) * np.clip((proj + 60.0) / 140.0, 0.0, 1.0) * np.clip((640.0 - proj) / 240.0, 0.0, 1.0)
    ray2 = np.exp(-((perp - 145.0) / 72.0) ** 2) * np.clip((proj - 10.0) / 140.0, 0.0, 1.0) * np.clip((580.0 - proj) / 220.0, 0.0, 1.0)
    window_zone = v2.poly_mask([(740, 0), (1280, 0), (1280, 480), (830, 480)], blur=28.0)

    rng = np.random.default_rng(9090)
    motes = [(float(rng.uniform(760, 1230)), float(rng.uniform(30, 430)), float(rng.uniform(1.6, 3.6)), float(rng.uniform(0, 2 * math.pi)), float(rng.uniform(12, 26))) for _ in range(22)]
    steam_wisps = [(656.0 + float(rng.uniform(-10, 10)), float(rng.uniform(0, 1)), float(rng.uniform(4.5, 9.5))) for _ in range(7)]

    return {
        "clean": fg_base,
        "bg_clean": bg_clean,
        "fg_alpha": fg_alpha,
        "body_alpha": body_alpha,
        "face_micro": build_face_micro_data("09", fg_base),
        "leg_back": (leg_back_rgb, leg_back_a),
        "leg_front": (leg_front_rgb, leg_front_a),
        "bed_shadow_mask": bed_shadow_mask,
        "rig": build_char_rig("09", fg_base) if build_rig else None,
        "torso_w": torso_w,
        "head_w": head_w,
        "hair_r": hair_r,
        "hair_l": hair_l,
        "sunbeams": np.clip(ray1 + 0.72 * ray2, 0.0, 1.0) * window_zone,
        "motes": motes,
        "steam_wisps": steam_wisps,
    }


def render_morning_frame(st: dict, xx: np.ndarray, yy: np.ndarray, phase: float) -> np.ndarray:
    t = phase * STORY_SEC
    ang = 2.0 * math.pi * phase
    br = v2.organic_breath(phase)
    wink_env = v2.spring_pose(t, 1.55, 5.20, 0.65, 0.70, overshoot=0.06)
    smile_env = v2.spring_pose(t, 5.45, 9.15, 0.60, 0.70, overshoot=0.08)

    buf = st["bg_clean"].copy()

    # Soft teacup steam wisps rising from nightstand cup (656, 76)
    ov_st = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(ov_st)
    for sx0, off, sr in st["steam_wisps"]:
        u = (phase * 2.0 + off) % 1.0
        px = sx0 + math.sin(u * 2.5 * math.pi + off * 6.0) * 8.0
        py = 76.0 - u * 54.0
        fade = v2.smoothstep(u / 0.22) * (1.0 - v2.smoothstep((u - 0.58) / 0.42))
        sd.ellipse([px - sr, py - sr * 1.15, px + sr, py + sr * 1.15], fill=(255, 250, 245, int(92 * fade)))
    st_arr = np.array(ov_st.filter(ImageFilter.GaussianBlur(radius=3.0)), dtype=np.float32)
    sa = st_arr[..., 3:4] / 255.0
    buf = buf * (1.0 - sa) + st_arr[..., :3] * sa

    # Main character with expression + soulful face micro-acting BEFORE rigid warp
    fg_rgb = v2.composite_char(st["clean"], st["rig"], t) if st["rig"] is not None else st["clean"]
    open_w = v2.eyes_open_weight(t)
    # In Act II wink, viewer's right eye is closed so keep subtle left-eye sparkle gated cleanly
    fg_rgb = v2.apply_face_micro_acting(
        fg_rgb,
        st["face_micro"],
        open_w=open_w * (1.0 - 0.45 * wink_env),
        gaze_dx=0.8 * wink_env,
        gaze_dy=-0.7 * wink_env,
        sparkle_str=0.38 + 0.62 * (1.0 - smile_env),
        brow_lift_px=1.6 * max(wink_env, smile_env),
        blush_str=0.07 * wink_env + 0.16 * smile_env,
    )

    torso_deg = math.sin(ang) * 1.1 + 1.4 * smile_env
    dx, dy = v2.rot_disp(xx, yy, 360.0, 480.0, torso_deg, st["torso_w"])
    dy += st["torso_w"] * (-2.6 * br)

    head_deg = math.sin(ang + 0.5) * 1.6 - 3.6 * wink_env + 4.4 * smile_env
    hdx, hdy = v2.rot_disp(xx, yy, 345.0, 388.0, head_deg, st["head_w"])
    dx += hdx
    dy += hdy

    # Root-pivoted kemonomimi (curious piku twitch during wink + petan happy droop on ^_^) + ahoge wag
    tw_l = v2.piku_ear_twitch(t, 1.95)
    tw_r = v2.piku_ear_twitch(t, 5.15)
    ear_l_deg = -7.2 * tw_l - 6.8 * smile_env
    ear_r_deg = 6.5 * tw_r + 6.8 * smile_env
    ahoge_deg = math.sin(ang) * 4.8 + 11.0 * smile_env * math.sin(ang * 2.0) - 4.0 * wink_env
    dx, dy = v2.add_kemonomimi_disp(dx, dy, xx, yy, st["face_micro"], ear_l_deg, ear_r_deg, ahoge_deg)

    # Silky hair wave flowing through her ice-blue-lavender tips
    dx += st["hair_r"] * v2.silky_wave(yy, ang, 240.0, 260.0, 9.5 + 4.0 * smile_env, secondary_amp=0.25)
    dx += st["hair_l"] * v2.silky_wave(yy, ang + 0.8, 250.0, 230.0, 5.5, secondary_amp=0.20)

    buf = v2.warp_and_composite(buf, fg_rgb, st["body_alpha"], xx, yy, dx, dy)

    # Independent playfully kicking white-stockinged lower legs (calm Act I -> playful pause -> joyful kicks!)
    pause_env = v2.window_env(t, 1.70, 3.80, 0.45, 0.45)
    kick_env = v2.spring_pose(t, 5.40, 9.15, 0.55, 0.65, overshoot=0.05)
    leg_amp = 6.5 * (1.0 - pause_env) + 2.4 * pause_env + 3.2 * kick_env
    th = 2.0 * ang
    back_deg = (math.sin(th + math.pi) + 0.16 * math.sin(2.0 * (th + math.pi))) * leg_amp
    front_deg = (math.sin(th) + 0.16 * math.sin(2.0 * th)) * leg_amp

    lb_rgb, lb_a = st["leg_back"]
    lf_rgb, lf_a = st["leg_front"]
    buf = v2.render_rigid_sublayer(
        buf, lb_rgb, lb_a, 742.0, 286.0, back_deg,
        shadow_offset=(16.0, 26.0), shadow_mask=st["bed_shadow_mask"],
        shadow_color=(168, 134, 118), shadow_strength=0.14,
    )
    buf = v2.render_rigid_sublayer(
        buf, lf_rgb, lf_a, 876.0, 316.0, front_deg,
        shadow_offset=(14.0, 22.0), shadow_mask=st["bed_shadow_mask"],
        shadow_color=(168, 134, 118), shadow_strength=0.16,
    )

    # Warm golden morning sunbeam breathing + floating dust motes (masked to right window corridor)
    beam_str = 6.5 + 8.5 * (0.5 + 0.5 * math.sin(ang)) + 4.0 * smile_env
    buf[..., 0] += st["sunbeams"] * beam_str * 1.00
    buf[..., 1] += st["sunbeams"] * beam_str * 0.90
    buf[..., 2] += st["sunbeams"] * beam_str * 0.68

    ov_fg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fd = ImageDraw.Draw(ov_fg)
    for mx, my, mr, mph, amp in st["motes"]:
        px = mx + math.sin(ang + mph) * amp
        py = my - math.cos(ang + mph * 0.7) * amp * 0.45
        al = int(122 * (0.35 + 0.65 * (0.5 + 0.5 * math.sin(2.0 * ang + mph))))
        fd.ellipse([px - mr, py - mr, px + mr, py + mr], fill=(255, 246, 214, al))
    fg_arr = np.array(ov_fg, dtype=np.float32)
    fa = fg_arr[..., 3:4] / 255.0
    buf = buf * (1.0 - fa) + fg_arr[..., :3] * fa

    # Delicate peach-rose floating heart in Act III ^_^ smile
    if 5.7 <= t <= 9.2:
        u = (t - 5.7) / 3.5
        hx = 482.0 + math.sin(u * math.pi * 2.0) * 14.0
        hy = 186.0 - u * 72.0
        ha = v2.smoothstep(u / 0.18) * (1.0 - v2.smoothstep((u - 0.72) / 0.28))
        draw_tinted_heart(buf, hx, hy, 15.0 + 4.0 * u, math.sin(u * math.pi * 2.0) * 0.16, ha, (255, 132, 168), (255, 224, 232))

    return np.clip(buf, 0, 255).astype(np.uint8)


# =============================================================================
# Scene 10: Velvet Rose Fairy-Light Boudoir (Dark) — Ribbon-Tugging Hand,
#           Plushie Squeeze, Auto-Detected Fairy Bulbs & Crescent Moon Glow
# =============================================================================

def build_velvet_state(base: np.ndarray, build_rig: bool = True) -> dict:
    char_poly = [[
        (824, 34), (886, 42), (904, 80), (948, 46), (980, 96), (1026, 134), (1022, 198),
        (992, 230), (1048, 290), (1092, 392), (1108, 496), (1048, 558), (1038, 636),
        (1148, 682), (1170, 718), (1030, 748), (942, 799), (664, 799), (642, 728),
        (658, 678), (748, 632), (636, 628), (648, 594), (722, 588), (734, 536),
        (730, 444), (740, 366), (788, 354), (802, 286), (776, 208), (764, 130), (778, 62),
    ]]
    force_fg = [
        [(775, 110), (975, 110), (1028, 380), (1008, 620), (758, 600), (752, 360)],
        [(858, 560), (948, 560), (948, 638), (858, 638)],
    ]
    force_bg = [
        [(180, 30), (590, 30), (590, 430), (180, 430)],
        [(1050, 30), (1270, 30), (1270, 290), (1050, 290)],
    ]
    fg_alpha, bg_clean, fg_base = v2.extract_fg_bg(
        base, char_poly, force_fg_polys=force_fg, force_bg_polys=force_bg,
        erode_px=4, dilate_px=5, inpaint_dilate_px=5, soften_interior_sigma=1.5,
    )

    # Rigid forearm/hand gently fidgeting the white lace stocking ribbon cuff
    arm_tug_poly = [(854, 564), (924, 540), (986, 480), (1016, 498), (998, 548), (938, 616), (866, 634)]
    arm_rgb, arm_a = v2.extract_sublayer_rgba(fg_base, fg_alpha, arm_tug_poly, feather=4.5)
    arm_cut = v2.poly_mask([(852, 562), (928, 538), (992, 482), (1008, 504), (988, 550), (936, 616), (864, 632)], blur=4.0)
    body_alpha = np.clip(fg_alpha * (1.0 - arm_cut * 0.85), 0.0, 1.0)

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    torso_w = v2.poly_mask([(740, 620), (775, 250), (1040, 250), (1065, 620)], blur=22.0)
    head_w = v2.ellipse_mask((765, 78, 998, 308), blur=16.0)
    hair_r = v2.poly_mask([(952, 195), (1120, 225), (1128, 560), (955, 560)], blur=18.0)
    plush_w = v2.ellipse_mask((732, 354, 898, 558), blur=14.0)

    # Auto-detect exact warm fairy-light bulbs across upper headboard/wall
    garland_zone = v2.poly_mask([(645, 25), (1280, 25), (1280, 310), (645, 310)], blur=2.0)
    bulbs = detect_bright_bulbs(base, garland_zone, luma_thresh=206.0, min_area=8, max_area=420, max_count=22)

    rng = np.random.default_rng(1010)
    motes = [(float(rng.uniform(210, 560)), float(rng.uniform(55, 420)), float(rng.uniform(2.0, 4.8)), float(rng.uniform(0, 2 * math.pi))) for _ in range(14)]

    return {
        "clean": fg_base,
        "bg_clean": bg_clean,
        "fg_alpha": fg_alpha,
        "body_alpha": body_alpha,
        "face_micro": build_face_micro_data("10", fg_base),
        "arm_tug": (arm_rgb, arm_a),
        "rig": build_char_rig("10", fg_base) if build_rig else None,
        "torso_w": torso_w,
        "head_w": head_w,
        "hair_r": hair_r,
        "plush_w": plush_w,
        "bulbs": bulbs,
        "motes": motes,
    }


def render_velvet_frame(st: dict, xx: np.ndarray, yy: np.ndarray, phase: float) -> np.ndarray:
    t = phase * STORY_SEC
    ang = 2.0 * math.pi * phase
    br = v2.organic_breath(phase)
    tease_env = v2.spring_pose(t, 1.55, 5.20, 0.65, 0.72, overshoot=0.06)
    smile_env = v2.spring_pose(t, 5.45, 9.15, 0.60, 0.72, overshoot=0.08)

    buf = st["bg_clean"].copy()

    # Subtle crescent-moon bedside lamp halo pulse on far-left edge (18, 496)
    moon_pulse = 0.08 + 0.09 * (0.5 + 0.5 * math.sin(ang))
    v2.add_radial_glow(buf, xx, yy, 18.0, 496.0, 74.0, 74.0, (255, 212, 132), moon_pulse)

    # Window warm fairy bokeh shimmer (confined to window x=210..560)
    ov_bg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(ov_bg)
    for mx, my, mr, mph in st["motes"]:
        px = mx + math.sin(ang + mph) * 9.0
        py = my - math.cos(ang + mph) * 6.0
        al = int(85 * (0.35 + 0.65 * (0.5 + 0.5 * math.sin(2.0 * ang + mph))))
        bd.ellipse([px - mr, py - mr, px + mr, py + mr], fill=(255, 218, 172, al))
    bg_arr = np.array(ov_bg.filter(ImageFilter.GaussianBlur(radius=1.2)), dtype=np.float32)
    ba = bg_arr[..., 3:4] / 255.0
    buf = buf * (1.0 - ba) + bg_arr[..., :3] * ba

    # Asynchronous warm fairy-light bulb breathing along headboard/wall
    for idx, (bx, by, br_r) in enumerate(st["bulbs"]):
        tw = 0.05 + 0.14 * (0.5 + 0.5 * math.sin(2.0 * ang + idx * 0.9))
        v2.add_radial_glow(buf, xx, yy, bx, by, br_r, br_r, (255, 206, 132), tw)

    fg_rgb = v2.composite_char(st["clean"], st["rig"], t) if st["rig"] is not None else st["clean"]
    open_w = v2.eyes_open_weight(t)
    fg_rgb = v2.apply_face_micro_acting(
        fg_rgb,
        st["face_micro"],
        open_w=open_w,
        gaze_dx=-1.4 * tease_env,
        gaze_dy=-0.9 * tease_env,
        sparkle_str=0.40 + 0.60 * tease_env,
        brow_lift_px=1.5 * max(tease_env, smile_env),
        blush_str=0.08 * tease_env + 0.17 * smile_env,
    )

    torso_deg = math.sin(ang) * 1.1 - 1.5 * tease_env + 1.4 * smile_env
    dx, dy = v2.rot_disp(xx, yy, 900.0, 560.0, torso_deg, st["torso_w"])
    dy += st["torso_w"] * (-2.6 * br)

    # Cozy cat-plushie cuddle micro-squeeze synced to breath + Act III smile
    squeeze = 0.5 + 0.5 * math.sin(ang) + 0.7 * smile_env
    dx += st["plush_w"] * (2.6 * squeeze)
    dy += st["plush_w"] * (-2.4 * squeeze)

    head_deg = math.sin(ang + 0.4) * 2.0 + 4.4 * tease_env - 6.2 * smile_env
    hdx, hdy = v2.rot_disp(xx, yy, 892.0, 300.0, head_deg, st["head_w"])
    dx += hdx
    dy += hdy

    tw_l = v2.piku_ear_twitch(t, 2.15)
    tw_r = v2.piku_ear_twitch(t, 4.90)
    ear_l_deg = -7.6 * tw_l - 7.8 * smile_env
    ear_r_deg = 8.2 * tw_r + 7.8 * smile_env
    ahoge_deg = math.sin(ang) * 5.8 + 13.0 * smile_env * math.sin(ang * 2.0) - 4.5 * tease_env
    dx, dy = v2.add_kemonomimi_disp(dx, dy, xx, yy, st["face_micro"], ear_l_deg, ear_r_deg, ahoge_deg)

    dx += st["hair_r"] * v2.silky_wave(yy, ang, 210.0, 250.0, 14.0 + 6.5 * smile_env, secondary_amp=0.28)

    buf = v2.warp_and_composite(buf, fg_rgb, st["body_alpha"], xx, yy, dx, dy)

    # Delicate stocking-ribbon fidget forearm (rigid pivot at elbow)
    tug_deg = 4.2 * math.sin(ang) + 5.8 * tease_env * math.sin(ang * 2.0) - 2.2 * smile_env
    ar_rgb, ar_a = st["arm_tug"]
    buf = v2.render_rigid_sublayer(buf, ar_rgb, ar_a, 992.0, 502.0, tug_deg)

    # Soft floating rose-gold hearts & fairy sparkles in Act III
    if 5.65 <= t <= 9.2:
        u = (t - 5.65) / 3.55
        hx = 738.0 + math.sin(u * math.pi * 2.0) * 16.0
        hy = 185.0 - u * 70.0
        ha = v2.smoothstep(u / 0.18) * (1.0 - v2.smoothstep((u - 0.70) / 0.30))
        draw_tinted_heart(buf, hx, hy, 15.5 + 3.5 * u, math.sin(u * math.pi * 2.0) * 0.18, ha, (255, 130, 178), (255, 224, 240))
        ov_sp = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(ov_sp)
        v2.draw_star4(sd, hx + 28.0, hy - 10.0, 4.2, (255, 218, 154, int(195 * ha)))
        v2.draw_star4(sd, hx - 26.0, hy + 18.0, 3.4, (255, 168, 212, int(185 * ha)))
        sp_arr = np.array(ov_sp, dtype=np.float32)
        sa = sp_arr[..., 3:4] / 255.0
        buf = buf * (1.0 - sa) + sp_arr[..., :3] * sa

    return np.clip(buf, 0, 255).astype(np.uint8)


# =============================================================================
# Scene 11: Champagne Dusk Vanity Mirror (Dark) — Raised Hair-Tucking Arm,
#           Chasing Vanity Mirror Bulbs, Perfume Glints & Chiffon Robe Wave
# =============================================================================

def build_vanity_state(base: np.ndarray, build_rig: bool = True) -> dict:
    char_poly = [[
        (826, 56), (892, 62), (906, 108), (954, 88), (984, 148), (1034, 178), (1030, 244),
        (1004, 272), (1048, 344), (1094, 468), (1096, 594), (1012, 650), (968, 728),
        (974, 799), (534, 799), (558, 738), (620, 682), (664, 592), (664, 496), (656, 386),
        (672, 286), (722, 266), (734, 186), (744, 106), (786, 86),
    ]]
    force_fg = [
        [(744, 125), (968, 125), (1032, 420), (960, 740), (682, 740), (674, 380)],
        [(670, 282), (736, 282), (736, 512), (670, 512)],
    ]
    force_bg = [
        [(160, 70), (540, 70), (540, 550), (160, 550)],
        [(1060, 120), (1260, 120), (1260, 540), (1060, 540)],
    ]
    fg_alpha, bg_clean, fg_base = v2.extract_fg_bg(
        base, char_poly, force_fg_polys=force_fg, force_bg_polys=force_bg,
        erode_px=4, dilate_px=5, inpaint_dilate_px=5, soften_interior_sigma=1.5,
    )

    # Raised hair-tucking left-side arm (pivoted cleanly at elbow)
    arm_l_poly = [(654, 282), (742, 274), (746, 405), (726, 520), (658, 516), (648, 392)]
    arm_rgb, arm_a = v2.extract_sublayer_rgba(fg_base, fg_alpha, arm_l_poly, feather=5.0)
    arm_cut = v2.poly_mask([(654, 280), (738, 278), (734, 492), (664, 492)], blur=4.5)
    body_alpha = np.clip(fg_alpha * (1.0 - arm_cut * 0.90), 0.0, 1.0)

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    torso_w = v2.poly_mask([(640, 720), (710, 290), (1010, 290), (1055, 720)], blur=22.0)
    head_w = v2.ellipse_mask((730, 102, 998, 345), blur=16.0)
    hair_r = v2.poly_mask([(952, 220), (1120, 250), (1130, 620), (945, 620)], blur=18.0)
    robe_w = v2.poly_mask([(875, 430), (1085, 430), (1080, 730), (860, 730)], blur=20.0)

    # Auto-detect exact warm vanity bulbs along oval brass mirror rim
    outer = v2.ellipse_mask((175, 60, 550, 558), blur=1.0)
    inner = v2.ellipse_mask((235, 118, 490, 498), blur=1.0)
    ring_mask = np.clip(outer - inner, 0.0, 1.0)
    bulbs = detect_bright_bulbs(base, ring_mask, luma_thresh=216.0, min_area=18, max_area=720, max_count=20)
    # Sort bulbs around oval center (362, 308) for smooth chasing glow wave!
    bulbs.sort(key=lambda b: math.atan2(b[1] - 308.0, b[0] - 362.0))

    # Crystal perfume bottle sparkle points (read from grid_11)
    glints = [(254.0, 540.0, 0.2), (316.0, 524.0, 1.7), (344.0, 578.0, 3.3), (480.0, 570.0, 4.8)]
    rng = np.random.default_rng(1111)
    motes = [(float(rng.uniform(1060, 1255)), float(rng.uniform(110, 510)), float(rng.uniform(1.8, 4.2)), float(rng.uniform(0, 2 * math.pi))) for _ in range(12)]

    return {
        "clean": fg_base,
        "bg_clean": bg_clean,
        "fg_alpha": fg_alpha,
        "body_alpha": body_alpha,
        "face_micro": build_face_micro_data("11", fg_base),
        "arm_l": (arm_rgb, arm_a),
        "rig": build_char_rig("11", fg_base) if build_rig else None,
        "torso_w": torso_w,
        "head_w": head_w,
        "hair_r": hair_r,
        "robe_w": robe_w,
        "bulbs": bulbs,
        "glints": glints,
        "motes": motes,
    }


def render_vanity_frame(st: dict, xx: np.ndarray, yy: np.ndarray, phase: float) -> np.ndarray:
    t = phase * STORY_SEC
    ang = 2.0 * math.pi * phase
    br = v2.organic_breath(phase)
    glance_env = v2.spring_pose(t, 1.55, 5.20, 0.68, 0.72, overshoot=0.06)
    smile_env = v2.spring_pose(t, 5.45, 9.15, 0.60, 0.72, overshoot=0.08)

    buf = st["bg_clean"].copy()

    # Smooth chasing warm champagne glow around brass vanity mirror bulbs
    n_b = max(1, len(st["bulbs"]))
    for idx, (bx, by, br_r) in enumerate(st["bulbs"]):
        tw = 0.04 + 0.13 * (0.5 + 0.5 * math.sin(ang - (idx / n_b) * 2.0 * math.pi))
        v2.add_radial_glow(buf, xx, yy, bx, by, br_r * 1.15, br_r * 1.15, (255, 214, 138), tw)

    # Crystal perfume bottle sparkle glints + soft right window bokeh motes
    ov_bg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(ov_bg)
    for gx, gy, gph in st["glints"]:
        sp = max(0.0, math.sin(2.0 * ang + gph)) ** 3
        if sp > 0.12:
            v2.draw_star4(bd, gx, gy, 3.0 + 3.2 * sp, (255, 240, 206, int(215 * sp)))
    for mx, my, mr, mph in st["motes"]:
        px = mx + math.sin(ang + mph) * 10.0
        py = my - math.cos(ang + mph * 0.8) * 12.0
        al = int(96 * (0.35 + 0.65 * (0.5 + 0.5 * math.sin(2.0 * ang + mph))))
        bd.ellipse([px - mr, py - mr, px + mr, py + mr], fill=(255, 224, 168, al))
    bg_arr = np.array(ov_bg, dtype=np.float32)
    ba = bg_arr[..., 3:4] / 255.0
    buf = buf * (1.0 - ba) + bg_arr[..., :3] * ba

    fg_rgb = v2.composite_char(st["clean"], st["rig"], t) if st["rig"] is not None else st["clean"]
    open_w = v2.eyes_open_weight(t)
    fg_rgb = v2.apply_face_micro_acting(
        fg_rgb,
        st["face_micro"],
        open_w=open_w,
        gaze_dx=-1.8 * glance_env,
        gaze_dy=-0.4 * glance_env,
        sparkle_str=0.40 + 0.60 * glance_env,
        brow_lift_px=1.4 * max(glance_env, smile_env),
        blush_str=0.08 * glance_env + 0.17 * smile_env,
    )

    torso_deg = math.sin(ang) * 1.1 - 1.4 * glance_env + 1.5 * smile_env
    dx, dy = v2.rot_disp(xx, yy, 860.0, 620.0, torso_deg, st["torso_w"])
    dy += st["torso_w"] * (-2.6 * br)

    head_deg = math.sin(ang + 0.4) * 2.0 - 5.2 * glance_env + 5.8 * smile_env
    hdx, hdy = v2.rot_disp(xx, yy, 845.0, 336.0, head_deg, st["head_w"])
    dx += hdx
    dy += hdy

    tw_l = v2.piku_ear_twitch(t, 2.05)
    tw_r = v2.piku_ear_twitch(t, 5.00)
    ear_l_deg = -7.8 * tw_l - 7.6 * smile_env
    ear_r_deg = 7.2 * tw_r + 7.6 * smile_env
    ahoge_deg = math.sin(ang) * 5.6 + 12.5 * smile_env * math.sin(ang * 2.0) - 4.5 * glance_env
    dx, dy = v2.add_kemonomimi_disp(dx, dy, xx, yy, st["face_micro"], ear_l_deg, ear_r_deg, ahoge_deg)

    # Silky hair wave + soft dusty-rose chiffon robe sleeve drift
    dx += st["hair_r"] * v2.silky_wave(yy, ang, 235.0, 265.0, 14.5 + 6.5 * smile_env, secondary_amp=0.28)
    dx += st["robe_w"] * v2.silky_wave(yy, ang + 0.6, 440.0, 210.0, 9.5, secondary_amp=0.22)

    buf = v2.warp_and_composite(buf, fg_rgb, st["body_alpha"], xx, yy, dx, dy)

    # Graceful raised hand gently tucking her hair strand in Act II -> relaxing in Act III
    arm_deg = 6.8 * glance_env - 2.0 * smile_env + math.sin(ang) * 2.4
    al_rgb, al_a = st["arm_l"]
    buf = v2.render_rigid_sublayer(buf, al_rgb, al_a, 690.0, 496.0, arm_deg)

    # Delicate champagne-pink floating heart in Act III ^_^ smile
    if 5.65 <= t <= 9.2:
        u = (t - 5.65) / 3.55
        hx = 678.0 + math.sin(u * math.pi * 2.0) * 14.0
        hy = 186.0 - u * 68.0
        ha = v2.smoothstep(u / 0.18) * (1.0 - v2.smoothstep((u - 0.70) / 0.30))
        draw_tinted_heart(buf, hx, hy, 14.5 + 3.5 * u, math.sin(u * math.pi * 2.0) * 0.15, ha, (255, 168, 186), (255, 234, 224))

    return np.clip(buf, 0, 255).astype(np.uint8)


# =============================================================================
# Scene 12: Starry Neon Canopy Daybed (Dark) — Handheld Console Glow Bounce,
#           Rising Pixel-Stars/Hearts, Wink kf1, ^_^ Smile kf2 & Shooting Star
# =============================================================================

def build_canopy_state(base: np.ndarray, build_rig: bool = True) -> dict:
    char_poly = [[
        (320, 88), (376, 94), (392, 118), (424, 116), (434, 178), (464, 198), (466, 260),
        (434, 300), (416, 356), (518, 356), (534, 412), (598, 408), (642, 476), (628, 560),
        (542, 628), (418, 696), (344, 758), (222, 742), (178, 650), (168, 534), (102, 504),
        (82, 412), (128, 314), (170, 254), (180, 178), (232, 128), (256, 92),
    ]]
    force_fg = [
        [(210, 130), (415, 130), (435, 360), (420, 680), (210, 680), (195, 360)],
        [(376, 354), (528, 354), (528, 444), (376, 444)],
    ]
    force_bg = [
        [(640, 20), (1270, 20), (1270, 440), (640, 440)],
        [(0, 40), (96, 40), (96, 280), (0, 280)],
    ]
    fg_alpha, bg_clean, fg_base = v2.extract_fg_bg(
        base, char_poly, force_fg_polys=force_fg, force_bg_polys=force_bg,
        erode_px=4, dilate_px=5, inpaint_dilate_px=5, soften_interior_sigma=1.5,
    )

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    torso_w = v2.poly_mask([(160, 710), (185, 290), (540, 290), (560, 710)], blur=22.0)
    head_w = v2.ellipse_mask((205, 118, 446, 344), blur=16.0)
    hair_l = v2.poly_mask([(75, 230), (228, 230), (230, 560), (70, 560)], blur=18.0)
    console_w = v2.ellipse_mask((368, 346, 534, 446), blur=10.0)
    knee_w = v2.ellipse_mask((470, 398, 650, 590), blur=16.0)
    canopy_w = v2.poly_mask([(0, 0), (650, 0), (650, 330), (0, 330)], blur=24.0)

    bulbs = detect_bright_bulbs(base, canopy_w, luma_thresh=208.0, min_area=6, max_area=320, max_count=20)
    sky_mask = v2.poly_mask([(650, 0), (1245, 0), (1245, 345), (650, 345)], blur=12.0)

    rng = np.random.default_rng(1212)
    twinkles = [(float(rng.uniform(735, 1220)), float(rng.uniform(25, 295)), float(rng.uniform(1.8, 3.8)), float(rng.uniform(0, 2 * math.pi))) for _ in range(12)]

    return {
        "clean": fg_base,
        "bg_clean": bg_clean,
        "fg_alpha": fg_alpha,
        "face_micro": build_face_micro_data("12", fg_base),
        "rig": build_char_rig("12", fg_base) if build_rig else None,
        "torso_w": torso_w,
        "head_w": head_w,
        "hair_l": hair_l,
        "console_w": console_w,
        "knee_w": knee_w,
        "canopy_w": canopy_w,
        "bulbs": bulbs,
        "sky_mask": sky_mask,
        "twinkles": twinkles,
    }


def render_canopy_frame(st: dict, xx: np.ndarray, yy: np.ndarray, phase: float) -> np.ndarray:
    t = phase * STORY_SEC
    ang = 2.0 * math.pi * phase
    br = v2.organic_breath(phase)
    wink_env = v2.spring_pose(t, 1.55, 5.20, 0.65, 0.72, overshoot=0.06)
    smile_env = v2.spring_pose(t, 5.45, 9.15, 0.60, 0.72, overshoot=0.08)

    # Subtle canopy gauze curtain breeze (right city skyline stays 100% byte-locked!)
    curtain_dx = st["canopy_w"] * np.sin(ang + yy / 155.0) * 3.8
    buf = v2.apply_warp(st["bg_clean"], xx, yy, curtain_dx, np.zeros_like(curtain_dx))

    # Fairy lights twinkling along sheer starlight canopy
    for idx, (bx, by, br_r) in enumerate(st["bulbs"]):
        tw = 0.05 + 0.14 * (0.5 + 0.5 * math.sin(2.0 * ang + idx * 1.1))
        col = (255, 198, 224) if idx % 3 == 0 else (154, 232, 255) if idx % 3 == 1 else (255, 224, 158)
        v2.add_radial_glow(buf, xx, yy, bx, by, br_r, br_r, col, tw)

    # Twinkling stars + 1 sleek diagonal shooting star across night bay window (masked to sky!)
    ov_sky = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(ov_sky)
    for sx, sy, sr, sph in st["twinkles"]:
        sp = 0.25 + 0.75 * (0.5 + 0.5 * math.sin(2.0 * ang + sph))
        v2.draw_star4(sd, sx, sy, sr * (0.7 + 0.5 * sp), (214, 238, 255, int(195 * sp)))
    if 1.9 <= t <= 3.7:
        u = (t - 1.9) / 1.8
        mx0 = 1205.0 - u * 355.0
        my0 = 56.0 + u * 138.0
        al = v2.smoothstep(u / 0.15) * (1.0 - v2.smoothstep((u - 0.65) / 0.35))
        sd.line([(mx0, my0), (mx0 + 78.0, my0 - 30.0)], fill=(190, 242, 255, int(205 * al)), width=3)
        sd.ellipse([mx0 - 3, my0 - 3, mx0 + 3, my0 + 3], fill=(255, 255, 255, int(235 * al)))
    sky_arr = np.array(ov_sky, dtype=np.float32)
    sa = (sky_arr[..., 3:4] / 255.0) * st["sky_mask"][..., None]
    buf = buf * (1.0 - sa) + sky_arr[..., :3] * sa

    fg_rgb = v2.composite_char(st["clean"], st["rig"], t) if st["rig"] is not None else st["clean"]
    open_w = v2.eyes_open_weight(t)
    fg_rgb = v2.apply_face_micro_acting(
        fg_rgb,
        st["face_micro"],
        open_w=open_w * (1.0 - 0.45 * wink_env),
        gaze_dx=1.2 * wink_env,
        gaze_dy=-0.4 * wink_env,
        sparkle_str=0.40 + 0.60 * (1.0 - smile_env),
        brow_lift_px=1.5 * max(wink_env, smile_env),
        blush_str=0.07 * wink_env + 0.17 * smile_env,
    )

    torso_deg = math.sin(ang) * 1.1 + 1.4 * smile_env
    dx, dy = v2.rot_disp(xx, yy, 320.0, 560.0, torso_deg, st["torso_w"])
    dy += st["torso_w"] * (-2.6 * br)

    head_deg = math.sin(ang + 0.4) * 2.0 + 5.2 * wink_env - 6.0 * smile_env
    hdx, hdy = v2.rot_disp(xx, yy, 336.0, 322.0, head_deg, st["head_w"])
    dx += hdx
    dy += hdy

    # Playful handheld console micro-tilt + cozy raised-knee sway
    cdx, cdy = v2.rot_disp(xx, yy, 444.0, 396.0, math.sin(ang * 2.0) * 4.8 * (0.4 + 0.6 * wink_env), st["console_w"])
    dx += cdx
    dy += cdy - st["console_w"] * (5.2 * wink_env + 3.4 * smile_env)
    kdx, kdy = v2.rot_disp(xx, yy, 540.0, 565.0, math.sin(ang) * 3.4 + 4.0 * smile_env, st["knee_w"])
    dx += kdx
    dy += kdy

    tw_l = v2.piku_ear_twitch(t, 2.00)
    tw_r = v2.piku_ear_twitch(t, 5.10)
    ear_l_deg = -7.8 * tw_l - 7.8 * smile_env
    ear_r_deg = 7.6 * tw_r + 7.8 * smile_env
    ahoge_deg = math.sin(ang) * 5.8 + 13.0 * smile_env * math.sin(ang * 2.0) - 4.5 * wink_env
    dx, dy = v2.add_kemonomimi_disp(dx, dy, xx, yy, st["face_micro"], ear_l_deg, ear_r_deg, ahoge_deg)

    dx += st["hair_l"] * v2.silky_wave(yy, ang, 230.0, 260.0, 13.5 + 5.5 * smile_env, secondary_amp=0.28)

    buf = v2.warp_and_composite(buf, fg_rgb, st["fg_alpha"], xx, yy, dx, dy)

    # Pastel handheld console screen-light bounce on chin/shirt & rising pixel-stars / hearts!
    glow_p = 0.06 + 0.08 * (0.5 + 0.5 * math.sin(2.0 * ang)) + 0.08 * wink_env
    v2.add_radial_glow(buf, xx, yy, 442.0, 388.0, 96.0, 68.0, (162, 224, 255), glow_p)
    v2.add_radial_glow(buf, xx, yy, 388.0, 360.0, 68.0, 56.0, (255, 146, 204), glow_p * 0.72)

    if 1.65 <= t <= 9.15:
        ov_p = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        pd = ImageDraw.Draw(ov_p)
        specs = [
            (416.0, 338.0, 0.00, "heart", (255, 134, 198)),
            (462.0, 344.0, 0.32, "star", (130, 226, 255)),
            (436.0, 330.0, 0.64, "star", (255, 222, 138)),
        ]
        for bx0, by0, off, kind, col in specs:
            u = ((phase * 2.0 + off) % 1.0)
            px = bx0 + math.sin(u * 2.5 * math.pi + off * 7.0) * 18.0
            py = by0 - u * 96.0
            fade = v2.smoothstep(u / 0.16) * (1.0 - v2.smoothstep((u - 0.65) / 0.35))
            env = max(wink_env, smile_env)
            al = int(208 * fade * env)
            if al < 8:
                continue
            if kind == "heart":
                draw_pixel_heart(pd, px, py, 8.2 + 2.5 * u, (*col, al))
            else:
                v2.draw_star4(pd, px, py, 4.4 + 1.4 * u, (*col, al))
        p_arr = np.array(ov_p, dtype=np.float32)
        pa = p_arr[..., 3:4] / 255.0
        buf = buf * (1.0 - pa) + p_arr[..., :3] * pa

    return np.clip(buf, 0, 255).astype(np.uint8)


SCENE_SPECS = {
    "09": ("09-morning-bed", build_morning_state, render_morning_frame),
    "10": ("10-velvet-boudoir", build_velvet_state, render_velvet_frame),
    "11": ("11-vanity-mirror", build_vanity_state, render_vanity_frame),
    "12": ("12-gamer-canopy", build_canopy_state, render_canopy_frame),
}


def save_seg_audit(scenes: list[str], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    tw, th = 420, 262
    sheet = Image.new("RGB", (tw * 3 + 16, th * len(scenes) + 4 * (len(scenes) + 1)), (12, 12, 18))
    d = ImageDraw.Draw(sheet)
    for row_idx, key in enumerate(scenes):
        stem, build_fn, _ = SCENE_SPECS[key]
        base = np.array(Image.open(ASSETS_DIR / f"{stem}-base.jpg").convert("RGB").resize((W, H), Image.Resampling.LANCZOS), dtype=np.float32)
        st = build_fn(base, build_rig=False)
        a = st["fg_alpha"][..., None]
        bg_c = st["bg_clean"]
        cut_vis = st["clean"] * a + np.array([255.0, 0.0, 210.0], dtype=np.float32)[None, None, :] * (1.0 - a)
        panels = [
            (f"{key} bg_clean", np.clip(bg_c, 0, 255).astype(np.uint8)),
            (f"{key} fg_alpha", np.clip(cut_vis, 0, 255).astype(np.uint8)),
            (f"{key} orig_base", np.clip(base, 0, 255).astype(np.uint8)),
        ]
        for col_idx, (lbl, arr) in enumerate(panels):
            x = 4 + col_idx * (tw + 4)
            y = 4 + row_idx * (th + 4)
            sheet.paste(Image.fromarray(arr).resize((tw, th), Image.Resampling.LANCZOS), (x, y))
            d.rectangle([x, y, x + 155, y + 20], fill=(0, 0, 0))
            d.text((x + 6, y + 4), lbl, fill=(255, 255, 220))
    out_p = out_dir / "seg_audit.png"
    sheet.save(out_p, optimize=True)
    print(f"SEG_AUDIT: {out_p} ({out_p.stat().st_size} B)")


def save_face_audit(scenes: list[str], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    tw, th = 276, 276
    sheet = Image.new("RGB", (tw * 4 + 20, th * len(scenes) + 4 * (len(scenes) + 1)), (10, 10, 18))
    d = ImageDraw.Draw(sheet)
    for row_idx, key in enumerate(scenes):
        stem, build_fn, render_fn = SCENE_SPECS[key]
        base = np.array(Image.open(ASSETS_DIR / f"{stem}-base.jpg").convert("RGB").resize((W, H), Image.Resampling.LANCZOS), dtype=np.float32)
        st = build_fn(base, build_rig=True)
        zx0, zx1, zy0, zy1 = st["rig"]["zoom"]
        items = [
            ("base", np.clip(base[zy0:zy1, zx0:zx1], 0, 255).astype(np.uint8)),
            ("act1 (0.04)", render_fn(st, xx, yy, 0.04)[zy0:zy1, zx0:zx1]),
            ("act2 (0.28)", render_fn(st, xx, yy, 0.28)[zy0:zy1, zx0:zx1]),
            ("act3 (0.68)", render_fn(st, xx, yy, 0.68)[zy0:zy1, zx0:zx1]),
        ]
        for col_idx, (lbl, arr) in enumerate(items):
            x = 4 + col_idx * (tw + 4)
            y = 4 + row_idx * (th + 4)
            sheet.paste(Image.fromarray(arr).resize((tw, th), Image.Resampling.LANCZOS), (x, y))
            d.rectangle([x, y, x + 130, y + 20], fill=(0, 0, 0))
            d.text((x + 6, y + 4), f"{key} {lbl}", fill=(255, 255, 220))
    out_p = out_dir / "face_audit.png"
    sheet.save(out_p, optimize=True)
    print(f"FACE_AUDIT: {out_p} ({out_p.stat().st_size} B)")


def save_pose_audit(scenes: list[str], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    tw, th = 320, 200
    sheet = Image.new("RGB", (tw * 4 + 20, th * len(scenes) + 4 * (len(scenes) + 1)), (10, 10, 18))
    d = ImageDraw.Draw(sheet)
    for row_idx, key in enumerate(scenes):
        stem, build_fn, render_fn = SCENE_SPECS[key]
        base = np.array(Image.open(ASSETS_DIR / f"{stem}-base.jpg").convert("RGB").resize((W, H), Image.Resampling.LANCZOS), dtype=np.float32)
        st = build_fn(base, build_rig=True)
        f0 = render_fn(st, xx, yy, 0.0)
        f1 = render_fn(st, xx, yy, 0.28)
        f2 = render_fn(st, xx, yy, 0.68)
        g0 = cv2.cvtColor(f0, cv2.COLOR_RGB2GRAY)
        g1 = cv2.cvtColor(f1, cv2.COLOR_RGB2GRAY)
        g2 = cv2.cvtColor(f2, cv2.COLOR_RGB2GRAY)
        fl1 = dis.calc(g0, g1, None)
        fl2 = dis.calc(g0, g2, None)
        mag = np.maximum(np.hypot(fl1[..., 0], fl1[..., 1]), np.hypot(fl2[..., 0], fl2[..., 1]))
        # Measure flow inside foreground mask
        fg_b = st["fg_alpha"] > 0.5
        fg_mag = mag[fg_b] if fg_b.any() else mag.ravel()
        print(f"POSE_FLOW {key} ({stem}): fg_p95={np.percentile(fg_mag, 95):.1f}px, fg_max={fg_mag.max():.1f}px")
        heat = cv2.applyColorMap(np.clip(mag * 4.5, 0, 255).astype(np.uint8), cv2.COLORMAP_INFERNO)[..., ::-1]
        for col_idx, (lbl, arr) in enumerate([("f0 (base)", f0), ("act2 (0.28)", f1), ("act3 (0.68)", f2), ("flow*4.5", heat)]):
            x = 4 + col_idx * (tw + 4)
            y = 4 + row_idx * (th + 4)
            sheet.paste(Image.fromarray(arr).resize((tw, th), Image.Resampling.LANCZOS), (x, y))
            d.rectangle([x, y, x + 135, y + 20], fill=(0, 0, 0))
            d.text((x + 6, y + 4), f"{key} {lbl}", fill=(255, 255, 220))
    out_p = out_dir / "pose_audit.png"
    sheet.save(out_p, optimize=True)
    print(f"POSE_AUDIT: {out_p} ({out_p.stat().st_size} B)")


def build_scene(key: str, audit_dir: Path | None) -> None:
    stem, build_fn, render_fn = SCENE_SPECS[key]
    base_path = ASSETS_DIR / f"{stem}-base.jpg"
    assert base_path.is_file(), f"Missing base plate: {base_path}"
    base = np.array(Image.open(base_path).convert("RGB").resize((W, H), Image.Resampling.LANCZOS), dtype=np.float32)
    st = build_fn(base, build_rig=True)

    ffmpeg = v2.require_bin("ffmpeg")
    webpmux = v2.require_bin("webpmux")
    out_anim = ASSETS_DIR / f"{stem}-home.webp"
    out_static = ASSETS_DIR / f"{stem}-home-static.webp"
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        chosen = None
        rendered_cache: dict[int, tuple[Path, list[np.ndarray], int]] = {}
        for rung in LADDER:
            fps, q, out_w, out_h = rung if len(rung) == 4 else (rung[0], rung[1], W, H)
            n_frames = int(round(LOOP_SEC * fps))
            if fps not in rendered_cache:
                fdir = tmp / f"{key}_{fps}"
                fdir.mkdir(parents=True, exist_ok=True)
                print(f"[{stem}] Rendering {n_frames} frames @ {fps}fps...")
                frames: list[np.ndarray] = []
                for i in range(n_frames):
                    arr = render_fn(st, xx, yy, i / n_frames)
                    frames.append(arr)
                    Image.fromarray(arr, mode="RGB").save(fdir / f"f_{i:03d}.png")
                rendered_cache[fps] = (fdir, frames, n_frames)
            fdir, frames, n_frames = rendered_cache[fps]

            cand = tmp / f"{stem}_{out_w}x{out_h}_{fps}_{q}.webp"
            vf_args = ["-vf", f"scale={out_w}:{out_h}:flags=lanczos"] if (out_w, out_h) != (W, H) else []
            subprocess.run(
                [
                    ffmpeg, "-y", "-v", "error",
                    "-framerate", str(fps),
                    "-i", str(fdir / "f_%03d.png"),
                    *vf_args,
                    "-c:v", "libwebp_anim",
                    "-loop", "0",
                    "-pix_fmt", "yuv420p",
                    "-q:v", str(q),
                    "-compression_level", "4",
                    str(cand),
                ],
                check=True,
            )
            sz = cand.stat().st_size
            print(f"  candidate {out_w}x{out_h}@{fps}fps q={q} ({n_frames}f): {sz / 1024 / 1024:.2f} MiB")
            if sz <= TARGET_BYTES and sz <= MAX_BYTES:
                chosen = (cand, frames, fps, q, n_frames, sz, out_w, out_h)
                break

        if chosen is None:
            raise RuntimeError(f"{out_anim.name} exceeded {MAX_BYTES/1024/1024:.2f} MiB at all ladder rungs")

        cand, frames, fps, q, n_frames, sz, out_w, out_h = chosen
        shutil.copy2(cand, out_anim)
        subprocess.run([webpmux, "-get", "frame", "1", str(out_anim), "-o", str(out_static)], check=True)

        info = subprocess.run([webpmux, "-info", str(out_anim)], check=True, stdout=subprocess.PIPE, text=True).stdout
        m_f = re.search(r"Number of frames:\s*(\d+)", info, re.IGNORECASE)
        m_l = re.search(r"Loop Count\s*:\s*(\d+)", info, re.IGNORECASE)
        assert m_f and int(m_f.group(1)) == n_frames, f"{out_anim.name} frame mismatch"
        assert m_l and int(m_l.group(1)) == 0, f"{out_anim.name} loop count != 0"

        diffs = [
            float(np.abs(frames[(i + 1) % n_frames].astype(np.float32) - frames[i].astype(np.float32)).mean())
            for i in range(n_frames)
        ]
        print(
            f"SMOOTHNESS {out_anim.name}: med={np.median(diffs):.2f}, p95={np.percentile(diffs, 95):.2f}, "
            f"max={max(diffs):.2f}, loop_seam={diffs[-1]:.2f}"
        )
        print(
            f"VERIFIED {out_anim.name}: {sz} B ({sz / 1024 / 1024:.2f} MiB), {out_w}x{out_h}@{fps}fps q={q}, "
            f"frames={n_frames}, loop=0; static={out_static.stat().st_size} B"
        )
        if audit_dir is not None:
            audit_dir.mkdir(parents=True, exist_ok=True)
            v2.save_audit_sheet(frames, fps, audit_dir / f"{key}_audit.png", stem, st["rig"]["zoom"])


def main() -> None:
    parser = argparse.ArgumentParser(description="Build 8.0s kawaii 3-act 2.5D Live2D WebPs for Bedroom themes 09-12.")
    parser.add_argument("--scenes", nargs="+", choices=SCENES, default=SCENES)
    parser.add_argument("--audit-dir", type=Path, default=None)
    parser.add_argument("--seg-audit-only", action="store_true")
    parser.add_argument("--face-audit-only", action="store_true")
    parser.add_argument("--pose-audit-only", action="store_true")
    args = parser.parse_args()
    out_dir = args.audit_dir or (ROOT / "scratch")
    if args.seg_audit_only:
        save_seg_audit(args.scenes, out_dir)
    if args.face_audit_only:
        save_face_audit(args.scenes, out_dir)
    if args.pose_audit_only:
        save_pose_audit(args.scenes, out_dir)
    if args.seg_audit_only or args.face_audit_only or args.pose_audit_only:
        return
    for key in args.scenes:
        build_scene(key, args.audit_dir)


if __name__ == "__main__":
    main()
