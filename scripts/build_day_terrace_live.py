#!/usr/bin/env python3
"""Build a forward-only 24fps 1280x800 Animated WebP for the Day Terrace ('彩虹晴空露台') theme.

Decodes the supplied source clip at native 24fps (0.20..3.60s), extracts the minimal-delta
natural forward loop (f10..f75), closes f76->f10 with a 12-frame bidirectional cubic DIS
optical-flow bridge (zero ping-pong reversal!), repeats 2x for 156 frames (6.50s @ 24fps),
composites onto assets/03a-day-terrace-base.jpg with border exposure matching and luma
lineart clarity, and layers sunlit drifting clouds, rainbow-tinted Tyndall rays, prism bokeh
sun-motes, and a gentle warm rim highlight along her sunlit silhouette.

Pass the external source MP4 via --video (never hardcoded in repo).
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

from build_v2_scenes_live import (  # noqa: E402
    new_ss_overlay,
    require_bin,
    resolve_ss_overlay,
    sharpen_luma_fg,
    smoothstep,
)
from build_video_wallpapers import build_bottom_ramp_16x10, transform_16x10_subregion  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
DEFAULT_BASE = ASSETS_DIR / "03a-day-terrace-base.jpg"
DEFAULT_OUT_ANIM = ASSETS_DIR / "03a-day-terrace-home.webp"
DEFAULT_OUT_STATIC = ASSETS_DIR / "03a-day-terrace-home-static.webp"

W, H = 1280, 800
SUB_W, SUB_H = 1040, 540
TARGET_BYTES = int(3.88 * 1024 * 1024)
MAX_BYTES = int(3.96 * 1024 * 1024)

LADDER = [
    (24, 86),
    (24, 82),
    (24, 78),
    (24, 74),
    (24, 70),
    (24, 68),
]

START_F, END_F, N_BRIDGE = 0, 50, 12


def decode_clip_24fps(video: Path, start: float, end: float) -> np.ndarray:
    raw = subprocess.check_output(
        [
            require_bin("ffmpeg"),
            "-v", "error",
            "-ss", str(start),
            "-to", str(end),
            "-i", str(video),
            "-vf", "fps=24,scale=1280:720:flags=lanczos,format=rgb24",
            "-f", "rawvideo",
            "-pix_fmt", "rgb24",
            "-",
        ]
    )
    return np.frombuffer(raw, dtype=np.uint8).reshape(-1, 720, 1280, 3).astype(np.float32)


def build_forward_loop_sub(vid_frames: np.ndarray) -> list[np.ndarray]:
    if len(vid_frames) <= END_F:
        raise RuntimeError(f"Expected >{END_F} frames at 24fps, got {len(vid_frames)}")
    subs = [
        np.array(transform_16x10_subregion(Image.fromarray(f.astype(np.uint8), mode="RGB")), dtype=np.float32)
        for f in vid_frames
    ]
    f_start = subs[START_F]
    f_end = subs[END_F]

    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    dis.setFinestScale(0)
    dis.setGradientDescentIterations(36)
    dis.setPatchSize(10)
    dis.setPatchStride(2)
    ga = cv2.cvtColor(np.clip(f_end, 0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
    gb = cv2.cvtColor(np.clip(f_start, 0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
    f_ab = dis.calc(ga, gb, None).astype(np.float32)
    f_ba = dis.calc(gb, ga, None).astype(np.float32)
    for ch in range(2):
        f_ab[..., ch] = cv2.GaussianBlur(f_ab[..., ch], (0, 0), 1.8)
        f_ba[..., ch] = cv2.GaussianBlur(f_ba[..., ch], (0, 0), 1.8)

    gy, gx = np.mgrid[0:SUB_H, 0:SUB_W].astype(np.float32)
    seq = [subs[i] for i in range(START_F, END_F)]
    for k in range(1, N_BRIDGE + 1):
        u = k / float(N_BRIDGE + 1)
        su = smoothstep(u)
        wa = np.clip(cv2.remap(f_end, gx + su * f_ba[..., 0], gy + su * f_ba[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), 0.0, 255.0)
        wb = np.clip(cv2.remap(f_start, gx + (1.0 - su) * f_ab[..., 0], gy + (1.0 - su) * f_ab[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), 0.0, 255.0)
        seq.append(wa * (1.0 - su) + wb * su)
    return seq + seq


def match_border_exposure(vf_sub: np.ndarray, base_sub: np.ndarray, mask_2d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    ring = (mask_2d > 0.15) & (mask_2d < 0.85)
    gain = np.ones(3, dtype=np.float32)
    bias = np.zeros(3, dtype=np.float32)
    if int(ring.sum()) < 40:
        return gain, bias
    for c in range(3):
        sv = vf_sub[..., c][ring]
        sb = base_sub[..., c][ring]
        g = np.std(sb) / max(6.0, float(np.std(sv)))
        g = float(np.clip(g, 0.92, 1.08))
        b = float(np.clip(np.median(sb) - np.median(sv) * g, -12.0, 12.0))
        gain[c] = g
        bias[c] = b
    return gain, bias


def build_sunlit_assets(base: np.ndarray, mask_sub_2d: np.ndarray) -> dict:
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    sky_im = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sky_im).rectangle([0, 0, 770, 286], fill=255)
    sky_mask = np.array(sky_im.filter(ImageFilter.GaussianBlur(radius=16.0)), dtype=np.float32) / 255.0
    sub_cov = np.zeros((H, W), dtype=np.float32)
    sub_cov[0:SUB_H, 240:1280] = mask_sub_2d
    sky_mask *= np.clip(1.0 - sub_cov * 1.4, 0.0, 1.0)

    ray_im = Image.new("L", (W, H), 0)
    ImageDraw.Draw(ray_im).polygon([(0, 0), (540, 0), (835, 470), (240, 488), (0, 390)], fill=255)
    ray_zone = np.array(ray_im.filter(ImageFilter.GaussianBlur(radius=28.0)), dtype=np.float32) / 255.0
    ray_zone *= np.clip((492.0 - yy) / 48.0, 0.0, 1.0)
    u = xx * 0.72 - yy * 0.69
    rays = (0.5 + 0.5 * np.sin(u / 54.0)) ** 2.6 * 0.72 + (0.5 + 0.5 * np.cos(u / 92.0 + 1.1)) ** 2.2 * 0.42
    prism = np.clip((xx - 120.0) / 560.0, 0.0, 1.0)
    ray_r = rays * ray_zone * (1.0 - 0.14 * prism)
    ray_g = rays * ray_zone * (0.94 - 0.05 * prism)
    ray_b = rays * ray_zone * (0.80 + 0.24 * prism)
    ray_tint = np.stack([ray_r, ray_g, ray_b], axis=2).astype(np.float32)

    sun_kiss = np.exp(-(((xx - 925.0) / 88.0) ** 2 + ((yy - 215.0) / 155.0) ** 2) * 1.45)
    sun_kiss *= np.clip(sub_cov * 1.2, 0.0, 1.0)

    clouds = [
        (110.0, 92.0, 128.0, 34.0, 0.00, 0.62),
        (340.0, 138.0, 150.0, 38.0, 0.22, 0.54),
        (560.0, 74.0, 118.0, 28.0, 0.45, 0.58),
        (220.0, 206.0, 108.0, 26.0, 0.68, 0.48),
        (660.0, 182.0, 132.0, 30.0, 0.85, 0.52),
    ]
    rng = np.random.default_rng(3030)
    motes = [
        (
            float(rng.uniform(48, 790)),
            float(rng.uniform(42, 468)),
            float(rng.uniform(2.0, 4.4)),
            float(rng.uniform(0, 2.0 * math.pi)),
            float(rng.uniform(14.0, 26.0)),
            [
                (255, 246, 214),
                (255, 224, 238),
                (214, 242, 255),
                (238, 222, 255),
            ][int(rng.integers(0, 4))],
        )
        for _ in range(14)
    ]
    return {
        "sky_mask": sky_mask,
        "ray_tint": ray_tint,
        "sun_kiss": sun_kiss,
        "clouds": clouds,
        "motes": motes,
        "sub_cov": sub_cov,
    }


def render_frame(
    base: np.ndarray,
    vf_sub: np.ndarray,
    gain: np.ndarray,
    bias: np.ndarray,
    mask_s: np.ndarray,
    mask_sub_2d: np.ndarray,
    atmo: dict,
    phase: float,
) -> np.ndarray:
    ang = 2.0 * math.pi * phase
    out = base.copy()

    adj = np.clip(vf_sub * gain[None, None, :] + bias[None, None, :], 0.0, 255.0)
    adj = sharpen_luma_fg(adj, mask_sub_2d, amount=0.20, sigma=0.85, max_delta=15.0)
    out[0:SUB_H, 240:1280] = adj * mask_s + out[0:SUB_H, 240:1280] * (1.0 - mask_s)

    c_ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cd = ImageDraw.Draw(c_ov)
    for _, cy, rx, ry, off, op in atmo["clouds"]:
        u = (phase + off) % 1.0
        cx = -160.0 + u * 1060.0
        fade = smoothstep(u / 0.16) * (1.0 - smoothstep((u - 0.84) / 0.16)) * op
        if fade <= 0.02:
            continue
        cd.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(255, 252, 246, int(68 * fade)))
        cd.ellipse([cx - rx * 0.62, cy - ry * 1.25, cx + rx * 0.38, cy + ry * 0.55], fill=(255, 254, 250, int(52 * fade)))
    c_arr = np.array(c_ov.filter(ImageFilter.GaussianBlur(radius=9.5)), dtype=np.float32)
    ca = (c_arr[..., 3:4] / 255.0) * atmo["sky_mask"][..., None]
    out = out * (1.0 - ca) + c_arr[..., :3] * ca

    beam_str = 4.5 + 7.5 * (0.5 + 0.5 * math.sin(ang))
    out += atmo["ray_tint"] * beam_str

    kiss_str = 0.045 + 0.045 * (0.5 + 0.5 * math.sin(ang + 0.5))
    kiss_w = (atmo["sun_kiss"] * kiss_str)[..., None]
    out += (255.0 - out) * kiss_w * np.array([1.0, 0.91, 0.76], dtype=np.float32)[None, None, :]

    m_ov, md, ss = new_ss_overlay(2)
    for mx, my, mr, mph, amp, col in atmo["motes"]:
        px = mx + math.sin(ang + mph) * amp
        py = my - math.cos(ang + mph * 0.75) * amp * 0.45
        tw = 0.28 + 0.72 * (0.5 + 0.5 * math.sin(2.0 * ang + mph))
        md.ellipse([(px - mr) * ss, (py - mr) * ss, (px + mr) * ss, (py + mr) * ss], fill=(*col, int(118 * tw)))
        md.ellipse([(px - mr * 0.45) * ss, (py - mr * 0.45) * ss, (px + mr * 0.45) * ss, (py + mr * 0.45) * ss], fill=(255, 255, 255, int(148 * tw)))
    m_arr = resolve_ss_overlay(m_ov, ss, blur_px=0.55)
    ma = m_arr[..., 3:4] / 255.0
    out = out * (1.0 - ma) + m_arr[..., :3] * ma

    return np.clip(out, 0.0, 255.0).astype(np.uint8)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build forward-only 24fps 1280x800 WebP for Day Terrace (03a).")
    parser.add_argument("--video", required=True, type=Path, help="External source MP4 clip for 03a.")
    parser.add_argument("--base", default=DEFAULT_BASE, type=Path)
    parser.add_argument("--out-anim", default=DEFAULT_OUT_ANIM, type=Path)
    parser.add_argument("--out-static", default=DEFAULT_OUT_STATIC, type=Path)
    args = parser.parse_args()

    video = args.video.expanduser().resolve()
    assert video.is_file(), f"Missing --video: {video}"
    base = np.array(
        Image.open(args.base.expanduser().resolve()).convert("RGB").resize((W, H), Image.Resampling.LANCZOS),
        dtype=np.float32,
    )

    print(f"[03a] Decoding {video.name} (0.20..3.60s) at 24fps...")
    vid_frames = decode_clip_24fps(video, 0.20, 3.60)
    seq_subs = build_forward_loop_sub(vid_frames)
    n_frames = len(seq_subs)
    print(f"[03a] Built {n_frames} forward-only seamless frames (2x {n_frames // 2}f = {n_frames/24:.2f}s @ 24fps)")

    m_img = Image.new("L", (1280, 720), 0)
    md = ImageDraw.Draw(m_img)
    md.rectangle([560, 94, 1280, 526], fill=255)
    md.rectangle([902, 518, 1280, 720], fill=255)
    m_img = m_img.filter(ImageFilter.GaussianBlur(radius=14))
    mask_sub_2d = (np.array(transform_16x10_subregion(m_img), dtype=np.float32) / 255.0) * build_bottom_ramp_16x10()[..., 0]
    mask_s = mask_sub_2d[..., None]

    gain, bias = match_border_exposure(seq_subs[0], base[0:SUB_H, 240:1280], mask_sub_2d)
    print(f"[03a] Border exposure match: gain={np.round(gain, 3)}, bias={np.round(bias, 2)}")
    atmo = build_sunlit_assets(base, mask_sub_2d)

    ffmpeg = require_bin("ffmpeg")
    webpmux = require_bin("webpmux")

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        fdir = tmp / "frames"
        fdir.mkdir(parents=True, exist_ok=True)
        frames: list[np.ndarray] = []
        for i in range(n_frames):
            arr = render_frame(base, seq_subs[i], gain, bias, mask_s, mask_sub_2d, atmo, i / float(n_frames))
            frames.append(arr)
            Image.fromarray(arr, mode="RGB").save(fdir / f"f_{i:03d}.png")

        chosen = None
        for fps, q in LADDER:
            cand = tmp / f"03a_{fps}_{q}.webp"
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
                chosen = (cand, fps, q, sz)
                break
        if chosen is None:
            raise RuntimeError("03a-day-terrace-home.webp exceeded size budget at all ladder rungs")

        cand, fps, q, sz = chosen
        args.out_anim.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(cand, args.out_anim)
        subprocess.run([webpmux, "-get", "frame", "1", str(args.out_anim), "-o", str(args.out_static)], check=True)

        info = subprocess.run([webpmux, "-info", str(args.out_anim)], check=True, stdout=subprocess.PIPE, text=True).stdout
        assert int(re.search(r"Number of frames:\s*(\d+)", info, re.IGNORECASE).group(1)) == n_frames
        assert int(re.search(r"Loop Count\s*:\s*(\d+)", info, re.IGNORECASE).group(1)) == 0
        diffs = [float(np.abs(frames[(i + 1) % n_frames].astype(np.float32) - frames[i].astype(np.float32)).mean()) for i in range(n_frames)]
        print(f"SMOOTHNESS {args.out_anim.name}: med={np.median(diffs):.2f}, p95={np.percentile(diffs, 95):.2f}, max={max(diffs):.2f}, loop_seam={diffs[-1]:.2f}")
        print(f"VERIFIED {args.out_anim.name}: {sz} B ({sz/1024/1024:.2f} MiB), {W}x{H}@{fps}fps q={q}, frames={n_frames}, loop=0; static={args.out_static.stat().st_size} B")


if __name__ == "__main__":
    main()
