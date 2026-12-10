#!/usr/bin/env python3
"""Audio Quality Control for WW2 Documentary narration master files using ffprobe + ffmpeg."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path


def run_cmd(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


def probe_audio(audio_path: Path) -> dict:
    proc = run_cmd(
        [
            "ffprobe",
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(audio_path),
        ]
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {audio_path}: {proc.stderr.strip()}")
    data = json.loads(proc.stdout)
    audio_streams = [s for s in data.get("streams", []) if s.get("codec_type") == "audio"]
    if not audio_streams:
        raise RuntimeError(f"No valid audio stream found in {audio_path}")
    return {"format": data.get("format", {}), "stream": audio_streams[0]}


def decode_integrity_check(audio_path: Path) -> list[str]:
    proc = run_cmd(["ffmpeg", "-v", "error", "-i", str(audio_path), "-f", "null", "-"])
    errs = [line.strip() for line in proc.stderr.splitlines() if line.strip()]
    if proc.returncode != 0 and not errs:
        errs.append(f"ffmpeg decode exited with status {proc.returncode}")
    return errs


def analyze_loudness_and_silence(audio_path: Path, silence_noise_db: float = -45.0, min_silence_sec: float = 2.5) -> dict:
    proc = run_cmd(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            str(audio_path),
            "-af",
            f"volumedetect,silencedetect=noise={silence_noise_db}dB:d={min_silence_sec}",
            "-f",
            "null",
            "-",
        ]
    )
    stderr = proc.stderr
    mean_m = re.search(r"mean_volume:\s*([-\d\.]+)\s*dB", stderr)
    max_m = re.search(r"max_volume:\s*([-\d\.]+)\s*dB", stderr)
    mean_db = float(mean_m.group(1)) if mean_m else None
    max_db = float(max_m.group(1)) if max_m else None

    silences = []
    cur_start = None
    for line in stderr.splitlines():
        m_start = re.search(r"silence_start:\s*([\d\.]+)", line)
        m_end = re.search(r"silence_end:\s*([\d\.]+)\s*\|\s*silence_duration:\s*([\d\.]+)", line)
        if m_start:
            cur_start = float(m_start.group(1))
        elif m_end:
            silences.append(
                {
                    "start_sec": cur_start if cur_start is not None else round(float(m_end.group(1)) - float(m_end.group(2)), 3),
                    "end_sec": float(m_end.group(1)),
                    "duration_sec": float(m_end.group(2)),
                }
            )
            cur_start = None

    return {"mean_volume_db": mean_db, "max_volume_db": max_db, "abnormal_silences": silences}


def audit_audio(audio_path: Path, script_path: Path | None = None, report_out: Path | None = None) -> dict:
    if not audio_path.exists() or audio_path.stat().st_size == 0:
        raise FileNotFoundError(f"Audio file missing or empty: {audio_path}")

    info = probe_audio(audio_path)
    fmt = info["format"]
    stream = info["stream"]
    duration = float(fmt.get("duration") or stream.get("duration") or 0.0)
    decode_errors = decode_integrity_check(audio_path)
    stats = analyze_loudness_and_silence(audio_path)

    errors: list[str] = []
    warnings: list[str] = []

    if decode_errors:
        errors.extend([f"Decode error: {e}" for e in decode_errors[:10]])
    if duration <= 0:
        errors.append("Audio duration is zero or unreadable.")

    max_db = stats["max_volume_db"]
    mean_db = stats["mean_volume_db"]
    if max_db is not None and max_db >= -0.2:
        warnings.append(f"Peak level is {max_db:.2f} dB — risk of clipping; inspect waveform or apply gentle -1 dB ceiling.")
    if mean_db is not None and mean_db < -30.0:
        warnings.append(f"Mean volume is quite low ({mean_db:.2f} dB). Consider gentle normalization without distortion.")

    if stats["abnormal_silences"]:
        warnings.append(f"Detected {len(stats['abnormal_silences'])} silence interval(s) >= 2.5s; verify start/end and internal pauses.")

    implied_wpm = None
    script_words = None
    if script_path and script_path.exists():
        words = re.findall(r"[A-Za-z0-9]+(?:['’\-][A-Za-z0-9]+)*", script_path.read_text(encoding="utf-8"))
        script_words = len(words)
        if duration > 0:
            implied_wpm = round(script_words / (duration / 60.0), 1)
            if implied_wpm < 115 or implied_wpm > 185:
                warnings.append(
                    f"Implied pacing is {implied_wpm} WPM ({script_words} words / {duration/60:.2f} min), "
                    "outside typical 140–155 WPM range — check for missing or repeated paragraphs."
                )

    status = "PASS" if not errors else "FAIL"
    result = {
        "file": str(audio_path),
        "status": status,
        "format_name": fmt.get("format_name"),
        "codec_name": stream.get("codec_name"),
        "sample_rate_hz": int(stream.get("sample_rate") or 0),
        "channels": int(stream.get("channels") or 0),
        "bit_rate_bps": int(fmt.get("bit_rate") or stream.get("bit_rate") or 0),
        "duration_sec": round(duration, 3),
        "duration_hms": f"{int(duration // 3600):02d}:{int((duration % 3600) // 60):02d}:{duration % 60:05.2f}",
        "mean_volume_db": mean_db,
        "max_volume_db": max_db,
        "abnormal_silences": stats["abnormal_silences"],
        "script_word_count": script_words,
        "implied_wpm": implied_wpm,
        "errors": errors,
        "warnings": warnings,
    }

    if report_out:
        md = [
            f"# Audio QC Report — `{audio_path.name}`",
            "",
            f"- **Status:** {status}",
            f"- **Container / Codec:** `{result['format_name']}` / `{result['codec_name']}`",
            f"- **Sample Rate / Channels:** {result['sample_rate_hz']} Hz, {result['channels']} ch",
            f"- **Exact Duration:** `{result['duration_sec']}s` ({result['duration_hms']})",
            f"- **Mean / Peak Volume:** {mean_db} dB / {max_db} dB",
            f"- **Decode Integrity:** {'CLEAN (0 errors)' if not decode_errors else 'ERRORS DETECTED'}",
        ]
        if implied_wpm is not None:
            md.append(f"- **Script Cross-Check:** {script_words:,} words → implied `{implied_wpm} WPM`")
        if errors:
            md.extend(["", "## Errors"] + [f"- {e}" for e in errors])
        if warnings:
            md.extend(["", "## Warnings"] + [f"- {w}" for w in warnings])
        if stats["abnormal_silences"]:
            md.extend(["", "## Silences >= 2.5s"])
            for s in stats["abnormal_silences"]:
                md.append(f"- `{s['start_sec']:.2f}s` → `{s['end_sec']:.2f}s` ({s['duration_sec']:.2f}s)")
        report_out.parent.mkdir(parents=True, exist_ok=True)
        report_out.write_text("\n".join(md) + "\n", encoding="utf-8")

    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Run V3.0 Audio QC on a narration audio file.")
    parser.add_argument("audio_file", type=Path)
    parser.add_argument("--script", type=Path, default=None, help="Optional narration.txt for WPM cross-check")
    parser.add_argument("--report", type=Path, default=None, help="Optional path to write audio_qc.md")
    args = parser.parse_args()

    res = audit_audio(args.audio_file, script_path=args.script, report_out=args.report)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
