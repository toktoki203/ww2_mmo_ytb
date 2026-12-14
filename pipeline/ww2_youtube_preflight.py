#!/usr/bin/env python3
"""Read-only YouTube connection check with a strictly sanitized receipt.

Consumes YOUTUBE_OAUTH_JSON through the existing uploader's credential loader.
Only channels.list is invoked. No token material, exception text, API responses,
credential URLs, video data, or subscriber statistics are written or printed.
Successful channel access does not by itself prove upload/scheduling permission.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import json
import logging
import os
import socket
import sys
import warnings
from pathlib import Path

EXPECTED_CHANNEL = "know_about_history"
EXPECTED_CHANNEL_ID = "UCdWogGpeerFYFMMwFrdcK1w"
SCOPE_ALIASES = {
    "youtube_readonly": "https://www.googleapis.com/auth/youtube.readonly",
    "youtube_upload": "https://www.googleapis.com/auth/youtube.upload",
    "youtube_force_ssl": "https://www.googleapis.com/auth/youtube.force-ssl",
    "youtube_full_access": "https://www.googleapis.com/auth/youtube",
}


def scope_summary(youtube) -> dict:
    """Report only actual grant metadata; requested scopes are not evidence."""
    credentials = getattr(getattr(youtube, "_http", None), "credentials", None)
    granted = getattr(credentials, "granted_scopes", None)
    if isinstance(granted, str):
        granted = granted.split()
    known = isinstance(granted, (list, tuple, set)) and all(
        isinstance(scope, str) for scope in granted
    )
    return {
        "known": known,
        "source": "google_granted_scopes" if known else "not_reported",
        "grants": {
            alias: scope in granted if known else None
            for alias, scope in SCOPE_ALIASES.items()
        },
    }


def run_check() -> dict:
    receipt = {
        "schema_version": 1,
        "checked_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "status": "failed",
        "expected_channel": {
            "id": EXPECTED_CHANNEL_ID,
            "handle": "@" + EXPECTED_CHANNEL,
        },
        "channel_identity_verified": False,
        "channel": None,
        "scope_metadata": scope_summary(None),
        "read_operation": "channels.list(mine=true)",
        "upload_or_schedule_performed": False,
        "upload_or_schedule_permission_tested": False,
        "failure_category": None,
    }
    # Do not fall back to a workstation token file or other credential variables.
    if not os.environ.get("YOUTUBE_OAUTH_JSON", "").strip():
        receipt["failure_category"] = "missing_repository_secret"
        return receipt

    previous_logging_disable = logging.root.manager.disable
    previous_timeout = socket.getdefaulttimeout()
    try:
        logging.disable(logging.CRITICAL)
        socket.setdefaulttimeout(30)
        # Third-party diagnostics and exceptions may contain credential URLs.
        # Discard them; emit only the allowlisted summary assembled here.
        with open(os.devnull, "w", encoding="utf-8") as sink:
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    from youtube_upload import (
                        build_youtube_client,
                        verify_expected_channel,
                    )

                    youtube = build_youtube_client()
                    channel = verify_expected_channel(
                        youtube, expected=EXPECTED_CHANNEL, allow_mismatch=False
                    )
                    # The existing name/handle check is supplemented with the
                    # immutable channel ID. Never accept a similar channel name.
                    if channel.get("channel_id") != EXPECTED_CHANNEL_ID:
                        receipt["failure_category"] = "exact_channel_id_mismatch"
                        return receipt

                    receipt["scope_metadata"] = scope_summary(youtube)
                    receipt["channel_identity_verified"] = True
                    receipt["channel"] = dict(receipt["expected_channel"])
                    receipt["status"] = "connection_verified"
    except Exception as exc:
        # Do not stringify the exception or persist an HTTP response body.
        receipt["failure_category"] = {
            "ImportError": "dependency_unavailable",
            "ModuleNotFoundError": "dependency_unavailable",
            "RefreshError": "oauth_refresh_failed",
            "TransportError": "network_failed",
            "TimeoutError": "network_timeout",
            "HttpError": "youtube_read_failed",
        }.get(type(exc).__name__, "connection_check_failed")
    finally:
        socket.setdefaulttimeout(previous_timeout)
        logging.disable(previous_logging_disable)
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", required=True, type=Path)
    args = parser.parse_args()
    receipt = run_check()
    try:
        args.receipt.parent.mkdir(parents=True, exist_ok=True)
        args.receipt.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        args.receipt.chmod(0o600)
    except OSError:
        print("Unable to write the sanitized preflight receipt.", file=sys.stderr)
        return 2

    print(json.dumps({
        "status": receipt["status"],
        "expected_channel_id": EXPECTED_CHANNEL_ID,
        "channel_identity_verified": receipt["channel_identity_verified"],
        "granted_scopes_known": receipt["scope_metadata"]["known"],
        "failure_category": receipt["failure_category"],
    }))
    return 0 if receipt["status"] == "connection_verified" else 1


if __name__ == "__main__":
    sys.exit(main())
