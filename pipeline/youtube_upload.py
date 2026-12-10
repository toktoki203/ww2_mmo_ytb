#!/usr/bin/env python3
"""Approval-gated YouTube Data API v3 uploader for channel `know_about_history`.

Credentials priority (never store secrets inside the git repository):
  1. Single environment variable: YOUTUBE_OAUTH_JSON (JSON with client_id, client_secret, refresh_token)
  2. Separate environment variables: YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN
  3. External token file: ~/.config/ww2_mmo_ytb/youtube_token.json (or --token-file)

Safety guarantees:
  - Refuses to upload without explicit --confirm-approved flag.
  - Verifies the authenticated YouTube channel matches `know_about_history` before uploading.
  - Verifies final.mp4 via ffprobe (+faststart, 1920x1080, h264, yuv420p, aac) before uploading.
  - Defaults privacy status to `private` unless explicitly overridden.
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]
TOKEN_URI = "https://oauth2.googleapis.com/token"
DEFAULT_CONFIG_DIR = Path.home() / ".config" / "ww2_mmo_ytb"
DEFAULT_TOKEN_FILE = DEFAULT_CONFIG_DIR / "youtube_token.json"
DEFAULT_EXPECTED_CHANNEL = "know_about_history"
DEFAULT_CATEGORY_ID = "27"  # Education (standard for historical documentaries)


def normalize_channel_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.lower().lstrip("@"))


def load_credentials(token_file: Path = DEFAULT_TOKEN_FILE) -> Credentials:
    oauth_json = os.environ.get("YOUTUBE_OAUTH_JSON", "").strip()
    client_id = os.environ.get("YOUTUBE_CLIENT_ID", "").strip()
    client_secret = os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip()
    refresh_token = os.environ.get("YOUTUBE_REFRESH_TOKEN", "").strip()

    creds: Credentials | None = None
    if oauth_json:
        raw = oauth_json if oauth_json.startswith("{") else base64.b64decode(oauth_json).decode("utf-8")
        info = json.loads(raw)
        if not info.get("token_uri"):
            info["token_uri"] = TOKEN_URI
        creds = Credentials.from_authorized_user_info(info, SCOPES)
    elif client_id and client_secret and refresh_token:
        creds = Credentials(
            token=None,
            refresh_token=refresh_token,
            token_uri=TOKEN_URI,
            client_id=client_id,
            client_secret=client_secret,
            scopes=SCOPES,
        )
    elif token_file.exists():
        creds = Credentials.from_authorized_user_file(str(token_file), SCOPES)
    else:
        raise RuntimeError(
            "YouTube OAuth credentials not found. Set YOUTUBE_OAUTH_JSON (recommended single secret), "
            "or YOUTUBE_CLIENT_ID/YOUTUBE_CLIENT_SECRET/YOUTUBE_REFRESH_TOKEN, "
            f"or provide {token_file}."
        )

    if not creds.valid:
        if creds.refresh_token:
            creds.refresh(Request())
        else:
            raise RuntimeError("OAuth credentials have no refresh_token; re-authorize via OAuth flow.")
    return creds


def build_youtube_client(token_file: Path = DEFAULT_TOKEN_FILE):
    creds = load_credentials(token_file=token_file)
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def fetch_channel_info(youtube) -> dict:
    resp = youtube.channels().list(part="snippet,statistics", mine=True).execute()
    items = resp.get("items", [])
    if not items:
        raise RuntimeError("Authenticated Google account has no YouTube channel associated with it.")
    ch = items[0]
    snippet = ch.get("snippet", {})
    stats = ch.get("statistics", {})
    return {
        "channel_id": ch.get("id"),
        "title": snippet.get("title", ""),
        "custom_url": snippet.get("customUrl", ""),
        "subscriber_count": stats.get("subscriberCount"),
        "video_count": stats.get("videoCount"),
    }


def verify_expected_channel(youtube, expected: str, allow_mismatch: bool = False) -> dict:
    info = fetch_channel_info(youtube)
    expected_norm = normalize_channel_key(expected)
    title_norm = normalize_channel_key(info["title"])
    handle_norm = normalize_channel_key(info["custom_url"])
    matched = (expected_norm == title_norm) or (expected_norm == handle_norm) or (expected_norm in handle_norm and bool(handle_norm))
    info["expected_channel"] = expected
    info["channel_matched"] = matched

    if not matched and not allow_mismatch:
        raise RuntimeError(
            f"Authenticated YouTube channel mismatch! Expected '{expected}', but OAuth token is for "
            f"title='{info['title']}', handle='{info['custom_url']}' (ID: {info['channel_id']}). "
            "Refusing to upload to the wrong channel."
        )
    return info


def check_faststart(mp4_path: Path) -> bool:
    with mp4_path.open("rb") as f:
        moov_pos = mdat_pos = None
        pos = 0
        total = mp4_path.stat().st_size
        while pos + 8 <= total:
            f.seek(pos)
            header = f.read(8)
            if len(header) < 8:
                break
            box_size = int.from_bytes(header[:4], "big")
            box_type = header[4:8].decode("latin1", errors="ignore")
            if box_type == "moov":
                moov_pos = pos
            elif box_type == "mdat":
                mdat_pos = pos
            if box_size == 1:
                box_size = int.from_bytes(f.read(8), "big")
            elif box_size == 0 or box_size < 8:
                break
            pos += box_size
        return moov_pos is not None and mdat_pos is not None and moov_pos < mdat_pos


def preflight_verify_video(video_path: Path) -> dict:
    if not video_path.exists() or video_path.stat().st_size == 0:
        raise FileNotFoundError(f"Final video missing or empty: {video_path}")
    if video_path.name.endswith(".tmp.mp4"):
        raise RuntimeError(f"Refusing to upload temporary file: {video_path}")

    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(video_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {video_path}: {proc.stderr.strip()}")
    info = json.loads(proc.stdout)
    vs = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
    as_ = [s for s in info.get("streams", []) if s.get("codec_type") == "audio"]
    if not vs or not as_:
        raise RuntimeError("Video must have both video and audio streams before upload.")

    v, a = vs[0], as_[0]
    w, h = int(v.get("width", 0)), int(v.get("height", 0))
    if (w, h) != (1920, 1080):
        raise RuntimeError(f"Video resolution is {w}x{h}; expected 1920x1080.")
    if v.get("codec_name") != "h264" or v.get("pix_fmt") != "yuv420p" or a.get("codec_name") != "aac":
        raise RuntimeError(
            f"Unexpected codecs/pix_fmt: video={v.get('codec_name')}/{v.get('pix_fmt')}, audio={a.get('codec_name')}"
        )
    if not check_faststart(video_path):
        raise RuntimeError("Video is missing +faststart (moov atom before mdat).")

    dur = float(info.get("format", {}).get("duration") or 0.0)
    return {
        "path": str(video_path),
        "size_mb": round(video_path.stat().st_size / (1024 * 1024), 2),
        "duration_sec": round(dur, 2),
        "resolution": f"{w}x{h}",
        "faststart": True,
    }


def parse_episode_metadata(episode_dir: Path) -> dict:
    meta_dir = episode_dir / "08_metadata"
    title_file = meta_dir / "youtube_title.txt"
    desc_file = meta_dir / "youtube_description.txt"
    tags_file = meta_dir / "youtube_tags.txt"
    chapters_file = meta_dir / "chapters.txt"

    if not title_file.exists():
        raise FileNotFoundError(f"Missing title file: {title_file}")
    if not desc_file.exists():
        raise FileNotFoundError(f"Missing description file: {desc_file}")

    # Extract primary title (supports either plain first line or 'PRIMARY: ...')
    title = ""
    for line in title_file.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.upper().startswith("PRIMARY:"):
            title = s.split(":", 1)[1].strip()
            break
        if not title:
            title = s
    if not title:
        raise ValueError(f"No title found in {title_file}")
    if len(title) > 100:
        raise ValueError(f"YouTube title exceeds 100 chars ({len(title)} chars): {title}")

    description = desc_file.read_text(encoding="utf-8").strip()
    if len(description) > 5000:
        raise ValueError(f"YouTube description exceeds 5000 chars ({len(description)} chars).")

    tags: list[str] = []
    if tags_file.exists():
        raw_tags = tags_file.read_text(encoding="utf-8")
        candidates = [t.strip() for t in re.split(r"[,\n]+", raw_tags) if t.strip() and not t.strip().startswith("#")]
        total_len = 0
        for tag in candidates:
            # YouTube counts combined tag length (~500 char ceiling)
            if total_len + len(tag) + 1 <= 480:
                tags.append(tag)
                total_len += len(tag) + 1

    return {"title": title, "description": description, "tags": tags}


def resumable_upload_video(youtube, video_path: Path, body: dict) -> dict:
    media = MediaFileUpload(str(video_path), mimetype="video/mp4", chunksize=10 * 1024 * 1024, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    retries = 0
    while response is None:
        try:
            status, response = request.next_chunk()
            if status:
                print(f"[UPLOAD] {int(status.progress() * 100)}%", file=sys.stderr, flush=True)
        except HttpError as err:
            if err.resp.status in (500, 502, 503, 504) and retries < 5:
                retries += 1
                wait = 2**retries
                print(f"[RETRY] HTTP {err.resp.status}, waiting {wait}s...", file=sys.stderr, flush=True)
                time.sleep(wait)
            else:
                raise
    return response


DEFAULT_CLIENT_SECRET = DEFAULT_CONFIG_DIR / "youtube_client_secret.json"
DEFAULT_PKCE_STATE = DEFAULT_CONFIG_DIR / ".oauth_pkce_state.json"


def cmd_auth(args: argparse.Namespace) -> int:
    from google_auth_oauthlib.flow import InstalledAppFlow

    secret_path = Path(args.client_secret)
    if not secret_path.exists():
        raise FileNotFoundError(f"OAuth client_secret.json not found: {secret_path}")

    flow = InstalledAppFlow.from_client_secrets_file(str(secret_path), SCOPES)
    creds = flow.run_local_server(port=args.port, access_type="offline", prompt="consent")
    out_token = Path(args.token_file)
    out_token.parent.mkdir(parents=True, exist_ok=True)
    out_token.write_text(creds.to_json(), encoding="utf-8")
    os.chmod(out_token, 0o600)
    print(f"[OK] Saved OAuth token to {out_token} (mode 600).")
    if args.print_refresh_token:
        print(f"YOUTUBE_REFRESH_TOKEN={creds.refresh_token}")
    return 0


def cmd_auth_url(args: argparse.Namespace) -> int:
    from google_auth_oauthlib.flow import InstalledAppFlow

    secret_path = Path(args.client_secret)
    if not secret_path.exists():
        raise FileNotFoundError(f"OAuth client_secret.json not found: {secret_path}")

    flow = InstalledAppFlow.from_client_secrets_file(
        str(secret_path),
        SCOPES,
        redirect_uri=args.redirect_uri,
    )
    auth_url, state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )
    DEFAULT_PKCE_STATE.parent.mkdir(parents=True, exist_ok=True)
    DEFAULT_PKCE_STATE.write_text(
        json.dumps(
            {
                "state": state,
                "redirect_uri": args.redirect_uri,
                "code_verifier": getattr(flow, "code_verifier", None),
            }
        ),
        encoding="utf-8",
    )
    os.chmod(DEFAULT_PKCE_STATE, 0o600)
    print(auth_url)
    return 0


def cmd_auth_exchange(args: argparse.Namespace) -> int:
    from urllib.parse import parse_qs, urlparse
    from google_auth_oauthlib.flow import InstalledAppFlow

    secret_path = Path(args.client_secret)
    if not secret_path.exists():
        raise FileNotFoundError(f"OAuth client_secret.json not found: {secret_path}")

    raw_input = (args.callback or os.environ.get("YOUTUBE_AUTH_CALLBACK", "")).strip()
    if not raw_input and args.callback_file:
        raw_input = Path(args.callback_file).read_text(encoding="utf-8").strip()
    if not raw_input:
        raise RuntimeError("No OAuth callback URL or code provided (pass --callback, --callback-file, or YOUTUBE_AUTH_CALLBACK).")

    # Extract `code` whether user supplied full redirect URL or bare code
    if "code=" in raw_input:
        parsed = urlparse(raw_input)
        qs = parse_qs(parsed.query)
        code = (qs.get("code") or [""])[0]
    else:
        code = raw_input
    if not code:
        raise RuntimeError("Could not extract OAuth authorization code from callback input.")

    pkce_state = json.loads(DEFAULT_PKCE_STATE.read_text(encoding="utf-8")) if DEFAULT_PKCE_STATE.exists() else {}
    redirect_uri = pkce_state.get("redirect_uri") or args.redirect_uri

    flow = InstalledAppFlow.from_client_secrets_file(
        str(secret_path),
        SCOPES,
        redirect_uri=redirect_uri,
    )
    if pkce_state.get("code_verifier"):
        flow.code_verifier = pkce_state["code_verifier"]

    flow.fetch_token(code=code)
    creds = flow.credentials

    out_token = Path(args.token_file)
    out_token.parent.mkdir(parents=True, exist_ok=True)
    out_token.write_text(creds.to_json(), encoding="utf-8")
    os.chmod(out_token, 0o600)
    if DEFAULT_PKCE_STATE.exists():
        DEFAULT_PKCE_STATE.unlink()

    youtube = build("youtube", "v3", credentials=creds, cache_discovery=False)
    info = verify_expected_channel(youtube, expected=args.expected_channel, allow_mismatch=args.allow_mismatch)
    print(json.dumps({"token_saved": str(out_token), "has_refresh_token": bool(creds.refresh_token), "channel": info}, indent=2, ensure_ascii=False))
    return 0


def cmd_verify_channel(args: argparse.Namespace) -> int:
    youtube = build_youtube_client(token_file=Path(args.token_file))
    info = verify_expected_channel(youtube, expected=args.expected_channel, allow_mismatch=args.allow_mismatch)
    print(json.dumps(info, indent=2, ensure_ascii=False))
    return 0


def cmd_upload(args: argparse.Namespace) -> int:
    if not args.confirm_approved:
        raise RuntimeError(
            "BLOCKED: Explicit user approval is required before uploading to YouTube. "
            "Pass --confirm-approved ONLY after the user approves the final video, thumbnail, and metadata."
        )

    ep_dir = Path(args.episode_dir).resolve()
    video_path = Path(args.video) if args.video else (ep_dir / "06_video" / "final.mp4")
    thumb_path = Path(args.thumbnail) if args.thumbnail else (ep_dir / "07_thumbnail" / "thumbnail_A.png")
    srt_path = Path(args.srt) if args.srt else (ep_dir / "05_timeline" / "subtitles.srt")

    video_info = preflight_verify_video(video_path)
    meta = parse_episode_metadata(ep_dir)

    body = {
        "snippet": {
            "title": meta["title"],
            "description": meta["description"],
            "tags": meta["tags"],
            "categoryId": str(args.category_id),
            "defaultLanguage": "en",
            "defaultAudioLanguage": "en",
        },
        "status": {
            "privacyStatus": args.privacy,
            "selfDeclaredMadeForKids": False,
        },
    }
    if args.publish_at:
        body["status"]["privacyStatus"] = "private"
        body["status"]["publishAt"] = args.publish_at

    if args.dry_run:
        preview = {
            "mode": "DRY_RUN",
            "expected_channel": args.expected_channel,
            "video": video_info,
            "thumbnail": str(thumb_path) if thumb_path.exists() else None,
            "captions_srt": str(srt_path) if (args.upload_captions and srt_path.exists()) else None,
            "request_body": body,
        }
        print(json.dumps(preview, indent=2, ensure_ascii=False))
        return 0

    youtube = build_youtube_client(token_file=Path(args.token_file))
    ch_info = verify_expected_channel(youtube, expected=args.expected_channel, allow_mismatch=args.allow_mismatch)

    resp = resumable_upload_video(youtube, video_path, body)
    video_id = resp["id"]

    thumb_uploaded = False
    if thumb_path.exists():
        mime = "image/jpeg" if thumb_path.suffix.lower() in (".jpg", ".jpeg") else "image/png"
        youtube.thumbnails().set(videoId=video_id, media_body=MediaFileUpload(str(thumb_path), mimetype=mime)).execute()
        thumb_uploaded = True

    captions_uploaded = False
    if args.upload_captions and srt_path.exists():
        youtube.captions().insert(
            part="snippet",
            body={
                "snippet": {
                    "videoId": video_id,
                    "language": "en",
                    "name": "English",
                    "isDraft": False,
                }
            },
            media_body=MediaFileUpload(str(srt_path), mimetype="application/x-subrip"),
        ).execute()
        captions_uploaded = True

    now_iso = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()
    receipt = {
        "uploaded_at_utc": now_iso,
        "channel": ch_info,
        "video_id": video_id,
        "watch_url": f"https://www.youtube.com/watch?v={video_id}",
        "studio_url": f"https://studio.youtube.com/video/{video_id}/edit",
        "privacy_status": body["status"]["privacyStatus"],
        "publish_at": args.publish_at,
        "title": meta["title"],
        "tag_count": len(meta["tags"]),
        "thumbnail_uploaded": thumb_uploaded,
        "captions_uploaded": captions_uploaded,
        "source_video": video_info,
    }
    receipt_path = ep_dir / "08_metadata" / "youtube_upload_receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Update episode production_status.json if present
    status_path = ep_dir / "00_brief" / "production_status.json"
    if status_path.exists():
        st = json.loads(status_path.read_text(encoding="utf-8"))
        st.setdefault("stages", {})["youtube_upload"] = "completed"
        st["youtube_video_id"] = video_id
        st["youtube_studio_url"] = receipt["studio_url"]
        st["updated_at_utc"] = now_iso
        status_path.write_text(json.dumps(st, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(json.dumps(receipt, indent=2, ensure_ascii=False))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="WW2 Documentary Approval-Gated YouTube Uploader (know_about_history)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_auth = sub.add_parser("auth", help="Run local OAuth2 consent flow to generate a refresh token")
    p_auth.add_argument("--client-secret", default=str(DEFAULT_CLIENT_SECRET), help="Path to Google OAuth client_secret.json")
    p_auth.add_argument("--token-file", default=str(DEFAULT_TOKEN_FILE))
    p_auth.add_argument("--port", type=int, default=8085)
    p_auth.add_argument("--print-refresh-token", action="store_true")

    p_url = sub.add_parser("auth-url", help="Generate Google OAuth2 authorization URL for headless/remote flow")
    p_url.add_argument("--client-secret", default=str(DEFAULT_CLIENT_SECRET))
    p_url.add_argument("--redirect-uri", default="http://localhost")

    p_ex = sub.add_parser("auth-exchange", help="Exchange redirect URL or code for refresh token and verify channel")
    p_ex.add_argument("--client-secret", default=str(DEFAULT_CLIENT_SECRET))
    p_ex.add_argument("--redirect-uri", default="http://localhost")
    p_ex.add_argument("--callback", default=None, help="Full http://localhost/?code=... URL or bare code")
    p_ex.add_argument("--callback-file", default=None, help="Path to file containing redirect URL or code")
    p_ex.add_argument("--token-file", default=str(DEFAULT_TOKEN_FILE))
    p_ex.add_argument("--expected-channel", default=DEFAULT_EXPECTED_CHANNEL)
    p_ex.add_argument("--allow-mismatch", action="store_true")

    p_ver = sub.add_parser("verify-channel", help="Verify OAuth credentials & target YouTube channel identity")
    p_ver.add_argument("--expected-channel", default=DEFAULT_EXPECTED_CHANNEL)
    p_ver.add_argument("--token-file", default=str(DEFAULT_TOKEN_FILE))
    p_ver.add_argument("--allow-mismatch", action="store_true")

    p_up = sub.add_parser("upload", help="Upload an approved episode package to YouTube")
    p_up.add_argument("--episode-dir", required=True, help="Path to episode directory, e.g. episodes/WW2-006_...")
    p_up.add_argument("--confirm-approved", action="store_true", help="Required explicit approval flag")
    p_up.add_argument("--expected-channel", default=DEFAULT_EXPECTED_CHANNEL)
    p_up.add_argument("--allow-mismatch", action="store_true")
    p_up.add_argument("--privacy", choices=["private", "unlisted", "public"], default="private")
    p_up.add_argument("--publish-at", default=None, help="Optional RFC3339 schedule time (forces private until publish)")
    p_up.add_argument("--category-id", default=DEFAULT_CATEGORY_ID)
    p_up.add_argument("--video", default=None)
    p_up.add_argument("--thumbnail", default=None)
    p_up.add_argument("--srt", default=None)
    p_up.add_argument("--upload-captions", action="store_true", help="Also upload subtitles.srt as YouTube CC track")
    p_up.add_argument("--token-file", default=str(DEFAULT_TOKEN_FILE))
    p_up.add_argument("--dry-run", action="store_true", help="Validate video & metadata without uploading")

    args = parser.parse_args()
    if args.cmd == "auth":
        return cmd_auth(args)
    if args.cmd == "auth-url":
        return cmd_auth_url(args)
    if args.cmd == "auth-exchange":
        return cmd_auth_exchange(args)
    if args.cmd == "verify-channel":
        return cmd_verify_channel(args)
    if args.cmd == "upload":
        return cmd_upload(args)
    return 1


if __name__ == "__main__":
    sys.exit(main())
