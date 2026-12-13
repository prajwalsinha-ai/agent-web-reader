"""Tests for agent-web-reader. Run: pytest test_reader.py -v

Network is mocked everywhere except the live demo, which is not part
of this suite: no test here touches the real internet.
"""

import io
import json
import urllib.error

import pytest

import reader
from channels import reddit as reddit_channel
from channels.http import ChannelError


class FakeHeaders:
    def get_content_charset(self):
        return "utf-8"


class FakeResponse:
    def __init__(self, body):
        self._body = body.encode("utf-8") if isinstance(body, str) else body
        self.headers = FakeHeaders()

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _http_error(url, code):
    return urllib.error.HTTPError(url, code, "error", {}, io.BytesIO(b""))


# --- envelope ---


def test_envelope_ok_shape():
    env = reader.envelope("github", "repo", backend="github-api", items=[{"a": 1}])
    assert env["schema_version"] == 1
    assert env["ok"] is True
    assert env["channel"] == "github"
    assert env["action"] == "repo"
    assert env["backend"] == "github-api"
    assert env["items"] == [{"a": 1}]
    assert env["error"] is None


def test_error_envelope_codes():
    env = reader.error_envelope("reddit", "saved", "NEED_LOGIN", "No session", "Log in first")
    assert env["ok"] is False
    assert env["error"]["code"] == "NEED_LOGIN"
    assert env["error"]["hint"] == "Log in first"
    assert env["items"] == []


def test_dispatch_unknown_channel():
    env = reader.dispatch("nope", "x")
    assert env["ok"] is False
    assert env["error"]["code"] == "UNKNOWN_CHANNEL"


def test_dispatch_unknown_action():
    env = reader.dispatch("github", "nope")
    assert env["ok"] is False
    assert env["error"]["code"] == "UNKNOWN_ACTION"


# --- github (mocked) ---


def test_github_repo_mocked(monkeypatch):
    payload = {
        "full_name": "prajwalsinha-ai/agent-app-tester",
        "description": "Test a web app like different people",
        "stargazers_count": 3,
        "forks_count": 0,
        "language": "Python",
        "license": {"spdx_id": "MIT"},
        "topics": ["testing"],
        "html_url": "https://github.com/prajwalsinha-ai/agent-app-tester",
        "created_at": "2026-12-10T00:00:00Z",
    }
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda req, timeout=20: FakeResponse(json.dumps(payload)),
    )
    env = reader.dispatch("github", "repo", "prajwalsinha-ai", "agent-app-tester")
    assert env["ok"] is True
    assert env["backend"] == "github-api"
    assert env["items"][0]["stars"] == 3
    assert env["items"][0]["license"] == "MIT"


def test_github_not_found_maps_to_error(monkeypatch):
    def boom(req, timeout=20):
        raise _http_error("https://api.github.com/repos/a/b", 404)

    monkeypatch.setattr("urllib.request.urlopen", boom)
    env = reader.dispatch("github", "repo", "a", "b")
    assert env["ok"] is False
    assert env["error"]["code"] == "NOT_FOUND"


def test_github_rate_limit_maps_to_error(monkeypatch):
    def boom(req, timeout=20):
        raise _http_error("https://api.github.com/x", 429)

    monkeypatch.setattr("urllib.request.urlopen", boom)
    env = reader.dispatch("github", "user", "someone")
    assert env["error"]["code"] == "RATE_LIMITED"


# --- v2ex (mocked) ---


def test_v2ex_latest_mocked(monkeypatch):
    payload = [
        {
            "id": 1,
            "title": "Hello V2EX",
            "url": "https://www.v2ex.com/t/1",
            "replies": 4,
            "member": {"username": "alice"},
            "node": {"title": "share"},
        }
    ]
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda req, timeout=20: FakeResponse(json.dumps(payload)),
    )
    env = reader.dispatch("v2ex", "latest")
    assert env["ok"] is True
    assert env["items"][0]["title"] == "Hello V2EX"
    assert env["items"][0]["author"] == "alice"


# --- youtube (mocked subprocess) ---


