#!/usr/bin/env python3
"""Build silky 8.0s (128f @ 16fps / 112f @ 14fps, <=3.94 MiB, Loop Count: 0)
multi-layer, multi-act 2.5D Live2D character + independent rigid child limb sprites
+ AI keyframe DIS optical-flow + KyoAni spring-cushioned timing, root-pivoted
kemonomimi cat-ear/ahoge physics & soulful facial micro-acting (iris gaze,
catchlight twinkle, gentle brow lift, rosy blush) for Breakthrough v2 themes:
  - 05-rainy-cafe-home.webp     (Act I: relaxed blink + 3D book flip + piku ear twitch;
                                 Act II: 3D head turn + hand-to-latte kf1 + headlight sweep
                                         + waking cat ear perks;
                                 Act III: ^_^ rosy blush + cozy cheek-nuzzle + steam-heart)
  - 06-sunset-train-home.webp   (Cruising ocean shimmer, sunset clouds, passing utility poles,
                                 8 swaying straps, planted floor stance balance sway;
                                 Act II: sunset iris gaze + piku ear twitch + silky breeze;
                                 Act III: ^_^ rosy blush + kashige headphone groove + floating ♪♫)
  - 07-sakura-study-home.webp   (Halo-free rigid catching right arm + independent scissoring
                                 lower legs with wall cast shadows over clean wood wall;
                                 Act II: focused gaze + piku ear + attentive leg pause + 3-stage
                                         petal catch/cradle/6-petal burst;
                                 Act III: ^_^ rosy blush + petan ears + happy bouncy kicks)
  - 08-cyber-rain-home.webp     (Clean-elbow rigid sweeping right forearm drawing cyan-to-magenta
                                 Gemini constellation + rotating astrolabe HUD;
                                 Act II: upward star-wonder gaze + sparkle + piku ear + silky storm coat;
                                 Act III: ^_^ rosy blush + kashige smile + petan ears)

Reads ONLY repo-contained assets/0X-*-base.jpg and assets/v2-keyframes/*.webp.
Eye blinks are synthesized in memory from each scene's real AI-painted closed-eye
keyframe (kf2) with soft feathered eye ovals — zero procedural fake eyelids.
"""

import argparse
import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
KF_DIR = ASSETS_DIR / "v2-keyframes"

W, H = 1280, 800
STORY_SEC = 8.0
LOOP_SEC = 6.0
TARGET_BYTES = int(3.88 * 1024 * 1024)
MAX_BYTES = int(3.96 * 1024 * 1024)

LADDER = [
    (24, 82, 1280, 800),
    (24, 78, 1280, 800),
    (24, 74, 1280, 800),
    (24, 70, 1280, 800),
    (24, 68, 1280, 800),
    (20, 74, 1280, 800),
    (20, 70, 1280, 800),
    (20, 68, 1280, 800),
]

SCENES = ["05", "06", "07", "08"]

# 1:1 wall-clock 8.0s timeline (128f @ 16fps): analytical 3-layer blink + blink-masked closed-eye pose transitions (zero double-lash ghosts!)
TIMELINE = [
    (0.00, 0.40, "hold", "base", "base"),
    (0.40, 0.76, "blink", "base", "base"),
    (0.76, 1.22, "hold", "base", "base"),
    (1.22, 1.82, "trans", "base", "kf1"),
    (1.82, 3.62, "hold", "kf1", "kf1"),
    (3.62, 4.22, "trans", "kf1", "kf2"),
    (4.22, 6.48, "hold", "kf2", "kf2"),
    (6.48, 7.08, "trans", "kf2", "base"),
    (7.08, 8.00, "hold", "base", "base"),
]

POSE_OPENNESS_DEFAULT = {
    "base": 1.0,
    "half": 0.42,
    "closed": 0.0,
    "kf1": 1.0,
    "kf1_half": 0.42,
    "kf2": 0.0,
}

# Data-driven ROI boxes, keyframe stems, inner-face ovals & exact eye ovals (1280x800)
CHAR_CONFIGS = {
    "05": {
        "roi": (210, 760, 40, 605),
        "kf1": "05_window_gaze",
        "kf2": "05_cozy_smile",
        "eyes": [(380, 226, 444, 294), (458, 206, 534, 272)],
        "face_oval": (368, 198, 538, 324),
        "zoom": (335, 570, 52, 336),
        "prop_zoom": (195, 530, 415, 705),
    },
    "06": {
        "roi": (660, 1070, 110, 640),
        "kf1": "06_sea_gaze",
        "kf2": "06_music_smile",
        "eyes": [(715, 239, 767, 293), (775, 246, 838, 300)],
        "face_oval": (708, 224, 842, 326),
        "zoom": (695, 905, 118, 355),
        "prop_zoom": (760, 1010, 150, 360),
    },
    "07": {
        "roi": (610, 1010, 180, 620),
        "kf1": "07_petal_look",
        "kf2": "07_spring_smile",
        "eyes": [(760, 292, 799, 336), (803, 290, 850, 334)],
        "face_oval": (752, 276, 852, 356),
        "zoom": (735, 890, 192, 365),
        "prop_zoom": (575, 780, 280, 485),
    },
    "08": {
        "roi": (200, 756, 120, 580),
        "kf1": "08_star_tap",
        "kf2": "08_rain_smile",
        "eyes": [(454, 240, 511, 293), (518, 260, 568, 319)],
        "face_oval": (446, 226, 574, 336),
        "zoom": (418, 608, 126, 345),
        "prop_zoom": (585, 845, 175, 485),
    },
}

# Exact kemonomimi & facial micro-acting coordinates verified from heads_grid.png (1280x800)
FACE_RIGS = {
    "05": {
        "ear_l": {"box": (340, 94, 405, 160), "root": (384.0, 134.0)},
        "ear_r": {"box": (472, 54, 554, 142), "root": (504.0, 114.0)},
        "ahoge": {"box": (400, 46, 456, 108), "root": (424.0, 104.0)},
        "irises": [(412.0, 260.0, 13.0), (490.0, 242.0, 14.0)],
        "brows": [(390, 210, 436, 232), (460, 192, 516, 214)],
        "cheeks": [(416.0, 280.0, 22.0, 13.0), (502.0, 263.0, 22.0, 13.0)],
    },
    "06": {
        "ear_l": {"box": (720, 134, 774, 194), "root": (752.0, 172.0)},
        "ear_r": {"box": (828, 138, 892, 198), "root": (852.0, 176.0)},
        "ahoge": {"box": (772, 106, 812, 158), "root": (788.0, 152.0)},
        "irises": [(744.0, 270.0, 11.0), (806.0, 276.0, 12.0)],
        "brows": [(728, 234, 766, 250), (790, 238, 838, 256)],
        "cheeks": [(745.0, 292.0, 19.0, 11.0), (810.0, 296.0, 20.0, 11.0)],
    },
    "07": {
        "ear_l": {"box": (752, 220, 792, 266), "root": (774.0, 252.0)},
        "ear_r": {"box": (820, 212, 868, 264), "root": (840.0, 248.0)},
        "ahoge": {"box": (790, 194, 826, 234), "root": (806.0, 230.0)},
        "irises": [(778.0, 316.0, 9.0), (826.0, 314.0, 10.0)],
        "brows": [(766, 286, 796, 300), (812, 284, 848, 298)],
        "cheeks": [(776.0, 332.0, 16.0, 10.0), (828.0, 330.0, 16.0, 10.0)],
    },
    "08": {
        "ear_l": {"box": (446, 134, 498, 202), "root": (476.0, 184.0)},
        "ear_r": {"box": (542, 158, 594, 214), "root": (558.0, 194.0)},
        "ahoge": {"box": (506, 130, 546, 178), "root": (524.0, 174.0)},
        "irises": [(484.0, 268.0, 12.0), (544.0, 288.0, 11.0)],
        "brows": [(472, 234, 512, 250), (532, 256, 568, 274)],
        "cheeks": [(478.0, 288.0, 19.0, 11.0), (538.0, 306.0, 18.0, 11.0)],
    },
}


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


def spring_pose(t: float, t0: float, t1: float, ramp_in: float, ramp_out: float, overshoot: float = 0.07) -> float:
    """KyoAni spring-cushioned ease-in with gentle settle -> calm hold ('Ma') -> smooth relax."""
    if t <= t0 or t >= t1:
        return 0.0
    if t < t0 + ramp_in:
        u = max(0.0, min(1.0, (t - t0) / max(1e-4, ramp_in)))
        base = u * u * (3.0 - 2.0 * u)
        return base + overshoot * math.sin(u * math.pi) * (1.0 - u)
    if t > t1 - ramp_out:
        return smoothstep((t1 - t) / max(1e-4, ramp_out))
    return 1.0


def organic_breath(phase: float) -> float:
    """Asymmetric inhale/exhale curve (gentle pause after exhale, seamless over phase in [0,1))."""
    ang = 2.0 * math.pi * phase
    return 0.5 - 0.5 * math.cos(ang) + 0.14 * math.sin(ang)


def piku_ear_twitch(t: float, t_trigger: float, dur: float = 0.28) -> float:
    """Crisp asymmetric 'ぴくぴく' double cat-ear flick decaying over 0.28s."""
    u = (t - t_trigger) / dur
    if 0.0 <= u <= 1.0:
        return math.sin(u * 2.0 * math.pi) * math.exp(-2.2 * u)
    return 0.0


def silky_wave(
    yy: np.ndarray,
    ang: float,
    y_root: float,
    span: float,
    primary_amp: float,
    secondary_amp: float = 0.30,
) -> np.ndarray:
    """Travelling wave with progressive root-to-tip phase lag & tip flex (calm KyoAni silk)."""
    frac = np.clip((yy - y_root) / max(1.0, span), 0.0, 1.4)
    lag = frac * 1.25
    flex = np.clip((yy - y_root) / max(1.0, span), 0.0, 1.0) ** 1.35
    return flex * primary_amp * (np.sin(ang - lag) + secondary_amp * np.sin(2.0 * ang - lag * 1.5))


def dual_act_envs(
    t: float,
    t_in0: float,
    t_in1: float,
    t_br0: float,
    t_br1: float,
    t_out0: float,
    t_out1: float,
) -> tuple[float, float]:
    """Continuous Act II -> Act III handoff where env1 + env2 == 1.0 across the bridge (zero reset dip)."""
    if t <= t_in0 or t >= t_out1:
        return 0.0, 0.0
    if t < t_in1:
        return smoothstep((t - t_in0) / max(1e-4, t_in1 - t_in0)), 0.0
    if t < t_br0:
        return 1.0, 0.0
    if t < t_br1:
        u = smoothstep((t - t_br0) / max(1e-4, t_br1 - t_br0))
        return 1.0 - u, u
    if t < t_out0:
        return 0.0, 1.0
    return 0.0, 1.0 - smoothstep((t - t_out0) / max(1e-4, t_out1 - t_out0))


def eyes_open_weight(t: float) -> float:
    """Exact timeline-coupled eye openness (1.0 open, 0.42 geometric half, 0.0 closed/smile)."""
    kind, pa, pb, u = sample_timeline(t)
    if kind == "hold":
        return POSE_OPENNESS_DEFAULT.get(pa, 1.0)
    oa = POSE_OPENNESS_DEFAULT.get(pa, 1.0)
    ob = POSE_OPENNESS_DEFAULT.get(pb, 1.0)
    return max(0.0, min(1.0, oa * (1.0 - u) + ob * u))


def make_plateau_poly_mask(pts: list[tuple[float, float]], inner_erode: int = 0, blur: float = 5.0) -> np.ndarray:
    """Flat 1.0 core plateau polygon mask with smooth outward cosine/Gaussian edge falloff (keeps rigid props crisp)."""
    im = Image.new("L", (W, H), 0)
    ImageDraw.Draw(im).polygon(pts, fill=255)
    arr = np.array(im, dtype=np.uint8)
    if inner_erode > 0:
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * inner_erode + 1, 2 * inner_erode + 1))
        core = cv2.erode(arr, k)
    else:
        core = arr
    soft = cv2.GaussianBlur(arr.astype(np.float32) / 255.0, (0, 0), max(0.8, blur))
    return np.maximum(soft, (core > 127).astype(np.float32)).astype(np.float32)


def make_cranium_mask(
    box: tuple[float, float, float, float],
    neck_y_top: float,
    neck_y_bot: float,
    blur: float = 14.0,
    exclude_mask: np.ndarray | None = None,
) -> np.ndarray:
    """Flat 1.0 rigid cranium plateau covering full head, ears, ahoge, twin buns, hairpins & props,
    with wide padded air margins so vertical/top edges never shear lineart and a >=34px C^1 cosine neck ramp."""
    x0, y0, x1, _ = box
    mid_y = 0.5 * (neck_y_top + neck_y_bot)
    span_y = max(34.0, neck_y_bot - neck_y_top)
    ny_top = mid_y - 0.5 * span_y
    ny_bot = mid_y + 0.5 * span_y
    eff_blur = max(12.0, blur)

    yy, _ = np.mgrid[0:H, 0:W].astype(np.float32)
    poly_u8 = np.zeros((H, W), dtype=np.uint8)
    cv2.rectangle(
        poly_u8,
        (max(0, int(x0 - 24)), max(0, int(y0 - 24))),
        (min(W - 1, int(x1 + 24)), min(H - 1, int(ny_bot + 16))),
        255,
        -1,
    )
    spatial = np.maximum(
        (poly_u8 > 127).astype(np.float32),
        cv2.GaussianBlur(poly_u8.astype(np.float32) / 255.0, (0, 0), eff_blur),
    )
    t = np.clip((yy - ny_top) / span_y, 0.0, 1.0)
    neck_falloff = 0.5 + 0.5 * np.cos(math.pi * t)
    mask = (spatial * neck_falloff).astype(np.float32)
    if exclude_mask is not None:
        mask = mask * (1.0 - np.clip(exclude_mask, 0.0, 1.0))
    return mask.astype(np.float32)


def make_kemonomimi_cone_mask(
    box: tuple[float, float, float, float],
    root: tuple[float, float],
    blur: float = 11.0,
    pad_tip: int = 18,
    symmetric_x: bool = False,
) -> np.ndarray:
    """Tear-free root-projected kemonomimi mask: expands outward past pointed ear/ahoge tips into empty air
    while ramping smoothly to 0.0 at/behind the skull root (never slices washcloths, headbands, or twin buns)."""
    x0, y0, x1, y1 = box
    rx, ry = root
    cx = 0.5 * (x0 + x1)
    # Pad outward ONLY on the tip side(s), never past the skull root!
    px0 = x0 - pad_tip if (symmetric_x or cx < rx - 2.0) else x0
    px1 = x1 + pad_tip if (symmetric_x or cx > rx + 2.0) else x1
    py0 = y0 - pad_tip
    py1 = y1 + 4

    im = Image.new("L", (W, H), 0)
    ImageDraw.Draw(im).rectangle(
        [max(0, int(px0)), max(0, int(py0)), min(W - 1, int(px1)), min(H - 1, int(py1))],
        fill=255,
    )
    rect_f = cv2.GaussianBlur(np.array(im, dtype=np.float32) / 255.0, (0, 0), max(6.0, blur))

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    tx, ty = cx - rx, y0 - ry
    length = max(18.0, math.hypot(tx, ty))
    ux, uy = tx / length, ty / length
    proj = (xx - rx) * ux + (yy - ry) * uy
    u = np.clip(proj / (length * 0.85), 0.0, 1.0)
    ramp = (u * u * (3.0 - 2.0 * u)) ** 1.35
    return (rect_f * ramp).astype(np.float32)


def hierarchical_body_head_disp(
    xx: np.ndarray,
    yy: np.ndarray,
    torso_pivot: tuple[float, float],
    torso_deg: float,
    torso_dy: float,
    torso_w: np.ndarray,
    head_pivot: tuple[float, float],
    head_rel_deg: float,
    head_w: np.ndarray,
    max_torso_deg: float = 1.8,
    max_head_deg: float = 3.5,
) -> tuple[np.ndarray, np.ndarray, float, float]:
    """Exact SO(2) rigid hierarchical torso -> cranium kinematics (zero stacked rotation or rubber-neck shear)."""
    t_deg = max(-max_torso_deg, min(max_torso_deg, torso_deg))
    h_rel = max(-max_head_deg, min(max_head_deg, head_rel_deg))
    tx, ty = torso_pivot
    nx, ny = head_pivot

    # Torso displacement field (for pixels outside cranium)
    bdx, bdy = rot_disp(xx, yy, tx, ty, t_deg, torso_w)
    bdy = bdy + torso_w * torso_dy

    # Exact neck-joint motion carried by parent torso transform
    tw_n = float(torso_w[max(0, min(H - 1, int(round(ny)))), max(0, min(W - 1, int(round(nx))))])
    nx_p, ny_p = rot_point(nx, ny, tx, ty, t_deg * tw_n)
    ndx = nx_p - nx
    ndy = (ny_p - ny) + torso_dy * tw_n

    # Rigid cranium displacement anchored at moved neck (total angle = torso_deg * tw_n + head_rel_deg)
    rad = math.radians(t_deg * tw_n + h_rel)
    ca, sa = math.cos(rad), math.sin(rad)
    rx = xx - nx
    ry = yy - ny
    head_dx = ndx + ((ca * rx - sa * ry) - rx)
    head_dy = ndy + ((sa * rx + ca * ry) - ry)

    inv_h = 1.0 - head_w
    dx = (bdx * inv_h + head_dx * head_w).astype(np.float32)
    dy = (bdy * inv_h + head_dy * head_w).astype(np.float32)
    return dx, dy, ndx, ndy


def child_joint_offset(
    joint_xy: tuple[float, float],
    torso_pivot: tuple[float, float],
    torso_deg: float,
    torso_dy: float,
    torso_w: np.ndarray,
    max_torso_deg: float = 1.8,
) -> tuple[float, float]:
    """Compute exact (dx, dy) carried by parent torso onto a rigid child limb pivot."""
    jx, jy = joint_xy
    t_deg = max(-max_torso_deg, min(max_torso_deg, torso_deg))
    tw = float(torso_w[max(0, min(H - 1, int(round(jy)))), max(0, min(W - 1, int(round(jx))))])
    if tw <= 1e-4:
        return 0.0, 0.0
    jpx, jpy = rot_point(jx, jy, torso_pivot[0], torso_pivot[1], t_deg * tw)
    return jpx - jx, (jpy - jy) + torso_dy * tw


