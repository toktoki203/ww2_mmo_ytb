#!/usr/bin/env python3
"""Generate a high-retention 9:16 vertical YouTube Short (35-45s) from any WW2 episode's opening hook.

Designed to restart @know_about_history's mobile Shorts discovery funnel (historically 787 avg views/Short)
and drive viewers directly to the full 15-18 min episode via YouTube Studio's `Related Video` link.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]


def load_font(size: int) -> ImageFont.FreeTypeFont:
    for p in FONT_CANDIDATES:
        if Path(p).exists():
            return ImageFont.truetype(p, size=size)
    return ImageFont.load_default()


def parse_srt(srt_path: Path) -> list[tuple[float, float, str]]:
    text = srt_path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").strip()
    cues: list[tuple[float, float, str]] = []
    ts_re = re.compile(r"^(\d+):(\d{2}):(\d{2})[,.](\d{3})\s+-->\s+(\d+):(\d{2}):(\d{2})[,.](\d{3})$")
    for block in re.split(r"\n\s*\n", text):
        lines = block.splitlines()
        if len(lines) < 3:
            continue
        m = ts_re.match(lines[1].strip())
        if not m:
            continue
        vals = [int(x) for x in m.groups()]
        t0 = vals[0] * 3600 + vals[1] * 60 + vals[2] + vals[3] / 1000.0
        t1 = vals[4] * 3600 + vals[5] * 60 + vals[6] + vals[7] / 1000.0
        body = " ".join(" ".join(lines[2:]).split())
        cues.append((t0, t1, body))
    return cues


def wrap_lines(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        bw = draw.textbbox((0, 0), cand, font=font, stroke_width=5)[2]
        if bw <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines[:3]


def render_short_hook(
    episode_dir: Path,
    out_path: Path,
    hook_banner: str,
    duration_sec: float = 38.0,
    cut_sec: float = 4.8,
    fps: int = 30,
) -> dict:
    audio_path = episode_dir / "03_audio/narration_master.mp3"
    srt_path = episode_dir / "05_timeline/subtitles.srt"
    vis_dir = episode_dir / "04_visuals"
    scenes = sorted(vis_dir.glob("scene_*.png"))
    if not audio_path.exists() or not srt_path.exists() or not scenes:
        raise FileNotFoundError("Missing narration_master.mp3, subtitles.srt, or scene_*.png in episode_dir")

    cues = parse_srt(srt_path)
    # Snap end cleanly to the nearest cue boundary <= duration_sec + 3.0s
    end_sec = duration_sec
    for _, t1, _ in cues:
        if duration_sec - 4.0 <= t1 <= duration_sec + 3.5:
            end_sec = t1 + 0.25
            break

    # Preload high-contrast grayscale scenes resized for vertical 1080x1920 cover pan
    W, H = 1080, 1920
    loaded_scenes: list[np.ndarray] = []
    for sp in scenes[:8]:
        im = Image.open(sp).convert("L")
        arr = np.asarray(im, dtype=np.float32)
        p_lo, p_hi = np.percentile(arr, 4.0), np.percentile(arr, 96.0)
        if p_hi - p_lo > 10:
            arr = np.clip((arr - p_lo) / (p_hi - p_lo) * 255.0, 0, 255)
        x = arr / 255.0
        s = 1.0 / (1.0 + np.exp(-4.6 * (x - 0.5)))
        arr = np.clip((0.75 * (s - s.min()) / max(1e-5, s.max() - s.min()) + 0.25 * x) * 255.0, 0, 255).astype(np.uint8)
        # Scale to cover 1080x1920 with 12% pan/zoom headroom
        src_h, src_w = arr.shape
        scale = max(W * 1.15 / src_w, H * 1.15 / src_h)
        resized = cv2.resize(arr, (int(src_w * scale), int(src_h * scale)), interpolation=cv2.INTER_AREA)
        loaded_scenes.append(resized)

    # Pre-render static top red hook banner + bottom CTA bar as RGBA overlay
    chrome = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cdraw = ImageDraw.Draw(chrome)
    # Top & bottom subtle gradient for crisp mobile readability
    for y in range(360):
        a = int(175 * (1.0 - y / 360.0))
        cdraw.line([(0, y), (W, y)], fill=(0, 0, 0, a))
    for y in range(H - 520, H):
        a = int(195 * ((y - (H - 520)) / 520.0))
        cdraw.line([(0, y), (W, y)], fill=(0, 0, 0, a))

    banner_font = load_font(56)
    b_text = hook_banner.strip().upper()
    bb = cdraw.textbbox((0, 0), b_text, font=banner_font)
    bw, bh = bb[2] - bb[0], bb[3] - bb[1]
    px, py = 36, 18
    bx = (W - (bw + 2 * px)) // 2
    by = 155
    cdraw.rounded_rectangle([bx, by, bx + bw + 2 * px, by + bh + 2 * py], radius=18, fill=(204, 24, 24, 255), outline=(15, 15, 15, 255), width=4)
    cdraw.text((bx + px - bb[0], by + py - bb[1]), b_text, font=banner_font, fill=(255, 255, 255, 255))

    cta_font = load_font(34)
    cta = "FULL 18-MIN DOCUMENTARY LINKED BELOW"
    cb = cdraw.textbbox((0, 0), cta, font=cta_font)
    cdraw.text(((W - (cb[2] - cb[0])) // 2, H - 245), cta, font=cta_font, fill=(235, 235, 235, 235), stroke_width=4, stroke_fill=(0, 0, 0, 235))

    chrome_rgb = np.asarray(chrome.convert("RGB"), dtype=np.float32)
    chrome_a = (np.asarray(chrome.split()[3], dtype=np.float32) / 255.0)[:, :, None]

    sub_font = load_font(54)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_video = out_path.with_suffix(".silent.mp4")

    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
        "-i", str(audio_path),
        "-t", f"{end_sec:.3f}",
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "superfast", "-crf", "23", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-movflags", "+faststart",
        str(out_path),
    ]
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    assert proc.stdin is not None

    total_frames = int(round(end_sec * fps))
    cue_idx = 0
    cached_cue_text = ""
    cached_sub_rgb = None
    cached_sub_a = None

    for f in range(total_frames):
        t = f / fps
        seg_idx = int(t // cut_sec)
        seg_prog = (t % cut_sec) / cut_sec
        sc = loaded_scenes[seg_idx % len(loaded_scenes)]
        sh, sw = sc.shape

        # Dynamic horizontal pan alternating direction each fast cut
        max_dx = max(0, sw - W)
        max_dy = max(0, sh - H)
        if seg_idx % 2 == 0:
            x0 = int(max_dx * (0.25 + 0.50 * seg_prog))
        else:
            x0 = int(max_dx * (0.75 - 0.50 * seg_prog))
        y0 = max_dy // 2
        crop = sc[y0 : y0 + H, x0 : x0 + W]
        frame = np.stack([crop, crop, crop], axis=-1).astype(np.float32)

        # Blend static chrome
        frame = frame * (1.0 - chrome_a) + chrome_rgb * chrome_a

        # Active subtitle cue
        while cue_idx < len(cues) and cues[cue_idx][1] < t:
            cue_idx += 1
        active_text = ""
        if cue_idx < len(cues) and cues[cue_idx][0] <= t <= cues[cue_idx][1]:
            active_text = cues[cue_idx][2]

        if active_text != cached_cue_text:
            cached_cue_text = active_text
            if active_text:
                sub_im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                sdraw = ImageDraw.Draw(sub_im)
                lines = wrap_lines(sdraw, active_text.upper(), sub_font, W - 120)
                line_h = 68
                sy = H - 480 - (len(lines) - 1) * (line_h // 2)
                for ln in lines:
                    lb = sdraw.textbbox((0, 0), ln, font=sub_font, stroke_width=6)
                    lx = (W - (lb[2] - lb[0])) // 2
                    sdraw.text((lx, sy), ln, font=sub_font, fill=(255, 255, 255, 255), stroke_width=6, stroke_fill=(0, 0, 0, 255))
                    sy += line_h
                cached_sub_rgb = np.asarray(sub_im.convert("RGB"), dtype=np.float32)
                cached_sub_a = (np.asarray(sub_im.split()[3], dtype=np.float32) / 255.0)[:, :, None]
            else:
                cached_sub_rgb = None
                cached_sub_a = None

        if cached_sub_rgb is not None and cached_sub_a is not None:
            frame = frame * (1.0 - cached_sub_a) + cached_sub_rgb * cached_sub_a

        bgr = np.clip(frame, 0, 255).astype(np.uint8)[:, :, ::-1]
        proc.stdin.write(bgr.tobytes())

    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg failed with exit code {rc}")
    if tmp_video.exists():
        tmp_video.unlink()

    return {
        "output": str(out_path),
        "duration_sec": round(end_sec, 2),
        "resolution": f"{W}x{H}",
        "size_mb": round(out_path.stat().st_size / (1024 * 1024), 2),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate 9:16 vertical YouTube Short hook from WW2 episode.")
    parser.add_argument("--episode-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--banner", required=True, help="Short 2-4 word crimson hook banner (e.g. '3 VS YAMATO')")
    parser.add_argument("--duration", type=float, default=38.0)
    args = parser.parse_args()
    res = render_short_hook(args.episode_dir, args.out, args.banner, duration_sec=args.duration)
    print(res)
    return 0


if __name__ == "__main__":
    sys.exit(main())
