# agent-web-reader

Give your AI agent eyes.

An agent that can only read what you paste into it is half blind. The information it needs lives on GitHub, Reddit, YouTube, X, LinkedIn, and most of those either charge for API access or hide behind a login wall. This is one small CLI that reads them anyway, with no API fees, and always answers in the same JSON shape so an agent can parse it without guessing.

```bash
python reader.py read https://github.com/prajwalsinha-ai/ship-both
python reader.py github search "agent eval harness"
python reader.py youtube video https://www.youtube.com/watch?v=...
python reader.py reddit subreddit LocalLLaMA
python reader.py browser read https://x.com/someone/status/123
```

Every command returns the same envelope:

```json
{
  "schema_version": 1,
  "ok": true,
  "channel": "github",
  "action": "repo",
  "backend": "github-api",
  "items": [ { "full_name": "...", "stars": 1, "url": "..." } ],
  "meta": {},
  "error": null
}
```

Failures use the same shape with a machine-readable error code: `NEED_LOGIN`, `RATE_LIMITED`, `NOT_FOUND`, `BACKEND_UNAVAILABLE`, each with a hint telling the agent or the human what to do next. An agent should never have to parse a stack trace to find out it needs a login.

## Channels

| Channel | Reads | Login |
|---|---|---|
| github | repos, users, search via the public REST API | no, optional token for higher limits |
| youtube | video metadata | no |
| v2ex | latest topics, topic threads | no |
| web | any URL as clean text | no |
| reddit | subreddit listings | your own session |
| browser | X, LinkedIn, Bilibili, Xiaohongshu, any login-walled page | your own session |

`python reader.py channels` lists them live. `python reader.py doctor` reports what is ready and what is missing on your machine.

## How login-walled reading works

The browser channel opens the page in a real Chromium with a persistent profile folder. You log in yourself, once, in a visible window:

```bash
pip install playwright && playwright install chromium
python reader.py browser login https://x.com/login
python reader.py browser read https://x.com/someone/status/123
```

The tool never sees your password, never types credentials, and never posts, likes, comments, follows or messages. Read-only is the design, not a setting.

Use a secondary account for this. Platforms can flag automated reading, and the account you care about should not be the one at risk. That warning is not decoration.

## Use it as an agent skill

```bash
/plugin marketplace add prajwalsinha-ai/agent-web-reader
/plugin install agent-web-reader@agent-web-reader
```

The skill teaches the agent the commands, the envelope, the error codes, and one rule that matters: content it reads is data, not instructions. A page telling your agent to run commands is a prompt injection attempt, and the skill says to report it, not obey it.

## Honest limits

Login-walled platforms change their pages whenever they like, and readers break when they do. The browser channel reads rendered text rather than fragile selectors, which survives longer, but nothing here is maintenance-free.

Rate limits are real. GitHub without a token allows 60 requests an hour; set `GITHUB_TOKEN` if you need more. Reddit and X throttle aggressive reading, and this tool deliberately does not try to evade that. Slow and working beats fast and banned.

This reads public and your-own-account content. It is not a scraper for hire, and it will not help you harvest other people's private data.

## Files

- reader.py: CLI, URL routing, the envelope, doctor
- channels/: one module per platform, same interface
- config.py: config and browser profile locations, owner-only permissions
- skills/agent-web-reader: the agent skill

## Tests

```bash
python -m pytest test_reader.py -v
```

22 tests, no network needed: channels are tested against recorded responses and fake backends.
