"""Shared HTTP helpers for agent-web-reader channels.

Every channel goes through here so network failures map to the same
error codes everywhere. Standard library only.
"""

import json
import urllib.error
import urllib.request

USER_AGENT = "agent-web-reader/0.1 (+https://github.com/prajwalsinha-ai/agent-web-reader)"


class ChannelError(Exception):
    """A channel failure that maps to one of the JSON envelope error codes."""

    def __init__(self, code, message, hint=None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.hint = hint


def _map_http_error(err):
    """Turn an HTTPError into a ChannelError with the right code."""
    if err.code == 404:
        return ChannelError("NOT_FOUND", "Upstream returned 404 for this resource.")
    if err.code in (401, 403):
        return ChannelError(
            "NEED_LOGIN",
            "Upstream returned %d: this resource needs a login." % err.code,
            "Log in once with the channel's own login flow, then retry.",
        )
    if err.code == 429:
        return ChannelError(
            "RATE_LIMITED",
            "Upstream rate limit hit (429).",
            "Wait a few minutes and retry; the backends are tried in order.",
        )
    return ChannelError(
        "UPSTREAM_BROKEN",
        "Upstream returned HTTP %d." % err.code,
        "The platform may have changed its API; try again later.",
    )


def fetch_json(url, headers=None, timeout=20):
    """GET a URL and parse the body as JSON. Raises ChannelError on failure."""
    req = urllib.request.Request(url, headers=_headers(headers))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as err:
        raise _map_http_error(err)
    except urllib.error.URLError as err:
        raise ChannelError(
            "UPSTREAM_BROKEN",
            "Could not reach %s (%s)." % (url, err.reason),
            "Check the network connection and retry.",
        )
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ChannelError(
            "UPSTREAM_BROKEN",
            "Upstream returned a body that is not valid JSON.",
            "The platform may have changed its response format.",
        )


def fetch_text(url, headers=None, timeout=20):
    """GET a URL and return the body as text. Raises ChannelError on failure."""
    req = urllib.request.Request(url, headers=_headers(headers))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            charset = resp.headers.get_content_charset() or "utf-8"
            return raw.decode(charset, "replace")
    except urllib.error.HTTPError as err:
        raise _map_http_error(err)
    except urllib.error.URLError as err:
        raise ChannelError(
            "UPSTREAM_BROKEN",
            "Could not reach %s (%s)." % (url, err.reason),
            "Check the network connection and retry.",
        )


def _headers(extra):
    headers = {"User-Agent": USER_AGENT}
    if extra:
        headers.update(extra)
    return headers
