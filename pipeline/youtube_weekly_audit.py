#!/usr/bin/env python3
"""Hybrid Pro Weekly YouTube Studio & Analytics Audit Engine for @know_about_history.

Combines 3 data layers into one decision-ready Vietnamese executive report every Sunday:
  1. YouTube Data API v3 (public stats, velocity, duration, title DNA audit, channel top-hit benchmarks)
  2. YouTube Analytics API v2 (watch time, AVD, AVP%, 30s hook & drop-off retention curves,
     traffic sources Browse/Suggested/Search, Tier-1 geography, device mix, subs conversion)
  3. Optional YouTube Studio CSV & A/B drop-ins from analytics/studio_exports/
     (exact Impressions, Impressions CTR %, and Test & Compare watch-time share %)

Credentials (never committed to git):
  - Env var YOUTUBE_OAUTH_JSON (for GitHub Actions Sunday cron)
  - Local file ~/.config/ww2_mmo_ytb/youtube_token.json
"""

from __future__ import annotations

import argparse
import base64
import csv
import datetime as dt
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

ALL_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/youtube.force-ssl",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]
TOKEN_URI = "https://oauth2.googleapis.com/token"
AUTH_URI = "https://accounts.google.com/o/oauth2/v2/auth"
REDIRECT_URI = "http://localhost:8080/"
DEFAULT_TOKEN_FILE = Path.home() / ".config" / "ww2_mmo_ytb" / "youtube_token.json"
REPO_ROOT = Path(__file__).resolve().parent.parent
ANALYTICS_DIR = REPO_ROOT / "analytics"
WEEKLY_DIR = ANALYTICS_DIR / "weekly"
SNAPSHOT_DIR = ANALYTICS_DIR / "snapshots"
EXPORTS_DIR = ANALYTICS_DIR / "studio_exports"
TIER1_COUNTRIES = {"US", "GB", "CA", "AU", "NZ"}


def load_token_info(token_file: Path = DEFAULT_TOKEN_FILE) -> dict[str, Any]:
    raw = os.environ.get("YOUTUBE_OAUTH_JSON", "").strip()
    if raw:
        text = raw if raw.startswith("{") else base64.b64decode(raw).decode("utf-8")
        return json.loads(text)
    if token_file.exists():
        return json.loads(token_file.read_text(encoding="utf-8"))
    raise RuntimeError(f"No OAuth token found in YOUTUBE_OAUTH_JSON or {token_file}")


def load_credentials(token_file: Path = DEFAULT_TOKEN_FILE) -> tuple[Credentials, list[str]]:
    info = load_token_info(token_file)
    if not info.get("token_uri"):
        info["token_uri"] = TOKEN_URI
    granted_scopes = info.get("scopes") or []
    # Do not pass scopes wider than what the refresh token was granted, otherwise refresh fails
    creds = Credentials.from_authorized_user_info(info, scopes=granted_scopes or None)
    if not creds.valid:
        if creds.refresh_token:
            creds.refresh(Request())
        else:
            raise RuntimeError("OAuth credentials have no refresh_token; re-authorize first.")
    return creds, granted_scopes


