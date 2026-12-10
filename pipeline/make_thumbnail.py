#!/usr/bin/env python3
"""Compose high-contrast pure B&W WW2 Documentary thumbnails with optional purposeful red arrow and minimal mobile-legible text."""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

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


def draw_red_arrow(
    im: Image.Image,
    start_xy: tuple[float, float],
    end_xy: tuple[float, float],
    color: tuple[int, int, int] = (218, 28, 28),
    shaft_width: int = 24,
    head_len: int = 64,
    head_width: int = 62,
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
    # Drop shadow
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sh_draw = ImageDraw.Draw(sh)
    sh_poly = [(x + 5, y + 6) for x, y in poly]
    sh_draw.polygon(sh_poly, fill=(0, 0, 0, 200))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=6))
    overlay = Image.alpha_composite(overlay, sh)

    # Crisp red arrow with subtle dark outline for contrast on light B&W paper
    draw = ImageDraw.Draw(overlay)
    draw.polygon(poly, fill=(*color, 255), outline=(18, 18, 18, 255))
    return Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")


def draw_title_text(
    im: Image.Image,
    text: str,
    pos: str = "top_left",
    fontsize: int = 116,
) -> Image.Image:
    w, h = im.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = load_bold_font(fontsize)
    lines = [ln.strip().upper() for ln in text.split("|") if ln.strip()]

    pad_x = int(w * 0.055)
    pad_y = int(h * 0.065)

    # Compute block height
    bboxes = [draw.textbbox((0, 0), ln, font=font, stroke_width=8) for ln in lines]
    line_heights = [b[3] - b[1] for b in bboxes]
    line_widths = [b[2] - b[0] for b in bboxes]
    line_gap = int(fontsize * 0.16)
    total_h = sum(line_heights) + line_gap * max(0, len(lines) - 1)

    if pos.startswith("bottom"):
        y = h - pad_y - total_h
    else:
        y = pad_y

    for idx, (ln, lw, lh) in enumerate(zip(lines, line_widths, line_heights)):
        if pos.endswith("right"):
            x = w - pad_x - lw
        elif pos.endswith("center"):
            x = (w - lw) // 2
        else:
            x = pad_x

        # Shadow
        draw.text((x + 5, y + 6), ln, font=font, fill=(0, 0, 0, 210), stroke_width=8, stroke_fill=(0, 0, 0, 210))
        # Main crisp white (or subtle warm-off-white/red highlight on second line optional — pure white for documentary authority)
        fill_col = (255, 255, 255, 255)
        draw.text((x, y), ln, font=font, fill=fill_col, stroke_width=7, stroke_fill=(12, 12, 12, 255))
        y += lh + line_gap

    return Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")


def build_thumbnail(
    src_img: Path,
    out_img: Path,
    text: str | None = None,
    text_pos: str = "top_left",
    fontsize: int = 112,
    arrow_from: tuple[float, float] | None = None,
    arrow_to: tuple[float, float] | None = None,
    contrast: float = 1.22,
) -> dict:
    # Start from pure high-contrast B&W 1280x720 (standard crisp YouTube thumbnail)
    gray = Image.open(src_img).convert("L").resize((1280, 720), Image.Resampling.LANCZOS)
    gray = ImageEnhance.Contrast(gray).enhance(contrast)
    im = Image.merge("RGB", (gray, gray, gray))

    # Subtle dark gradient behind text region so white mobile text pops effortlessly
    if text:
        grad = Image.new("RGBA", im.size, (0, 0, 0, 0))
        gdraw = ImageDraw.Draw(grad)
        if text_pos.startswith("top"):
            for y in range(260):
                alpha = int(145 * (1.0 - y / 260.0))
                gdraw.line([(0, y), (1280, y)], fill=(0, 0, 0, alpha))
        else:
            for y in range(460, 720):
                alpha = int(155 * ((y - 460) / 260.0))
                gdraw.line([(0, y), (1280, y)], fill=(0, 0, 0, alpha))
        im = Image.alpha_composite(im.convert("RGBA"), grad).convert("RGB")

    if arrow_from and arrow_to:
        im = draw_red_arrow(im, arrow_from, arrow_to)

    if text:
        im = draw_title_text(im, text, pos=text_pos, fontsize=fontsize)

    out_img.parent.mkdir(parents=True, exist_ok=True)
    im.save(out_img, format="PNG", optimize=True)
    size_kb = round(out_img.stat().st_size / 1024.0, 1)
    return {"output": str(out_img), "resolution": "1280x720", "size_kb": size_kb}


def main() -> int:
    parser = argparse.ArgumentParser(description="Create WW2 Documentary pure B&W + Red Arrow YouTube thumbnail.")
    parser.add_argument("--src", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--text", default=None, help="Short 2-4 word text (use '|' for line break)")
    parser.add_argument("--text-pos", choices=["top_left", "top_right", "top_center", "bottom_left", "bottom_center", "bottom_right"], default="top_left")
    parser.add_argument("--fontsize", type=int, default=108)
    parser.add_argument("--arrow-from", nargs=2, type=float, default=None, help="Normalized x y start (0..1)")
    parser.add_argument("--arrow-to", nargs=2, type=float, default=None, help="Normalized x y tip (0..1)")
    parser.add_argument("--contrast", type=float, default=1.22)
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
    )
    print(res)
    return 0


if __name__ == "__main__":
    sys.exit(main())
