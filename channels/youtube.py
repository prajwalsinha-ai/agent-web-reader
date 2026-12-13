"""YouTube channel: video info and search via yt-dlp, no login needed.

yt-dlp is an external tool (installed from requirements.txt). It is
only ever run with --dump-json and --no-download, so nothing is
downloaded and nothing is posted.
"""

import json
import subprocess

from channels.http import ChannelError

DESCRIPTION = "YouTube video info and search via yt-dlp (no download, no login)."
NEEDS_LOGIN = False


def _run(args):
    try:
        proc = subprocess.run(
            ["yt-dlp"] + args,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except FileNotFoundError:
        raise ChannelError(
            "NEED_SETUP",
            "yt-dlp is not installed.",
            "Install it with: pip install -r requirements.txt",
        )
    except subprocess.TimeoutExpired:
        raise ChannelError(
            "UPSTREAM_BROKEN",
            "yt-dlp timed out talking to YouTube.",
            "Retry in a minute; YouTube may be slow or blocking.",
        )
    if proc.returncode != 0:
        raise ChannelError(
            "UPSTREAM_BROKEN",
            "yt-dlp could not read this from YouTube.",
            "The video may be private, age-gated, or removed.",
        )
    return proc.stdout


def _video_item(data):
    description = (data.get("description") or "")[:500]
    return {
        "id": data.get("id"),
        "title": data.get("title"),
        "uploader": data.get("uploader"),
        "duration_seconds": data.get("duration"),
        "view_count": data.get("view_count"),
        "upload_date": data.get("upload_date"),
        "description": description,
        "url": data.get("webpage_url"),
    }


def video(url):
    """Info about one YouTube video (title, uploader, length, views)."""
    out = _run(["--dump-json", "--no-download", "--no-playlist", url])
    try:
        data = json.loads(out)
    except json.JSONDecodeError:
        raise ChannelError(
            "UPSTREAM_BROKEN",
            "yt-dlp returned output that is not valid JSON.",
            "YouTube may have changed its page format.",
        )
    return [_video_item(data)], "yt-dlp", {"url": url}


def search(query, limit=5):
    """Search YouTube. Returns up to `limit` video results."""
    out = _run(
        [
            "--dump-json",
            "--no-download",
            "--flat-playlist",
            "ytsearch%d:%s" % (limit, query),
        ]
    )
    items = []
    for line in out.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            continue
        items.append(_video_item(data))
    return items, "yt-dlp", {"query": query, "count": len(items)}


ACTIONS = {"video": video, "search": search}