def parse_iso8601_duration(dur: str) -> int:
    m = re.match(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", dur or "")
    if not m:
        return 0
    h, mi, s = (int(x) if x else 0 for x in m.groups())
    return h * 3600 + mi * 60 + s


def fmt_mmss(seconds: float) -> str:
    sec = max(0, int(round(seconds)))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def analyze_title_dna(title: str) -> dict[str, Any]:
    length = len(title)
    has_colon = ":" in title
    has_number = bool(re.search(r"\d", title))
    has_quote = ('"' in title) or ("“" in title)
    has_wiki_dash = bool(re.search(r"\s[—–-]\s*(Operation|The Story|The WWII|Part\s)", title, re.I))
    has_filler_tail = bool(re.search(r"(During WWII|in World War II|\(19\d\d\))$", title.strip(), re.I))
    issues = []
    if length > 68:
        issues.append(f"Quá dài ({length} ký tự > 68, dễ bị cắt trên mobile)")
    if has_wiki_dash:
        issues.append("Có đuôi kiểu Wikipedia (`— Operation / The Story`)")
    if has_filler_tail:
        issues.append("Có đuôi thừa (`During WWII` / năm ở cuối)")
    if not (has_colon or has_number or has_quote):
        issues.append("Thiếu móc câu Colon-Hook / con số / từ khóa trong ngoặc kép")

    score = 100
    score -= max(0, (length - 65) * 2)
    if has_wiki_dash:
        score -= 25
    if has_filler_tail:
        score -= 15
    if not has_colon:
        score -= 10
    if not (has_number or has_quote):
        score -= 10
    return {
        "length": length,
        "score": max(0, min(100, score)),
        "has_colon": has_colon,
        "has_number": has_number,
        "has_quote": has_quote,
        "issues": issues,
    }


def parse_float(val: Any) -> float | None:
    if val is None:
        return None
    s = str(val).strip().replace(",", "").replace("%", "")
    if not s or s in {"-", "--", "N/A", "nan"}:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def parse_studio_exports(exports_dir: Path) -> tuple[dict[str, dict[str, Any]], dict[str, Any], str | None]:
    """Parse latest YouTube Studio CSV (Impressions, CTR%) and optional ab_results.json."""
    csv_data: dict[str, dict[str, Any]] = {}
    csv_source: str | None = None
    ab_data: dict[str, Any] = {}

    if not exports_dir.exists():
        return csv_data, ab_data, csv_source

    csv_files = sorted(exports_dir.glob("*.csv"), key=lambda p: p.stat().st_mtime, reverse=True)
    if csv_files:
        latest = csv_files[0]
        csv_source = latest.name
        with latest.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames:
                headers = {h.strip().lower(): h for h in reader.fieldnames}

                def pick(*candidates: str) -> str | None:
                    for cand in candidates:
                        for low, orig in headers.items():
                            if cand in low:
                                return orig
                    return None

                col_id = pick("content", "video id", "nội dung", "id video")
                col_imp = pick("impressions", "số lượt hiển thị")
                # Careful: CTR header also contains "impressions" / "lượt hiển thị"
                col_ctr = pick("click-through rate", "ctr", "tỷ lệ nhấp")
                # Fix col_imp if it accidentally matched CTR column
                if col_imp and col_ctr and col_imp == col_ctr:
                    col_imp = None
                    for low, orig in headers.items():
                        if ("impressions" in low or "số lượt hiển thị" in low) and orig != col_ctr:
                            col_imp = orig
                            break
                col_views = pick("views", "lượt xem")
                col_avp = pick("average percentage viewed", "tỷ lệ phần trăm xem trung bình")
                col_avd = pick("average view duration", "thời lượng xem trung bình")

                for row in reader:
                    raw_id = (row.get(col_id) or "").strip() if col_id else ""
                    if not raw_id or raw_id.lower() in {"total", "tổng"}:
                        continue
                    # Extract 11-char YouTube video ID if URL or plain ID
                    m = re.search(r"([A-Za-z0-9_-]{11})", raw_id)
                    vid = m.group(1) if m else raw_id
                    csv_data[vid] = {
                        "impressions": parse_float(row.get(col_imp)) if col_imp else None,
                        "ctr_pct": parse_float(row.get(col_ctr)) if col_ctr else None,
                        "views_csv": parse_float(row.get(col_views)) if col_views else None,
                        "avp_csv": parse_float(row.get(col_avp)) if col_avp else None,
                        "avd_csv": (row.get(col_avd) or "").strip() if col_avd else None,
                    }

    ab_file = exports_dir / "ab_results.json"
    if ab_file.exists():
        try:
            ab_data = json.loads(ab_file.read_text(encoding="utf-8"))
        except Exception:
            ab_data = {}

    return csv_data, ab_data, csv_source


def fetch_analytics_data(
    creds: Credentials,
    granted_scopes: list[str],
    recent_video_ids: list[str],
    video_durations: dict[str, int],
    today: dt.date,
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "available": False,
        "error": None,
        "summary_7d": {},
        "summary_28d": {},
        "per_video": {},
        "traffic_sources_7d": [],
        "traffic_sources_28d": [],
        "traffic_per_video": {},
        "retention_per_video": {},
        "countries_28d": [],
        "devices_28d": [],
    }
    has_scope = any("yt-analytics.readonly" in s for s in granted_scopes)
    if not has_scope:
        result["error"] = (
            "OAuth token chưa có quyền `yt-analytics.readonly`. "
            "Chạy `python3 pipeline/youtube_weekly_audit.py auth-url` để cấp quyền 1 lần."
        )
        return result

    try:
        yta = build("youtubeAnalytics", "v2", credentials=creds, cache_discovery=False)
        end_str = today.isoformat()
        start_7 = (today - dt.timedelta(days=7)).isoformat()
        start_28 = (today - dt.timedelta(days=28)).isoformat()
        metrics_core = (
            "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,"
            "subscribersGained,subscribersLost,likes,comments,shares"
        )

        def row_to_dict(resp: dict[str, Any]) -> dict[str, Any]:
            cols = [c["name"] for c in resp.get("columnHeaders", [])]
            rows = resp.get("rows") or []
            if not rows:
                return {}
            return dict(zip(cols, rows[0]))

        r7 = yta.reports().query(
            ids="channel==MINE", startDate=start_7, endDate=end_str, metrics=metrics_core
        ).execute()
        r28 = yta.reports().query(
            ids="channel==MINE", startDate=start_28, endDate=end_str, metrics=metrics_core
        ).execute()
        result["summary_7d"] = row_to_dict(r7)
        result["summary_28d"] = row_to_dict(r28)

        # Traffic sources (7d & 28d)
        for key, sdate in [("traffic_sources_7d", start_7), ("traffic_sources_28d", start_28)]:
            rt = yta.reports().query(
                ids="channel==MINE",
                startDate=sdate,
                endDate=end_str,
                metrics="views,estimatedMinutesWatched",
                dimensions="insightTrafficSourceType",
                sort="-views",
            ).execute()
            cols = [c["name"] for c in rt.get("columnHeaders", [])]
            result[key] = [dict(zip(cols, r)) for r in (rt.get("rows") or [])]

        # Countries & devices (28d)
        rc = yta.reports().query(
            ids="channel==MINE",
            startDate=start_28,
            endDate=end_str,
            metrics="views,estimatedMinutesWatched",
            dimensions="country",
            sort="-views",
            maxResults=15,
        ).execute()
        cols = [c["name"] for c in rc.get("columnHeaders", [])]
        result["countries_28d"] = [dict(zip(cols, r)) for r in (rc.get("rows") or [])]

        rd = yta.reports().query(
            ids="channel==MINE",
            startDate=start_28,
            endDate=end_str,
            metrics="views,estimatedMinutesWatched",
            dimensions="deviceType",
            sort="-views",
        ).execute()
        cols = [c["name"] for c in rd.get("columnHeaders", [])]
        result["devices_28d"] = [dict(zip(cols, r)) for r in (rd.get("rows") or [])]

        # Per-video core metrics (last 28 days)
        if recent_video_ids:
            vid_filter = "video==" + ",".join(recent_video_ids[:50])
            rv = yta.reports().query(
                ids="channel==MINE",
                startDate=start_28,
                endDate=end_str,
                metrics=metrics_core,
                dimensions="video",
                filters=vid_filter,
            ).execute()
            cols = [c["name"] for c in rv.get("columnHeaders", [])]
            for row in rv.get("rows") or []:
                d = dict(zip(cols, row))
                result["per_video"][d["video"]] = d

            # Per-video retention curves & traffic sources for top 10 recent videos with views
            ranked_vids = sorted(
                recent_video_ids[:15],
                key=lambda v: result["per_video"].get(v, {}).get("views", 0),
                reverse=True,
            )
            for vid in ranked_vids[:10]:
                vviews = result["per_video"].get(vid, {}).get("views", 0)
                if vviews < 3:
                    continue
                try:
                    rtv = yta.reports().query(
                        ids="channel==MINE",
                        startDate=start_28,
                        endDate=end_str,
                        metrics="views,estimatedMinutesWatched",
                        dimensions="insightTrafficSourceType",
                        filters=f"video=={vid}",
                        sort="-views",
                    ).execute()
                    tcols = [c["name"] for c in rtv.get("columnHeaders", [])]
                    result["traffic_per_video"][vid] = [dict(zip(tcols, r)) for r in (rtv.get("rows") or [])]
                except HttpError:
                    pass

                try:
                    rr = yta.reports().query(
                        ids="channel==MINE",
                        startDate=start_28,
                        endDate=end_str,
                        metrics="audienceWatchRatio,relativeRetentionPerformance",
                        dimensions="elapsedVideoTimeRatio",
                        filters=f"video=={vid};audienceType==ORGANIC",
                    ).execute()
                    rows = rr.get("rows") or []
                    if rows:
                        dur = max(1, video_durations.get(vid, 1200))
                        target_30s = min(0.5, 30.0 / dur)
                        pts = [(float(r[0]), float(r[1]), float(r[2])) for r in rows]

                        def nearest(ratio: float) -> float:
                            return min(pts, key=lambda p: abs(p[0] - ratio))[1] * 100.0

                        # Steepest single-step drop after 2%
                        max_drop = 0.0
                        drop_at_ratio = 0.0
                        for i in range(1, len(pts)):
                            diff = (pts[i - 1][1] - pts[i][1]) * 100.0
                            if diff > max_drop:
                                max_drop = diff
                                drop_at_ratio = pts[i][0]
                        result["retention_per_video"][vid] = {
                            "ret_30s_pct": round(nearest(target_30s), 1),
                            "ret_25_pct": round(nearest(0.25), 1),
                            "ret_50_pct": round(nearest(0.50), 1),
                            "ret_75_pct": round(nearest(0.75), 1),
                            "steepest_drop_pct": round(max_drop, 1),
                            "steepest_drop_sec": int(round(drop_at_ratio * dur)),
                        }
                except HttpError:
                    pass

        result["available"] = True
    except HttpError as exc:
        result["error"] = f"YouTube Analytics API error ({exc.resp.status}): {exc._get_reason()}"
    except Exception as exc:
        result["error"] = f"YouTube Analytics API error: {exc}"
    return result


def diagnose_video(
    vid: str,
    title: str,
    dur_sec: int,
    views: int,
    age_hours: float,
    yta_vid: dict[str, Any],
    ret: dict[str, Any],
    traffic: list[dict[str, Any]],
    csv_row: dict[str, Any],
) -> tuple[str, list[str]]:
    """Return (status_badge, actionable recommendations)."""
    recs: list[str] = []
    tdna = analyze_title_dna(title)
    impressions = csv_row.get("impressions")
    ctr = csv_row.get("ctr_pct")
    avp = yta_vid.get("averageViewPercentage") or csv_row.get("avp_csv")
    ret30 = ret.get("ret_30s_pct")

    total_tviews = sum(t.get("views", 0) for t in traffic) or 0
    browse_sug = sum(
        t.get("views", 0)
        for t in traffic
        if t.get("insightTrafficSourceType") in {"BROWSE", "RELATED_VIDEO", "SUGGESTED"}
    )
    browse_pct = (browse_sug / total_tviews * 100.0) if total_tviews else None

    if age_hours < 24 and views < 30:
        status = "⏳ Đang gom tín hiệu (<24h)"
    elif views >= 300:
        status = "🟢 Đang ăn đề xuất"
    elif views >= 80:
        status = "🟡 Trung bình — cần tối ưu"
    else:
        status = "🔴 Nghẽn Reach / Cần can thiệp"

    if impressions is not None and ctr is not None:
        if impressions < 500 and ctr < 4.5:
            recs.append(
                f"**Đổi Title + Thumbnail ngay:** Impressions thấp ({int(impressions):,}) và CTR yếu ({ctr:.1f}% < 4.5%). "
                "Đổi sang góc chiến thuật/nghịch lý Colon-Hook <65 ký tự + tăng tương phản chữ đỏ/trắng trên Thumbnail."
            )
        elif ctr < 4.5 and impressions >= 500:
            recs.append(
                f"**Packaging đang mất click:** Đã được đề xuất ({int(impressions):,} impressions) nhưng CTR chỉ {ctr:.1f}%. "
                "Giữ chủ đề, thay Thumbnail ít chi tiết hơn (1 chủ thể lớn + mũi tên đỏ) và bật A/B 3 Title."
            )
        elif ctr >= 6.0 and (avp is not None and avp < 30.0):
            recs.append(
                f"**Title tốt (CTR {ctr:.1f}%) nhưng kịch bản tụt nhanh (AVP {avp:.1f}%):** "
                "Khán giả click vào kỳ vọng cao nhưng đoạn mở đầu chậm — tập sau vào thẳng kịch tính trong 5 giây đầu."
            )
        elif ctr >= 6.0 and (avp is not None and avp >= 38.0) and impressions < 1000:
            recs.append(
                f"**Chỉ số rất tốt (CTR {ctr:.1f}%, AVP {avp:.1f}%) nhưng thiếu Reach:** "
                "Gắn End-Screen từ các video Top Hit (`Real Demons`, `HVAP Round`, `Hive Mind`) trỏ thẳng về tập này."
            )

    if ret30 is not None and ret30 < 52.0:
        recs.append(
            f"**Tụt Hook 30s đầu ({ret30:.1f}% < 55%):** Rút gọn phần bối cảnh ngày tháng, đặt câu hỏi sinh tử / con số gây sốc ngay câu đầu tiên."
        )
    if ret.get("steepest_drop_pct", 0) >= 12.0 and ret.get("steepest_drop_sec", 0) > 45:
        recs.append(
            f"**Điểm gãy giữ chân tại {fmt_mmss(ret['steepest_drop_sec'])} (-{ret['steepest_drop_pct']:.1f}%):** "
            "Kiểm tra đoạn kịch bản quanh mốc này — thêm câu chuyển mở vòng lặp (open-loop) và đổi cảnh nhanh hơn."
        )
    if browse_pct is not None and browse_pct < 45.0 and views >= 20:
        recs.append(
            f"**Thiếu traffic Browse/Suggested ({browse_pct:.0f}%):** Thuật toán chưa mở rộng ngoài tệp nhỏ — thử đổi Title sang từ khóa gần vũ khí/chiến trận hơn."
        )
    if dur_sec > 1320 and (avp is None or avp < 35.0):
        recs.append(
            f"**Video dài ({fmt_mmss(dur_sec)}):** Các tập tiếp theo giữ đúng chuẩn **15–18 phút** để kéo AVP >40%."
        )
    if tdna["issues"]:
        recs.append("**Lỗi cấu trúc Title:** " + "; ".join(tdna["issues"]) + ".")

    if not recs:
        recs.append("Giữ nguyên cấu trúc hiện tại, tiếp tục theo dõi A/B *Test & Compare* đủ 7 ngày trước khi chốt winner.")
    return status, recs


def load_previous_snapshot(today_str: str) -> dict[str, Any] | None:
    if not SNAPSHOT_DIR.exists():
        return None
    snaps = sorted(
        [p for p in SNAPSHOT_DIR.glob("*_snapshot.json") if not p.name.startswith(today_str)],
        reverse=True,
    )
    if not snaps:
        return None
    try:
        return json.loads(snaps[0].read_text(encoding="utf-8"))
    except Exception:
        return None


def run_audit(token_file: Path, output_path: Path | None) -> Path:
    WEEKLY_DIR.mkdir(parents=True, exist_ok=True)
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

    now_utc = dt.datetime.now(dt.timezone.utc)
    now_vn = now_utc + dt.timedelta(hours=7)
    today = now_utc.date()
    today_str = now_vn.strftime("%Y-%m-%d")

    creds, granted_scopes = load_credentials(token_file)
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)

    # 1. Channel info + full uploads list
    ch = yt.channels().list(part="snippet,contentDetails,statistics", mine=True).execute()["items"][0]
    ch_title = ch["snippet"]["title"]
    ch_handle = ch["snippet"].get("customUrl", "@know_about_history")
    ch_stats = {
        "views": int(ch["statistics"].get("viewCount", 0)),
        "subscribers": int(ch["statistics"].get("subscriberCount", 0)),
        "videos": int(ch["statistics"].get("videoCount", 0)),
    }

    uploads_pl = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    all_vids: list[str] = []
    page_token = None
    while True:
        pl = yt.playlistItems().list(
            part="contentDetails", playlistId=uploads_pl, maxResults=50, pageToken=page_token
        ).execute()
        all_vids.extend([x["contentDetails"]["videoId"] for x in pl.get("items", [])])
        page_token = pl.get("nextPageToken")
        if not page_token:
            break

    # Include scheduled videos from SCHEDULE_PLAN.json in case private ones aren't in playlist
    plan_map: dict[str, dict[str, Any]] = {}
    plan_path = REPO_ROOT / "SCHEDULE_PLAN.json"
    if plan_path.exists():
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        for q in plan.get("queue", []):
            if q.get("video_id"):
                plan_map[q["video_id"]] = q
                if q["video_id"] not in all_vids:
                    all_vids.insert(0, q["video_id"])

    items: list[dict[str, Any]] = []
    for i in range(0, len(all_vids), 50):
        resp = yt.videos().list(
            part="snippet,statistics,status,contentDetails", id=",".join(all_vids[i : i + 50])
        ).execute()
        items.extend(resp.get("items", []))

    public_items = [x for x in items if x.get("status", {}).get("privacyStatus") == "public"]
    scheduled_items = [
        x for x in items if x.get("status", {}).get("privacyStatus") == "private" and x.get("status", {}).get("publishAt")
    ]

    # Sort public by publish date desc
    public_items.sort(key=lambda x: x["snippet"].get("publishedAt", ""), reverse=True)
    scheduled_items.sort(key=lambda x: x["status"].get("publishAt", ""))

    # Top 10 long-form (>3 min) all-time benchmarks on channel
    long_public = [x for x in public_items if parse_iso8601_duration(x["contentDetails"].get("duration", "")) >= 180]
    top_long = sorted(long_public, key=lambda x: int(x["statistics"].get("viewCount", 0)), reverse=True)[:10]

    # Recent cohort: published in last 21 days OR part of WW2-006..015 batch
    cutoff_21d = now_utc - dt.timedelta(days=21)
    recent_public = []
    for it in public_items:
        pub_dt = dt.datetime.fromisoformat(it["snippet"]["publishedAt"].replace("Z", "+00:00"))
        if pub_dt >= cutoff_21d or it["id"] in plan_map:
            recent_public.append(it)
    if len(recent_public) < 8:
        recent_public = public_items[:8]

    recent_ids = [x["id"] for x in recent_public]
    video_durations = {x["id"]: parse_iso8601_duration(x["contentDetails"].get("duration", "")) for x in items}

    # 2. YouTube Analytics API v2
    yta = fetch_analytics_data(creds, granted_scopes, recent_ids, video_durations, today)

    # 3. Studio CSV + A/B drop-ins
    csv_data, ab_data, csv_source = parse_studio_exports(EXPORTS_DIR)

    # 4. Previous snapshot for WoW delta
    prev_snap = load_previous_snapshot(today_str)
    wow_views = (ch_stats["views"] - prev_snap["channel"]["views"]) if prev_snap else None
    wow_subs = (ch_stats["subscribers"] - prev_snap["channel"]["subscribers"]) if prev_snap else None

    # Save current snapshot
    snapshot = {
        "generated_at_utc": now_utc.isoformat(),
        "generated_at_vn": now_vn.strftime("%Y-%m-%d %H:%M ICT"),
        "channel": ch_stats,
        "analytics_available": yta["available"],
        "csv_source": csv_source,
        "summary_7d": yta["summary_7d"],
        "summary_28d": yta["summary_28d"],
        "recent_videos": {
            it["id"]: {
                "title": it["snippet"]["title"],
                "views": int(it["statistics"].get("viewCount", 0)),
                "likes": int(it["statistics"].get("likeCount", 0)),
                "comments": int(it["statistics"].get("commentCount", 0)),
                "duration_sec": video_durations[it["id"]],
                "published_at": it["snippet"]["publishedAt"],
                "impressions": csv_data.get(it["id"], {}).get("impressions"),
                "ctr_pct": csv_data.get(it["id"], {}).get("ctr_pct"),
                "yta": yta["per_video"].get(it["id"], {}),
                "retention": yta["retention_per_video"].get(it["id"], {}),
            }
            for it in recent_public
        },
    }
    snap_file = SNAPSHOT_DIR / f"{today_str}_snapshot.json"
    snap_file.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # 5. Build Executive Vietnamese Report
    lines: list[str] = []
    lines.append(f"# Báo Cáo Hiệu Suất YouTube Hàng Tuần — `{ch_handle}` ({now_vn.strftime('%d/%m/%Y %H:%M VN')})")
    lines.append("")
    lines.append("## 1. Tổng Quan Kênh & Nguồn Dữ Liệu")
    lines.append(f"- **Kênh:** `{ch_title}` (`{ch_handle}`)")
    wow_v_str = f" (`{wow_views:+d}` so với kỳ trước)" if wow_views is not None else " *(kỳ mốc đầu tiên)*"
    wow_s_str = f" (`{wow_subs:+d}` so với kỳ trước)" if wow_subs is not None else ""
    lines.append(f"- **Tổng lượt xem:** **{ch_stats['views']:,}**{wow_v_str}")
    lines.append(f"- **Subscribers:** **{ch_stats['subscribers']:,}**{wow_s_str} | **Video công khai:** {ch_stats['videos']} | **Đang lên lịch:** {len(scheduled_items)}")
    lines.append(f"- **YouTube Analytics API (Retention / Traffic / AVD / Subs):** {'✅ Đã kết nối' if yta['available'] else '⚠️ Chưa cấp quyền — ' + str(yta['error'])}")
    lines.append(f"- **YouTube Studio CSV (Impressions / CTR %):** {f'✅ Đã gộp từ `{csv_source}` ({len(csv_data)} video)' if csv_source else '⏳ Chưa có file CSV tuần này (thả CSV vào `analytics/studio_exports/` để xem chính xác Impressions & CTR%)'}")
    lines.append("")

    if yta["available"] and yta["summary_7d"]:
        s7 = yta["summary_7d"]
        s28 = yta["summary_28d"]
        lines.append("### Chỉ Số Analytics 7 Ngày & 28 Ngày")
        lines.append("| Chỉ số | 7 ngày qua | 28 ngày qua | Mục tiêu đề xuất |")
        lines.append("| :-- | :-: | :-: | :-- |")
        lines.append(f"| Lượt xem (Views) | **{int(s7.get('views', 0)):,}** | {int(s28.get('views', 0)):,} | Tăng dần WoW > +25% |")
        lines.append(f"| Giờ xem (Watch Hours) | **{s7.get('estimatedMinutesWatched', 0)/60:.1f}h** | {s28.get('estimatedMinutesWatched', 0)/60:.1f}h | > 50h/tuần để đẩy Browse |")
        lines.append(f"| Thời lượng xem TB (AVD) | **{fmt_mmss(s7.get('averageViewDuration', 0))}** | {fmt_mmss(s28.get('averageViewDuration', 0))} | ≥ 6:00 – 8:00 |")
        lines.append(f"| Tỷ lệ xem TB (AVP %) | **{s7.get('averageViewPercentage', 0):.1f}%** | {s28.get('averageViewPercentage', 0):.1f}% | **≥ 35% – 45%** |")
        net7 = int(s7.get("subscribersGained", 0)) - int(s7.get("subscribersLost", 0))
        net28 = int(s28.get("subscribersGained", 0)) - int(s28.get("subscribersLost", 0))
        sub_per_1k = (net28 / max(1, s28.get("views", 1))) * 1000
        lines.append(f"| Subscribers ròng | **{net7:+d}** | {net28:+d} ({sub_per_1k:.1f}/1k views) | ≥ 10 subs / 1k views |")
        lines.append(f"| Tương tác (Likes / Comments / Shares) | {int(s7.get('likes',0))} / {int(s7.get('comments',0))} / {int(s7.get('shares',0))} | {int(s28.get('likes',0))} / {int(s28.get('comments',0))} / {int(s28.get('shares',0))} | Like rate ≥ 2.5% |")
        lines.append("")

    # 2. Per-video deep dive table
    lines.append("## 2. Dive Deep Từng Video Gần Đây (Phễu Hiển Thị → Click → Giữ Chân)")
    lines.append("| Tập / ID | Tiêu đề (Title A) | Thời lượng | Views | Impressions | CTR % | AVP % | Hook 30s | Trạng thái |")
    lines.append("| :-- | :-- | :-: | :-: | :-: | :-: | :-: | :-: | :-- |")

    per_video_actions: list[tuple[str, str, str, list[str]]] = []
    for it in recent_public:
        vid = it["id"]
        title = it["snippet"]["title"]
        dur_sec = video_durations[vid]
        views = int(it["statistics"].get("viewCount", 0))
        pub_dt = dt.datetime.fromisoformat(it["snippet"]["publishedAt"].replace("Z", "+00:00"))
        age_hours = max(0.5, (now_utc - pub_dt).total_seconds() / 3600.0)
        ep_label = plan_map[vid]["episode_id"] if vid in plan_map else pub_dt.strftime("%d/%m")

        yv = yta["per_video"].get(vid, {})
        ret = yta["retention_per_video"].get(vid, {})
        trf = yta["traffic_per_video"].get(vid, [])
        cr = csv_data.get(vid, {})

        imp_str = f"{int(cr['impressions']):,}" if cr.get("impressions") is not None else "*(CSV)*"
        ctr_str = f"{cr['ctr_pct']:.1f}%" if cr.get("ctr_pct") is not None else "*(CSV)*"
        avp_val = yv.get("averageViewPercentage") or cr.get("avp_csv")
        avp_str = f"{avp_val:.1f}%" if avp_val is not None else "—"
        r30_str = f"{ret['ret_30s_pct']:.1f}%" if ret.get("ret_30s_pct") is not None else "—"

        status, recs = diagnose_video(vid, title, dur_sec, views, age_hours, yv, ret, trf, cr)
        per_video_actions.append((ep_label, vid, title, recs))
        short_t = title if len(title) <= 52 else title[:49] + "..."
        lines.append(
            f"| `{ep_label}` [`{vid}`](https://studio.youtube.com/video/{vid}/edit) | {short_t} | {fmt_mmss(dur_sec)} | **{views:,}** | {imp_str} | {ctr_str} | {avp_str} | {r30_str} | {status} |"
        )
    lines.append("")

    # 3. Traffic sources, Audience Geo & Device
    if yta["available"]:
        lines.append("## 3. Nguồn Lưu Lượng (Reach) & Tệp Khán Giả (28 ngày)")
        t28 = yta["traffic_sources_28d"]
        tot_tv = sum(r.get("views", 0) for r in t28) or 1
        lines.append("### Phân bổ nguồn Traffic")
        lines.append("| Nguồn Traffic | Views | Tỷ trọng | Giờ xem |")
        lines.append("| :-- | :-: | :-: | :-: |")
        for r in t28[:8]:
            v = int(r.get("views", 0))
            lines.append(f"| `{r['insightTrafficSourceType']}` | {v:,} | {v/tot_tv*100:.1f}% | {r.get('estimatedMinutesWatched',0)/60:.1f}h |")
        lines.append("")

        c28 = yta["countries_28d"]
        tot_cv = sum(r.get("views", 0) for r in c28) or 1
        t1_views = sum(r.get("views", 0) for r in c28 if r.get("country") in TIER1_COUNTRIES)
        top_c_str = ", ".join(f"`{r['country']}` ({r['views']/tot_cv*100:.0f}%)" for r in c28[:6])
        d28 = yta["devices_28d"]
        tot_dv = sum(r.get("views", 0) for r in d28) or 1
        dev_str = ", ".join(f"`{r['deviceType']}` ({r['views']/tot_dv*100:.0f}%)" for r in d28)
        lines.append(f"- **Tỷ trọng Tier-1 (US/UK/CA/AU/NZ):** **{t1_views/tot_cv*100:.1f}%** — Top quốc gia: {top_c_str}")
        lines.append(f"- **Thiết bị xem:** {dev_str}")
        lines.append("")

    # 4. A/B Testing & Title DNA Diagnosis
    lines.append("## 4. Chẩn Đoán & Hành Động Cụ Thể Cho Từng Video")
    for ep_label, vid, title, recs in per_video_actions[:10]:
        lines.append(f"### `{ep_label}` — {title} ([Studio](https://studio.youtube.com/video/{vid}/edit))")
        for r in recs:
            lines.append(f"- {r}")
        if ab_data.get(vid):
            ab = ab_data[vid]
            lines.append(f"- **Kết quả A/B *Test & Compare*:** {json.dumps(ab, ensure_ascii=False)}")
        lines.append("")

    # 5. Scheduled Queue Audit
    if scheduled_items:
        lines.append("## 5. Kiểm Tra Chất Lượng Title Các Tập Sắp Phát (Pre-Flight Check)")
        lines.append("| Tập | Lịch phát (UTC) | Độ dài | Điểm Title DNA | Title A hiện tại | Ghi chú |")
        lines.append("| :-- | :-- | :-: | :-: | :-- | :-- |")
        for it in scheduled_items:
            vid = it["id"]
            t = it["snippet"]["title"]
            tdna = analyze_title_dna(t)
            ep_label = plan_map[vid]["episode_id"] if vid in plan_map else vid
            note = "✅ Chuẩn Top-Hit" if not tdna["issues"] else "⚠️ " + "; ".join(tdna["issues"])
            lines.append(f"| `{ep_label}` | `{it['status']['publishAt']}` | {tdna['length']} | **{tdna['score']}/100** | {t} | {note} |")
        lines.append("")

    # 6. Channel Top-Hit DNA & Next Week Playbook
    lines.append("## 6. Chuẩn Đối Chiếu Từ Top Hit Của Chính Kênh & Đề Xuất Tăng Reach Tuần Tới")
    lines.append("### Top 6 video dài hiệu quả nhất mọi thời đại trên `@know_about_history`:")
    for it in top_long[:6]:
        v = int(it["statistics"].get("viewCount", 0))
        lk = int(it["statistics"].get("likeCount", 0))
        dur = fmt_mmss(video_durations[it["id"]])
        lines.append(f"- **{v:,} views** ({lk} likes | `{dur}`): `{it['snippet']['title']}`")
    lines.append("")
    lines.append("### Đề xuất tối ưu chuyển đổi & mở rộng Reach cho tuần tới:")
    lines.append("1. **Đóng gói Title & A/B Testing:** Luôn test đủ **3 góc độ khác nhau** (không viết 3 tiêu đề na ná nhau): *Biến thể A* = Con số/Vũ khí đối đầu (`X vs Y: ...`), *Biến thể B* = Nghịch lý tâm lý (`Why [Enemy] Feared ...`), *Biến thể C* = Bí mật/Sai lầm chết người (`The Fatal Mistake: ...`). Giữ **<65 ký tự**, tuyệt đối bỏ đuôi `— Operation XYZ (1943)` và `During WWII`.")
    lines.append("2. **Viết kịch bản kéo Retention 30s đầu (Hook):** Mở thẳng bằng cảnh sinh tử / nghịch lý + 1 con số cụ thể trong 2 câu đầu tiên (0:00–0:15), đặt câu hỏi mở (*open-loop*) ở giây 0:25, và cài **1 cú bẻ ngoặt / câu hỏi mới mỗi 90–120 giây** trong suốt tập 15–18 phút.")
    lines.append("3. **Kích hoạt lại luồng Browse/Suggested:** Vào YouTube Studio gắn **End-Screen + Pinned Comment** trên 3 video Top Hit cũ (`Real Demons`, `Japan's Fatal Trap`, `3,400 FPS HVAP`) trỏ thẳng sang tập mới nhất đang có CTR cao nhất.")
    lines.append("4. **Góc chủ đề dễ bùng Reach nhất cho đợt sản xuất tiếp theo (`WW2-016+`):** Ưu tiên chủ đề **vũ khí / chiến thuật / đấu tay đôi / sai lầm chết người của phe Trục & Đồng Minh** (xe tăng, máy bay, tàu chiến, đơn vị tinh nhuệ, chiến thuật phi đối xứng) — khớp 100% với tệp khán giả đã đưa kênh lên 640–1,977 views.")
    lines.append("")

    out_file = output_path or (WEEKLY_DIR / f"{today_str}_sunday_audit.md")
    report_text = "\n".join(lines)
    out_file.write_text(report_text, encoding="utf-8")
    (WEEKLY_DIR / "LATEST_AUDIT.md").write_text(report_text, encoding="utf-8")
    return out_file


