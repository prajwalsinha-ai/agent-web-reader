"""Config for agent-web-reader.

All state lives in one folder under the user's home directory, created
with owner-only permissions. No passwords, tokens or cookies are ever
written here by the tool itself: a GitHub token is only read from the
GITHUB_TOKEN environment variable when the user sets it, and browser
login state lives in the profile folder the user logs into themselves.
"""

import json
import os
from pathlib import Path


def config_dir():
    """Return the config folder, creating it with mode 0o700 if needed."""
    directory = Path.home() / ".config" / "agent-web-reader"
    directory.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(directory, 0o700)
    except OSError:
        pass
    return directory


def browser_profile_dir():
    """Folder for the experimental browser channel's persistent profile."""
    directory = config_dir() / "browser-profile"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def load_config():
    """Read config.json if it exists, otherwise return defaults."""
    path = config_dir() / "config.json"
    if not path.exists():
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def github_token():
    """Optional GitHub token from the environment only. Never stored."""
    return os.environ.get("GITHUB_TOKEN") or None
