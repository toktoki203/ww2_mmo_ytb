#!/usr/bin/env python3
"""Validate and ingest locally downloaded Drive scene PNGs without altering originals.

Drive listing/downloading is an upstream connector operation. This tool never fetches
URLs or handles credentials. A partial ingest is allowed and is never visual QA approval.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
from urllib.parse import urlsplit, urlunsplit

import numpy as np
from PIL import Image, UnidentifiedImageError

WIDTH, HEIGHT = 1920, 1080
NAMES = [f"scene_{n:02d}.png" for n in range(1, 13)]
SCENE_LIKE = re.compile(r"^scene[_ -]?\d", re.IGNORECASE)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def image_info(path: Path, *, output: bool = False) -> dict:
    if path.is_symlink():
        raise ValueError(f"Symlink image is not accepted: {path.name}")
    try:
        with Image.open(path) as im:
            if im.format != "PNG":
                raise ValueError(f"{path.name}: expected PNG bytes, found {im.format}")
            im.verify()
        with Image.open(path) as im:
            im.load()
            if getattr(im, "n_frames", 1) != 1:
                raise ValueError(f"{path.name}: animated images are not accepted")
            width, height = im.size
            if width < WIDTH or height < HEIGHT:
                raise ValueError(f"{path.name}: low resolution {width}x{height}; minimum 1920x1080, no upscaling")
            if "A" in im.getbands() and im.getchannel("A").getextrema() != (255, 255):
                raise ValueError(f"{path.name}: transparent pixels require an explicit approved background")
            if im.info.get("transparency") is not None:
                raise ValueError(f"{path.name}: transparency is not accepted for full-frame scenes")
            rgb = np.asarray(im.convert("RGB"), dtype=np.int16)
            chroma = int(np.max(rgb.max(axis=2) - rgb.min(axis=2)))
            info = {"width": width, "height": height, "mode": im.mode,
                    "max_rgb_channel_spread": chroma, "strict_grayscale": chroma == 0,
                    "exact_16_9": width * 9 == height * 16}
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError(f"{path.name}: invalid or unsafe image ({type(exc).__name__})") from exc
    if output and ((width, height) != (WIDTH, HEIGHT) or chroma):
        raise ValueError(f"{path.name}: output must be exact 1920x1080 with R=G=B")
    return info


def load_expected(episode: Path) -> list[str]:
    spec_path = episode / "04_visuals" / "scenes_spec.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    entries = spec if isinstance(spec, list) else spec.get("scenes", [])
    names = [item.get("filename") for item in entries]
    if len(names) != len(set(names)):
        raise ValueError("scenes_spec.json contains duplicate filenames")
    if sorted(names) != NAMES:
        raise ValueError("scenes_spec.json must define exactly scene_01.png through scene_12.png")
    for item in entries:
        scene_id = item.get("id", item.get("scene_id"))
        if scene_id != Path(item["filename"]).stem:
            raise ValueError(f"Mismatched scene ID and filename: {item['filename']}")
    return NAMES.copy()


def safe_drive_url(value: object) -> str | None:
    """Keep an observed canonical Drive file path, never a bearer/download URL."""
    if not isinstance(value, str):
        return None
    parsed = urlsplit(value)
    if parsed.scheme != "https" or parsed.netloc != "drive.google.com":
        return None
    if not re.fullmatch(r"/file/d/[A-Za-z0-9_-]+(?:/(?:view|edit|preview))?/?", parsed.path):
        return None
    return urlunsplit(("https", "drive.google.com", parsed.path, "", ""))


def load_inventory(path: Path | None, expected: list[str]) -> dict[str, dict]:
    if path is None:
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    # Accept an extracted Drive `files`/`results` array or its connector envelope.
    for _ in range(3):
        if isinstance(data, dict) and "structuredContent" in data:
            data = data["structuredContent"]
        else:
            break
    rows = data if isinstance(data, list) else data.get("files", data.get("results"))
    if not isinstance(rows, list):
        raise ValueError("Inventory must contain a list of observed Drive files")
    result: dict[str, dict] = {}
    seen_ids: dict[str, str] = {}
    for row in rows:
        name = row.get("name", row.get("title", row.get("file_name")))
        if name not in expected:
            if isinstance(name, str) and SCENE_LIKE.match(name):
                raise ValueError(f"Noncanonical or duplicate scene filename in Drive inventory: {name}")
            continue
        if name in result:
            raise ValueError(f"Duplicate Drive scene mapping: {name}")
        file_id = row.get("id", row.get("file_id", row.get("drive_file_id")))
        if not isinstance(file_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", file_id):
            raise ValueError(f"Missing/invalid observed Drive file ID for {name}")
        if file_id in seen_ids:
            raise ValueError(f"Drive ID maps to multiple scenes: {name} and {seen_ids[file_id]}")
        seen_ids[file_id] = name
        observed_url = safe_drive_url(row.get("url", row.get("display_url")))
        if observed_url and urlsplit(observed_url).path.split("/")[3] != file_id:
            raise ValueError(f"Drive URL does not match the observed file ID for {name}")
        result[name] = {"provider": "google_drive", "name": name, "file_id": file_id,
                        "url": observed_url}
    return result


def collect_incoming(directory: Path | None, expected: list[str]) -> dict[str, Path]:
    if directory is None:
        return {}
    if not directory.is_dir():
        raise ValueError(f"Incoming directory does not exist: {directory}")
    result = {}
    for path in sorted(directory.iterdir()):
        if path.name in expected:
            if not path.is_file() or path.is_symlink():
                raise ValueError(f"Expected a regular scene PNG: {path.name}")
            result[path.name] = path
        elif SCENE_LIKE.match(path.name):
            raise ValueError(f"Noncanonical or duplicate scene filename in incoming directory: {path.name}")
    return result


def prepare_image(src: Path, tmp_dst: Path, source_info: dict) -> str:
    if source_info["strict_grayscale"] and (source_info["width"], source_info["height"]) == (WIDTH, HEIGHT):
        shutil.copyfile(src, tmp_dst)
        return "copied_unchanged"
    # Normalize channels and framing only. The legacy normalizer also adds aging
    # and may misidentify full-bleed artwork as borders, so do not apply that effect
    # repeatedly to user-supplied art. Border/content review remains a manual gate.
    with Image.open(src) as im:
        width, height = im.size
        # Enforce an integer-exact 16:9 cover crop before downscaling.
        factor = min(width // 16, height // 9)
        crop_w, crop_h = 16 * factor, 9 * factor
        if crop_w < WIDTH or crop_h < HEIGHT:
            raise ValueError(f"{src.name}: normalization crop leaves {crop_w}x{crop_h}; refusing upscaling")
        left, top = (width - crop_w) // 2, (height - crop_h) // 2
        gray = im.convert("L").crop((left, top, left + crop_w, top + crop_h))
        if gray.size != (WIDTH, HEIGHT):
            gray = gray.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
        Image.merge("RGB", (gray, gray, gray)).save(tmp_dst, format="PNG", optimize=True)
    return "grayscale_cover_crop_downscale"


def ingest(args: argparse.Namespace) -> dict:
    episode = args.episode_dir.resolve()
    visuals = episode / "04_visuals"
    expected = load_expected(episode)
    if args.incoming_dir and args.incoming_dir.resolve() == visuals.resolve():
        raise ValueError("Incoming originals must be in a separate directory from 04_visuals")
    inventory = load_inventory(args.inventory, expected)
    sources = collect_incoming(args.incoming_dir, expected)
    if args.inventory:
        absent = sorted(set(sources) - set(inventory))
        if absent:
            raise ValueError("Incoming scenes missing from supplied Drive inventory: " + ", ".join(absent))
    manifest_path = visuals / "drive_ingest_manifest.json"
    prior = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    records = dict(prior.get("assets", {}))
    actions, staged, errors = [], {}, []
    dry_run = args.dry_run or args.inventory_only

    with tempfile.TemporaryDirectory(prefix="ww2_drive_ingest_") as scratch:
        for name, src in sources.items():
            try:
                source_info = image_info(src)
                input_hash = sha256(src)
                dst = visuals / name
                old = records.get(name, {})
                if (old.get("input_sha256") == input_hash and dst.is_file()
                        and old.get("output_sha256") == sha256(dst)):
                    image_info(dst, output=True)
                    actions.append({"scene": name, "action": "unchanged", "input_sha256": input_hash,
                                    "output_sha256": old["output_sha256"]})
                    continue
                temp_path = Path(scratch) / name
                action = prepare_image(src, temp_path, source_info)
                output_info = image_info(temp_path, output=True)
                output_hash = sha256(temp_path)
                provenance = inventory.get(name, {"provider": "local", "name": name})
                record = {"scene_id": Path(name).stem, "input_name": name,
                          "input_sha256": input_hash, "output_sha256": output_hash,
                          "source": provenance, "input": source_info, "output": output_info,
                          "operation": action, "ingested_at": datetime.now(timezone.utc).isoformat(),
                          "visual_review": "not_performed_by_ingestion"}
                records[name] = record
                staged[name] = temp_path
                actions.append({"scene": name, "action": action, "input_sha256": input_hash,
                                "output_sha256": output_hash})
            except (ValueError, OSError) as exc:
                errors.append(str(exc))

        available = []
        for name in expected:
            path = staged.get(name, visuals / name)
            if not path.exists():
                continue
            try:
                image_info(path, output=True)
                if name in records and records[name].get("output_sha256") != sha256(path):
                    raise ValueError(f"{name}: existing output hash differs from ingestion manifest")
                available.append(name)
            except (ValueError, OSError) as exc:
                errors.append(str(exc))
        missing = [name for name in expected if name not in available]
        report = {"episode": episode.name, "dry_run": dry_run, "expected_count": len(expected),
                  "incoming_count": len(sources), "available_count": len(available),
                  "missing_scenes": missing, "actions": actions, "errors": errors,
                  "complete_inventory": not missing and not errors,
                  "full_visual_qa_passed": False,
                  "visual_qa_status": "manual_content_review_required",
                  "changed": False}
        # A malformed incoming image invalidates the whole batch; no partial writes.
        if errors or dry_run:
            return report
        new_manifest = {"schema_version": 1, "episode": episode.name,
                        "expected_scenes": expected, "assets": records,
                        "complete_inventory": not missing, "missing_scenes": missing,
                        "full_visual_qa_passed": False,
                        "visual_qa_status": "manual_content_review_required"}
        serialized = json.dumps(new_manifest, ensure_ascii=False, indent=2) + "\n"
        manifest_changed = not manifest_path.exists() or manifest_path.read_text(encoding="utf-8") != serialized
        if staged or manifest_changed:
            committed = []
            try:
                visuals.mkdir(parents=True, exist_ok=True)
                for name, temp_path in staged.items():
                    # Destination-local staging makes each replacement atomic even
                    # across filesystems. Report any I/O failure after partial writes.
                    dst_tmp = visuals / (name + ".ingest-tmp")
                    shutil.copyfile(temp_path, dst_tmp)
                    dst_tmp.replace(visuals / name)
                    committed.append(name)
                    report["changed"] = True
                if manifest_changed:
                    m_tmp = manifest_path.with_suffix(".json.ingest-tmp")
                    m_tmp.write_text(serialized, encoding="utf-8")
                    m_tmp.replace(manifest_path)
                    report["changed"] = True
            except OSError as exc:
                report["errors"].append(f"Write failed ({type(exc).__name__}); inspect committed_scenes before retrying")
                report["complete_inventory"] = False
                report["committed_scenes"] = committed
        return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episode-dir", type=Path, required=True)
    parser.add_argument("--incoming-dir", type=Path, help="Local directory of original scene PNGs downloaded upstream")
    parser.add_argument("--inventory", type=Path, help="Optional observed Drive files JSON; only canonical provenance is retained")
    parser.add_argument("--dry-run", action="store_true", help="Validate and report without changing episode files")
    parser.add_argument("--inventory-only", action="store_true", help="Report existing/incoming completeness without writes")
    parser.add_argument("--require-complete", action="store_true", help="Exit 2 when any of the 12 scenes is missing")
    args = parser.parse_args()
    if args.incoming_dir is None and not (args.inventory_only or args.dry_run):
        parser.error("--incoming-dir is required unless using --inventory-only or --dry-run")
    try:
        report = ingest(args)
    except (ValueError, OSError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(json.dumps({"errors": [str(exc)], "changed": False, "full_visual_qa_passed": False}, indent=2))
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 2 if report["errors"] or (args.require_complete and not report["complete_inventory"]) else 0


if __name__ == "__main__":
    sys.exit(main())
