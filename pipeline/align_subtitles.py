#!/usr/bin/env python3
"""Forced / Whisper-based subtitle alignment reconciled against canonical narration.txt.

Outputs:
  - UTF-8 subtitles.srt (max 2 lines per cue, readable wrapping)
  - alignment_report.json (honest sync mode & match diagnostics; never claims exact sync if estimated)
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import subprocess
import sys
from pathlib import Path


def format_srt_ts(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hours, rem = divmod(ms_total, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def normalize_token(token: str) -> str:
    return re.sub(r"[^a-z0-9]", "", token.lower())


def tokenize_script(text: str) -> list[str]:
    return [tok for tok in re.split(r"\s+", text.strip()) if tok]


def probe_duration(audio_path: Path) -> float:
    proc = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(audio_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(proc.stdout.strip())


def transcribe_words_faster_whisper(audio_path: Path, model_size: str = "base.en", device: str = "cpu") -> list[dict]:
    from faster_whisper import WhisperModel

    model = WhisperModel(model_size, device=device, compute_type="int8")
    segments, _info = model.transcribe(
        str(audio_path),
        language="en",
        word_timestamps=True,
        vad_filter=True,
        beam_size=5,
    )
    words: list[dict] = []
    for seg in segments:
        if not seg.words:
            continue
        for w in seg.words:
            tok = w.word.strip()
            if tok:
                words.append({"text": tok, "norm": normalize_token(tok), "start": float(w.start), "end": float(w.end)})
    return words


def reconcile_script_with_asr(script_tokens: list[str], asr_words: list[dict], total_duration: float) -> tuple[list[dict], dict]:
    """Align canonical script tokens onto ASR word timestamps via SequenceMatcher + linear interpolation for gaps."""
    script_norms = [normalize_token(t) for t in script_tokens]
    asr_norms = [w["norm"] for w in asr_words]

    matcher = difflib.SequenceMatcher(None, script_norms, asr_norms, autojunk=False)
    aligned: list[dict | None] = [None] * len(script_tokens)
    matched_count = 0

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                w = asr_words[j1 + k]
                aligned[i1 + k] = {
                    "text": script_tokens[i1 + k],
                    "start": w["start"],
                    "end": w["end"],
                    "matched": True,
                }
                matched_count += 1
        elif tag == "replace" and (i2 - i1) > 0 and (j2 - j1) > 0:
            span_start = asr_words[j1]["start"]
            span_end = asr_words[j2 - 1]["end"]
            n = i2 - i1
            step = max(0.02, (span_end - span_start) / n)
            for k in range(n):
                aligned[i1 + k] = {
                    "text": script_tokens[i1 + k],
                    "start": span_start + k * step,
                    "end": span_start + (k + 1) * step,
                    "matched": False,
                }

    # Fill any remaining deleted/unmatched script tokens by interpolating between nearest timed neighbors
    n_tok = len(script_tokens)
    idx = 0
    while idx < n_tok:
        if aligned[idx] is not None:
            idx += 1
            continue
        run_start = idx
        while idx < n_tok and aligned[idx] is None:
            idx += 1
        run_end = idx
        t_left = aligned[run_start - 1]["end"] if run_start > 0 else 0.0
        t_right = aligned[run_end]["start"] if run_end < n_tok else total_duration
        if t_right <= t_left:
            t_right = min(total_duration, t_left + 0.25 * (run_end - run_start))
        step = (t_right - t_left) / max(1, (run_end - run_start))
        for k, pos in enumerate(range(run_start, run_end)):
            aligned[pos] = {
                "text": script_tokens[pos],
                "start": t_left + k * step,
                "end": t_left + (k + 1) * step,
                "matched": False,
            }

    final_words = [w for w in aligned if w is not None]
    match_ratio = matched_count / max(1, len(script_tokens))
    diagnostics = {
        "sync_mode": "whisper_script_reconciled",
        "script_token_count": len(script_tokens),
        "asr_word_count": len(asr_words),
        "exact_match_count": matched_count,
        "exact_match_ratio": round(match_ratio, 4),
    }
    return final_words, diagnostics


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


def build_subtitle_cues(
    timed_words: list[dict],
    max_chars_per_cue: int = 80,
    max_line_chars: int = 42,
    max_cue_duration: float = 5.5,
    pause_break_sec: float = 0.65,
) -> list[dict]:
    cues: list[dict] = []
    buf: list[dict] = []

    def flush() -> None:
        if not buf:
            return
        start = buf[0]["start"]
        end = max(buf[-1]["end"], start + 0.6)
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

    # Prevent tiny overlaps between consecutive cues
    for i in range(len(cues) - 1):
        if cues[i]["end"] > cues[i + 1]["start"] - 0.02:
            cues[i]["end"] = max(cues[i]["start"] + 0.2, cues[i + 1]["start"] - 0.02)

    return cues


def write_srt(cues: list[dict], out_path: Path) -> None:
    blocks = []
    for idx, cue in enumerate(cues, start=1):
        blocks.append(f"{idx}\n{format_srt_ts(cue['start'])} --> {format_srt_ts(cue['end'])}\n{cue['text']}\n")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(blocks), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Align WW2 narration.txt with audio and export clean 2-line SRT.")
    parser.add_argument("--audio", type=Path, required=True, help="Path to narration_master.mp3")
    parser.add_argument("--script", type=Path, required=True, help="Path to canonical narration.txt")
    parser.add_argument("--out-srt", type=Path, required=True, help="Output subtitles.srt path")
    parser.add_argument("--out-report", type=Path, default=None, help="Optional JSON alignment diagnostics path")
    parser.add_argument("--model", default="base.en", help="faster-whisper model name (default: base.en)")
    parser.add_argument(
        "--mode",
        choices=["whisper", "estimated"],
        default="whisper",
        help="Use real Whisper alignment (default) or explicit fallback estimation.",
    )
    args = parser.parse_args()

    duration = probe_duration(args.audio)
    script_tokens = tokenize_script(args.script.read_text(encoding="utf-8"))
    if not script_tokens:
        raise ValueError(f"Script has no tokens: {args.script}")

    if args.mode == "whisper":
        asr_words = transcribe_words_faster_whisper(args.audio, model_size=args.model)
        if not asr_words:
            raise RuntimeError("Whisper returned zero words; inspect audio file before falling back.")
        timed_words, diag = reconcile_script_with_asr(script_tokens, asr_words, duration)
    else:
        # Explicit proportional estimate — clearly marked ESTIMATED in diagnostics
        total_chars = sum(max(1, len(t)) for t in script_tokens)
        cursor = 0.0
        timed_words = []
        for t in script_tokens:
            seg = duration * (max(1, len(t)) / total_chars)
            timed_words.append({"text": t, "start": cursor, "end": cursor + seg, "matched": False})
            cursor += seg
        diag = {
            "sync_mode": "ESTIMATED_PROPORTIONAL_FALLBACK",
            "warning": "NOT word-aligned. Must be spot-checked against audio and reported as estimated.",
            "script_token_count": len(script_tokens),
        }

    cues = build_subtitle_cues(timed_words)
    write_srt(cues, args.out_srt)

    report = {
        "audio": str(args.audio),
        "script": str(args.script),
        "out_srt": str(args.out_srt),
        "audio_duration_sec": round(duration, 3),
        "cue_count": len(cues),
        **diag,
    }
    if args.out_report:
        args.out_report.parent.mkdir(parents=True, exist_ok=True)
        args.out_report.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
