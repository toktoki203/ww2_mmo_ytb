#!/usr/bin/env python3
"""Validate a reviewed, immutable WW2 artifact. This module never uploads.

The trusted repository supplies the request and actual review receipt. Render
jobs must never generate either approval document.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
import tempfile

REPOSITORY = "toktoki203/ww2_mmo_ytb"
CHANNEL_ID = "UCdWogGpeerFYFMMwFrdcK1w"
CHANNEL_HANDLE = "know_about_history"
CATEGORY_ID = 22
BRIAN_EDGE_TTS_VERSION = "7.4.2"
DESCRIPTION_SHA256 = "9861e1f8a179ca95532badc2955b5f58859e11507ec919c0d9412188cdff150a"
DESCRIPTION_FILE_SHA256 = "ccb77309b198f399b349a4bca9c0ffa76bc373ee038929293c39b89b0afead31"
APPROVED_TIMES = {
    "WW2-016": "2026-12-15T11:00:00Z",
    "WW2-017": "2026-12-18T20:00:00Z",
    "WW2-018": "2026-12-20T02:00:00Z",
    "WW2-019": "2026-12-20T20:00:00Z",
    "WW2-020": "2026-12-22T02:00:00Z",
    "WW2-021": "2026-12-22T20:00:00Z",
    "WW2-022": "2026-12-24T02:00:00Z",
    "WW2-023": "2026-12-24T20:00:00Z",
    "WW2-024": "2026-12-26T02:00:00Z",
    "WW2-025": "2026-12-26T20:00:00Z",
}
FRAME_NAMES = ("01_start", "02_quarter", "03_mid", "04_three_quarter", "05_end")
REVIEWED_FRAMES = ("01_start", "03_mid", "05_end")
REVIEW_CHECKS = (
    "visual_content", "subtitle_readability", "subtitle_sync", "semantic_alignment",
    "motion_playback", "audio_listening", "historical_accuracy", "thumbnail",
)
REQUIRED_FILES = {
    "final.mp4", "thumbnail_A.png", "subtitles.srt", "build_manifest.json",
    "metadata/youtube_title.txt", "metadata/youtube_description.txt",
    "metadata/youtube_tags.txt", "qc/video_qc.json",
    *{f"qc/frames/{name}.png" for name in FRAME_NAMES},
}


class GateError(RuntimeError):
    """A static, credential-free error category suitable for public job logs."""


def require(condition: bool, code: str) -> None:
    if not condition:
        raise GateError(code)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load_json(path: Path) -> dict:
    require(path.is_file() and not path.is_symlink(), "json_file_missing_or_symlink")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise GateError("invalid_json_document") from None
    require(isinstance(value, dict), "json_document_must_be_object")
    return value


def utc(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, AttributeError, TypeError):
        raise GateError("invalid_utc_time") from None
    require(parsed.tzinfo is not None, "timezone_required")
    return parsed.astimezone(timezone.utc)


def numeric_id(value: object) -> str:
    require(not isinstance(value, bool) and bool(re.fullmatch(r"[1-9][0-9]*", str(value))), "invalid_source_id")
    return str(value)


def number(value: object) -> float:
    require(type(value) in (int, float) and math.isfinite(value), "invalid_numeric_qc_value")
    return float(value)


def valid_hash(value: object) -> bool:
    return isinstance(value, str) and bool(re.fullmatch(r"[0-9a-f]{64}", value))


def package_file(root: Path, relative: str) -> Path:
    require(isinstance(relative, str) and "\\" not in relative, "invalid_package_path")
    p = PurePosixPath(relative)
    require(not p.is_absolute() and p.as_posix() == relative and not {".", ".."}.intersection(p.parts), "unsafe_package_path")
    result = root.joinpath(*p.parts)
    require(result.is_file() and not result.is_symlink(), "package_file_missing_or_symlink")
    require(result.resolve().is_relative_to(root.resolve()), "package_file_escapes_root")
    require(all(not root.joinpath(*p.parts[:i]).is_symlink() for i in range(1, len(p.parts))), "symlink_package_directory")
    return result


def validate_qc(report: dict) -> None:
    require(report.get("errors") == [] and report.get("warnings") == [], "technical_qc_has_errors_or_warnings")
    require(report.get("status") in ("PASS_TECHNICAL_PENDING_VISUAL_REVIEW", "PASS"), "technical_qc_not_passed")
    require(report.get("resolution") == "1920x1080" and abs(number(report.get("fps")) - 30) < 0.001, "video_geometry_mismatch")
    require((report.get("video_codec"), report.get("pix_fmt"), report.get("audio_codec")) == ("h264", "yuv420p", "aac"), "video_codec_mismatch")
    require(report.get("faststart") is True, "faststart_required")
    duration = number(report.get("duration_sec"))
    require(60 < duration < 1200, "final_documentary_duration_out_of_range")
    require(abs(number(report.get("video_duration_sec")) - number(report.get("audio_duration_sec"))) <= 0.25, "audio_video_duration_mismatch")
    frames = report.get("frame_checks", {})
    require(isinstance(frames, dict) and set(FRAME_NAMES).issubset(frames), "five_qc_frames_required")
    for name in FRAME_NAMES:
        check = frames[name]
        require(isinstance(check, dict) and check.get("is_near_black_frame") is False and check.get("black_border_risk") is False, "frame_qc_failed")
        require(0 <= number(check.get("timestamp_sec")) < duration, "invalid_frame_timestamp")
    motion = report.get("motion_checks", {})
    require(isinstance(motion, dict) and {"start", "mid", "end"}.issubset(motion), "three_motion_samples_required")
    for name in ("start", "mid", "end"):
        check = motion[name]
        require(isinstance(check, dict) and check.get("ok") is True, "motion_decode_failed")
        require(type(check.get("zero_diff_pairs")) is int and check["zero_diff_pairs"] == 0, "frozen_motion_pairs")
        require(number(check.get("sampled_frames")) >= 3 and number(check.get("mean_frame_diff")) >= 0.08, "insufficient_motion")


def validate_audio_source(build: dict, files: dict, episode: str, duration: float) -> None:
    """Check the runner's sanitized proof without exporting its raw master audio."""
    source = build.get("audio_source")
    require(isinstance(source, dict), "audio_source_proof_required")
    mode = source.get("mode")
    require(mode in ("brian_in_runner", "fixed_repository_input"), "audio_source_mode_invalid")
    require(source.get("voice") == "en-US-BrianNeural" and source.get("rate") == "-4%", "audio_source_voice_or_rate_mismatch")
    for key in ("script_sha256", "audio_sha256", "word_timestamps_sha256", "subtitles_sha256"):
        require(valid_hash(source.get(key)), "audio_source_hash_missing_or_invalid")
    require(source["audio_sha256"] == build.get("audio_sha256"), "audio_source_master_hash_mismatch")
    require(source["subtitles_sha256"] == files["subtitles.srt"], "audio_source_subtitles_hash_mismatch")
    require(abs(number(source.get("duration_sec")) - duration) <= 0.001, "audio_source_duration_mismatch")
    inputs = build.get("input_sha256")
    require(isinstance(inputs, dict) and inputs and all(isinstance(k, str) and valid_hash(v) for k, v in inputs.items()), "frozen_input_hashes_required")
    scripts = [p for p in inputs if re.fullmatch(rf"episodes/{episode}_[A-Za-z0-9_-]+/02_script/narration\.txt", p)]
    require(len(scripts) == 1 and inputs[scripts[0]] == source["script_sha256"], "audio_source_script_hash_mismatch")
    common = {"mode", "source", "voice", "rate", "script_sha256", "audio_sha256",
              "word_timestamps_sha256", "subtitles_sha256", "duration_sec", "audio_qc"}
    if mode == "brian_in_runner":
        require(set(source) == common | {"generator", "generator_sha256", "edge_tts_version"}, "generated_audio_source_fields_invalid")
        require(source.get("source") == "synthesized_from_public_repository_script", "generated_audio_origin_invalid")
        require(source.get("generator") == "pipeline/generate_audio_brian.py" and valid_hash(source.get("generator_sha256")), "generated_audio_generator_invalid")
        require(source.get("edge_tts_version") == BRIAN_EDGE_TTS_VERSION, "generated_audio_dependency_mismatch")
        require(not any(p.lower().endswith((".mp3", ".wav", ".m4a", ".flac", ".ogg", ".srt", "/word_timestamps.json")) for p in inputs), "generated_audio_must_not_use_old_audio_or_timings")
    else:
        require(set(source) == common | {"repository_audio_path", "permission_reference", "repository_publication_authorized"}, "fixed_audio_source_fields_invalid")
        require(source.get("source") == "explicitly_permitted_repository_input" and source.get("repository_publication_authorized") is True, "fixed_audio_explicit_permission_required")
        audio_path = source.get("repository_audio_path")
        require(isinstance(audio_path, str) and audio_path in inputs and inputs[audio_path] == source["audio_sha256"], "fixed_audio_input_hash_mismatch")
        episode_dir = scripts[0].removesuffix("/02_script/narration.txt")
        require(inputs.get(f"{episode_dir}/05_timeline/word_timestamps.json") == source["word_timestamps_sha256"] and inputs.get(f"{episode_dir}/05_timeline/subtitles.srt") == source["subtitles_sha256"], "fixed_audio_timing_hash_mismatch")
        require(isinstance(source.get("permission_reference"), str) and bool(re.fullmatch(r"[A-Za-z0-9_./:-]{1,200}", source["permission_reference"])), "fixed_audio_permission_reference_required")
    qc = source.get("audio_qc")
    allowed_qc = {"audio_sha256", "script_sha256", "status", "errors", "warnings",
                  "duration_sec", "format_name", "codec_name", "sample_rate_hz", "channels",
                  "bit_rate_bps", "mean_volume_db", "max_volume_db", "abnormal_silences",
                  "script_word_count", "implied_wpm"}
    require(isinstance(qc, dict) and set(qc) == allowed_qc, "sanitized_audio_qc_required")
    require(qc.get("audio_sha256") == source["audio_sha256"] and qc.get("script_sha256") == source["script_sha256"], "audio_qc_source_hash_mismatch")
    require(qc.get("status") == "PASS" and qc.get("errors") == [] and qc.get("warnings") == [], "audio_qc_has_errors_or_warnings")
    require(qc.get("abnormal_silences") == [], "audio_qc_abnormal_silence")
    require(abs(number(qc.get("duration_sec")) - duration) <= 0.001, "audio_qc_duration_mismatch")
    require(qc.get("format_name") == "mp3" and qc.get("codec_name") == "mp3" and qc.get("sample_rate_hz") == 48000 and qc.get("channels") == 1, "audio_qc_format_mismatch")
    require(190000 <= number(qc.get("bit_rate_bps")) <= 194000, "audio_qc_bitrate_mismatch")
    require(-30.0 <= number(qc.get("mean_volume_db")) <= number(qc.get("max_volume_db")) < -0.2, "audio_qc_loudness_invalid")
    words = qc.get("script_word_count")
    require(type(words) is int and words > 0, "audio_qc_word_count_invalid")
    pace = number(qc.get("implied_wpm"))
    require(115 <= pace <= 185 and abs(pace - round(words * 60 / duration, 1)) <= 0.11, "audio_qc_pacing_invalid")


