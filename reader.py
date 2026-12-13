#!/usr/bin/env python3
"""agent-web-reader: one command, one tidy JSON answer from the web.

A coding agent (or a person) asks for something on a platform and gets
back a standard JSON envelope, whatever the platform:

    python3 reader.py read https://github.com/prajwalsinha-ai/agent-app-tester
    python3 reader.py github repo prajwalsinha-ai prompt-injection-scanner
    python3 reader.py v2ex latest
    python3 reader.py youtube video https://www.youtube.com/watch?v=dQw4w9WgXcQ

Exit 0 = ok, 1 = the envelope reports an error, 2 = bad usage.
Read-only: nothing here posts, comments, likes or messages.
"""

import json
import sys
from urllib.parse import unquote, urlparse

from channels import CHANNELS
from channels.http import ChannelError
from channels import reddit as reddit_channel

SCHEMA_VERSION = 1


def envelope(channel, action, backend=None, items=None, meta=None, error=None):
    """The standard answer shape every channel returns."""
    return {
        "schema_version": SCHEMA_VERSION,
        "ok": error is None,
        "channel": channel,
        "action": action,
        "backend": backend,
        "items": items or [],
        "meta": meta or {},
        "error": error,
    }


def error_envelope(channel, action, code, message, hint=None):
    """An envelope for a failed call, with a machine-readable error code."""
    error = {"code": code, "message": message}
    if hint:
        error["hint"] = hint
    return envelope(channel, action, error=error)


def dispatch(channel, action, *args):
    """Run one channel action, trying its backends in order.

    Channels declare their backends internally and fall back on their
    own; the dispatcher only wraps the result in the envelope and maps
    failures to error codes.
    """
    mod = CHANNELS.get(channel)
    if mod is None:
        return error_envelope(
            channel,
            action,
            "UNKNOWN_CHANNEL",
            "No channel named %r." % channel,
            "Run `reader.py channels` to list the channels.",
        )
    func = mod.ACTIONS.get(action)
    if func is None:
        return error_envelope(
            channel,
            action,
            "UNKNOWN_ACTION",
            "Channel %r has no action %r." % (channel, action),
            "Run `reader.py channels` to list the channels.",
        )
    try:
        items, backend, meta = func(*args)
    except ChannelError as err:
        return error_envelope(channel, action, err.code, err.message, err.hint)
    except TypeError:
        return error_envelope(
            channel,
            action,
            "INVALID_PARAMS",
            "Wrong arguments for %s %s." % (channel, action),
            "Check the README for the action's arguments.",
        )
    except Exception as err:  # noqa: BLE001 - envelope must never crash
        return error_envelope(
            channel,
            action,
            "UPSTREAM_BROKEN",
            "Unexpected failure: %s" % err,
            "Retry; if it persists the channel needs a fix.",
        )
    return envelope(channel, action, backend=backend, items=items, meta=meta)


def route_url(url):
    """Pick (channel, action, args) from a URL. Unknown hosts -> web fetch."""
    parsed = urlparse(url)
    host = (parsed.netloc or "").lower().removeprefix("www.")
    path = unquote(parsed.path or "")

    if host in ("github.com",):
        parts = [p for p in path.split("/") if p]
        if len(parts) >= 2:
            return ("github", "repo", [parts[0], parts[1]])
        if len(parts) == 1:
            return ("github", "user", [parts[0]])
        return ("github", "search", [""])
    if host in ("v2ex.com",):
        parts = [p for p in path.split("/") if p]
        if len(parts) >= 2 and parts[0] == "t" and parts[1].isdigit():
            return ("v2ex", "topic", [parts[1]])
        return ("v2ex", "latest", [])
    if host in ("youtube.com", "youtu.be", "music.youtube.com"):
        return ("youtube", "video", [url])
    if host in ("reddit.com", "old.reddit.com"):
        parts = [p for p in path.split("/") if p]
        if len(parts) >= 2 and parts[0] == "r":
            return ("reddit", "subreddit", [parts[1]])
        return ("reddit", "subreddit", ["popular"])
    if host in ("x.com", "twitter.com", "linkedin.com",
                "bilibili.com", "xiaohongshu.com"):
        # Login-walled: read through the user's own browser session.
        return ("browser", "read", [url])
    return ("web", "fetch", [url])


def _print(result):
    print(json.dumps(result, indent=2, ensure_ascii=False))


def list_channels():
    rows = []
    for name, mod in sorted(CHANNELS.items()):
        rows.append(
            {
                "name": name,
                "description": mod.DESCRIPTION,
                "needs_login": mod.NEEDS_LOGIN,
                "actions": sorted(mod.ACTIONS),
            }
        )
    return envelope("reader", "channels", backend="registry", items=rows)


def doctor():
    """Report what is ready and what is missing, per channel."""
    import importlib.util
    import os

    from config import browser_profile_dir, config_dir

    checks = []
    for name, mod in sorted(CHANNELS.items()):
        checks.append({
            "channel": name,
            "needs_login": mod.NEEDS_LOGIN,
            "actions": sorted(mod.ACTIONS),
        })
    playwright = importlib.util.find_spec("playwright") is not None
    return envelope("reader", "doctor", backend="registry", items=checks,
                    meta={
                        "config_dir": str(config_dir()),
                        "browser_profile": str(browser_profile_dir()),
                        "playwright_installed": playwright,
                        "github_token_set": bool(
                            os.environ.get("GITHUB_TOKEN")),
                        "hint": None if playwright else
                        "Browser channel needs: pip install playwright "
                        "&& playwright install chromium",
                    })


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd = argv[0]

    if cmd == "channels":
        _print(list_channels())
        return 0

    if cmd == "doctor":
        _print(doctor())
        return 0

    if cmd == "reddit-login":
        print(reddit_channel.login_instructions())
        return 0

    if cmd == "read":
        if len(argv) != 2:
            print("usage: reader.py read <url>", file=sys.stderr)
            return 2
        channel, action, args = route_url(argv[1])
        result = dispatch(channel, action, *args)
        _print(result)
        return 0 if result["ok"] else 1

    if cmd in CHANNELS:
        if len(argv) < 2:
            print("usage: reader.py %s <action> [args...]" % cmd, file=sys.stderr)
            return 2
        result = dispatch(cmd, argv[1], *argv[2:])
        _print(result)
        return 0 if result["ok"] else 1

    print("unknown command %r (try: read, channels, or a channel name)" % cmd, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
