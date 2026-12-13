"""Plain web channel: fetch a page and return clean text, no login needed.

This is the fallback channel: any URL that no other channel claims
lands here. It only reads; it never submits forms or follows logins.
"""

import html as html_lib
import re

from channels.http import ChannelError, fetch_text

DESCRIPTION = "Plain web pages: title plus clean text, no login needed."
NEEDS_LOGIN = False

_EXCERPT_CHARS = 2000


def _clean_text(raw_html):
    """Strip scripts, styles and tags; unescape entities; collapse space."""
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw_html, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html_lib.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _title(raw_html):
    match = re.search(r"<title[^>]*>(.*?)</title>", raw_html, flags=re.S | re.I)
    if not match:
        return None
    return html_lib.unescape(re.sub(r"\s+", " ", match.group(1))).strip()


def fetch(url):
    """Fetch one page: title, word count and a text excerpt."""
    try:
        raw = fetch_text(url)
    except ChannelError as err:
        if err.code == "NEED_LOGIN":
            raise ChannelError(
                "NEED_LOGIN",
                "This page needs a login, and the web channel does not log in.",
                "Use the experimental browser channel for login-walled pages.",
            )
        raise
    text = _clean_text(raw)
    words = text.split()
    item = {
        "url": url,
        "title": _title(raw),
        "words": len(words),
        "excerpt": text[:_EXCERPT_CHARS],
    }
    return [item], "http", {"url": url, "words": len(words)}


ACTIONS = {"fetch": fetch}