def cmd_auth_url(token_file: Path) -> None:
    info = load_token_info(token_file)
    client_id = info.get("client_id")
    if not client_id:
        raise RuntimeError("client_id missing in existing token file.")
    params = {
        "client_id": client_id,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": " ".join(ALL_SCOPES),
        "access_type": "offline",
        "prompt": "consent",
    }
    url = f"{AUTH_URI}?{urllib.parse.urlencode(params)}"
    print("Mở link sau bằng tài khoản Google quản trị kênh @know_about_history, nhấn Cho phép (Allow),")
    print("sau đó copy toàn bộ URL ở thanh địa chỉ (http://localhost:8080/?code=...) gửi lại:\n")
    print(url)


def cmd_auth_exchange(token_file: Path, code_or_url: str) -> None:
    info = load_token_info(token_file)
    code = code_or_url.strip()
    if "code=" in code:
        parsed = urllib.parse.urlparse(code)
        qs = urllib.parse.parse_qs(parsed.query)
        code = qs.get("code", [""])[0]
    if not code:
        raise RuntimeError("Could not extract OAuth authorization code.")

    payload = urllib.parse.urlencode(
        {
            "code": code,
            "client_id": info["client_id"],
            "client_secret": info["client_secret"],
            "redirect_uri": REDIRECT_URI,
            "grant_type": "authorization_code",
        }
    ).encode("utf-8")
    req = urllib.request.Request(TOKEN_URI, data=payload, method="POST")
    with urllib.request.urlopen(req, timeout=30) as resp:
        token_resp = json.loads(resp.read().decode("utf-8"))

    new_token = {
        "token": token_resp.get("access_token"),
        "refresh_token": token_resp.get("refresh_token") or info.get("refresh_token"),
        "token_uri": TOKEN_URI,
        "client_id": info["client_id"],
        "client_secret": info["client_secret"],
        "scopes": token_resp.get("scope", " ".join(ALL_SCOPES)).split(),
    }
    token_file.parent.mkdir(parents=True, exist_ok=True)
    token_file.write_text(json.dumps(new_token, indent=2) + "\n", encoding="utf-8")
    os.chmod(token_file, 0o600)
    print("Upgraded OAuth token saved cleanly! Granted scopes:", new_token["scopes"])


