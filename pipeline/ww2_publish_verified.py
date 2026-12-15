#!/usr/bin/env python3
"""Publish a reviewed artifact with durable, fail-closed checkpoints.

The workflow must upload the intent artifact before upload-private and persist
the checkpoint artifact before finalize. It must reject earlier episode intents.
This script never retries an ambiguous videos.insert operation.
"""
from __future__ import annotations

import argparse
import contextlib
from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import re
import socket
import sys
import warnings

from ww2_release_gate import (
    CATEGORY_ID, CHANNEL_HANDLE, CHANNEL_ID, GateError, Release,
    load_json, numeric_id, require, sha256, utc, validate_release,
)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def save_checkpoint(path: Path, record: dict, *, exclusive: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    require(not path.is_symlink(), "checkpoint_symlink_rejected")
    data = (json.dumps(record, indent=2, sort_keys=True) + "\n").encode()
    if exclusive:
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        try:
            fd = os.open(path, flags, 0o600)
        except FileExistsError:
            raise GateError("existing_checkpoint_blocks_new_insert") from None
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    else:
        temp = path.with_name(path.name + ".tmp")
        fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    directory_fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)


def exact_channel(youtube) -> None:
    response = youtube.channels().list(part="snippet", mine=True).execute(num_retries=0)
    items = response.get("items", [])
    require(len(items) == 1 and items[0].get("id") == CHANNEL_ID, "exact_channel_id_mismatch")
    handle = items[0].get("snippet", {}).get("customUrl", "")
    require(isinstance(handle, str) and handle.lstrip("@").casefold() == CHANNEL_HANDLE, "exact_channel_handle_mismatch")


def client_from_secret():
    require(bool(os.environ.get("YOUTUBE_OAUTH_JSON", "").strip()), "repository_oauth_secret_required")
    from youtube_upload import build_youtube_client
    return build_youtube_client()


def media_file(path: Path, mimetype: str, resumable: bool = False):
    from googleapiclient.http import MediaFileUpload
    return MediaFileUpload(str(path), mimetype=mimetype, resumable=resumable,
                           chunksize=10 * 1024 * 1024 if resumable else -1)


def validate_intent(release: Release, path: Path, artifact_id: str) -> dict:
    numeric_id(artifact_id)
    intent = load_json(path)
    require(intent.get("schema_version") == 1 and intent.get("status") == "upload_intent_recorded", "durable_upload_intent_required")
    expected = {
        "episode_id": release.episode_id, "request_sha256": release.request_sha256,
        "source_artifact_id": numeric_id(release.source_artifact["id"]),
        "source_run_id": numeric_id(release.source_artifact["run_id"]),
        "github_run_id": numeric_id(os.environ.get("GITHUB_RUN_ID")),
        "github_run_attempt": "1", "video_sha256": release.files["final.mp4"],
    }
    require(os.environ.get("GITHUB_RUN_ATTEMPT") == "1", "repeat_workflow_attempt_blocks_insert")
    for key, value in expected.items():
        require(str(intent.get(key)) == value, "upload_intent_binding_mismatch")
    return {"artifact_id": numeric_id(artifact_id), "sha256": sha256(path),
            "github_run_id": expected["github_run_id"], "github_run_attempt": 1}


def upload_private(release: Release, checkpoint: Path, intent: dict, *, client_factory=client_from_secret, media_factory=media_file) -> dict:
    require(not checkpoint.exists(), "existing_checkpoint_blocks_new_insert")
    require(utc(release.publish_at_utc) > datetime.now(timezone.utc), "approved_publish_time_no_longer_future")
    youtube = client_factory()
    exact_channel(youtube)
    record = {"schema_version": 1, **release.binding(), "state": "insert_started",
              "created_at_utc": now_iso(), "intent": intent, "video_id": None,
              "thumbnail_uploaded": False, "captions_uploaded": False,
              "schedule_verified": False}
    # Persist before constructing insert. From this point, a new insert after any
    # interruption is unsafe until the owner reconciles the YouTube outcome.
    save_checkpoint(checkpoint, record, exclusive=True)
    try:
        body = {"snippet": {**release.metadata, "categoryId": str(CATEGORY_ID),
                            "defaultLanguage": "en", "defaultAudioLanguage": "en"},
                "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False}}
        request = youtube.videos().insert(part="snippet,status", body=body,
            media_body=media_factory(release.package_root / "final.mp4", "video/mp4", True))
        response = None
        while response is None:
            _, response = request.next_chunk(num_retries=0)
        video_id = response.get("id")
        require(isinstance(video_id, str) and bool(re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id)), "invalid_upload_response_id")
        record.update(state="private_uploaded", video_id=video_id, private_upload_completed_at_utc=now_iso())
        # Save immediately after receiving the ID; all other API work belongs to
        # finalize, after the workflow persists this checkpoint as an artifact.
        save_checkpoint(checkpoint, record)
        return record
    except BaseException:
        if record.get("video_id") is None:
            record.update(state="insert_outcome_unknown", failure_category="upload_outcome_unknown", updated_at_utc=now_iso())
            save_checkpoint(checkpoint, record)
        raise


