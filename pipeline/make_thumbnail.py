#!/usr/bin/env python3
"""Compose high-contrast pure B&W WW2 Documentary thumbnails optimized for mobile & 168x94px Suggested cards.

V2 Mobile High-Contrast Woodcut Engine:
- Separates thumbnail tonal curve from in-video archival matte curve (S-curve + percentile stretch).
- Supports focal zoom cropping (--zoom, --focus-xy) so 1 dominant subject fills 65-75% of the frame.
- Supports channel-proven Red Pill Badge (--badge-style pill, #CC1818) or bold outlined text.
- Automatically computes and reports 168x94px small-screen contrast QC metrics (StdDev >= 68 target).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]


def load_bold_font(size: int) -> ImageFont.FreeTypeFont:
    for p in FONT_CANDIDATES:
        if Path(p).exists():
            return ImageFont.truetype(p, size=size)
    return ImageFont.load_default()


def apply_focal_crop_16x9(
    im: Image.Image,
    zoom: float = 1.0,
    focus_xy: tuple[float, float] = (0.5, 0.5),
    out_size: tuple[int, int] = (1280, 720),
) -> Image.Image:
    """Cover-crop to 16:9 and optionally zoom into a normalized focal point (fx, fy)."""
    w, h = im.size
    target_ratio = out_size[0] / out_size[1]
    cur_ratio = w / h
    if abs(cur_ratio - target_ratio) > 0.005:
        if cur_ratio > target_ratio:
            nw = int(round(h * target_ratio))
            x0 = (w - nw) // 2
            im = im.crop((x0, 0, x0 + nw, h))
        else:
            nh = int(round(w / target_ratio))
            y0 = (h - nh) // 2
            im = im.crop((0, y0, w, y0 + nh))
        w, h = im.size

    zoom = max(1.0, float(zoom))
    if zoom > 1.001:
        cw = int(round(w / zoom))
        ch = int(round(h / zoom))
        fx = min(1.0, max(0.0, float(focus_xy[0])))
        fy = min(1.0, max(0.0, float(focus_xy[1])))
        cx = int(round(fx * w))
        cy = int(round(fy * h))
        x0 = max(0, min(w - cw, cx - cw // 2))
        y0 = max(0, min(h - ch, cy - ch // 2))
        im = im.crop((x0, y0, x0 + cw, y0 + ch))

    return im.resize(out_size, Image.Resampling.LANCZOS)


def apply_woodcut_scurve(gray: Image.Image, strength: float = 1.0) -> Image.Image:
    """Transform flat mid-gray archival engraving into punchy high-contrast woodcut readable at 168x94px."""
    arr = np.asarray(gray, dtype=np.float32)

    # 1. Stretch histogram using 4th-96th percentiles so true blacks (<35) & crisp whites (>220) exist
    p_low = float(np.percentile(arr, 4.0))
    p_high = float(np.percentile(arr, 96.0))
    if p_high - p_low > 10.0:
        arr = (arr - p_low) / (p_high - p_low) * 255.0
    arr = np.clip(arr, 0.0, 255.0)

    # 2. Sigmoid S-curve centered at midtone (0.5) to eliminate muddy mid-grays
    x = arr / 255.0
    k = 5.4 * max(0.5, float(strength))
    s = 1.0 / (1.0 + np.exp(-k * (x - 0.5)))
    s_min = 1.0 / (1.0 + math.exp(0.5 * k))
    s_max = 1.0 / (1.0 + math.exp(-0.5 * k))
    s_norm = (s - s_min) / (s_max - s_min)

    # Blend 85% S-curve + 15% stretched linear to preserve engraving detail
    out = np.clip((0.85 * s_norm + 0.15 * x) * 255.0, 0.0, 255.0).astype(np.uint8)
    im = Image.fromarray(out, mode="L")
    # Crisp unsharp mask so ink linework stays sharp on mobile screens
    im = im.filter(ImageFilter.UnsharpMask(radius=1.6, percent=135, threshold=4))
    return im


def measure_small_screen_qc(im: Image.Image) -> dict:
    """Measure luminance contrast at actual 168x94px mobile/suggested card size."""
    small = np.asarray(im.convert("L").resize((168, 94), Image.Resampling.BOX), dtype=np.float32)
    std_val = round(float(small.std()), 1)
    black_pct = round(float((small < 35).mean() * 100.0), 1)
    white_pct = round(float((small > 220).mean() * 100.0), 1)
    midgray_pct = round(float(((small >= 60) & (small <= 190)).mean() * 100.0), 1)
    return {
        "small_screen_168x94_std": std_val,
        "black_pct": black_pct,
        "white_pct": white_pct,
        "midgray_pct": midgray_pct,
        "mobile_contrast_pass": bool(std_val >= 65.0 and midgray_pct <= 58.0),
    }


def draw_red_arrow(
    im: Image.Image,
    start_xy: tuple[float, float],
    end_xy: tuple[float, float],
    color: tuple[int, int, int] = (224, 24, 24),
    shaft_width: int = 28,
    head_len: int = 72,
    head_width: int = 70,
) -> Image.Image:
    w, h = im.size
    x1, y1 = start_xy[0] * w, start_xy[1] * h
    x2, y2 = end_xy[0] * w, end_xy[1] * h

    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy)
    if length < 1:
        return im
    ux, uy = dx / length, dy / length
    px, py = -uy, ux

    shaft_end_x = x2 - ux * (head_len * 0.72)
    shaft_end_y = y2 - uy * (head_len * 0.72)

    poly = [
        (x1 + px * (shaft_width / 2), y1 + py * (shaft_width / 2)),
        (shaft_end_x + px * (shaft_width / 2), shaft_end_y + py * (shaft_width / 2)),
        (shaft_end_x + px * (head_width / 2), shaft_end_y + py * (head_width / 2)),
        (x2, y2),
        (shaft_end_x - px * (head_width / 2), shaft_end_y - py * (head_width / 2)),
        (shaft_end_x - px * (shaft_width / 2), shaft_end_y - py * (shaft_width / 2)),
        (x1 - px * (shaft_width / 2), y1 - py * (shaft_width / 2)),
    ]

    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sh_draw = ImageDraw.Draw(sh)
    sh_poly = [(x + 5, y + 6) for x, y in poly]
    sh_draw.polygon(sh_poly, fill=(0, 0, 0, 220))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=6))
    overlay = Image.alpha_composite(overlay, sh)

    draw = ImageDraw.Draw(overlay)
    draw.polygon(poly, fill=(*color, 255), outline=(255, 255, 255, 255))
    return Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")


def draw_title_text(
    im: Image.Image,
    text: str,
    pos: str = "top_left",
    fontsize: int = 104,
    badge_style: str = "pill",
    pill_color: tuple[int, int, int] = (204, 24, 24),
) -> Image.Image:
    w, h = im.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = load_bold_font(fontsize)
    lines = [ln.strip().upper() for ln in text.split("|") if ln.strip()]

    pad_x = int(w * 0.05)
    pad_y = int(h * 0.06)

    if badge_style == "pill":
        bboxes = [draw.textbbox((0, 0), ln, font=font) for ln in lines]
        line_heights = [b[3] - b[1] for b in bboxes]
        line_widths = [b[2] - b[0] for b in bboxes]
        pill_pad_x = int(fontsize * 0.34)
        pill_pad_y = int(fontsize * 0.22)
        line_gap = int(fontsize * 0.24)
        box_heights = [lh + 2 * pill_pad_y for lh in line_heights]
        total_h = sum(box_heights) + line_gap * max(0, len(lines) - 1)

        if pos.startswith("bottom"):
            y = h - pad_y - total_h
        elif pos.startswith("mid"):
            y = (h - total_h) // 2
        else:
            y = pad_y

        for ln, lw, lh, bb, bh in zip(lines, line_widths, line_heights, bboxes, box_heights):
            bw = lw + 2 * pill_pad_x
            if pos.endswith("right"):
                bx = w - pad_x - bw
            elif pos.endswith("center"):
                bx = (w - bw) // 2
            else:
                bx = pad_x

            radius = min(22, bh // 3)
            # Crisp drop shadow behind red pill
            draw.rounded_rectangle(
                [bx + 6, y + 7, bx + bw + 6, y + bh + 7],
                radius=radius,
                fill=(0, 0, 0, 210),
            )
            # Bold crimson red pill with subtle dark rim
            draw.rounded_rectangle(
                [bx, y, bx + bw, y + bh],
                radius=radius,
                fill=(*pill_color, 255),
                outline=(15, 15, 15, 255),
                width=4,
            )
            tx = bx + pill_pad_x - bb[0]
            ty = y + pill_pad_y - bb[1]
            draw.text((tx + 2, ty + 3), ln, font=font, fill=(0, 0, 0, 140))
            draw.text((tx, ty), ln, font=font, fill=(255, 255, 255, 255))
            y += bh + line_gap

        return Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")

    # Legacy outlined white text mode
    bboxes = [draw.textbbox((0, 0), ln, font=font, stroke_width=8) for ln in lines]
    line_heights = [b[3] - b[1] for b in bboxes]
    line_widths = [b[2] - b[0] for b in bboxes]
    line_gap = int(fontsize * 0.16)
    total_h = sum(line_heights) + line_gap * max(0, len(lines) - 1)

    if pos.startswith("bottom"):
        y = h - pad_y - total_h
    elif pos.startswith("mid"):
        y = (h - total_h) // 2
    else:
        y = pad_y

    for ln, lw, lh in zip(lines, line_widths, line_heights):
        if pos.endswith("right"):
            x = w - pad_x - lw
        elif pos.endswith("center"):
            x = (w - lw) // 2
        else:
            x = pad_x

        draw.text((x + 5, y + 6), ln, font=font, fill=(0, 0, 0, 220), stroke_width=8, stroke_fill=(0, 0, 0, 220))
        draw.text((x, y), ln, font=font, fill=(255, 255, 255, 255), stroke_width=7, stroke_fill=(12, 12, 12, 255))
        y += lh + line_gap

    return Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")


def build_thumbnail(
    src_img: Path,
    out_img: Path,
    text: str | None = None,
    text_pos: str = "top_left",
    fontsize: int = 104,
    arrow_from: tuple[float, float] | None = None,
    arrow_to: tuple[float, float] | None = None,
    contrast: float = 1.22,
    style: str = "woodcut",
    badge_style: str = "pill",
    zoom: float = 1.0,
    focus_xy: tuple[float, float] = (0.5, 0.5),
    scurve_strength: float = 1.0,
) -> dict:
    raw = Image.open(src_img).convert("L")
    gray = apply_focal_crop_16x9(raw, zoom=zoom, focus_xy=focus_xy, out_size=(1280, 720))

    if style == "woodcut":
        gray = apply_woodcut_scurve(gray, strength=scurve_strength)
    else:
        gray = ImageEnhance.Contrast(gray).enhance(contrast)

    im = Image.merge("RGB", (gray, gray, gray))

    # Only add subtle dark gradient in legacy outline mode (Red Pill stands out directly without muddying sky)
    if text and badge_style == "outline":
        grad = Image.new("RGBA", im.size, (0, 0, 0, 0))
        gdraw = ImageDraw.Draw(grad)
        if text_pos.startswith("top"):
            for y in range(220):
                alpha = int(120 * (1.0 - y / 220.0))
                gdraw.line([(0, y), (1280, y)], fill=(0, 0, 0, alpha))
        elif text_pos.startswith("bottom"):
            for y in range(500, 720):
                alpha = int(130 * ((y - 500) / 220.0))
                gdraw.line([(0, y), (1280, y)], fill=(0, 0, 0, alpha))
        im = Image.alpha_composite(im.convert("RGBA"), grad).convert("RGB")

    if arrow_from and arrow_to:
        im = draw_red_arrow(im, arrow_from, arrow_to)

    if text:
        im = draw_title_text(im, text, pos=text_pos, fontsize=fontsize, badge_style=badge_style)

    qc = measure_small_screen_qc(im)

    out_img.parent.mkdir(parents=True, exist_ok=True)
    im.save(out_img, format="PNG", optimize=True)
    size_kb = round(out_img.stat().st_size / 1024.0, 1)
    return {
        "output": str(out_img),
        "resolution": "1280x720",
        "size_kb": size_kb,
        "style": style,
        "badge_style": badge_style,
        **qc,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Create Mobile High-Contrast WW2 Documentary YouTube thumbnail.")
    parser.add_argument("--src", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--text", default=None, help="Short 2-4 word text (use '|' for line break)")
    parser.add_argument(
        "--text-pos",
        choices=[
            "top_left", "top_right", "top_center",
            "mid_left", "mid_center", "mid_right",
            "bottom_left", "bottom_center", "bottom_right",
        ],
        default="top_left",
    )
    parser.add_argument("--fontsize", type=int, default=96)
    parser.add_argument("--arrow-from", nargs=2, type=float, default=None, help="Normalized x y start (0..1)")
    parser.add_argument("--arrow-to", nargs=2, type=float, default=None, help="Normalized x y tip (0..1)")
    parser.add_argument("--contrast", type=float, default=1.22, help="Used in --style legacy")
    parser.add_argument("--style", choices=["woodcut", "legacy"], default="woodcut")
    parser.add_argument("--badge-style", choices=["pill", "outline"], default="pill")
    parser.add_argument("--zoom", type=float, default=1.0, help="Focal zoom >= 1.0 (e.g. 1.35 for tight close-up)")
    parser.add_argument("--focus-xy", nargs=2, type=float, default=[0.5, 0.5], help="Normalized focal center x y")
    parser.add_argument("--scurve-strength", type=float, default=1.0, help="S-curve strength in woodcut mode")
    args = parser.parse_args()

    res = build_thumbnail(
        src_img=args.src,
        out_img=args.out,
        text=args.text,
        text_pos=args.text_pos,
        fontsize=args.fontsize,
        arrow_from=tuple(args.arrow_from) if args.arrow_from else None,
        arrow_to=tuple(args.arrow_to) if args.arrow_to else None,
        contrast=args.contrast,
        style=args.style,
        badge_style=args.badge_style,
        zoom=args.zoom,
        focus_xy=(args.focus_xy[0], args.focus_xy[1]),
        scurve_strength=args.scurve_strength,
    )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
