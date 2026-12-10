#!/usr/bin/env python3
"""Generate documentary master audio & exact word-synced SRT using Microsoft Edge TTS (en-US-BrianNeural).

Batches paragraphs cleanly (~2,200 chars/request) with per-request timeout & polite pacing
so long 20,000–45,000 character scripts synthesize reliably without WebSocket throttling.

Produces:
  - 03_audio/narration_master.mp3 (48 kHz, 192 kbps MP3, verified via audio_qc.py)
  - 05_timeline/subtitles.srt (exact millisecond WordBoundary sync, max 2 lines per cue)
  - 05_timeline/word_timestamps.json (per-word & per-chunk exact timestamps for semantic storyboarding & chapters)
"""

from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import edge_tts

DEFAULT_VOICE = "en-US-BrianNeural"
DEFAULT_RATE = "-4%"  # Calm, measured documentary narration (~145-155 WPM)
CHUNK_PAUSE_SEC = 0.55
MAX_CHUNK_CHARS = 2200


def probe_duration(path: Path) -> float:
    proc = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(proc.stdout.strip())


def format_srt_ts(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hours, rem = divmod(ms_total, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def wrap_two_lines(words: list[str], max_line_chars: int = 42) -> str:
    full = " ".join(words)
    if len(full) <= max_line_chars:
        return full
    best_split = None
    best_penalty = 10**9
    for idx in range(1, len(words)):
        l1 = " ".join(words[:idx])
        l2 = " ".join(words[idx:])
        overflow = max(0, len(l1) - max_line_chars) + max(0, len(l2) - max_line_chars)
        balance = abs(len(l1) - len(l2))
        penalty = overflow * 100 + balance
        if penalty < best_penalty:
            best_penalty = penalty
            best_split = (l1, l2)
    return f"{best_split[0]}\n{best_split[1]}" if best_split else full


def build_cues_from_words(
    timed_words: list[dict],
    max_chars_per_cue: int = 80,
    max_line_chars: int = 42,
    max_cue_duration: float = 5.5,
    pause_break_sec: float = 0.55,
) -> list[dict]:
    cues: list[dict] = []
    buf: list[dict] = []

    def flush() -> None:
        if not buf:
            return
        start = buf[0]["start"]
        end = max(buf[-1]["end"], start + 0.55)
        text = wrap_two_lines([w["text"] for w in buf], max_line_chars=max_line_chars)
        cues.append({"start": start, "end": end, "text": text})
        buf.clear()

    for w in timed_words:
        if buf:
            gap = w["start"] - buf[-1]["end"]
            projected_text = " ".join([x["text"] for x in buf] + [w["text"]])
            projected_dur = w["end"] - buf[0]["start"]
            ends_sentence = buf[-1]["text"][-1:] in ".!?"
            ends_clause = buf[-1]["text"][-1:] in ",;:" and len(" ".join(x["text"] for x in buf)) >= 36
            if (
                gap >= pause_break_sec
                or len(projected_text) > max_chars_per_cue
                or projected_dur > max_cue_duration
                or ends_sentence
                or (ends_clause and len(projected_text) > 54)
            ):
                flush()
        buf.append(w)

    flush()
    for i in range(len(cues) - 1):
        if cues[i]["end"] > cues[i + 1]["start"] - 0.02:
            cues[i]["end"] = max(cues[i]["start"] + 0.2, cues[i + 1]["start"] - 0.02)
    return cues


def write_srt(cues: list[dict], out_path: Path) -> None:
    blocks = [
        f"{idx}\n{format_srt_ts(c['start'])} --> {format_srt_ts(c['end'])}\n{c['text']}\n"
        for idx, c in enumerate(cues, start=1)
    ]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(blocks), encoding="utf-8")


def batch_paragraphs(paragraphs: list[str], max_chars: int = MAX_CHUNK_CHARS) -> list[dict]:
    batches: list[dict] = []
    cur_paras: list[str] = []
    cur_indices: list[int] = []
    cur_len = 0

    for idx, p in enumerate(paragraphs, start=1):
        if cur_paras and cur_len + len(p) + 2 > max_chars:
            batches.append({"para_indices": cur_indices, "text": "\n\n".join(cur_paras)})
            cur_paras, cur_indices, cur_len = [], [], 0
        cur_paras.append(p)
        cur_indices.append(idx)
        cur_len += len(p) + 2
    if cur_paras:
        batches.append({"para_indices": cur_indices, "text": "\n\n".join(cur_paras)})
    return batches


async def _run_single_synth(text: str, out_mp3: Path, voice: str, rate: str) -> list[dict]:
    comm = edge_tts.Communicate(text, voice=voice, rate=rate, boundary="WordBoundary")
    words: list[dict] = []
    with out_mp3.open("wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                t0 = chunk["offset"] / 1e7
                dur = chunk["duration"] / 1e7
                words.append({"text": chunk["text"], "start": t0, "end": t0 + dur})
    if out_mp3.stat().st_size == 0 or not words:
        raise RuntimeError("Empty audio or missing WordBoundary data")
    return words


async def synth_chunk(text: str, out_mp3: Path, voice: str, rate: str, retries: int = 5, timeout_sec: float = 60.0) -> list[dict]:
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            return await asyncio.wait_for(_run_single_synth(text, out_mp3, voice, rate), timeout=timeout_sec)
        except Exception as exc:
            last_err = exc
            wait = min(15.0, 2.0 * attempt)
            print(f"[TTS RETRY {attempt}/{retries}] {type(exc).__name__}: {exc} (waiting {wait:.1f}s)", file=sys.stderr, flush=True)
            await asyncio.sleep(wait)
    raise RuntimeError(f"Failed to synthesize chunk after {retries} attempts: {last_err}")


async def generate_episode_audio(
    script_path: Path,
    out_mp3: Path,
    out_srt: Path | None = None,
    out_timestamps: Path | None = None,
    voice: str = DEFAULT_VOICE,
    rate: str = DEFAULT_RATE,
    pause_sec: float = CHUNK_PAUSE_SEC,
) -> dict:
    raw = script_path.read_text(encoding="utf-8").strip()
    paragraphs = [p.strip() for p in raw.split("\n\n") if p.strip()]
    if not paragraphs:
        raise ValueError(f"No paragraphs found in {script_path}")

    batches = batch_paragraphs(paragraphs)
    all_words: list[dict] = []
    chunk_timeline: list[dict] = []

    with tempfile.TemporaryDirectory(prefix="ww2_brian_tts_") as tmp:
        tmp_dir = Path(tmp)
        silence_wav = tmp_dir / "silence.wav"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "anullsrc=r=48000:cl=mono",
                "-t",
                f"{pause_sec:.3f}",
                "-c:a",
                "pcm_s16le",
                str(silence_wav),
            ],
            check=True,
        )
        exact_pause = probe_duration(silence_wav)

        concat_entries: list[str] = []
        cursor = 0.0

        for idx, batch in enumerate(batches, start=1):
            p_mp3 = tmp_dir / f"c_{idx:04d}.mp3"
            p_wav = tmp_dir / f"c_{idx:04d}.wav"
            words = await synth_chunk(batch["text"], p_mp3, voice=voice, rate=rate)

            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-i",
                    str(p_mp3),
                    "-ar",
                    "48000",
                    "-ac",
                    "1",
                    "-c:a",
                    "pcm_s16le",
                    str(p_wav),
                ],
                check=True,
            )
            c_dur = probe_duration(p_wav)
            c_start = cursor

            for w in words:
                all_words.append(
                    {
                        "text": w["text"],
                        "start": round(c_start + w["start"], 4),
                        "end": round(c_start + w["end"], 4),
                        "chunk": idx,
                    }
                )
            chunk_timeline.append(
                {
                    "chunk": idx,
                    "paragraphs": batch["para_indices"],
                    "start": round(c_start, 3),
                    "end": round(c_start + c_dur, 3),
                    "preview": batch["text"][:100].replace("\n", " "),
                }
            )

            concat_entries.append(f"file '{p_wav.as_posix()}'")
            cursor += c_dur

            if idx < len(batches):
                concat_entries.append(f"file '{silence_wav.as_posix()}'")
                cursor += exact_pause

            print(f"[TTS] Chunk {idx}/{len(batches)} complete ({cursor/60:.2f} min)", file=sys.stderr, flush=True)
            await asyncio.sleep(0.5)

        concat_list = tmp_dir / "concat.txt"
        concat_list.write_text("\n".join(concat_entries) + "\n", encoding="utf-8")

        out_mp3.parent.mkdir(parents=True, exist_ok=True)
        tmp_out = out_mp3.with_suffix(".tmp.mp3")
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_list),
                "-c:a",
                "libmp3lame",
                "-b:a",
                "192k",
                "-ar",
                "48000",
                str(tmp_out),
            ],
            check=True,
        )
        tmp_out.replace(out_mp3)

    final_dur = probe_duration(out_mp3)

    cue_count = 0
    match_ratio = None
    if out_srt:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import align_subtitles

        script_tokens = align_subtitles.tokenize_script(raw)
        wb_norm = [
            {"text": w["text"], "norm": align_subtitles.normalize_token(w["text"]), "start": w["start"], "end": w["end"]}
            for w in all_words
        ]
        reconciled, diag = align_subtitles.reconcile_script_with_asr(script_tokens, wb_norm, final_dur)
        cues = align_subtitles.build_subtitle_cues(reconciled)
        align_subtitles.write_srt(cues, out_srt)
        cue_count = len(cues)
        match_ratio = diag["exact_match_ratio"]

    summary = {
        "voice": voice,
        "rate": rate,
        "script": str(script_path),
        "out_mp3": str(out_mp3),
        "out_srt": str(out_srt) if out_srt else None,
        "paragraph_count": len(paragraphs),
        "chunk_count": len(batches),
        "word_boundary_count": len(all_words),
        "reconciled_match_ratio": match_ratio,
        "cue_count": cue_count,
        "duration_sec": round(final_dur, 3),
        "duration_hms": f"{int(final_dur // 3600):02d}:{int((final_dur % 3600) // 60):02d}:{final_dur % 60:05.2f}",
        "sync_mode": "microsoft_edge_tts_word_boundary_reconciled",
    }

    if out_timestamps:
        out_timestamps.parent.mkdir(parents=True, exist_ok=True)
        out_timestamps.write_text(
            json.dumps({**summary, "chunks": chunk_timeline, "words": all_words}, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Synthesize WW2 narration via Microsoft Edge TTS Brian + exact SRT.")
    parser.add_argument("--script", type=Path, required=True)
    parser.add_argument("--out-mp3", type=Path, required=True)
    parser.add_argument("--out-srt", type=Path, default=None)
    parser.add_argument("--out-timestamps", type=Path, default=None)
    parser.add_argument("--voice", default=DEFAULT_VOICE)
    parser.add_argument("--rate", default=DEFAULT_RATE)
    parser.add_argument("--pause", type=float, default=CHUNK_PAUSE_SEC)
    args = parser.parse_args()

    res = asyncio.run(
        generate_episode_audio(
            script_path=args.script,
            out_mp3=args.out_mp3,
            out_srt=args.out_srt,
            out_timestamps=args.out_timestamps,
            voice=args.voice,
            rate=args.rate,
            pause_sec=args.pause,
        )
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