def video_record(youtube, video_id: str) -> dict:
    items = youtube.videos().list(part="snippet,status,processingDetails", id=video_id).execute(num_retries=0).get("items", [])
    require(len(items) == 1 and items[0].get("id") == video_id, "uploaded_video_not_found")
    item = items[0]
    require(item.get("snippet", {}).get("channelId") == CHANNEL_ID, "uploaded_video_channel_mismatch")
    require(item.get("status", {}).get("uploadStatus") not in {"failed", "rejected", "deleted"}, "youtube_rejected_uploaded_video")
    require(item.get("processingDetails", {}).get("processingStatus") not in {"failed", "terminated"}, "youtube_processing_failed")
    return item


def verify_remote_metadata(item: dict, release: Release) -> None:
    snippet = item.get("snippet", {})
    require(snippet.get("title") == release.metadata["title"] and snippet.get("description") == release.metadata["description"], "youtube_metadata_readback_mismatch")
    require(snippet.get("categoryId") == str(CATEGORY_ID), "youtube_category_or_tags_mismatch")
    remote_tags = snippet.get("tags")
    if remote_tags is not None:
        expected_norm = sorted(t.strip().lower() for t in release.metadata["tags"] if t.strip())
        remote_norm = sorted(str(t).strip().lower() for t in remote_tags if str(t).strip())
        require(remote_norm == expected_norm or set(remote_norm).issubset(set(expected_norm)), "youtube_category_or_tags_mismatch")


def valid_caption_id(value: object) -> bool:
    # Caption IDs are opaque API strings, not necessarily 11-char video IDs.
    return isinstance(value, str) and 0 < len(value) <= 2048 and "://" not in value and not re.search(r"[\x00-\x20\x7f]", value)


def srt_cues(value: bytes | str) -> list[tuple[float, float, str]]:
    if isinstance(value, bytes):
        value = value.decode("utf-8-sig")
    value = value.replace("\r\n", "\n").replace("\r", "\n").strip()
    cues = []
    pattern = re.compile(r"^(\d+):(\d{2}):(\d{2})[,.](\d{3})\s+-->\s+(\d+):(\d{2}):(\d{2})[,.](\d{3})$")
    for block in re.split(r"\n\s*\n", value):
        lines = block.splitlines()
        require(len(lines) >= 3 and lines[0].strip().isdigit(), "caption_download_not_valid_srt")
        match = pattern.fullmatch(lines[1].strip())
        require(match is not None, "caption_download_not_valid_srt")
        values = [int(v) for v in match.groups()]
        start = values[0] * 3600 + values[1] * 60 + values[2] + values[3] / 1000
        end = values[4] * 3600 + values[5] * 60 + values[6] + values[7] / 1000
        cues.append((start, end, " ".join(" ".join(lines[2:]).split())))
    require(bool(cues), "caption_download_empty")
    return cues


def reconcile_caption(youtube, video_id: str, release: Release) -> str:
    """Recover an uncertain caption insert by reading content, never reinserting."""
    items = youtube.captions().list(part="snippet", videoId=video_id).execute(num_retries=0).get("items", [])
    candidates = [item for item in items if item.get("snippet", {}).get("language") == "en"
                  and item.get("snippet", {}).get("name") == "English"
                  and item.get("snippet", {}).get("isDraft") is False]
    require(len(items) == len(candidates) == 1, "caption_insert_outcome_unknown_requires_reconciliation")
    caption_id = candidates[0].get("id")
    require(valid_caption_id(caption_id), "caption_response_id_missing")
    downloaded = youtube.captions().download(id=caption_id, tfmt="srt").execute(num_retries=0)
    actual = srt_cues(downloaded)
    expected = srt_cues((release.package_root / "subtitles.srt").read_bytes())
    require(len(actual) == len(expected) and all(
        abs(a[0] - b[0]) <= 0.05 and abs(a[1] - b[1]) <= 0.05 and a[2] == b[2]
        for a, b in zip(actual, expected)
    ), "existing_caption_content_mismatch")
    return caption_id


