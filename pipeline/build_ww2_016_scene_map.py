#!/usr/bin/env python3
"""Resolve supplied WW2 editorial scene anchors against current Brian timings.

This does not generate or stretch narration, estimate timestamps, or certify audio
content. Run again whenever narration or its WordBoundary timing file changes.
An explicitly requested provisional map can be built without an MP3; otherwise an
actual audio file and a matching measured duration are required.
The existing WW2-016 CLI remains the default. Other approved episodes require an
explicit episode ID and their own actual editorial plan and scene specification.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
import tempfile
from pathlib import Path

ALLOWED_EPISODES = frozenset(f"WW2-{number:03d}" for number in range(16, 25))


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tokens(text: str) -> list[str]:
    # Hyphenated compounds and punctuation may be segmented differently by TTS.
    # Each atomic token keeps its source WordBoundary index below; no time is
    # interpolated within a spoken word.
    return re.findall(r"[a-z0-9]+", text.lower())


def unique_match(haystack: list[str], needle: list[str], label: str) -> int:
    if not needle:
        raise ValueError(f"Empty anchor: {label}")
    matches = [
        i for i in range(len(haystack) - len(needle) + 1)
        if haystack[i : i + len(needle)] == needle
    ]
    if len(matches) != 1:
        raise ValueError(f"{label}: expected one exact anchor, found {len(matches)}")
    return matches[0]


def build_map(
    episode_dir: Path,
    plan_path: Path,
    timestamps_path: Path,
    audio_path: Path,
    allow_missing_audio: bool = False,
    *,
    episode_id: str = "WW2-016",
) -> dict:
    if episode_id not in ALLOWED_EPISODES:
        raise ValueError("Episode ID must be one of the approved WW2-016 through WW2-024 episodes")
    script_path = episode_dir / "02_script/narration.txt"
    spec_path = episode_dir / "04_visuals/scenes_spec.json"
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    timing = json.loads(timestamps_path.read_text(encoding="utf-8"))
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    source = tokens(script_path.read_text(encoding="utf-8"))

    if not isinstance(plan, dict) or plan.get("episode_id") != episode_id:
        raise ValueError("Editorial plan episode ID does not match the explicitly selected episode")
    if not isinstance(plan.get("beats"), list) or not plan["beats"]:
        raise ValueError("An actual, nonempty editorial anchor plan is required")
    expected_scenes = {f"scene_{number:02d}.png" for number in range(1, 13)}
    if (
        not isinstance(spec, list)
        or len(spec) != 12
        or any(not isinstance(scene, dict) for scene in spec)
        or {scene.get("filename") for scene in spec} != expected_scenes
    ):
        raise ValueError("The episode scene specification must define exactly twelve distinct scene filenames")
    if timing.get("voice") != "en-US-BrianNeural":
        raise ValueError("Timing file does not identify the approved Brian voice")
    if timing.get("rate") != "-4%":
        raise ValueError("Timing file does not identify the approved -4% rate")
    total = float(timing["duration_sec"])
    if not math.isfinite(total) or not 0 < total < 1200:
        raise ValueError("Invalid or >=20-minute narration duration")
    words = timing["words"]
    if not words:
        raise ValueError("WordBoundary timing list is empty")
    flat: list[str] = []
    word_indices: list[int] = []
    last_start = -1.0
    for i, word in enumerate(words):
        start, end = float(word["start"]), float(word["end"])
        if not all(map(math.isfinite, (start, end))):
            raise ValueError(f"Non-finite timestamp at word {i}")
        if start < last_start or start < 0 or end < start or end > total + 0.10:
            raise ValueError(f"Invalid timestamp at word {i}")
        last_start = start
        part = tokens(word["text"])
        flat.extend(part)
        word_indices.extend([i] * len(part))

    # Guard the entire narration, not only the editorial anchors. A corrected
    # paragraph can retain all its anchor phrases while making an old timing
    # file unsafe. Edge WordBoundary text for this episode preserves all spoken
    # words after punctuation/hyphen normalization, so require exact coverage.
    if source != flat:
        first = next(
            (i for i, (a, b) in enumerate(zip(source, flat)) if a != b),
            min(len(source), len(flat)),
        )
        raise ValueError(
            "Canonical narration and WordBoundary transcript differ at normalized "
            f"token {first} (script={source[first:first + 6]!r}, "
            f"timings={flat[first:first + 6]!r}; totals={len(source)}/{len(flat)}). "
            "Regenerate matching Brian audio, subtitles, and WordBoundary timings; "
            "do not reuse the old alignment after script edits."
        )

    actual_duration = None
    audio_hash = None
    if audio_path.is_file():
        actual_duration = float(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path)],
            text=True,
        ).strip())
        if not math.isfinite(actual_duration) or abs(actual_duration - total) > 0.10:
            raise ValueError(
                f"Audio duration {actual_duration:.3f}s differs from timing metadata "
                f"{total:.3f}s; regenerate timings with the current audio"
            )
        audio_hash = digest(audio_path)
    elif not allow_missing_audio:
        raise FileNotFoundError(
            f"Missing master narration: {audio_path}. Use --allow-missing-audio "
            "only to build an explicitly provisional planning map."
        )

    allowed = {s["filename"] for s in spec}
    acts: list[dict] = []
    previous_source = -1
    previous_word = -1
    previous_start = -1.0
    for i, beat in enumerate(plan["beats"]):
        needle = tokens(beat["anchor"])
        source_at = unique_match(source, needle, f"Script / {beat['name']}")
        timing_at = unique_match(flat, needle, f"Timings / {beat['name']}")
        word_at = word_indices[timing_at]
        # Force the first shot to cover the real leading audio silence. Subsequent
        # anchors cut in the actual gap immediately before their first word.
        if i == 0:
            if source_at != 0 or word_at != 0:
                raise ValueError("The first editorial anchor must start the script")
            start = 0.0
        else:
            incoming = float(words[word_at]["start"])
            outgoing = float(words[word_at - 1]["end"])
            if outgoing > incoming + 0.02:
                raise ValueError(f"Overlapping words at anchor: {beat['name']}")
            start = round((min(outgoing, incoming) + incoming) / 2, 3)
        if source_at <= previous_source or word_at <= previous_word or start <= previous_start:
            raise ValueError(f"Out-of-order or duplicate anchor: {beat['name']}")
        if not 0 <= start < total:
            raise ValueError(f"Out-of-bounds anchor: {beat['name']}")
        scene_names = beat["scenes"]
        if not scene_names or any(s not in allowed for s in scene_names):
            raise ValueError(f"Unknown or empty scene pool: {beat['name']}")
        acts.append({
            "name": beat["name"],
            "start": start,
            "scenes": [f"04_visuals/{s}" for s in scene_names],
            "fade_black_out": bool(beat.get("fade_black_out", False)),
            "target_shot_sec": float(beat.get("target_shot_sec", 20)),
            "anchor": beat["anchor"],
            "anchor_word_index": word_at,
            "visual_rationale": beat["visual_rationale"],
        })
        previous_source, previous_word, previous_start = source_at, word_at, start

    for i, act in enumerate(acts):
        act["end"] = acts[i + 1]["start"] if i + 1 < len(acts) else total
        act["duration"] = round(act["end"] - act["start"], 3)
        if act["duration"] < 1:
            raise ValueError(f"Editorial beat shorter than one second: {act['name']}")

    return {
        "episode_id": episode_id,
        "timing_status": (
            "measured_audio_duration_matches_word_timing_metadata"
            if actual_duration is not None else "PROVISIONAL_NO_MASTER_AUDIO"
        ),
        "render_ready": False,
        "render_ready_note": (
            "A scene map is an editorial timing plan, not a full QC approval. "
            "Verify the matching audio, all 12 clean illustrations, subtitles, "
            "historical review, and actual render before publication."
        ),
        "mapping_method": "unique_spoken_anchors_resolved_to_current_word_boundary_gaps",
        "script_word_coverage": "exact_normalized_word_boundary_text",
        "normalized_script_token_count": len(source),
        "audio_duration_sec": total,
        "measured_audio_duration_sec": actual_duration,
        "source_hashes": {
            "narration_sha256": digest(script_path),
            "word_timestamps_sha256": digest(timestamps_path),
            "scene_plan_sha256": digest(plan_path),
            "audio_sha256": audio_hash,
        },
        "plan_notes": plan["notes"],
        "acts": acts,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episode-dir", type=Path, required=True)
    parser.add_argument("--episode-id", choices=sorted(ALLOWED_EPISODES), default="WW2-016")
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--timestamps", type=Path)
    parser.add_argument("--audio", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--validation-out", type=Path)
    parser.add_argument("--allow-missing-audio", action="store_true")
    args = parser.parse_args()
    episode = args.episode_dir
    out = args.out or episode / "05_timeline/scene_map.json"
    result = build_map(
        episode,
        args.plan or episode / "05_timeline/scene_map_plan.json",
        args.timestamps or episode / "05_timeline/word_timestamps.json",
        args.audio or episode / "03_audio/narration_master.mp3",
        args.allow_missing_audio,
        episode_id=args.episode_id,
    )
    # Validate the interface to the existing timeline builder in a temporary
    # directory. Never leave a provisional final timeline behind as a side effect.
    from build_timeline import build_semantic_timeline

    with tempfile.TemporaryDirectory(prefix="ww2_scene_map_check_") as temp:
        temp_map = Path(temp) / "scene_map.json"
        temp_timeline = Path(temp) / "timeline.json"
        temp_map.write_text(json.dumps(result), encoding="utf-8")
        build_semantic_timeline(
            args.timestamps or episode / "05_timeline/word_timestamps.json",
            temp_map,
            temp_timeline,
        )
        shots = json.loads(temp_timeline.read_text(encoding="utf-8"))["shots"]
    if not shots or shots[0]["start"] != 0:
        raise ValueError("Generated timeline does not cover the beginning")
    if abs(shots[-1]["end"] - result["audio_duration_sec"]) > 0.001:
        raise ValueError("Generated timeline does not cover the ending")
    if any(s["duration"] <= 0 for s in shots):
        raise ValueError("Generated timeline has a non-positive shot")
    if any(abs(a["end"] - b["start"]) > 0.001 for a, b in zip(shots, shots[1:])):
        raise ValueError("Generated timeline has a gap or overlap")
    validation = {
        "episode_id": args.episode_id,
        "check": "scene_map_integration_with_existing_build_timeline",
        "status": "PASS_PLANNING_ONLY",
        "timing_status": result["timing_status"],
        "render_ready": False,
        "script_word_coverage": result["script_word_coverage"],
        "audio_duration_sec": result["audio_duration_sec"],
        "measured_audio_duration_sec": result["measured_audio_duration_sec"],
        "beat_count": len(result["acts"]),
        "shot_count": len(shots),
        "unique_scene_count": len({s["image"] for s in shots}),
        "full_coverage": [shots[0]["start"], shots[-1]["end"]],
        "shot_duration_range_sec": [min(s["duration"] for s in shots), max(s["duration"] for s in shots)],
        "adjacent_same_asset_shots": [
            b["shot_id"] for a, b in zip(shots, shots[1:]) if a["image"] == b["image"]
        ],
        "errors": [],
        "limitations": [
            "This validates the timing plan and normalized transcript text, not full audible fidelity, historical claims, or rendered visual/motion quality.",
            "Any adjacent same-image shots need review of the differing crop/motion in the actual render.",
            "Regenerate scene_map.json and timeline.json after any TTS regeneration.",
        ],
        "source_hashes": result["source_hashes"],
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    validation_out = args.validation_out or out.with_name("scene_map_validation.json")
    validation_out.parent.mkdir(parents=True, exist_ok=True)
    validation_out.write_text(json.dumps(validation, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "scene_map": str(out), "beats": len(result["acts"]),
        "duration_sec": result["audio_duration_sec"],
        "timing_status": result["timing_status"],
        "render_ready": result["render_ready"],
        "unique_scenes": len({s for a in result["acts"] for s in a["scenes"]}),
        "validation_report": str(validation_out),
        "shot_count": len(shots),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