def test_youtube_video_mocked(monkeypatch):
    payload = {
        "id": "dQw4w9WgXcQ",
        "title": "Example Video",
        "uploader": "Example",
        "duration": 213,
        "view_count": 1000,
        "upload_date": "20091025",
        "description": "A description",
        "webpage_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    }

    class Proc:
        returncode = 0
        stdout = json.dumps(payload)

    monkeypatch.setattr("channels.youtube.subprocess.run", lambda *a, **k: Proc())
    env = reader.dispatch("youtube", "video", "https://www.youtube.com/watch?v=dQw4w9WgXcQ")
    assert env["ok"] is True
    assert env["backend"] == "yt-dlp"
    assert env["items"][0]["duration_seconds"] == 213


def test_youtube_missing_binary_needs_setup(monkeypatch):
    def boom(*a, **k):
        raise FileNotFoundError("no yt-dlp")

    monkeypatch.setattr("channels.youtube.subprocess.run", boom)
    env = reader.dispatch("youtube", "video", "https://www.youtube.com/watch?v=x")
    assert env["error"]["code"] == "NEED_SETUP"


# --- web (mocked) ---


def test_web_fetch_strips_html(monkeypatch):
    page = (
        "<html><head><title>  My  Page </title>"
        "<style>.x{color:red}</style></head>"
        "<body><script>var a=1;</script><p>Hello <b>world</b></p></body></html>"
    )
    monkeypatch.setattr(
        "urllib.request.urlopen", lambda req, timeout=20: FakeResponse(page)
    )
    env = reader.dispatch("web", "fetch", "https://example.com/")
    assert env["ok"] is True
    assert env["items"][0]["title"] == "My Page"
    assert "Hello world" in env["items"][0]["excerpt"]
    assert "var a=1" not in env["items"][0]["excerpt"]


# --- routing ---


def test_route_url_picks_channels():
    assert reader.route_url("https://github.com/prajwalsinha-ai/agent-app-tester")[:2] == (
        "github",
        "repo",
    )
    assert reader.route_url("https://github.com/prajwalsinha-ai")[:2] == ("github", "user")
    assert reader.route_url("https://www.v2ex.com/t/123456")[:2] == ("v2ex", "topic")
    assert reader.route_url("https://youtu.be/dQw4w9WgXcQ")[:2] == ("youtube", "video")
    assert reader.route_url("https://www.reddit.com/r/python/")[:2] == ("reddit", "subreddit")
    assert reader.route_url("https://example.com/something")[:2] == ("web", "fetch")


# --- reddit (pure helpers + mocked browser) ---


def test_reddit_session_detection():
    assert reddit_channel.has_session([{"name": "reddit_session", "value": "x"}]) is True
    assert reddit_channel.has_session([{"name": "other", "value": "x"}]) is False
    assert reddit_channel.has_session([]) is False


def test_reddit_title_parsing():
    html = (
        '<a class="title may-blank " href="/r/python/comments/1/x/">First post</a>'
        '<a class="title" href="/r/python/comments/2/y/">Second post</a>'
    )
    assert reddit_channel.parse_old_reddit_titles(html) == ["First post", "Second post"]


def test_reddit_saved_needs_login(monkeypatch):
    class FakeContext:
        def cookies(self):
            return []

        def close(self):
            pass

    class FakePlaywright:
        def stop(self):
            pass

    monkeypatch.setattr(
        "channels.reddit._open_context", lambda: (FakePlaywright(), FakeContext())
    )
    env = reader.dispatch("reddit", "saved")
    assert env["ok"] is False
    assert env["error"]["code"] == "NEED_LOGIN"


# --- CLI ---


def test_cli_channels_exit_0(capsys):
    assert reader.main(["channels"]) == 0
    out = capsys.readouterr().out
    data = json.loads(out)
    assert data["ok"] is True
    names = [item["name"] for item in data["items"]]
    assert "github" in names and "reddit" in names


def test_cli_unknown_command_exit_2():
    assert reader.main(["frobnicate"]) == 2


def test_cli_read_usage_exit_2():
    assert reader.main(["read"]) == 2


# --- browser channel, routing, doctor (added on completion) ---

from channels import browser as browser_channel
from reader import dispatch, doctor, route_url


def test_login_walled_hosts_route_to_browser():
    assert route_url("https://x.com/someone/status/123")[:2] == \
        ("browser", "read")
    assert route_url("https://www.linkedin.com/in/someone")[:2] == \
        ("browser", "read")
    assert route_url("https://example.com/page")[:2] == ("web", "fetch")


def test_browser_channel_registered():
    result = dispatch("browser", "nosuchaction")
    assert result["error"]["code"] == "UNKNOWN_ACTION"
    assert browser_channel.NEEDS_LOGIN is True
    assert set(browser_channel.ACTIONS) == {"read", "login"}


def test_login_wall_detection():
    assert browser_channel._looks_like_login_wall(
        "https://x.com", "Log in to X to continue")
    assert not browser_channel._looks_like_login_wall(
        "https://x.com", "real content " * 200)


def test_doctor_reports_channels():
    result = doctor()
    assert result["ok"] is True
    names = {row["channel"] for row in result["items"]}
    assert {"github", "reddit", "youtube", "v2ex", "web",
            "browser"} <= names
    assert "playwright_installed" in result["meta"]