def finalize(release: Release, checkpoint: Path, *, client_factory=client_from_secret, media_factory=media_file) -> dict:
    record = load_json(checkpoint)
    require(record.get("schema_version") == 1, "unsupported_checkpoint_schema")
    for key, value in release.binding().items():
        require(record.get(key) == value, "checkpoint_release_binding_mismatch")
    require(record.get("state") in {"private_uploaded", "finalizing", "finalize_outcome_unknown", "scheduled"}, "checkpoint_not_ready_for_finalize")
    video_id = record.get("video_id")
    require(isinstance(video_id, str) and bool(re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id)), "checkpoint_video_id_missing")
    youtube = client_factory()
    exact_channel(youtube)
    item = video_record(youtube, video_id)
    verify_remote_metadata(item, release)
    status = item.get("status", {})
    remote_publish = status.get("publishAt")
    scheduled_matches = remote_publish is not None and utc(remote_publish) == utc(release.publish_at_utc)
    if record.get("state") == "scheduled":
        require(record.get("schedule_verified") is True and (scheduled_matches or (utc(release.publish_at_utc) <= datetime.now(timezone.utc) and status.get("privacyStatus") == "public")), "completed_schedule_readback_changed")
        return record
    require(status.get("privacyStatus") == "private", "existing_video_must_remain_private")
    require(remote_publish is None or scheduled_matches, "unexpected_existing_schedule")
    require(utc(release.publish_at_utc) > datetime.now(timezone.utc), "approved_publish_time_no_longer_future")
    if record.get("step") == "captions_insert_started" and not record.get("captions_uploaded"):
        caption_id = reconcile_caption(youtube, video_id, release)
        record.update(caption_id=caption_id, captions_uploaded=True, step="captions_insert_reconciled",
                      state="finalizing", updated_at_utc=now_iso())
        save_checkpoint(checkpoint, record)
    try:
        if not record.get("thumbnail_uploaded"):
            record.update(state="finalizing", step="thumbnail_set_started", updated_at_utc=now_iso())
            save_checkpoint(checkpoint, record)
            response = youtube.thumbnails().set(videoId=video_id,
                media_body=media_factory(release.package_root / "thumbnail_A.png", "image/png")).execute(num_retries=0)
            require(bool(response.get("items")), "thumbnail_set_response_missing")
            record.update(thumbnail_uploaded=True, step="thumbnail_set_completed")
            save_checkpoint(checkpoint, record)
        if not record.get("captions_uploaded"):
            existing = youtube.captions().list(part="snippet", videoId=video_id).execute(num_retries=0).get("items", [])
            require(not existing, "unexpected_existing_captions_require_review")
            record.update(state="finalizing", step="captions_insert_started", updated_at_utc=now_iso())
            save_checkpoint(checkpoint, record)
            response = youtube.captions().insert(part="snippet",
                body={"snippet": {"videoId": video_id, "language": "en", "name": "English", "isDraft": False}},
                media_body=media_factory(release.package_root / "subtitles.srt", "application/x-subrip")).execute(num_retries=0)
            caption_id = response.get("id")
            require(valid_caption_id(caption_id), "caption_response_id_missing")
            record.update(captions_uploaded=True, caption_id=caption_id, step="captions_insert_completed")
            save_checkpoint(checkpoint, record)
        require(utc(release.publish_at_utc) > datetime.now(timezone.utc), "approved_publish_time_no_longer_future")
        latest = video_record(youtube, video_id)
        verify_remote_metadata(latest, release)
        latest_status = latest.get("status", {})
        require(latest_status.get("privacyStatus") == "private", "existing_video_must_remain_private")
        latest_publish = latest_status.get("publishAt")
        scheduled_matches = latest_publish is not None and utc(latest_publish) == utc(release.publish_at_utc)
        require(latest_publish is None or scheduled_matches, "unexpected_existing_schedule")
        if not scheduled_matches:
            record.update(state="finalizing", step="schedule_update_started", updated_at_utc=now_iso())
            save_checkpoint(checkpoint, record)
            # videos.update resets several omitted writable status properties.
            # Preserve the current flags rather than disabling embedding/stats.
            require(all(k in latest_status for k in ("embeddable", "publicStatsViewable", "license")), "writable_status_flags_missing")
            next_status = {k: latest_status[k] for k in
                           ("embeddable", "publicStatsViewable", "license", "containsSyntheticMedia")
                           if k in latest_status}
            next_status.update(privacyStatus="private", publishAt=release.publish_at_utc,
                               selfDeclaredMadeForKids=False)
            youtube.videos().update(part="status", body={"id": video_id,
                "status": next_status}).execute(num_retries=0)
        actual = None
        actual_status = {}
        for _attempt in range(6):
            actual = video_record(youtube, video_id)
            actual_status = actual.get("status", {})
            if actual_status.get("publishAt") is not None:
                break
            import time as _time
            _time.sleep(3)
        verify_remote_metadata(actual, release)
        actual_publish = actual_status.get("publishAt")
        require(actual_status.get("privacyStatus") == "private" and actual_publish is not None and utc(actual_publish) == utc(release.publish_at_utc), "schedule_readback_mismatch")
        captions = youtube.captions().list(part="snippet", videoId=video_id).execute(num_retries=0).get("items", [])
        require(any(c.get("id") == record["caption_id"] and c.get("snippet", {}).get("language") == "en" and c.get("snippet", {}).get("isDraft") is False and c.get("snippet", {}).get("status") != "failed" for c in captions), "caption_readback_mismatch")
        record.update(state="scheduled", step="schedule_readback_verified", schedule_verified=True,
                      verified_at_utc=now_iso(), watch_url=f"https://www.youtube.com/watch?v={video_id}",
                      studio_url=f"https://studio.youtube.com/video/{video_id}/edit")
        save_checkpoint(checkpoint, record)
        return record
    except BaseException:
        record.update(state="finalize_outcome_unknown", failure_category="finalization_incomplete", updated_at_utc=now_iso())
        save_checkpoint(checkpoint, record)
        raise


