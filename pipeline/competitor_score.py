#!/usr/bin/env python3
"""Competitor Outlier Score & 100-Point WW2 Topic Discovery Rubric Calculator."""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

WEIGHTS = {
    "evidence": 30,
    "curiosity": 25,
    "long_form_depth": 20,
    "english_relevance": 10,
    "visual_feasibility": 10,
    "originality": 5,
}


def score_topic(scores: dict[str, float], has_credible_evidence: bool = True) -> dict:
    total = 0.0
    breakdown = {}
    for key, max_pts in WEIGHTS.items():
        val = float(scores.get(key, 0.0))
        if val < 0 or val > max_pts:
            raise ValueError(f"Criterion '{key}' must be between 0 and {max_pts} (got {val}).")
        breakdown[key] = {"score": val, "max": max_pts}
        total += val

    if not has_credible_evidence or float(scores.get("evidence", 0.0)) <= 0:
        decision = "REJECT (No credible historical evidence)"
    elif total >= 85:
        decision = "PRIORITY_PRODUCTION"
    elif total >= 70:
        decision = "FURTHER_RESEARCH"
    else:
        decision = "REJECT_OR_REANGLE"

    return {
        "total_score": round(total, 2),
        "max_score": 100,
        "decision": decision,
        "breakdown": breakdown,
        "note": "Editorial prioritization rubric, not a viral prediction model.",
    }


def compute_outliers(videos: list[dict]) -> list[dict]:
    """Compute Outlier Score and Views Per Day from public video metrics."""
    view_counts = [float(v["views"]) for v in videos if v.get("views") is not None]
    if not view_counts:
        return []
    median_views = statistics.median(view_counts)
    results = []
    for v in videos:
        views = float(v["views"])
        age_days = max(1.0, float(v["age_days"]))
        outlier = views / median_views if median_views > 0 else 0.0
        vpd = views / age_days
        results.append(
            {
                **v,
                "median_comparable_views": round(median_views, 1),
                "outlier_score": round(outlier, 2),
                "views_per_day": round(vpd, 1),
            }
        )
    results.sort(key=lambda x: x["outlier_score"], reverse=True)
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="WW2 Competitor Outlier & Topic Scoring CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_topic = sub.add_parser("topic", help="Score a documentary topic on the 100-point rubric")
    p_topic.add_argument("--evidence", type=float, required=True, help="0..30")
    p_topic.add_argument("--curiosity", type=float, required=True, help="0..25")
    p_topic.add_argument("--long-form-depth", type=float, required=True, help="0..20")
    p_topic.add_argument("--english-relevance", type=float, required=True, help="0..10")
    p_topic.add_argument("--visual-feasibility", type=float, required=True, help="0..10")
    p_topic.add_argument("--originality", type=float, required=True, help="0..5")
    p_topic.add_argument("--no-credible-evidence", action="store_true")

    p_out = sub.add_parser("outliers", help="Compute Outlier Score & Views/Day from a JSON array of videos")
    p_out.add_argument("input_json", type=Path, help="Path to JSON file containing [{title, views, age_days, ...}]")

    args = parser.parse_args()
    if args.cmd == "topic":
        res = score_topic(
            {
                "evidence": args.evidence,
                "curiosity": args.curiosity,
                "long_form_depth": args.long_form_depth,
                "english_relevance": args.english_relevance,
                "visual_feasibility": args.visual_feasibility,
                "originality": args.originality,
            },
            has_credible_evidence=not args.no_credible_evidence,
        )
        print(json.dumps(res, indent=2))
    elif args.cmd == "outliers":
        data = json.loads(args.input_json.read_text(encoding="utf-8"))
        res = compute_outliers(data)
        print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
