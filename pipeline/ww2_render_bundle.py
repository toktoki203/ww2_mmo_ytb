#!/usr/bin/env python3
"""Render a frozen WW2 input package and validate workflow provenance.

Rendering never authenticates to YouTube and never creates a visual approval.
The GitHub helper commands use only the runner's read-only GITHUB_TOKEN.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
from types import SimpleNamespace
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "toktoki203/ww2_mmo_ytb"
REPOSITORY_ID = 1487837328
SYNTHESIS_EPISODES = {f"WW2-{number:03d}" for number in range(16, 25)}
SEMANTIC_MODES = ("ww2_016_semantic", "semantic_anchors")
EDGE_TTS_VERSION = "7.4.2"
FRAME_NAMES = ("01_start", "02_quarter", "03_mid", "04_three_quarter", "05_end")
EPISODE_RE = re.compile(r"WW2-\d{3}\Z")
HEX64_RE = re.compile(r"[0-9a-f]{64}\Z")
HEX40_RE = re.compile(r"[0-9a-f]{40}\Z")


class WorkflowError(Exception):
    """A fixed, non-sensitive diagnostic suitable for workflow logs."""


def require(condition, message: str) -> None:
    if not condition:
        raise WorkflowError(message)


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_json(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    require(isinstance(value, dict), "Expected a JSON object.")
    return value


def safe_path(value: str, base: Path = ROOT) -> Path:
    require(isinstance(value, str) and bool(re.fullmatch(r"[A-Za-z0-9_./-]+", value)), "Unsafe relative path.")
    rel = PurePosixPath(value)
    require(not rel.is_absolute() and ".." not in rel.parts, "Path must remain inside its root.")
    result = (base / value).resolve()
    require(result.is_relative_to(base.resolve()), "Path escapes its root.")
    return result


def episode_id(request: dict) -> str:
    value = request.get("episode_id")
    require(isinstance(value, str) and EPISODE_RE.fullmatch(value), "Invalid episode ID.")
    require(request.get("schema_version") == 1, "Unsupported request schema.")
    return value


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def output_values(values: dict) -> None:
    # Values emitted here are validated IDs, fixed paths, and hashes only.
    target = os.environ.get("GITHUB_OUTPUT")
    if target:
        with open(target, "a", encoding="utf-8") as stream:
            for key, value in values.items():
                require("\n" not in str(value) and "\r" not in str(value), "Unsafe workflow output.")
                stream.write(f"{key}={value}\n")
    print(json.dumps(values, sort_keys=True))


def select_request(kind: str) -> None:
    require(kind in ("render", "publish"), "Invalid request kind.")
    event = read_json(Path(os.environ["GITHUB_EVENT_PATH"]))
    directory = "render" if kind == "render" else "(?:publish|finalize)"
    pattern = re.compile(rf"production/({directory})_requests/(WW2-\d{{3}})\.json\Z")
    if os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch":
        path = event.get("inputs", {}).get("request", "")
    else:
        require(os.environ.get("GITHUB_EVENT_NAME") == "push", "Unsupported workflow event.")
        before, after = event.get("before", ""), event.get("after", "")
        require(HEX40_RE.fullmatch(before) and HEX40_RE.fullmatch(after), "Invalid event commit IDs.")
        require(before != "0" * 40, "Initial branch creation is not a production request.")
        changed = subprocess.check_output(
            ["git", "diff", "--name-only", "--diff-filter=AM", before, after], cwd=ROOT, text=True
        ).splitlines()
        matches = [item for item in changed if pattern.fullmatch(item)]
        require(len(matches) == 1, "A production push must change exactly one request of this kind.")
        path = matches[0]
    match = pattern.fullmatch(path) if isinstance(path, str) else None
    require(match is not None, "Request path does not match the allowed production directory.")
    request = read_json(safe_path(path))
    eid = episode_id(request)
    require(eid == match.group(2), "Request filename and episode ID differ.")
    operation = match.group(1)
    target = path
    if operation == "finalize":
        target = request.get("publish_request_path")
        require(target == f"production/publish_requests/{eid}.json", "Recovery must reference the original episode publication request.")
        require(digest(safe_path(target)) == request.get("publish_request_sha256"), "Original publication request changed after recovery was prepared.")
    output_values({"request_path": target, "control_path": path, "episode_id": eid, "operation": operation})


def render_inputs(request: dict) -> tuple[str, dict[str, str]]:
    eid = episode_id(request)
    ep = request.get("episode_dir", "")
    require(isinstance(ep, str) and ep.startswith(f"episodes/{eid}_") and "/" not in ep[len("episodes/"):], "Invalid episode directory.")
    mode = request.get("timeline_mode")
    require(mode in (*SEMANTIC_MODES, "provided_scene_map"), "Unknown timeline mode.")
    require(mode != "ww2_016_semantic" or eid == "WW2-016", "Samar mapper is restricted to WW2-016.")
    require(mode not in SEMANTIC_MODES or eid in SYNTHESIS_EPISODES, "Semantic mapping is restricted to approved episodes WW2-016 through WW2-024.")
    audio_mode = request.get("audio_mode")
    require(audio_mode in ("brian_in_runner", "fixed_repository_input"), "An explicit supported audio mode is required.")
    if audio_mode == "brian_in_runner":
        require(mode in SEMANTIC_MODES, "New synthesis requires a real semantic-anchor plan; absolute scene timings cannot be reused.")
        require(not any(key in request for key in ("audio_file", "audio_permission", "timestamps_file", "subtitles_file")), "Runner synthesis must not reference supplied audio or old timing inputs.")
    else:
        permission = request.get("audio_permission", {})
        require(isinstance(permission, dict) and permission.get("repository_publication_authorized") is True,
                "Fixed repository audio requires an explicit publication permission record.")
        require(isinstance(permission.get("reference"), str) and re.fullmatch(r"[A-Za-z0-9_./:-]{1,200}", permission["reference"]),
                "Fixed audio requires a safe explicit permission reference.")
    files = {
        "script": f"{ep}/02_script/narration.txt",
        "scene_plan": f"{ep}/05_timeline/" + ("scene_map_plan.json" if mode in SEMANTIC_MODES else "scene_map.json"),
        "title": f"{ep}/08_metadata/youtube_title.txt",
        "description": f"{ep}/08_metadata/youtube_description.txt",
        "tags": f"{ep}/08_metadata/youtube_tags.txt",
        "thumbnail": request.get("thumbnail_file"),
    }
    if audio_mode == "fixed_repository_input":
        files.update(audio=request.get("audio_file"), timestamps=f"{ep}/05_timeline/word_timestamps.json", subtitles=f"{ep}/05_timeline/subtitles.srt")
    if mode in SEMANTIC_MODES:
        files["scene_spec"] = f"{ep}/04_visuals/scenes_spec.json"
    scenes = request.get("scene_files", {})
    expected = {f"scene_{number:02d}" for number in range(1, 13)}
    require(isinstance(scenes, dict) and set(scenes) == expected, "Exactly twelve independently supplied scenes are required.")
    require(len(set(scenes.values())) == 12, "Each scene must reference its own supplied file.")
    files.update(scenes)
    allowed_prefixes = (ep + "/", f"handoff_assets/{eid}/", f"production_inputs/{eid}/")
    for path in files.values():
        require(isinstance(path, str) and path.startswith(allowed_prefixes), "Input lies outside the episode's authorized production directories.")
        require(safe_path(path).is_file(), "A required production input is missing.")
    return eid, files


def make_render_request(args) -> None:
    eid = args.episode_id
    require(EPISODE_RE.fullmatch(eid), "Invalid episode ID.")
    request = {
        "schema_version": 1,
        "episode_id": eid,
        "episode_dir": args.episode_dir,
        "timeline_mode": args.timeline_mode,
        "audio_mode": args.audio_mode,
        "thumbnail_file": args.thumbnail_file,
        "scene_files": {f"scene_{n:02d}": f"{args.scene_dir}/scene_{n:02d}.png" for n in range(1, 13)},
    }
    if args.audio_mode == "fixed_repository_input":
        require(args.audio_file and args.confirm_repository_audio_permitted and args.audio_permission_reference,
                "Fixed audio requires a supplied repository file and explicit permission arguments.")
        request["audio_file"] = args.audio_file
        request["audio_permission"] = {"repository_publication_authorized": True, "reference": args.audio_permission_reference}
    else:
        require(not args.audio_file and not args.confirm_repository_audio_permitted and not args.audio_permission_reference,
                "Runner synthesis does not accept a supplied audio file or audio-publication override.")
    _, files = render_inputs(request)
    request["input_sha256"] = {path: digest(safe_path(path)) for path in sorted(set(files.values()))}
    require(not args.out.exists(), "Refusing to overwrite an existing render request.")
    write_json(args.out, request)
    print(json.dumps({"episode_id": eid, "input_count": len(request["input_sha256"]), "status": "request_prepared_from_existing_files"}))


def stage_render_inputs(request: dict, inputs: dict, work: Path) -> None:
    work.mkdir(parents=True, exist_ok=True)
    destinations = {
        "script": "02_script/narration.txt",
        "thumbnail": "07_thumbnail/thumbnail_A.png", "title": "08_metadata/youtube_title.txt",
        "description": "08_metadata/youtube_description.txt", "tags": "08_metadata/youtube_tags.txt",
        "scene_plan": "05_timeline/" + ("scene_map_plan.json" if request["timeline_mode"] in SEMANTIC_MODES else "scene_map.json"),
    }
    if request["audio_mode"] == "fixed_repository_input":
        destinations.update(timestamps="05_timeline/word_timestamps.json", subtitles="05_timeline/subtitles.srt", audio="03_audio/narration_master.mp3")
    if request["timeline_mode"] in SEMANTIC_MODES:
        destinations["scene_spec"] = "04_visuals/scenes_spec.json"
    destinations.update({f"scene_{n:02d}": f"04_visuals/scene_{n:02d}.png" for n in range(1, 13)})
    for key, relative in destinations.items():
        target = work / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(safe_path(inputs[key]), target)


def synthesize_brian_in_runner(work: Path) -> None:
    outputs = (work / "03_audio/narration_master.mp3", work / "05_timeline/subtitles.srt", work / "05_timeline/word_timestamps.json")
    require(all(not path.exists() for path in outputs), "New Brian synthesis requires absent audio, subtitle, and timing outputs.")
    require(importlib.metadata.version("edge-tts") == EDGE_TTS_VERSION, "Brian synthesis dependency differs from the reviewed version.")
    print(json.dumps({"status": "synthesizing_new_brian_narration", "voice": "en-US-BrianNeural", "rate": "-4%"}), flush=True)
    try:
        result = subprocess.run([
            sys.executable, "-B", str(ROOT / "pipeline/generate_audio_brian.py"),
            "--script", str(work / "02_script/narration.txt"),
            "--out-mp3", str(outputs[0]), "--out-srt", str(outputs[1]), "--out-timestamps", str(outputs[2]),
            "--voice", "en-US-BrianNeural", "--rate=-4%",
        ], capture_output=True, text=True, check=False, timeout=3300)
    except subprocess.TimeoutExpired:
        raise WorkflowError("Brian synthesis exceeded its runtime limit; raw service output was suppressed.") from None
    # Legacy retry exceptions may include service URLs. Neither stream is logged
    # or persisted, including on failure. No original MP3 is an input to this call.
    require(result.returncode == 0, "Brian synthesis failed; raw service output was suppressed.")
    require(all(path.is_file() and not path.is_symlink() and path.stat().st_size > 0 for path in outputs), "Brian synthesis did not produce all three fresh outputs.")
    timing = read_json(outputs[2])
    require(timing.get("sync_mode") == "microsoft_edge_tts_word_boundary_reconciled", "Fresh narration lacks WordBoundary-based timing.")
    require(isinstance(timing.get("words"), list) and len(timing["words"]) > 0 and timing.get("cue_count", 0) > 0,
            "Fresh narration has no word timings or subtitle cues.")
    print(json.dumps({"status": "new_brian_audio_subtitles_and_timings_created"}), flush=True)


def audit_render_audio(work: Path, auditor=None) -> dict:
    if auditor is None:
        from audio_qc import audit_audio
        auditor = audit_audio
    audio = work / "03_audio/narration_master.mp3"
    script = work / "02_script/narration.txt"
    report = auditor(audio, script_path=script)
    require(report.get("status") == "PASS" and report.get("errors") == [] and report.get("warnings") == [],
            "Actual render audio QC contains errors or warnings.")
    require(report.get("abnormal_silences") == [], "Actual render audio contains abnormal silence intervals.")
    for key in ("duration_sec", "mean_volume_db", "max_volume_db", "implied_wpm"):
        value = report.get(key)
        require(type(value) in (int, float) and math.isfinite(value), "Actual render audio lacks finite measured QC metrics.")
    require(60 < report["duration_sec"] < 1200, "Actual narration duration must be between one and twenty minutes.")
    require(-30.0 <= report["mean_volume_db"] <= report["max_volume_db"] < -0.2 and 115 <= report["implied_wpm"] <= 185,
            "Actual render audio loudness or pacing falls outside the QC bounds.")
    require(type(report.get("script_word_count")) is int and report["script_word_count"] > 0,
            "Audio QC did not measure pacing against the actual script.")
    require(abs(report["implied_wpm"] - round(report["script_word_count"] * 60 / report["duration_sec"], 1)) <= 0.11,
            "Audio QC pacing does not match the measured script length and duration.")
    require(report.get("format_name") == "mp3" and report.get("codec_name") == "mp3" and
            report.get("sample_rate_hz") == 48000 and report.get("channels") == 1 and
            type(report.get("bit_rate_bps")) is int and 190000 <= report["bit_rate_bps"] <= 194000,
            "Actual render audio format differs from the approved narration format.")
    allowed = ("status", "errors", "warnings", "duration_sec", "format_name", "codec_name", "sample_rate_hz",
               "channels", "bit_rate_bps", "mean_volume_db", "max_volume_db", "abnormal_silences", "script_word_count", "implied_wpm")
    return {**{key: report[key] for key in allowed}, "audio_sha256": digest(audio), "script_sha256": digest(script)}


def audio_provenance(request: dict, work: Path, duration: float, audio_qc: dict) -> dict:
    mode = request["audio_mode"]
    result = {
        "mode": mode, "voice": "en-US-BrianNeural", "rate": "-4%",
        "script_sha256": digest(work / "02_script/narration.txt"),
        "audio_sha256": digest(work / "03_audio/narration_master.mp3"),
        "word_timestamps_sha256": digest(work / "05_timeline/word_timestamps.json"),
        "subtitles_sha256": digest(work / "05_timeline/subtitles.srt"),
        "duration_sec": duration,
        "audio_qc": audio_qc,
    }
    if mode == "brian_in_runner":
        result.update(source="synthesized_from_public_repository_script", generator="pipeline/generate_audio_brian.py",
                      generator_sha256=digest(ROOT / "pipeline/generate_audio_brian.py"), edge_tts_version=EDGE_TTS_VERSION)
    else:
        result.update(source="explicitly_permitted_repository_input", repository_audio_path=request["audio_file"],
                      repository_publication_authorized=True, permission_reference=request["audio_permission"]["reference"])
    return result


def validate_render_timeline(request: dict, timeline: dict, duration: float) -> list:
    shots = timeline.get("shots", [])
    require(shots and shots[0]["start"] == 0 and abs(shots[-1]["end"] - duration) <= 0.2, "Timeline must cover the actual audio.")
    require(all(s["end"] > s["start"] for s in shots), "Timeline contains an invalid shot.")
    require(all(abs(a["end"] - b["start"]) < 0.001 for a, b in zip(shots, shots[1:])), "Timeline has a gap or overlap.")
    require({s["image"] for s in shots} == {f"04_visuals/scene_{n:02d}.png" for n in range(1, 13)}, "Timeline must reference exactly the twelve verified scene files.")
    require(request["episode_id"] != "WW2-016" or request["audio_mode"] != "fixed_repository_input" or len(shots) == 63,
            "Fixed-audio WW2-016 must retain the reviewed 63-shot mapping.")
    return shots


def run_render(args) -> None:
    request = read_json(args.request)
    eid, inputs = render_inputs(request)
    hashes = request.get("input_sha256", {})
    require(isinstance(hashes, dict) and set(hashes) == set(inputs.values()), "Input hashes must cover exactly the render inputs.")
    for path, expected in hashes.items():
        require(isinstance(expected, str) and HEX64_RE.fullmatch(expected), "Invalid input hash.")
        require(digest(safe_path(path)) == expected, "A production input changed after the request was created.")
    source_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    require(HEX40_RE.fullmatch(source_commit), "Unable to determine source commit.")
    require(not os.environ.get("GITHUB_SHA") or os.environ["GITHUB_SHA"] == source_commit, "Runner checkout differs from the workflow source commit.")
    require(not args.work_dir.exists() or not any(args.work_dir.iterdir()), "Render work directory must be empty.")
    require(not args.output.exists() or not any(args.output.iterdir()), "Artifact output directory must be empty.")
    work = args.work_dir.resolve() / eid
    stage_render_inputs(request, inputs, work)

    import numpy as np
    from PIL import Image

    for number in range(1, 13):
        with Image.open(work / f"04_visuals/scene_{number:02d}.png") as im:
            require(im.width >= 1920 and im.height >= 1080 and abs(im.width / im.height - 16 / 9) < 0.002, "Scene is not a sufficiently large 16:9 image.")
            rgb = np.asarray(im.convert("RGB"))
            require(np.array_equal(rgb[:, :, 0], rgb[:, :, 1]) and np.array_equal(rgb[:, :, 0], rgb[:, :, 2]), "Scene must already be normalized to pure monochrome.")
    thumb = work / "07_thumbnail/thumbnail_A.png"
    with Image.open(thumb) as im:
        require(im.width >= 1280 and im.height >= 720 and abs(im.width / im.height - 16 / 9) < 0.002, "Supplied thumbnail must be a valid 16:9 image.")
    require(thumb.stat().st_size <= 2 * 1024 * 1024, "Supplied thumbnail exceeds the upload size cap.")
    if request["audio_mode"] == "brian_in_runner":
        synthesize_brian_in_runner(work)
    audio = work / "03_audio/narration_master.mp3"
    audio_qc = audit_render_audio(work)
    duration = float(audio_qc["duration_sec"])
    timing = read_json(work / "05_timeline/word_timestamps.json")
    require(timing.get("voice") == "en-US-BrianNeural" and timing.get("rate") == "-4%", "Timing metadata does not match the approved Brian voice.")
    require(abs(float(timing.get("duration_sec", 0)) - duration) <= 0.2, "Actual audio does not match word-timing duration.")

    if request["timeline_mode"] in SEMANTIC_MODES:
        subprocess.run([sys.executable, str(ROOT / "pipeline/build_ww2_016_scene_map.py"), "--episode-dir", str(work), "--episode-id", eid], check=True)
    subprocess.run([
        sys.executable, str(ROOT / "pipeline/build_timeline.py"),
        "--timestamps", str(work / "05_timeline/word_timestamps.json"),
        "--scene-map", str(work / "05_timeline/scene_map.json"),
        "--out", str(work / "05_timeline/timeline.json"),
    ], check=True)
    timeline = read_json(work / "05_timeline/timeline.json")
    shots = validate_render_timeline(request, timeline, duration)

    # Each invocation renders two 240-second chunks, preserving the same preset.
    for _ in range(math.ceil(math.ceil(duration / 240) / 2)):
        subprocess.run([
            sys.executable, str(ROOT / "pipeline/render_chunked.py"), "--episode-dir", str(work),
            "--chunk-sec", "240", "--max-chunks", "2", "--preset", "superfast", "--crf", "25",
        ], check=True)
    video = work / "06_video/final.mp4"
    require(video.is_file(), "Renderer did not produce a final MP4.")
    from video_qc import audit_video
    report = audit_video(video, work / "09_quality_control", expected_audio_dur=duration)
    require(report.get("errors") == [] and report.get("warnings") == [], "Technical QC contains errors or warnings.")
    require(set(report.get("frame_checks", {})) == set(FRAME_NAMES), "Not all five QC frames were extracted.")
    motion = report.get("motion_checks", {})
    require(set(motion) == {"start", "mid", "end"} and all(v.get("ok") is True and v.get("zero_diff_pairs") == 0 for v in motion.values()), "Motion QC is incomplete or contains repeated frames.")

    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    package_sources = {
        "final.mp4": video, "thumbnail_A.png": thumb,
        "subtitles.srt": work / "05_timeline/subtitles.srt",
        **{f"metadata/{name}": work / f"08_metadata/{name}" for name in ("youtube_title.txt", "youtube_description.txt", "youtube_tags.txt")},
        **{f"qc/frames/{name}.png": work / f"09_quality_control/qc_frames/{name}.png" for name in FRAME_NAMES},
    }
    for relative, src in package_sources.items():
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, target)
    report["file"] = "final.mp4"
    for name in FRAME_NAMES:
        report["frame_checks"][name]["path"] = f"qc/frames/{name}.png"
    write_json(output / "qc/video_qc.json", report)
    manifest = {
        "schema_version": 1, "episode_id": eid, "repository": REPOSITORY,
        "source_commit": source_commit,
        "source_request_sha256": digest(args.request),
        "input_sha256": hashes,
        "video_sha256": digest(output / "final.mp4"),
        "thumbnail_sha256": digest(output / "thumbnail_A.png"),
        "audio_sha256": digest(audio),
        "audio_source": audio_provenance(request, work, duration, audio_qc),
        "render": {"preset": "superfast", "crf": 25, "width": 1920, "height": 1080, "fps": 30, "shot_count": len(shots)},
        "complete_scene_count": 12,
        "duration_sec": duration,
        "review_status": "PENDING_ACTUAL_VISUAL_AND_AUDIO_REVIEW",
        "files_sha256": {str(p.relative_to(output)): digest(p) for p in sorted(output.rglob("*")) if p.is_file()},
    }
    write_json(output / "build_manifest.json", manifest)
    print(json.dumps({"episode_id": eid, "status": "rendered_pending_review", "video_sha256": manifest["video_sha256"], "shot_count": len(shots)}))


def github_get(path: str) -> dict:
    token = os.environ.get("GITHUB_TOKEN", "")
    require(bool(token), "Read-only GitHub token is unavailable.")
    require(path.startswith("/") and not path.startswith("//"), "Invalid GitHub API path.")
    request = urllib.request.Request(
        "https://api.github.com/repos/" + REPOSITORY + path,
        headers={"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"},
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            result = json.load(response)
    except urllib.error.HTTPError as exc:
        raise WorkflowError(f"GitHub provenance request failed with HTTP {exc.code}.") from None
    require(isinstance(result, dict), "Unexpected GitHub API response.")
    return result


def github_pages(path: str, key: str):
    seen = set()
    expected_count = 0
    for page in range(1, 101):
        separator = "&" if "?" in path else "?"
        data = github_get(f"{path}{separator}per_page=100&page={page}")
        values = data.get(key)
        require(isinstance(values, list), "Incomplete GitHub provenance response.")
        count = data.get("total_count")
        require(isinstance(count, int) and not isinstance(count, bool) and count >= 0, "Missing GitHub provenance history count.")
        expected_count = max(expected_count, count)
        for item in values:
            identity = item.get("id")
            require(isinstance(identity, int) and identity > 0, "Invalid provenance history identity.")
            if identity not in seen:
                seen.add(identity)
                yield item
        if len(values) < 100:
            require(len(seen) >= expected_count, "GitHub provenance history is truncated; manual reconciliation is required.")
            return
    raise WorkflowError("Provenance history exceeded the bounded complete scan; manual reconciliation is required.")


def positive_int(value, label: str) -> int:
    require(isinstance(value, int) and not isinstance(value, bool) and value > 0, "Invalid " + label + ".")
    return value


def verify_source(args) -> None:
    request = read_json(args.request)
    eid = episode_id(request)
    require(os.environ.get("GITHUB_REPOSITORY") == REPOSITORY and os.environ.get("GITHUB_REF") == "refs/heads/main", "Publishing is restricted to this repository's main branch.")
    require(os.environ.get("GITHUB_RUN_ATTEMPT") == "1", "Rerunning an upload workflow is blocked; reconcile the existing intent/checkpoint instead.")
    source = request.get("source_artifact", {})
    require(source.get("repository") == REPOSITORY, "Foreign source repository is not allowed.")
    aid = positive_int(source.get("id"), "source artifact ID")
    rid = positive_int(source.get("run_id"), "source run ID")
    attempt = positive_int(source.get("run_attempt"), "source run attempt")
    commit = source.get("source_commit", "")
    require(isinstance(commit, str) and HEX40_RE.fullmatch(commit), "Invalid source commit.")
    expected_digest = source.get("digest", "")
    require(isinstance(expected_digest, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", expected_digest), "Source artifact digest is required.")
    run = github_get(f"/actions/runs/{rid}")
    require(run.get("status") == "completed" and run.get("conclusion") == "success", "Source render run did not complete successfully.")
    require(run.get("path") == ".github/workflows/ww2_render_episode.yml", "Source artifact was not produced by the approved render workflow.")
    require(run.get("head_sha") == commit and run.get("head_branch") == "main" and run.get("run_attempt") == attempt, "Render source commit, branch, or attempt differs from the request.")
    require(run.get("event") in ("push", "workflow_dispatch"), "Untrusted render trigger.")
    require(run.get("repository", {}).get("id") == REPOSITORY_ID and run.get("head_repository", {}).get("id") == REPOSITORY_ID, "Fork render artifacts are not allowed.")
    artifact = github_get(f"/actions/artifacts/{aid}")
    origin = artifact.get("workflow_run", {})
    require(artifact.get("expired") is False and artifact.get("digest") == expected_digest, "Artifact is expired or its digest differs.")
    require(origin.get("id") == rid and origin.get("head_sha") == commit and origin.get("head_branch") == "main", "Artifact provenance does not match the render request.")
    require(origin.get("repository_id") == REPOSITORY_ID and origin.get("head_repository_id") == REPOSITORY_ID, "Artifact repository identity differs.")
    require(artifact.get("name") == f"ww2-render-{eid}-{rid}-{attempt}", "Unexpected render artifact name.")
    review = request.get("review_path", "")
    require(isinstance(review, str) and re.fullmatch(rf"production/reviews/{eid}-[A-Za-z0-9_-]+\.json", review), "A concrete episode review path is required.")
    require(safe_path(review).is_file(), "The committed actual-review receipt is missing.")

    values = {
        "artifact_id": aid, "run_id": rid, "run_attempt": attempt,
        "artifact_digest": expected_digest, "source_commit": commit,
        "review_path": review, "episode_id": eid,
    }
    if args.finalize_request is not None:
        recovery = read_json(args.finalize_request)
        require(episode_id(recovery) == eid, "Recovery episode differs.")
        require(args.finalize_request.resolve() == ROOT / f"production/finalize_requests/{eid}.json", "Recovery control file must be committed in the allowed directory.")
        require(recovery.get("publish_request_path") == f"production/publish_requests/{eid}.json" and recovery.get("publish_request_sha256") == digest(args.request), "Recovery is not bound to the unchanged publication request.")
        state = recovery.get("checkpoint_artifact", {})
        require(isinstance(state, dict) and state.get("repository") == REPOSITORY, "Foreign checkpoint repository is not allowed.")
        state_id = positive_int(state.get("id"), "checkpoint artifact ID")
        state_run_id = positive_int(state.get("run_id"), "checkpoint run ID")
        state_attempt = positive_int(state.get("run_attempt"), "checkpoint run attempt")
        state_commit = state.get("source_commit", "")
        state_digest = state.get("digest", "")
        require(isinstance(state_commit, str) and HEX40_RE.fullmatch(state_commit), "Invalid checkpoint source commit.")
        require(isinstance(state_digest, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", state_digest), "Checkpoint artifact digest is required.")
        require(isinstance(recovery.get("checkpoint_sha256"), str) and HEX64_RE.fullmatch(recovery["checkpoint_sha256"]), "Checkpoint file hash is required.")
        state_run = github_get(f"/actions/runs/{state_run_id}")
        require(state_run.get("status") == "completed", "Checkpoint workflow must have finished before recovery.")
        require(state_run.get("path") == ".github/workflows/ww2_publish_episode.yml" and state_run.get("event") in ("push", "workflow_dispatch"), "Checkpoint is not from the trusted publication workflow.")
        require(state_run.get("head_sha") == state_commit and state_run.get("head_branch") == "main" and state_run.get("run_attempt") == state_attempt, "Checkpoint run identity differs.")
        require(state_run.get("repository", {}).get("id") == REPOSITORY_ID and state_run.get("head_repository", {}).get("id") == REPOSITORY_ID, "Fork checkpoint is not allowed.")
        state_artifact = github_get(f"/actions/artifacts/{state_id}")
        state_origin = state_artifact.get("workflow_run", {})
        require(state_artifact.get("expired") is False and state_artifact.get("digest") == state_digest, "Checkpoint artifact expired or changed.")
        require(state_artifact.get("name") in {f"ww2-upload-checkpoint-{eid}-{state_run_id}", f"ww2-publication-receipt-{eid}-{state_run_id}"}, "Unexpected checkpoint artifact name.")
        require(state_origin.get("id") == state_run_id and state_origin.get("head_sha") == state_commit and state_origin.get("head_branch") == "main", "Checkpoint artifact provenance differs.")
        require(state_origin.get("repository_id") == REPOSITORY_ID and state_origin.get("head_repository_id") == REPOSITORY_ID, "Checkpoint artifact repository identity differs.")
        values.update(checkpoint_artifact_id=state_id, checkpoint_run_id=state_run_id, checkpoint_artifact_digest=state_digest)
        output_values(values)
        return

    # A durable intent blocks a fresh insert even when a later step failed.
    prefix = f"ww2-upload-intent-{eid}-"
    for item in github_pages("/actions/artifacts", "artifacts"):
        require(not str(item.get("name", "")).startswith(prefix), "An earlier upload intent exists for this episode; resume its video ID instead.")
    # Artifact retention/deletion must not make a prior insert silently repeatable.
    current_run = int(os.environ["GITHUB_RUN_ID"])
    for previous in github_pages("/actions/workflows/ww2_publish_episode.yml/runs?branch=main", "workflow_runs"):
        if previous.get("id") == current_run:
            continue
        for job in github_pages(f"/actions/runs/{positive_int(previous.get('id'), 'prior run ID')}/jobs?filter=all", "jobs"):
            if job.get("name") != "Publish " + eid:
                continue
            for step in job.get("steps", []):
                if step.get("name") == "Upload reviewed video privately" and step.get("started_at") and step.get("conclusion") != "skipped":
                    raise WorkflowError("A prior upload step started for this episode; reconcile its outcome before any new insert.")
    output_values(values)


def verify_checkpoint(args) -> None:
    request = read_json(args.request)
    recovery = read_json(args.finalize_request)
    eid = episode_id(request)
    require(episode_id(recovery) == eid and recovery.get("publish_request_sha256") == digest(args.request), "Recovery request binding differs.")
    require(args.checkpoint.is_file() and not args.checkpoint.is_symlink(), "Checkpoint file is missing or unsafe.")
    require(digest(args.checkpoint) == recovery.get("checkpoint_sha256"), "Downloaded checkpoint hash differs.")
    record = read_json(args.checkpoint)
    require(record.get("schema_version") == 1 and record.get("episode_id") == eid, "Checkpoint episode differs.")
    require(record.get("request_sha256") == digest(args.request), "Checkpoint belongs to a different publication request.")
    for key in ("source_artifact", "channel_id", "expected_channel", "category_id", "publish_at_utc", "build_manifest_sha256", "review_sha256"):
        require(record.get(key) == request.get(key), "Checkpoint release binding differs.")
    require(record.get("video_sha256") == request.get("files", {}).get("final.mp4") and record.get("thumbnail_sha256") == request.get("files", {}).get("thumbnail_A.png"), "Checkpoint media binding differs.")
    require(record.get("state") in {"private_uploaded", "finalizing", "finalize_outcome_unknown", "scheduled"}, "Unknown upload outcomes cannot be recovered by finalization.")
    require(isinstance(record.get("video_id"), str) and re.fullmatch(r"[A-Za-z0-9_-]{11}", record["video_id"]), "A known uploaded video ID is required for recovery.")
    require({p.name for p in args.checkpoint.parent.iterdir()} == {"checkpoint.json"}, "Unexpected files in checkpoint artifact.")
    print(json.dumps({"episode_id": eid, "status": "verified_finalize_only_checkpoint", "video_id": record["video_id"]}))


def make_publish_request(args) -> None:
    from ww2_release_gate import APPROVED_TIMES, CHANNEL_HANDLE, CHANNEL_ID, CATEGORY_ID, validate_release

    eid = args.episode_id
    require(eid in APPROVED_TIMES, "Episode has no approved publication time.")
    review_relative = str(args.review.resolve().relative_to(ROOT))
    require(re.fullmatch(rf"production/reviews/{eid}-[A-Za-z0-9_-]+\.json", review_relative), "Actual review must be stored at the committed episode review path.")
    require(args.out.resolve() == ROOT / f"production/publish_requests/{eid}.json", "Publication request output must use the canonical repository path.")
    require(not args.out.exists(), "Refusing to overwrite a publication request.")
    package = args.package_root.resolve()
    manifest = read_json(package / "build_manifest.json")
    require(manifest.get("episode_id") == eid, "Bundle episode differs.")
    request = {
        "schema_version": 1, "episode_id": eid, "channel_id": CHANNEL_ID,
        "expected_channel": CHANNEL_HANDLE, "category_id": CATEGORY_ID,
        "publish_at_utc": APPROVED_TIMES[eid],
        "source_artifact": {"id": args.artifact_id, "run_id": args.run_id, "run_attempt": args.run_attempt,
                            "digest": args.artifact_digest, "repository": REPOSITORY, "source_commit": manifest.get("source_commit")},
        "build_manifest_sha256": digest(package / "build_manifest.json"),
        "files": {p.relative_to(package).as_posix(): digest(p) for p in sorted(package.rglob("*")) if p.is_file()},
        "review_path": review_relative, "review_sha256": digest(args.review),
    }
    write_json(args.out, request)
    try:
        validate_release(args.out, args.review, package,
            source_artifact_id=str(args.artifact_id), source_run_id=str(args.run_id),
            source_run_attempt=str(args.run_attempt), source_artifact_digest=args.artifact_digest,
            expected_channel=CHANNEL_HANDLE, category_id=CATEGORY_ID, confirm_approved=True)
    except BaseException:
        args.out.unlink(missing_ok=True)
        raise
    print(json.dumps({"episode_id": eid, "status": "request_prepared_from_reviewed_artifact", "request_sha256": digest(args.out)}))


def make_finalize_request(args) -> None:
    eid = args.episode_id
    require(EPISODE_RE.fullmatch(eid), "Invalid episode ID.")
    publication = ROOT / f"production/publish_requests/{eid}.json"
    require(args.out.resolve() == ROOT / f"production/finalize_requests/{eid}.json", "Recovery output must use the canonical repository path.")
    require(not args.out.exists(), "Refusing to overwrite an existing recovery request; reconcile its prior run first.")
    require(isinstance(args.source_commit, str) and HEX40_RE.fullmatch(args.source_commit), "Invalid checkpoint source commit.")
    require(re.fullmatch(r"sha256:[0-9a-f]{64}", args.artifact_digest), "Invalid checkpoint artifact digest.")
    for value in (args.artifact_id, args.run_id, args.run_attempt):
        positive_int(value, "checkpoint artifact identity")
    recovery = {
        "schema_version": 1, "episode_id": eid,
        "publish_request_path": f"production/publish_requests/{eid}.json",
        "publish_request_sha256": digest(publication),
        "checkpoint_artifact": {
            "id": args.artifact_id, "run_id": args.run_id, "run_attempt": args.run_attempt,
            "digest": args.artifact_digest, "repository": REPOSITORY, "source_commit": args.source_commit,
        },
        "checkpoint_sha256": digest(args.checkpoint),
    }
    write_json(args.out, recovery)
    try:
        verify_checkpoint(SimpleNamespace(request=publication, finalize_request=args.out, checkpoint=args.checkpoint))
    except BaseException:
        args.out.unlink(missing_ok=True)
        raise
    print(json.dumps({"episode_id": eid, "status": "finalize_only_request_prepared", "request_sha256": digest(args.out)}))


def make_intent(args) -> None:
    request = read_json(args.request)
    eid = episode_id(request)
    require(os.environ.get("GITHUB_RUN_ATTEMPT") == "1", "Upload retries require reconciliation.")
    require(not args.out.exists(), "An upload intent already exists in this runner.")
    source = request["source_artifact"]
    intent = {
        "schema_version": 1, "episode_id": eid,
        "request_sha256": digest(args.request),
        "source_artifact_id": source["id"], "source_run_id": source["run_id"],
        "github_run_id": int(os.environ["GITHUB_RUN_ID"]),
        "github_run_attempt": int(os.environ["GITHUB_RUN_ATTEMPT"]),
        "video_sha256": request["files"]["final.mp4"],
        "status": "upload_intent_recorded",
        "created_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
    }
    write_json(args.out, intent)
    print(json.dumps({"episode_id": eid, "status": "intent_prepared_for_durable_artifact"}))


def confirm_intent(args) -> None:
    request = read_json(args.request)
    eid = episode_id(request)
    artifact = github_get(f"/actions/artifacts/{args.artifact_id}")
    action_digest = args.artifact_digest
    require(isinstance(action_digest, str) and re.fullmatch(r"(?:sha256:)?[0-9a-f]{64}", action_digest), "Invalid persisted intent digest.")
    # upload-artifact emits plain hex; REST artifact metadata uses sha256:hex.
    expected_digest = action_digest if action_digest.startswith("sha256:") else "sha256:" + action_digest
    require(artifact.get("name") == f"ww2-upload-intent-{eid}-{os.environ['GITHUB_RUN_ID']}", "Persisted intent name differs.")
    require(artifact.get("expired") is False and artifact.get("digest") == expected_digest, "Persisted intent digest differs.")
    require(artifact.get("workflow_run", {}).get("id") == int(os.environ["GITHUB_RUN_ID"]), "Persisted intent belongs to another run.")
    print(json.dumps({"episode_id": eid, "status": "intent_artifact_verified", "artifact_id": args.artifact_id}))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    select = sub.add_parser("select-request")
    select.add_argument("--kind", choices=("render", "publish"), required=True)
    prepare = sub.add_parser("make-render-request")
    for name in ("episode-id", "episode-dir", "thumbnail-file", "scene-dir"):
        prepare.add_argument("--" + name, required=True)
    prepare.add_argument("--audio-mode", choices=("brian_in_runner", "fixed_repository_input"), default="brian_in_runner")
    prepare.add_argument("--audio-file")
    prepare.add_argument("--confirm-repository-audio-permitted", action="store_true")
    prepare.add_argument("--audio-permission-reference")
    prepare.add_argument("--timeline-mode", choices=(*SEMANTIC_MODES, "provided_scene_map"), required=True)
    prepare.add_argument("--out", type=Path, required=True)
    render = sub.add_parser("render")
    render.add_argument("--request", type=Path, required=True)
    render.add_argument("--work-dir", type=Path, required=True)
    render.add_argument("--output", type=Path, required=True)
    source = sub.add_parser("verify-source")
    source.add_argument("--request", type=Path, required=True)
    source.add_argument("--finalize-request", type=Path)
    check = sub.add_parser("verify-checkpoint")
    for name in ("request", "finalize-request", "checkpoint"):
        check.add_argument("--" + name, type=Path, required=True)
    publication = sub.add_parser("make-publish-request")
    publication.add_argument("--episode-id", required=True)
    for name in ("package-root", "review", "out"):
        publication.add_argument("--" + name, type=Path, required=True)
    for name in ("artifact-id", "run-id", "run-attempt"):
        publication.add_argument("--" + name, type=int, required=True)
    publication.add_argument("--artifact-digest", required=True)
    recovery = sub.add_parser("make-finalize-request")
    recovery.add_argument("--episode-id", required=True)
    for name in ("checkpoint", "out"):
        recovery.add_argument("--" + name, type=Path, required=True)
    for name in ("artifact-id", "run-id", "run-attempt"):
        recovery.add_argument("--" + name, type=int, required=True)
    for name in ("artifact-digest", "source-commit"):
        recovery.add_argument("--" + name, required=True)
    intent = sub.add_parser("write-intent")
    intent.add_argument("--request", type=Path, required=True)
    intent.add_argument("--out", type=Path, required=True)
    confirm = sub.add_parser("confirm-intent")
    confirm.add_argument("--request", type=Path, required=True)
    confirm.add_argument("--artifact-id", type=int, required=True)
    confirm.add_argument("--artifact-digest", required=True)
    args = parser.parse_args()
    try:
        if args.command == "select-request": select_request(args.kind)
        elif args.command == "make-render-request": make_render_request(args)
        elif args.command == "render": run_render(args)
        elif args.command == "verify-source": verify_source(args)
        elif args.command == "verify-checkpoint": verify_checkpoint(args)
        elif args.command == "make-publish-request": make_publish_request(args)
        elif args.command == "make-finalize-request": make_finalize_request(args)
        elif args.command == "write-intent": make_intent(args)
        elif args.command == "confirm-intent": confirm_intent(args)
        return 0
    except WorkflowError as exc:
        print("WW2 workflow check failed: " + str(exc), file=sys.stderr)
    except Exception:
        # A dependency or transport exception can contain credential-bearing URLs.
        print("WW2 workflow helper failed; no credentials or raw error payloads were logged.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
