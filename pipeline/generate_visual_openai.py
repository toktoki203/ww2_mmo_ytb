#!/usr/bin/env python3
"""Generate individual 16:9 WW2 historical engraving illustrations via OpenAI Image API (gpt-image-1)
and automatically normalize them via pipeline/normalize_visual.py to strict pure B&W vintage monochrome.
"""

from __future__ import annotations

import argparse
import base64
import os
import sys
import tempfile
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate_visual_gemini
import normalize_visual

DEFAULT_KEY_FILE = Path.home() / ".config" / "ww2_mmo_ytb" / "openai_api_key"
DEFAULT_MODEL = "gpt-image-2.6-flare"


def load_api_key() -> str:
    env_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if env_key:
        return env_key
    if DEFAULT_KEY_FILE.exists():
        return DEFAULT_KEY_FILE.read_text(encoding="utf-8").strip()
    raise RuntimeError(f"Missing OPENAI_API_KEY env var or {DEFAULT_KEY_FILE}")


def generate_scene(
    scene_description: str,
    out_png: Path,
    model: str = DEFAULT_MODEL,
    quality: str = "medium",
    normalize: bool = True,
) -> dict:
    key = load_api_key()
    prompt = generate_visual_gemini.MASTER_PROMPT_TEMPLATE.format(scene_description=scene_description.strip())
    resp = requests.post(
        "https://api.openai.com/v1/images/generations",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={
            "model": model,
            "prompt": prompt,
            "size": "1536x1024",
            "quality": quality,
            "output_format": "png",
        },
        timeout=120,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"OpenAI Image API HTTP {resp.status_code}: {resp.text[:500]}")

    item = resp.json()["data"][0]
    if "b64_json" in item:
        img_bytes = base64.b64decode(item["b64_json"])
    elif "url" in item:
        img_bytes = requests.get(item["url"], timeout=60).content
    else:
        raise RuntimeError("OpenAI Image API returned neither b64_json nor url")

    with tempfile.TemporaryDirectory(prefix="ww2_oai_img_") as tmp:
        raw_path = Path(tmp) / "raw.png"
        raw_path.write_bytes(img_bytes)
        if normalize:
            return normalize_visual.normalize_visual(raw_path, out_png)
        out_png.parent.mkdir(parents=True, exist_ok=True)
        out_png.write_bytes(img_bytes)
        return {"output": str(out_png), "normalized": False}


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a pure B&W WW2 documentary scene via OpenAI Image API.")
    parser.add_argument("--scene", required=True, help="Historically verified SCENE DESCRIPTION")
    parser.add_argument("--out", type=Path, required=True, help="Output PNG path")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--quality", choices=["low", "medium", "high"], default="medium")
    parser.add_argument("--no-normalize", action="store_true")
    args = parser.parse_args()
    info = generate_scene(args.scene, args.out, model=args.model, quality=args.quality, normalize=not args.no_normalize)
    print(info)
    return 0


if __name__ == "__main__":
    sys.exit(main())
