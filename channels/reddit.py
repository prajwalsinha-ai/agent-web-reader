"""Reddit channel (EXPERIMENTAL): read-only, via the user's own browser.

How login works here, honestly:
- Nothing here asks for or stores a password, and no account is created.
- Reading a public subreddit needs no login at all.
- Reading your own saved posts needs YOUR login. The tool opens a
  persistent browser profile folder (see config.browser_profile_dir)
  and checks for Reddit's session cookie (reddit_session). If it is
  not there, the action fails with NEED_LOGIN and tells you how to
  log in yourself: run `reader.py reddit-login`, which prints the
  profile folder, then start your own browser with that profile
  folder and log into Reddit yourself. The tool never touches your
  password and never copies cookies anywhere else.

Warning: Reddit can rate-limit or restrict accounts that are driven
by automation. Use a secondary account if you value your main one,
and keep this channel read-only: it never posts, comments or votes.
"""

import re

from channels.http import ChannelError
from config import browser_profile_dir

DESCRIPTION = "Reddit, read-only, in your own logged-in browser profile (experimental)."
NEEDS_LOGIN = True

_SESSION_COOKIE = "reddit_session"
_OLD_REDDIT = "https://old.reddit.com"


def has_session(cookies):
    """True when the cookie list holds a Reddit session cookie."""
    return any(c.get("name") == _SESSION_COOKIE for c in cookies or [])


def parse_old_reddit_titles(page_html):
    """Pull post titles out of an old.reddit.com listing page."""
    found = re.findall(
        r'<a[^>]+class="title[^"]*"[^>]*>(.*?)</a>',
        page_html,
        flags=re.S | re.I,
    )
    titles = []
    for raw in found:
        text = re.sub(r"<[^>]+>", "", raw)
        text = re.sub(r"\s+", " ", text).strip()
        if text and text not in titles:
            titles.append(text)
    return titles


def login_instructions():
    """How the user logs in themselves. No password is ever handled."""
    profile = browser_profile_dir()
    return (
        "To log into Reddit for this channel, do it yourself in your own browser:\n"
        "1. Start Chromium/Chrome with this profile folder:\n"
        "     chromium --user-data-dir=%s\n"
        "2. Log into Reddit in that window, then close the browser.\n"
        "3. Run `reader.py reddit saved` again.\n"
        "The tool never asks for your password and never copies cookies "
        "anywhere; it only reads the session cookie Reddit set."
        % profile
    )


def _open_context():
    """Open the persistent browser context. Raises NEED_SETUP without Playwright."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise ChannelError(
            "NEED_SETUP",
            "Playwright is not installed.",
            "Install it with: pip install -r requirements.txt",
        )
    playwright = sync_playwright().start()
    try:
        context = playwright.chromium.launch_persistent_context(
            str(browser_profile_dir()), headless=True
        )
    except Exception as err:
        playwright.stop()
        raise ChannelError(
            "UPSTREAM_BROKEN",
            "Could not start the browser: %s" % err,
            "Make sure Chromium is installed (playwright install chromium).",
        )
    return playwright, context


def _read_listing(context, path):
    page = context.new_page()
    try:
        page.goto(_OLD_REDDIT + path, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(1500)
        return parse_old_reddit_titles(page.content())
    except Exception as err:
        raise ChannelError(
            "UPSTREAM_BROKEN",
            "Reddit did not load: %s" % err,
            "Reddit may be blocking automated browsers; retry later.",
        )
    finally:
        page.close()


def subreddit(name):
    """Top post titles of a public subreddit. No login needed."""
    playwright, context = _open_context()
    try:
        titles = _read_listing(context, "/r/%s/" % name)
    finally:
        context.close()
        playwright.stop()
    items = [{"title": t} for t in titles]
    return items, "playwright", {"subreddit": name, "count": len(items)}


def saved():
    """Your own saved posts. Needs your Reddit login (NEED_LOGIN otherwise)."""
    playwright, context = _open_context()
    try:
        cookies = context.cookies()
        if not has_session(cookies):
            raise ChannelError(
                "NEED_LOGIN",
                "No Reddit session found in the browser profile.",
                "Run `reader.py reddit-login` and log into Reddit yourself first.",
            )
        titles = _read_listing(context, "/user/me/saved/")
    finally:
        context.close()
        playwright.stop()
    items = [{"title": t} for t in titles]
    return items, "playwright", {"count": len(items)}


ACTIONS = {"subreddit": subreddit, "saved": saved}
