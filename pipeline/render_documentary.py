#!/usr/bin/env python3
"""Subpixel-smooth WW2 Documentary Video Renderer (Python + Pillow + NumPy + FFmpeg).

Prevents all historical editing regressions:
  - Floating-point subpixel affine pan/zoom (ZERO integer crop stepping/jitter)
  - Strictly clamped full-bleed viewport (ZERO black borders during camera motion)
  - Smooth cross-dissolves and fade-through-black transitions
  - Explicit PlayResX=1920 / PlayResY=1080 ASS burned-in subtitles (never oversized)
  - Atomic .tmp.mp4 -> final.mp4 write with H.264 yuv420p, 30 FPS, AAC, +faststart
  - Exact video frame count matched to real master audio duration
"""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

WIDTH = 1920
HEIGHT = 1080
FPS = 30

ASS_HEADER_TEMPLATE = """[Script Info]
Title: WW2 Documentary Subtitles
ScriptType: v4.00+
WrapStyle: 2
ScaledBorderAndShadow: yes
PlayResX: 1920
PlayResY: 1080

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{fontname},{fontsize},&H00FFFFFF,&H000000FF,&H00101010,&H80000000,0,0,0,0,100,100,0,0,1,2.2,1.2,2,140,140,62,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def probe_duration(media_path: Path) -> float:
    proc = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(media_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(proc.stdout.strip())


def parse_srt_time(ts: str) -> float:
    h, m, s_ms = ts.strip().split(":")
    s, ms = s_ms.replace(".", ",").split(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0


def format_ass_time(seconds: float) -> str:
    cs_total = max(0, int(round(seconds * 100)))
    hours, rem = divmod(cs_total, 360_000)
    minutes, rem = divmod(rem, 6_000)
    secs, cs = divmod(rem, 100)
    return f"{hours}:{minutes:02d}:{secs:02d}.{cs:02d}"


def srt_to_ass(
    srt_path: Path,
    ass_path: Path,
    fontname: str = "DejaVu Sans",
    fontsize: int = 40,
    time_offset: float = 0.0,
    max_duration: float | None = None,
) -> None:
    raw = srt_path.read_text(encoding="utf-8-sig").strip()
    blocks = re.split(r"\r?\n\r?\n+", raw) if raw else []
    lines = [ASS_HEADER_TEMPLATE.format(fontname=fontname, fontsize=fontsize)]

    for blk in blocks:
        rows = [r.strip() for r in blk.splitlines() if r.strip()]
        if len(rows) < 3:
            continue
        ts_line = rows[1] if "-->" in rows[1] else rows[0]
        if "-->" not in ts_line:
            continue
        text_rows = rows[2:] if ts_line == rows[1] else rows[1:]
        start_s, end_s = [parse_srt_time(part) for part in ts_line.split("-->")]
        start_s -= time_offset
        end_s -= time_offset
        if end_s <= 0:
            continue
        if max_duration is not None and start_s >= max_duration:
            continue
        start_s = max(0.0, start_s)
        if max_duration is not None:
            end_s = min(max_duration, end_s)
        escaped = "\\N".join(t.replace("{", "(").replace("}", ")") for t in text_rows[:2])
        lines.append(f"Dialogue: 0,{format_ass_time(start_s)},{format_ass_time(end_s)},Default,,0,0,0,,{escaped}\n")

    ass_path.write_text("".join(lines), encoding="utf-8")


def prepare_source_image(img_path: Path) -> np.ndarray:
    """Load as pure neutral monochrome grayscale numpy array (zero sepia/yellow tint) cover-scaled to 2304x1296."""
    im = Image.open(img_path).convert("L")
    iw, ih = im.size
    target_ratio = WIDTH / HEIGHT
    src_ratio = iw / ih

    if abs(src_ratio - target_ratio) > 0.01:
        if src_ratio > target_ratio:
            new_w = int(round(ih * target_ratio))
            left = (iw - new_w) // 2
            im = im.crop((left, 0, left + new_w, ih))
        else:
            new_h = int(round(iw / target_ratio))
            top = (ih - new_h) // 2
            im = im.crop((0, top, iw, top + new_h))

    if im.size != (2304, 1296):
        im = im.resize((2304, 1296), Image.Resampling.LANCZOS)
    return np.ascontiguousarray(np.array(im, dtype=np.uint8))


def build_vignette_mask(strength: float = 0.14) -> np.ndarray:
    """Precompute smooth radial archival vignette uint8 mask (255 center -> ~219 corners)."""
    yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
    nx = (xx - WIDTH * 0.5) / (WIDTH * 0.5)
    ny = (yy - HEIGHT * 0.5) / (HEIGHT * 0.5)
    r2 = np.clip(nx * nx + ny * ny, 0.0, 2.0) * 0.5
    mask = 1.0 - strength * (r2 ** 1.35)
    return np.clip(np.round(mask * 255.0), 0, 255).astype(np.uint8)


def ease_in_out_sine(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 0.5 - 0.5 * math.cos(math.pi * t)


def clamp_focus(val: float, zoom: float) -> float:
    half = 0.5 / max(1.0, zoom)
    return max(half, min(1.0 - half, val))


def compute_camera_endpoints(shot: dict) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """Return unclamped (zoom0, cx0, cy0), (zoom1, cx1, cy1) in normalized [0..1] focus coords so motion lasts 100% of shot."""
    motion = shot.get("motion", "zoom_in")
    z0 = shot.get("zoom_start")
    z1 = shot.get("zoom_end")
    fx = float(shot.get("focus_x", 0.5))
    fy = float(shot.get("focus_y", 0.5))

    if motion == "zoom_in":
        zs, ze = float(z0 or 1.00), float(z1 or 1.09)
        return (zs, clamp_focus(0.5, zs), clamp_focus(0.5, zs)), (ze, clamp_focus(fx, ze), clamp_focus(fy, ze))
    if motion == "zoom_out":
        zs, ze = float(z0 or 1.09), float(z1 or 1.00)
        return (zs, clamp_focus(fx, zs), clamp_focus(fy, zs)), (ze, clamp_focus(0.5, ze), clamp_focus(0.5, ze))
    if motion == "pan_right":
        zs = max(1.08, float(z0 or 1.10))
        ze = max(1.08, float(z1 or zs))
        return (zs, 0.5 / zs, clamp_focus(fy, zs)), (ze, 1.0 - 0.5 / ze, clamp_focus(fy, ze))
    if motion == "pan_left":
        zs = max(1.08, float(z0 or 1.10))
        ze = max(1.08, float(z1 or zs))
        return (zs, 1.0 - 0.5 / zs, clamp_focus(fy, zs)), (ze, 0.5 / ze, clamp_focus(fy, ze))
    if motion == "pan_down":
        zs = max(1.08, float(z0 or 1.10))
        ze = max(1.08, float(z1 or zs))
        return (zs, clamp_focus(fx, zs), 0.5 / zs), (ze, clamp_focus(fx, ze), 1.0 - 0.5 / ze)
    if motion == "pan_up":
        zs = max(1.08, float(z0 or 1.10))
        ze = max(1.08, float(z1 or zs))
        return (zs, clamp_focus(fx, zs), 1.0 - 0.5 / zs), (ze, clamp_focus(fx, ze), 0.5 / ze)
    if motion == "ken_burns":
        zs = float(z0 or 1.02)
        ze = float(z1 or 1.10)
        sx = clamp_focus(float(shot.get("start_x", 0.42)), zs)
        sy = clamp_focus(float(shot.get("start_y", 0.48)), zs)
        ex = clamp_focus(float(shot.get("end_x", fx)), ze)
        ey = clamp_focus(float(shot.get("end_y", fy)), ze)
        return (zs, sx, sy), (ze, ex, ey)
    return (1.00, 0.5, 0.5), (1.08, clamp_focus(fx, 1.08), clamp_focus(fy, 1.08))


def sample_frame_subpixel(im: np.ndarray, zoom: float, cx: float, cy: float) -> np.ndarray:
    """Render an exact 1920x1080 single-channel grayscale frame via AVX2 OpenCV affine transform (zero stepping, zero borders)."""
    ih, iw = im.shape
    zoom = max(1.0, zoom)
    crop_w = iw / zoom
    crop_h = ih / zoom

    half_w = crop_w * 0.5
    half_h = crop_h * 0.5
    px = max(half_w, min(iw - half_w, cx * iw))
    py = max(half_h, min(ih - half_h, cy * ih))

    x0 = px - half_w
    y0 = py - half_h
    sx = WIDTH / crop_w
    sy = HEIGHT / crop_h

    mat = np.array([[sx, 0.0, -x0 * sx], [0.0, sy, -y0 * sy]], dtype=np.float32)
    return cv2.warpAffine(
        im,
        mat,
        (WIDTH, HEIGHT),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    )


def render_shot_frame(im: np.ndarray, shot: dict, local_t: float) -> np.ndarray:
    dur = max(0.05, float(shot["end"]) - float(shot["start"]))
    # Blend linear + sine easing (70% linear + 30% sine) so motion stays gently active right up to transitions
    lin = max(0.0, min(1.0, local_t / dur))
    u = 0.70 * lin + 0.30 * ease_in_out_sine(lin)
    (z0, x0, y0), (z1, x1, y1) = shot["_endpoints"]
    z = z0 + (z1 - z0) * u
    cx = x0 + (x1 - x0) * u
    cy = y0 + (y1 - y0) * u
    return sample_frame_subpixel(im, z, cx, cy)


def render_documentary(
    timeline_path: Path,
    audio_path: Path,
    out_path: Path,
    srt_path: Path | None = None,
    assets_root: Path | None = None,
    fontname: str = "DejaVu Sans",
    fontsize: int = 40,
    start_sec: float = 0.0,
    duration_sec: float | None = None,
    grain_strength: int = 0,
    vignette: bool = True,
    crf: int = 21,
    preset: str = "veryfast",
) -> None:
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    shots = timeline.get("shots", [])
    if not shots:
        raise ValueError("timeline.json contains no shots.")

    full_audio_dur = probe_duration(audio_path)
    render_start = max(0.0, start_sec)
    render_dur = min(full_audio_dur - render_start, duration_sec) if duration_sec else (full_audio_dur - render_start)
    if render_dur <= 0:
        raise ValueError("Requested render duration is <= 0.")

    base_dir = assets_root or timeline_path.parent
    image_cache: dict[str, np.ndarray] = {}
    for s in shots:
        raw_img = Path(s["image"])
        resolved = raw_img if raw_img.is_absolute() else (base_dir / raw_img)
        if not resolved.exists():
            alt = timeline_path.parent.parent / raw_img
            if alt.exists():
                resolved = alt
            else:
                raise FileNotFoundError(f"Shot image not found: {s['image']} (tried {resolved} and {alt})")
        s["_resolved_image"] = str(resolved)
        s["_endpoints"] = compute_camera_endpoints(s)
        if str(resolved) not in image_cache:
            image_cache[str(resolved)] = prepare_source_image(resolved)

    shots.sort(key=lambda x: float(x["start"]))
    if float(shots[-1]["end"]) < full_audio_dur:
        shots[-1]["end"] = full_audio_dur

    total_frames = max(1, int(round(render_dur * FPS)))
    vig_mask = build_vignette_mask(0.14) if vignette else None

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_out = out_path.with_suffix(".tmp.mp4")

    with tempfile.TemporaryDirectory(prefix="ww2_render_") as tmpdir:
        vf_parts: list[str] = ["format=yuv420p"]
        if grain_strength > 0:
            vf_parts.append(f"noise=alls={grain_strength}:allf=t+u")

        if srt_path and srt_path.exists():
            ass_file = Path(tmpdir) / "subtitles.ass"
            srt_to_ass(
                srt_path,
                ass_file,
                fontname=fontname,
                fontsize=fontsize,
                time_offset=render_start,
                max_duration=render_dur,
            )
            escaped_ass = str(ass_file).replace("\\", "/").replace(":", "\\:")
            vf_parts.append(f"ass='{escaped_ass}'")

        vf_parts.append("format=yuv420p")
        vf_chain = ",".join(vf_parts)

        ffmpeg_cmd = [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "warning",
            "-thread_queue_size",
            "64",
            "-f",
            "rawvideo",
            "-vcodec",
            "rawvideo",
            "-pix_fmt",
            "gray",
            "-s",
            f"{WIDTH}x{HEIGHT}",
            "-r",
            str(FPS),
            "-i",
            "-",
            "-ss",
            f"{render_start:.3f}",
            "-t",
            f"{render_dur:.3f}",
            "-i",
            str(audio_path),
            "-vf",
            vf_chain,
            "-c:v",
            "libx264",
            "-profile:v",
            "high",
            "-preset",
            preset,
            "-crf",
            str(crf),
            "-pix_fmt",
            "yuv420p",
            "-r",
            str(FPS),
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            "-movflags",
            "+faststart",
            "-shortest",
            str(tmp_out),
        ]

        proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)
        assert proc.stdin is not None

        shot_idx = 0
        n_shots = len(shots)

        try:
            for f_idx in range(total_frames):
                t = render_start + (f_idx / FPS)

                while shot_idx + 1 < n_shots and t >= float(shots[shot_idx]["end"]):
                    shot_idx += 1

                cur = shots[shot_idx]
                im_cur = image_cache[cur["_resolved_image"]]
                frame = render_shot_frame(im_cur, cur, t - float(cur["start"]))

                trans_dur = float(cur.get("transition_duration", 0.75))
                trans_type = cur.get("transition_out", "dissolve")
                if shot_idx + 1 < n_shots and trans_dur > 0 and trans_type != "cut":
                    time_left = float(cur["end"]) - t
                    if 0.0 <= time_left < trans_dur:
                        alpha = 1.0 - (time_left / trans_dur)
                        nxt = shots[shot_idx + 1]
                        im_nxt = image_cache[nxt["_resolved_image"]]
                        if trans_type == "fade_black":
                            if alpha < 0.5:
                                frame = cv2.convertScaleAbs(frame, alpha=max(0.0, 1.0 - alpha * 2.0))
                            else:
                                nxt_frame = render_shot_frame(im_nxt, nxt, 0.0)
                                frame = cv2.convertScaleAbs(nxt_frame, alpha=max(0.0, (alpha - 0.5) * 2.0))
                        else:
                            nxt_frame = render_shot_frame(im_nxt, nxt, max(0.0, t - float(nxt["start"])))
                            frame = cv2.addWeighted(frame, 1.0 - alpha, nxt_frame, alpha, 0.0)

                if vig_mask is not None:
                    frame = cv2.multiply(frame, vig_mask, scale=1.0 / 255.0)

                if t < 0.5:
                    frame = cv2.convertScaleAbs(frame, alpha=max(0.0, t / 0.5))
                elif (full_audio_dur - t) < 0.75 and duration_sec is None:
                    frame = cv2.convertScaleAbs(frame, alpha=max(0.0, (full_audio_dur - t) / 0.75))

                proc.stdin.write(frame.tobytes())

                if f_idx > 0 and f_idx % (FPS * 60) == 0:
                    pct = (f_idx / total_frames) * 100.0
                    print(f"[RENDER] {f_idx}/{total_frames} frames ({pct:.1f}%)", file=sys.stderr, flush=True)
        finally:
            proc.stdin.close()

        rc = proc.wait()
        if rc != 0:
            if tmp_out.exists():
                tmp_out.unlink()
            raise RuntimeError(f"FFmpeg exited with code {rc}")

    # Verify temporary MP4 before atomic rename (Lesson #7)
    out_dur = probe_duration(tmp_out)
    if out_dur <= 0:
        raise RuntimeError("Rendered output has invalid duration.")
    tmp_out.replace(out_path)
    print(f"[OK] Rendered {out_path} ({out_dur:.2f}s, {WIDTH}x{HEIGHT} @ {FPS}fps)")


def main() -> int:
    parser = argparse.ArgumentParser(description="Render WW2 Documentary MP4 with smooth subpixel motion & burned-in subtitles.")
    parser.add_argument("--timeline", type=Path, required=True)
    parser.add_argument("--audio", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--srt", type=Path, default=None)
    parser.add_argument("--assets-root", type=Path, default=None)
    parser.add_argument("--font", default="DejaVu Sans")
    parser.add_argument("--fontsize", type=int, default=40)
    parser.add_argument("--start-sec", type=float, default=0.0)
    parser.add_argument("--duration-sec", type=float, default=None)
    parser.add_argument("--grain", type=int, default=0)
    parser.add_argument("--no-vignette", action="store_true")
    parser.add_argument("--crf", type=int, default=21)
    parser.add_argument("--preset", default="veryfast")
    args = parser.parse_args()

    render_documentary(
        timeline_path=args.timeline,
        audio_path=args.audio,
        out_path=args.out,
        srt_path=args.srt,
        assets_root=args.assets_root,
        fontname=args.font,
        fontsize=args.fontsize,
        start_sec=args.start_sec,
        duration_sec=args.duration_sec,
        grain_strength=args.grain,
        vignette=not args.no_vignette,
        crf=args.crf,
        preset=args.preset,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

