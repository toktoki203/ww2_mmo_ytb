#!/usr/bin/env python3
"""Generate individual 16:9 WW2 historical engraving illustrations via Google Gemini Image API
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
import normalize_visual

DEFAULT_KEY_FILE = Path.home() / ".config" / "ww2_mmo_ytb" / "gemini_api_key"
DEFAULT_MODEL = "gemini-3.1-flash-image-preview"

MASTER_PROMPT_TEMPLATE = """Create a single landscape historical illustration for a World War II documentary.

SCENE DESCRIPTION:
{scene_description}

ART STYLE:
Authentic vintage historical ink engraving, traditional copperplate etching, intricate hand-drawn cross-hatching, fine stippling, delicate pen-and-ink linework, realistic human anatomy, atmospheric historical illustration, inspired by antique military history books and early twentieth-century illustrated newspapers.

COLOR AND TEXTURE:
Pure black-and-white monochrome grayscale, neutral gray tones, subtle aged-paper texture, natural ink imperfections, restrained contrast, soft atmospheric depth, detailed foreground and gently faded distant background.

COMPOSITION:
Cinematic landscape composition, clear focal subject, natural perspective, historically appropriate clothing and equipment, balanced foreground, middle ground and background. Leave sufficient framing space for slow camera movement and cropping.

OUTPUT:
One independent full-frame 16:9 illustration. No collage, no storyboard grid, no borders, no captions, no subtitles, no logos, no watermark.

AVOID:
Sepia, yellow tint, brown tint, modern digital painting, photorealistic photography, 3D rendering, anime, cartoon, glossy surfaces, excessive sharpness, exaggerated facial expressions, anatomical errors, modern objects, fabricated archival markings and graphic violence."""


def load_api_key() -> str:
    env_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if env_key:
        return env_key
    if DEFAULT_KEY_FILE.exists():
        return DEFAULT_KEY_FILE.read_text(encoding="utf-8").strip()
    raise RuntimeError(f"Missing GEMINI_API_KEY env var or {DEFAULT_KEY_FILE}")


def generate_scene(scene_description: str, out_png: Path, model: str = DEFAULT_MODEL, normalize: bool = True) -> dict:
    key = load_api_key()
    prompt = MASTER_PROMPT_TEMPLATE.format(scene_description=scene_description.strip())
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseModalities": ["IMAGE"],
            "imageConfig": {"aspectRatio": "16:9"},
        },
    }
    resp = requests.post(url, params={"key": key}, json=payload, timeout=120)
    if resp.status_code != 200:
        raise RuntimeError(f"Gemini Image API HTTP {resp.status_code}: {resp.text[:500]}")

    data = resp.json()
    img_bytes = None
    mime = "image/png"
    for cand in data.get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            if "inlineData" in part:
                img_bytes = base64.b64decode(part["inlineData"]["data"])
                mime = part["inlineData"].get("mimeType", "image/png")
                break
        if img_bytes:
            break
    if not img_bytes:
        raise RuntimeError(f"No inlineData image returned by model {model}")

    ext = ".jpg" if "jpeg" in mime else ".png"
    with tempfile.TemporaryDirectory(prefix="ww2_gem_img_") as tmp:
        raw_path = Path(tmp) / f"raw{ext}"
        raw_path.write_bytes(img_bytes)
        if normalize:
            return normalize_visual.normalize_visual(raw_path, out_png)
        out_png.parent.mkdir(parents=True, exist_ok=True)
        out_png.write_bytes(img_bytes)
        return {"output": str(out_png), "normalized": False}


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a pure B&W WW2 documentary scene via Gemini Image API.")
    parser.add_argument("--scene", required=True, help="Historically verified SCENE DESCRIPTION")
    parser.add_argument("--out", type=Path, required=True, help="Output PNG path")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--no-normalize", action="store_true")
    args = parser.parse_args()
    info = generate_scene(args.scene, args.out, model=args.model, normalize=not args.no_normalize)
    print(info)
    return 0


if __name__ == "__main__":
    sys.exit(main())
