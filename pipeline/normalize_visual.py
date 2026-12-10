#!/usr/bin/env python3
"""Normalize generated WW2 illustrations to strict pure neutral B&W monochrome grayscale
with subtle authentic vintage archival print texture (ZERO sepia/yellow/brown tint, ZERO outer borders).
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


def detect_margin_crop(gray: np.ndarray, max_trim_frac: float = 0.045) -> tuple[int, int, int, int]:
    """Detect uniform paper borders or rectangular frame lines near edges and return clean full-bleed box."""
    h, w = gray.shape
    max_y = int(h * max_trim_frac)
    max_x = int(w * max_trim_frac)

    def scan_edge(profile_std: np.ndarray, profile_mean: np.ndarray, limit: int) -> int:
        cut = 0
        for i in range(limit):
            if profile_std[i] < 24.0 or profile_mean[i] > 218.0 or profile_mean[i] < 45.0:
                cut = i + 1
            else:
                if cut > 0 and i + 3 < limit and profile_mean[i] < 95.0:
                    cut = i + 2
                else:
                    break
        return cut

    top = scan_edge(gray[:max_y].std(axis=1), gray[:max_y].mean(axis=1), max_y)
    bot = scan_edge(gray[h - max_y :][::-1].std(axis=1), gray[h - max_y :][::-1].mean(axis=1), max_y)
    left = scan_edge(gray[:, :max_x].std(axis=0), gray[:, :max_x].mean(axis=0), max_x)
    right = scan_edge(gray[:, w - max_x :][:, ::-1].std(axis=0), gray[:, w - max_x :][:, ::-1].mean(axis=0), max_x)

    if any(v > 0 for v in (top, bot, left, right)):
        top = min(max_y, top + 6)
        bot = min(max_y, bot + 6)
        left = min(max_x, left + 6)
        right = min(max_x, right + 6)

    return (left, top, w - right, h - bot)


def apply_vintage_archival_monochrome(gray_im: Image.Image, seed_key: str) -> Image.Image:
    """Apply subtle realistic archival B&W print aging while staying 100% pure neutral grayscale (zero yellow)."""
    # Tiny optical softness like real ink absorbed into antique rag paper
    soft = gray_im.filter(ImageFilter.GaussianBlur(radius=0.35))
    arr = np.asarray(gray_im, dtype=np.float32) * 0.72 + np.asarray(soft, dtype=np.float32) * 0.28

    h, w = arr.shape
    seed = int(hashlib.sha256(seed_key.encode("utf-8")).hexdigest()[:8], 16)
    rng = np.random.default_rng(seed)

    # 1. Restrained vintage tonal curve: gently lifted archival matte blacks (10) & muted newsprint whites (236)
    arr = 10.0 + (arr / 255.0) * (236.0 - 10.0)

    # 2. Subtle multi-scale paper fiber mottling (very gentle, authentic archival texture)
    coarse = rng.normal(0.0, 1.0, (max(8, h // 48), max(8, w // 48))).astype(np.float32)
    coarse_im = Image.fromarray(np.clip(coarse * 32.0 + 128.0, 0, 255).astype(np.uint8)).resize(
        (w, h), Image.Resampling.BICUBIC
    )
    paper_mottle = (np.asarray(coarse_im, dtype=np.float32) - 128.0) * 0.14  # ~ +/- 4.5 gray levels

    # 3. Fine silver-halide / antique print grain
    fine_grain = rng.normal(0.0, 3.8, (h, w)).astype(np.float32)

    # 4. Ultra-subtle archival edge falloff (natural lens/print aging, never dark vignette)
    yy = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
    r2 = np.clip(xx * xx + yy * yy, 0.0, 2.0)
    edge_falloff = 1.0 - 0.065 * np.power(r2 / 2.0, 1.6)

    aged = (arr + paper_mottle + fine_grain) * edge_falloff

    # 5. Sparse, very tiny natural archival dust specks (realistic, non-distracting)
    n_specks = max(25, (w * h) // 70000)
    sy = rng.integers(8, h - 8, size=n_specks)
    sx = rng.integers(8, w - 8, size=n_specks)
    for y, x in zip(sy, sx):
        delta = float(rng.choice([-28.0, -20.0, 18.0]))
        aged[y : y + 2, x : x + 2] += delta

    out_u8 = np.clip(aged, 0.0, 255.0).astype(np.uint8)
    return Image.fromarray(out_u8, mode="L")


def normalize_visual(src: Path, dst: Path, min_width: int = 1920, min_height: int = 1080) -> dict:
    im = Image.open(src).convert("L")  # Strip ALL yellow/sepia/brown chroma immediately
    arr = np.asarray(im, dtype=np.float32)
    box = detect_margin_crop(arr)
    im = im.crop(box)

    # Cover-crop to exact 16:9 aspect ratio
    w, h = im.size
    target_ratio = 16.0 / 9.0
    cur_ratio = w / h
    if abs(cur_ratio - target_ratio) > 0.002:
        if cur_ratio > target_ratio:
            new_w = int(round(h * target_ratio))
            x0 = (w - new_w) // 2
            im = im.crop((x0, 0, x0 + new_w, h))
        else:
            new_h = int(round(w / target_ratio))
            y0 = (h - new_h) // 2
            im = im.crop((0, y0, w, y0 + new_h))

    if im.size[0] < min_width or im.size[1] < min_height:
        im = im.resize((min_width, min_height), Image.Resampling.LANCZOS)

    aged = apply_vintage_archival_monochrome(im, seed_key=dst.name)

    # Save strictly neutral grayscale RGB (R == G == B at every single pixel)
    rgb = Image.merge("RGB", (aged, aged, aged))
    dst.parent.mkdir(parents=True, exist_ok=True)
    rgb.save(dst, format="PNG", optimize=True)

    rgb_arr = np.asarray(rgb)
    max_chroma_diff = int(np.max(np.abs(rgb_arr[:, :, 0].astype(int) - rgb_arr[:, :, 2].astype(int))))
    return {
        "source": str(src),
        "output": str(dst),
        "crop_box": list(box),
        "final_size": list(rgb.size),
        "max_rgb_chroma_diff": max_chroma_diff,
        "pure_monochrome_verified": max_chroma_diff == 0,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Normalize WW2 illustration to pure vintage B&W full-bleed 16:9 PNG.")
    parser.add_argument("src", type=Path)
    parser.add_argument("dst", type=Path)
    args = parser.parse_args()
    info = normalize_visual(args.src, args.dst)
    print(info)
    return 0


if __name__ == "__main__":
    sys.exit(main())