@contextlib.contextmanager
def quiet_external_operations():
    previous_logging = logging.root.manager.disable
    previous_timeout = socket.getdefaulttimeout()
    try:
        logging.disable(logging.CRITICAL)
        socket.setdefaulttimeout(120)
        with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink), warnings.catch_warnings():
            warnings.simplefilter("ignore")
            yield
    finally:
        logging.disable(previous_logging)
        socket.setdefaulttimeout(previous_timeout)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("validate", "upload-private", "finalize"))
    for name in ("request", "review", "package-root", "checkpoint"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("source-artifact-id", "source-run-id", "source-run-attempt", "source-artifact-digest", "expected-channel"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--category-id", type=int, required=True)
    parser.add_argument("--confirm-approved", action="store_true")
    parser.add_argument("--intent", type=Path)
    parser.add_argument("--intent-artifact-id")
    args = parser.parse_args()
    try:
        with quiet_external_operations():
            completed = args.phase == "finalize" and args.checkpoint.is_file() and load_json(args.checkpoint).get("state") == "scheduled"
            release = validate_release(args.request, args.review, args.package_root,
                source_artifact_id=args.source_artifact_id, source_run_id=args.source_run_id,
                source_run_attempt=args.source_run_attempt, source_artifact_digest=args.source_artifact_digest,
                expected_channel=args.expected_channel, category_id=args.category_id,
                confirm_approved=args.confirm_approved, require_future=not completed)
            if args.phase == "validate":
                result = {"status": "validated", "episode_id": release.episode_id,
                          "request_sha256": release.request_sha256, "video_sha256": release.files["final.mp4"],
                          "source_artifact_id": release.source_artifact["id"], "upload_performed": False}
            elif args.phase == "upload-private":
                require(args.intent is not None and args.intent_artifact_id is not None, "durable_intent_arguments_required")
                intent = validate_intent(release, args.intent, args.intent_artifact_id)
                record = upload_private(release, args.checkpoint, intent)
                result = {"status": record["state"], "episode_id": release.episode_id,
                          "video_id": record["video_id"], "schedule_verified": False}
            else:
                record = finalize(release, args.checkpoint)
                result = {"status": record["state"], "episode_id": release.episode_id,
                          "video_id": record["video_id"], "schedule_verified": record["schedule_verified"],
                          "publish_at_utc": record["publish_at_utc"]}
        print(json.dumps(result))
        return 0
    except Exception as exc:
        category = str(exc) if isinstance(exc, GateError) and re.fullmatch(r"[a-z0-9_]+", str(exc)) else "publication_failed_inspect_checkpoint"
        print(json.dumps({"status": "blocked", "phase": args.phase, "failure_category": category}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