def read_metadata(root: Path) -> dict:
    lines = package_file(root, "metadata/youtube_title.txt").read_text(encoding="utf-8").splitlines()
    title = next((line.strip() for line in lines if line.strip() and not line.lstrip().startswith("#")), "")
    if title.upper().startswith("PRIMARY:"):
        title = title.split(":", 1)[1].strip()
    require(0 < len(title) < 65, "title_must_be_under_65_characters")
    description_file = package_file(root, "metadata/youtube_description.txt")
    require(sha256(description_file) == DESCRIPTION_FILE_SHA256, "canonical_description_file_mismatch")
    description = description_file.read_text(encoding="utf-8").strip()
    require(hashlib.sha256(description.encode()).hexdigest() == DESCRIPTION_SHA256, "canonical_description_mismatch")
    raw_tags = package_file(root, "metadata/youtube_tags.txt").read_text(encoding="utf-8")
    tags = [t.strip() for t in re.split(r"[,\n]+", raw_tags) if t.strip() and not t.strip().startswith("#")]
    require(tags and len(tags) == len(set(tags)) and sum(len(t) + 1 for t in tags) < 450, "invalid_or_oversized_tags")
    require(package_file(root, "subtitles.srt").stat().st_size > 0, "subtitles_required")
    return {"title": title, "description": description, "tags": tags}


