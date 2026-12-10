#!/usr/bin/env python3
"""Scaffold a standardized WW2 Documentary V3.0 episode workspace and update EPISODE_REGISTRY.json."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
REGISTRY_PATH = REPO_ROOT / "EPISODE_REGISTRY.json"
EPISODES_DIR = REPO_ROOT / "episodes"

SUBDIRS = [
    "00_brief",
    "01_research",
    "02_script",
    "03_audio",
    "04_visuals",
    "05_timeline",
    "06_video",
    "07_thumbnail",
    "08_metadata",
    "09_quality_control",
]


def slugify(text: str, max_len: int = 48) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_")
    return cleaned[:max_len].rstrip("_") or "Episode"


def load_registry() -> dict:
    if REGISTRY_PATH.exists():
        return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    return {
        "schema_version": "3.0",
        "channel": "WW2 Documentary (Untold Stories of World War II)",
        "episodes": [],
    }


def save_registry(data: dict) -> None:
    REGISTRY_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def scaffold_episode(episode_id: str, title: str, slug: str | None = None, force: bool = False) -> Path:
    episode_id = episode_id.strip().upper()
    folder_slug = slug or slugify(title)
    ep_dir = EPISODES_DIR / f"{episode_id}_{folder_slug}"

    registry = load_registry()
    for ep in registry.get("episodes", []):
        if ep.get("episode_id", "").upper() == episode_id and not force:
            print(f"[INFO] Episode {episode_id} already registered at: {ep.get('path')}")
            return REPO_ROOT / ep["path"]

    for sub in SUBDIRS:
        (ep_dir / sub).mkdir(parents=True, exist_ok=True)

    now_iso = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()

    brief_path = ep_dir / "00_brief" / "episode_brief.md"
    if not brief_path.exists():
        brief_path.write_text(
            f"# {episode_id} — {title}\n\n"
            f"- **Episode ID:** {episode_id}\n"
            f"- **Working Title:** {title}\n"
            f"- **Created (UTC):** {now_iso}\n"
            f"- **Voice:** Vbee English — Brian\n"
            f"- **Visual Style:** Pure Black-and-White Monochrome Vintage Ink Engraving / Copperplate Etching (16:9, no sepia/yellow/brown tint)\n"
            f"- **Target Spec:** 1920x1080, 30 FPS, H.264 `yuv420p`, AAC, `+faststart`, burned-in English subtitles + separate SRT\n"
            f"- **Publishing Target:** YouTube channel `know_about_history` (strictly after explicit user approval)\n",
            encoding="utf-8",
        )

    status_path = ep_dir / "00_brief" / "production_status.json"
    if not status_path.exists():
        status = {
            "episode_id": episode_id,
            "title": title,
            "updated_at_utc": now_iso,
            "stages": {
                "competitor_research": "pending",
                "historical_research": "pending",
                "fact_check": "pending",
                "scriptwriting": "pending",
                "script_qc": "pending",
                "audio_generation_or_intake": "pending",
                "audio_qc": "pending",
                "subtitle_alignment": "pending",
                "storyboard_and_visuals": "pending",
                "video_render_preview": "pending",
                "video_render_final": "pending",
                "thumbnail_and_metadata": "pending",
                "final_qc": "pending",
                "user_approval": "pending",
                "youtube_upload": "pending",
            },
            "youtube_target_channel": "know_about_history",
            "blockers": [],
        }
        status_path.write_text(json.dumps(status, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    fact_check_path = ep_dir / "01_research" / "fact_check.md"
    if not fact_check_path.exists():
        fact_check_path.write_text(
            f"# Fact-Check Verification Table — {episode_id}\n\n"
            "| # | Claim | Primary / Verified Source | Date / Period | Scope | Confidence | Conflicting Evidence / Limits |\n"
            "| :-: | --- | --- | --- | --- | --- | --- |\n",
            encoding="utf-8",
        )

    manifest_path = ep_dir / "04_visuals" / "asset_manifest.json"
    if not manifest_path.exists():
        manifest = {
            "episode_id": episode_id,
            "style": "Pure Black-and-White Monochrome Vintage Ink Engraving / Traditional Copperplate Etching",
            "color_policy": "pure_bw_monochrome_no_sepia",
            "assets": [],
        }
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    rev_log_path = ep_dir / "09_quality_control" / "revision_log.md"
    if not rev_log_path.exists():
        rev_log_path.write_text(
            f"# Revision Log — {episode_id}\n\n"
            f"- **{now_iso}**: Episode directory initialized via `pipeline/init_episode.py`.\n",
            encoding="utf-8",
        )

    rel_path = str(ep_dir.relative_to(REPO_ROOT))
    existing = [e for e in registry.get("episodes", []) if e.get("episode_id", "").upper() == episode_id]
    record = {
        "episode_id": episode_id,
        "title": title,
        "path": rel_path,
        "status": "initialized",
        "created_at_utc": now_iso,
    }
    if existing:
        registry["episodes"] = [record if e.get("episode_id", "").upper() == episode_id else e for e in registry["episodes"]]
    else:
        registry.setdefault("episodes", []).append(record)
    save_registry(registry)

    print(f"[OK] Scaffolded episode workspace: {ep_dir}")
    return ep_dir


def main() -> int:
    parser = argparse.ArgumentParser(description="Initialize a WW2 Documentary V3.0 episode directory.")
    parser.add_argument("--id", required=True, help="Episode ID, e.g. WW2-006")
    parser.add_argument("--title", required=True, help="Primary English working title")
    parser.add_argument("--slug", default=None, help="Optional custom folder slug")
    parser.add_argument("--force", action="store_true", help="Re-register even if ID already exists")
    args = parser.parse_args()
    scaffold_episode(args.id, args.title, args.slug, args.force)
    return 0


if __name__ == "__main__":
    sys.exit(main())
