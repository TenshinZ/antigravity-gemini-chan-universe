#!/usr/bin/env python3
"""Build silky 8.0s (128f @ 16fps / 112f @ 14fps, <=3.94 MiB, Loop Count: 0)
KyoAni 3-act 2.5D Live2D + independent rigid child limb sprites + AI keyframe DIS
optical-flow + root-pivoted kemonomimi physics & soulful facial micro-acting
WebPs for the 4-theme Bathroom Series (13-16):
  - 13-rose-bubble-bath-home.webp    (Pearl Light: raised bubble-blowing arm + rainbow bubble
                                      stream kf1 -> radiant open-mouth :D laugh kf2 + prism
                                      sparkles, flickering candles & sunbeams)
  - 14-moonlit-onsen-home.webp       (Emerald Dark: pouring bamboo spout + deep steamy bliss
                                      sigh kf1 -> moon-gazing wonder kf2 + glowing fireflies
                                      over bamboo grove, lantern glow & milk tray bob)
  - 15-penthouse-neon-spa-home.webp  (Neon Dark: raised mocktail toast + cocky smirk kf1 ->
                                      wide-eyed fang cheers grin kf2 + champagne fizz & neon
                                      starburst flare, cyan pool ripples & byte-locked skyline)
  - 16-steamy-mirror-home.webp       (Dual-Tone Dark: "caught!" startle jolt kf1 -> intimate
                                      tender gaze kf2 + painted glass heart glow pulse,
                                      condensation droplets & right shower steam mist)

Reuses core helpers from scripts/build_v2_scenes_live.py and scripts/build_bedroom_scenes_live.py
without modifying either file. Reads ONLY repo-contained assets/13..16-*-base.jpg and assets/v4-keyframes/*.webp.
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

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import build_v2_scenes_live as v2  # noqa: E402
import build_bedroom_scenes_live as br  # noqa: E402

ROOT = v2.ROOT
ASSETS_DIR = v2.ASSETS_DIR
KF_DIR = ASSETS_DIR / "v4-keyframes"

W, H = v2.W, v2.H
STORY_SEC = v2.STORY_SEC
LOOP_SEC = v2.LOOP_SEC
TARGET_BYTES = v2.TARGET_BYTES
MAX_BYTES = v2.MAX_BYTES
LADDER = v2.LADDER
SCENES = ["13", "14", "15", "16"]

CHAR_CONFIGS = {
    "13": {
        "roi": (225, 620, 40, 395),
        "kf1": "13_bubble_blow",
        "kf2": "13_joyful_laugh",
        "blink_kf": "13_bubble_smile",
        "eyes": [(372, 186, 452, 284), (470, 174, 542, 266)],
        "face_oval": (368, 168, 548, 344),
        "zoom": (315, 565, 60, 350),
    },
    "14": {
        "roi": (740, 1160, 50, 455),
        "kf1": "14_steamy_bliss",
        "kf2": "14_moon_wonder",
        "blink_kf": "14_onsen_smile",
        "eyes": [(856, 248, 936, 344), (954, 240, 1038, 326)],
        "face_oval": (850, 220, 1044, 374),
        "zoom": (815, 1068, 86, 372),
    },
    "15": {
        "roi": (210, 490, 25, 315),
        "kf1": "15_cocky_smirk",
        "kf2": "15_fang_toast",
        "blink_kf": "15_penthouse_smile",
        "eyes": [(314, 152, 380, 222), (376, 180, 434, 250)],
        "face_oval": (308, 138, 438, 278),
        "zoom": (270, 472, 36, 282),
    },
    "16": {
        "roi": (180, 650, 20, 440),
        "kf1": "16_caught_startle",
        "kf2": "16_tender_gaze",
        "blink_kf": "16_steamy_smile",
        "eyes": [(336, 232, 418, 328), (448, 218, 542, 308)],
        "face_oval": (328, 196, 548, 366),
        "zoom": (290, 558, 48, 360),
    },
}

# 1:1 wall-clock 8.0s timelines: analytical 3-layer blink + blink-masked closed-eye pose transitions
SCENE_TIMELINES = {
    "13": [
        (0.00, 0.40, "hold", "base", "base"),
        (0.40, 0.76, "blink", "base", "base"),
        (0.76, 0.92, "hold", "base", "base"),
        (0.92, 1.50, "trans", "base", "kf1"),
        (1.50, 3.48, "hold", "kf1", "kf1"),
        (3.48, 4.08, "trans", "kf1", "kf2"),
        (4.08, 6.48, "hold", "kf2", "kf2"),
        (6.48, 7.08, "trans", "kf2", "base"),
        (7.08, 8.00, "hold", "base", "base"),
    ],
    "14": [
        (0.00, 0.56, "hold", "base", "base"),
        (0.56, 0.94, "blink", "base", "base"),
        (0.94, 1.32, "hold", "base", "base"),
        (1.32, 1.98, "trans", "base", "kf1"),
        (1.98, 3.56, "hold", "kf1", "kf1"),
        (3.56, 4.34, "trans", "kf1", "kf2"),
        (4.34, 6.46, "hold", "kf2", "kf2"),
        (6.46, 7.12, "trans", "kf2", "base"),
        (7.12, 8.00, "hold", "base", "base"),
    ],
    "15": [
        (0.00, 0.36, "hold", "base", "base"),
        (0.36, 0.72, "blink", "base", "base"),
        (0.72, 0.86, "hold", "base", "base"),
        (0.86, 1.44, "trans", "base", "kf1"),
        (1.44, 3.42, "hold", "kf1", "kf1"),
        (3.42, 4.02, "trans", "kf1", "kf2"),
        (4.02, 6.48, "hold", "kf2", "kf2"),
        (6.48, 7.08, "trans", "kf2", "base"),
        (7.08, 8.00, "hold", "base", "base"),
    ],
    "16": [
        (0.00, 0.68, "hold", "base", "base"),
        (0.68, 1.32, "trans", "base", "kf1"),
        (1.32, 3.16, "hold", "kf1", "kf1"),
        (3.16, 3.90, "trans", "kf1", "kf2"),
        (3.90, 6.62, "hold", "kf2", "kf2"),
        (6.62, 7.24, "trans", "kf2", "base"),
        (7.24, 7.60, "blink", "base", "base"),
        (7.60, 8.00, "hold", "base", "base"),
    ],
}

POSE_OPENNESS = {
    "13": {"base": 1.0, "half": 0.42, "closed": 0.0, "kf1": 1.0, "kf1_half": 0.42, "kf2": 0.0},
    "14": {"base": 1.0, "half": 0.42, "closed": 0.0, "kf1": 0.35, "kf1_half": 0.16, "kf2": 1.0},
    "15": {"base": 1.0, "half": 0.42, "closed": 0.0, "kf1": 1.0, "kf1_half": 0.42, "kf2": 1.0},
    "16": {"base": 1.0, "half": 0.42, "closed": 0.0, "kf1": 1.0, "kf1_half": 0.42, "kf2": 1.0},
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
    "13": {
        "ear_l": {"box": (288, 88, 368, 182), "root": (342.0, 162.0)},
        "ear_r": {"box": (450, 22, 526, 138), "root": (478.0, 118.0)},
        "ahoge": {"box": (398, 26, 446, 108), "root": (422.0, 102.0)},
        "irises": [(412.0, 244.0, 17.0), (504.0, 230.0, 16.0)],
        "brows": [(374, 184, 436, 208), (472, 170, 526, 194)],
        "cheeks": [(406.0, 282.0, 24.0, 14.0), (510.0, 266.0, 22.0, 13.0)],
    },
    "14": {
        "ear_l": {"box": (788, 106, 854, 190), "root": (838.0, 168.0)},
        "ear_r": {"box": (998, 76, 1076, 178), "root": (1026.0, 158.0)},
        "ahoge": {"box": (892, 50, 954, 134), "root": (914.0, 126.0)},
        "irises": [(898.0, 294.0, 16.0), (996.0, 290.0, 16.0)],
        "brows": [(874, 236, 922, 258), (972, 232, 1020, 254)],
        "cheeks": [(892.0, 328.0, 25.0, 14.0), (1002.0, 324.0, 25.0, 14.0)],
    },
    "15": {
        "ear_l": {"box": (296, 38, 358, 114), "root": (332.0, 98.0)},
        "ear_r": {"box": (414, 82, 466, 150), "root": (432.0, 132.0)},
        "ahoge": {"box": (382, 42, 422, 94), "root": (398.0, 88.0)},
        "irises": [(348.0, 188.0, 14.0), (405.0, 214.0, 13.0)],
        "brows": [(326, 142, 374, 160), (390, 170, 430, 190)],
        "cheeks": [(338.0, 214.0, 19.0, 11.0), (404.0, 236.0, 18.0, 11.0)],
    },
    "16": {
        "ear_l": {"box": (264, 82, 356, 182), "root": (326.0, 158.0)},
        "ear_r": {"box": (466, 50, 558, 166), "root": (498.0, 142.0)},
        "ahoge": {"box": (384, 14, 434, 108), "root": (408.0, 100.0)},
        "irises": [(374.0, 278.0, 17.0), (494.0, 266.0, 17.0)],
        "brows": [(352, 220, 400, 242), (468, 206, 518, 228)],
        "cheeks": [(368.0, 314.0, 27.0, 15.0), (500.0, 304.0, 27.0, 15.0)],
    },
}


def build_face_micro_data(key: str, fg_base: np.ndarray) -> dict:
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
    fx0, fx1 = max(0, int(min(all_x) - 36)), min(W, int(max(all_x) + 36))
    fy0, fy1 = max(0, int(min(all_y) - 24)), min(H, int(max(all_y) + 28))

    cheek_m = np.zeros((H, W), dtype=np.float32)
    for cx, cy, rx, ry in cfg["cheeks"]:
        cheek_m = np.maximum(cheek_m, np.exp(-(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2) * 1.55))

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

    # Closed-eye counterparts for resting blinks (on scene 14, derive downward lid from kf1_steamy_bliss)
    om = POSE_OPENNESS[key]
    blink_src = roi_kf1 if key == "14" else roi_blink
    roi_base_cl = roi_base * (1.0 - eye_m) + blink_src * eye_m
    roi_kf1_cl = roi_kf1 if om["kf1"] <= 0.05 else (roi_kf1 * (1.0 - eye_m) + blink_src * eye_m)
    roi_kf2_cl = roi_kf2 if om["kf2"] <= 0.05 else (roi_kf2 * (1.0 - eye_m) + blink_src * eye_m)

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
    }


def draw_soap_bubble(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, alpha_f: float, ss: int = 1) -> None:
    if r < 3 or alpha_f <= 0.03:
        return
    al = int(112 * alpha_f)
    w_o = max(1, int(round(1.6 * ss)))
    draw.ellipse([(cx - r) * ss, (cy - r) * ss, (cx + r) * ss, (cy + r) * ss], fill=(240, 250, 255, int(22 * alpha_f)), outline=(255, 224, 245, al), width=w_o)
    draw.arc([(cx - r + 1.5) * ss, (cy - r + 1.5) * ss, (cx + r - 1.5) * ss, (cy + r - 1.5) * ss], start=200, end=310, fill=(185, 242, 255, int(128 * alpha_f)), width=w_o)
    draw.arc([(cx - r + 2.2) * ss, (cy - r + 2.2) * ss, (cx + r - 2.2) * ss, (cy + r - 2.2) * ss], start=20, end=100, fill=(255, 200, 228, int(104 * alpha_f)), width=w_o)
    hx, hy, hr = cx - r * 0.36, cy - r * 0.36, max(1.6, r * 0.16)
    draw.ellipse([(hx - hr) * ss, (hy - hr) * ss, (hx + hr) * ss, (hy + hr) * ss], fill=(255, 255, 255, int(192 * alpha_f)))


# =============================================================================
# Scene 13: Parisian Rose Bubble Bath (Pearl Light) — Raised Bubble-Catching Arm,
#           Drifting Iridescent Soap Bubbles, Flickering Candles & Prism Beams
# =============================================================================

def build_bubble_state(base: np.ndarray, build_rig: bool = True) -> dict:
    char_poly = [[
        (368, 38), (434, 48), (452, 74), (518, 22), (526, 124), (566, 148), (566, 214),
        (578, 286), (612, 282), (634, 272), (652, 258), (660, 266), (652, 322), (628, 358),
        (588, 446), (578, 492), (636, 520), (748, 578),
        (766, 628), (644, 650), (626, 706), (554, 738), (464, 678), (374, 598), (318, 560),
        (246, 520), (226, 434), (242, 336), (288, 272), (264, 240), (264, 166), (290, 90),
    ]]
    force_fg = [
        [(312, 110), (515, 110), (550, 360), (538, 600), (320, 560), (300, 320)],
        [(288, 90), (368, 90), (368, 178), (288, 178)],
        [(264, 166), (336, 166), (336, 266), (264, 266)],
        [(450, 22), (526, 22), (526, 134), (450, 134)],
        [(510, 126), (566, 126), (566, 214), (510, 214)],
        [(398, 28), (446, 28), (444, 104), (398, 104)],
        [(582, 288), (612, 284), (634, 274), (650, 262), (658, 268), (650, 320), (626, 358), (588, 446), (552, 436), (578, 356)],
        [(536, 200), (570, 200), (570, 295), (536, 295)],
    ]
    force_bg = [
        [(700, 20), (1260, 20), (1260, 380), (700, 380)],
        [(20, 40), (235, 40), (235, 290), (20, 290)],
        [(572, 196), (652, 196), (652, 256), (630, 268), (610, 278), (580, 284), (580, 314), (572, 314)],
    ]
    fg_alpha, bg_clean, fg_base = v2.extract_fg_bg(
        base, char_poly, force_fg_polys=force_fg, force_bg_polys=force_bg,
        erode_px=4, dilate_px=5, inpaint_dilate_px=3, soften_interior_sigma=1.6,
    )

    body_alpha = fg_alpha

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    torso_w = v2.poly_mask([(260, 620), (300, 290), (590, 290), (620, 620)], blur=22.0)
    arm_r_w = v2.make_plateau_poly_mask(
        [(552, 266), (658, 264), (656, 336), (618, 412), (556, 466), (536, 392)],
        inner_erode=2, blur=17.0,
    )
    head_w = v2.make_cranium_mask((244, 14, 578, 356), neck_y_top=318.0, neck_y_bot=356.0, blur=14.0, exclude_mask=arm_r_w)
    arm_r_w = arm_r_w * (1.0 - head_w)
    hair_l = v2.poly_mask([(205, 272), (308, 272), (305, 515), (200, 515)], blur=18.0) * (1.0 - head_w)
    bubble_bg_w = v2.ellipse_mask((532, 194, 656, 318), blur=10.0)

    candle_zone = v2.poly_mask([(40, 100), (1260, 100), (1260, 320), (40, 320)], blur=2.0)
    candles = br.detect_bright_bulbs(base, candle_zone, luma_thresh=222.0, min_area=6, max_area=300, max_count=12)

    proj = (xx - 1020.0) * (-0.75) + (yy - 80.0) * 0.66
    perp = (xx - 1020.0) * 0.66 + (yy - 80.0) * 0.75
    ray = np.exp(-((perp - 20.0) / 100.0) ** 2) * np.clip((proj + 50.0) / 140.0, 0.0, 1.0) * np.clip((680.0 - proj) / 260.0, 0.0, 1.0)
    ray_zone = v2.poly_mask([(660, 0), (1280, 0), (1280, 520), (740, 520)], blur=28.0)

    rng = np.random.default_rng(1313)
    bubbles = [(float(rng.uniform(80, 1220)), float(rng.uniform(140, 640)), float(rng.uniform(9, 26)), float(rng.uniform(0, 1)), float(rng.uniform(0, 2 * math.pi))) for _ in range(13)]

    return {
        "clean": fg_base,
        "bg_clean": bg_clean,
        "fg_alpha": fg_alpha,
        "body_alpha": body_alpha,
        "face_micro": build_face_micro_data("13", fg_base),
        "arm_r_w": arm_r_w,
        "bubble_bg_w": bubble_bg_w,
        "rig": build_char_rig("13", fg_base) if build_rig else None,
        "torso_w": torso_w,
        "head_w": head_w,
        "hair_l": hair_l,
        "candles": candles,
        "sunbeams": np.clip(ray, 0.0, 1.0) * ray_zone,
        "rim_sun": v2.build_rim_light_mask(fg_alpha, (0.90, -0.45), width_px=8.0, y_range=(35, 520)),
        "bubbles": bubbles,
    }


def render_bubble_frame(st: dict, xx: np.ndarray, yy: np.ndarray, phase: float) -> np.ndarray:
    t = phase * STORY_SEC
    ang = 2.0 * math.pi * phase
    b_val = v2.organic_breath(phase)
    blow_env, laugh_env = v2.dual_act_envs(t, 0.90, 1.58, 3.42, 4.22, 6.45, 7.15)

    # Synchronized gentle float on intact painted giant soap bubble tracking cradling hand!
    arm_deg = max(-1.5, min(1.5, -1.4 * blow_env + 0.7 * laugh_env + math.sin(ang) * 0.45))
    bx_tip, by_tip = v2.rot_point(612.0, 284.0, 556.0, 448.0, arm_deg)
    buf = v2.apply_warp(st["bg_clean"], xx, yy, st["bubble_bg_w"] * (bx_tip - 612.0), st["bubble_bg_w"] * (by_tip - 284.0))

    # Warm candle halos & gentle prism sunbeam shimmer
    for idx, (cx, cy, cr) in enumerate(st["candles"]):
        fl = 0.05 + 0.11 * (0.5 + 0.5 * math.sin(2.0 * ang + idx * 1.3))
        v2.add_radial_glow(buf, xx, yy, cx, cy, cr * 1.1, cr * 1.1, (255, 214, 134), fl)
    ray_s = 5.5 + 8.0 * (0.5 + 0.5 * math.sin(ang)) + 3.5 * laugh_env
    buf[..., 0] += st["sunbeams"] * ray_s * 1.00
    buf[..., 1] += st["sunbeams"] * ray_s * 0.90
    buf[..., 2] += st["sunbeams"] * ray_s * 0.78

    fg_rgb, open_w = composite_char_scene_with_open("13", st["clean"], st["rig"], t) if st["rig"] is not None else (st["clean"], 1.0)
    fg_rgb = v2.apply_face_micro_acting(
        fg_rgb, st["face_micro"],
        open_w=open_w,
        gaze_dx=2.0 * blow_env, gaze_dy=-1.6 * blow_env,
        sparkle_str=0.45 + 0.55 * blow_env,
        brow_lift_px=1.6 * max(blow_env, laugh_env),
        blush_str=0.08 * blow_env + 0.16 * laugh_env,
    )
    fg_rgb = v2.apply_rim_light(fg_rgb, st["rim_sun"], (255, 228, 198), 0.10 + 0.08 * (0.5 + 0.5 * math.sin(ang)) + 0.05 * laugh_env)

    # Rigid hierarchical torso -> cranium + smooth gentle forearm warp (<=1.5 deg)
    torso_deg = math.sin(ang) * 0.7 + 0.9 * blow_env - 0.9 * laugh_env
    torso_dy = -2.0 * b_val - 1.5 * laugh_env * abs(math.sin(2.0 * ang))
    head_rel_deg = math.sin(ang + 0.4) * 0.8 - 1.9 * blow_env + (1.8 + 0.45 * math.sin(3.0 * ang)) * laugh_env
    dx, dy, _, _ = v2.hierarchical_body_head_disp(
        xx, yy, (430.0, 560.0), torso_deg, torso_dy, st["torso_w"],
        (428.0, 305.0), head_rel_deg, st["head_w"],
        max_torso_deg=1.3, max_head_deg=2.3,
    )

    adx, ady = v2.rot_disp(xx, yy, 556.0, 448.0, arm_deg, st["arm_r_w"])
    dx += adx
    dy += ady

    # Cheerful bouncy ears & lively ahoge during open-mouth laugh
    ear_l_deg = 2.6 * blow_env - 3.0 * laugh_env * (0.5 + 0.5 * math.sin(3.0 * ang))
    ear_r_deg = -2.6 * blow_env + 3.0 * laugh_env * (0.5 + 0.5 * math.sin(3.0 * ang))
    ahoge_deg = math.sin(ang) * 4.2 + 4.0 * blow_env + 7.2 * laugh_env * math.sin(3.0 * ang)
    dx, dy = v2.add_kemonomimi_disp(dx, dy, xx, yy, st["face_micro"], ear_l_deg, ear_r_deg, ahoge_deg)

    dx += st["hair_l"] * v2.silky_wave(yy, ang, 272.0, 250.0, 4.8 + 1.4 * laugh_env, secondary_amp=0.22)
    buf = v2.warp_and_composite(buf, fg_rgb, st["body_alpha"], xx, yy, dx, dy)

    # Soft 4x-supersampled iridescent soap bubbles + fresh 6-bubble stream blown from (560, 260)
    ov, od, ss = v2.new_ss_overlay(4)
    for bx0, by0, br_r, off, mph in st["bubbles"]:
        u = (phase + off) % 1.0
        px = bx0 + math.sin(u * 2.0 * math.pi + mph) * 24.0
        py = by0 - u * 165.0
        fade = v2.smoothstep(u / 0.16) * (1.0 - v2.smoothstep((u - 0.72) / 0.28))
        if 20 < py < H - 10:
            draw_soap_bubble(od, px, py, br_r, fade * 0.78, ss=ss)
    if 1.10 <= t <= 3.95:
        for i in range(6):
            u = ((t - 1.10) / 1.65 + i * 0.17) % 1.0
            px = 560.0 + u * (115.0 + i * 16.0) + math.sin(u * 3.0 * math.pi + i) * 14.0
            py = 260.0 - u * (108.0 + (i % 3) * 28.0)
            fade = v2.smoothstep(u / 0.14) * (1.0 - v2.smoothstep((u - 0.70) / 0.30)) * blow_env
            if fade > 0.04:
                draw_soap_bubble(od, px, py, 6.0 + (i % 3) * 4.5 + 4.0 * u, fade * 0.88, ss=ss)
    if 4.05 <= t <= 6.85:
        for i, (sx0, sy0, sr, col) in enumerate([
            (552.0, 148.0, 4.4, (255, 198, 232)),
            (598.0, 192.0, 3.8, (172, 236, 255)),
            (318.0, 124.0, 3.6, (255, 224, 152)),
            (576.0, 120.0, 4.0, (255, 238, 192)),
        ]):
            sp = max(0.0, math.sin(3.0 * ang + i * 1.4)) * laugh_env
            if sp > 0.12:
                v2.draw_star4(od, sx0 * ss, (sy0 - 12.0 * sp) * ss, sr * (0.7 + 0.5 * sp) * ss, (*col, int(206 * sp)))
    for idx_c, (cx_t, cy_t, rx_t, ph_t, col_t) in enumerate([
        (610.0, 562.0, 16.0, 0.1, (255, 232, 240)),
        (724.0, 598.0, 12.0, 1.3, (198, 246, 255)),
        (838.0, 554.0, 18.0, 2.5, (255, 242, 206)),
        (942.0, 616.0, 14.0, 3.8, (255, 214, 238)),
        (1026.0, 574.0, 13.0, 4.9, (214, 248, 255)),
    ]):
        cp = max(0.0, math.sin(2.0 * ang + ph_t)) ** 2
        if cp > 0.10:
            od.ellipse([(cx_t - rx_t) * ss, (cy_t - rx_t * 0.28) * ss, (cx_t + rx_t) * ss, (cy_t + rx_t * 0.28) * ss], fill=(*col_t, int(112 * cp)))
            v2.draw_star4(od, cx_t * ss, cy_t * ss, 3.0 * (0.7 + 0.5 * cp) * ss, (255, 255, 255, int(162 * cp)))
    ov_arr = v2.resolve_ss_overlay(ov, ss, blur_px=0.55)
    oa = ov_arr[..., 3:4] / 255.0
    buf = buf * (1.0 - oa) + ov_arr[..., :3] * oa

    return np.clip(buf, 0, 255).astype(np.uint8)


# =============================================================================
# Scene 14: Moonlit Open-Air Hinoki Onsen (Emerald Dark) — Bamboo Spout Stream,
#           Emerald Water Ripples, Luminous Steam, Lantern Glow & Milk Tray Bob
# =============================================================================

def build_onsen_state(base: np.ndarray, build_rig: bool = True) -> dict:
    char_poly = [[
        (888, 52), (956, 58), (998, 96), (1068, 76), (1076, 158), (1144, 172), (1160, 218),
        (1148, 274), (1164, 344), (1234, 488), (1268, 608), (1186, 678), (944, 690), (748, 674),
        (728, 628), (788, 540), (784, 408), (786, 290), (772, 230), (776, 186), (792, 108),
        (854, 104),
    ]]
    force_fg = [
        [(824, 130), (1040, 130), (1096, 420), (1068, 648), (796, 648), (796, 400)],
        [(792, 108), (854, 108), (854, 188), (792, 188)],
        [(774, 186), (824, 186), (824, 270), (774, 270)],
        [(854, 96), (998, 96), (998, 162), (854, 162)],
        [(996, 78), (1074, 78), (1074, 168), (996, 168)],
        [(1062, 158), (1158, 158), (1158, 276), (1062, 276)],
        [(882, 56), (968, 56), (968, 148), (882, 148)],
        [(890, 50), (956, 50), (952, 132), (890, 132)],
        [(1050, 270), (1256, 488), (1262, 615), (1140, 660), (1050, 500)],
    ]
    force_bg = [
        [(40, 40), (620, 40), (620, 560), (40, 560)],
    ]
    fg_alpha, bg_clean, fg_base = v2.extract_fg_bg(
        base, char_poly, force_fg_polys=force_fg, force_bg_polys=force_bg,
        erode_px=4, dilate_px=5, inpaint_dilate_px=3, soften_interior_sigma=1.6,
    )

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    torso_w = v2.poly_mask([(760, 668), (804, 340), (1140, 340), (1180, 668)], blur=22.0)
    # Wide rigid cranium plateau enclosing BOTH ears, washcloth, hairpins & ENTIRE right braided twin bun!
    head_w = v2.make_cranium_mask((748, 32, 1186, 408), neck_y_top=364.0, neck_y_bot=408.0, blur=14.0)
    hair_r = v2.poly_mask([(1098, 290), (1265, 290), (1268, 625), (1098, 625)], blur=18.0) * (1.0 - head_w)
    tray_w = v2.ellipse_mask((598, 490, 768, 632), blur=12.0)
    bamboo_w = v2.poly_mask([(0, 0), (310, 0), (260, 210), (0, 220)], blur=22.0)
    water_mask = v2.poly_mask([(180, 495), (610, 495), (610, 680), (180, 680)], blur=16.0)

    rng = np.random.default_rng(1414)
    steam_wisps = [(float(rng.uniform(180, 600)), float(rng.uniform(475, 590)), float(rng.uniform(0, 1)), float(rng.uniform(26, 48))) for _ in range(6)]
    stream_drops = [(float(rng.uniform(0, 1)), float(rng.uniform(-4, 4))) for _ in range(14)]

    return {
        "clean": fg_base,
        "bg_clean": bg_clean,
        "fg_alpha": fg_alpha,
        "face_micro": build_face_micro_data("14", fg_base),
        "rig": build_char_rig("14", fg_base) if build_rig else None,
        "torso_w": torso_w,
        "head_w": head_w,
        "hair_r": hair_r,
        "tray_w": tray_w,
        "bamboo_w": bamboo_w,
        "water_mask": water_mask,
        "rim_moon": v2.build_rim_light_mask(fg_alpha, (-0.90, -0.50), width_px=8.0, y_range=(55, 520)),
        "rim_lantern": v2.build_rim_light_mask(fg_alpha, (-1.0, 0.15), width_px=7.0, y_range=(240, 560)),
        "steam_wisps": steam_wisps,
        "stream_drops": stream_drops,
    }


def render_onsen_frame(st: dict, xx: np.ndarray, yy: np.ndarray, phase: float) -> np.ndarray:
    t = phase * STORY_SEC
    ang = 2.0 * math.pi * phase
    b_val = v2.organic_breath(phase)
    bliss_env, wonder_env = v2.dual_act_envs(t, 1.28, 2.04, 3.48, 4.53, 6.44, 7.18)

    # Gentle bamboo breeze + subtle emerald water shimmer & milk tray bobbing
    bg_dx = st["bamboo_w"] * np.sin(ang + yy / 140.0) * 2.4 + st["water_mask"] * np.sin(2.0 * ang + yy / 16.0) * 1.4
    bg_dy = st["tray_w"] * (math.sin(ang * 2.0) * 2.6)
    buf = v2.apply_warp(st["bg_clean"], xx, yy, bg_dx, bg_dy)

    # Warm stone lantern (ishidoro) glow at (140, 360) + luminous moon halo at (345, 58)
    v2.add_radial_glow(buf, xx, yy, 140.0, 360.0, 88.0, 82.0, (255, 204, 120), 0.08 + 0.10 * (0.5 + 0.5 * math.sin(2.0 * ang)))
    v2.add_radial_glow(buf, xx, yy, 345.0, 58.0, 86.0, 82.0, (196, 238, 255), 0.05 + 0.06 * (0.5 + 0.5 * math.sin(ang)) + 0.06 * wonder_env)

    # Continuous bamboo spout water stream + expanding concentric emerald ripples (2x supersampled AA)
    ov_w, wd, ss = v2.new_ss_overlay(2)
    for k in range(3):
        u = (phase * 2.0 + k / 3.0) % 1.0
        rx, ry = 20.0 + u * 115.0, 6.0 + u * 28.0
        al = int(96 * (1.0 - u) * v2.smoothstep(u / 0.12))
        wd.ellipse([(416 - rx) * ss, (514 - ry) * ss, (416 + rx) * ss, (514 + ry) * ss], outline=(196, 255, 240, al), width=3)
    for ca_i, (a0, a1, rr_c, ph_c) in enumerate([(18, 92, 54.0, 0.0), (145, 224, 72.0, 1.9), (262, 336, 44.0, 3.6)]):
        cp_e = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(2.0 * ang + ph_c))
        wd.arc([(416 - rr_c) * ss, (514 - rr_c * 0.25) * ss, (416 + rr_c) * ss, (514 + rr_c * 0.25) * ss], start=a0, end=a1, fill=(142, 255, 228, int(124 * cp_e)), width=3)
    for u0, xj in st["stream_drops"]:
        u = (phase * 4.0 + u0) % 1.0
        px = 352.0 + u * 64.0 + xj * (0.5 + 0.5 * u)
        py = 420.0 + (u ** 1.6) * 94.0
        wd.line([(px * ss, py * ss), ((px + 4.0) * ss, (py + 12.0) * ss)], fill=(224, 255, 250, int(135 * (1.0 - 0.3 * u))), width=3)
    w_arr = v2.resolve_ss_overlay(ov_w, ss, blur_px=0.85)
    wa = w_arr[..., 3:4] / 255.0
    buf = buf * (1.0 - wa) + w_arr[..., :3] * wa

    # Drifting luminous hot-spring steam wisps (left pool corridor)
    ov_st = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(ov_st)
    for sx0, sy0, off, sr in st["steam_wisps"]:
        u = (phase + off) % 1.0
        px = sx0 + math.sin(u * 2.0 * math.pi + off * 7.0) * 26.0
        py = sy0 - u * 145.0
        fade = v2.smoothstep(u / 0.25) * (1.0 - v2.smoothstep((u - 0.55) / 0.45))
        sd.ellipse([px - sr * 1.4, py - sr * 0.65, px + sr * 1.4, py + sr * 0.65], fill=(214, 245, 238, int(44 * fade)))
    st_arr = np.array(ov_st.filter(ImageFilter.GaussianBlur(radius=9.0)), dtype=np.float32)
    sa = st_arr[..., 3:4] / 255.0
    buf = buf * (1.0 - sa) + st_arr[..., :3] * sa

    # 7 softly glowing golden-emerald fireflies drifting across moonlit bamboo grove in Act III
    if 4.05 <= t <= 7.05:
        ff_env = v2.smoothstep((t - 4.05) / 0.50) * (1.0 - v2.smoothstep((t - 6.45) / 0.60))
        for i, (fx0, fy0, off, col) in enumerate([
            (118.0, 290.0, 0.00, (224, 255, 168)),
            (215.0, 210.0, 0.14, (158, 255, 214)),
            (318.0, 316.0, 0.28, (242, 248, 152)),
            (404.0, 178.0, 0.42, (172, 255, 224)),
            (498.0, 264.0, 0.56, (228, 255, 176)),
            (580.0, 198.0, 0.70, (166, 248, 218)),
            (268.0, 134.0, 0.84, (248, 252, 178)),
        ]):
            fx = fx0 + math.sin(ang * 2.0 + i * 1.1) * 28.0
            fy = fy0 + math.cos(ang + i * 1.5) * 18.0
            pulse = (0.35 + 0.65 * (0.5 + 0.5 * math.sin(3.0 * ang + off * 9.0))) * ff_env
            for tr_k in (1, 2):
                pa_t = ang - tr_k * 0.12
                tx = fx0 + math.sin(pa_t * 2.0 + i * 1.1) * 28.0
                ty = fy0 + math.cos(pa_t + i * 1.5) * 18.0
                v2.add_radial_glow(buf, xx, yy, tx, ty, 5.5 - tr_k, 5.5 - tr_k, col, (0.20 / tr_k) * pulse)
            v2.add_radial_glow(buf, xx, yy, fx, fy, 18.0, 18.0, col, 0.26 * pulse)
            v2.add_radial_glow(buf, xx, yy, fx, fy, 3.8, 3.8, (255, 255, 232), 0.75 * pulse)

    fg_rgb, open_w = composite_char_scene_with_open("14", st["clean"], st["rig"], t) if st["rig"] is not None else (st["clean"], 1.0)
    fg_rgb = v2.apply_face_micro_acting(
        fg_rgb, st["face_micro"],
        open_w=open_w, gaze_dx=-2.2 * wonder_env, gaze_dy=-1.8 * wonder_env,
        sparkle_str=0.30 + 0.65 * wonder_env,
        brow_lift_px=-0.6 * bliss_env + 1.6 * wonder_env,
        blush_str=0.20 * bliss_env + 0.08 * wonder_env,
    )
    fg_rgb = v2.apply_rim_light(fg_rgb, st["rim_moon"], (182, 245, 238), 0.10 + 0.08 * wonder_env)
    fg_rgb = v2.apply_rim_light(fg_rgb, st["rim_lantern"], (255, 206, 134), 0.07 + 0.06 * (0.5 + 0.5 * math.sin(2.0 * ang)))

    # Deep slow bath-relax breathing -> rigid cranium (washcloth locked 100% to skull!)
    torso_deg = math.sin(ang) * 0.6 + 0.9 * bliss_env - 0.9 * wonder_env
    torso_dy = -2.8 * b_val
    head_rel_deg = math.sin(ang + 0.4) * 0.7 + 1.8 * bliss_env - 2.0 * wonder_env
    dx, dy, _, _ = v2.hierarchical_body_head_disp(
        xx, yy, (945.0, 620.0), torso_deg, torso_dy, st["torso_w"],
        (945.0, 382.0), head_rel_deg, st["head_w"],
        max_torso_deg=1.3, max_head_deg=2.3,
    )

    # Ultra-gentle ear motion (<=1.8 deg) strictly outside washcloth junction
    ear_l_deg = max(-1.8, min(1.8, -1.8 * bliss_env + 1.4 * wonder_env))
    ear_r_deg = max(-1.8, min(1.8, 1.8 * bliss_env - 1.4 * wonder_env))
    ahoge_deg = math.sin(ang) * 4.0 - 4.8 * bliss_env + 5.2 * wonder_env
    dx, dy = v2.add_kemonomimi_disp(dx, dy, xx, yy, st["face_micro"], ear_l_deg, ear_r_deg, ahoge_deg)

    dx += st["hair_r"] * v2.silky_wave(yy, ang, 288.0, 260.0, 4.8 + 1.5 * wonder_env, secondary_amp=0.22)
    buf = v2.warp_and_composite(buf, fg_rgb, st["fg_alpha"], xx, yy, dx, dy)

    return np.clip(buf, 0, 255).astype(np.uint8)


# =============================================================================
# Scene 15: 60th-Floor Cyberpunk Penthouse Infinity Spa (Neon Dark) — Raised
#           Mocktail Toast, Cyan Pool Ripples, Glass Rain & Byte-Locked Skyline
# =============================================================================

def build_penthouse_state(base: np.ndarray, build_rig: bool = True) -> dict:
    char_poly = [[
        (342, 38), (386, 44), (402, 72), (466, 82), (466, 138), (478, 168), (472, 198),
        (474, 336), (492, 304), (492, 254), (524, 252), (534, 234), (556, 242), (556, 334),
        (554, 378), (520, 384), (524, 468), (492, 488), (538, 536), (628, 608),
        (696, 742), (694, 799), (478, 799), (474, 704), (452, 650), (358, 668), (222, 666),
        (114, 656), (174, 594), (244, 512), (218, 434), (168, 372), (164, 294), (244, 212),
        (244, 90), (304, 40),
    ]]
    force_fg = [
        [(270, 88), (440, 88), (465, 320), (455, 590), (260, 590), (260, 320)],
        [(244, 90), (298, 90), (298, 168), (244, 168)],
        [(306, 40), (358, 40), (358, 114), (306, 114)],
        [(382, 42), (420, 42), (416, 92), (382, 92)],
        [(416, 84), (466, 84), (466, 148), (416, 148)],
        [(412, 180), (471, 180), (468, 380), (412, 380)],
        [(446, 378), (520, 404), (522, 480), (446, 480)],
        [(496, 256), (550, 256), (550, 376), (484, 388), (482, 344)],
        [(528, 236), (552, 236), (552, 260), (528, 260)],
        [(148, 280), (262, 280), (262, 648), (132, 648)],
    ]
    force_bg = [
        [(620, 20), (1260, 20), (1260, 480), (620, 480)],
        [(720, 620), (1260, 620), (1260, 799), (720, 799)],
        [(476, 140), (618, 140), (618, 232), (524, 232), (524, 252), (476, 252)],
        [(475, 252), (491, 252), (491, 306), (475, 326)],
        [(558, 234), (618, 234), (618, 465), (528, 465), (522, 384), (558, 378)],
    ]
    fg_alpha, bg_clean, fg_base = v2.extract_fg_bg(
        base, char_poly, force_fg_polys=force_fg, force_bg_polys=force_bg,
        erode_px=4, dilate_px=5, inpaint_dilate_px=3, soften_interior_sigma=1.5,
    )

    # Zero-guillotine rig: keep body_alpha == fg_alpha; hair-safe plateau warp on wineglass+hand!
    body_alpha = fg_alpha

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    torso_w = v2.poly_mask([(230, 590), (255, 210), (490, 210), (490, 590)], blur=20.0)
    hair_r_col = v2.poly_mask([(400, 150), (473, 150), (471, 395), (400, 395)], blur=4.5)
    head_w = v2.make_cranium_mask((228, 20, 490, 278), neck_y_top=244.0, neck_y_bot=278.0, blur=14.0)
    toast_w = v2.make_plateau_poly_mask(
        [(488, 230), (562, 230), (562, 384), (524, 434), (472, 418), (480, 336)],
        inner_erode=3, blur=11.0,
    ) * (1.0 - head_w) * (1.0 - hair_r_col)
    hair_l = v2.poly_mask([(135, 190), (252, 190), (242, 460), (125, 460)], blur=18.0) * (1.0 - head_w)
    robe_w = v2.poly_mask([(125, 360), (235, 360), (225, 625), (118, 625)], blur=18.0)
    legs_w = v2.poly_mask([(430, 626), (705, 626), (705, 799), (440, 799)], blur=18.0)
    pool_mask = v2.poly_mask([(400, 620), (1120, 620), (1120, 800), (400, 800)], blur=16.0)
    window_mask = v2.poly_mask([(560, 0), (1280, 0), (1280, 470), (560, 470)], blur=12.0)

    rng = np.random.default_rng(1515)
    rain = [(float(rng.uniform(570, 1265)), float(rng.uniform(0, 450)), float(rng.uniform(22, 48)), float(rng.uniform(0, 1))) for _ in range(30)]

    return {
        "clean": fg_base,
        "bg_clean": bg_clean,
        "fg_alpha": fg_alpha,
        "body_alpha": body_alpha,
        "face_micro": build_face_micro_data("15", fg_base),
        "toast_w": toast_w,
        "rig": build_char_rig("15", fg_base) if build_rig else None,
        "torso_w": torso_w,
        "head_w": head_w,
        "hair_l": hair_l,
        "robe_w": robe_w,
        "legs_w": legs_w,
        "pool_mask": pool_mask,
        "window_mask": window_mask,
        "rim_pool": v2.build_rim_light_mask(fg_alpha, (0.50, 0.85), width_px=8.0, y_range=(280, 660)),
        "rim_neon": v2.build_rim_light_mask(fg_alpha, (-0.90, -0.40), width_px=7.5, y_range=(35, 440)),
        "rain": rain,
    }


def render_penthouse_frame(st: dict, xx: np.ndarray, yy: np.ndarray, phase: float) -> np.ndarray:
    t = phase * STORY_SEC
    ang = 2.0 * math.pi * phase
    b_val = v2.organic_breath(phase)
    smirk_env, toast_env = v2.dual_act_envs(t, 0.84, 1.52, 3.36, 4.16, 6.45, 7.15)

    # Byte-locked cyberpunk skyline! Only water pool caustics shimmer gently
    pool_dx = st["pool_mask"] * np.sin(2.0 * ang + yy / 18.0) * 2.2
    buf = v2.apply_warp(st["bg_clean"], xx, yy, pool_dx, np.zeros_like(pool_dx))

    # Subtle glowing magenta/cyan rim pulse & underwater cyan pool glow
    v2.add_radial_glow(buf, xx, yy, 585.0, 728.0, 165.0, 62.0, (92, 240, 255), 0.06 + 0.08 * (0.5 + 0.5 * math.sin(2.0 * ang)))
    v2.add_radial_glow(buf, xx, yy, 118.0, 88.0, 140.0, 72.0, (255, 108, 198), 0.05 + 0.06 * (0.5 + 0.5 * math.sin(ang)))

    # Sleek slanted rain streaks on glass windows + soft cyan pool ripples (2x supersampled AA)
    ov, od, ss = v2.new_ss_overlay(2)
    for rx0, ry0, rlen, off in st["rain"]:
        u = (phase * 2.0 + off) % 1.0
        px = rx0 - u * 36.0
        py = (ry0 + u * 450.0) % 465.0
        if py > 10:
            od.line([(px * ss, py * ss), ((px - rlen * 0.14) * ss, (py + rlen) * ss)], fill=(196, 238, 255, 92), width=2)
    for idx_b, (bx_p, by_p, br_p, bcol_p, bph_p) in enumerate([
        (650.0, 140.0, 3.2, (124, 240, 255), 0.3),
        (792.0, 210.0, 2.8, (255, 134, 214), 1.4),
        (930.0, 128.0, 3.4, (132, 236, 255), 2.8),
        (1062.0, 254.0, 2.9, (255, 126, 206), 4.1),
        (1178.0, 182.0, 3.3, (148, 244, 255), 5.0),
    ]):
        bp = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(2.0 * ang + bph_p))
        od.ellipse([(bx_p - br_p * 1.6) * ss, (by_p - br_p * 1.6) * ss, (bx_p + br_p * 1.6) * ss, (by_p + br_p * 1.6) * ss], fill=(*bcol_p, int(88 * bp)))
        od.ellipse([(bx_p - br_p * 0.7) * ss, (by_p - br_p * 0.7) * ss, (bx_p + br_p * 0.7) * ss, (by_p + br_p * 0.7) * ss], fill=(255, 255, 255, int(196 * bp)))
    ov_arr = v2.resolve_ss_overlay(ov, ss, blur_px=0.25)
    oa = (ov_arr[..., 3:4] / 255.0) * st["window_mask"][..., None]
    buf = buf * (1.0 - oa) + ov_arr[..., :3] * oa

    ov_rip, rd, _ = v2.new_ss_overlay(2)
    for cx_r, cy_r, ph_off in [(528.0, 728.0, 0.0), (642.0, 724.0, 0.45)]:
        for k in range(2):
            u = (phase * 2.0 + ph_off + k * 0.5) % 1.0
            rx, ry = 18.0 + u * 88.0, 5.0 + u * 22.0
            rd.ellipse([(cx_r - rx) * ss, (cy_r - ry) * ss, (cx_r + rx) * ss, (cy_r + ry) * ss], outline=(146, 248, 255, int(92 * (1.0 - u))), width=3)
    r_arr = v2.resolve_ss_overlay(ov_rip, ss, blur_px=0.9)
    ra = (r_arr[..., 3:4] / 255.0) * st["pool_mask"][..., None]
    buf = buf * (1.0 - ra) + r_arr[..., :3] * ra

    fg_rgb, open_w = composite_char_scene_with_open("15", st["clean"], st["rig"], t) if st["rig"] is not None else (st["clean"], 1.0)
    fg_rgb = v2.apply_face_micro_acting(
        fg_rgb, st["face_micro"],
        open_w=open_w,
        gaze_dx=0.6 * smirk_env, gaze_dy=0.0,
        sparkle_str=0.55 + 0.45 * toast_env,
        brow_lift_px=1.2 * smirk_env + 1.8 * toast_env,
        blush_str=0.05 * smirk_env + 0.12 * toast_env,
    )
    fg_rgb = v2.apply_rim_light(fg_rgb, st["rim_pool"], (92, 240, 255), 0.10 + 0.09 * (0.5 + 0.5 * math.sin(2.0 * ang)))
    fg_rgb = v2.apply_rim_light(fg_rgb, st["rim_neon"], (255, 114, 204), 0.09 + 0.06 * toast_env)

    torso_deg = math.sin(ang) * 0.7 - 0.8 * smirk_env + 0.9 * toast_env
    torso_dy = -2.0 * b_val - 1.5 * toast_env
    head_rel_deg = math.sin(ang + 0.4) * 0.8 + 1.9 * smirk_env - 1.9 * toast_env
    dx, dy, _, _ = v2.hierarchical_body_head_disp(
        xx, yy, (360.0, 540.0), torso_deg, torso_dy, st["torso_w"],
        (368.0, 232.0), head_rel_deg, st["head_w"],
        max_torso_deg=1.3, max_head_deg=2.3,
    )

    # Hair-safe rigid-glass toast lift around elbow (484, 424) — zero hair guillotine or white sleeve notch!
    toast_deg = max(-3.6, min(1.8, -1.5 * smirk_env + (-3.4 + 0.6 * math.sin(3.0 * ang)) * toast_env + math.sin(ang) * 0.5))
    tdx, tdy = v2.rot_disp(xx, yy, 484.0, 424.0, toast_deg, st["toast_w"])
    dx += tdx
    dy += tdy - st["toast_w"] * (2.8 * toast_env)

    # Gentle water swish below stone pool ledge (<=1.6 deg around (520, 628))
    ldx, ldy = v2.rot_disp(xx, yy, 520.0, 628.0, math.sin(ang * 2.0) * (1.0 + 0.6 * toast_env), st["legs_w"])
    dx += ldx
    dy += ldy

    # Crisp upright confident cat ears (NEVER drooping!)
    ear_l_deg = 2.4 * smirk_env + 3.8 * toast_env
    ear_r_deg = -2.4 * smirk_env - 3.8 * toast_env
    ahoge_deg = math.sin(ang) * 4.0 - 3.0 * smirk_env + 6.8 * toast_env * math.sin(2.0 * ang)
    dx, dy = v2.add_kemonomimi_disp(dx, dy, xx, yy, st["face_micro"], ear_l_deg, ear_r_deg, ahoge_deg)

    dx += st["hair_l"] * v2.silky_wave(yy, ang, 176.0, 230.0, 4.5 + 1.4 * toast_env, secondary_amp=0.22)
    dx += st["robe_w"] * v2.silky_wave(yy, ang + 0.7, 340.0, 210.0, 3.8, secondary_amp=0.20)
    buf = v2.warp_and_composite(buf, fg_rgb, st["body_alpha"], xx, yy, dx, dy)

    # Delicate painterly 4x-supersampled specular rim glint + soft radial glow locked to rotated glass rim (522, 258)
    if 3.60 <= t <= 6.85:
        atx, aty = v2.child_joint_offset((484.0, 424.0), (360.0, 540.0), torso_deg, torso_dy, st["torso_w"])
        fx_x, fx_y = v2.rot_point(522.0 + atx, 258.0 + aty - 2.8 * toast_env, 484.0 + atx, 424.0 + aty, toast_deg)
        fiz_env = v2.smoothstep((t - 3.60) / 0.35) * (1.0 - v2.smoothstep((t - 6.45) / 0.40))
        flare = toast_env * (0.45 + 0.55 * (0.5 + 0.5 * math.sin(4.0 * ang)))
        if flare > 0.02:
            v2.add_radial_glow(buf, xx, yy, fx_x, fx_y, 22.0, 22.0, (152, 244, 255), 0.14 * flare)
            v2.add_radial_glow(buf, xx, yy, fx_x, fx_y, 16.0, 16.0, (255, 134, 214), 0.10 * flare)
        ov_ch, cd, cs = v2.new_ss_overlay(4)
        if flare > 0.02:
            v2.draw_star4(cd, fx_x * cs, fx_y * cs, (3.2 + 1.6 * flare) * cs, (236, 252, 255, int(198 * flare)))
        for bi in range(8):
            bu = ((t - 3.60) / 1.45 + bi * 0.125) % 1.0
            bx_f = fx_x + (bi % 3 - 1) * 7.0 + math.sin(bu * 3.0 * math.pi + bi) * 6.5
            by_f = fx_y - 6.0 - bu * 78.0
            bf = v2.smoothstep(bu / 0.16) * (1.0 - v2.smoothstep((bu - 0.68) / 0.32)) * fiz_env
            br_f = 1.6 + (bi % 3) * 0.9
            bc_f = (255, 228, 178) if bi % 2 == 0 else (188, 248, 255)
            cd.ellipse([(bx_f - br_f) * cs, (by_f - br_f) * cs, (bx_f + br_f) * cs, (by_f + br_f) * cs], fill=(*bc_f, int(186 * bf)), outline=(255, 255, 255, int(218 * bf)), width=2)
        ch_arr = v2.resolve_ss_overlay(ov_ch, cs, blur_px=0.45)
        ca = ch_arr[..., 3:4] / 255.0
        buf = buf * (1.0 - ca) + ch_arr[..., :3] * ca

    return np.clip(buf, 0, 255).astype(np.uint8)


# =============================================================================
# Scene 16: Steamy Glass After-Bath (Dual-Tone Dark) — Heart-Tracing Finger,
#           Pulsing Coral Heartbeat Halo, Gliding Droplets & Rainfall Shower Mist
# =============================================================================

def build_steamy_state(base: np.ndarray, build_rig: bool = True) -> dict:
    char_poly = [[
        (382, 16), (452, 30), (468, 52), (558, 50), (564, 130), (636, 152), (636, 250),
        (618, 344), (668, 468), (736, 616), (722, 742), (654, 799), (192, 799), (168, 692),
        (162, 540), (158, 456), (186, 418), (198, 342), (218, 342), (236, 418), (262, 416),
        (262, 274), (246, 246), (246, 154), (266, 82),
    ]]
    force_fg = [
        [(300, 100), (540, 100), (590, 420), (590, 780), (240, 780), (240, 420)],
        [(266, 82), (356, 82), (356, 182), (266, 182)],
        [(384, 16), (434, 16), (432, 102), (384, 102)],
        [(246, 154), (310, 154), (310, 480), (268, 480), (268, 274), (246, 250)],
        [(468, 52), (558, 52), (558, 162), (468, 162)],
        [(548, 136), (636, 136), (636, 250), (548, 250)],
        [(202, 345), (213, 345), (231, 426), (212, 428)],
        [(164, 464), (192, 424), (234, 424), (244, 452), (268, 420), (280, 424), (272, 524), (186, 524)],
        [(166, 524), (298, 524), (304, 620), (166, 620)],
    ]
    force_bg = [
        [(760, 20), (1260, 20), (1260, 760), (760, 760)],
        [(20, 40), (145, 40), (145, 320), (20, 320)],
        [(120, 236), (254, 236), (254, 340), (120, 340)],
        [(120, 340), (198, 340), (206, 414), (184, 422), (156, 456), (156, 520), (120, 520)],
        [(220, 340), (260, 340), (260, 414), (234, 414)],
    ]
    fg_alpha, bg_clean, fg_base = v2.extract_fg_bg(
        base, char_poly, force_fg_polys=force_fg, force_bg_polys=force_bg,
        erode_px=4, dilate_px=5, inpaint_dilate_px=3, soften_interior_sigma=1.6,
    )

    # Zero-guillotine rig: keep body_alpha == fg_alpha; preserve 100% of real painted glass heart!
    body_alpha = fg_alpha

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    torso_w = v2.poly_mask([(200, 790), (240, 360), (630, 360), (660, 790)], blur=24.0)
    head_w = v2.make_cranium_mask((230, 8, 660, 386), neck_y_top=344.0, neck_y_bot=386.0, blur=14.0)
    hair_l_guard = v2.poly_mask([(258, 210), (340, 210), (340, 515), (284, 515), (284, 412), (258, 412)], blur=5.5)
    arm_l_w = v2.make_plateau_poly_mask(
        [(194, 338), (238, 338), (286, 414), (286, 544), (156, 544), (156, 444)],
        inner_erode=2, blur=12.0,
    ) * (1.0 - head_w) * (1.0 - hair_l_guard)
    hair_r = v2.poly_mask([(588, 275), (735, 275), (745, 670), (595, 670)], blur=20.0) * (1.0 - head_w)
    shower_mask = v2.poly_mask([(810, 0), (1280, 0), (1280, 800), (810, 800)], blur=20.0)

    rng = np.random.default_rng(1616)
    droplets = [(float(rng.uniform(815, 1235)), float(rng.uniform(20, 560)), float(rng.uniform(2.2, 4.2)), float(rng.uniform(0, 1))) for _ in range(18)]
    steam_r = [(float(rng.uniform(860, 1245)), float(rng.uniform(320, 680)), float(rng.uniform(0, 1)), float(rng.uniform(44, 82))) for _ in range(8)]

    return {
        "clean": fg_base,
        "bg_clean": bg_clean,
        "fg_alpha": fg_alpha,
        "body_alpha": body_alpha,
        "face_micro": build_face_micro_data("16", fg_base),
        "arm_l_w": arm_l_w,
        "rig": build_char_rig("16", fg_base) if build_rig else None,
        "torso_w": torso_w,
        "head_w": head_w,
        "hair_r": hair_r,
        "shower_mask": shower_mask,
        "rim_heart": v2.build_rim_light_mask(fg_alpha, (-1.0, -0.15), width_px=8.5, y_range=(55, 560)),
        "rim_shower": v2.build_rim_light_mask(fg_alpha, (1.0, -0.25), width_px=8.0, y_range=(45, 620)),
        "droplets": droplets,
        "steam_r": steam_r,
    }


def render_steamy_frame(st: dict, xx: np.ndarray, yy: np.ndarray, phase: float) -> np.ndarray:
    t = phase * STORY_SEC
    ang = 2.0 * math.pi * phase
    b_val = v2.organic_breath(phase)
    startle_env, tender_env = v2.dual_act_envs(t, 0.66, 1.38, 3.08, 4.10, 6.58, 7.26)
    jolt = v2.window_env(t, 0.68, 1.32, 0.18, 0.36)

    buf = st["bg_clean"].copy()

    # Dual-tone warm-coral vanity (left) & cool-sapphire shower backlight (right) breathing
    v2.add_radial_glow(buf, xx, yy, 118.0, 224.0, 140.0, 185.0, (255, 168, 128), 0.05 + 0.06 * (0.5 + 0.5 * math.sin(ang)))
    v2.add_radial_glow(buf, xx, yy, 1080.0, 180.0, 220.0, 195.0, (116, 204, 255), 0.05 + 0.07 * (0.5 + 0.5 * math.sin(ang + math.pi * 0.5)))

    # Warm coral-pink heartbeat glow illuminating the real original painted glass condensation heart!
    hb = 0.06 + 0.10 * (0.5 + 0.5 * math.sin(2.0 * ang)) + 0.12 * tender_env
    v2.add_radial_glow(buf, xx, yy, 196.0, 312.0, 76.0, 72.0, (255, 162, 186), hb)

    # Rising shower steam wisps inside right rainfall shower alcove (strictly x > 820)
    ov_st = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(ov_st)
    for sx0, sy0, off, sr in st["steam_r"]:
        u = (phase + off) % 1.0
        px = sx0 + math.sin(u * 2.0 * math.pi + off * 5.0) * 20.0
        py = sy0 - u * 165.0
        fade = v2.smoothstep(u / 0.25) * (1.0 - v2.smoothstep((u - 0.55) / 0.45))
        sd.ellipse([px - sr * 1.4, py - sr * 0.75, px + sr * 1.4, py + sr * 0.75], fill=(208, 226, 246, int(36 * fade)))
    st_arr = np.array(ov_st.filter(ImageFilter.GaussianBlur(radius=11.0)), dtype=np.float32)
    sa = (st_arr[..., 3:4] / 255.0) * st["shower_mask"][..., None]
    buf = buf * (1.0 - sa) + st_arr[..., :3] * sa

    fg_rgb, open_w = composite_char_scene_with_open("16", st["clean"], st["rig"], t) if st["rig"] is not None else (st["clean"], 1.0)
    fg_rgb = v2.apply_face_micro_acting(
        fg_rgb, st["face_micro"],
        open_w=open_w,
        gaze_dx=0.0, gaze_dy=0.2 * tender_env,
        sparkle_str=0.45 + 0.55 * tender_env,
        brow_lift_px=2.2 * startle_env - 0.4 * tender_env,
        blush_str=0.18 * startle_env + 0.14 * tender_env,
    )
    hb_pulse = 0.5 + 0.5 * math.sin(2.0 * ang)
    fg_rgb = v2.apply_rim_light(fg_rgb, st["rim_heart"], (255, 166, 192), 0.08 + 0.10 * hb_pulse + 0.10 * tender_env)
    fg_rgb = v2.apply_rim_light(fg_rgb, st["rim_shower"], (132, 212, 255), 0.08 + 0.07 * (0.5 + 0.5 * math.sin(ang + 1.5)))

    # Crisp "caught!" startle jolt -> rigid cranium relaxation into tender gaze
    torso_deg = math.sin(ang) * 0.6 + 0.8 * startle_env - 0.9 * tender_env
    torso_dy = -2.2 * b_val - 2.2 * jolt
    head_rel_deg = math.sin(ang + 0.4) * 0.7 + 1.8 * startle_env - 1.9 * tender_env
    dx, dy, _, _ = v2.hierarchical_body_head_disp(
        xx, yy, (430.0, 680.0), torso_deg, torso_dy, st["torso_w"],
        (424.0, 354.0), head_rel_deg, st["head_w"],
        max_torso_deg=1.3, max_head_deg=2.3,
    )

    # Hair-safe smooth articulated fingertip tap around (226, 548) (zero left hair guillotine!)
    tap_deg = max(-2.0, min(2.4, 2.2 * startle_env - 1.4 * tender_env + 0.55 * math.sin(ang * 2.0) * tender_env))
    adx, ady = v2.rot_disp(xx, yy, 226.0, 548.0, tap_deg, st["arm_l_w"])
    dx += adx
    dy += ady

    # Cat ears perked cleanly on startle (clamped <=4.2 deg) -> soft relaxed tilt in tender gaze
    ear_l_deg = max(-4.2, min(4.2, 4.2 * startle_env - 2.6 * tender_env))
    ear_r_deg = max(-4.2, min(4.2, -4.2 * startle_env + 2.6 * tender_env))
    ahoge_deg = math.sin(ang) * 3.8 - 5.2 * jolt + 4.8 * tender_env * math.sin(ang)
    dx, dy = v2.add_kemonomimi_disp(dx, dy, xx, yy, st["face_micro"], ear_l_deg, ear_r_deg, ahoge_deg)

    dx += st["hair_r"] * v2.silky_wave(yy, ang, 260.0, 270.0, 5.0 + 1.5 * tender_env, secondary_amp=0.22)
    buf = v2.warp_and_composite(buf, fg_rgb, st["body_alpha"], xx, yy, dx, dy)

    # Right-pane condensation droplets (2x supersampled AA)
    ov_d, dd, ss = v2.new_ss_overlay(2)
    for dx0, dy0, dr, off in st["droplets"]:
        u = (phase + off) % 1.0
        py = (dy0 + u * 210.0) % 740.0
        fade = v2.smoothstep(u / 0.15) * (1.0 - v2.smoothstep((u - 0.80) / 0.20))
        dd.line([(dx0 * ss, (py - 24.0) * ss), (dx0 * ss, py * ss)], fill=(208, 236, 255, int(68 * fade)), width=2)
        dd.ellipse([(dx0 - dr * 0.7) * ss, (py - dr) * ss, (dx0 + dr * 0.7) * ss, (py + dr) * ss], fill=(235, 248, 255, int(155 * fade)))
        dd.ellipse([(dx0 - dr * 0.34) * ss, (py - dr * 0.58) * ss, (dx0 - dr * 0.05) * ss, (py - dr * 0.22) * ss], fill=(255, 255, 255, int(228 * fade)))
    d_arr = v2.resolve_ss_overlay(ov_d, ss, blur_px=0.35)
    da = (d_arr[..., 3:4] / 255.0) * st["shower_mask"][..., None]
    buf = buf * (1.0 - da) + d_arr[..., :3] * da

    return np.clip(buf, 0, 255).astype(np.uint8)


SCENE_SPECS = {
    "13": ("13-rose-bubble-bath", build_bubble_state, render_bubble_frame),
    "14": ("14-moonlit-onsen", build_onsen_state, render_onsen_frame),
    "15": ("15-penthouse-neon-spa", build_penthouse_state, render_penthouse_frame),
    "16": ("16-steamy-mirror", build_steamy_state, render_steamy_frame),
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
        cut_vis = st["clean"] * a + np.array([255.0, 0.0, 210.0], dtype=np.float32)[None, None, :] * (1.0 - a)
        for col_idx, (lbl, arr) in enumerate([
            (f"{key} bg_clean", np.clip(st["bg_clean"], 0, 255).astype(np.uint8)),
            (f"{key} fg_alpha", np.clip(cut_vis, 0, 255).astype(np.uint8)),
            (f"{key} orig_base", np.clip(base, 0, 255).astype(np.uint8)),
        ]):
            x, y = 4 + col_idx * (tw + 4), 4 + row_idx * (th + 4)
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
        for col_idx, (lbl, arr) in enumerate([
            ("base", np.clip(base[zy0:zy1, zx0:zx1], 0, 255).astype(np.uint8)),
            ("act1 (0.04)", render_fn(st, xx, yy, 0.04)[zy0:zy1, zx0:zx1]),
            ("act2 (0.30)", render_fn(st, xx, yy, 0.30)[zy0:zy1, zx0:zx1]),
            ("act3 (0.70)", render_fn(st, xx, yy, 0.70)[zy0:zy1, zx0:zx1]),
        ]):
            x, y = 4 + col_idx * (tw + 4), 4 + row_idx * (th + 4)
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
        f0, f1, f2 = render_fn(st, xx, yy, 0.0), render_fn(st, xx, yy, 0.30), render_fn(st, xx, yy, 0.70)
        g0 = cv2.cvtColor(f0, cv2.COLOR_RGB2GRAY)
        fl1 = dis.calc(g0, cv2.cvtColor(f1, cv2.COLOR_RGB2GRAY), None)
        fl2 = dis.calc(g0, cv2.cvtColor(f2, cv2.COLOR_RGB2GRAY), None)
        mag = np.maximum(np.hypot(fl1[..., 0], fl1[..., 1]), np.hypot(fl2[..., 0], fl2[..., 1]))
        fg_b = st["fg_alpha"] > 0.5
        fg_mag = mag[fg_b] if fg_b.any() else mag.ravel()
        print(f"POSE_FLOW {key} ({stem}): fg_p95={np.percentile(fg_mag, 95):.1f}px, fg_max={fg_mag.max():.1f}px")
        heat = cv2.applyColorMap(np.clip(mag * 4.5, 0, 255).astype(np.uint8), cv2.COLORMAP_INFERNO)[..., ::-1]
        for col_idx, (lbl, arr) in enumerate([("f0 (base)", f0), ("act2 (0.30)", f1), ("act3 (0.70)", f2), ("flow*4.5", heat)]):
            x, y = 4 + col_idx * (tw + 4), 4 + row_idx * (th + 4)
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

    ffmpeg, webpmux = v2.require_bin("ffmpeg"), v2.require_bin("webpmux")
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
                [ffmpeg, "-y", "-v", "error", "-framerate", str(fps), "-i", str(fdir / "f_%03d.png"), *vf_args,
                 "-c:v", "libwebp_anim", "-loop", "0", "-pix_fmt", "yuv420p", "-q:v", str(q), "-compression_level", "5", str(cand)],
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
        assert int(re.search(r"Number of frames:\s*(\d+)", info, re.IGNORECASE).group(1)) == n_frames
        assert int(re.search(r"Loop Count\s*:\s*(\d+)", info, re.IGNORECASE).group(1)) == 0
        diffs = [float(np.abs(frames[(i + 1) % n_frames].astype(np.float32) - frames[i].astype(np.float32)).mean()) for i in range(n_frames)]
        print(f"SMOOTHNESS {out_anim.name}: med={np.median(diffs):.2f}, p95={np.percentile(diffs, 95):.2f}, max={max(diffs):.2f}, loop_seam={diffs[-1]:.2f}")
        print(f"VERIFIED {out_anim.name}: {sz} B ({sz / 1024 / 1024:.2f} MiB), {out_w}x{out_h}@{fps}fps q={q}, frames={n_frames}, loop=0; static={out_static.stat().st_size} B")
        if audit_dir is not None:
            audit_dir.mkdir(parents=True, exist_ok=True)
            v2.save_audit_sheet(frames, fps, audit_dir / f"{key}_audit.png", stem, st["rig"]["zoom"])


def main() -> None:
    parser = argparse.ArgumentParser(description="Build 8.0s kawaii 3-act 2.5D Live2D WebPs for Bathroom themes 13-16.")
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
