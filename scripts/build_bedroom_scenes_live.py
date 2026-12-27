#!/usr/bin/env python3
"""Build silky 8.0s (128f @ 16fps / 112f @ 14fps, <=3.94 MiB, Loop Count: 0)
KyoAni 3-act 2.5D Live2D + independent rigid child limb sprites + AI keyframe DIS
optical-flow + root-pivoted kemonomimi physics & soulful facial micro-acting
WebPs for the 4-theme Bedroom Series (09-12):
  - 09-morning-bed-home.webp     (Warm Light: sleepy yawn kf1 + stretch & 1x leg curl ->
                                  peaceful u_u doze kf2 + floppy ears + floating "z Z",
                                  rising teacup steam, golden morning dust motes)
  - 10-velvet-boudoir-home.webp  (Rose-Plum Dark: startled double ear perk + shy averted
                                  fluster kf1 + 3x ribbon fidget -> bashful > < squeeze kf2
                                  + plushie cuddle lift + "//" blush-steam lines)
  - 11-vanity-mirror-home.webp   (Amber Dark: languid half-lidded alluring gaze kf1 +
                                  graceful hair-sweeping arc -> serene downward-lash close kf2,
                                  chasing brass vanity bulbs & champagne perfume sparkles)
  - 12-gamer-canopy-home.webp    (Canopy Dark: focused down-right console mash kf1 + 4x bounce
                                  & cyan/magenta screen flash -> spring head-tilt wide-eye
                                  impish blep kf2 + star burst & shooting star)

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

# Pixel-verified ROI boxes, keyframe stems, independent blink_kf, and eye ovals (1280x800)
CHAR_CONFIGS = {
    "09": {
        "roi": (150, 565, 50, 460),
        "kf1": "09_sleepy_yawn",
        "kf2": "09_drowsy_doze",
        "blink_kf": "09_drowsy_doze",
        "eyes": [(276, 274, 348, 336), (364, 258, 434, 320)],
        "face_oval": (264, 238, 444, 378),
        "zoom": (235, 470, 96, 390),
        "prop_zoom": (685, 925, 76, 365),
    },
    "10": {
        "roi": (680, 1100, 20, 440),
        "kf1": "10_shy_fluster",
        "kf2": "10_bashful_squeeze",
        "blink_kf": "10_velvet_smile",
        "eyes": [(814, 198, 874, 272), (888, 190, 952, 254)],
        "face_oval": (804, 174, 962, 294),
        "zoom": (760, 990, 48, 325),
        "prop_zoom": (720, 1020, 430, 680),
    },
    "11": {
        "roi": (650, 1080, 60, 480),
        "kf1": "11_alluring_gaze",
        "kf2": "11_serene_close",
        "blink_kf": "11_serene_close",
        "eyes": [(756, 222, 818, 282), (844, 224, 908, 284)],
        "face_oval": (748, 198, 908, 326),
        "zoom": (715, 965, 74, 355),
        "prop_zoom": (645, 790, 265, 535),
    },
    "12": {
        "roi": (390, 610, 290, 488),
        "kf1": "12_gamer_focus",
        "kf2": "12_impish_blep",
        "blink_kf": "12_canopy_smile",
        "eyes": [(440, 342, 506, 422), (524, 342, 588, 422)],
        "face_oval": (438, 316, 586, 466),
        "zoom": (368, 632, 174, 488),
        "prop_zoom": (495, 760, 486, 658),
    },
}

# 1:1 wall-clock 8.0s timelines (zero base-reset flash between kf1 and kf2!)
SCENE_TIMELINES = {
    "09": [
        (0.00, 0.44, "hold", "base", "base"),
        (0.44, 0.80, "blink", "base", "base"),
        (0.80, 1.20, "hold", "base", "base"),
        (1.20, 1.80, "trans", "base", "kf1"),
        (1.80, 3.52, "hold", "kf1", "kf1"),
        (3.52, 4.12, "trans", "kf1", "kf2"),
        (4.12, 6.48, "hold", "kf2", "kf2"),
        (6.48, 7.08, "trans", "kf2", "base"),
        (7.08, 8.00, "hold", "base", "base"),
    ],
    "10": [
        (0.00, 0.34, "hold", "base", "base"),
        (0.34, 0.68, "blink", "base", "base"),
        (0.68, 1.08, "hold", "base", "base"),
        (1.08, 1.66, "trans", "base", "kf1"),
        (1.66, 3.52, "hold", "kf1", "kf1"),
        (3.52, 4.12, "trans", "kf1", "kf2"),
        (4.12, 6.46, "hold", "kf2", "kf2"),
        (6.46, 7.04, "trans", "kf2", "base"),
        (7.04, 8.00, "hold", "base", "base"),
    ],
    "11": [
        (0.00, 0.48, "hold", "base", "base"),
        (0.48, 0.86, "blink", "base", "base"),
        (0.86, 1.24, "hold", "base", "base"),
        (1.24, 1.84, "trans", "base", "kf1"),
        (1.84, 3.68, "hold", "kf1", "kf1"),
        (3.68, 4.28, "trans", "kf1", "kf2"),
        (4.28, 6.48, "hold", "kf2", "kf2"),
        (6.48, 7.08, "trans", "kf2", "base"),
        (7.08, 8.00, "hold", "base", "base"),
    ],
    "12": [
        (0.00, 0.30, "hold", "base", "base"),
        (0.30, 0.64, "blink", "base", "base"),
        (0.64, 0.76, "hold", "base", "base"),
        (0.76, 1.34, "trans", "base", "kf1"),
        (1.34, 3.46, "hold", "kf1", "kf1"),
        (3.46, 4.06, "trans", "kf1", "kf2"),
        (4.06, 6.46, "hold", "kf2", "kf2"),
        (6.46, 7.04, "trans", "kf2", "base"),
        (7.04, 8.00, "hold", "base", "base"),
    ],
}

POSE_OPENNESS = {
    "09": {"base": 1.0, "half": 0.42, "closed": 0.0, "kf1": 0.35, "kf1_half": 0.16, "kf2": 0.0},
    "10": {"base": 1.0, "half": 0.42, "closed": 0.0, "kf1": 1.0, "kf1_half": 0.42, "kf2": 0.0},
    "11": {"base": 1.0, "half": 0.42, "closed": 0.0, "kf1": 0.55, "kf1_half": 0.25, "kf2": 0.0},
    "12": {"base": 1.0, "half": 0.42, "closed": 0.0, "kf1": 0.75, "kf1_half": 0.35, "kf2": 1.0},
}


def sample_scene_timeline(key: str, t: float) -> tuple[str, str, str, float]:
    for t0, t1, kind, pa, pb in SCENE_TIMELINES[key]:
        if t0 <= t < t1:
            if kind == "morph":
                return kind, pa, pb, v2.smoothstep((t - t0) / max(1e-4, t1 - t0))
            return kind, pa, pb, 0.0
    return "hold", "base", "base", 0.0


def scene_eyes_open_weight(key: str, t: float) -> float:
    om = POSE_OPENNESS[key]
    kind, pa, pb, u = sample_scene_timeline(key, t)
    if kind == "hold":
        return om[pa]
    return om[pa] * (1.0 - u) + om[pb] * u


def composite_char_scene(key: str, clean_base: np.ndarray, rig: dict, t: float) -> np.ndarray:
    patch, _ = v2.eval_face_patch(rig, t, SCENE_TIMELINES[key], POSE_OPENNESS[key])
    rx0, rx1, ry0, ry1 = rig["roi"]
    out = clean_base.copy()
    a = rig["alpha"]
    out[ry0:ry1, rx0:rx1] = out[ry0:ry1, rx0:rx1] * (1.0 - a) + patch * a
    return out


def composite_char_scene_with_open(key: str, clean_base: np.ndarray, rig: dict, t: float) -> tuple[np.ndarray, float]:
    patch, eff_open = v2.eval_face_patch(rig, t, SCENE_TIMELINES[key], POSE_OPENNESS[key])
    rx0, rx1, ry0, ry1 = rig["roi"]
    out = clean_base.copy()
    a = rig["alpha"]
    out[ry0:ry1, rx0:rx1] = out[ry0:ry1, rx0:rx1] * (1.0 - a) + patch * a
    return out, eff_open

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
        "ear_l": {"box": (392, 192, 474, 272), "root": (430.0, 258.0)},
        "ear_r": {"box": (542, 214, 616, 294), "root": (576.0, 272.0)},
        "ahoge": {"box": (482, 174, 548, 240), "root": (512.0, 232.0)},
        "irises": [(471.5, 382.5, 18.0), (556.0, 382.5, 16.5)],
        "brows": [(455, 320, 516, 352), (526, 320, 578, 352)],
        "cheeks": [(462.0, 418.0, 24.0, 14.0), (552.0, 416.0, 22.0, 13.0)],
    },
}


def build_face_micro_data(key: str, fg_base: np.ndarray) -> dict:
    """Build tight kemonomimi/iris/brow/cheek masks using Bedroom FACE_RIGS."""
    cfg = FACE_RIGS[key]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    ear_l_m = v2.make_kemonomimi_cone_mask(cfg["ear_l"]["box"], cfg["ear_l"]["root"], blur=11.0, pad_tip=18)
    ear_r_m = v2.make_kemonomimi_cone_mask(cfg["ear_r"]["box"], cfg["ear_r"]["root"], blur=11.0, pad_tip=18)
    ahoge_m = v2.make_kemonomimi_cone_mask(cfg["ahoge"]["box"], cfg["ahoge"]["root"], blur=10.0, pad_tip=18, symmetric_x=True)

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
    pb = KF_DIR / f"{cfg['blink_kf']}.webp"
    assert p1.is_file() and p2.is_file() and pb.is_file(), f"Missing keyframes for scene {key}: {p1}, {p2}, {pb}"

    roi_alpha = v2.build_inner_face_alpha(cfg, rw, rh, rx0, ry0)
    mask_2d = roi_alpha[..., 0]

    roi_base = clean_base[ry0:ry1, rx0:rx1].copy()
    roi_kf1 = v2.align_roi_border(v2.load_keyframe_roi(p1, roi_base, rw, rh), roi_base, mask_2d)
    roi_kf2 = v2.align_roi_border(v2.load_keyframe_roi(p2, roi_base, rw, rh), roi_base, mask_2d)
    roi_blink = v2.align_roi_border(v2.load_keyframe_roi(pb, roi_base, rw, rh), roi_base, mask_2d)

    em = Image.new("L", (rw, rh), 0)
    ed = ImageDraw.Draw(em)
    for x0, y0, x1, y1 in cfg["eyes"]:
        ed.ellipse([x0 - rx0, y0 - ry0, x1 - rx0, y1 - ry0], fill=255)
    eye_m = (np.array(em.filter(ImageFilter.GaussianBlur(radius=3.2)), dtype=np.float32) / 255.0)[..., None]

    # Closed-eye counterparts for resting blinks only
    om = POSE_OPENNESS[key]
    roi_base_cl = roi_base * (1.0 - eye_m) + roi_blink * eye_m
    roi_kf1_cl = roi_kf1 if om["kf1"] <= 0.05 else (roi_kf1 * (1.0 - eye_m) + roi_blink * eye_m)
    roi_kf2_cl = roi_kf2 if om["kf2"] <= 0.05 else (roi_kf2 * (1.0 - eye_m) + roi_blink * eye_m)

    poses = {"base": roi_base, "kf1": roi_kf1, "kf2": roi_kf2}
    closed_poses = {"base": roi_base_cl, "kf1": roi_kf1_cl, "kf2": roi_kf2_cl}

    needed_dirs = []
    seen_dirs = set()
    for _, _, kind, pa, pb_name in SCENE_TIMELINES[key]:
        if kind in ("trans", "morph") and pa != pb_name and (pa, pb_name) not in seen_dirs:
            seen_dirs.add((pa, pb_name))
            needed_dirs.append((pa, pb_name))
    print(f"[{key}] Computing direction-specific DIS flows ({rw}x{rh}) for {len(needed_dirs)} transitions...")
    flows = {}
    trans_mid = {}
    for pa, pb_name in needed_dirs:
        oa = om[pa] > 0.05
        ob = om[pb_name] > 0.05
        if oa and ob:
            f_ab, f_ba = v2.compute_masked_face_flow(poses[pa], poses[pb_name], mask_2d, max_px=20.0, sigma=1.6)
        elif oa and not ob:
            pa_cl = poses[pa] * (1.0 - eye_m) + poses[pb_name] * eye_m
            trans_mid[(pa, pb_name)] = pa_cl
            f_ab, f_ba = v2.compute_masked_face_flow(pa_cl, poses[pb_name], mask_2d, max_px=20.0, sigma=1.6)
        elif not oa and ob:
            pb_cl = poses[pb_name] * (1.0 - eye_m) + poses[pa] * eye_m
            trans_mid[(pa, pb_name)] = pb_cl
            f_ab, f_ba = v2.compute_masked_face_flow(poses[pa], pb_cl, mask_2d, max_px=20.0, sigma=1.6)
        else:
            f_ab, f_ba = v2.compute_masked_face_flow(poses[pa], poses[pb_name], mask_2d, max_px=20.0, sigma=1.6)
        flows[(pa, pb_name)] = (f_ab, f_ba)

    gy, gx = np.mgrid[0:rh, 0:rw].astype(np.float32)
    return {
        "roi": (rx0, rx1, ry0, ry1),
        "eyes": cfg["eyes"],
        "poses": poses,
        "closed_poses": closed_poses,
        "trans_mid": trans_mid,
        "blend_to_closed": True,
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
        (292, 66), (358, 70), (374, 118), (442, 88), (456, 152), (518, 158), (526, 224),
        (506, 266), (526, 314), (602, 290), (674, 304), (736, 266), (728, 174), (734, 92),
        (768, 86), (788, 134), (786, 172), (836, 114), (888, 106), (904, 136), (870, 176),
        (826, 206), (886, 268), (918, 326), (888, 376), (812, 408), (748, 434), (694, 474),
        (618, 520), (546, 560), (470, 610), (382, 622), (288, 598), (222, 570), (226, 488),
        (194, 444), (224, 358), (206, 282), (206, 186), (208, 140), (274, 128),
    ]]
    force_fg = [
        [(235, 135), (455, 135), (495, 380), (470, 565), (255, 560), (230, 350)],
        [(208, 142), (290, 142), (290, 228), (208, 228)],
        [(210, 212), (248, 212), (248, 294), (210, 294)],
        [(394, 88), (452, 88), (452, 168), (394, 168)],
        [(442, 156), (522, 156), (522, 260), (442, 260)],
        [(565, 305), (710, 305), (725, 445), (565, 465)],
        [(296, 72), (354, 72), (350, 140), (296, 140)],
        # Front raised leg & toes (foot left ~732,88 down-right to knee ~898,322)
        [(732, 88), (770, 88), (788, 152), (898, 322), (850, 336), (748, 178)],
        # Back raised leg & toes (foot right ~858,108 down-left to knee ~736,250)
        [(858, 108), (902, 128), (874, 176), (766, 272), (736, 250)],
    ]
    force_bg = [
        [(540, 60), (720, 60), (720, 225), (540, 225)],
        [(915, 80), (1180, 80), (1180, 360), (915, 360)],
        [(786, 80), (856, 80), (830, 148), (790, 156)],
    ]
    fg_alpha, bg_clean, fg_base = v2.extract_fg_bg(
        base, char_poly, force_fg_polys=force_fg, force_bg_polys=force_bg,
        erode_px=4, dilate_px=5, inpaint_dilate_px=3, soften_interior_sigma=1.6,
    )

    # Zero-guillotine rig: keep body_alpha == fg_alpha; keep 100% of frilly shorts ruffle & crossed ankles!
    body_alpha = fg_alpha

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    upper_w = np.clip((580.0 - yy) / 60.0, 0.0, 1.0)
    torso_w = v2.poly_mask([(190, 560), (225, 180), (540, 180), (595, 560)], blur=22.0) * upper_w
    wrist_excl = v2.poly_mask([(262, 352), (336, 352), (344, 465), (250, 465)], blur=12.0)
    head_w = v2.make_cranium_mask((190, 52, 542, 404), neck_y_top=364.0, neck_y_bot=404.0, blur=14.0, exclude_mask=wrist_excl)
    legs_w = v2.make_plateau_poly_mask([(716, 82), (912, 82), (912, 328), (716, 328)], inner_erode=2, blur=16.0)
    hair_r = v2.poly_mask([(475, 266), (610, 266), (600, 515), (470, 515)], blur=18.0) * upper_w * (1.0 - head_w)
    hair_l = v2.poly_mask([(180, 250), (275, 250), (275, 500), (175, 500)], blur=14.0) * upper_w * (1.0 - head_w)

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
        "legs_w": legs_w,
        "rig": build_char_rig("09", fg_base) if build_rig else None,
        "torso_w": torso_w,
        "head_w": head_w,
        "hair_r": hair_r,
        "hair_l": hair_l,
        "sunbeams": np.clip(ray1 + 0.72 * ray2, 0.0, 1.0) * window_zone,
        "rim_sun": v2.build_rim_light_mask(fg_alpha, (0.95, -0.45), width_px=8.0, y_range=(60, 460)),
        "motes": motes,
        "steam_wisps": steam_wisps,
    }


def draw_sleep_z(draw: ImageDraw.ImageDraw, cx: float, cy: float, size: float, rgba: tuple[int, int, int, int], width: int = 3) -> None:
    """Soft painterly rounded pastel 'z' letter (drawn on 4x supersampled canvas)."""
    h = size * 0.50
    w = size * 0.42
    pts = [(cx - w, cy - h), (cx + w, cy - h), (cx - w, cy + h), (cx + w, cy + h)]
    draw.line(pts, fill=rgba, width=width, joint="curve")
    rr = width * 0.48
    for vx, vy in pts:
        draw.ellipse([vx - rr, vy - rr, vx + rr, vy + rr], fill=rgba)


def draw_blush_lines(draw: ImageDraw.ImageDraw, cx: float, cy: float, size: float, rgba: tuple[int, int, int, int], width: int = 2) -> None:
    """Delicate anime '//' bashful blush-steam lines."""
    rr = width * 0.46
    for i in range(3):
        ox = (i - 1) * (size * 0.44)
        p0 = (cx + ox - size * 0.16, cy + size * 0.38)
        p1 = (cx + ox + size * 0.18, cy - size * 0.38)
        draw.line([p0, p1], fill=rgba, width=width)
        for vx, vy in (p0, p1):
            draw.ellipse([vx - rr, vy - rr, vx + rr, vy + rr], fill=rgba)


def render_morning_frame(st: dict, xx: np.ndarray, yy: np.ndarray, phase: float) -> np.ndarray:
    t = phase * STORY_SEC
    ang = 2.0 * math.pi * phase
    br = v2.organic_breath(phase)
    yawn_env, doze_env = v2.dual_act_envs(t, 1.18, 1.92, 3.45, 4.25, 6.45, 7.15)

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

    # Main character with sleepy yawn -> drowsy u_u doze acting BEFORE rigid warp
    fg_rgb, open_w = composite_char_scene_with_open("09", st["clean"], st["rig"], t) if st["rig"] is not None else (st["clean"], 1.0)
    fg_rgb = v2.apply_face_micro_acting(
        fg_rgb,
        st["face_micro"],
        open_w=open_w,
        gaze_dx=0.3 * yawn_env,
        gaze_dy=0.5 * yawn_env,
        sparkle_str=0.28 + 0.32 * (1.0 - doze_env),
        brow_lift_px=1.8 * yawn_env - 0.6 * doze_env,
        blush_str=0.10 * yawn_env + 0.08 * doze_env,
    )
    fg_rgb = v2.apply_rim_light(fg_rgb, st["rim_sun"], (255, 224, 172), 0.10 + 0.08 * (0.5 + 0.5 * math.sin(ang)))

    # Rigid hierarchical torso -> cranium anchored at palm-cheek pivot (318, 368), clamped <= 2.1 deg
    torso_deg = math.sin(ang) * 0.6 + 1.0 * yawn_env - 0.7 * doze_env
    torso_dy = -1.8 * br - 2.4 * yawn_env + 0.9 * doze_env
    head_rel_deg = math.sin(ang + 0.4) * 0.6 - 1.5 * yawn_env + 1.6 * doze_env
    dx, dy, _, _ = v2.hierarchical_body_head_disp(
        xx, yy, (360.0, 480.0), torso_deg, torso_dy, st["torso_w"],
        (318.0, 368.0), head_rel_deg, st["head_w"],
        max_torso_deg=1.3, max_head_deg=2.1,
    )

    # Sleepy floppy droopy cat ears (clamped <=3.8 deg) + calm lazy ahoge
    droop = max(yawn_env, doze_env)
    ear_l_deg = max(-3.8, min(3.8, -3.4 * droop - 0.8 * math.sin(ang)))
    ear_r_deg = max(-3.8, min(3.8, 3.4 * droop + 0.8 * math.sin(ang)))
    ahoge_deg = math.sin(ang) * 3.8 - 6.0 * doze_env + 4.8 * yawn_env
    dx, dy = v2.add_kemonomimi_disp(dx, dy, xx, yy, st["face_micro"], ear_l_deg, ear_r_deg, ahoge_deg)

    # Silky hair wave flowing through her ice-blue-lavender tips (masked outside cranium & shoulder)
    dx += st["hair_r"] * v2.silky_wave(yy, ang, 268.0, 260.0, 4.5 + 1.2 * yawn_env, secondary_amp=0.20)
    dx += st["hair_l"] * v2.silky_wave(yy, ang + 0.8, 250.0, 230.0, 2.8, secondary_amp=0.18)

    # Smooth tear-free sleepy stretch-and-curl on crossed raised calves around (795, 332)
    leg_deg = max(-2.2, min(2.2, 1.6 * yawn_env - 0.7 * doze_env + 0.85 * math.sin(ang)))
    ldx, ldy = v2.rot_disp(xx, yy, 795.0, 332.0, leg_deg, st["legs_w"])
    dx += ldx
    dy += ldy

    buf = v2.warp_and_composite(buf, fg_rgb, st["body_alpha"], xx, yy, dx, dy)

    # Warm golden morning sunbeam breathing + floating dust motes (masked to right window corridor)
    beam_str = 6.5 + 8.5 * (0.5 + 0.5 * math.sin(ang)) + 3.0 * doze_env
    buf[..., 0] += st["sunbeams"] * beam_str * 1.00
    buf[..., 1] += st["sunbeams"] * beam_str * 0.90
    buf[..., 2] += st["sunbeams"] * beam_str * 0.68

    ov_fg, fd, ss = v2.new_ss_overlay(4)
    for mx, my, mr, mph, amp in st["motes"]:
        px = mx + math.sin(ang + mph) * amp
        py = my - math.cos(ang + mph * 0.7) * amp * 0.45
        al = int(122 * (0.35 + 0.65 * (0.5 + 0.5 * math.sin(2.0 * ang + mph))))
        fd.ellipse([(px - mr) * ss, (py - mr) * ss, (px + mr) * ss, (py + mr) * ss], fill=(255, 246, 214, al))

    # Soft painterly pastel lavender-gold "z z" sleep wisps floating above ahoge during drowsy doze
    if 3.95 <= t <= 6.80:
        v2.add_radial_glow(buf, xx, yy, 380.0, 88.0, 48.0, 38.0, (216, 192, 248), 0.075 * doze_env)
        for idx, (ox, sz, off, col) in enumerate([
            (356.0, 13.0, 0.00, (176, 152, 232)),
            (380.0, 18.0, 0.32, (238, 186, 112)),
            (404.0, 15.0, 0.64, (196, 164, 240)),
        ]):
            u = ((t - 3.95) / 2.85 + off) % 1.0
            px = ox + math.sin(u * 2.0 * math.pi + idx) * 8.0
            py = 114.0 - u * 66.0
            fade = v2.smoothstep(u / 0.22) * (1.0 - v2.smoothstep((u - 0.68) / 0.32)) * doze_env
            if fade > 0.04:
                draw_sleep_z(fd, px * ss, py * ss, sz * (0.85 + 0.25 * u) * ss, (*col, int(196 * fade)), width=(10 if sz >= 17 else 8))

    for idx, (gx, gy, gr, gph) in enumerate([
        (782.0, 128.0, 3.6, 0.2),
        (884.0, 196.0, 3.2, 1.5),
        (724.0, 268.0, 3.8, 2.8),
        (942.0, 274.0, 3.0, 4.1),
        (660.0, 342.0, 3.4, 5.2),
    ]):
        sp = max(0.0, math.sin(2.0 * ang + gph)) ** 3
        if sp > 0.14:
            v2.draw_star4(fd, gx * ss, gy * ss, gr * (0.65 + 0.6 * sp) * ss, (255, 244, 206, int(196 * sp)))

    fg_arr = v2.resolve_ss_overlay(ov_fg, ss, blur_px=0.55)
    fa = fg_arr[..., 3:4] / 255.0
    buf = buf * (1.0 - fa) + fg_arr[..., :3] * fa

    return np.clip(buf, 0, 255).astype(np.uint8)


# =============================================================================
# Scene 10: Velvet Rose Fairy-Light Boudoir (Dark) — Ribbon-Tugging Hand,
#           Plushie Squeeze, Auto-Detected Fairy Bulbs & Crescent Moon Glow
# =============================================================================

def build_velvet_state(base: np.ndarray, build_rig: bool = True) -> dict:
    char_poly = [[
        (824, 34), (886, 42), (900, 72), (958, 32), (984, 96), (1038, 114), (1040, 198),
        (1002, 230), (1062, 275), (1118, 392), (1134, 510), (1076, 568), (1038, 636),
        (1148, 682), (1170, 718), (1030, 748), (942, 799), (664, 799), (642, 728),
        (658, 678), (748, 632), (636, 628), (648, 594), (722, 588), (734, 536),
        (730, 444), (740, 366), (788, 354), (802, 286), (776, 208), (758, 130), (760, 76),
    ]]
    force_fg = [
        [(775, 110), (975, 110), (1028, 380), (1008, 620), (758, 600), (752, 360)],
        [(760, 80), (826, 80), (826, 166), (760, 166)],
        [(898, 32), (966, 32), (966, 132), (898, 132)],
        [(960, 106), (1040, 106), (1040, 210), (960, 210)],
        [(858, 560), (948, 560), (948, 638), (858, 638)],
        [(826, 34), (882, 34), (878, 98), (828, 98)],
        [(646, 592), (748, 588), (750, 748), (644, 748)],
        [(1026, 668), (1166, 682), (1166, 738), (1020, 748)],
        [(1005, 295), (1076, 360), (1102, 470), (1070, 540), (1005, 530)],
    ]
    force_bg = [
        [(180, 30), (590, 30), (590, 430), (180, 430)],
        [(1056, 30), (1270, 30), (1270, 290), (1056, 290)],
    ]
    fg_alpha, bg_clean, fg_base = v2.extract_fg_bg(
        base, char_poly, force_fg_polys=force_fg, force_bg_polys=force_bg,
        erode_px=4, dilate_px=5, inpaint_dilate_px=3, soften_interior_sigma=1.5,
    )

    # Keep body_alpha intact (zero hole punch through thigh!); animate ribbon-tugging forearm via flat-core warp!
    body_alpha = fg_alpha

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    torso_w = v2.poly_mask([(740, 620), (775, 250), (1040, 250), (1065, 620)], blur=22.0)
    head_w = v2.make_cranium_mask((736, 16, 1060, 326), neck_y_top=288.0, neck_y_bot=326.0, blur=14.0)
    hair_r = v2.poly_mask([(995, 222), (1134, 225), (1138, 560), (995, 560)], blur=18.0) * (1.0 - head_w)
    plush_w = v2.make_plateau_poly_mask(
        [(734, 360), (838, 356), (888, 412), (886, 514), (846, 550), (748, 542), (732, 464)],
        inner_erode=2, blur=16.0,
    )
    arm_tug_w = v2.make_plateau_poly_mask(
        [(872, 554), (938, 534), (990, 496), (1012, 524), (968, 588), (882, 628)],
        inner_erode=2, blur=13.0,
    ) * np.clip(1.0 - plush_w, 0.0, 1.0)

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
        "arm_tug_w": arm_tug_w,
        "rig": build_char_rig("10", fg_base) if build_rig else None,
        "torso_w": torso_w,
        "head_w": head_w,
        "hair_r": hair_r,
        "plush_w": plush_w,
        "rim_warm": v2.build_rim_light_mask(fg_alpha, (-0.90, -0.35), width_px=8.0, y_range=(35, 540)),
        "bulbs": bulbs,
        "motes": motes,
    }


def render_velvet_frame(st: dict, xx: np.ndarray, yy: np.ndarray, phase: float) -> np.ndarray:
    t = phase * STORY_SEC
    ang = 2.0 * math.pi * phase
    br = v2.organic_breath(phase)
    fluster_env, squeeze_env = v2.dual_act_envs(t, 1.05, 1.78, 3.45, 4.25, 6.42, 7.12)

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
        bd.ellipse([px - mr * 2.1, py - mr * 2.1, px + mr * 2.1, py + mr * 2.1], fill=(255, 198, 192, int(al * 0.28)))
        bd.ellipse([px - mr, py - mr, px + mr, py + mr], fill=(255, 224, 184, al))
    bg_arr = np.array(ov_bg.filter(ImageFilter.GaussianBlur(radius=1.2)), dtype=np.float32)
    ba = bg_arr[..., 3:4] / 255.0
    buf = buf * (1.0 - ba) + bg_arr[..., :3] * ba

    # Asynchronous warm fairy-light bulb breathing along headboard/wall
    for idx, (bx, by, br_r) in enumerate(st["bulbs"]):
        tw = 0.05 + 0.14 * (0.5 + 0.5 * math.sin(2.0 * ang + idx * 0.9))
        v2.add_radial_glow(buf, xx, yy, bx, by, br_r, br_r, (255, 206, 132), tw)

    fg_rgb, open_w = composite_char_scene_with_open("10", st["clean"], st["rig"], t) if st["rig"] is not None else (st["clean"], 1.0)
    fg_rgb = v2.apply_face_micro_acting(
        fg_rgb,
        st["face_micro"],
        open_w=open_w,
        gaze_dx=-2.2 * fluster_env,
        gaze_dy=1.2 * fluster_env,
        sparkle_str=0.35 + 0.65 * fluster_env,
        brow_lift_px=1.6 * fluster_env - 1.2 * squeeze_env,
        blush_str=0.14 * fluster_env + 0.22 * squeeze_env,
    )
    fg_rgb = v2.apply_rim_light(fg_rgb, st["rim_warm"], (255, 198, 138), 0.10 + 0.08 * (0.5 + 0.5 * math.sin(ang)) + 0.05 * squeeze_env)

    torso_deg = math.sin(ang) * 0.7 + 0.9 * fluster_env - 1.0 * squeeze_env
    torso_dy = -1.9 * br + 1.0 * squeeze_env
    head_rel_deg = math.sin(ang + 0.4) * 0.8 + 1.9 * fluster_env - 2.0 * squeeze_env
    dx, dy, _, _ = v2.hierarchical_body_head_disp(
        xx, yy, (900.0, 560.0), torso_deg, torso_dy, st["torso_w"],
        (886.0, 298.0), head_rel_deg, st["head_w"],
        max_torso_deg=1.3, max_head_deg=2.3,
    )

    # Rigid soft-edge plushie cuddle lift (gentle translation so slip-dress neckline never stretches!)
    shy_hold = max(fluster_env, squeeze_env)
    dx += st["plush_w"] * (1.0 * shy_hold)
    dy += st["plush_w"] * (-2.0 * shy_hold)

    # Smooth articulated flat-core stocking-ribbon fidget forearm warp (+/-1.5 deg around elbow)
    tug_deg = 0.7 * math.sin(ang) + 1.4 * fluster_env * math.sin(3.0 * ang) + 0.9 * squeeze_env * math.sin(2.0 * ang)
    tug_deg = max(-1.5, min(1.5, tug_deg))
    adx, ady = v2.rot_disp(xx, yy, 992.0, 502.0, tug_deg, st["arm_tug_w"])
    dx += adx
    dy += ady

    # Startled double ear perk ("piku! piku!") into shy flat pin-back (clamped <=4.0 deg)
    tw_l = v2.piku_ear_twitch(t, 1.08) + 0.72 * v2.piku_ear_twitch(t, 1.42)
    tw_r = v2.piku_ear_twitch(t, 1.12) + 0.72 * v2.piku_ear_twitch(t, 1.46)
    ear_l_deg = max(-4.0, min(4.0, 2.0 * fluster_env - 3.6 * tw_l - 3.8 * squeeze_env))
    ear_r_deg = max(-4.0, min(4.0, -2.0 * fluster_env + 3.6 * tw_r + 3.8 * squeeze_env))
    ahoge_deg = math.sin(ang) * 4.5 - 7.0 * fluster_env + 7.2 * squeeze_env * math.sin(ang * 3.0)
    dx, dy = v2.add_kemonomimi_disp(dx, dy, xx, yy, st["face_micro"], ear_l_deg, ear_r_deg, ahoge_deg)

    dx += st["hair_r"] * v2.silky_wave(yy, ang, 222.0, 250.0, 5.2 + 1.5 * squeeze_env, secondary_amp=0.22)

    buf = v2.warp_and_composite(buf, fg_rgb, st["body_alpha"], xx, yy, dx, dy)

    # Delicate soft airbrushed anime "//" bashful blush-steam lines (4x supersampled AA)
    if 4.10 <= t <= 6.70:
        u = (t - 4.10) / 2.60
        fade = v2.smoothstep(u / 0.16) * (1.0 - v2.smoothstep((u - 0.72) / 0.28)) * squeeze_env
        ov_bl, bd_bl, ss = v2.new_ss_overlay(4)
        draw_blush_lines(bd_bl, 742.0 * ss, (128.0 - 8.0 * math.sin(u * math.pi * 2.0)) * ss, 22.0 * ss, (255, 134, 166, int(172 * fade)), width=8)
        if 4.45 <= t <= 6.45:
            puff_u = ((t - 4.45) / 1.00) % 1.0
            px = 736.0 - puff_u * 26.0
            py = 166.0 - puff_u * 34.0
            pf = v2.smoothstep(puff_u / 0.25) * (1.0 - v2.smoothstep((puff_u - 0.55) / 0.45)) * fade
            r_p = 6.0 + 7.0 * puff_u
            bd_bl.ellipse([(px - r_p) * ss, (py - r_p) * ss, (px + r_p) * ss, (py + r_p) * ss], fill=(255, 206, 222, int(115 * pf)))
        bl_arr = v2.resolve_ss_overlay(ov_bl, ss, blur_px=0.85)
        ba_bl = bl_arr[..., 3:4] / 255.0
        buf = buf * (1.0 - ba_bl) + bl_arr[..., :3] * ba_bl

    return np.clip(buf, 0, 255).astype(np.uint8)


# =============================================================================
# Scene 11: Champagne Dusk Vanity Mirror (Dark) — Raised Hair-Tucking Arm,
#           Chasing Vanity Mirror Bulbs, Perfume Glints & Chiffon Robe Wave
# =============================================================================

def build_vanity_state(base: np.ndarray, build_rig: bool = True) -> dict:
    char_poly = [[
        (826, 46), (892, 56), (906, 104), (976, 68), (984, 148), (1038, 158), (1036, 252),
        (1004, 272), (1048, 344), (1094, 468), (1096, 594), (1012, 650), (968, 728),
        (974, 799), (534, 799), (558, 738), (620, 682), (664, 592), (664, 496), (656, 386),
        (672, 286), (722, 266), (734, 186), (744, 106), (752, 46),
    ]]
    force_fg = [
        [(744, 125), (968, 125), (1032, 420), (960, 740), (682, 740), (674, 380)],
        [(752, 46), (818, 46), (818, 148), (752, 148)],
        [(906, 74), (980, 74), (980, 170), (906, 170)],
        [(954, 150), (1036, 150), (1036, 256), (954, 256)],
        [(670, 282), (736, 282), (736, 512), (670, 512)],
        [(828, 54), (890, 54), (886, 126), (830, 126)],
    ]
    force_bg = [
        [(160, 70), (540, 70), (540, 550), (160, 550)],
        [(1060, 120), (1260, 120), (1260, 540), (1060, 540)],
    ]
    fg_alpha, bg_clean, fg_base = v2.extract_fg_bg(
        base, char_poly, force_fg_polys=force_fg, force_bg_polys=force_bg,
        erode_px=4, dilate_px=5, inpaint_dilate_px=3, soften_interior_sigma=1.5,
    )

    # Keep body_alpha intact (zero hole punch through long hair!); animate forearm via flat-core warp!
    body_alpha = fg_alpha

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    torso_w = v2.poly_mask([(640, 720), (710, 290), (1010, 290), (1055, 720)], blur=22.0)
    arm_l_w = v2.make_plateau_poly_mask(
        [(658, 286), (736, 282), (738, 405), (718, 504), (664, 500), (654, 392)],
        inner_erode=2, blur=18.0,
    )
    head_w = v2.make_cranium_mask((712, 32, 1056, 358), neck_y_top=318.0, neck_y_bot=358.0, blur=14.0, exclude_mask=arm_l_w)
    arm_l_w = arm_l_w * (1.0 - head_w)
    hair_r = v2.poly_mask([(985, 264), (1125, 264), (1130, 620), (985, 620)], blur=18.0) * (1.0 - head_w)
    robe_w = v2.poly_mask([(955, 475), (1085, 475), (1080, 730), (950, 730)], blur=20.0)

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
        "arm_l_w": arm_l_w,
        "rig": build_char_rig("11", fg_base) if build_rig else None,
        "torso_w": torso_w,
        "head_w": head_w,
        "hair_r": hair_r,
        "robe_w": robe_w,
        "rim_bulb": v2.build_rim_light_mask(fg_alpha, (-1.0, -0.20), width_px=8.5, y_range=(45, 620)),
        "mirror_inner": inner,
        "bulbs": bulbs,
        "glints": glints,
        "motes": motes,
    }


def render_vanity_frame(st: dict, xx: np.ndarray, yy: np.ndarray, phase: float) -> np.ndarray:
    t = phase * STORY_SEC
    ang = 2.0 * math.pi * phase
    br = v2.organic_breath(phase)
    alluring_env, serene_env = v2.dual_act_envs(t, 1.22, 1.96, 3.60, 4.42, 6.45, 7.15)

    buf = st["bg_clean"].copy()

    # Smooth chasing warm champagne glow around brass vanity mirror bulbs
    n_b = max(1, len(st["bulbs"]))
    for idx, (bx, by, br_r) in enumerate(st["bulbs"]):
        tw = 0.04 + 0.13 * (0.5 + 0.5 * math.sin(ang - (idx / n_b) * 2.0 * math.pi))
        v2.add_radial_glow(buf, xx, yy, bx, by, br_r * 1.15, br_r * 1.15, (255, 214, 138), tw)

    if 1.20 <= t <= 3.60:
        su = v2.smoothstep((t - 1.20) / 2.40)
        sc = 115.0 + su * 440.0
        sy0, sy1, sx0, sx1 = 115, 505, 230, 500
        xs_m = xx[sy0:sy1, sx0:sx1]
        ys_m = yy[sy0:sy1, sx0:sx1]
        band = np.exp(-(((xs_m - sc) + (ys_m - 308.0) * 0.45) / 36.0) ** 2) * st["mirror_inner"][sy0:sy1, sx0:sx1]
        fade_m = math.sin(su * math.pi)
        buf[sy0:sy1, sx0:sx1] += (band * 18.0 * fade_m)[..., None] * np.array([1.0, 0.94, 0.84], dtype=np.float32)

    # Crystal perfume bottle sparkle glints + drifting champagne perfume-mist cluster + window bokeh (2x supersampled AA)
    ov_bg, bd, ss = v2.new_ss_overlay(2)
    for gx, gy, gph in st["glints"]:
        sp = max(0.0, math.sin(2.0 * ang + gph)) ** 3
        if sp > 0.12:
            v2.draw_star4(bd, gx * ss, gy * ss, (3.0 + 3.2 * sp) * ss, (255, 240, 206, int(215 * sp)))
    for idx, (px0, py0, off, sz) in enumerate([
        (256.0, 526.0, 0.00, 3.6),
        (288.0, 514.0, 0.25, 2.8),
        (318.0, 504.0, 0.50, 4.0),
        (344.0, 518.0, 0.72, 3.0),
        (304.0, 536.0, 0.15, 2.6),
    ]):
        u = (phase + off) % 1.0
        px = px0 + math.sin(u * 2.0 * math.pi + idx) * 16.0
        py = py0 - u * 112.0
        fade = v2.smoothstep(u / 0.18) * (1.0 - v2.smoothstep((u - 0.65) / 0.35))
        v2.draw_star4(bd, px * ss, py * ss, sz * (0.7 + 0.5 * math.sin(u * math.pi)) * ss, (255, 232, 178, int(205 * fade)))
    for mx, my, mr, mph in st["motes"]:
        px = mx + math.sin(ang + mph) * 10.0
        py = my - math.cos(ang + mph * 0.8) * 12.0
        al = int(96 * (0.35 + 0.65 * (0.5 + 0.5 * math.sin(2.0 * ang + mph))))
        bd.ellipse([(px - mr) * ss, (py - mr) * ss, (px + mr) * ss, (py + mr) * ss], fill=(255, 224, 168, al))
    bg_arr = v2.resolve_ss_overlay(ov_bg, ss, blur_px=0.35)
    ba = bg_arr[..., 3:4] / 255.0
    buf = buf * (1.0 - ba) + bg_arr[..., :3] * ba

    fg_rgb, open_w = composite_char_scene_with_open("11", st["clean"], st["rig"], t) if st["rig"] is not None else (st["clean"], 1.0)
    fg_rgb = v2.apply_face_micro_acting(
        fg_rgb,
        st["face_micro"],
        open_w=open_w,
        gaze_dx=0.0,
        gaze_dy=0.3 * alluring_env,
        sparkle_str=0.45 + 0.45 * alluring_env,
        brow_lift_px=1.0 * alluring_env,
        blush_str=0.09 * alluring_env + 0.10 * serene_env,
    )
    fg_rgb = v2.apply_rim_light(fg_rgb, st["rim_bulb"], (255, 218, 148), 0.11 + 0.09 * (0.5 + 0.5 * math.sin(ang)) + 0.06 * alluring_env)

    torso_deg = math.sin(ang) * 0.6 - 0.8 * alluring_env + 0.8 * serene_env
    torso_dy = -1.9 * br
    head_rel_deg = math.sin(ang + 0.4) * 0.8 - 1.8 * alluring_env + 1.7 * serene_env
    dx, dy, _, _ = v2.hierarchical_body_head_disp(
        xx, yy, (860.0, 620.0), torso_deg, torso_dy, st["torso_w"],
        (838.0, 328.0), head_rel_deg, st["head_w"],
        max_torso_deg=1.3, max_head_deg=2.2,
    )

    # Articulated soft-edge hair-tucking forearm warp (<=1.4 deg around elbow, zero hair shear!)
    arm_deg = max(-1.4, min(1.4, 1.3 * alluring_env - 0.5 * serene_env + 0.45 * math.sin(ang)))
    adx, ady = v2.rot_disp(xx, yy, 690.0, 496.0, arm_deg, st["arm_l_w"])
    dx += adx
    dy += ady

    # Calm poised cat ears (zero comic droop or twitch!) + gentle flowing ahoge
    ear_l_deg = -1.6 * math.sin(ang)
    ear_r_deg = 1.6 * math.sin(ang)
    ahoge_deg = math.sin(ang) * 4.0 - 2.8 * alluring_env + 2.8 * serene_env
    dx, dy = v2.add_kemonomimi_disp(dx, dy, xx, yy, st["face_micro"], ear_l_deg, ear_r_deg, ahoge_deg)

    # Silky hair wave + soft dusty-rose chiffon robe sleeve drift (masked outside cranium & shoulder)
    dx += st["hair_r"] * v2.silky_wave(yy, ang, 264.0, 265.0, 5.0 + 1.5 * alluring_env, secondary_amp=0.22)
    dx += st["robe_w"] * v2.silky_wave(yy, ang + 0.6, 440.0, 210.0, 4.2, secondary_amp=0.20)

    buf = v2.warp_and_composite(buf, fg_rgb, st["body_alpha"], xx, yy, dx, dy)

    return np.clip(buf, 0, 255).astype(np.uint8)


# =============================================================================
# Scene 12: Starry Neon Canopy Daybed (Dark) — Handheld Console Glow Bounce,
#           Rising Pixel-Stars/Hearts, Wink kf1, ^_^ Smile kf2 & Shooting Star
# =============================================================================

def _detect_neon_bulbs(rgb: np.ndarray, arch_mask: np.ndarray) -> list[tuple[float, float, float, tuple[float, float, float]]]:
    """Auto-detect tri-color fairy-light bulbs (#FF7AB8 pink, #82D6FF cyan, #FFD680 gold) preserving native hues."""
    luma = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    sat = rgb.max(axis=2) - rgb.min(axis=2)
    bw = ((luma > 205.0) & (sat > 18.0) & (arch_mask > 0.5)).astype(np.uint8)
    bw = cv2.morphologyEx(bw, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n_lab, labels, stats, centroids = cv2.connectedComponentsWithStats(bw)
    out: list[tuple[float, float, float, tuple[float, float, float]]] = []
    for i in range(1, n_lab):
        area = int(stats[i, cv2.CC_STAT_AREA])
        if 6 <= area <= 450:
            cx, cy = float(centroids[i, 0]), float(centroids[i, 1])
            patch = rgb[labels == i]
            med = np.median(patch, axis=0)
            # Push chroma slightly so pink/cyan/gold fairy glints pop cleanly on indigo canopy
            mean_c = float(med.mean())
            vivid = np.clip(mean_c + (med - mean_c) * 1.45, 95.0, 255.0)
            rad = float(np.clip(math.sqrt(area) * 2.4, 10.0, 28.0))
            out.append((cx, cy, rad, (float(vivid[0]), float(vivid[1]), float(vivid[2]))))
    out.sort(key=lambda b: b[0])
    return out[:36]


def build_canopy_state(base: np.ndarray, build_rig: bool = True) -> dict:
    char_poly = [[
        (504, 174), (546, 176), (558, 224), (608, 218), (618, 286), (620, 344), (608, 404),
        (596, 466), (632, 496), (696, 502), (732, 540), (728, 608), (692, 650), (542, 694),
        (430, 742), (346, 738), (190, 686), (66, 668), (44, 616), (92, 558), (108, 488),
        (46, 392), (42, 330), (96, 344), (118, 412), (138, 318), (168, 294), (190, 356), (170, 444), (156, 514),
        (216, 510), (252, 476), (298, 422), (326, 360), (330, 282), (368, 258), (394, 248), (402, 190),
        (456, 206), (484, 214),
    ]]
    force_fg = [
        [(396, 256), (586, 256), (606, 470), (576, 670), (320, 670), (336, 420)],
        [(526, 536), (696, 504), (728, 570), (692, 622), (546, 636)],
        [(486, 174), (546, 174), (542, 234), (488, 234)],
        [(44, 332), (96, 346), (118, 416), (110, 492), (82, 470)],
        [(138, 318), (170, 296), (188, 356), (168, 456), (154, 514), (124, 492)],
    ]
    force_bg = [
        [(622, 108), (812, 108), (812, 326), (622, 326)],
        [(840, 20), (1272, 20), (1272, 540), (840, 540)],
        [(82, 322), (142, 308), (130, 404), (114, 404)],
        [(170, 420), (290, 270), (324, 270), (322, 358), (290, 422), (208, 516)],
    ]
    fg_alpha, bg_clean, fg_base = v2.extract_fg_bg(
        base, char_poly, force_fg_polys=force_fg, force_bg_polys=force_bg,
        erode_px=4, dilate_px=5, inpaint_dilate_px=3, soften_interior_sigma=1.5,
    )

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    torso_w = v2.poly_mask([(290, 656), (306, 435), (618, 435), (688, 642)], blur=20.0)
    head_w = v2.make_cranium_mask((280, 162, 648, 464), neck_y_top=430.0, neck_y_bot=464.0, blur=14.0)
    hair_l = v2.poly_mask([(205, 390), (345, 390), (345, 650), (205, 650)], blur=18.0) * (1.0 - head_w)
    hair_r = v2.poly_mask([(588, 380), (646, 380), (644, 512), (588, 512)], blur=14.0) * (1.0 - head_w)
    console_w = v2.make_plateau_poly_mask(
        [(546, 546), (694, 508), (728, 566), (696, 616), (564, 636), (518, 608)],
        inner_erode=0, blur=12.0,
    ) * (1.0 - head_w)
    legs_w = v2.poly_mask([(30, 286), (196, 286), (202, 546), (146, 636), (34, 636)], blur=18.0) * (1.0 - torso_w)

    # Sheer gauze canopy curtains on left arch & far-right tie-back drape (window city stays byte-locked!)
    canopy_l = v2.poly_mask([(0, 0), (420, 0), (410, 148), (240, 180), (138, 224), (82, 534), (0, 648)], blur=22.0)
    canopy_w = canopy_l

    arch_mask = v2.poly_mask([(0, 0), (1280, 0), (1280, 168), (0, 168)], blur=6.0)
    bulbs = _detect_neon_bulbs(base, arch_mask)[::2]

    # Sky polygons strictly hugging rooftop silhouettes so skyscrapers stay 100% razor-sharp byte-locked!
    sky_l = v2.poly_mask(
        [(862, 56), (1072, 56), (1072, 354), (1002, 354), (998, 316), (940, 316), (936, 280), (862, 280)],
        blur=4.0,
    )
    sky_r = v2.poly_mask(
        [(1088, 56), (1194, 56), (1194, 288), (1146, 288), (1146, 344), (1088, 344)],
        blur=4.0,
    )
    sky_mask = np.clip(sky_l + sky_r, 0.0, 1.0)

    rng = np.random.default_rng(1212)
    twinkles = [
        (float(rng.uniform(874, 1184)), float(rng.uniform(68, 274)), float(rng.uniform(1.8, 3.9)), float(rng.uniform(0, 2 * math.pi)))
        for _ in range(18)
    ]

    return {
        "clean": fg_base,
        "bg_clean": bg_clean,
        "fg_alpha": fg_alpha,
        "face_micro": build_face_micro_data("12", fg_base),
        "rig": build_char_rig("12", fg_base) if build_rig else None,
        "torso_w": torso_w,
        "head_w": head_w,
        "hair_l": hair_l,
        "hair_r": hair_r,
        "console_w": console_w,
        "legs_w": legs_w,
        "canopy_w": canopy_w,
        "rim_screen": v2.build_rim_light_mask(fg_alpha, (0.85, 0.55), width_px=7.5, y_range=(280, 620)),
        "rim_neon": v2.build_rim_light_mask(fg_alpha, (0.90, -0.40), width_px=7.5, y_range=(175, 440)),
        "bulbs": bulbs,
        "sky_mask": sky_mask,
        "twinkles": twinkles,
    }


def _ear_twitch(t: float, t0: float, dur: float = 0.24) -> float:
    if not (t0 <= t <= t0 + dur):
        return 0.0
    u = (t - t0) / dur
    return math.sin(u * 2.0 * math.pi) * math.sin(u * math.pi)


def render_canopy_frame(st: dict, xx: np.ndarray, yy: np.ndarray, phase: float) -> np.ndarray:
    t = phase * STORY_SEC
    ang = 2.0 * math.pi * phase
    br = v2.organic_breath(phase)
    focus_env, blep_env = v2.dual_act_envs(t, 0.74, 1.42, 3.38, 4.18, 6.42, 7.12)

    # Sheer canopy gauze breeze on left arch + right tie-back drape (city skyline byte-locked!)
    curtain_dx = st["canopy_w"] * np.sin(ang + yy / 155.0) * 2.8
    buf = v2.apply_warp(st["bg_clean"], xx, yy, curtain_dx, np.zeros_like(curtain_dx))

    for idx, (bx, by, br_r, col) in enumerate(st["bulbs"]):
        tw = 0.06 + 0.15 * (0.5 + 0.5 * math.sin(2.0 * ang + idx * 0.95))
        v2.add_radial_glow(buf, xx, yy, bx, by, br_r * 0.72, br_r * 0.72, col, tw)

    # Neon wall sign breathing halo (gamepad magenta/cyan + crescent moon gold)
    sign_p = 0.5 + 0.5 * math.sin(ang + 0.6)
    v2.add_radial_glow(buf, xx, yy, 706.0, 232.0, 128.0, 96.0, (255, 108, 206), 0.05 + 0.09 * sign_p)
    v2.add_radial_glow(buf, xx, yy, 696.0, 226.0, 110.0, 88.0, (118, 232, 255), 0.04 + 0.08 * (1.0 - sign_p))
    v2.add_radial_glow(buf, xx, yy, 712.0, 152.0, 58.0, 44.0, (255, 226, 138), 0.04 + 0.06 * (0.5 + 0.5 * math.sin(2.0 * ang)))

    # Windowsill pixel-star lamp warm breathing glow + subtle iced drink accent
    lamp_p = 0.5 + 0.5 * math.sin(ang - 0.5)
    v2.add_radial_glow(buf, xx, yy, 876.0, 442.0, 74.0, 74.0, (255, 224, 132), 0.08 + 0.09 * lamp_p)
    v2.add_radial_glow(buf, xx, yy, 972.0, 496.0, 40.0, 54.0, (164, 218, 255), 0.04 + 0.05 * lamp_p)

    # Twinkling stars + 2 sleek diagonal shooting stars masked cleanly to sky_mask (2x supersampled AA)
    ov_sky, sd, ss = v2.new_ss_overlay(2)
    for sx, sy, sr, sph in st["twinkles"]:
        sp = 0.25 + 0.75 * (0.5 + 0.5 * math.sin(2.0 * ang + sph))
        v2.draw_star4(sd, sx * ss, sy * ss, sr * (0.65 + 0.52 * sp) * ss, (218, 240, 255, int(205 * sp)))
    for bx_w, by_w, b_col, b_ph in [
        (912.0, 218.0, (142, 232, 255), 0.4),
        (968.0, 196.0, (255, 168, 224), 1.9),
        (1038.0, 236.0, (255, 226, 152), 3.4),
        (1118.0, 208.0, (162, 238, 255), 4.7),
    ]:
        bp = max(0.0, math.sin(2.0 * ang + b_ph)) ** 2
        sd.ellipse([(bx_w - 5.5) * ss, (by_w - 5.5) * ss, (bx_w + 5.5) * ss, (by_w + 5.5) * ss], fill=(*b_col, int(92 * bp)))
        sd.ellipse([(bx_w - 2.0) * ss, (by_w - 2.0) * ss, (bx_w + 2.0) * ss, (by_w + 2.0) * ss], fill=(255, 255, 255, int(165 * bp)))
    for t0, t1, x0, y0, dx_m, dy_m, tail_col, core_col in [
        (1.55, 2.85, 1188.0, 86.0, -322.0, 146.0, (150, 236, 255), (255, 255, 255)),
        (4.20, 5.75, 1146.0, 108.0, -268.0, 142.0, (255, 162, 220), (255, 244, 198)),
    ]:
        if t0 <= t <= t1:
            u = (t - t0) / (t1 - t0)
            mx0 = x0 + u * dx_m
            my0 = y0 + u * dy_m
            al = v2.smoothstep(u / 0.16) * (1.0 - v2.smoothstep((u - 0.62) / 0.38))
            sd.line([(mx0 * ss, my0 * ss), ((mx0 - dx_m * 0.24) * ss, (my0 - dy_m * 0.24) * ss)], fill=(*tail_col, int(215 * al)), width=5)
            sd.ellipse([(mx0 - 3) * ss, (my0 - 3) * ss, (mx0 + 3) * ss, (my0 + 3) * ss], fill=(*core_col, int(242 * al)))
    sky_arr = v2.resolve_ss_overlay(ov_sky, ss, blur_px=0.35)
    sa = (sky_arr[..., 3:4] / 255.0) * st["sky_mask"][..., None]
    buf = buf * (1.0 - sa) + sky_arr[..., :3] * sa

    fg_rgb, open_w = composite_char_scene_with_open("12", st["clean"], st["rig"], t) if st["rig"] is not None else (st["clean"], 1.0)
    fg_rgb = v2.apply_face_micro_acting(
        fg_rgb,
        st["face_micro"],
        open_w=open_w,
        gaze_dx=2.6 * focus_env,
        gaze_dy=2.2 * focus_env,
        sparkle_str=0.40 + 0.60 * blep_env,
        brow_lift_px=-0.9 * focus_env + 1.8 * blep_env,
        blush_str=0.05 * focus_env + 0.12 * blep_env,
    )
    flash_c = 0.5 + 0.5 * math.sin(4.0 * ang)
    scr_col = (
        132.0 * flash_c + 255.0 * (1.0 - flash_c),
        232.0 * flash_c + 132.0 * (1.0 - flash_c),
        255.0 * flash_c + 206.0 * (1.0 - flash_c),
    )
    fg_rgb = v2.apply_rim_light(fg_rgb, st["rim_screen"], scr_col, 0.08 + 0.10 * focus_env + 0.07 * blep_env)
    fg_rgb = v2.apply_rim_light(fg_rgb, st["rim_neon"], (255, 122, 212), 0.09 + 0.08 * sign_p)

    # Hierarchical rigid SO(2) torso -> cranium kinematics (+1.9 deg down focus, -2.0 deg up blep)
    torso_deg = math.sin(ang) * 0.6 + 0.8 * focus_env - 0.9 * blep_env
    torso_dy = -1.8 * br - 1.5 * blep_env
    head_rel_deg = math.sin(ang + 0.4) * 0.7 + 1.9 * focus_env - 2.0 * blep_env
    dx, dy, _, _ = v2.hierarchical_body_head_disp(
        xx, yy, (462.0, 636.0), torso_deg, torso_dy, st["torso_w"],
        (498.0, 456.0), head_rel_deg, st["head_w"],
        max_torso_deg=1.3, max_head_deg=2.3,
    )

    # Rigid flat-core 2-handed console plateau (+/-1.1 deg, gentle recoil & victory lift!)
    c_deg = max(-1.1, min(1.1, 1.1 * focus_env * math.sin(4.0 * ang) + 0.8 * blep_env * math.sin(2.0 * ang)))
    cdx, cdy = v2.rot_disp(xx, yy, 626.0, 568.0, c_deg, st["console_w"])
    dx += cdx
    dy += cdy - st["console_w"] * (1.3 * focus_env * (0.5 + 0.5 * math.sin(4.0 * ang)) + 2.1 * blep_env)

    # Playful curled-legs sway/cushion bob pivoting cleanly at hip/thigh (clamped <=1.3 deg)
    leg_deg = max(-1.3, min(1.3, math.sin(ang * 2.0) * (0.75 + 0.5 * blep_env) + 0.45 * focus_env * math.sin(4.0 * ang)))
    ldx, ldy = v2.rot_disp(xx, yy, 184.0, 608.0, leg_deg, st["legs_w"])
    dx += ldx
    dy += ldy

    # Focused double ぴくぴく ear twitch (1.25s, 2.35s) -> perked triumphant ears + 3x ahoge wag on blep
    piku = _ear_twitch(t, 1.25) + _ear_twitch(t, 2.35)
    ear_l_deg = max(-5.0, min(5.0, 1.8 * focus_env + 3.2 * blep_env + 4.8 * piku))
    ear_r_deg = max(-5.0, min(5.0, -1.8 * focus_env - 3.2 * blep_env - 4.8 * piku))
    ahoge_deg = math.sin(ang) * 4.0 - 3.5 * focus_env + 11.0 * blep_env * math.sin(3.0 * ang)
    dx, dy = v2.add_kemonomimi_disp(dx, dy, xx, yy, st["face_micro"], ear_l_deg, ear_r_deg, ahoge_deg)

    # Soft flowing twin hair waves (left cascade + subtle right strand, strictly below twin buns & outside shoulders)
    dx += st["hair_l"] * v2.silky_wave(yy, ang, 368.0, 290.0, 4.8 + 1.4 * blep_env, secondary_amp=0.22)
    dx += st["hair_r"] * v2.silky_wave(yy, ang + 0.8, 368.0, 220.0, 2.8 + 1.0 * blep_env, secondary_amp=0.20)

    buf = v2.warp_and_composite(buf, fg_rgb, st["fg_alpha"], xx, yy, dx, dy)

    # Alternating cyan/magenta console up-light combo flash -> golden-cyan victory glow + chin bounce
    flash = 0.5 + 0.5 * math.sin(4.0 * ang)
    cyan_p = 0.06 + 0.14 * flash * focus_env + 0.10 * blep_env
    mag_p = 0.05 + 0.14 * (1.0 - flash) * focus_env + 0.08 * blep_env
    v2.add_radial_glow(buf, xx, yy, 616.0, 560.0, 106.0, 74.0, (132, 232, 255), cyan_p)
    v2.add_radial_glow(buf, xx, yy, 562.0, 536.0, 84.0, 62.0, (255, 132, 206), mag_p)
    v2.add_radial_glow(buf, xx, yy, 520.0, 466.0, 68.0, 48.0, (158, 232, 255), 0.04 + 0.06 * focus_env + 0.05 * blep_env)
    # Soft neon-sign rim kiss on viewer's right edge of her lavender hair & right cat ear
    v2.add_radial_glow(buf, xx, yy, 608.0, 286.0, 56.0, 86.0, (255, 118, 212), 0.04 + 0.06 * sign_p)

    # 6 crisp cyan/gold/pink 4-point stars rising from console during impish blep victory (2x supersampled AA)
    if 3.92 <= t <= 6.85:
        ov_p, pd, ps = v2.new_ss_overlay(2)
        specs = [
            (580.0, 514.0, 0.00, (130, 234, 255), 5.8),
            (632.0, 504.0, 0.17, (255, 224, 132), 5.2),
            (606.0, 498.0, 0.34, (255, 142, 206), 4.6),
            (668.0, 512.0, 0.51, (158, 240, 255), 4.4),
            (558.0, 524.0, 0.68, (255, 212, 148), 4.0),
            (646.0, 520.0, 0.84, (255, 152, 218), 4.2),
        ]
        for bx0, by0, off, col, sz in specs:
            u = ((t - 3.92) / 1.65 + off) % 1.0
            px = bx0 + math.sin(u * 2.5 * math.pi + off * 7.0) * 22.0
            py = by0 - u * 116.0
            fade = v2.smoothstep(u / 0.14) * (1.0 - v2.smoothstep((u - 0.65) / 0.35)) * blep_env
            al = int(228 * fade)
            if al >= 8:
                v2.draw_star4(pd, px * ps, py * ps, sz * (0.85 + 0.35 * u) * ps, (*col, al))
        p_arr = v2.resolve_ss_overlay(ov_p, ps, blur_px=0.35)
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
            ("act2 (0.30)", render_fn(st, xx, yy, 0.30)[zy0:zy1, zx0:zx1]),
            ("act3 (0.70)", render_fn(st, xx, yy, 0.70)[zy0:zy1, zx0:zx1]),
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
        f1 = render_fn(st, xx, yy, 0.30)
        f2 = render_fn(st, xx, yy, 0.70)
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
        for col_idx, (lbl, arr) in enumerate([("f0 (base)", f0), ("act2 (0.30)", f1), ("act3 (0.70)", f2), ("flow*4.5", heat)]):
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
                    "-compression_level", "5",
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