def make_geometric_half_eye(
    roi_open: np.ndarray,
    roi_closed: np.ndarray,
    eye_boxes: list[tuple[float, float, float, float]],
    rx0: float,
    ry0: float,
    close_frac: float = 0.50,
    blend_to_closed_img: bool = True,
) -> np.ndarray:
    """Head-tilt-aligned Real-Art Live2D Vertical Eyelid Mesh Squash:
    - Levels tilted eye crops by theta_deg = atan2(cy1-cy0, cx1-cx0) so lids close parallel to tilted heads.
    - Extracts the EXACT true eye aperture via connected component where |roi_open - roi_closed| > 22.
    - At close_frac >= 0.80 (with blend_to_closed_img), snaps cleanly to 100% real AI closed art (zero double-lash).
    - Below 0.80, inpaints ONLY dark closed-lash strokes out of sub_c for a crisp real-art lid/bangs canvas,
      vertically squashes the real open upper eyelash & iris via cv2.remap toward y_close, and composites cleanly."""
    if close_frac <= 0.01:
        return roi_open.copy()
    if close_frac >= 0.92 and blend_to_closed_img:
        return roi_closed.copy()

    out = roi_open.copy().astype(np.float32)
    rh, rw = out.shape[:2]

    theta_deg = 0.0
    if len(eye_boxes) >= 2:
        centers = sorted(
            [(0.5 * (b[0] + b[2]), 0.5 * (b[1] + b[3])) for b in eye_boxes[:2]],
            key=lambda p: p[0],
        )
        theta_deg = max(
            -28.0,
            min(28.0, math.degrees(math.atan2(centers[1][1] - centers[0][1], max(1.0, centers[1][0] - centers[0][0])))),
        )
    use_rot = abs(theta_deg) > 2.0

    for ex0_f, ey0_f, ex1_f, ey1_f in eye_boxes:
        x0 = max(0, int(round(ex0_f - rx0)))
        x1 = min(rw, int(round(ex1_f - rx0)))
        y0 = max(0, int(round(ey0_f - ry0)))
        y1 = min(rh, int(round(ey1_f - ry0)))
        bw, bh = x1 - x0, y1 - y0
        if bw < 8 or bh < 8:
            continue

        pad = 12 if use_rot else 0
        px0, px1 = max(0, x0 - pad), min(rw, x1 + pad)
        py0, py1 = max(0, y0 - pad), min(rh, y1 + pad)
        pw, ph = px1 - px0, py1 - py0
        ix0, ix1 = x0 - px0, x1 - px0
        iy0, iy1 = y0 - py0, y1 - py0
        piv = (0.5 * (ix0 + ix1), 0.5 * (iy0 + iy1))

        pad_o = roi_open[py0:py1, px0:px1].astype(np.float32)
        pad_c = roi_closed[py0:py1, px0:px1].astype(np.float32)
        if use_rot:
            m_fwd = cv2.getRotationMatrix2D(piv, theta_deg, 1.0)
            m_inv = cv2.getRotationMatrix2D(piv, -theta_deg, 1.0)
            lev_o = np.clip(cv2.warpAffine(pad_o, m_fwd, (pw, ph), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), 0.0, 255.0)
            lev_c = np.clip(cv2.warpAffine(pad_c, m_fwd, (pw, ph), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), 0.0, 255.0)
            sub_o = lev_o[iy0:iy1, ix0:ix1]
            sub_c = lev_c[iy0:iy1, ix0:ix1]
        else:
            sub_o = pad_o
            sub_c = pad_c

        diff_max = np.abs(sub_o - sub_c).max(axis=2)
        raw_ap = (diff_max > 22.0).astype(np.uint8)
        opened = cv2.morphologyEx(raw_ap, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        n_cc, labels, stats, cents = cv2.connectedComponentsWithStats(opened)
        cx_mid, cy_mid = bw * 0.5, bh * 0.56
        keep = np.zeros((bh, bw), dtype=np.uint8)
        best_score = -1.0
        best_i = -1
        for i in range(1, n_cc):
            area = float(stats[i, cv2.CC_STAT_AREA])
            dist = np.hypot(cents[i, 0] - cx_mid, (cents[i, 1] - cy_mid) * 1.4)
            score = area / (12.0 + dist)
            if score > best_score:
                best_score = score
                best_i = i
        if best_i > 0:
            main_cy = cents[best_i, 1]
            for i in range(1, n_cc):
                if i == best_i or (stats[i, cv2.CC_STAT_AREA] >= 35 and abs(cents[i, 1] - main_cy) < bh * 0.28):
                    keep[labels == i] = 1
            keep = cv2.dilate(keep, np.ones((3, 3), np.uint8)) & raw_ap
        else:
            keep = raw_ap

        ap_f = np.clip((cv2.GaussianBlur(keep.astype(np.float32), (0, 0), 0.9) - 0.12) / 0.76, 0.0, 1.0)
        ys_all = np.where(keep > 0)[0]
        if len(ys_all) < 10:
            continue
        luma_c = 0.299 * sub_c[..., 0] + 0.587 * sub_c[..., 1] + 0.114 * sub_c[..., 2]
        dark_lash = ((luma_c < 175.0) & (keep > 0)).astype(np.uint8) * 255
        dark_lash = cv2.dilate(dark_lash, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
        lid_bg = cv2.inpaint(
            np.clip(sub_c, 0, 255).astype(np.uint8)[..., ::-1],
            dark_lash, 6, cv2.INPAINT_TELEA,
        )[..., ::-1].astype(np.float32)

        y_top_g = float(np.percentile(ys_all, 3))
        y_bot_g = float(np.percentile(ys_all, 97))
        y_close = y_top_g + 0.70 * (y_bot_g - y_top_g)
        ys_lash = np.where((luma_c < 175.0) & (keep > 0))[0]
        if len(ys_lash) >= 6:
            y_lash_c = float(np.clip(np.median(ys_lash), y_top_g + 0.35 * (y_bot_g - y_top_g), y_bot_g - 0.10 * (y_bot_g - y_top_g)))
            u_shift = smoothstep((close_frac - 0.45) / 0.45)
            y_close = y_close * (1.0 - u_shift) + y_lash_c * u_shift

        scale = max(0.08, 1.0 - close_frac * 1.12)
        gy, gx = np.mgrid[0:bh, 0:bw].astype(np.float32)
        y_new_top = y_close - scale * (y_close - y_top_g)
        y_new_bot = y_close + scale * (y_bot_g - y_close)
        src_y = np.clip(y_close + (gy - y_close) / scale, 0.0, bh - 1.0).astype(np.float32)
        squashed = np.clip(cv2.remap(sub_o, gx, src_y, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), 0.0, 255.0)

        in_open = np.clip((gy - (y_new_top - 2.0)) / 2.5, 0.0, 1.0) * np.clip(((y_new_bot + 2.0) - gy) / 2.5, 0.0, 1.0)
        comp = lid_bg * (1.0 - in_open[..., None]) + squashed * in_open[..., None]
        if blend_to_closed_img and close_frac > 0.68:
            u_cl = smoothstep((close_frac - 0.68) / 0.24)
            comp = comp * (1.0 - u_cl) + sub_c * u_cl
        blended = sub_o * (1.0 - ap_f[..., None]) + comp * ap_f[..., None]

        if use_rot:
            comp_full = lev_o.copy()
            comp_full[iy0:iy1, ix0:ix1] = blended
            ap_full = np.zeros((ph, pw), dtype=np.float32)
            ap_full[iy0:iy1, ix0:ix1] = ap_f
            comp_back = np.clip(cv2.warpAffine(comp_full, m_inv, (pw, ph), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), 0.0, 255.0)
            ap_back = cv2.warpAffine(ap_full, m_inv, (pw, ph), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0.0)
            ap3 = np.clip(ap_back, 0.0, 1.0)[..., None]
            out[py0:py1, px0:px1] = pad_o * (1.0 - ap3) + comp_back * ap3
        else:
            out[y0:y1, x0:x1] = blended

    if blend_to_closed_img and close_frac > 0.68:
        u_cl = smoothstep((close_frac - 0.68) / 0.24)
        out = out * (1.0 - u_cl) + roi_closed.astype(np.float32) * u_cl

    return np.clip(out, 0.0, 255.0).astype(np.float32)


def make_pose_half_eye(
    roi_pose: np.ndarray,
    roi_closed: np.ndarray,
    eye_boxes: list[tuple[float, float, float, float]],
    rx0: float,
    ry0: float,
    close_frac: float = 0.54,
) -> np.ndarray:
    """Geometric upper-lid half-blink starting from any open/gaze keyframe pose."""
    return make_geometric_half_eye(roi_pose, roi_closed, eye_boxes, rx0, ry0, close_frac=close_frac)


def poly_mask(pts: list[tuple[float, float]], blur: float = 0.0) -> np.ndarray:
    im = Image.new("L", (W, H), 0)
    ImageDraw.Draw(im).polygon(pts, fill=255)
    if blur > 0:
        im = im.filter(ImageFilter.GaussianBlur(radius=blur))
    return np.array(im, dtype=np.float32) / 255.0


def polys_mask_u8(polys: list[list[tuple[float, float]]]) -> np.ndarray:
    im = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(im)
    for pts in polys:
        d.polygon(pts, fill=255)
    return np.array(im, dtype=np.uint8)


def ellipse_mask(box: tuple[float, float, float, float], blur: float = 0.0) -> np.ndarray:
    im = Image.new("L", (W, H), 0)
    ImageDraw.Draw(im).ellipse(box, fill=255)
    if blur > 0:
        im = im.filter(ImageFilter.GaussianBlur(radius=blur))
    return np.array(im, dtype=np.float32) / 255.0


def apply_warp(src: np.ndarray, xx: np.ndarray, yy: np.ndarray, dx: np.ndarray, dy: np.ndarray) -> np.ndarray:
    nz = (np.abs(dx) > 0.015) | (np.abs(dy) > 0.015)
    if not nz.any():
        return src.copy()
    ys, xs = np.where(nz)
    y0, y1 = max(0, int(ys.min()) - 2), min(H, int(ys.max()) + 3)
    x0, x1 = max(0, int(xs.min()) - 2), min(W, int(xs.max()) + 3)
    out = src.copy()
    sub = cv2.remap(
        src[y0:y1, x0:x1],
        (xx[y0:y1, x0:x1] - x0 - dx[y0:y1, x0:x1]).astype(np.float32),
        (yy[y0:y1, x0:x1] - y0 - dy[y0:y1, x0:x1]).astype(np.float32),
        cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )
    out[y0:y1, x0:x1] = np.clip(sub, 0.0, 255.0)
    return out


def rot_disp(
    xx: np.ndarray,
    yy: np.ndarray,
    cx: float,
    cy: float,
    deg: float,
    weight: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    if abs(deg) < 1e-4:
        return np.zeros((H, W), dtype=np.float32), np.zeros((H, W), dtype=np.float32)
    rad = math.radians(deg)
    ca = math.cos(rad)
    sa = math.sin(rad)
    rx = xx - cx
    ry = yy - cy
    dx = ((ca * rx - sa * ry) - rx) * weight
    dy = ((sa * rx + ca * ry) - ry) * weight
    return dx.astype(np.float32), dy.astype(np.float32)


def rot_point(px: float, py: float, cx: float, cy: float, deg: float) -> tuple[float, float]:
    rad = math.radians(deg)
    rx, ry = px - cx, py - cy
    return (
        cx + math.cos(rad) * rx - math.sin(rad) * ry,
        cy + math.sin(rad) * rx + math.cos(rad) * ry,
    )


def build_face_micro_data(key: str, fg_base: np.ndarray) -> dict:
    """Precompute tight masks for kemonomimi root-pivoted ears/ahoge, iris gaze, catchlights, brows & cheeks."""
    cfg = FACE_RIGS[key]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    ear_l_m = make_kemonomimi_cone_mask(cfg["ear_l"]["box"], cfg["ear_l"]["root"], blur=11.0, pad_tip=18)
    ear_r_m = make_kemonomimi_cone_mask(cfg["ear_r"]["box"], cfg["ear_r"]["root"], blur=11.0, pad_tip=18)
    ahoge_m = make_kemonomimi_cone_mask(cfg["ahoge"]["box"], cfg["ahoge"]["root"], blur=10.0, pad_tip=18, symmetric_x=True)

    luma = 0.299 * fg_base[..., 0] + 0.587 * fg_base[..., 1] + 0.114 * fg_base[..., 2]
    iris_field = np.zeros((H, W), dtype=np.float32)
    sparkle_field = np.zeros((H, W), dtype=np.float32)
    glint_dots: list[tuple[float, float, float]] = []
    for ix, iy, r in cfg["irises"]:
        d2 = (xx - ix) ** 2 + (yy - iy) ** 2
        sig = r * 0.65
        g = np.exp(-d2 / (2.0 * sig * sig))
        iris_field = np.maximum(iris_field, g)
        # Pre-detect natural bright catchlight pixels inside iris circle
        in_r = (d2 <= (r * 1.05) ** 2).astype(np.float32)
        hi = np.clip((luma - 205.0) / 42.0, 0.0, 1.0) * in_r
        sparkle_field = np.maximum(sparkle_field, cv2.GaussianBlur(hi, (0, 0), 0.9))
        glint_dots.append((ix - r * 0.30, iy - r * 0.28, max(1.1, r * 0.11)))

    brow_m = np.zeros((H, W), dtype=np.float32)
    for bx0, by0, bx1, by1 in cfg["brows"]:
        brow_m = np.maximum(brow_m, ellipse_mask((bx0, by0, bx1, by1), blur=4.0))

    # Precompute compact bounding box for fast in-place micro-acting inside fg_rgb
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


def apply_face_micro_acting(
    fg_rgb: np.ndarray,
    fm: dict,
    open_w: float,
    gaze_dx: float,
    gaze_dy: float,
    sparkle_str: float,
    brow_lift_px: float,
    blush_str: float,
) -> np.ndarray:
    """Apply subtle iris gaze follow, うるうる catchlight sparkle, brow lift, and rosy blush
    INSIDE fg_rgb BEFORE rigid head/body rotation so features stay 100% locked onto the head."""
    fx0, fx1, fy0, fy1 = fm["fbox"]
    sub = fg_rgb[fy0:fy1, fx0:fx1].copy()
    sh, sw = sub.shape[:2]

    # 1. Soft iris gaze + gentle brow lift (single local remap on tiny ~140x120 face box)
    eff_gx = gaze_dx * open_w
    eff_gy = gaze_dy * open_w
    if abs(eff_gx) > 0.04 or abs(eff_gy) > 0.04 or abs(brow_lift_px) > 0.04:
        ly, lx = np.mgrid[0:sh, 0:sw].astype(np.float32)
        dx = fm["iris_sub"] * eff_gx
        dy = fm["iris_sub"] * eff_gy + fm["brow_sub"] * (-brow_lift_px)
        sub = np.clip(
            cv2.remap(
                sub,
                (lx - dx).astype(np.float32),
                (ly - dy).astype(np.float32),
                cv2.INTER_CUBIC,
                borderMode=cv2.BORDER_REPLICATE,
            ),
            0.0,
            255.0,
        )

    # 2. Living うるうる catchlight shimmer (strictly gated by open_w so closed ^_^ eyelids stay untouched)
    eff_sp = sparkle_str * open_w
    if eff_sp > 0.02:
        boost = fm["sparkle_sub"][..., None] * (28.0 * eff_sp)
        sub[..., 0] += boost[..., 0] * 1.00
        sub[..., 1] += boost[..., 0] * 0.98
        sub[..., 2] += boost[..., 0] * 0.96
        # Tiny delicate secondary white-gold glint dot inside upper-left iris
        for gx, gy, gr in fm["glint_dots"]:
            lx_p = gx - fx0 + eff_gx * 0.8
            ly_p = gy - fy0 + eff_gy * 0.8
            if 1 <= lx_p < sw - 1 and 1 <= ly_p < sh - 1:
                ix0 = max(0, int(lx_p - 3))
                ix1 = min(sw, int(lx_p + 4))
                iy0 = max(0, int(ly_p - 3))
                iy1 = min(sh, int(ly_p + 4))
                yy_s, xx_s = np.mgrid[iy0:iy1, ix0:ix1].astype(np.float32)
                dot = np.exp(-((xx_s - lx_p) ** 2 + (yy_s - ly_p) ** 2) / max(0.4, gr * gr * 1.25)) * (0.62 * eff_sp)
                sub[iy0:iy1, ix0:ix1, 0] += dot * 255.0
                sub[iy0:iy1, ix0:ix1, 1] += dot * 246.0
                sub[iy0:iy1, ix0:ix1, 2] += dot * 238.0

    # 3. Warm rosy kawaii cheek blush (頬染め) blending gently over skin
    if blush_str > 0.004:
        bm = (fm["cheek_sub"] * blush_str)[..., None]
        blush_col = np.array([255.0, 110.0, 142.0], dtype=np.float32)[None, None, :]
        sub = sub * (1.0 - bm) + blush_col * bm

    out = fg_rgb.copy()
    out[fy0:fy1, fx0:fx1] = np.clip(sub, 0.0, 255.0)
    return out


def add_kemonomimi_disp(
    dx: np.ndarray,
    dy: np.ndarray,
    xx: np.ndarray,
    yy: np.ndarray,
    fm: dict,
    ear_l_deg: float,
    ear_r_deg: float,
    ahoge_deg: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Rotate cat ears & ahoge around their exact skull roots with tear-free gentle angle clamps."""
    lx, ly = fm["ear_l_root"]
    rx, ry = fm["ear_r_root"]
    ax, ay = fm["ahoge_root"]
    el = max(-4.2, min(4.2, ear_l_deg))
    er = max(-4.2, min(4.2, ear_r_deg))
    ah = max(-7.5, min(7.5, ahoge_deg))
    edl_x, edl_y = rot_disp(xx, yy, lx, ly, el, fm["ear_l_m"])
    edr_x, edr_y = rot_disp(xx, yy, rx, ry, er, fm["ear_r_m"])
    ad_x, ad_y = rot_disp(xx, yy, ax, ay, ah, fm["ahoge_m"])
    return dx + edl_x + edr_x + ad_x, dy + edl_y + edr_y + ad_y


def guided_filter_alpha(guide_rgb: np.ndarray, raw_alpha: np.ndarray, radius: int = 3, eps: float = 1.5e-3) -> np.ndarray:
    g = cv2.cvtColor(np.clip(guide_rgb, 0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    p = np.clip(raw_alpha, 0.0, 1.0).astype(np.float32)
    ksize = (2 * radius + 1, 2 * radius + 1)
    mean_g = cv2.boxFilter(g, cv2.CV_32F, ksize)
    mean_p = cv2.boxFilter(p, cv2.CV_32F, ksize)
    mean_gp = cv2.boxFilter(g * p, cv2.CV_32F, ksize)
    cov_gp = mean_gp - mean_g * mean_p
    mean_gg = cv2.boxFilter(g * g, cv2.CV_32F, ksize)
    var_g = mean_gg - mean_g * mean_g
    a = cov_gp / (var_g + eps)
    b = mean_p - a * mean_g
    mean_a = cv2.boxFilter(a, cv2.CV_32F, ksize)
    mean_b = cv2.boxFilter(b, cv2.CV_32F, ksize)
    return np.clip(mean_a * g + mean_b, 0.0, 1.0)


def bleed_fg_rgb(fg_rgb: np.ndarray, alpha: np.ndarray, sigma: float = 4.0) -> np.ndarray:
    a = np.clip(alpha, 0.0, 1.0)
    core = (a > 0.80).astype(np.float32)
    num = np.zeros_like(fg_rgb, dtype=np.float32)
    for c in range(3):
        num[..., c] = cv2.GaussianBlur(fg_rgb[..., c] * core, (0, 0), sigma)
    den = cv2.GaussianBlur(core, (0, 0), sigma)[..., None]
    extrap = np.where(den > 1e-4, num / np.maximum(den, 1e-4), fg_rgb)
    keep = np.clip((a - 0.65) / 0.30, 0.0, 1.0)[..., None]
    return fg_rgb * keep + extrap * (1.0 - keep)


def extract_fg_bg(
    base_rgb: np.ndarray,
    char_polys: list[list[tuple[float, float]]],
    force_fg_polys: list[list[tuple[float, float]]] | None = None,
    force_bg_polys: list[list[tuple[float, float]]] | None = None,
    erode_px: int = 5,
    dilate_px: int = 7,
    inpaint_dilate_px: int = 3,
    inpaint_extra_fn=None,
    soften_interior_sigma: float = 2.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    poly_u8 = polys_mask_u8(char_polys)
    eff_erode = max(erode_px, 22)
    k_er = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * eff_erode + 1, 2 * eff_erode + 1))
    k_di = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * dilate_px + 1, 2 * dilate_px + 1))

    core = cv2.erode(poly_u8, k_er)
    outer = cv2.dilate(poly_u8, k_di)

    trimap = np.full((H, W), cv2.GC_BGD, dtype=np.uint8)
    trimap[outer > 127] = cv2.GC_PR_BGD
    trimap[poly_u8 > 127] = cv2.GC_PR_FGD
    trimap[core > 127] = cv2.GC_FGD

    if force_fg_polys:
        trimap[polys_mask_u8(force_fg_polys) > 127] = cv2.GC_FGD
    if force_bg_polys:
        trimap[polys_mask_u8(force_bg_polys) > 127] = cv2.GC_BGD

    bgr = np.clip(base_rgb, 0, 255).astype(np.uint8)[..., ::-1].copy()
    bgd_model = np.zeros((1, 65), np.float64)
    fgd_model = np.zeros((1, 65), np.float64)
    cv2.grabCut(bgr, trimap, None, bgd_model, fgd_model, 5, cv2.GC_INIT_WITH_MASK)

    fg_bin = ((trimap == cv2.GC_FGD) | (trimap == cv2.GC_PR_FGD)).astype(np.uint8)
    k_cl = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    fg_bin = cv2.morphologyEx(fg_bin, cv2.MORPH_CLOSE, k_cl)
    if force_fg_polys:
        fg_bin[polys_mask_u8(force_fg_polys) > 127] = 1
    if force_bg_polys:
        fg_bin[polys_mask_u8(force_bg_polys) > 127] = 0

    n_cc, cc_labels, cc_stats, _ = cv2.connectedComponentsWithStats(fg_bin)
    if n_cc > 1:
        cleaned = np.zeros_like(fg_bin)
        for ci in range(1, n_cc):
            if int(cc_stats[ci, cv2.CC_STAT_AREA]) >= 40:
                cleaned[cc_labels == ci] = 1
        fg_bin = cleaned

    alpha = guided_filter_alpha(base_rgb, fg_bin.astype(np.float32), radius=3, eps=1.5e-3)
    alpha = cv2.GaussianBlur(alpha, (0, 0), 0.65)
    alpha = np.clip((alpha - 0.08) / 0.84, 0.0, 1.0)
    if force_bg_polys:
        bg_f = cv2.GaussianBlur((polys_mask_u8(force_bg_polys) > 127).astype(np.float32), (0, 0), 0.8)
        alpha = alpha * (1.0 - bg_f)

    # Two-stage donor-excluded background reconstruction + tight rest-footprint composite:
    # Stage 1 excludes an 11px moat around fg_alpha > 0.01 so Telea ONLY samples pure background.
    # Stage 2 writes back strictly inside a 3px dilated rest footprint (guaranteed far_bg_maxdiff == 0.0).
    fg_any = (alpha > 0.01).astype(np.uint8) * 255
    inp_wide = cv2.dilate(fg_any, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (23, 23)))
    rep_u8 = cv2.dilate(fg_any, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    if force_bg_polys:
        fbg_u8 = (polys_mask_u8(force_bg_polys) > 127).astype(np.uint8) * 255
        inp_wide[cv2.erode(fbg_u8, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))) > 127] = 0
        rep_u8[cv2.erode(fbg_u8, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))) > 127] = 0
    bg_inp = cv2.inpaint(bgr, inp_wide, 9, cv2.INPAINT_TELEA)[..., ::-1].astype(np.float32)

    eff_sig = min(soften_interior_sigma, 2.0)
    inp_inner = cv2.erode(fg_any, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    inp_f = cv2.GaussianBlur((inp_inner > 127).astype(np.float32), (0, 0), 2.5)[..., None]
    bg_inp = bg_inp * (1.0 - inp_f) + cv2.GaussianBlur(bg_inp, (0, 0), eff_sig) * inp_f

    rep_soft = cv2.GaussianBlur((rep_u8 > 127).astype(np.float32), (0, 0), 0.7)
    rep_cap = (cv2.dilate(fg_any, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))) > 127).astype(np.float32)
    rep_f = (np.where(rep_u8 > 127, 1.0, rep_soft) * rep_cap)[..., None]
    bg_clean = base_rgb * (1.0 - rep_f) + bg_inp * rep_f

    if inpaint_extra_fn is not None:
        bg_clean = inpaint_extra_fn(bg_clean, base_rgb, alpha)

    return alpha.astype(np.float32), np.clip(bg_clean, 0, 255).astype(np.float32), bleed_fg_rgb(base_rgb, alpha, sigma=4.0)


def extract_sublayer_rgba(
    fg_rgb: np.ndarray,
    fg_alpha: np.ndarray,
    poly_pts: list[tuple[float, float]],
    feather: float = 2.0,
) -> tuple[np.ndarray, np.ndarray]:
    pm = poly_mask(poly_pts, blur=feather)
    sub_a = np.clip(fg_alpha * pm, 0.0, 1.0).astype(np.float32)
    sub_rgb = bleed_fg_rgb(fg_rgb, sub_a, sigma=3.5)
    return sub_rgb, sub_a


def render_rigid_sublayer(
    canvas: np.ndarray,
    sub_rgb: np.ndarray,
    sub_alpha: np.ndarray,
    cx: float,
    cy: float,
    deg: float,
    tx: float = 0.0,
    ty: float = 0.0,
    shadow_offset: tuple[float, float] | None = None,
    shadow_mask: np.ndarray | None = None,
    shadow_color: tuple[float, float, float] = (92.0, 74.0, 56.0),
    shadow_strength: float = 0.16,
) -> np.ndarray:
    M = cv2.getRotationMatrix2D((cx, cy), -deg, 1.0)
    M[0, 2] += tx
    M[1, 2] += ty
    a_w = cv2.warpAffine(sub_alpha, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0.0)
    a_w = np.clip(a_w, 0.0, 1.0)

    out = canvas
    if shadow_offset is not None and shadow_mask is not None and shadow_strength > 0.005:
        Ms = M.copy()
        Ms[0, 2] += shadow_offset[0]
        Ms[1, 2] += shadow_offset[1]
        sh = cv2.warpAffine(sub_alpha, Ms, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0.0)
        sh = cv2.GaussianBlur(sh, (0, 0), 7.5)
        sh = np.clip(sh * shadow_mask * shadow_strength, 0.0, 0.4)[..., None]
        sc = np.array(shadow_color, dtype=np.float32)[None, None, :]
        out = out * (1.0 - sh) + sc * sh

    rgb_w = np.clip(cv2.warpAffine(sub_rgb, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), 0.0, 255.0)
    aw3 = a_w[..., None]
    return out * (1.0 - aw3) + rgb_w * aw3


def sharpen_luma_fg(
    rgb: np.ndarray,
    alpha: np.ndarray,
    amount: float = 0.16,
    sigma: float = 0.85,
    max_delta: float = 18.0,
) -> np.ndarray:
    y = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    yb = cv2.GaussianBlur(y, (0, 0), sigma)
    d = np.clip((y - yb) * amount, -max_delta, max_delta) * (alpha > 0.35)
    return np.clip(rgb + d[..., None], 0.0, 255.0)


def warp_and_composite(
    bg_frame: np.ndarray,
    fg_rgb: np.ndarray,
    fg_alpha: np.ndarray,
    xx: np.ndarray,
    yy: np.ndarray,
    dx: np.ndarray,
    dy: np.ndarray,
    fg_color_tint: np.ndarray | None = None,
) -> np.ndarray:
    map_x = (xx - dx).astype(np.float32)
    map_y = (yy - dy).astype(np.float32)
    fg_w = np.clip(cv2.remap(fg_rgb, map_x, map_y, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), 0.0, 255.0)
    if fg_color_tint is not None:
        fg_w = np.clip(fg_w + fg_color_tint, 0.0, 255.0)
    a_w = cv2.remap(fg_alpha, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0.0)
    a_w = np.clip(a_w, 0.0, 1.0)
    fg_w = sharpen_luma_fg(fg_w, a_w)
    a_w = a_w[..., None]
    return bg_frame * (1.0 - a_w) + fg_w * a_w


def new_ss_overlay(scale: int = 2) -> tuple[Image.Image, ImageDraw.ImageDraw, int]:
    """Create a supersampled RGBA overlay for Lanczos anti-aliased diegetic FX."""
    ov = Image.new("RGBA", (W * scale, H * scale), (0, 0, 0, 0))
    return ov, ImageDraw.Draw(ov), scale


def resolve_ss_overlay(ov: Image.Image, scale: int = 2, blur_px: float = 0.0) -> np.ndarray:
    """Downsample supersampled RGBA overlay with Lanczos AA and optional soft bloom blur."""
    im = ov if scale == 1 else ov.resize((W, H), Image.Resampling.LANCZOS)
    if blur_px > 0.05:
        im = im.filter(ImageFilter.GaussianBlur(radius=blur_px))
    return np.array(im, dtype=np.float32)


def add_radial_glow(
    buf: np.ndarray,
    xx: np.ndarray,
    yy: np.ndarray,
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    color_rgb: tuple[float, float, float],
    strength: float,
) -> None:
    if strength <= 0.001:
        return
    sx, sy = rx * 1.65, ry * 1.65
    x0 = max(0, int(cx - sx))
    x1 = min(W, int(cx + sx) + 1)
    y0 = max(0, int(cy - sy))
    y1 = min(H, int(cy + sy) + 1)
    if x1 <= x0 or y1 <= y0:
        return
    r2 = ((xx[y0:y1, x0:x1] - cx) / sx) ** 2 + ((yy[y0:y1, x0:x1] - cy) / sy) ** 2
    g = (np.maximum(0.0, 1.0 - r2) ** 2.4) * strength
    buf[y0:y1, x0:x1, 0] += g * color_rgb[0]
    buf[y0:y1, x0:x1, 1] += g * color_rgb[1]
    buf[y0:y1, x0:x1, 2] += g * color_rgb[2]


def build_rim_light_mask(
    fg_alpha: np.ndarray,
    light_dir_xy: tuple[float, float],
    width_px: float = 7.0,
    y_range: tuple[float, float] | None = None,
) -> np.ndarray:
    lx, ly = light_dir_xy
    mag = max(1e-4, math.hypot(lx, ly))
    lx, ly = lx / mag, ly / mag
    m = np.array([[1.0, 0.0, -lx * width_px], [0.0, 1.0, -ly * width_px]], dtype=np.float32)
    shifted = cv2.warpAffine(fg_alpha, m, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0.0)
    rim = np.clip(fg_alpha - shifted, 0.0, 1.0) * fg_alpha
    rim = cv2.GaussianBlur(rim, (0, 0), 2.2) * (np.clip(fg_alpha, 0.0, 1.0) ** 1.2)
    if y_range is not None:
        y0, y1 = y_range
        yy = np.arange(H, dtype=np.float32)[:, None]
        ramp = np.clip((yy - (y0 - 24.0)) / 24.0, 0.0, 1.0) * np.clip(((y1 + 24.0) - yy) / 24.0, 0.0, 1.0)
        rim *= ramp
    mx = float(rim.max())
    if mx > 1e-4:
        rim = rim / mx
    return np.clip(rim, 0.0, 1.0).astype(np.float32)


def apply_rim_light(
    fg_rgb: np.ndarray,
    rim_mask: np.ndarray,
    color_rgb: tuple[float, float, float],
    strength: float,
) -> np.ndarray:
    if strength <= 0.001:
        return fg_rgb
    w = (rim_mask * strength)[..., None]
    col = np.array(color_rgb, dtype=np.float32)[None, None, :] / 255.0
    return np.clip(fg_rgb + (255.0 - fg_rgb) * w * col, 0.0, 255.0)


def draw_star4(draw: ImageDraw.ImageDraw, x: float, y: float, r: float, rgba: tuple[int, int, int, int]) -> None:
    pts = [
        (x, y - r * 2.1), (x + r * 0.34, y - r * 0.34),
        (x + r * 2.1, y), (x + r * 0.34, y + r * 0.34),
        (x, y + r * 2.1), (x - r * 0.34, y + r * 0.34),
        (x - r * 2.1, y), (x - r * 0.34, y - r * 0.34),
    ]
    draw.polygon(pts, fill=rgba)


def draw_steam_heart(buf: np.ndarray, cx: float, cy: float, size: float, angle: float, alpha_f: float) -> None:
    """Delicate translucent painterly steam-heart rising above the latte cup in Act III."""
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
    # Misty blush-cream heart outline + gentle translucent fill (readable above latte steam)
    d.polygon(pts, fill=(255, 214, 212, int(68 * alpha_f)))
    d.line(pts + [pts[0]], fill=(255, 236, 232, int(118 * alpha_f)), width=3)
    arr = np.array(ov.filter(ImageFilter.GaussianBlur(radius=2.4)), dtype=np.float32)
    a = arr[..., 3:4] / 255.0
    buf[:] = buf * (1.0 - a) + arr[..., :3] * a


def draw_music_note(
    draw: ImageDraw.ImageDraw,
    x: float,
    y: float,
    scale: float,
    double: bool,
    rgba: tuple[int, int, int, int],
) -> None:
    """Draw a delicate anime eighth-note (♪) or beamed pair (♫)."""
    hr = 4.6 * scale
    if not double:
        draw.ellipse([x - hr * 1.15, y - hr * 0.78, x + hr * 1.15, y + hr * 0.78], fill=rgba)
        sx = x + hr * 0.9
        sy_top = y - 20.0 * scale
        draw.line([(sx, y - hr * 0.1), (sx, sy_top)], fill=rgba, width=max(1, int(round(2.2 * scale))))
        flag = [
            (sx, sy_top),
            (sx + 9.0 * scale, sy_top + 4.5 * scale),
            (sx + 10.5 * scale, sy_top + 11.0 * scale),
            (sx + 6.5 * scale, sy_top + 6.5 * scale),
            (sx, sy_top + 5.0 * scale),
        ]
        draw.polygon(flag, fill=rgba)
    else:
        dx_p = 15.0 * scale
        dy_p = -4.0 * scale
        for ox, oy in ((0.0, 0.0), (dx_p, dy_p)):
            draw.ellipse([x + ox - hr, y + oy - hr * 0.72, x + ox + hr, y + oy + hr * 0.72], fill=rgba)
            draw.line([(x + ox + hr * 0.85, y + oy), (x + ox + hr * 0.85, y + oy - 19.0 * scale)],
                      fill=rgba, width=max(1, int(round(2.1 * scale))))
        bx0, by0 = x + hr * 0.85, y - 19.0 * scale
        bx1, by1 = x + dx_p + hr * 0.85, y + dy_p - 19.0 * scale
        beam = [(bx0, by0), (bx1, by1), (bx1, by1 + 4.2 * scale), (bx0, by0 + 4.2 * scale)]
        draw.polygon(beam, fill=rgba)


def draw_sakura_petal(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    size: float,
    angle: float,
    squash: float,
    color_rgb: tuple[int, int, int],
    alpha: int,
) -> None:
    if alpha <= 4:
        return
    local = [
        (0.0, -size * 1.05),
        (size * 0.56, -size * 0.76),
        (size * 0.80, -size * 0.14),
        (size * 0.50, size * 0.62),
        (size * 0.18, size * 0.96),
        (0.0, size * 0.68),
        (-size * 0.18, size * 0.96),
        (-size * 0.50, size * 0.62),
        (-size * 0.80, -size * 0.14),
        (-size * 0.56, -size * 0.76),
    ]
    ca, sa = math.cos(angle), math.sin(angle)
    pts = [(cx + lx * ca - (ly * squash) * sa, cy + lx * sa + (ly * squash) * ca) for lx, ly in local]
    draw.polygon(pts, fill=(*color_rgb, alpha))
    inner = [
        (cx + (lx * 0.52) * ca - ((ly * 0.52 - size * 0.18) * squash) * sa,
         cy + (lx * 0.52) * sa + ((ly * 0.52 - size * 0.18) * squash) * ca)
        for lx, ly in local
    ]
    hi = (min(255, color_rgb[0] + 24), min(255, color_rgb[1] + 22), min(255, color_rgb[2] + 22))
    draw.polygon(inner, fill=(*hi, int(alpha * 0.68)))


def compute_dis_flow(img_a: np.ndarray, img_b: np.ndarray, sigma: float = 1.6) -> tuple[np.ndarray, np.ndarray]:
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
        f_ab[..., ch] = cv2.GaussianBlur(f_ab[..., ch], (0, 0), sigma)
        f_ba[..., ch] = cv2.GaussianBlur(f_ba[..., ch], (0, 0), sigma)
    return f_ab, f_ba


def morph_roi(
    a: np.ndarray,
    b: np.ndarray,
    f_ab: np.ndarray,
    f_ba: np.ndarray,
    gx: np.ndarray,
    gy: np.ndarray,
    u: float,
    sharpness: float = 1.0,
) -> np.ndarray:
    if u <= 0.002:
        return a
    if u >= 0.998:
        return b
    wa = np.clip(cv2.remap(a, gx + u * f_ba[..., 0], gy + u * f_ba[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), 0.0, 255.0)
    wb = np.clip(cv2.remap(b, gx + (1.0 - u) * f_ab[..., 0], gy + (1.0 - u) * f_ab[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), 0.0, 255.0)
    if sharpness > 1.05:
        blend = smoothstep(max(0.0, min(1.0, (u - 0.16) / 0.68)))
    else:
        blend = smoothstep(u)
    return wa * (1.0 - blend) + wb * blend


def sample_timeline(t: float) -> tuple[str, str, str, float]:
    for t0, t1, kind, pa, pb in TIMELINE:
        if t0 <= t < t1:
            if kind == "morph":
                return kind, pa, pb, smoothstep((t - t0) / max(1e-4, t1 - t0))
            return kind, pa, pb, 0.0
    return "hold", "base", "base", 0.0


def load_keyframe_roi(path: Path, roi_base: np.ndarray, rw: int, rh: int) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    kw, kh = im.size
    if (kw, kh) == (rw, rh):
        return np.array(im, dtype=np.float32)
    if kw == rw and kh < rh:
        out = roi_base.copy()
        arr = np.array(im, dtype=np.float32)
        fade = 15
        w = np.ones((kh, 1, 1), dtype=np.float32)
        w[kh - fade :, 0, 0] = np.linspace(1.0, 0.0, fade, dtype=np.float32)
        out[:kh] = out[:kh] * (1.0 - w) + arr * w
        return out
    return np.array(im.resize((rw, rh), Image.Resampling.LANCZOS), dtype=np.float32)


def compute_masked_face_flow(
    img_a: np.ndarray,
    img_b: np.ndarray,
    mask_2d: np.ndarray | None = None,
    max_px: float = 20.0,
    sigma: float = 1.6,
) -> tuple[np.ndarray, np.ndarray]:
    """Bidirectional fine-scale DIS optical flow masked to inner-face oval, smoothed & clamped <= max_px."""
    f_ab, f_ba = compute_dis_flow(img_a, img_b, sigma=sigma)
    out = []
    for f in (f_ab, f_ba):
        ff = f.copy()
        if mask_2d is not None:
            m = mask_2d[..., None] if mask_2d.ndim == 2 else mask_2d
            ff *= m
        for ch in range(2):
            ff[..., ch] = cv2.GaussianBlur(ff[..., ch], (0, 0), sigma)
        mag = np.hypot(ff[..., 0], ff[..., 1])
        scale = np.minimum(1.0, max_px / np.maximum(mag, 1e-4))
        ff *= scale[..., None]
        out.append(ff.astype(np.float32))
    return out[0], out[1]


def build_inner_face_alpha(cfg: dict, rw: int, rh: int, rx0: int, ry0: int) -> np.ndarray:
    """Feathered inner-face oval guaranteed == 1.0 across 100% of both eye ovals (zero outer-eye open-iris leak),
    while keeping bangs edges, twin buns, fish hairpins, ears & shoulders locked to clean_base."""
    if "face_oval" in cfg:
        fx0, fy0, fx1, fy1 = cfg["face_oval"]
    else:
        xs = [e[0] for e in cfg["eyes"]] + [e[2] for e in cfg["eyes"]]
        ys = [e[1] for e in cfg["eyes"]] + [e[3] for e in cfg["eyes"]]
        ew = max(xs) - min(xs)
        eh = max(ys) - min(ys)
        fx0 = min(xs) - ew * 0.16
        fx1 = max(xs) + ew * 0.16
        fy0 = min(ys) - eh * 0.55
        fy1 = max(ys) + eh * 1.15
    rm = Image.new("L", (rw, rh), 0)
    rd = ImageDraw.Draw(rm)
    # Slightly expand ellipse horizontally/vertically for soft feather while staying inside hair silhouette
    rd.ellipse([fx0 - rx0 - 10, fy0 - ry0 - 6, fx1 - rx0 + 10, fy1 - ry0 + 6], fill=255)
    for ex0, ey0, ex1, ey1 in cfg["eyes"]:
        rd.ellipse([ex0 - rx0 - 6, ey0 - ry0 - 5, ex1 - rx0 + 6, ey1 - ry0 + 5], fill=255)
    arr = np.array(rm.filter(ImageFilter.GaussianBlur(radius=7.0)), dtype=np.float32) / 255.0
    # Guarantee mathematically 1.0 across every pixel inside each eye oval
    em_core = Image.new("L", (rw, rh), 0)
    ed_core = ImageDraw.Draw(em_core)
    for ex0, ey0, ex1, ey1 in cfg["eyes"]:
        ed_core.ellipse([ex0 - rx0 - 2, ey0 - ry0 - 2, ex1 - rx0 + 2, ey1 - ry0 + 2], fill=255)
    core = np.array(em_core.filter(ImageFilter.GaussianBlur(radius=2.0)), dtype=np.float32) / 255.0
    return np.clip(np.maximum(arr, core), 0.0, 1.0)[..., None]


def _eval_timeline_raw(timeline: list, t: float) -> tuple[str, str, str, float]:
    for t0, t1, kind, pa, pb in timeline:
        if t0 <= t < t1:
            return kind, pa, pb, (t - t0) / max(1e-4, t1 - t0)
    return "hold", "base", "base", 0.0


def align_roi_border(roi_kf: np.ndarray, roi_base: np.ndarray, alpha_2d: np.ndarray) -> np.ndarray:
    """Gentle per-channel gain/bias alignment measured on the feathered face-oval ring."""
    ring = (alpha_2d > 0.12) & (alpha_2d < 0.88)
    if int(ring.sum()) < 40:
        return roi_kf
    out = roi_kf.copy().astype(np.float32)
    for c in range(3):
        sb = roi_base[..., c][ring]
        sk = roi_kf[..., c][ring]
        mb, mk = float(np.median(sb)), float(np.median(sk))
        stdb = max(6.0, float(np.std(sb)))
        stdk = max(6.0, float(np.std(sk)))
        gain = max(0.90, min(1.10, stdb / stdk))
        gain = 1.0 + 0.65 * (gain - 1.0)
        bias = max(-16.0, min(16.0, mb - mk * gain))
        out[..., c] = np.clip(out[..., c] * gain + bias, 0.0, 255.0)
    return out


def eval_face_patch(rig: dict, t: float, timeline: list, pose_openness: dict[str, float]) -> tuple[np.ndarray, float]:
    """Evaluate real-art Live2D blinks, direct fine-scale DIS open-to-open transitions, and
    target-matched closed intermediates for open<->closed transitions (zero fake ^ ^ flashes)."""
    kind, pa, pb, u_raw = _eval_timeline_raw(timeline, t)
    rx0, _, ry0, _ = rig["roi"]
    eyes = rig["eyes"]
    btc = bool(rig.get("blend_to_closed", True))

    if kind == "hold":
        return rig["poses"][pa], pose_openness[pa]

    if kind == "blink":
        c = 0.5 - 0.5 * math.cos(2.0 * math.pi * max(0.0, min(1.0, u_raw)))
        patch = make_geometric_half_eye(rig["poses"][pa], rig["closed_poses"][pa], eyes, rx0, ry0, close_frac=c, blend_to_closed_img=btc)
        return patch, pose_openness[pa] * (1.0 - c)

    if kind == "trans":
        oa = pose_openness[pa] > 0.05
        ob = pose_openness[pb] > 0.05
        f_ab, f_ba = rig["flows"][(pa, pb)]
        if oa and ob:
            patch = morph_roi(rig["poses"][pa], rig["poses"][pb], f_ab, f_ba, rig["gx"], rig["gy"], u_raw, sharpness=1.0)
            return patch, pose_openness[pa] * (1.0 - u_raw) + pose_openness[pb] * u_raw
        if oa and not ob:
            pa_cl = rig["trans_mid"][(pa, pb)]
            if u_raw < 0.40:
                c = smoothstep(u_raw / 0.40)
                return make_geometric_half_eye(rig["poses"][pa], pa_cl, eyes, rx0, ry0, close_frac=c, blend_to_closed_img=True), pose_openness[pa] * (1.0 - c)
            um = (u_raw - 0.40) / 0.60
            return morph_roi(pa_cl, rig["poses"][pb], f_ab, f_ba, rig["gx"], rig["gy"], um, sharpness=1.0), 0.0
        if not oa and ob:
            pb_cl = rig["trans_mid"][(pa, pb)]
            if u_raw < 0.60:
                um = u_raw / 0.60
                return morph_roi(rig["poses"][pa], pb_cl, f_ab, f_ba, rig["gx"], rig["gy"], um, sharpness=1.0), 0.0
            c = 1.0 - smoothstep((u_raw - 0.60) / 0.40)
            return make_geometric_half_eye(rig["poses"][pb], pb_cl, eyes, rx0, ry0, close_frac=c, blend_to_closed_img=True), pose_openness[pb] * (1.0 - c)
        return morph_roi(rig["poses"][pa], rig["poses"][pb], f_ab, f_ba, rig["gx"], rig["gy"], u_raw, sharpness=1.0), 0.0

    f_ab, f_ba = rig["flows"][(pa, pb)]
    return morph_roi(rig["poses"][pa], rig["poses"][pb], f_ab, f_ba, rig["gx"], rig["gy"], u_raw), pose_openness[pa] * (1.0 - u_raw) + pose_openness[pb] * u_raw


def build_char_rig(key: str, clean_base: np.ndarray) -> dict:
    cfg = CHAR_CONFIGS[key]
    rx0, rx1, ry0, ry1 = cfg["roi"]
    rw, rh = rx1 - rx0, ry1 - ry0

    p1 = KF_DIR / f"{cfg['kf1']}.webp"
    p2 = KF_DIR / f"{cfg['kf2']}.webp"
    assert p1.is_file() and p2.is_file(), f"Missing keyframes for scene {key}: {p1}, {p2}"

    roi_alpha = build_inner_face_alpha(cfg, rw, rh, rx0, ry0)
    mask_2d = roi_alpha[..., 0]

    roi_base = clean_base[ry0:ry1, rx0:rx1].copy()
    roi_kf1 = align_roi_border(load_keyframe_roi(p1, roi_base, rw, rh), roi_base, mask_2d)
    roi_kf2 = align_roi_border(load_keyframe_roi(p2, roi_base, rw, rh), roi_base, mask_2d)

    em = Image.new("L", (rw, rh), 0)
    ed = ImageDraw.Draw(em)
    for x0, y0, x1, y1 in cfg["eyes"]:
        ed.ellipse([x0 - rx0, y0 - ry0, x1 - rx0, y1 - ry0], fill=255)
    eye_m = (np.array(em.filter(ImageFilter.GaussianBlur(radius=3.2)), dtype=np.float32) / 255.0)[..., None]

    # Closed-eye counterparts for resting blinks
    roi_base_cl = roi_base * (1.0 - eye_m) + roi_kf2 * eye_m
    roi_kf1_cl = roi_kf1 * (1.0 - eye_m) + roi_kf2 * eye_m
    roi_kf2_cl = roi_kf2

    poses = {"base": roi_base, "kf1": roi_kf1, "kf2": roi_kf2}
    closed_poses = {"base": roi_base_cl, "kf1": roi_kf1_cl, "kf2": roi_kf2_cl}

    needed_dirs = []
    seen_dirs = set()
    for _, _, kind, pa, pb_name in TIMELINE:
        if kind in ("trans", "morph") and pa != pb_name and (pa, pb_name) not in seen_dirs:
            seen_dirs.add((pa, pb_name))
            needed_dirs.append((pa, pb_name))
    print(f"[{key}] Computing direction-specific DIS flows ({rw}x{rh}) for {len(needed_dirs)} transitions...")
    flows = {}
    trans_mid = {}
    for pa, pb_name in needed_dirs:
        oa = POSE_OPENNESS_DEFAULT[pa] > 0.05
        ob = POSE_OPENNESS_DEFAULT[pb_name] > 0.05
        if oa and ob:
            f_ab, f_ba = compute_masked_face_flow(poses[pa], poses[pb_name], mask_2d, max_px=20.0, sigma=1.6)
        elif oa and not ob:
            pa_cl = poses[pa] * (1.0 - eye_m) + poses[pb_name] * eye_m
            trans_mid[(pa, pb_name)] = pa_cl
            f_ab, f_ba = compute_masked_face_flow(pa_cl, poses[pb_name], mask_2d, max_px=20.0, sigma=1.6)
        elif not oa and ob:
            pb_cl = poses[pb_name] * (1.0 - eye_m) + poses[pa] * eye_m
            trans_mid[(pa, pb_name)] = pb_cl
            f_ab, f_ba = compute_masked_face_flow(poses[pa], pb_cl, mask_2d, max_px=20.0, sigma=1.6)
        else:
            f_ab, f_ba = compute_masked_face_flow(poses[pa], poses[pb_name], mask_2d, max_px=20.0, sigma=1.6)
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


def composite_char(clean_base: np.ndarray, rig: dict, t: float) -> np.ndarray:
    patch, _ = eval_face_patch(rig, t, TIMELINE, POSE_OPENNESS_DEFAULT)
    rx0, rx1, ry0, ry1 = rig["roi"]
    out = clean_base.copy()
    a = rig["alpha"]
    out[ry0:ry1, rx0:rx1] = out[ry0:ry1, rx0:rx1] * (1.0 - a) + patch * a
    return out


def composite_char_with_open(clean_base: np.ndarray, rig: dict, t: float) -> tuple[np.ndarray, float]:
    patch, eff_open = eval_face_patch(rig, t, TIMELINE, POSE_OPENNESS_DEFAULT)
    rx0, rx1, ry0, ry1 = rig["roi"]
    out = clean_base.copy()
    a = rig["alpha"]
    out[ry0:ry1, rx0:rx1] = out[ry0:ry1, rx0:rx1] * (1.0 - a) + patch * a
    return out, eff_open


# =============================================================================
# Scene 05: Rainy Cafe Overhead — Cheek-Nuzzle, Heart Steam & Piku Cat Ears
# =============================================================================
def draw_book_page_flip(buf: np.ndarray, t: float) -> np.ndarray:
    if not (0.45 <= t <= 1.85):
        return buf
    u = smoothstep((t - 0.45) / 1.40)
    sp_top = np.array([418.0, 600.0])
    sp_bot = np.array([336.0, 658.0])
    r_top = np.array([514.0, 622.0])
    r_bot = np.array([434.0, 686.0])
    l_top = np.array([328.0, 566.0])
    l_bot = np.array([236.0, 614.0])

    ang = u * math.pi
    c = math.cos(ang)
    s = math.sin(ang)
    edge_top = sp_top + (r_top - sp_top) * max(0.0, c) + (l_top - sp_top) * max(0.0, -c) + np.array([-8.0 * s, -36.0 * s])
    edge_bot = sp_bot + (r_bot - sp_bot) * max(0.0, c) + (l_bot - sp_bot) * max(0.0, -c) + np.array([-10.0 * s, -28.0 * s])
    mid_top = (sp_top + edge_top) * 0.5 + np.array([0.0, -18.0 * s])
    mid_bot = (sp_bot + edge_bot) * 0.5 + np.array([0.0, -14.0 * s])

    fade = smoothstep(u / 0.14) * (1.0 - smoothstep((u - 0.86) / 0.14))
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    sh_dx = 14.0 * c
    sh_pts = [
        tuple(sp_top),
        (edge_top[0] + sh_dx, edge_top[1] + 10.0),
        (edge_bot[0] + sh_dx, edge_bot[1] + 6.0),
        tuple(sp_bot),
    ]
    d.polygon(sh_pts, fill=(42, 26, 16, int(72 * s * fade)))
    ov_sh = ov.filter(ImageFilter.GaussianBlur(radius=6.0))

    pg_ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pg_ov)
    pg_pts = [
        tuple(sp_top), tuple(mid_top), tuple(edge_top),
        tuple(edge_bot), tuple(mid_bot), tuple(sp_bot),
    ]
    shade = 0.5 + 0.5 * (-c)
    col_r = int(208 + 38 * shade)
    col_g = int(182 + 44 * shade)
    col_b = int(146 + 38 * shade)
    pd.polygon(pg_pts, fill=(col_r, col_g, col_b, int(235 * fade)))
    for li in range(1, 5):
        frac = li / 5.5
        a_pt = sp_top * (1.0 - frac) + edge_top * frac
        b_pt = sp_bot * (1.0 - frac) + edge_bot * frac
        pd.line([tuple(a_pt + np.array([0.0, 12.0 - 8.0 * s])), tuple(b_pt + np.array([0.0, -8.0]))],
                fill=(132, 108, 86, int(92 * fade)), width=1)
    pd.line([tuple(edge_top), tuple(edge_bot)], fill=(255, 240, 206, int(215 * fade)), width=2)

    sh_arr = np.array(ov_sh, dtype=np.float32)
    sa = sh_arr[..., 3:4] / 255.0
    out = buf * (1.0 - sa) + sh_arr[..., :3] * sa
    pg_arr = np.array(pg_ov, dtype=np.float32)
    pa = pg_arr[..., 3:4] / 255.0
    return out * (1.0 - pa) + pg_arr[..., :3] * pa


def build_cafe_state(base: np.ndarray, build_rig: bool = True) -> dict:
    char_poly = [[
        (400, 84), (404, 52), (442, 46), (456, 62), (450, 96),
        (476, 80), (522, 54), (554, 52), (556, 98), (554, 124),
        (586, 120), (622, 146), (628, 186), (622, 218), (648, 258),
        (696, 336), (726, 405), (750, 468), (748, 520), (708, 548),
        (718, 608), (696, 620), (540, 578), (412, 558), (336, 546),
        (334, 512), (350, 492), (344, 456), (346, 420), (356, 360),
        (344, 295), (348, 218), (336, 192), (346, 165), (354, 150),
        (336, 120), (338, 92), (378, 102),
    ]]
    force_fg = [
        [(378, 132), (518, 120), (546, 222), (566, 345), (586, 540), (392, 540), (366, 330), (360, 200)],
        [(338, 94), (404, 94), (404, 152), (338, 152)],
        [(476, 52), (554, 52), (554, 140), (476, 140)],
        [(544, 120), (624, 120), (624, 218), (544, 218)],
        [(406, 52), (444, 52), (438, 92), (408, 92)],
        [(340, 512), (395, 512), (395, 546), (340, 546)],
        [(580, 230), (696, 340), (744, 468), (742, 518), (690, 540), (585, 420)],
        [(346, 215), (382, 215), (376, 420), (346, 420)],
    ]
    force_bg = [
        [(235, 220), (328, 220), (328, 446), (235, 446)],
        [(240, 472), (318, 472), (318, 560), (240, 560)],
        [(265, 560), (545, 560), (545, 620), (265, 620)],
    ]
    fg_alpha, bg_clean, fg_base = extract_fg_bg(
        base, char_poly, force_fg_polys=force_fg, force_bg_polys=force_bg,
        erode_px=5, dilate_px=7, inpaint_dilate_px=5, soften_interior_sigma=3.0,
    )

    left_pane_1 = poly_mask([(0, 0), (88, 0), (80, 258), (0, 286)], blur=1.5)
    left_pane_2 = poly_mask([(108, 0), (164, 42), (184, 108), (180, 212), (104, 242)], blur=1.5)
    left_pane_3 = poly_mask([(0, 326), (76, 300), (70, 502), (0, 560)], blur=1.5)
    left_pane_4 = poly_mask([(96, 292), (156, 270), (154, 420), (104, 462), (92, 474)], blur=1.5)
    left_glass = np.clip(left_pane_1 + left_pane_2 + left_pane_3 + left_pane_4, 0.0, 1.0)

    right_glass = poly_mask([(920, 128), (1262, 108), (1262, 392), (920, 360)], blur=3.0)
    luma = 0.299 * base[..., 0] + 0.587 * base[..., 1] + 0.114 * base[..., 2]
    right_glass *= np.clip((luma - 52.0) / 48.0, 0.18, 1.0)

    sm = poly_mask([(230, 422), (288, 422), (296, 488), (274, 502), (236, 500), (222, 466)], blur=8.0)
    x0, x1, y0, y1 = 212, 310, 416, 508
    left_col = bg_clean[y0:y1, 212:222].mean(axis=1, keepdims=True)
    right_col = bg_clean[y0:y1, 296:308].mean(axis=1, keepdims=True)
    u = np.linspace(0.0, 1.0, x1 - x0, dtype=np.float32)[None, :, None]
    fill = ndimage.gaussian_filter(left_col * (1.0 - u) + right_col * u, sigma=(5.0, 4.0, 0.0))
    sm_roi = sm[y0:y1, x0:x1, None] * 0.62
    bg_clean[y0:y1, x0:x1] = bg_clean[y0:y1, x0:x1] * (1.0 - sm_roi) + fill * sm_roi

    yy, _ = np.mgrid[0:H, 0:W].astype(np.float32)
    table_free = np.clip((546.0 - yy) / 56.0, 0.0, 1.0)
    cat_mask = ellipse_mask((235, 385, 336, 446), blur=5.0) * np.clip((446.0 - yy) / 14.0, 0.0, 1.0)
    cat_ear = ellipse_mask((240, 384, 276, 410), blur=4.0)
    cat_tail = ellipse_mask((308, 420, 340, 446), blur=4.0)

    torso_w = poly_mask([(328, 546), (336, 165), (650, 130), (705, 536)], blur=22.0) * table_free
    cafe_hand_excl = poly_mask([(352, 314), (428, 314), (428, 420), (344, 420)], blur=12.0)
    head_w = make_cranium_mask((310, 32, 642, 346), neck_y_top=310.0, neck_y_bot=346.0, blur=14.0, exclude_mask=cafe_hand_excl)
    hair_r = poly_mask([(575, 226), (735, 226), (762, 550), (610, 560), (578, 410)], blur=16.0) * table_free * (1.0 - head_w)
    hair_l = poly_mask([(322, 226), (382, 226), (386, 415), (318, 415)], blur=12.0) * table_free * (1.0 - head_w)

    rng = np.random.default_rng(5050)
    left_drops = [(float(rng.uniform(10, 196)), float(rng.uniform(0, 1)), int(rng.choice([1, 2, 3])), float(rng.uniform(1.6, 3.3)), float(rng.uniform(24, 58))) for _ in range(24)]
    right_streaks = [(float(rng.uniform(930, 1252)), float(rng.uniform(120, 360)), float(rng.uniform(0, 1)), int(rng.choice([2, 3])), float(rng.uniform(20, 44))) for _ in range(16)]
    motes = [(float(rng.uniform(210, 980)), float(rng.uniform(110, 560)), float(rng.uniform(1.3, 3.0)), float(rng.uniform(0, 2 * math.pi)), float(rng.uniform(14, 30))) for _ in range(15)]

    cafe_sweep_zone = poly_mask([(0, 0), (240, 0), (800, 140), (820, 799), (0, 799)], blur=28.0)

    return {
        "clean": fg_base,
        "bg_clean": bg_clean,
        "fg_alpha": fg_alpha,
        "face_micro": build_face_micro_data("05", fg_base),
        "rig": build_char_rig("05", fg_base) if build_rig else None,
        "left_glass": left_glass,
        "right_glass": right_glass,
        "cafe_sweep_zone": cafe_sweep_zone,
        "cat_mask": cat_mask,
        "cat_ear": cat_ear,
        "cat_tail": cat_tail,
        "torso_w": torso_w,
        "head_w": head_w,
        "hair_r": hair_r,
        "hair_l": hair_l,
        "rim_lamp": build_rim_light_mask(fg_alpha, (-1.0, -0.25), width_px=8.0, y_range=(55, 520)),
        "left_drops": left_drops,
        "right_streaks": right_streaks,
        "motes": motes,
    }


def render_cafe_frame(st: dict, xx: np.ndarray, yy: np.ndarray, phase: float) -> np.ndarray:
    t = phase * STORY_SEC
    ang = 2.0 * math.pi * phase
    br = organic_breath(phase)

    # 1. Background + sleeping black cat breath & two gentle ear perks
    cat_b = (0.5 - 0.5 * math.cos(2.0 * ang)) * 3.2
    perk1 = window_env(t, 1.8, 2.5, 0.22, 0.22)
    perk2 = window_env(t, 5.1, 5.8, 0.22, 0.22)
    perk = max(perk1, perk2)
    bg_dy = st["cat_mask"] * (-cat_b) + st["cat_ear"] * (-5.2 * perk) + st["cat_tail"] * (math.sin(ang * 2.0) * 2.2)
    bg_dx = st["cat_ear"] * (2.2 * perk) + st["cat_tail"] * (math.cos(ang * 2.0) * 2.8)
    bg_buf = apply_warp(st["bg_clean"], xx, yy, bg_dx, bg_dy)

    lamp_p = 0.5 + 0.5 * math.sin(ang)
    gaze_env, cozy_env = dual_act_envs(t, 1.20, 1.95, 3.55, 4.35, 6.45, 7.15)

    car_env = window_env(t, 1.4, 3.9, 0.40, 0.40)
    car_u = smoothstep((t - 1.4) / 2.5) if 1.4 <= t <= 3.9 else 0.0
    sweep_cx = -160.0 + car_u * 1040.0
    sweep_band = np.exp(-(((xx - sweep_cx) + (yy - 360.0) * 0.42) / 140.0) ** 2) * car_env * st["cafe_sweep_zone"]

    add_radial_glow(bg_buf, xx, yy, 276, 294, 130, 105, (255, 196, 104), 0.065 + 0.065 * lamp_p + 0.035 * cozy_env)
    for idx, (ex, ey) in enumerate([(690, 136), (820, 148)]):
        ep = 0.5 + 0.5 * math.sin(ang * (1 if idx != 1 else 2) + idx * 1.7)
        add_radial_glow(bg_buf, xx, yy, ex, ey, 40, 46, (255, 200, 112), 0.075 + 0.095 * ep)

    bg_buf += sweep_band[..., None] * np.array([28.0, 20.0, 10.0], dtype=np.float32)

    r_ov, rd, ss = new_ss_overlay(2)
    for rx, off, cyc, rad, tlen in st["left_drops"]:
        u = (phase * cyc + off) % 1.0
        ry = -30.0 + u * 560.0
        dx_p = rx + math.sin(u * 14.0 + off * 9.0) * 1.9
        for s in range(6):
            f0 = s / 6.0
            rd.line([(dx_p * ss, (ry - tlen * f0) * ss), (dx_p * ss, (ry - tlen * (f0 + 0.17)) * ss)], fill=(215, 228, 245, int(92 * (1.0 - f0))), width=2)
        rd.ellipse([(dx_p - rad * 0.72) * ss, (ry - rad * 1.15) * ss, (dx_p + rad * 0.72) * ss, (ry + rad * 0.9) * ss], fill=(228, 238, 250, 160))
        rd.ellipse([(dx_p - rad * 0.35) * ss, (ry - rad * 0.65) * ss, (dx_p + rad * 0.1) * ss, (ry - rad * 0.15) * ss], fill=(255, 255, 255, 225))
    for bx_p, by_base, br_p, b_off in [
        (36.0, 95.0, 6.2, 0.05), (128.0, 140.0, 5.4, 0.24), (62.0, 265.0, 7.0, 0.42),
        (142.0, 315.0, 5.8, 0.60), (24.0, 382.0, 6.6, 0.78), (114.0, 408.0, 5.2, 0.91),
    ]:
        bu = (phase + b_off) % 1.0
        by_p = by_base + bu * 72.0
        bf = smoothstep(bu / 0.20) * (1.0 - smoothstep((bu - 0.72) / 0.28))
        rd.ellipse([(bx_p - br_p) * ss, (by_p - br_p * 1.18) * ss, (bx_p + br_p) * ss, (by_p + br_p * 1.08) * ss], fill=(232, 238, 252, int(62 * bf)), outline=(244, 248, 255, int(118 * bf)), width=2)
        rd.arc([(bx_p - br_p * 0.72) * ss, (by_p - br_p * 0.88) * ss, (bx_p + br_p * 0.55) * ss, (by_p + br_p * 0.62) * ss], start=195, end=295, fill=(255, 255, 255, int(192 * bf)), width=2)
    rr_ov, rrd, _ = new_ss_overlay(2)
    for rx, y_base, off, cyc, slen in st["right_streaks"]:
        u = (phase * cyc + off) % 1.0
        ry = y_base - 90.0 + u * 320.0
        rrd.line([(rx * ss, ry * ss), ((rx - slen * 0.18) * ss, (ry + slen) * ss)], fill=(235, 215, 225, 84), width=2)
    l_arr = resolve_ss_overlay(r_ov, ss, blur_px=0.25)
    la = (l_arr[..., 3:4] / 255.0) * st["left_glass"][..., None]
    bg_buf = bg_buf * (1.0 - la) + l_arr[..., :3] * la
    r_arr = resolve_ss_overlay(rr_ov, ss, blur_px=0.25)
    ra = (r_arr[..., 3:4] / 255.0) * st["right_glass"][..., None]
    bg_buf = bg_buf * (1.0 - ra) + r_arr[..., :3] * ra

    # 2. Foreground Gemini-Chan: facial micro-acting BEFORE rigid warp
    fg_rgb, open_w = composite_char_with_open(st["clean"], st["rig"], t) if st["rig"] is not None else (st["clean"], 1.0)
    pre_glance = window_env(t, 0.80, 1.48, 0.22, 0.24)
    fg_rgb = apply_face_micro_acting(
        fg_rgb,
        st["face_micro"],
        open_w=open_w,
        gaze_dx=-1.4 * pre_glance,
        gaze_dy=-0.3 * pre_glance,
        sparkle_str=0.35 + 0.55 * max(gaze_env, pre_glance),
        brow_lift_px=1.4 * max(gaze_env, cozy_env),
        blush_str=0.05 * gaze_env + 0.15 * cozy_env,
    )
    fg_rgb = apply_rim_light(fg_rgb, st["rim_lamp"], (255, 196, 112), 0.10 + 0.08 * lamp_p + 0.14 * car_env)

    # Rigid hierarchical torso -> cranium anchored at chin-on-palm pivot (418, 316), clamped <= 2.2 deg
    happy_sigh = spring_pose(t, 5.10, 6.20, 0.40, 0.45, overshoot=0.04)
    torso_deg = math.sin(ang) * 0.7 - 0.9 * gaze_env + 0.8 * cozy_env
    head_rel_deg = math.sin(ang + 0.3) * 0.6 - 1.4 * gaze_env + 1.5 * cozy_env + 0.4 * happy_sigh
    dx, dy, _, _ = hierarchical_body_head_disp(
        xx, yy, (460.0, 535.0), torso_deg, -1.8 * br, st["torso_w"],
        (418.0, 316.0), head_rel_deg, st["head_w"],
        max_torso_deg=1.3, max_head_deg=2.1,
    )

    # Root-pivoted kemonomimi cat ears (piku twitch in Act I & II, petan happy droop in Act III!) + ahoge wag
    tw_a = piku_ear_twitch(t, 0.96)
    tw_b = piku_ear_twitch(t, 2.48)
    ear_l_deg = max(-4.8, min(4.8, -4.6 * tw_a - 2.0 * piku_ear_twitch(t, 2.54) - 4.2 * cozy_env))
    ear_r_deg = max(-4.8, min(4.8, 2.0 * piku_ear_twitch(t, 1.02) + 4.6 * tw_b + 4.2 * cozy_env))
    ahoge_deg = math.sin(ang) * 3.6 + 6.8 * cozy_env * math.sin(ang * 2.0 + 0.3) - 4.2 * gaze_env
    dx, dy = add_kemonomimi_disp(dx, dy, xx, yy, st["face_micro"], ear_l_deg, ear_r_deg, ahoge_deg)

    # Silky KyoAni travelling-wave hair cascade (masked out of rigid cranium & shoulders)
    dx += st["hair_r"] * silky_wave(yy, ang, 230.0, 260.0, 5.0 + 1.5 * gaze_env, secondary_amp=0.22)
    dy += st["hair_r"] * np.clip((yy - 230.0) / 260.0, 0.0, 1.0) * (np.cos(ang - 0.8) * 1.2)
    dx += st["hair_l"] * silky_wave(yy, ang, 230.0, 180.0, 2.8, secondary_amp=0.20)

    fg_tint = sweep_band[..., None] * np.array([18.0, 12.5, 6.0], dtype=np.float32)
    buf = warp_and_composite(bg_buf, fg_rgb, st["fg_alpha"], xx, yy, dx, dy, fg_color_tint=fg_tint)

    # 3. Rich multi-wisp curling hot cocoa steam + Act III delicate rising steam-heart!
    st_ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(st_ov)
    for wi in range(6):
        for k in range(18):
            life = (phase * 2.0 + wi / 6.0 + k * 0.019) % 1.0
            fade = smoothstep(life / 0.14) * (1.0 - smoothstep((life - 0.56) / 0.44))
            if fade <= 0.02:
                continue
            rise = life * 165.0
            sway = math.sin(life * 5.6 + wi * 1.4 + ang * 2.0) * (6.0 + 16.0 * life) + life * 14.0 * gaze_env
            px = 254.0 + (wi - 2.5) * 4.2 + sway
            py = 496.0 - rise
            rad = 6.5 + 18.0 * (life ** 0.85)
            sd.ellipse([px - rad, py - rad * 0.85, px + rad, py + rad * 0.85], fill=(248, 234, 212, int(48 * fade)))
    steam_arr = np.array(st_ov.filter(ImageFilter.GaussianBlur(radius=7.5)), dtype=np.float32)
    sa = steam_arr[..., 3:4] / 255.0
    buf = buf * (1.0 - sa) + steam_arr[..., :3] * sa

    if 4.35 <= t <= 6.75:
        hu = (t - 4.35) / 2.40
        h_alpha = smoothstep(hu / 0.22) * (1.0 - smoothstep((hu - 0.68) / 0.32))
        hx = 254.0 + math.sin(hu * math.pi * 2.0) * 8.0 + hu * 10.0
        hy = 468.0 - hu * 68.0
        hsize = 11.0 + hu * 11.5
        draw_steam_heart(buf, hx, hy, hsize, math.sin(hu * math.pi * 2.0) * 0.12, h_alpha)

    m_ov, md, ms = new_ss_overlay(2)
    crema_p = 0.4 + 0.6 * (0.5 + 0.5 * math.sin(2.0 * ang + 0.9))
    draw_star4(md, 266.0 * ms, 496.0 * ms, (2.2 + 1.8 * crema_p) * ms, (255, 232, 182, int(168 * crema_p)))
    for mx, my, mr, mph, amp in st["motes"]:
        px = mx + math.sin(ang + mph) * amp * 0.65
        py = my - math.cos(ang + mph * 0.8) * amp * 0.5
        ma = int(122 * (0.35 + 0.65 * (0.5 + 0.5 * math.sin(2.0 * ang + mph))))
        md.ellipse([(px - mr) * ms, (py - mr) * ms, (px + mr) * ms, (py + mr) * ms], fill=(255, 224, 160, ma))
    m_arr = resolve_ss_overlay(m_ov, ms, blur_px=0.45)
    ma_f = m_arr[..., 3:4] / 255.0
    buf = buf * (1.0 - ma_f) + m_arr[..., :3] * ma_f

    return np.clip(buf, 0, 255).astype(np.uint8)


# =============================================================================
# Scene 06: Sunset Coastal Train — Planted Floor Stance + Kashige Groove ♪♫
# =============================================================================
def inpaint_train_bg(bg_clean: np.ndarray, base_rgb: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    out = bg_clean.copy()
    m = (alpha[320:560, 668:725] > 0.05).astype(np.float32)
    if m.max() > 0:
        m = cv2.GaussianBlur(cv2.dilate(m, np.ones((7, 7), np.uint8)), (0, 0), 3.0)[..., None]
        pillar = ndimage.gaussian_filter(base_rgb[320:560, 640:672].mean(axis=1, keepdims=True), sigma=(6.0, 1.0, 0.0))
        out[320:560, 668:725] = out[320:560, 668:725] * (1.0 - m * 0.72) + pillar * (m * 0.72)
    return out


def build_train_state(base: np.ndarray, build_rig: bool = True) -> dict:
    char_poly = [[
        (802, 122), (830, 126), (826, 150), (856, 150), (886, 144), (886, 182),
        (912, 190), (924, 210), (956, 208), (962, 232), (944, 272), (938, 305),
        (952, 342), (938, 385), (968, 412), (1000, 448), (1032, 505), (1018, 526),
        (1002, 502), (998, 558), (980, 560), (976, 512), (958, 542), (954, 592),
        (932, 598), (924, 560), (904, 548), (876, 570), (848, 576), (838, 610),
        (848, 665), (866, 738), (884, 799), (662, 799), (632, 762), (620, 740),
        (658, 660), (694, 588), (696, 508), (674, 495), (674, 456), (694, 415),
        (718, 378), (702, 345), (696, 300), (706, 245), (706, 196), (722, 180),
        (726, 140), (762, 152),
    ]]
    force_fg = [
        [(730, 195), (866, 195), (858, 440), (826, 799), (670, 799), (710, 470)],
        [(626, 735), (682, 650), (710, 799), (656, 799)],
        [(722, 124), (772, 124), (772, 186), (722, 186)],
        [(878, 184), (926, 186), (926, 258), (878, 258)],
        [(802, 124), (826, 124), (824, 152), (802, 152)],
        [(928, 212), (960, 212), (948, 272), (922, 272)],
        [(774, 108), (810, 108), (808, 154), (774, 154)],
        [(696, 240), (724, 240), (720, 350), (696, 350)],
        [(850, 268), (948, 340), (1024, 505), (952, 588), (850, 550)],
    ]
    force_bg = [
        [(898, 110), (998, 110), (998, 206), (924, 206)],
        [(956, 260), (1048, 260), (1048, 398), (956, 398)],
        [(600, 320), (700, 320), (700, 425), (600, 425)],
        [(590, 560), (678, 560), (642, 690), (590, 690)],
    ]
    fg_alpha, bg_clean, fg_base = extract_fg_bg(
        base, char_poly, force_fg_polys=force_fg, force_bg_polys=force_bg,
        erode_px=5, dilate_px=7, inpaint_dilate_px=5,
        inpaint_extra_fn=inpaint_train_bg, soften_interior_sigma=4.0,
    )

    win_l1 = poly_mask([(0, 180), (92, 212), (92, 535), (0, 560)], blur=1.5)
    win_l2 = poly_mask([(154, 224), (275, 258), (275, 492), (154, 506)], blur=1.5)
    win_cab = poly_mask([(588, 326), (706, 326), (706, 442), (588, 442)], blur=1.5)
    win_r1 = poly_mask([(1035, 242), (1152, 206), (1152, 488), (1035, 498)], blur=1.5)
    win_r2 = poly_mask([(1192, 184), (1280, 152), (1280, 532), (1192, 514)], blur=1.5)
    side_win_l = np.clip(win_l1 + win_l2, 0.0, 1.0)
    side_win_r = np.clip(win_r1 + win_r2, 0.0, 1.0)
    side_win = np.clip(side_win_l + side_win_r, 0.0, 1.0)
    all_win = np.clip(side_win + win_cab, 0.0, 1.0)

    yy, _ = np.mgrid[0:H, 0:W].astype(np.float32)
    ocean_band = np.clip((yy - 380.0) / 22.0, 0.0, 1.0) * np.clip((555.0 - yy) / 24.0, 0.0, 1.0)
    sky_band = np.clip((390.0 - yy) / 22.0, 0.0, 1.0) * np.clip((yy - 165.0) / 18.0, 0.0, 1.0)
    ocean_mask = all_win * ocean_band
    side_ocean = side_win * ocean_band
    side_sky = side_win * sky_band

    floor_beam = poly_mask([(440, 520), (675, 510), (665, 760), (390, 760)], blur=22.0)

    straps = [
        (232, 92, 184, 0.0), (300, 130, 212, 0.5), (348, 155, 230, 1.1),
        (396, 180, 250, 1.7), (428, 204, 268, 2.3), (456, 222, 282, 2.9),
        (1054, 100, 194, 0.4), (988, 148, 224, 1.2),
    ]
    strap_masks = []
    for cx, yt, yb, ph in straps:
        m = poly_mask([(cx - 22, yt), (cx + 22, yt), (cx + 22, yb), (cx - 22, yb)], blur=2.5)
        strap_masks.append((m * np.clip((yy - yt) / max(1.0, yb - yt), 0.0, 1.0), ph))

    hand_pin = poly_mask([(926, 204), (982, 204), (1036, 525), (936, 525)], blur=10.0)
    body_w = np.clip(1.0 - hand_pin, 0.0, 1.0)
    head_w = make_cranium_mask((680, 98, 926, 354), neck_y_top=318.0, neck_y_bot=354.0, blur=14.0, exclude_mask=hand_pin)
    hair_r = poly_mask([(822, 266), (1048, 266), (1048, 608), (850, 622), (816, 470)], blur=16.0) * body_w * (1.0 - head_w)
    tie_w = poly_mask([(662, 385), (722, 385), (720, 505), (656, 505)], blur=10.0) * body_w
    skirt_w = poly_mask([(610, 588), (890, 588), (890, 799), (605, 799)], blur=16.0) * body_w

    rng = np.random.default_rng(6060)
    side_glints = []
    for _ in range(36):
        side = int(rng.choice([0, 1]))
        gy = float(rng.uniform(392, 518))
        side_glints.append((side, gy, float(rng.uniform(16, 40)), float(rng.uniform(0, 1)), int(rng.choice([4, 5]))))
    cab_glints = [(float(rng.uniform(594, 700)), float(rng.uniform(395, 438)), float(rng.uniform(8, 22)), float(rng.uniform(0, 2 * math.pi))) for _ in range(20)]
    clouds = [(int(rng.choice([0, 1])), float(rng.uniform(210, 355)), float(rng.uniform(34, 74)), float(rng.uniform(8, 16)), float(rng.uniform(0, 1))) for _ in range(10)]
    motes = [(float(rng.uniform(320, 980)), float(rng.uniform(220, 580)), float(rng.uniform(1.4, 3.2)), float(rng.uniform(0, 2 * math.pi)), float(rng.uniform(18, 40))) for _ in range(14)]

    return {
        "clean": fg_base,
        "bg_clean": bg_clean,
        "fg_alpha": fg_alpha,
        "face_micro": build_face_micro_data("06", fg_base),
        "rig": build_char_rig("06", fg_base) if build_rig else None,
        "side_win_l": side_win_l,
        "side_win_r": side_win_r,
        "side_win": side_win,
        "side_ocean": side_ocean,
        "side_sky": side_sky,
        "ocean_mask": ocean_mask,
        "floor_beam": floor_beam,
        "strap_masks": strap_masks,
        "body_w": body_w,
        "head_w": head_w,
        "hair_r": hair_r,
        "tie_w": tie_w,
        "skirt_w": skirt_w,
        "rim_sun": build_rim_light_mask(fg_alpha, (0.95, -0.30), width_px=8.5, y_range=(110, 620)),
        "side_glints": side_glints,
        "cab_glints": cab_glints,
        "clouds": clouds,
        "motes": motes,
    }


def render_train_frame(st: dict, xx: np.ndarray, yy: np.ndarray, phase: float) -> np.ndarray:
    t = phase * STORY_SEC
    ang = 2.0 * math.pi * phase
    br = organic_breath(phase)

    bg_dx = np.zeros((H, W), dtype=np.float32)
    for m_w, ph in st["strap_masks"]:
        bg_dx += m_w * (math.sin(ang + ph) * 11.5 + math.sin(2.0 * ang + ph * 0.5) * 3.0)
    bg_buf = apply_warp(st["bg_clean"], xx, yy, bg_dx, np.zeros((H, W), dtype=np.float32))

    cycle_u = (phase * 3.0) % 1.0
    pole_wave = 0.5 + 0.5 * np.sin(ang * 3.0 - (yy - 360.0) / 140.0 - (xx - 640.0) / 380.0)
    pole_band = pole_wave ** 2.0
    sun_p = 0.5 + 0.5 * math.sin(ang)
    add_radial_glow(bg_buf, xx, yy, 646, 376, 200, 110, (255, 168, 120), 0.055 + 0.055 * sun_p)
    add_radial_glow(bg_buf, xx, yy, 1140, 380, 210, 160, (255, 190, 125), 0.05 + 0.06 * (0.5 + 0.5 * math.cos(ang)))
    beam_boost = st["floor_beam"] * (5.0 + 24.0 * pole_band)
    bg_buf[..., 0] += beam_boost * 1.10
    bg_buf[..., 1] += beam_boost * 0.72
    bg_buf[..., 2] += beam_boost * 0.40

    c_ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cd = ImageDraw.Draw(c_ov)
    for side, cy, rx, ry, off in st["clouds"]:
        u = (phase + off) % 1.0
        fade = smoothstep(u / 0.16) * (1.0 - smoothstep((u - 0.84) / 0.16))
        cx = (290.0 - u * 340.0) if side == 0 else (1010.0 + u * 320.0)
        cd.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(255, 194, 152, int(72 * fade)))
    c_arr = np.array(c_ov.filter(ImageFilter.GaussianBlur(radius=6.0)), dtype=np.float32)
    ca = (c_arr[..., 3:4] / 255.0) * st["side_sky"][..., None]
    bg_buf = bg_buf * (1.0 - ca) + c_arr[..., :3] * ca

    p_ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pd = ImageDraw.Draw(p_ov)
    if cycle_u < 0.20:
        pu = cycle_u / 0.20
        px_r = 1020.0 + pu * 290.0
        px_l = 290.0 - pu * 310.0
        pw = int(12 + 12 * pu)
        pa_i = int(175 * math.sin(pu * math.pi) ** 0.4)
        pd.rectangle([px_r - pw // 2, 140, px_r + pw // 2, 550], fill=(38, 22, 34, pa_i))
        pd.rectangle([px_r - 28, 238, px_r + 28, 248], fill=(38, 22, 34, pa_i))
        pd.rectangle([px_l - pw // 2, 150, px_l + pw // 2, 560], fill=(38, 22, 34, pa_i))
        pd.rectangle([px_l - 28, 248, px_l + 28, 258], fill=(38, 22, 34, pa_i))
    p_arr = np.array(p_ov.filter(ImageFilter.GaussianBlur(radius=2.0)), dtype=np.float32)
    pm = (p_arr[..., 3:4] / 255.0) * st["side_win"][..., None]
    bg_buf = bg_buf * (1.0 - pm) + p_arr[..., :3] * pm

    g_ov, gd, gs = new_ss_overlay(2)
    for side, gy, glen, off, cyc in st["side_glints"]:
        u = (phase * cyc + off) % 1.0
        fade = smoothstep(u / 0.14) * (1.0 - smoothstep((u - 0.84) / 0.16))
        gx = (278.0 - u * 305.0) if side == 0 else (1028.0 + u * 280.0)
        gd.line([((gx - glen * 0.5) * gs, gy * gs), ((gx + glen * 0.5) * gs, gy * gs)], fill=(255, 236, 196, int(205 * fade)), width=4)
    for gx, gy, glen, gph in st["cab_glints"]:
        pulse = 0.5 + 0.5 * math.sin(ang * 2.0 + gph)
        if pulse > 0.22:
            gd.line([((gx - glen * 0.5) * gs, gy * gs), ((gx + glen * 0.5) * gs, gy * gs)], fill=(255, 232, 182, int(158 * (pulse - 0.22) / 0.78)), width=4)
    g_arr = resolve_ss_overlay(g_ov, gs, blur_px=0.35)
    ga = (g_arr[..., 3:4] / 255.0) * st["ocean_mask"][..., None]
    bg_buf = bg_buf * (1.0 - ga) + g_arr[..., :3] * ga

    fl_ov, fld, fls = new_ss_overlay(2)
    fl_p = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(2.0 * ang + 0.4))
    fld.ellipse([(1118 - 18 * fl_p) * fls, (344 - 18 * fl_p) * fls, (1118 + 18 * fl_p) * fls, (344 + 18 * fl_p) * fls], fill=(255, 218, 152, int(52 * fl_p)))
    draw_star4(fld, 1118.0 * fls, 344.0 * fls, (6.5 + 5.5 * fl_p) * fls, (255, 240, 198, int(192 * fl_p)))
    fl_arr = resolve_ss_overlay(fl_ov, fls, blur_px=0.55)
    fla = (fl_arr[..., 3:4] / 255.0) * st["side_win"][..., None]
    bg_buf = bg_buf * (1.0 - fla) + fl_arr[..., :3] * fla

    # 2. Foreground Gemini-Chan: facial micro-acting BEFORE rigid warp
    breeze_env, music_env = dual_act_envs(t, 1.20, 1.95, 3.55, 4.35, 6.45, 7.15)

    fg_rgb, open_w = composite_char_with_open(st["clean"], st["rig"], t) if st["rig"] is not None else (st["clean"], 1.0)
    fg_rgb = apply_face_micro_acting(
        fg_rgb,
        st["face_micro"],
        open_w=open_w,
        gaze_dx=1.8 * breeze_env,
        gaze_dy=-0.4 * breeze_env,
        sparkle_str=0.35 + 0.60 * breeze_env,
        brow_lift_px=1.5 * max(breeze_env, music_env),
        blush_str=0.05 * breeze_env + 0.15 * music_env,
    )
    pole_dip = 1.0 - 0.55 * (1.0 - math.sin((cycle_u / 0.20) * math.pi)) if cycle_u < 0.20 else 0.0
    fg_rgb = apply_rim_light(fg_rgb, st["rim_sun"], (255, 178, 116), (0.12 + 0.10 * sun_p + 0.08 * breeze_env) * (1.0 - 0.5 * pole_dip))

    # Planted floor stance balance pivot (755, 795) -> rigid cranium (headphones+buns locked!)
    jt = (t % 4.0)
    ka_chunk = (math.exp(-((jt - 0.35) / 0.11) ** 2) * 1.4 + math.exp(-((jt - 0.54) / 0.11) ** 2) * 1.0)
    stand_deg = math.sin(ang) * 0.8 + 0.7 * breeze_env
    kashige_a = spring_pose(t, 4.10, 5.45, 0.38, 0.42, overshoot=0.05)
    kashige_b = spring_pose(t, 5.35, 6.75, 0.38, 0.45, overshoot=0.05)
    head_rel_deg = math.sin(ang + 0.3) * 0.8 - 1.8 * breeze_env + 2.0 * kashige_a - 1.8 * kashige_b
    dx, dy, _, _ = hierarchical_body_head_disp(
        xx, yy, (755.0, 795.0), stand_deg, -1.8 * br + ka_chunk, st["body_w"],
        (796.0, 330.0), head_rel_deg, st["head_w"],
        max_torso_deg=1.3, max_head_deg=2.3,
    )

    # Root-pivoted kemonomimi cat ears (clamped <=2.2 deg near headband) + ahoge wag
    tw_r = piku_ear_twitch(t, 1.72)
    ear_l_deg = max(-2.2, min(2.2, -1.2 * piku_ear_twitch(t, 1.78) - 2.2 * music_env))
    ear_r_deg = max(-2.2, min(2.2, 2.2 * tw_r + 2.2 * music_env))
    ahoge_deg = math.sin(ang) * 3.6 + 6.0 * music_env * math.sin(ang * 3.0) - 3.6 * breeze_env
    dx, dy = add_kemonomimi_disp(dx, dy, xx, yy, st["face_micro"], ear_l_deg, ear_r_deg, ahoge_deg)

    # Silky coastal breeze travelling wave on hair, sailor tie & pleated skirt hem
    gust = 1.0 + 0.25 * breeze_env
    dx += st["hair_r"] * silky_wave(yy, ang, 268.0, 260.0, 5.2 * gust, secondary_amp=0.22)
    dy += st["hair_r"] * np.clip((yy - 268.0) / 260.0, 0.0, 1.0) * (np.cos(ang - 0.9) * 1.2)
    dx += st["tie_w"] * silky_wave(yy, ang, 385.0, 120.0, 4.2 * gust, secondary_amp=0.22)
    dx += st["skirt_w"] * silky_wave(yy, ang, 590.0, 185.0, 5.0 * gust, secondary_amp=0.22)

    fg_tint = (pole_band[..., None] * np.array([15.0, 9.2, 3.0], dtype=np.float32)) - pole_dip * np.array([14.0, 12.0, 8.0], dtype=np.float32)
    buf = warp_and_composite(bg_buf, fg_rgb, st["fg_alpha"], xx, yy, dx, dy, fg_color_tint=fg_tint)

    # 3. Delicate floating warm-gold / pink ♪ ♫ notes drifting from white headphones (878, 288) (2x supersampled AA)
    if 4.20 <= t <= 6.90:
        n_ov, nd, ns = new_ss_overlay(2)
        for ni, (t0_n, dur_n, is_dbl, col_rgb, x_drift) in enumerate([
            (4.20, 2.05, False, (255, 224, 146), 18.0),
            (4.85, 2.00, True, (255, 168, 198), 32.0),
        ]):
            if t0_n <= t <= t0_n + dur_n:
                nu = (t - t0_n) / dur_n
                nf = smoothstep(nu / 0.18) * (1.0 - smoothstep((nu - 0.72) / 0.28))
                nx = 878.0 + nu * x_drift + math.sin(nu * 2.0 * math.pi) * 10.0
                ny = 284.0 - nu * 74.0
                draw_music_note(nd, nx * ns, ny * ns, (0.92 + 0.18 * nu) * ns, is_dbl, (*col_rgb, int(162 * nf)))
        n_arr = resolve_ss_overlay(n_ov, ns, blur_px=0.25)
        ng_arr = resolve_ss_overlay(n_ov, ns, blur_px=3.2)
        nga = (ng_arr[..., 3:4] / 255.0) * 0.55
        buf = buf * (1.0 - nga) + ng_arr[..., :3] * nga
        na = n_arr[..., 3:4] / 255.0
        buf = buf * (1.0 - na) + n_arr[..., :3] * na

    m_ov, md, ms = new_ss_overlay(2)
    for mx, my, mr, mph, amp in st["motes"]:
        px = mx + math.sin(ang + mph) * amp
        py = my + math.cos(ang + mph * 0.7) * amp * 0.45
        ma = int(128 * (0.3 + 0.7 * (0.5 + 0.5 * math.sin(2.0 * ang + mph))))
        col = (255, 224, 165) if mph < 3.14 else (255, 178, 198)
        md.ellipse([(px - mr) * ms, (py - mr) * ms, (px + mr) * ms, (py + mr) * ms], fill=(*col, ma))
    m_arr = resolve_ss_overlay(m_ov, ms, blur_px=0.45)
    ma_f = m_arr[..., 3:4] / 255.0
    buf = buf * (1.0 - ma_f) + m_arr[..., :3] * ma_f

    return np.clip(buf, 0, 255).astype(np.uint8)


# =============================================================================
# Scene 07: Marumado Sakura Study — Halo-Free Catch + Natural Leg Rhythm
# =============================================================================
def inpaint_sakura_wall(bg_clean: np.ndarray, base_rgb: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    out = bg_clean.copy()

    y_wall, y_end = 648, H
    x0, x1 = 492, 765
    left_ref = base_rgb[y_wall:y_end, 448:488].mean(axis=1, keepdims=True)
    right_ref = base_rgb[y_wall:y_end, 845:905].mean(axis=1, keepdims=True)
    u = np.linspace(0.0, 1.0, x1 - x0, dtype=np.float32)[None, :, None]
    wall = ndimage.gaussian_filter(left_ref * (1.0 - u) + right_ref * u, sigma=(1.2, 1.0, 0.0))
    m_wall = (alpha[y_wall:y_end, x0:x1] > 0.05).astype(np.float32)
    m_wall = cv2.GaussianBlur(cv2.dilate(m_wall, np.ones((5, 5), np.uint8)), (0, 0), 1.8)[..., None]
    out[y_wall:y_end, x0:x1] = out[y_wall:y_end, x0:x1] * (1.0 - m_wall) + wall * m_wall

    ys0, ys1 = 602, 649
    xs0, xs1 = 560, 760
    sill_left = base_rgb[ys0:ys1, 450:500].mean(axis=1, keepdims=True)
    sill_right = base_rgb[ys0:ys1, 972:998].mean(axis=1, keepdims=True)
    us = np.linspace(0.0, 1.0, xs1 - xs0, dtype=np.float32)[None, :, None]
    sill = ndimage.gaussian_filter(sill_left * (1.0 - us) + sill_right * us, sigma=(0.8, 1.0, 0.0))
    m_sill = (alpha[ys0:ys1, xs0:xs1] > 0.05).astype(np.float32)
    m_sill = cv2.GaussianBlur(cv2.dilate(m_sill, np.ones((5, 5), np.uint8)), (0, 0), 1.8)[..., None]
    out[ys0:ys1, xs0:xs1] = out[ys0:ys1, xs0:xs1] * (1.0 - m_sill) + sill * m_sill

    return out


def build_sakura_state(base: np.ndarray, build_rig: bool = True) -> dict:
    char_poly = [[
        (792, 224), (796, 198), (822, 196), (814, 228), (848, 214), (860, 248),
        (884, 246), (908, 268), (898, 298), (886, 314), (918, 360), (944, 412),
        (984, 488), (976, 524), (948, 526), (944, 578), (968, 608), (966, 622),
        (912, 626), (874, 616), (862, 588), (848, 636), (820, 646), (766, 636),
        (728, 634), (696, 704), (658, 766), (644, 799), (582, 799), (602, 742),
        (618, 690), (576, 756), (552, 799), (508, 799), (546, 725), (588, 648),
        (614, 594), (646, 560), (682, 540), (702, 515), (674, 495), (650, 468),
        (634, 416), (608, 386), (618, 372), (648, 366), (684, 386), (710, 384),
        (730, 355), (744, 290), (754, 226), (780, 238),
    ]]
    force_fg = [
        [(762, 236), (856, 236), (882, 410), (846, 608), (748, 580), (736, 390)],
        [(622, 578), (740, 578), (712, 648), (602, 632)],
        [(602, 624), (648, 644), (618, 704), (592, 760), (592, 776), (560, 799), (516, 799), (548, 750), (576, 688)],
        [(650, 636), (698, 650), (674, 710), (645, 768), (648, 799), (582, 799), (598, 760), (624, 700)],
        [(794, 198), (820, 198), (812, 230), (796, 230)],
        [(610, 370), (652, 368), (688, 388), (754, 412), (752, 488), (674, 488), (636, 416)],
    ]
    force_bg = [
        [(600, 315), (722, 315), (722, 380), (686, 384), (650, 365), (600, 368)],
        [(600, 418), (634, 418), (668, 492), (600, 492)],
        [(430, 648), (545, 648), (506, 799), (430, 799)],
        [(710, 662), (860, 662), (860, 799), (660, 799)],
        [(648, 646), (651, 646), (596, 762), (592, 762)],
        [(870, 305), (960, 305), (960, 360), (890, 360)],
        [(876, 190), (960, 190), (960, 248), (876, 248)],
    ]
    fg_alpha, bg_clean, fg_base = extract_fg_bg(
        base, char_poly, force_fg_polys=force_fg, force_bg_polys=force_bg,
        erode_px=4, dilate_px=6, inpaint_dilate_px=3,
        inpaint_extra_fn=inpaint_sakura_wall, soften_interior_sigma=1.5,
    )

    # Zero-guillotine rig: keep body_alpha == fg_alpha; animate catching arm & dangling lower legs via smooth plateaus!
    body_alpha = fg_alpha

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    cx, cy, r_inner = 640.0, 357.0, 300.0
    circle = np.clip((r_inner - np.hypot(xx - cx, yy - cy)) / 4.0, 0.0, 1.0)
    lattice_excl = np.clip((xx - 416.0) / 8.0, 0.0, 1.0) * np.clip((866.0 - xx) / 8.0, 0.0, 1.0)
    sill_excl = np.clip((602.0 - yy) / 4.0, 0.0, 1.0)
    bg_sakura = circle * lattice_excl * sill_excl

    upper_w = np.clip((596.0 - yy) / 42.0, 0.0, 1.0)
    torso_w = poly_mask([(665, 588), (722, 200), (928, 200), (975, 588)], blur=18.0) * upper_w
    head_w = make_cranium_mask((712, 180, 932, 374), neck_y_top=338.0, neck_y_bot=374.0, blur=14.0)
    arm_r_w = make_plateau_poly_mask(
        [(602, 362), (690, 366), (760, 410), (756, 496), (666, 492), (600, 404)],
        inner_erode=2, blur=13.0,
    ) * (1.0 - head_w)
    legs_w = make_plateau_poly_mask(
        [(506, 634), (710, 646), (664, 799), (502, 799)],
        inner_erode=2, blur=14.0,
    )
    shoe_l_w = make_plateau_poly_mask([(508, 742), (590, 742), (576, 799), (504, 799)], inner_erode=0, blur=10.0)
    shoe_r_w = make_plateau_poly_mask([(582, 748), (656, 748), (650, 799), (576, 799)], inner_erode=0, blur=10.0)
    face_petal_guard = ellipse_mask((735, 210, 880, 370), blur=14.0)
    hair_r = poly_mask([(886, 306), (994, 315), (998, 545), (892, 545)], blur=15.0) * upper_w * (1.0 - head_w)

    rng = np.random.default_rng(7070)
    palette = [(252, 186, 205), (248, 162, 188), (255, 208, 222), (244, 148, 178)]
    petals_bg = [(float(rng.uniform(430, 860)), float(rng.uniform(35, 320)), float(rng.uniform(0, 1)), float(rng.uniform(5.2, 9.8)), float(rng.uniform(0, 2 * math.pi)), int(rng.choice([1, 2])), palette[i % 4]) for i in range(26)]
    petals_fg = [(float(rng.uniform(320, 980)), float(rng.uniform(10, 420)), float(rng.uniform(0, 1)), float(rng.uniform(7.2, 13.0)), float(rng.uniform(0, 2 * math.pi)), int(rng.choice([1, 2])), palette[(i + 1) % 4]) for i in range(22)]
    motes = [(float(rng.uniform(390, 910)), float(rng.uniform(120, 560)), float(rng.uniform(1.4, 3.0)), float(rng.uniform(0, 2 * math.pi)), float(rng.uniform(16, 32))) for _ in range(20)]

    proj = (xx - 520.0) * 0.72 + (yy - 160.0) * 0.69
    perp = -(xx - 520.0) * 0.69 + (yy - 160.0) * 0.72
    ray1 = np.exp(-((perp + 45.0) / 85.0) ** 2) * np.clip((proj + 60.0) / 140.0, 0.0, 1.0) * np.clip((720.0 - proj) / 260.0, 0.0, 1.0)
    ray2 = np.exp(-((perp - 140.0) / 70.0) ** 2) * np.clip((proj - 20.0) / 160.0, 0.0, 1.0) * np.clip((680.0 - proj) / 240.0, 0.0, 1.0)

    return {
        "clean": fg_base,
        "bg_clean": bg_clean,
        "fg_alpha": fg_alpha,
        "body_alpha": body_alpha,
        "face_micro": build_face_micro_data("07", fg_base),
        "arm_r_w": arm_r_w,
        "legs_w": legs_w,
        "shoe_l_w": shoe_l_w,
        "shoe_r_w": shoe_r_w,
        "face_petal_guard": face_petal_guard,
        "rig": build_char_rig("07", fg_base) if build_rig else None,
        "bg_sakura": bg_sakura,
        "torso_w": torso_w,
        "head_w": head_w,
        "hair_r": hair_r,
        "rim_sun": build_rim_light_mask(fg_alpha, (-0.90, -0.35), width_px=8.0, y_range=(185, 580)),
        "petals_bg": petals_bg,
        "petals_fg": petals_fg,
        "motes": motes,
        "sunbeams": np.clip(ray1 + 0.75 * ray2, 0.0, 1.0),
    }


def render_sakura_frame(st: dict, xx: np.ndarray, yy: np.ndarray, phase: float) -> np.ndarray:
    t = phase * STORY_SEC
    ang = 2.0 * math.pi * phase
    br = organic_breath(phase)
    catch_env, spring_env = dual_act_envs(t, 1.20, 1.95, 3.55, 4.35, 6.45, 7.15)
    cradle_env = window_env(t, 2.25, 3.15, 0.25, 0.25)
    gust_env = window_env(t, 3.10, 4.30, 0.35, 0.45)

    b_amp = 9.5 + 8.5 * gust_env
    bg_dx = st["bg_sakura"] * (np.sin(ang + yy / 125.0) * b_amp + np.sin(2.0 * ang + xx / 170.0) * 3.0)
    bg_dy = st["bg_sakura"] * (np.cos(ang + xx / 150.0) * 3.8)
    bg_buf = apply_warp(st["bg_clean"], xx, yy, bg_dx, bg_dy)

    bg_ov, bd, ss = new_ss_overlay(2)
    for x0, y0, off, sz, a0, cyc, col in st["petals_bg"]:
        u = (phase * cyc + off) % 1.0
        px = x0 - u * 225.0 + math.sin(u * 2.0 * math.pi + a0) * 26.0
        py = y0 + u * 405.0
        fade = smoothstep(u / 0.14) * (1.0 - smoothstep((u - 0.80) / 0.20))
        draw_sakura_petal(bd, px * ss, py * ss, sz * ss, a0 + u * 3.0 * math.pi, 0.45 + 0.55 * abs(math.cos(u * 4.0 * math.pi + a0)), col, int(208 * fade))
    bg_arr = resolve_ss_overlay(bg_ov, ss, blur_px=0.55)
    ba = (bg_arr[..., 3:4] / 255.0) * st["bg_sakura"][..., None]
    bg_buf = bg_buf * (1.0 - ba) + bg_arr[..., :3] * ba

    # 2. Main character torso/head/hair + facial micro-acting BEFORE rigid warp
    fg_rgb, open_w = composite_char_with_open(st["clean"], st["rig"], t) if st["rig"] is not None else (st["clean"], 1.0)
    fg_rgb = apply_face_micro_acting(
        fg_rgb,
        st["face_micro"],
        open_w=open_w,
        gaze_dx=-1.8 * catch_env,
        gaze_dy=-0.8 * catch_env,
        sparkle_str=0.35 + 0.65 * catch_env,
        brow_lift_px=1.6 * max(catch_env, spring_env),
        blush_str=0.05 * catch_env + 0.16 * spring_env,
    )
    fg_rgb = apply_rim_light(fg_rgb, st["rim_sun"], (255, 232, 208), 0.10 + 0.08 * (0.5 + 0.5 * math.sin(ang)) + 0.06 * spring_env)

    torso_deg = math.sin(ang) * 0.7 - 1.0 * catch_env + 0.8 * spring_env
    torso_dy = -1.8 * br
    head_rel_deg = math.sin(ang + 0.4) * 0.8 - 1.9 * catch_env + 2.0 * spring_env
    dx, dy, _, _ = hierarchical_body_head_disp(
        xx, yy, (825.0, 595.0), torso_deg, torso_dy, st["torso_w"],
        (810.0, 345.0), head_rel_deg, st["head_w"],
        max_torso_deg=1.3, max_head_deg=2.3,
    )

    # Smooth zero-guillotine catching arm warp around (752, 446)
    arm_deg = max(-1.5, min(3.4, 2.8 * catch_env + 0.6 * cradle_env + 0.5 * math.sin(ang)))
    adx, ady = rot_disp(xx, yy, 752.0, 446.0, arm_deg, st["arm_r_w"])
    dx += adx
    dy += ady

    # Smooth tear-free knee-below dangling legs + gentle alternating shoe-tip flex (zero y=602 thigh tear!)
    focus_pause = window_env(t, 1.28, 3.30, 0.38, 0.38)
    joy_kick = spring_pose(t, 3.30, 6.90, 0.45, 0.55, overshoot=0.05)
    leg_amp = 1.3 * (1.0 - focus_pause) + 0.5 * focus_pause + 0.5 * joy_kick
    leg_deg = max(-1.8, min(1.8, (math.sin(2.0 * ang) + 0.12 * math.sin(4.0 * ang)) * leg_amp))
    ldx, ldy = rot_disp(xx, yy, 650.0, 628.0, leg_deg, st["legs_w"])
    dx += ldx
    dy += ldy
    dy += (st["shoe_l_w"] - st["shoe_r_w"]) * (1.4 * math.sin(2.0 * ang + 0.4))

    # Root-pivoted kemonomimi cat ears (piku left ear twitch at petal arrival, petan happy droop in Act III!) + ahoge wag
    tw_l = piku_ear_twitch(t, 1.52)
    ear_l_deg = max(-5.0, min(5.0, -4.8 * tw_l - 4.4 * spring_env))
    ear_r_deg = max(-5.0, min(5.0, 2.2 * piku_ear_twitch(t, 1.58) + 4.4 * spring_env))
    ahoge_deg = math.sin(ang) * 3.8 + 7.2 * spring_env * math.sin(ang * 2.0) - 4.0 * catch_env
    dx, dy = add_kemonomimi_disp(dx, dy, xx, yy, st["face_micro"], ear_l_deg, ear_r_deg, ahoge_deg)

    # Silky spring breeze hair wave (masked out of rigid cranium & shoulders)
    dx += st["hair_r"] * silky_wave(yy, ang, 308.0, 235.0, 5.0 + 1.8 * gust_env, secondary_amp=0.22)

    buf = warp_and_composite(bg_buf, fg_rgb, st["body_alpha"], xx, yy, dx, dy)

    # 3. Sunbeams + 2x supersampled depth-softened foreground petals (attenuated over face!)
    beam_str = 6.0 + 9.5 * (0.5 + 0.5 * math.sin(ang)) + 4.5 * spring_env
    buf[..., 0] += st["sunbeams"] * beam_str * 1.0
    buf[..., 1] += st["sunbeams"] * beam_str * 0.94
    buf[..., 2] += st["sunbeams"] * beam_str * 0.78

    fg_ov, fd, _ = new_ss_overlay(2)
    for x0, y0, off, sz, a0, cyc, col in st["petals_fg"]:
        u = (phase * cyc + off) % 1.0
        px = x0 - u * 285.0 + math.sin(u * 3.0 * math.pi + a0) * 32.0
        py = y0 + u * 500.0
        fade = smoothstep(u / 0.12) * (1.0 - smoothstep((u - 0.78) / 0.22))
        draw_sakura_petal(fd, px * ss, py * ss, sz * ss, a0 - u * 4.0 * math.pi, 0.42 + 0.58 * abs(math.cos(u * 4.0 * math.pi + a0 * 0.7)), col, int(202 * fade))

    arm_tx, arm_ty = child_joint_offset((752.0, 446.0), (825.0, 595.0), torso_deg, torso_dy, st["torso_w"])
    palm_x, palm_y = rot_point(642.0 + arm_tx, 386.0 + arm_ty, 752.0 + arm_tx, 446.0 + arm_ty, arm_deg)
    if 1.25 <= t <= 4.30:
        if t < 2.30:
            u = smoothstep((t - 1.25) / 1.05)
            hx = 545.0 + (palm_x - 545.0) * u + math.sin(u * math.pi * 2.0) * 20.0
            hy = 185.0 + (palm_y - 185.0) * u
            ha = smoothstep((t - 1.25) / 0.25)
            hang = -0.6 + u * 1.0
        elif t < 3.18:
            u = (t - 2.30) / 0.88
            hx = palm_x + math.sin(u * math.pi * 2.0) * 3.5
            hy = palm_y - math.sin(u * math.pi) * 5.0
            ha = 1.0
            hang = 0.4 + math.sin(u * math.pi * 2.0) * 0.16
        else:
            u = smoothstep((t - 3.18) / 1.12)
            hx = palm_x - u * 140.0
            hy = palm_y - u * 42.0 + math.sin(u * math.pi * 2.0) * 18.0
            ha = 1.0 - smoothstep((t - 3.78) / 0.52)
            hang = 0.4 - u * 2.2
            for bi in range(6):
                ba_ang = bi * (math.pi / 3.0) + u * 2.6
                dist = 10.0 + u * (58.0 + (bi % 2) * 28.0)
                bx = palm_x - u * 85.0 + math.cos(ba_ang) * dist
                by = palm_y - u * 48.0 + math.sin(ba_ang) * dist * 0.65
                draw_sakura_petal(fd, bx * ss, by * ss, 7.2 * ss, ba_ang, 0.72, (255, 198, 218), int(196 * ha))
        draw_sakura_petal(fd, hx * ss, hy * ss, 11.8 * ss, hang, 0.72, (255, 186, 208), int(228 * ha))
        if ha > 0.25:
            add_radial_glow(buf, xx, yy, hx, hy, 28, 28, (255, 220, 234), 0.10 * ha)

    for mx, my, mr, mph, amp in st["motes"]:
        px = mx + math.sin(ang + mph) * amp
        py = my - math.cos(ang + mph * 0.8) * amp * 0.4
        fd.ellipse([(px - mr) * ss, (py - mr) * ss, (px + mr) * ss, (py + mr) * ss], fill=(255, 248, 224, int(124 * (0.3 + 0.7 * (0.5 + 0.5 * math.sin(2.0 * ang + mph))))))
    fg_arr = resolve_ss_overlay(fg_ov, ss, blur_px=0.55)
    fa = (fg_arr[..., 3:4] / 255.0) * (1.0 - 0.65 * st["face_petal_guard"][..., None])
    buf = buf * (1.0 - fa) + fg_arr[..., :3] * fa

    bk_ov, bkd, bks = new_ss_overlay(2)
    for x0_b, y0_b, off_b, sz_b, a0_b, col_b in [
        (360.0, 260.0, 0.05, 16.5, 0.4, (255, 198, 218)),
        (430.0, 420.0, 0.27, 19.0, 1.8, (255, 212, 226)),
        (1140.0, 60.0, 0.48, 17.5, 2.9, (252, 186, 208)),
        (1240.0, 190.0, 0.69, 15.0, 4.1, (255, 206, 224)),
        (295.0, 390.0, 0.86, 18.0, 5.2, (248, 178, 202)),
    ]:
        ub = (phase + off_b) % 1.0
        pxb = x0_b - ub * 210.0 + math.sin(ub * 2.0 * math.pi + a0_b) * 28.0
        pyb = y0_b + ub * 290.0
        fb = smoothstep(ub / 0.16) * (1.0 - smoothstep((ub - 0.78) / 0.22))
        draw_sakura_petal(bkd, pxb * bks, pyb * bks, sz_b * bks, a0_b + ub * 2.4 * math.pi, 0.48 + 0.52 * abs(math.cos(ub * 3.0 * math.pi + a0_b)), col_b, int(138 * fb))
    bk_arr = resolve_ss_overlay(bk_ov, bks, blur_px=2.2)
    bka = (bk_arr[..., 3:4] / 255.0) * (1.0 - st["face_petal_guard"][..., None])
    buf = buf * (1.0 - bka) + bk_arr[..., :3] * bka

    return np.clip(buf, 0, 255).astype(np.uint8)


# =============================================================================
# Scene 08: Cyberpunk Neon Rain Rooftop — Clean Elbow + Silky Coat + Star-Wonder
# =============================================================================
def build_cyber_state(base: np.ndarray, build_rig: bool = True) -> dict:
    char_poly = [[
        (456, 136), (484, 166), (512, 168), (522, 134), (534, 148), (534, 174),
        (562, 164), (604, 160), (606, 200), (614, 230), (616, 286), (586, 332),
        (600, 355), (618, 368), (642, 344), (664, 304), (702, 314), (706, 366),
        (704, 442), (716, 492), (716, 540), (748, 635),
        (766, 718), (736, 799), (185, 799), (142, 745), (176, 668), (222, 588),
        (274, 520), (242, 488), (200, 442), (206, 385), (275, 340), (350, 286),
        (382, 240), (382, 186), (438, 178),
    ]]
    force_fg = [
        [(432, 185), (568, 185), (580, 415), (665, 799), (332, 799), (378, 380)],
        [(382, 186), (444, 186), (444, 260), (382, 260)],
        [(574, 166), (616, 166), (616, 286), (574, 286)],
        [(656, 350), (676, 336), (694, 318), (700, 324), (688, 350), (702, 362), (696, 392), (678, 408), (656, 390)],
        [(616, 404), (656, 378), (698, 412), (700, 438), (688, 472), (668, 502), (608, 502)],
        [(678, 456), (714, 488), (714, 514), (672, 500)],
        [(204, 380), (368, 286), (368, 510), (218, 470)],
        [(508, 132), (542, 132), (538, 174), (508, 174)],
    ]
    force_bg = [
        [(10, 10), (240, 10), (240, 320), (10, 320)],
        [(720, 10), (1270, 10), (1270, 480), (720, 480)],
        [(260, 80), (446, 80), (446, 174), (260, 174)],
        [(480, 60), (568, 60), (568, 146), (480, 146)],
        [(618, 150), (678, 150), (678, 290), (618, 290)],
        [(636, 312), (684, 312), (668, 340), (652, 356), (650, 378), (624, 388), (622, 334)],
        [(684, 260), (730, 260), (730, 314), (684, 314)],
    ]
    fg_alpha, bg_clean, fg_base = extract_fg_bg(
        base, char_poly, force_fg_polys=force_fg, force_bg_polys=force_bg,
        erode_px=5, dilate_px=7, inpaint_dilate_px=3, soften_interior_sigma=2.0,
    )

    # Zero-guillotine rig: keep body_alpha == fg_alpha; animate pointing arm/sleeve via hair-excluding plateau!
    body_alpha = fg_alpha

    char_head = poly_mask([(436, 138), (576, 146), (592, 232), (582, 345), (434, 345), (392, 212)], blur=6.0)
    canopy_raw = poly_mask([
        (102, 228), (218, 132), (370, 50), (528, 58), (632, 150),
        (666, 212), (620, 300), (578, 300), (566, 200), (492, 178),
        (420, 210), (376, 326), (264, 378), (170, 412), (144, 362), (118, 280),
    ], blur=3.0)
    canopy_mask = np.clip(canopy_raw * (1.0 - char_head), 0.0, 1.0)

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    hero_corridor = np.clip((xx - 88.0) / 18.0, 0.0, 1.0) * np.clip((868.0 - xx) / 18.0, 0.0, 1.0)
    rain_bg = np.clip((1.0 - fg_alpha) * (1.0 - canopy_raw * 0.85), 0.0, 1.0) * hero_corridor

    thigh_anchor = np.clip((792.0 - yy) / 92.0, 0.25, 1.0)
    body_w = poly_mask([(310, 140), (664, 140), (664, 795), (295, 795)], blur=18.0) * thigh_anchor
    head_w = make_cranium_mask((364, 114, 632, 364), neck_y_top=326.0, neck_y_bot=364.0, blur=14.0)
    hair_l_col = poly_mask([(550, 250), (624, 250), (620, 430), (550, 430)], blur=6.0)
    arm_r_w = make_plateau_poly_mask(
        [(646, 312), (710, 312), (710, 452), (686, 488), (620, 466), (622, 396)],
        inner_erode=2, blur=13.0,
    ) * (1.0 - head_w) * (1.0 - hair_l_col)

    hair_l = poly_mask([(176, 310), (340, 290), (338, 560), (176, 565)], blur=16.0) * (1.0 - head_w)
    hair_r = poly_mask([(650, 445), (735, 445), (742, 575), (648, 575)], blur=12.0) * (1.0 - head_w)
    coat_l = poly_mask([(120, 540), (305, 540), (305, 799), (120, 799)], blur=16.0) * thigh_anchor
    coat_r = poly_mask([(680, 545), (788, 545), (788, 799), (680, 799)], blur=14.0) * thigh_anchor

    ripples = [
        (190, 272, 38, 21, 0.00, 2), (264, 152, 42, 23, 0.14, 2),
        (345, 118, 40, 20, 0.28, 2), (472, 112, 38, 19, 0.42, 2),
        (572, 176, 34, 18, 0.56, 2),
    ]
    drips = [(142, 412, 0.05, 3), (262, 378, 0.38, 3), (618, 302, 0.62, 3), (662, 222, 0.18, 4)]

    rng = np.random.default_rng(8080)
    rain_streaks = [(float(rng.uniform(140, 790)), float(rng.uniform(0, 1)), int(rng.choice([2, 3])), float(rng.uniform(38, 82)), int(rng.uniform(52, 96))) for _ in range(16)]
    motes = [(float(rng.uniform(590, 835)), float(rng.uniform(130, 580)), float(rng.uniform(1.3, 2.9)), float(rng.uniform(0, 2 * math.pi)), float(rng.uniform(14, 28))) for _ in range(8)]

    return {
        "clean": fg_base,
        "bg_clean": bg_clean,
        "fg_alpha": fg_alpha,
        "body_alpha": body_alpha,
        "face_micro": build_face_micro_data("08", fg_base),
        "arm_r_w": arm_r_w,
        "rig": build_char_rig("08", fg_base) if build_rig else None,
        "canopy_mask": canopy_mask,
        "rain_bg": rain_bg,
        "body_w": body_w,
        "head_w": head_w,
        "hair_l": hair_l,
        "hair_r": hair_r,
        "coat_l": coat_l,
        "coat_r": coat_r,
        "rim_cyan": build_rim_light_mask(fg_alpha, (0.95, -0.35), width_px=8.0, y_range=(125, 620)),
        "rim_mag": build_rim_light_mask(fg_alpha, (-0.90, -0.25), width_px=7.0, y_range=(140, 620)),
        "ripples": ripples,
        "drips": drips,
        "rain_streaks": rain_streaks,
        "motes": motes,
    }


def render_cyber_frame(st: dict, xx: np.ndarray, yy: np.ndarray, phase: float) -> np.ndarray:
    t = phase * STORY_SEC
    ang = 2.0 * math.pi * phase
    br = organic_breath(phase)
    tap_env, smile_env = dual_act_envs(t, 1.20, 1.95, 3.55, 4.35, 6.45, 7.15)

    torso_deg = math.sin(ang) * 0.7 + 0.7 * smile_env
    torso_dy = -1.9 * br
    bg_buf = st["bg_clean"].copy()

    for idx, (bx, by, col) in enumerate([
        (815, 286, (92, 228, 255)),
        (752, 535, (255, 110, 180)),
    ]):
        add_radial_glow(bg_buf, xx, yy, bx, by, 28, 32, col, 0.045 + 0.08 * (0.5 + 0.5 * math.sin(2.0 * ang + idx * 1.25)) + 0.02 * smile_env)

    rain_ov, rd, ss = new_ss_overlay(2)
    for rx0, off, cyc, slen, alpha_b in st["rain_streaks"]:
        u = (phase * cyc + off) % 1.0
        y_top = -90.0 + u * (H + 170.0)
        x_top = rx0 - u * 130.0
        col = (152, 236, 255, alpha_b) if alpha_b < 96 else (222, 248, 255, alpha_b)
        rd.line([(x_top * ss, y_top * ss), ((x_top - slen * 0.17) * ss, (y_top + slen) * ss)], fill=col, width=2)
    r_arr = resolve_ss_overlay(rain_ov, ss, blur_px=0.55)
    ra = (r_arr[..., 3:4] / 255.0) * st["rain_bg"][..., None]
    bg_buf = bg_buf * (1.0 - ra) + r_arr[..., :3] * ra

    rip_ov, rpd, _ = new_ss_overlay(2)
    for cx, cy, max_rx, max_ry, off, cyc in st["ripples"]:
        u = (phase * cyc + off) % 1.0
        fade = smoothstep(u / 0.15) * (1.0 - smoothstep((u - 0.55) / 0.45))
        if fade <= 0.02:
            continue
        rx = 4.0 + u * max_rx
        ry = 2.5 + u * max_ry
        a = int(172 * fade)
        rpd.ellipse([(cx - rx) * ss, (cy - ry) * ss, (cx + rx) * ss, (cy + ry) * ss], outline=(118, 242, 255, a), width=3)
        if u > 0.22:
            rpd.ellipse([(cx - rx * 0.56) * ss, (cy - ry * 0.56) * ss, (cx + rx * 0.56) * ss, (cy + ry * 0.56) * ss], outline=(224, 252, 255, int(a * 0.65)), width=2)
    rp_arr = resolve_ss_overlay(rip_ov, ss, blur_px=0.45)
    rpa = (rp_arr[..., 3:4] / 255.0) * st["canopy_mask"][..., None]
    bg_buf = bg_buf * (1.0 - rpa) + rp_arr[..., :3] * rpa

    # 2. Foreground body + facial micro-acting BEFORE rigid warp
    fg_rgb, open_w = composite_char_with_open(st["clean"], st["rig"], t) if st["rig"] is not None else (st["clean"], 1.0)
    fg_rgb = apply_face_micro_acting(
        fg_rgb,
        st["face_micro"],
        open_w=open_w,
        gaze_dx=1.8 * tap_env,
        gaze_dy=-1.6 * tap_env,
        sparkle_str=0.40 + 0.65 * tap_env,
        brow_lift_px=1.7 * max(tap_env, smile_env),
        blush_str=0.05 * tap_env + 0.16 * smile_env,
    )
    star_p_rim = 0.5 + 0.5 * math.sin(2.0 * ang + 0.3)
    fg_rgb = apply_rim_light(fg_rgb, st["rim_cyan"], (92, 236, 255), 0.12 + 0.10 * star_p_rim + 0.14 * tap_env)
    fg_rgb = apply_rim_light(fg_rgb, st["rim_mag"], (255, 108, 190), 0.07 + 0.06 * (0.5 + 0.5 * math.sin(ang)))

    head_rel_deg = math.sin(ang + 0.3) * 0.8 - 1.9 * tap_env + 2.0 * smile_env
    dx, dy, _, _ = hierarchical_body_head_disp(
        xx, yy, (505.0, 725.0), torso_deg, torso_dy, st["body_w"],
        (508.0, 345.0), head_rel_deg, st["head_w"],
        max_torso_deg=1.3, max_head_deg=2.3,
    )

    # Hair-safe smooth articulated pointing forearm warp around (628, 476) (zero sleeve/hair guillotine!)
    arm_deg = max(-3.6, min(1.8, -3.2 * tap_env + math.sin(ang) * 0.7))
    adx, ady = rot_disp(xx, yy, 628.0, 476.0, arm_deg, st["arm_r_w"])
    dx += adx
    dy += ady

    # Root-pivoted kemonomimi cat ears (piku twitch on star spark, petan happy droop on ^_^) + ahoge wag
    tw_r = piku_ear_twitch(t, 1.62)
    ear_l_deg = max(-5.0, min(5.0, -2.2 * piku_ear_twitch(t, 1.68) - 4.4 * smile_env))
    ear_r_deg = max(-5.0, min(5.0, 4.8 * tw_r + 4.4 * smile_env))
    ahoge_deg = math.sin(ang) * 3.8 + 7.2 * smile_env * math.sin(ang * 2.0) - 4.2 * tap_env
    dx, dy = add_kemonomimi_disp(dx, dy, xx, yy, st["face_micro"], ear_l_deg, ear_r_deg, ahoge_deg)

    # Silky storm wind travelling wave on outer hair tips & coat hems (solid torso excluded!)
    dx += st["hair_l"] * silky_wave(yy, ang, 272.0, 220.0, 5.5, secondary_amp=0.22)
    dy += st["hair_l"] * np.clip((yy - 272.0) / 220.0, 0.0, 1.0) * (np.cos(ang - 0.8) * 1.2)
    dx += st["hair_r"] * silky_wave(yy, ang, 445.0, 120.0, 4.5, secondary_amp=0.22)
    dx += st["coat_l"] * silky_wave(yy, ang, 520.0, 200.0, 5.5, secondary_amp=0.22)
    dx += st["coat_r"] * silky_wave(yy, ang, 530.0, 190.0, 5.0, secondary_amp=0.22)

    buf = warp_and_composite(bg_buf, fg_rgb, st["body_alpha"], xx, yy, dx, dy)

    # 3. Synced fingertip star + 2x supersampled bloomed Gemini constellation ribbon & astrolabe HUD
    star_x, star_y = rot_point(698.0, 282.0, 628.0, 476.0, arm_deg * 0.85)
    star_p = 0.5 + 0.5 * math.sin(2.0 * ang + 0.3)
    add_radial_glow(buf, xx, yy, star_x, star_y, 44 + 28 * tap_env, 44 + 28 * tap_env, (92, 236, 255), 0.11 + 0.13 * star_p + 0.18 * tap_env)

    fg_ov, fd, _ = new_ss_overlay(2)
    for dx0, dy0, off, cyc in st["drips"]:
        u = (phase * cyc + off) % 1.0
        py = dy0 + (u ** 1.35) * 195.0
        px = dx0 - u * 16.0
        da = int(185 * (1.0 - smoothstep((u - 0.65) / 0.35)))
        if da > 4:
            fd.line([((px + 1.5) * ss, (py - 9.0) * ss), (px * ss, py * ss)], fill=(155, 240, 255, int(da * 0.72)), width=2)
            fd.ellipse([(px - 1.9) * ss, (py - 2.5) * ss, (px + 1.9) * ss, (py + 2.5) * ss], fill=(224, 252, 255, da))

    if 1.40 <= t <= 4.30:
        draw_u = smoothstep((t - 1.40) / 1.50)
        hud_fade = smoothstep((t - 1.40) / 0.30) * (1.0 - smoothstep((t - 3.60) / 0.70))
        n0 = (star_x, star_y)
        nodes = [
            n0, (714.0, 212.0), (778.0, 178.0),
            (832.0, 222.0), (790.0, 280.0),
        ]
        n_segs = len(nodes) - 1
        for si in range(n_segs):
            seg_u = max(0.0, min(1.0, draw_u * n_segs - si))
            if seg_u <= 0.01:
                continue
            p0, p1 = nodes[si], nodes[si + 1]
            ex = p0[0] + (p1[0] - p0[0]) * seg_u
            ey = p0[1] + (p1[1] - p0[1]) * seg_u
            c_mix = si / max(1, n_segs - 1)
            col = (int(92 + 163 * c_mix), int(236 - 120 * c_mix), int(255 - 70 * c_mix), int(210 * hud_fade))
            fd.line([(p0[0] * ss, p0[1] * ss), (ex * ss, ey * ss)], fill=col, width=3)
        for ni, (nx, ny) in enumerate(nodes):
            if draw_u * n_segs >= ni - 0.15:
                na = int(238 * hud_fade)
                add_radial_glow(buf, xx, yy, nx, ny, 16, 16, (118, 244, 255), 0.11 * hud_fade)
                draw_star4(fd, nx * ss, ny * ss, (3.6 + 1.4 * math.sin(ang * 4.0 + ni)) * ss, (228, 252, 255, na))

        if t >= 1.80:
            hud_cx, hud_cy = 752.0, 226.0
            hud_r = 76.0 + 9.0 * math.sin(ang * 2.0)
            hud_a = int(162 * hud_fade * smoothstep((t - 1.80) / 0.35))
            fd.ellipse([(hud_cx - hud_r) * ss, (hud_cy - hud_r) * ss, (hud_cx + hud_r) * ss, (hud_cy + hud_r) * ss], outline=(118, 246, 255, hud_a), width=2)
            fd.ellipse([(hud_cx - hud_r * 0.72) * ss, (hud_cy - hud_r * 0.72) * ss, (hud_cx + hud_r * 0.72) * ss, (hud_cy + hud_r * 0.72) * ss], outline=(255, 118, 196, int(hud_a * 0.85)), width=2)
            for ti in range(6):
                ta = ti * (math.pi / 3.0) + (t - 1.80) * 1.45
                tx = hud_cx + math.cos(ta) * hud_r
                ty = hud_cy + math.sin(ta) * hud_r
                fd.ellipse([(tx - 2.8) * ss, (ty - 2.8) * ss, (tx + 2.8) * ss, (ty + 2.8) * ss], fill=(224, 252, 255, hud_a))
            for di in range(12):
                da = di * (math.pi / 6.0) - (t - 1.80) * 0.9
                r_in = hud_r * 0.80
                r_out = hud_r * (0.94 if di % 3 == 0 else 0.88)
                fd.line([((hud_cx + math.cos(da) * r_in) * ss, (hud_cy + math.sin(da) * r_in) * ss), ((hud_cx + math.cos(da) * r_out) * ss, (hud_cy + math.sin(da) * r_out) * ss)], fill=(158, 244, 255, int(hud_a * 0.85)), width=2)
            a_rot = int(math.degrees((t - 1.80) * 1.6)) % 360
            fd.arc([(hud_cx - hud_r * 0.54) * ss, (hud_cy - hud_r * 0.54) * ss, (hud_cx + hud_r * 0.54) * ss, (hud_cy + hud_r * 0.54) * ss], start=a_rot, end=a_rot + 110, fill=(118, 246, 255, int(hud_a * 0.9)), width=3)
            fd.arc([(hud_cx - hud_r * 0.54) * ss, (hud_cy - hud_r * 0.54) * ss, (hud_cx + hud_r * 0.54) * ss, (hud_cy + hud_r * 0.54) * ss], start=a_rot + 180, end=a_rot + 275, fill=(255, 118, 196, int(hud_a * 0.85)), width=3)

    for g_idx, (gx_u, gy_u, g_ph) in enumerate([(220.0, 384.0, 0.2), (358.0, 344.0, 1.7), (528.0, 294.0, 3.2), (636.0, 258.0, 4.5)]):
        gp = max(0.0, math.sin(2.0 * ang + g_ph)) ** 2
        draw_star4(fd, gx_u * ss, gy_u * ss, (2.2 + 2.0 * gp) * ss, (228, 252, 255, int(198 * gp)))

    draw_star4(fd, star_x * ss, star_y * ss, (4.8 + 2.6 * star_p + 2.4 * tap_env) * ss, (232, 252, 255, int(135 + 115 * star_p)))

    for mx, my, mr, mph, amp in st["motes"]:
        px = mx + math.sin(ang + mph) * amp
        py = my - math.cos(ang + mph * 0.7) * amp * 0.45
        ma = int(112 * (0.3 + 0.7 * (0.5 + 0.5 * math.sin(2.0 * ang + mph))))
        col = (92, 228, 255) if mph < 3.6 else (255, 118, 186)
        fd.ellipse([(px - mr) * ss, (py - mr) * ss, (px + mr) * ss, (py + mr) * ss], fill=(*col, ma))

    fg_glow = resolve_ss_overlay(fg_ov, ss, blur_px=2.2)
    ga = (fg_glow[..., 3:4] / 255.0) * 0.35
    buf = buf * (1.0 - ga) + fg_glow[..., :3] * ga
    fg_arr = resolve_ss_overlay(fg_ov, ss, blur_px=0.45)
    fa = fg_arr[..., 3:4] / 255.0
    buf = buf * (1.0 - fa) + fg_arr[..., :3] * fa

    return np.clip(buf, 0, 255).astype(np.uint8)


SCENE_SPECS = {
    "05": ("05-rainy-cafe", build_cafe_state, render_cafe_frame),
    "06": ("06-sunset-train", build_train_state, render_train_frame),
    "07": ("07-sakura-study", build_sakura_state, render_sakura_frame),
    "08": ("08-cyber-rain", build_cyber_state, render_cyber_frame),
}


def save_seg_audit(scenes: list[str], audit_dir: Path) -> None:
    audit_dir.mkdir(parents=True, exist_ok=True)
    tw, th = 420, 262
    sheet = Image.new("RGB", (tw * 4, th * len(scenes)), (12, 14, 22))
    d = ImageDraw.Draw(sheet)

    yy, xx = np.mgrid[0:H, 0:W]
    chk = (((xx // 16) + (yy // 16)) % 2).astype(np.float32)[..., None]
    chk_bg = chk * np.array([34, 40, 56], dtype=np.float32) + (1.0 - chk) * np.array([18, 22, 32], dtype=np.float32)

    for ri, key in enumerate(scenes):
        stem, build_fn, _ = SCENE_SPECS[key]
        base = np.array(Image.open(ASSETS_DIR / f"{stem}-base.jpg").convert("RGB").resize((W, H), Image.Resampling.LANCZOS), dtype=np.float32)
        st = build_fn(base, build_rig=False)
        a = st["fg_alpha"]
        a_rgb = np.repeat((np.clip(a, 0, 1) * 255).astype(np.uint8)[..., None], 3, axis=2)
        fg_chk = np.clip(chk_bg * (1.0 - a[..., None]) + base * a[..., None], 0, 255).astype(np.uint8)
        cols = [
            (base.astype(np.uint8), f"{key} base"),
            (a_rgb, f"{key} fg_alpha"),
            (st["bg_clean"].astype(np.uint8), f"{key} bg_clean"),
            (fg_chk, f"{key} fg_on_checker"),
        ]
        for ci, (arr, lbl) in enumerate(cols):
            im = Image.fromarray(arr).resize((tw, th), Image.Resampling.LANCZOS)
            sheet.paste(im, (ci * tw, ri * th))
            d.rectangle([ci * tw, ri * th, ci * tw + 165, ri * th + 20], fill=(0, 0, 0))
            d.text((ci * tw + 6, ri * th + 4), lbl, fill=(255, 240, 140))

    out = audit_dir / "seg_audit.png"
    sheet.save(out)
    print(f"Saved segmentation audit: {out}")


def save_face_audit(scenes: list[str], audit_dir: Path) -> None:
    """1:1 native pixel zoomed facial/kemonomimi/prop micro-acting verification sheet."""
    audit_dir.mkdir(parents=True, exist_ok=True)
    tw, th = 310, 265
    # Show neutral | Act II curious gaze + sparkle + piku ear | Act III ^_^ + blush + petan | prop check
    act_ts = {
        "05": (0.20, 1.00, 5.20, 5.60),
        "06": (0.20, 1.75, 5.20, 5.40),
        "07": (0.20, 1.55, 5.20, 2.75),
        "08": (0.20, 1.65, 5.20, 2.75),
    }
    sheet = Image.new("RGB", (tw * 4, th * len(scenes)), (12, 14, 22))
    d = ImageDraw.Draw(sheet)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    for ri, key in enumerate(scenes):
        stem, build_fn, render_fn = SCENE_SPECS[key]
        base = np.array(Image.open(ASSETS_DIR / f"{stem}-base.jpg").convert("RGB").resize((W, H), Image.Resampling.LANCZOS), dtype=np.float32)
        st = build_fn(base, build_rig=True)
        t0, t1, t2, t3 = act_ts[key]
        zx0, zx1, zy0, zy1 = st["rig"]["zoom"]
        px0, px1, py0, py1 = st["rig"]["prop_zoom"]

        panels = [
            (render_fn(st, xx, yy, t0 / STORY_SEC)[zy0:zy1, zx0:zx1], f"{key} neutral ({t0:.2f}s)"),
            (render_fn(st, xx, yy, t1 / STORY_SEC)[zy0:zy1, zx0:zx1], f"{key} gaze+piku ({t1:.2f}s)"),
            (render_fn(st, xx, yy, t2 / STORY_SEC)[zy0:zy1, zx0:zx1], f"{key} ^_^ blush+petan ({t2:.2f}s)"),
            (render_fn(st, xx, yy, t3 / STORY_SEC)[py0:py1, px0:px1], f"{key} prop check ({t3:.2f}s)"),
        ]
        for ci, (arr, lbl) in enumerate(panels):
            im = Image.fromarray(arr)
            # Keep 1:1 native detail, centered/fit cleanly inside cell without aggressive upscaling
            im.thumbnail((tw - 4, th - 24), Image.Resampling.LANCZOS)
            cell = Image.new("RGB", (tw, th), (18, 20, 30))
            cell.paste(im, ((tw - im.width) // 2, 22 + (th - 24 - im.height) // 2))
            sheet.paste(cell, (ci * tw, ri * th))
            d.rectangle([ci * tw, ri * th, ci * tw + tw, ri * th + 20], fill=(8, 10, 18))
            d.text((ci * tw + 8, ri * th + 4), lbl, fill=(255, 232, 150) if ci < 3 else (140, 255, 210))

    out = audit_dir / "kawaii_face_audit.png"
    sheet.save(out)
    print(f"Saved kawaii face audit: {out}")


def save_pose_audit(scenes: list[str], audit_dir: Path) -> None:
    audit_dir.mkdir(parents=True, exist_ok=True)
    tw, th = 384, 240
    ts = [0.20, 1.00, 2.65, 5.40]
    lbls = ["base", "act1", "act2_peak", "act3_kawaii"]
    sheet = Image.new("RGB", (tw * 5, th * len(scenes)), (12, 14, 22))
    d = ImageDraw.Draw(sheet)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    for ri, key in enumerate(scenes):
        stem, build_fn, render_fn = SCENE_SPECS[key]
        base = np.array(Image.open(ASSETS_DIR / f"{stem}-base.jpg").convert("RGB").resize((W, H), Image.Resampling.LANCZOS), dtype=np.float32)
        st = build_fn(base, build_rig=True)
        rendered = [render_fn(st, xx, yy, t / STORY_SEC) for t in ts]
        for ci, (arr, lbl, t) in enumerate(zip(rendered, lbls, ts)):
            im = Image.fromarray(arr).resize((tw, th), Image.Resampling.LANCZOS)
            sheet.paste(im, (ci * tw, ri * th))
            d.rectangle([ci * tw, ri * th, ci * tw + 185, ri * th + 20], fill=(0, 0, 0))
            d.text((ci * tw + 6, ri * th + 4), f"{key} {lbl} ({t:.2f}s)", fill=(255, 240, 140))

        g0 = cv2.cvtColor(rendered[0], cv2.COLOR_RGB2GRAY)
        gp = cv2.cvtColor(rendered[2], cv2.COLOR_RGB2GRAY)
        ov = np.stack([gp, g0, g0], axis=2).astype(np.uint8)
        sheet.paste(Image.fromarray(ov).resize((tw, th), Image.Resampling.LANCZOS), (4 * tw, ri * th))
        d.rectangle([4 * tw, ri * th, 4 * tw + 220, ri * th + 20], fill=(0, 0, 0))
        d.text((4 * tw + 6, ri * th + 4), f"{key} cyan=base / red=act2", fill=(120, 255, 220))

    out = audit_dir / "pose_extremes_audit.png"
    sheet.save(out)
    print(f"Saved pose extremes audit: {out}")


def save_audit_sheet(frames: list[np.ndarray], fps: int, out_path: Path, title: str, zoom: tuple[int, int, int, int]) -> None:
    n = len(frames)
    sample_ts = [0.20, 0.95, 2.65, 3.92, 5.40, 7.80]
    idxs = [min(n - 1, int(round((t / STORY_SEC) * n))) for t in sample_ts]
    labels = ["base", "act1", "act2 peak", "kf1->kf2", "act3 ^_^", "loop end"]
    tw, th = 426, 266
    sheet = Image.new("RGB", (tw * 3, th * 2 + 230), (14, 16, 26))
    d = ImageDraw.Draw(sheet)
    for k, (idx, lbl) in enumerate(zip(idxs, labels)):
        im = Image.fromarray(frames[idx]).resize((tw, th), Image.Resampling.LANCZOS)
        gx, gy = (k % 3) * tw, (k // 3) * th
        sheet.paste(im, (gx, gy))
        d.rectangle([gx, gy, gx + 230, gy + 20], fill=(0, 0, 0))
        d.text((gx + 6, gy + 4), f"{title} {lbl} f{idx:03d} ({idx / fps:.2f}s)", fill=(255, 240, 140))

    zx0, zx1, zy0, zy1 = zoom
    peak_i = min(n - 1, int(round((2.65 / STORY_SEC) * n)))
    kf2_i = min(n - 1, int(round((5.40 / STORY_SEC) * n)))

    g0 = cv2.cvtColor(frames[0], cv2.COLOR_RGB2GRAY)
    gp = cv2.cvtColor(frames[peak_i], cv2.COLOR_RGB2GRAY)
    motion_ov = np.stack([gp, g0, g0], axis=2).astype(np.uint8)

    diff = np.clip(np.abs(frames[-1].astype(np.float32) - frames[0].astype(np.float32)) * 6.0, 0, 255).astype(np.uint8)
    row3 = [
        (frames[kf2_i][zy0:zy1, zx0:zx1], f"zoom act3 ^_^ (f{kf2_i:03d})"),
        (motion_ov, f"cyan=f000 / red=f{peak_i:03d} motion"),
        (diff, "seam diff x6 (last vs f000)"),
    ]
    for k, (arr, lbl) in enumerate(row3):
        im = Image.fromarray(arr).resize((tw, 220), Image.Resampling.LANCZOS)
        sheet.paste(im, (k * tw, th * 2 + 6))
        d.rectangle([k * tw, th * 2 + 6, k * tw + 240, th * 2 + 26], fill=(0, 0, 0))
        d.text((k * tw + 6, th * 2 + 10), lbl, fill=(140, 255, 200))
    sheet.save(out_path)
    print(f"  audit sheet: {out_path}")


def build_scene(key: str, audit_dir: Path | None) -> None:
    stem, build_fn, render_fn = SCENE_SPECS[key]
    base_path = ASSETS_DIR / f"{stem}-base.jpg"
    assert base_path.is_file(), f"Missing base plate: {base_path}"
    base = np.array(Image.open(base_path).convert("RGB").resize((W, H), Image.Resampling.LANCZOS), dtype=np.float32)
    st = build_fn(base, build_rig=True)

    ffmpeg = require_bin("ffmpeg")
    webpmux = require_bin("webpmux")
    out_anim = ASSETS_DIR / f"{stem}-home.webp"
    out_static = ASSETS_DIR / f"{stem}-home-static.webp"
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        chosen = None
        rendered_cache: dict[int, tuple[Path, list[np.ndarray], int]] = {}
        for rung in LADDER:
            if len(rung) == 4:
                fps, q, out_w, out_h = rung
            else:
                fps, q = rung
                out_w, out_h = W, H
            n_frames = int(round(LOOP_SEC * fps))
            if fps not in rendered_cache:
                fdir = tmp / f"{key}_{fps}"
                fdir.mkdir(parents=True, exist_ok=True)
                print(f"[{stem}] Rendering {n_frames} frames @ {fps}fps (cached for all q rungs)...")
                frames: list[np.ndarray] = []
                for i in range(n_frames):
                    phase = i / n_frames
                    arr = render_fn(st, xx, yy, phase)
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
            save_audit_sheet(frames, fps, audit_dir / f"{key}_audit.png", stem, st["rig"]["zoom"])


def main() -> None:
    parser = argparse.ArgumentParser(description="Build 8.0s kawaii 3-act 2.5D Live2D character+scene WebPs for themes 05-08.")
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
