#!/usr/bin/env python3
"""Batch-generate pure B&W WW2 copperplate engraving scenes via OpenAI Image API with concurrency,
retries, asset_manifest.json output, and a 4x3 visual QC contact sheet for mandatory visual inspection.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate_visual_openai


def generate_one(item: dict, out_dir: Path, quality: str, force: bool) -> dict:
    out_path = out_dir / item["filename"]
    if out_path.exists() and not force:
        return {"id": item["id"], "file": item["filename"], "status": "cached", "path": str(out_path)}

    last_err = ""
    for attempt in range(1, 4):
        try:
            info = generate_visual_openai.generate_scene(
                scene_description=item["prompt"],
                out_png=out_path,
                quality=quality,
                normalize=True,
            )
            return {
                "id": item["id"],
                "file": item["filename"],
                "status": "generated",
                "path": str(out_path),
                "max_rgb_chroma_diff": info.get("max_rgb_chroma_diff", 0),
                "size": info.get("size"),
            }
        except Exception as exc:
            last_err = str(exc)
            print(f"[WARN] {item['id']} attempt {attempt}/3 failed: {last_err}", file=sys.stderr, flush=True)
            time.sleep(3 * attempt)
    return {"id": item["id"], "file": item["filename"], "status": "failed", "error": last_err}


def build_contact_sheet(image_paths: list[Path], out_grid: Path, cols: int = 4) -> None:
    if not image_paths:
        return
    tw, th = 480, 270
    rows = (len(image_paths) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * tw, rows * th), (18, 18, 18))
    draw = ImageDraw.Draw(canvas)
    for idx, p in enumerate(image_paths):
        if not p.exists():
            continue
        im = Image.open(p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        r, c = divmod(idx, cols)
        canvas.paste(im, (c * tw, r * th))
        draw.rectangle((c * tw + 6, r * th + 6, c * tw + 110, r * th + 28), fill=(0, 0, 0))
        draw.text((c * tw + 12, r * th + 10), p.stem, fill=(255, 255, 255))
    out_grid.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_grid, "PNG")


def main() -> int:
    parser = argparse.ArgumentParser(description="Batch-generate pure B&W WW2 visuals + QC grid.")
    parser.add_argument("--spec", type=Path, required=True, help="JSON file with list of {id, filename, prompt}")
    parser.add_argument("--out-dir", type=Path, required=True, help="04_visuals directory")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--quality", choices=["low", "medium", "high"], default="medium")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    spec = json.loads(args.spec.read_text(encoding="utf-8"))
    items = spec["scenes"] if isinstance(spec, dict) else spec
    args.out_dir.mkdir(parents=True, exist_ok=True)

    results: list[dict] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(generate_one, item, args.out_dir, args.quality, args.force): item for item in items}
        for fut in concurrent.futures.as_completed(futs):
            res = fut.result()
            results.append(res)
            print(f"[{res['status'].upper()}] {res['id']} -> {res['file']}", flush=True)

    results.sort(key=lambda x: x["file"])
    manifest = {
        "provider": "openai",
        "model": generate_visual_openai.DEFAULT_MODEL,
        "quality": args.quality,
        "color_mode": "pure_monochrome_grayscale_R_eq_G_eq_B",
        "total": len(results),
        "failed": sum(1 for r in results if r["status"] == "failed"),
        "assets": results,
    }
    (args.out_dir / "asset_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # Build visual QC contact sheet in 09_quality_control/visuals_qc_grid.png
    qc_grid = args.out_dir.parent / "09_quality_control" / "visuals_qc_grid.png"
    build_contact_sheet([args.out_dir / item["filename"] for item in items], qc_grid)
    print(f"[OK] Manifest saved and QC grid written to {qc_grid} (failed={manifest['failed']})")
    return 1 if manifest["failed"] > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
