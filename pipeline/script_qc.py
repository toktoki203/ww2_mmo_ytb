#!/usr/bin/env python3
"""Quality Control linter for Vbee-ready WW2 documentary narration.txt scripts."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SLOP_PATTERNS = [
    (r"\blittle did they know\b", "AI-slop cliché: 'little did they know'"),
    (r"\bwhat happened next changed everything\b", "AI-slop cliché: 'what happened next changed everything'"),
    (r"\bin the annals of history\b", "AI-slop cliché: 'in the annals of history'"),
    (r"\bthis was not just a story of\b", "AI-slop cliché: 'this was not just a story of'"),
    (r"\bimagine a world where\b", "AI-slop cliché: 'imagine a world where'"),
    (r"\bfar more shocking\b", "AI-slop cliché: 'far more shocking'"),
    (r"\blet['’]s explore\b|\blet us explore\b|\blet['’]s dive in\b", "Generic narrator prompt ('let's explore/dive in')"),
]

IT_WASNT_PATTERN = re.compile(r"\bIt wasn['’]t [^.\n]{2,60}\.\s+It was\b", re.IGNORECASE)


def audit_script(path: Path, min_chars: int = 20000) -> dict:
    text = path.read_text(encoding="utf-8")
    char_count = len(text)
    char_no_ws = len(re.sub(r"\s+", "", text))
    words = re.findall(r"[A-Za-z0-9]+(?:['’\-][A-Za-z0-9]+)*", text)
    word_count = len(words)
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]

    est_minutes = {
        "at_140_wpm": round(word_count / 140.0, 2),
        "at_148_wpm": round(word_count / 148.0, 2),
        "at_155_wpm": round(word_count / 155.0, 2),
    }

    errors: list[str] = []
    warnings: list[str] = []

    if char_count < min_chars:
        errors.append(f"Character count {char_count:,} is below minimum {min_chars:,}.")

    # Forbidden production / markup artifacts in TTS narration.txt
    if re.search(r"^\s*#{1,6}\s+", text, re.MULTILINE):
        errors.append("Markdown headings (#) found inside narration.txt.")
    if re.search(r"\*\*|__|~~|`", text):
        errors.append("Markdown formatting characters (**, __, ~~, `) found inside narration.txt.")
    if re.search(r"https?://", text):
        errors.append("URL found inside narration.txt.")
    if re.search(r"\[[^\]]+\]", text):
        matches = re.findall(r"\[[^\]]+\]", text)[:5]
        errors.append(f"Bracketed annotations/cues found: {matches}")
    if re.search(r"\b\d{1,2}:\d{2}(?::\d{2})?\b", text):
        errors.append("Timestamp pattern (MM:SS or HH:MM:SS) found inside narration.txt.")
    if re.search(r"^\s*(ACT|CHAPTER|SCENE)\s+\d+", text, re.MULTILINE | re.IGNORECASE):
        errors.append("Unspoken Act/Chapter/Scene heading found inside narration.txt.")

    parens = re.findall(r"\([^)]+\)", text)
    if parens:
        warnings.append(f"Found {len(parens)} parenthetical expressions (limit for TTS clarity): {parens[:5]}")

    raw_years = re.findall(r"\b19[3-5]\d\b", text)
    if raw_years:
        warnings.append(
            f"Found {len(raw_years)} numeric WW2-era years (e.g. {raw_years[:5]}). "
            "Verify whether spoken English spelling ('nineteen forty-three') is preferred for Vbee Brian."
        )

    raw_nums = re.findall(r"\b\d[\d,\.]*\b", text)
    if len(raw_nums) > len(raw_years):
        warnings.append(
            f"Found {len(raw_nums)} numeric tokens total. Review important numbers/units for spoken TTS phrasing."
        )

    for pattern, desc in SLOP_PATTERNS:
        hits = re.findall(pattern, text, re.IGNORECASE)
        if hits:
            warnings.append(f"{desc} ({len(hits)} occurrence(s))")

    it_wasnt_hits = IT_WASNT_PATTERN.findall(text)
    if len(it_wasnt_hits) >= 2:
        warnings.append(f"Repeated 'It wasn't X. It was Y.' structure detected ({len(it_wasnt_hits)} times).")

    em_dashes = text.count("—") + text.count("--")
    if paragraphs and (em_dashes / max(1, len(paragraphs))) > 1.5:
        warnings.append(f"High em-dash density ({em_dashes} across {len(paragraphs)} paragraphs).")

    status = "PASS" if not errors else "FAIL"
    return {
        "file": str(path),
        "status": status,
        "character_count": char_count,
        "character_count_no_whitespace": char_no_ws,
        "word_count": word_count,
        "paragraph_count": len(paragraphs),
        "estimated_duration_minutes": est_minutes,
        "errors": errors,
        "warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run V3.0 Script QC on a Vbee narration.txt file.")
    parser.add_argument("narration_file", type=Path)
    parser.add_argument("--min-chars", type=int, default=15000)
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args()

    result = audit_script(args.narration_file, min_chars=args.min_chars)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"Script QC: {result['status']} — {result['file']}")
        print(f"  Characters: {result['character_count']:,} (no whitespace: {result['character_count_no_whitespace']:,})")
        print(f"  Words:      {result['word_count']:,} across {result['paragraph_count']} paragraphs")
        est = result["estimated_duration_minutes"]
        print(f"  Est. Time:  {est['at_140_wpm']}m @140 WPM | {est['at_148_wpm']}m @148 WPM | {est['at_155_wpm']}m @155 WPM")
        if result["errors"]:
            print("  ERRORS:")
            for e in result["errors"]:
                print(f"    - {e}")
        if result["warnings"]:
            print("  WARNINGS:")
            for w in result["warnings"]:
                print(f"    - {w}")
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
