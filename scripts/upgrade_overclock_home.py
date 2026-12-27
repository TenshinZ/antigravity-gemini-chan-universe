#!/usr/bin/env python3
"""Composite 04-overclock-home.webp onto a full-bleed animated cosmic stage (1280x800, <=3.88 MiB).

Uses a static deep indigo cosmic nebula plate (eliminating full-canvas flicker!) bridged with
crisp 2x-supersampled orbital rings with comet-tail star beads, perspective horizon grid,
vinyl soundwave ripples, beat-synced EQ bloom, twinkling stars, and rising bokeh specks.
"""

import argparse
import math
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageSequence

ROOT = Path(__file__).resolve().parent.parent
MAX_WEBP_BYTES = 4 * 1024 * 1024
TARGET_WEBP_BYTES = int(3.88 * 1024 * 1024)

W, H = 1280, 800
BG_RGB = np.array([11.0, 14.0, 26.0], dtype=np.float32)


def make_base_backdrop() -> tuple[np.ndarray, np.ndarray, list[tuple]]:
    """Precompute static cosmic nebula + deterministic stars + grid params."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = xx / W
    ny = yy / H

    base = np.zeros((H, W, 3), dtype=np.float32)
    base[..., 0] = 10.0 + 18.0 * (1.0 - ny) ** 1.4
    base[..., 1] = 13.0 + 16.0 * (1.0 - ny) ** 1.2
    base[..., 2] = 28.0 + 36.0 * (1.0 - np.abs(nx - 0.5) * 1.4).clip(0, 1) * (1.0 - ny * 0.45)

    # Rich multi-lobe nebula clouds bridging EQ (left), chibi vortex (center), and vinyl (right)
    # Keep hero core slightly darker navy so dark-backed chibi/vinyl blend seamlessly with zero oval cutout
    lobes = [
        (0.50, 0.34, 0.48, 0.40, np.array([54.0, 62.0, 152.0]), 0.38),   # smooth indigo hero aura
        (0.20, 0.50, 0.28, 0.32, np.array([48.0, 162.0, 224.0]), 0.26),  # cyan glow behind EQ
        (0.84, 0.38, 0.28, 0.34, np.array([216.0, 68.0, 148.0]), 0.28),  # magenta glow behind vinyl
        (0.50, 0.88, 0.62, 0.32, np.array([104.0, 52.0, 212.0]), 0.24),  # deep violet floor glow
        (0.08, 0.14, 0.24, 0.24, np.array([76.0, 88.0, 210.0]), 0.22),   # top-left nebula fill
        (0.92, 0.10, 0.24, 0.24, np.array([170.0, 128.0, 238.0]), 0.22), # top-right nebula fill
    ]
    for cx, cy, rx, ry, col, strength in lobes:
        d2 = ((nx - cx) / rx) ** 2 + ((ny - cy) / ry) ** 2
        g = np.exp(-d2 * 1.8) * strength
        base += g[..., None] * col[None, None, :]

    # Subtle radial light sweep mask centered on chibi (x=640, y=245)
    dx = xx - 640.0
    dy = yy - 245.0
    ang = np.arctan2(dy, dx)
    rad = np.hypot(dx, dy) / 760.0
    rays = (0.5 + 0.5 * np.cos(ang * 10.0)) ** 3 * np.exp(-rad * 1.6) * (1.0 - np.exp(-rad * 5.0))

    rng = np.random.default_rng(42026)
    stars = []
    for _ in range(110):
        sx = float(rng.uniform(12, W - 12))
        sy = float(rng.uniform(12, H - 12))
        sr = float(rng.choice([1.0, 1.4, 1.8, 2.5, 3.2], p=[0.42, 0.28, 0.15, 0.10, 0.05]))
        phase = float(rng.uniform(0, 2 * math.pi))
        speed = int(rng.choice([1, 2]))
        col = rng.choice(["#E8ECF8", "#7DD3FC", "#C49BFF", "#FF66A8", "#F2C96B"])
        sparkle = sr >= 2.4
        stars.append((sx, sy, sr, phase, speed, col, sparkle))

    return np.clip(base, 0, 255), rays.astype(np.float32), stars


def hex_rgba(h: str, a: int) -> tuple[int, int, int, int]:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def draw_star4(draw: ImageDraw.ImageDraw, x: float, y: float, r: float, color: tuple[int, int, int, int]) -> None:
    pts = [
        (x, y - r * 2.1),
        (x + r * 0.45, y - r * 0.45),
        (x + r * 2.1, y),
        (x + r * 0.45, y + r * 0.45),
        (x, y + r * 2.1),
        (x - r * 0.45, y + r * 0.45),
        (x - r * 2.1, y),
        (x - r * 0.45, y - r * 0.45),
    ]
    draw.polygon(pts, fill=color)


def build_animated_stage(base: np.ndarray, rays: np.ndarray, stars: list[tuple], phase: float) -> Image.Image:
    """Render one animated full-bleed 1280x800 cosmic frame (static nebula + 2x SS localized FX)."""
    t = phase * 2.0 * math.pi
    pulse = 0.5 + 0.5 * math.sin(t * 2.0)

    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    ss = 2
    overlay = Image.new("RGBA", (W * ss, H * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)

    horizon_y = 520
    vp_x = W // 2
    for i in range(-12, 13):
        bot_x = vp_x + i * 118
        d.line([(vp_x + i * 18) * ss, horizon_y * ss, bot_x * ss, 790 * ss], fill=(96, 125, 255, 28), width=ss)
    n_h = 8
    for k in range(n_h):
        u = (k + phase) / n_h
        gy = horizon_y + (790 - horizon_y) * (u ** 2.1)
        alpha = int(14 + 48 * u * (1.0 - 0.55 * max(0.0, u - 0.65) / 0.35))
        d.line([(0, gy * ss), (W * ss, gy * ss)], fill=(125, 211, 252, alpha), width=ss)
    d.line([(0, horizon_y * ss), (W * ss, horizon_y * ss)], fill=(196, 155, 255, int(52 + 24 * pulse)), width=2 * ss)

    d.ellipse([58 * ss, 130 * ss, 1222 * ss, 608 * ss], outline=(130, 148, 255, 48), width=2 * ss)
    d.ellipse([-120 * ss, 182 * ss, 1400 * ss, 682 * ss], outline=(255, 102, 168, 34), width=ss)
    for b_idx, b_col in enumerate(["#7DD3FC", "#FF66A8"]):
        ang = t + b_idx * math.pi
        for tail_i in range(1, 10):
            ta = ang - tail_i * 0.032
            tx = 640.0 + 582.0 * math.cos(ta)
            ty = 369.0 + 239.0 * math.sin(ta)
            tr = max(1.0, 4.2 - tail_i * 0.36)
            d.ellipse([(tx - tr) * ss, (ty - tr) * ss, (tx + tr) * ss, (ty + tr) * ss], fill=hex_rgba(b_col, int(130 * (1.0 - tail_i / 10.0))))
        bx = 640.0 + 582.0 * math.cos(ang)
        by = 369.0 + 239.0 * math.sin(ang)
        d.ellipse([(bx - 12) * ss, (by - 12) * ss, (bx + 12) * ss, (by + 12) * ss], fill=hex_rgba(b_col, 48))
        draw_star4(d, bx * ss, by * ss, 3.6 * ss, hex_rgba("#FFFFFF", 232))

    vcx, vcy = 1108.0, 324.0
    for r_idx in range(3):
        u = (phase * 2.0 + r_idx / 3.0) % 1.0
        rrx = 126.0 + u * 92.0
        rry = 132.0 + u * 96.0
        ra = int(68 * (1.0 - u) * math.sin(min(1.0, u / 0.16) * math.pi * 0.5))
        rc = "#FF66A8" if r_idx % 2 == 0 else "#7DD3FC"
        d.ellipse([(vcx - rrx) * ss, (vcy - rry) * ss, (vcx + rrx) * ss, (vcy + rry) * ss], outline=hex_rgba(rc, ra), width=2 * ss)
    d.ellipse([(vcx - 168) * ss, (vcy - 176) * ss, (vcx + 168) * ss, (vcy + 176) * ss], fill=hex_rgba("#FF66A8", int(18 + 16 * pulse)))

    eq_p = 0.5 + 0.5 * math.sin(t * 4.0)
    d.ellipse([0, 316 * ss, 322 * ss, 506 * ss], fill=hex_rgba("#7DD3FC", int(18 + 20 * eq_p)))

    bar_c = (125, 211, 252, int(48 + 30 * pulse))
    d.line([(20 * ss, 26 * ss), (112 * ss, 26 * ss)], fill=bar_c, width=2 * ss)
    d.line([(20 * ss, 26 * ss), (20 * ss, 98 * ss)], fill=bar_c, width=2 * ss)
    d.line([((W - 20) * ss, 26 * ss), ((W - 112) * ss, 26 * ss)], fill=(255, 102, 168, int(48 + 30 * pulse)), width=2 * ss)
    d.line([((W - 20) * ss, 26 * ss), ((W - 20) * ss, 98 * ss)], fill=(255, 102, 168, int(48 + 30 * pulse)), width=2 * ss)

    for sx, sy, sr, ph, speed, col, sparkle in stars:
        tw = 0.30 + 0.70 * (0.5 + 0.5 * math.sin(t * speed + ph))
        a = int(min(235, tw * (215 if sparkle else 168)))
        if sparkle:
            draw_star4(d, sx * ss, sy * ss, sr * (0.85 + 0.35 * tw) * ss, hex_rgba(col, a))
        else:
            d.ellipse([(sx - sr) * ss, (sy - sr) * ss, (sx + sr) * ss, (sy + sr) * ss], fill=hex_rgba(col, a))

    for i in range(14):
        ox = (i * 97 + 40) % W
        oy = (H - ((i * 57 + phase * H) % H))
        if 310 < ox < 970 and 70 < oy < 490:
            continue
        r = 1.6 + (i % 3) * 0.9
        c = "#7DD3FC" if i % 3 == 0 else ("#FF66A8" if i % 3 == 1 else "#C49BFF")
        d.ellipse([(ox - r) * ss, (oy - r) * ss, (ox + r) * ss, (oy + r) * ss], fill=hex_rgba(c, 96))

    overlay_1x = overlay.resize((W, H), Image.Resampling.LANCZOS)
    return Image.alpha_composite(img, overlay_1x)


def make_soft_ellipse_alpha(w: int, h: int, inner: float = 0.62) -> np.ndarray:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx - (w - 1) / 2.0) / (w / 2.0)
    ny = (yy - (h - 1) / 2.0) / (h / 2.0)
    r = np.hypot(nx, ny)
    t = np.clip((1.0 - r) / max(1e-4, 1.0 - inner), 0.0, 1.0)
    return 0.5 * (1.0 - np.cos(np.pi * t))


def make_soft_rect_alpha(w: int, h: int, pad: int = 24) -> np.ndarray:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ax = np.minimum(xx / pad, (w - 1 - xx) / pad).clip(0, 1)
    ay = np.minimum(yy / pad, (h - 1 - yy) / pad).clip(0, 1)
    t = ax * ay
    return 0.5 * (1.0 - np.cos(np.pi * t))


def composite_patch(
    canvas_rgb: np.ndarray,
    patch_rgb: np.ndarray,
    dest_x: int,
    dest_y: int,
    edge_mask: np.ndarray,
    preserve_dark_mask: np.ndarray | None = None,
) -> np.ndarray:
    """Seamlessly blend a dark-backed animated region onto canvas_rgb."""
    ph, pw, _ = patch_rgb.shape
    x0, y0 = max(0, dest_x), max(0, dest_y)
    x1, y1 = min(W, dest_x + pw), min(H, dest_y + ph)
    if x1 <= x0 or y1 <= y0:
        return canvas_rgb
    sx0, sy0 = x0 - dest_x, y0 - dest_y
    sx1, sy1 = sx0 + (x1 - x0), sy0 + (y1 - y0)

    src = patch_rgb[sy0:sy1, sx0:sx1].astype(np.float32)
    dst = canvas_rgb[y0:y1, x0:x1]
    em = edge_mask[sy0:sy1, sx0:sx1]

    # Suppress faint baked-in source macro-blocks around #0B0E1A while keeping vivid stars/fireworks/chibi
    delta = np.maximum(0.0, src - BG_RGB[None, None, :])
    lum_alpha = np.clip((delta.max(axis=2) - 15.0) / 30.0, 0.0, 1.0)
    em3 = em[..., None]
    screen = 255.0 - (255.0 - dst) * (255.0 - delta * lum_alpha[..., None]) / 255.0
    if preserve_dark_mask is not None:
        # Only protect truly dark interior pixels (strictly inside vinyl center)
        lum_alpha = np.maximum(lum_alpha, preserve_dark_mask[sy0:sy1, sx0:sx1])
    alpha = (lum_alpha * em)[..., None]
    blended = src * alpha + screen * (1.0 - alpha)
    out = blended * em3 + dst * (1.0 - em3)
    if preserve_dark_mask is not None:
        core = (preserve_dark_mask[sy0:sy1, sx0:sx1] * em)[..., None]
        out = out * core + np.maximum(dst, out) * (1.0 - core)
    else:
        out = np.maximum(dst, out)

    result = canvas_rgb.copy()
    result[y0:y1, x0:x1] = np.clip(out, 0, 255)
    return result


def build_video_patches(video_path: Path) -> tuple[list[np.ndarray], list[np.ndarray], list[np.ndarray]]:
    """Decode clean source MP4 at native 24fps and build a 144-frame seamless loop (f68..f199 + 12f cubic DIS bridge)."""
    import cv2

    raw = subprocess.check_output([
        require_bin("ffmpeg"), "-v", "error",
        "-i", str(video_path),
        "-vf", "fps=24,scale=1280:720:flags=lanczos,format=rgb24",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ])
    vid = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 720, 1280, 3)
    if len(vid) <= 213:
        raise RuntimeError(f"Expected >213 decoded frames at 24fps from {video_path}, got {len(vid)}")

    c_all = vid[:, 42:468, 265:985, :].astype(np.float32)
    v_all = vid[:, 225:535, 975:1265, :].astype(np.float32)
    e_all = vid[:, 585:695, 12:242, :].astype(np.float32)

    start_f, end_f, n_bridge = 68, 200, 12
    f_start = c_all[start_f]
    f_end = c_all[end_f]

    g_end = cv2.cvtColor(np.clip(f_end[90:310, 220:500], 0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
    g_sta = cv2.cvtColor(np.clip(f_start[90:310, 220:500], 0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
    w_tr = np.eye(2, 3, dtype=np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 100, 1e-5)
    cc, w_tr = cv2.findTransformECC(g_sta, g_end, w_tr, cv2.MOTION_TRANSLATION, criteria)
    tx, ty = float(w_tr[0, 2]), float(w_tr[1, 2])
    print(f"  04 face ECC alignment f{end_f}->f{start_f}: tx={tx:.2f}, ty={ty:.2f}, cc={cc:.4f}")

    h0, w0 = f_start.shape[:2]
    m_e2s = np.array([[1.0, 0.0, -tx], [0.0, 1.0, -ty]], dtype=np.float32)
    f_end_aligned = np.clip(cv2.warpAffine(f_end, m_e2s, (w0, h0), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), 0.0, 255.0)

    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    dis.setFinestScale(1)
    dis.setGradientDescentIterations(28)
    dis.setPatchSize(12)
    dis.setPatchStride(4)
    ge_a = cv2.cvtColor(np.clip(f_end_aligned, 0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
    gs_a = cv2.cvtColor(np.clip(f_start, 0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
    fl_es = dis.calc(ge_a, gs_a, None).astype(np.float32)
    fl_se = dis.calc(gs_a, ge_a, None).astype(np.float32)
    for ch in range(2):
        fl_es[..., ch] = cv2.GaussianBlur(fl_es[..., ch], (0, 0), 2.4)
        fl_se[..., ch] = cv2.GaussianBlur(fl_se[..., ch], (0, 0), 2.4)
    gy0, gx0 = np.mgrid[0:h0, 0:w0].astype(np.float32)

    c_seq = [c_all[i] for i in range(start_f, end_f)]
    v_seq = [v_all[i] for i in range(start_f, end_f)]
    e_seq = [e_all[i] for i in range(start_f, end_f)]

    for k in range(1, n_bridge + 1):
        u = k / float(n_bridge + 1)
        su = u * u * (3.0 - 2.0 * u)
        wa = np.clip(cv2.remap(f_end_aligned, gx0 + su * fl_se[..., 0], gy0 + su * fl_se[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), 0.0, 255.0)
        wb = np.clip(cv2.remap(f_start, gx0 + (1.0 - su) * fl_es[..., 0], gy0 + (1.0 - su) * fl_es[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), 0.0, 255.0)
        blended = wa * (1.0 - su) + wb * su
        m_pos = np.array([[1.0, 0.0, (1.0 - su) * tx], [0.0, 1.0, (1.0 - su) * ty]], dtype=np.float32)
        c_seq.append(np.clip(cv2.warpAffine(blended, m_pos, (w0, h0), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), 0.0, 255.0))
        v_seq.append(v_all[end_f] * (1.0 - su) + v_all[start_f] * su)
        e_seq.append(e_all[end_f] * (1.0 - su) + e_all[start_f] * su)

    print(f"  Built {len(c_seq)} aligned seamless frames (body={end_f - start_f}, bridge={n_bridge})")
    return c_seq, v_seq, e_seq


def require_bin(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise RuntimeError(f"Required binary '{name}' not found on PATH.")
    return path


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Upgrade 04-overclock-home.webp to a full-bleed cosmic stage.")
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--input", type=Path, help="Original 04-overclock-home.webp")
    src.add_argument("--video", type=Path, help="Clean source MP4 for ghost-free ECC+DIS loop bridging")
    p.add_argument("--output", default=ROOT / "assets" / "04-overclock-home.webp", type=Path)
    p.add_argument("--static-output", default=ROOT / "assets" / "04-overclock-home-static.webp", type=Path)
    return p.parse_args()


def main() -> None:
    args = parse_args()
    base, rays, stars = make_base_backdrop()

    c_size = (840, 520)   # 1280x800 hero vortex + chibi + fireworks
    v_size = (328, 344)   # vinyl turntable
    e_size = (276, 138)   # EQ bars

    c_em = make_soft_ellipse_alpha(c_size[0], c_size[1], inner=0.58)
    c_core_full = None

    v_em = make_soft_ellipse_alpha(v_size[0], v_size[1], inner=0.64)
    v_core = make_soft_ellipse_alpha(v_size[0] - 92, v_size[1] - 108, inner=0.80)
    v_core_full = np.zeros((v_size[1], v_size[0]), dtype=np.float32)
    vy0 = (v_size[1] - v_core.shape[0]) // 2
    vx0 = (v_size[0] - v_core.shape[1]) // 2
    v_core_full[vy0 : vy0 + v_core.shape[0], vx0 : vx0 + v_core.shape[1]] = v_core

    e_em = make_soft_rect_alpha(e_size[0], e_size[1], pad=22)

    ffmpeg = require_bin("ffmpeg")
    webpmux = require_bin("webpmux")

    if args.video is not None:
        vpath = args.video.expanduser().resolve()
        print(f"Decoding & bridging seamless 144-frame 24fps loop from {vpath.name}...")
        c_seq, v_seq, e_seq = build_video_patches(vpath)
        n_base = len(c_seq)  # 144 frames @ 24fps (6.00s)
        ladder = [
            (24, 84),
            (24, 80),
            (24, 76),
            (24, 72),
            (24, 68),
        ]
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            for fps, q in ladder:
                n_out = n_base
                fdir = tmp / f"vrun_{n_out}_{fps}_{q}"
                fdir.mkdir(parents=True, exist_ok=True)
                for i in range(n_out):
                    phase = i / float(n_out)
                    src_idx = i % n_base
                    stage = build_animated_stage(base, rays, stars, phase).convert("RGB")
                    canvas = np.array(stage, dtype=np.float32)

                    c_p = np.array(Image.fromarray(np.clip(c_seq[src_idx], 0, 255).astype(np.uint8)).resize(c_size, Image.Resampling.LANCZOS), dtype=np.float32)
                    v_p = np.array(Image.fromarray(np.clip(v_seq[src_idx], 0, 255).astype(np.uint8)).resize(v_size, Image.Resampling.LANCZOS), dtype=np.float32)
                    e_p = np.array(Image.fromarray(np.clip(e_seq[src_idx], 0, 255).astype(np.uint8)).resize(e_size, Image.Resampling.LANCZOS), dtype=np.float32)

                    canvas = composite_patch(canvas, c_p, 220, 12, c_em, c_core_full)
                    canvas = composite_patch(canvas, v_p, 944, 152, v_em, v_core_full)
                    canvas = composite_patch(canvas, e_p, 20, 342, e_em, None)

                    Image.fromarray(np.clip(canvas, 0, 255).astype(np.uint8), mode="RGB").save(fdir / f"f_{i:03d}.png")

                cand = tmp / f"04_vid_{n_out}_{q}.webp"
                subprocess.run([
                    ffmpeg, "-y", "-v", "error",
                    "-framerate", str(fps), "-i", str(fdir / "f_%03d.png"),
                    "-c:v", "libwebp_anim", "-loop", "0", "-pix_fmt", "yuv420p",
                    "-q:v", str(q), "-compression_level", "5", str(cand),
                ], check=True)
                sz = cand.stat().st_size
                print(f"  04-fullbleed candidate {W}x{H} {n_out}f@{fps}fps q={q}: {sz / 1024 / 1024:.2f} MiB")
                if sz <= TARGET_WEBP_BYTES and sz <= MAX_WEBP_BYTES:
                    args.output.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(cand, args.output)
                    subprocess.run([
                        webpmux, "-get", "frame", "1", str(args.output), "-o", str(args.static_output)
                    ], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                    print(f"WROTE {args.output} ({sz} B) and {args.static_output} ({args.static_output.stat().st_size} B)")
                    return
        raise RuntimeError("Could not fit full-bleed 04-overclock-home.webp under 3.85 MiB")

    src_im = Image.open(args.input.expanduser().resolve())
    frames_orig = [f.convert("RGB") for f in ImageSequence.Iterator(src_im)]
    print(f"Loaded {len(frames_orig)} frames from {args.input}")

    # Scale patches up slightly so hero, vinyl, and EQ fill the 1280x720 stage harmoniously
    c_box = (275, 25, 965, 455)   # 690x430 center vortex + chibi + fireworks
    v_box = (960, 145, 1265, 465) # 305x320 vinyl
    e_box = (18, 338, 260, 458)   # 242x120 eq

    ladder = [
        (112, 16, 1280, 720, 82),
        (96, 14, 1280, 720, 80),
        (84, 12, 1280, 720, 78),
        (72, 11, 1280, 720, 74),
        (72, 11, 1024, 576, 76),
    ]

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for n_out, fps, ow, oh, q in ladder:
            fdir = tmp / f"run_{n_out}_{ow}_{q}"
            fdir.mkdir(parents=True, exist_ok=True)
            for i in range(n_out):
                phase = i / n_out
                src_idx = int(round(phase * (len(frames_orig) - 1)))
                orig = frames_orig[src_idx]

                stage = build_animated_stage(base, rays, stars, phase).convert("RGB")
                canvas = np.array(stage, dtype=np.float32)

                c_p = np.array(orig.crop(c_box).resize(c_size, Image.Resampling.LANCZOS), dtype=np.float32)
                v_p = np.array(orig.crop(v_box).resize(v_size, Image.Resampling.LANCZOS), dtype=np.float32)
                e_p = np.array(orig.crop(e_box).resize(e_size, Image.Resampling.LANCZOS), dtype=np.float32)

                canvas = composite_patch(canvas, c_p, 234, 0, c_em, c_core_full)
                canvas = composite_patch(canvas, v_p, 952, 132, v_em, v_core_full)
                canvas = composite_patch(canvas, e_p, 20, 312, e_em, None)

                out_im = Image.fromarray(np.clip(canvas, 0, 255).astype(np.uint8), mode="RGB")
                if (ow, oh) != (W, H):
                    out_im = out_im.resize((ow, oh), Image.Resampling.LANCZOS)
                out_im.save(fdir / f"f_{i:03d}.png")

            cand = tmp / f"04_{n_out}_{ow}_{q}.webp"
            subprocess.run([
                ffmpeg, "-y", "-v", "error",
                "-framerate", str(fps), "-i", str(fdir / "f_%03d.png"),
                "-c:v", "libwebp_anim", "-loop", "0", "-pix_fmt", "yuv420p",
                "-q:v", str(q), "-compression_level", "4", str(cand),
            ], check=True)
            sz = cand.stat().st_size
            print(f"  04-fullbleed candidate {ow}x{oh} {n_out}f@{fps}fps q={q}: {sz / 1024 / 1024:.2f} MiB")
            if sz <= TARGET_WEBP_BYTES and sz <= MAX_WEBP_BYTES:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(cand, args.output)
                # Extract frame 1 still WebP
                subprocess.run([
                    "webpmux", "-get", "frame", "1", str(args.output), "-o", str(args.static_output)
                ], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                print(f"WROTE {args.output} ({sz} B) and {args.static_output} ({args.static_output.stat().st_size} B)")
                return

    raise RuntimeError("Could not fit full-bleed 04-overclock-home.webp under 3.85 MiB")


if __name__ == "__main__":
    main()
