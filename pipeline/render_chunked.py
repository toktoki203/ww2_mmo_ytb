#!/usr/bin/env python3
"""Resumable chunked 1080p/30fps WW2 Documentary Renderer.

Renders exact frame-aligned video-only segments into 06_video/segments/ so long
20-45 minute documentaries never time out and are 100% resumable, then losslessly
concatenates video (-c:v copy) with the unbroken master narration MP3 in a single
pass (-c:a aac -b:a 192k -ar 48000 -movflags +faststart) for zero audio seams.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_documentary as rd


def render_video_segment(
    shots: list[dict],
    image_cache: dict,
    srt_path: Path | None,
    full_audio_dur: float,
    start_frame: int,
    end_frame: int,
    out_seg: Path,
    vig_mask,
    fontname: str,
    fontsize: int,
    crf: int,
    preset: str,
) -> None:
    render_start = start_frame / rd.FPS
    n_frames = end_frame - start_frame
    render_dur = n_frames / rd.FPS

    out_seg.parent.mkdir(parents=True, exist_ok=True)
    tmp_seg = out_seg.with_suffix(".tmp.mp4")

    with tempfile.TemporaryDirectory(prefix="ww2_seg_") as tmpdir:
        vf_parts: list[str] = ["format=yuv420p"]
        if srt_path and srt_path.exists():
            ass_file = Path(tmpdir) / "subtitles.ass"
            rd.srt_to_ass(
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
            f"{rd.WIDTH}x{rd.HEIGHT}",
            "-r",
            str(rd.FPS),
            "-i",
            "-",
            "-vf",
            ",".join(vf_parts),
            "-an",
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
            str(rd.FPS),
            "-g",
            str(rd.FPS * 2),
            str(tmp_seg),
        ]

        proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)
        assert proc.stdin is not None

        shot_idx = 0
        n_shots = len(shots)
        try:
            for offset in range(n_frames):
                f_idx = start_frame + offset
                t = f_idx / rd.FPS

                while shot_idx + 1 < n_shots and t >= float(shots[shot_idx]["end"]):
                    shot_idx += 1

                cur = shots[shot_idx]
                im_cur = image_cache[cur["_resolved_image"]]
                frame = rd.render_shot_frame(im_cur, cur, t - float(cur["start"]))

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
                                nxt_frame = rd.render_shot_frame(im_nxt, nxt, 0.0)
                                frame = cv2.convertScaleAbs(nxt_frame, alpha=max(0.0, (alpha - 0.5) * 2.0))
                        else:
                            nxt_frame = rd.render_shot_frame(im_nxt, nxt, max(0.0, t - float(nxt["start"])))
                            frame = cv2.addWeighted(frame, 1.0 - alpha, nxt_frame, alpha, 0.0)

                if vig_mask is not None:
                    frame = cv2.multiply(frame, vig_mask, scale=1.0 / 255.0)

                if t < 0.5:
                    frame = cv2.convertScaleAbs(frame, alpha=max(0.0, t / 0.5))
                elif (full_audio_dur - t) < 0.75:
                    frame = cv2.convertScaleAbs(frame, alpha=max(0.0, (full_audio_dur - t) / 0.75))

                proc.stdin.write(frame.tobytes())
        finally:
            proc.stdin.close()

        rc = proc.wait()
        if rc != 0:
            if tmp_seg.exists():
                tmp_seg.unlink()
            raise RuntimeError(f"FFmpeg segment failed with code {rc}")

    seg_dur = rd.probe_duration(tmp_seg)
    if abs(seg_dur - render_dur) > 0.5:
        tmp_seg.unlink()
        raise RuntimeError(f"Segment duration mismatch: got {seg_dur:.2f}s expected {render_dur:.2f}s")
    tmp_seg.replace(out_seg)


def main() -> int:
    parser = argparse.ArgumentParser(description="Resumable chunked WW2 Documentary renderer.")
    parser.add_argument("--episode-dir", type=Path, required=True)
    parser.add_argument("--chunk-sec", type=int, default=240, help="Seconds per video segment (default 240s)")
    parser.add_argument("--max-chunks", type=int, default=0, help="Max missing chunks to render in this run (0 = all)")
    parser.add_argument("--preset", default="superfast")
    parser.add_argument("--crf", type=int, default=25)
    parser.add_argument("--font", default="DejaVu Sans")
    parser.add_argument("--fontsize", type=int, default=40)
    parser.add_argument("--keep-segments", action="store_true")
    args = parser.parse_args()

    ep = args.episode_dir.resolve()
    timeline_path = ep / "05_timeline" / "timeline.json"
    audio_path = ep / "03_audio" / "narration_master.mp3"
    srt_path = ep / "05_timeline" / "subtitles.srt"
    out_path = ep / "06_video" / "final.mp4"
    seg_dir = ep / "06_video" / "segments"

    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    shots = timeline.get("shots", [])
    if not shots:
        raise ValueError("timeline.json has no shots")

    full_audio_dur = rd.probe_duration(audio_path)
    total_frames = max(1, int(round(full_audio_dur * rd.FPS)))
    chunk_frames = args.chunk_sec * rd.FPS
    n_chunks = math.ceil(total_frames / chunk_frames)

    shots.sort(key=lambda x: float(x["start"]))
    if float(shots[-1]["end"]) < full_audio_dur:
        shots[-1]["end"] = full_audio_dur

    # Check which chunks still need rendering before loading heavy images
    missing: list[tuple[int, int, int, Path]] = []
    all_segs: list[Path] = []
    for idx in range(n_chunks):
        f0 = idx * chunk_frames
        f1 = min(total_frames, (idx + 1) * chunk_frames)
        expected_dur = (f1 - f0) / rd.FPS
        seg_path = seg_dir / f"seg_{idx:03d}.mp4"
        all_segs.append(seg_path)
        valid = False
        if seg_path.exists() and seg_path.stat().st_size > 1024:
            try:
                if abs(rd.probe_duration(seg_path) - expected_dur) <= 0.5:
                    valid = True
            except Exception:
                valid = False
        if not valid:
            missing.append((idx, f0, f1, seg_path))

    to_run = missing[: args.max_chunks] if args.max_chunks > 0 else missing
    print(f"[PLAN] {ep.name}: {n_chunks} chunks ({full_audio_dur:.2f}s), cached={n_chunks - len(missing)}, running={len(to_run)}/{len(missing)} missing", flush=True)

    if to_run:
        image_cache: dict = {}
        for s in shots:
            raw_img = Path(s["image"])
            resolved = raw_img if raw_img.is_absolute() else (ep / raw_img)
            if not resolved.exists():
                raise FileNotFoundError(f"Missing visual: {resolved}")
            s["_resolved_image"] = str(resolved)
            s["_endpoints"] = rd.compute_camera_endpoints(s)
            if str(resolved) not in image_cache:
                image_cache[str(resolved)] = rd.prepare_source_image(resolved)
        vig_mask = rd.build_vignette_mask(0.14)

        for idx, f0, f1, seg_path in to_run:
            print(f"[SEG] Rendering seg_{idx:03d} ({f0/rd.FPS:.1f}s -> {f1/rd.FPS:.1f}s)...", flush=True)
            render_video_segment(
                shots=shots,
                image_cache=image_cache,
                srt_path=srt_path if srt_path.exists() else None,
                full_audio_dur=full_audio_dur,
                start_frame=f0,
                end_frame=f1,
                out_seg=seg_path,
                vig_mask=vig_mask,
                fontname=args.font,
                fontsize=args.fontsize,
                crf=args.crf,
                preset=args.preset,
            )
            print(f"[SEG OK] seg_{idx:03d} ({seg_path.stat().st_size / (1024*1024):.1f} MB)", flush=True)

    remaining = len(missing) - len(to_run)
    if remaining > 0:
        print(f"[PENDING] {remaining} chunk(s) remaining for {ep.name}. Re-run to continue.", flush=True)
        return 0

    # All chunks ready — lossless video concat + unbroken master audio mux
    concat_list = seg_dir / "concat.txt"
    concat_list.write_text("".join(f"file '{p.resolve()}'\n" for p in all_segs), encoding="utf-8")
    tmp_out = out_path.with_suffix(".tmp.mp4")

    mux_cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "warning",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat_list),
        "-i",
        str(audio_path),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "copy",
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
    subprocess.run(mux_cmd, check=True)
    out_dur = rd.probe_duration(tmp_out)
    if abs(out_dur - full_audio_dur) > 1.0:
        tmp_out.unlink()
        raise RuntimeError(f"Final muxed duration mismatch: {out_dur:.2f}s vs {full_audio_dur:.2f}s")
    tmp_out.replace(out_path)
    size_mb = out_path.stat().st_size / (1024 * 1024)
    print(f"[FINAL OK] {out_path} ({out_dur:.2f}s, {size_mb:.1f} MB)", flush=True)

    if not args.keep_segments:
        shutil.rmtree(seg_dir, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
