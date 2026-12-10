#!/usr/bin/env python3
"""Automated Technical & Motion Quality Control for WW2 Documentary MP4 outputs."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def run_cmd(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


def check_faststart(mp4_path: Path) -> bool:
    """Verify moov atom precedes mdat atom in MP4 top-level boxes."""
    with mp4_path.open("rb") as f:
        moov_pos = None
        mdat_pos = None
        pos = 0
        size_total = mp4_path.stat().st_size
        while pos + 8 <= size_total:
            f.seek(pos)
            header = f.read(8)
            if len(header) < 8:
                break
            box_size = int.from_bytes(header[:4], "big")
            box_type = header[4:8].decode("latin1", errors="ignore")
            if box_type == "moov":
                moov_pos = pos
            elif box_type == "mdat":
                mdat_pos = pos
            if box_size == 1:
                ext = f.read(8)
                box_size = int.from_bytes(ext, "big")
            elif box_size == 0:
                break
            if box_size < 8:
                break
            pos += box_size
        return moov_pos is not None and mdat_pos is not None and moov_pos < mdat_pos


def extract_frame(mp4_path: Path, ts: float, out_png: Path) -> bool:
    out_png.parent.mkdir(parents=True, exist_ok=True)
    proc = run_cmd(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            f"{max(0.0, ts):.3f}",
            "-i",
            str(mp4_path),
            "-frames:v",
            "1",
            str(out_png),
        ]
    )
    return proc.returncode == 0 and out_png.exists()


def inspect_frame_borders_and_luma(png_path: Path) -> dict:
    arr = np.asarray(Image.open(png_path).convert("RGB"), dtype=np.float32)
    luma = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    mean_luma = float(luma.mean())
    edge_means = {
        "top": float(luma[:6, :].mean()),
        "bottom": float(luma[-6:, :].mean()),
        "left": float(luma[:, :6].mean()),
        "right": float(luma[:, -6:].mean()),
    }
    black_border_risk = any(v < 2.0 for v in edge_means.values()) and mean_luma > 15.0
    return {
        "mean_luma": round(mean_luma, 2),
        "edge_means": {k: round(v, 2) for k, v in edge_means.items()},
        "is_near_black_frame": mean_luma < 4.0,
        "black_border_risk": black_border_risk,
    }


def measure_motion_activity(mp4_path: Path, ts: float, span_sec: float = 2.0) -> dict:
    """Extract consecutive frames over span_sec and measure smooth motion (detects frozen frames)."""
    proc = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            f"{max(0.0, ts):.3f}",
            "-t",
            f"{span_sec:.2f}",
            "-i",
            str(mp4_path),
            "-vf",
            "scale=480:270,fps=10",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "gray",
            "-",
        ],
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout:
        return {"ok": False, "error": "Failed to decode motion sample"}
    frame_bytes = 480 * 270
    n_frames = len(proc.stdout) // frame_bytes
    if n_frames < 3:
        return {"ok": False, "error": f"Too few frames ({n_frames})"}
    frames = np.frombuffer(proc.stdout[: n_frames * frame_bytes], dtype=np.uint8).reshape((n_frames, 270, 480))
    diffs = [float(np.abs(frames[i + 1].astype(np.float32) - frames[i].astype(np.float32)).mean()) for i in range(n_frames - 1)]
    return {
        "ok": True,
        "sampled_frames": n_frames,
        "mean_frame_diff": round(float(np.mean(diffs)), 3),
        "max_frame_diff": round(float(np.max(diffs)), 3),
        "zero_diff_pairs": sum(1 for d in diffs if d < 0.05),
    }


def audit_video(mp4_path: Path, qc_dir: Path, expected_audio_dur: float | None = None) -> dict:
    proc = run_cmd(
        [
            "ffprobe",
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(mp4_path),
        ]
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {proc.stderr.strip()}")
    info = json.loads(proc.stdout)
    v_streams = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
    a_streams = [s for s in info.get("streams", []) if s.get("codec_type") == "audio"]
    if not v_streams or not a_streams:
        raise RuntimeError("MP4 must contain both a video stream and an audio stream.")

    vs, as_ = v_streams[0], a_streams[0]
    fmt = info.get("format", {})

    width = int(vs.get("width", 0))
    height = int(vs.get("height", 0))
    pix_fmt = vs.get("pix_fmt")
    v_codec = vs.get("codec_name")
    a_codec = as_.get("codec_name")
    fps_parts = str(vs.get("r_frame_rate", "0/1")).split("/")
    fps = float(fps_parts[0]) / float(fps_parts[1]) if len(fps_parts) == 2 and float(fps_parts[1]) != 0 else 0.0

    v_dur = float(vs.get("duration") or fmt.get("duration") or 0.0)
    a_dur = float(as_.get("duration") or fmt.get("duration") or 0.0)
    fmt_dur = float(fmt.get("duration") or 0.0)
    faststart = check_faststart(mp4_path)

    errors: list[str] = []
    warnings: list[str] = []

    if (width, height) != (1920, 1080):
        errors.append(f"Resolution is {width}x{height}, expected 1920x1080.")
    if abs(fps - 30.0) > 0.1:
        errors.append(f"Frame rate is {fps:.3f} FPS, expected 30 FPS.")
    if v_codec != "h264":
        errors.append(f"Video codec is {v_codec}, expected h264.")
    if pix_fmt != "yuv420p":
        errors.append(f"Pixel format is {pix_fmt}, expected yuv420p.")
    if a_codec != "aac":
        errors.append(f"Audio codec is {a_codec}, expected aac.")
    if not faststart:
        errors.append("MP4 missing +faststart (moov atom does not precede mdat).")
    if abs(v_dur - a_dur) > 0.15:
        errors.append(f"Video/audio duration mismatch: video={v_dur:.3f}s vs audio={a_dur:.3f}s.")
    if expected_audio_dur is not None and abs(fmt_dur - expected_audio_dur) > 0.2:
        errors.append(f"Output duration {fmt_dur:.3f}s differs from master audio {expected_audio_dur:.3f}s.")

    # Extract key frames (start, 25%, mid, 75%, near-end) for visual inspection
    sample_points = [
        ("01_start", min(1.5, fmt_dur * 0.15)),
        ("02_quarter", fmt_dur * 0.25),
        ("03_mid", fmt_dur * 0.50),
        ("04_three_quarter", fmt_dur * 0.75),
        ("05_end", max(0.0, fmt_dur - 1.5)),
    ]
    frames_dir = qc_dir / "qc_frames"
    frame_checks = {}
    for label, ts in sample_points:
        png = frames_dir / f"{label}.png"
        if extract_frame(mp4_path, ts, png):
            stats = inspect_frame_borders_and_luma(png)
            frame_checks[label] = {"timestamp_sec": round(ts, 2), "path": str(png), **stats}
            if stats["is_near_black_frame"]:
                warnings.append(f"Sample frame '{label}' at {ts:.2f}s is near-black (mean luma={stats['mean_luma']}).")
            if stats["black_border_risk"]:
                warnings.append(f"Sample frame '{label}' at {ts:.2f}s shows possible black edge border.")

    # Quantitative motion check at start, mid, and near-end
    motion_checks = {}
    for label, ts in [("start", min(1.0, fmt_dur * 0.1)), ("mid", max(0.0, fmt_dur * 0.5 - 1.0)), ("end", max(0.0, fmt_dur - 3.0))]:
        m = measure_motion_activity(mp4_path, ts, span_sec=min(2.0, max(0.5, fmt_dur - ts)))
        motion_checks[label] = m
        if m.get("ok") and m["mean_frame_diff"] < 0.08:
            warnings.append(f"Low motion detected at '{label}' ({ts:.2f}s): mean_frame_diff={m['mean_frame_diff']}.")

    status = "PASS_TECHNICAL_PENDING_VISUAL_REVIEW" if not errors else "FAIL"
    report = {
        "file": str(mp4_path),
        "status": status,
        "file_size_mb": round(mp4_path.stat().st_size / (1024 * 1024), 2),
        "resolution": f"{width}x{height}",
        "fps": round(fps, 3),
        "video_codec": v_codec,
        "pix_fmt": pix_fmt,
        "audio_codec": a_codec,
        "faststart": faststart,
        "duration_sec": round(fmt_dur, 3),
        "video_duration_sec": round(v_dur, 3),
        "audio_duration_sec": round(a_dur, 3),
        "frame_checks": frame_checks,
        "motion_checks": motion_checks,
        "errors": errors,
        "warnings": warnings,
    }

    qc_dir.mkdir(parents=True, exist_ok=True)
    md = [
        f"# Video Quality Control Report — `{mp4_path.name}`",
        "",
        f"- **Automated Status:** `{status}`",
        f"- **Resolution / FPS:** `{report['resolution']}` @ `{report['fps']} FPS`",
        f"- **Codecs / Pixel Format:** `{v_codec}` (`{pix_fmt}`) + `{a_codec}`",
        f"- **Faststart (`moov` before `mdat`):** `{'PASS' if faststart else 'FAIL'}`",
        f"- **Duration:** `{report['duration_sec']}s` (video `{report['video_duration_sec']}s`, audio `{report['audio_duration_sec']}s`)",
        f"- **File Size:** `{report['file_size_mb']} MB`",
        "",
        "## Extracted 1080p Frames for Visual Inspection",
    ]
    for label, fc in frame_checks.items():
        md.append(
            f"- `{label}` ({fc['timestamp_sec']}s): `{fc['path']}` — mean_luma={fc['mean_luma']}, "
            f"black_border_risk={fc['black_border_risk']}"
        )
    md.append("")
    md.append("## Quantitative Motion Samples")
    for label, mc in motion_checks.items():
        md.append(f"- `{label}`: `{json.dumps(mc)}`")
    if errors:
        md.extend(["", "## Technical Errors"] + [f"- {e}" for e in errors])
    if warnings:
        md.extend(["", "## Warnings"] + [f"- {w}" for w in warnings])
    md.extend(
        [
            "",
            "## Manual Visual & Listening Verification Checklist (Check Before Final PASS)",
            "- [ ] Inspected extracted 1080p frames: burned-in English subtitles visible, readable, max 2 lines, safe margins",
            "- [ ] Inspected actual motion clips (start, transition, mid, end): smooth pan/zoom with zero jitter or black edges",
            "- [ ] Verified semantic match between visuals and narration across transitions",
            "- [ ] Verified subtitle timing against actual spoken audio at multiple points",
        ]
    )

    (qc_dir / "qc_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Run V3.0 Video Technical & Motion QC on an MP4.")
    parser.add_argument("mp4_file", type=Path)
    parser.add_argument("--qc-dir", type=Path, required=True, help="Directory for qc_report.md and qc_frames/")
    parser.add_argument("--expected-audio-dur", type=float, default=None)
    args = parser.parse_args()

    res = audit_video(args.mp4_file, args.qc_dir, expected_audio_dur=args.expected_audio_dur)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if not res["errors"] else 1


if __name__ == "__main__":
    sys.exit(main())
