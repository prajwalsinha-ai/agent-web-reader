"""Browser channel: read login-walled pages with your own session.

Some platforms (X, LinkedIn, parts of Reddit) show nothing useful to
a plain HTTP request. This channel opens the page in a real Chromium
using a persistent profile folder that YOU log into yourself, once,
in a visible browser window. The tool never sees your password, never
types credentials, and never posts, likes, comments or messages.
Read-only, your account, your machine.

Use a secondary account for this. Platforms can flag automated
reading, and the account you care about should not be the one at risk.

Requires Playwright: pip install playwright && playwright install chromium
"""

from channels.http import ChannelError
from config import browser_profile_dir

DESCRIPTION = "Login-walled pages (X, LinkedIn) via your own browser session"
NEEDS_LOGIN = True


def _playwright():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise ChannelError(
            "BACKEND_UNAVAILABLE",
            "Playwright is not installed, so the browser channel "
            "cannot run.",
            "pip install playwright && playwright install chromium",
        )
    return sync_playwright


def login(url="https://x.com/login"):
    """Open a visible browser so the user can log in themselves.

    Blocks until the user closes the window. The session persists in
    the profile folder; nothing is typed by the tool.
    """
    sync_playwright = _playwright()
    profile = str(browser_profile_dir())
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            profile, headless=False)
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(url)
        print("Log in in the browser window, then close it. "
              "Your session stays in %s" % profile)
        try:
            page.wait_for_event("close", timeout=0)
        except Exception:
            pass
        context.close()
    return ([{"title": "Login session saved",
              "url": url,
              "text": "Profile: %s" % profile}],
            "browser", {"profile": profile})


def read(url, max_chars="12000"):
    """Read one page as clean text through the saved session."""
    sync_playwright = _playwright()
    profile = str(browser_profile_dir())
    limit = int(max_chars)
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            profile, headless=True)
        page = context.new_page()
        try:
            page.goto(url, wait_until="domcontentloaded",
                      timeout=45000)
            page.wait_for_timeout(2500)
            title = page.title()
            text = page.inner_text("body")
        except Exception as err:
            context.close()
            raise ChannelError(
                "UPSTREAM_BROKEN",
                "Browser read failed: %s" % err,
                "If this is a login wall, run: "
                "reader.py browser login <login-url>",
            )
        context.close()
    text = "\n".join(line.strip() for line in text.splitlines()
                     if line.strip())
    if _looks_like_login_wall(url, text):
        raise ChannelError(
            "NEED_LOGIN",
            "The page returned a login wall, not content.",
            "Run: reader.py browser login <login-url> and log in "
            "with a secondary account.",
        )
    return ([{"title": title, "url": url, "text": text[:limit]}],
            "browser", {"chars": min(len(text), limit),
                        "truncated": len(text) > limit})


def _looks_like_login_wall(url, text):
    lowered = text.lower()
    markers = ("log in to", "sign in to continue",
               "you must log in", "please log in")
    return len(text) < 600 and any(m in lowered for m in markers)


ACTIONS = {"read": read, "login": login}