@dataclass
class Release:
    episode_id: str
    package_root: Path
    request_sha256: str
    review_sha256: str
    build_manifest_sha256: str
    publish_at_utc: str
    source_artifact: dict
    files: dict
    metadata: dict

    def binding(self) -> dict:
        return {
            "episode_id": self.episode_id, "request_sha256": self.request_sha256,
            "review_sha256": self.review_sha256, "build_manifest_sha256": self.build_manifest_sha256,
            "video_sha256": self.files["final.mp4"], "thumbnail_sha256": self.files["thumbnail_A.png"],
            "publish_at_utc": self.publish_at_utc, "source_artifact": self.source_artifact,
            "channel_id": CHANNEL_ID, "expected_channel": CHANNEL_HANDLE, "category_id": CATEGORY_ID,
        }


def validate_release(
    request_path: Path, review_path: Path, package_root: Path, *,
    source_artifact_id: str, source_run_id: str, source_run_attempt: str,
    source_artifact_digest: str, expected_channel: str, category_id: int,
    confirm_approved: bool, repo_root: Path | None = None,
    now: datetime | None = None, require_future: bool = True, auditor=None,
) -> Release:
    require(confirm_approved is True, "explicit_approval_flag_required")
    require(expected_channel == CHANNEL_HANDLE and category_id == CATEGORY_ID, "channel_or_category_argument_mismatch")
    repo = (repo_root or Path(__file__).resolve().parents[1]).resolve()
    request = load_json(request_path)
    episode = request.get("episode_id")
    require(episode in APPROVED_TIMES and request.get("schema_version") == 1, "unsupported_episode_or_schema")
    require(request_path.resolve() == repo / "production/publish_requests" / f"{episode}.json", "request_must_be_trusted_repository_path")
    review_relative = request.get("review_path")
    require(isinstance(review_relative, str) and bool(re.fullmatch(rf"production/reviews/{episode}-[A-Za-z0-9_-]+\.json", review_relative)), "invalid_review_repository_path")
    require(review_path.resolve() == repo / review_relative, "review_path_mismatch")
    require(request.get("channel_id") == CHANNEL_ID and request.get("expected_channel") == CHANNEL_HANDLE and request.get("category_id") == CATEGORY_ID, "request_channel_or_category_mismatch")
    publish_at = request.get("publish_at_utc")
    require(publish_at == APPROVED_TIMES[episode], "unapproved_episode_publish_time")
    current = now or datetime.now(timezone.utc)
    if require_future:
        require(utc(publish_at) > current, "approved_publish_time_no_longer_future")
    source = request.get("source_artifact", {})
    require(isinstance(source, dict) and source.get("repository") == REPOSITORY, "wrong_source_repository")
    require(numeric_id(source.get("id")) == numeric_id(source_artifact_id), "source_artifact_id_mismatch")
    require(numeric_id(source.get("run_id")) == numeric_id(source_run_id), "source_run_id_mismatch")
    require(numeric_id(source.get("run_attempt")) == numeric_id(source_run_attempt), "source_run_attempt_mismatch")
    require(isinstance(source_artifact_digest, str) and bool(re.fullmatch(r"sha256:[0-9a-f]{64}", source_artifact_digest)) and source.get("digest") == source_artifact_digest, "source_artifact_digest_mismatch")
    require(isinstance(source.get("source_commit"), str) and bool(re.fullmatch(r"[0-9a-f]{40}", source["source_commit"])), "invalid_source_commit")
    files = request.get("files", {})
    # Raw master audio remains private to the render runner. Only the finished
    # reviewed video and the explicitly listed publication assets may leave it.
    require(isinstance(files, dict) and set(files) == REQUIRED_FILES, "release_file_inventory_mismatch")
    require(package_root.is_dir() and not package_root.is_symlink(), "invalid_package_root")
    observed = set()
    for path in package_root.rglob("*"):
        require(not path.is_symlink(), "symlink_in_package")
        if path.is_file():
            observed.add(path.relative_to(package_root).as_posix())
    require(observed == set(files), "unbound_or_missing_package_files")
    for relative, expected_hash in files.items():
        require(valid_hash(expected_hash) and sha256(package_file(package_root, relative)) == expected_hash, "package_file_hash_mismatch")
    build_hash = sha256(package_file(package_root, "build_manifest.json"))
    require(request.get("build_manifest_sha256") == build_hash, "build_manifest_hash_mismatch")
    build = load_json(package_file(package_root, "build_manifest.json"))
    require(build.get("schema_version") == 1 and build.get("episode_id") == episode, "build_manifest_episode_mismatch")
    require(build.get("repository") == REPOSITORY and build.get("source_commit") == source["source_commit"], "build_manifest_source_mismatch")
    require(build.get("video_sha256") == files["final.mp4"] and build.get("thumbnail_sha256") == files["thumbnail_A.png"], "build_manifest_media_mismatch")
    require(type(build.get("complete_scene_count")) is int and build["complete_scene_count"] == 12, "twelve_complete_scenes_required")
    render = build.get("render", {})
    require(isinstance(render, dict) and all(render.get(k) == v for k, v in {"preset": "superfast", "crf": 25, "width": 1920, "height": 1080, "fps": 30}.items()), "render_settings_mismatch")
    require(build.get("files_sha256") == {k: v for k, v in files.items() if k != "build_manifest.json"}, "build_file_hash_inventory_mismatch")
    source_audio_duration = number(build.get("duration_sec"))
    require(60 < source_audio_duration < 1200, "invalid_source_audio_duration")
    validate_audio_source(build, files, episode, source_audio_duration)
    review_hash = sha256(review_path)
    require(valid_hash(request.get("review_sha256")) and request["review_sha256"] == review_hash, "review_receipt_hash_mismatch")
    review = load_json(review_path)
    require(review.get("schema_version") == 1 and review.get("episode_id") == episode and review.get("decision") == "PASS", "actual_review_pass_required")
    require(isinstance(review.get("reviewer"), str) and review["reviewer"].strip(), "reviewer_required")
    require(utc(review.get("reviewed_at_utc")) <= current, "review_timestamp_in_future")
    require(review.get("video_sha256") == files["final.mp4"] and review.get("thumbnail_sha256") == files["thumbnail_A.png"] and review.get("build_manifest_sha256") == build_hash, "review_not_bound_to_this_render")
    require(isinstance(review.get("checks"), dict) and all(review["checks"].get(k) is True for k in REVIEW_CHECKS), "actual_visual_audio_review_incomplete")
    require(isinstance(review.get("frames"), dict) and set(REVIEWED_FRAMES).issubset(review["frames"]), "reviewed_frame_hashes_required")
    for name, value in review["frames"].items():
        require(name in FRAME_NAMES and value == files[f"qc/frames/{name}.png"], "reviewed_frame_hash_mismatch")
    from PIL import Image
    thumbnail = package_file(package_root, "thumbnail_A.png")
    with Image.open(thumbnail) as im:
        require(im.format == "PNG" and im.width >= 1280 and im.height >= 720 and im.width * 9 == im.height * 16, "invalid_thumbnail_geometry")
        im.verify()
    require(thumbnail.stat().st_size <= 2 * 1024 * 1024, "thumbnail_over_two_megabytes")
    stored_qc = load_json(package_file(package_root, "qc/video_qc.json"))
    validate_qc(stored_qc)
    require(abs(number(stored_qc["duration_sec"]) - source_audio_duration) <= 0.10, "stored_video_does_not_match_source_audio_duration")
    if auditor is None:
        from video_qc import audit_video
        auditor = audit_video
    with tempfile.TemporaryDirectory(prefix="ww2_release_qc_") as temp:
        actual = auditor(package_file(package_root, "final.mp4"), Path(temp), expected_audio_dur=source_audio_duration)
        validate_qc(actual)
        require(abs(number(actual["duration_sec"]) - source_audio_duration) <= 0.10, "actual_video_does_not_match_source_audio_duration")
        require(abs(number(actual["duration_sec"]) - number(stored_qc["duration_sec"])) < 0.001, "stored_qc_duration_is_stale")
        for name in FRAME_NAMES:
            fresh = Path(temp) / "qc_frames" / f"{name}.png"
            bundled = package_file(package_root, f"qc/frames/{name}.png")
            with Image.open(fresh) as a, Image.open(bundled) as b:
                require(a.size == b.size == (1920, 1080) and a.convert("RGB").tobytes() == b.convert("RGB").tobytes(), "review_frames_not_from_current_video")
    safe_source = {key: source[key] for key in
                   ("id", "run_id", "run_attempt", "repository", "source_commit", "digest")}
    return Release(episode, package_root, sha256(request_path), review_hash, build_hash,
                   publish_at, safe_source, files, read_metadata(package_root))