def main() -> int:
    parser = argparse.ArgumentParser(description="Weekly YouTube Analytics & Growth Audit Engine")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_audit = sub.add_parser("audit", help="Run weekly audit and write Markdown report + JSON snapshot")
    p_audit.add_argument("--token-file", type=Path, default=DEFAULT_TOKEN_FILE)
    p_audit.add_argument("--output", type=Path, default=None)

    p_url = sub.add_parser("auth-url", help="Print Google OAuth URL with yt-analytics.readonly scope")
    p_url.add_argument("--token-file", type=Path, default=DEFAULT_TOKEN_FILE)

    p_ex = sub.add_parser("auth-exchange", help="Exchange OAuth code/URL and save upgraded token")
    p_ex.add_argument("--token-file", type=Path, default=DEFAULT_TOKEN_FILE)
    p_ex.add_argument("--code", required=True, help="Authorization code or full http://localhost:8080/?code=... URL")

    args = parser.parse_args()
    if args.cmd == "audit":
        out = run_audit(args.token_file, args.output)
        print(f"[AUDIT OK] Report written to: {out}")
        return 0
    if args.cmd == "auth-url":
        cmd_auth_url(args.token_file)
        return 0
    if args.cmd == "auth-exchange":
        cmd_auth_exchange(args.token_file, args.code)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
