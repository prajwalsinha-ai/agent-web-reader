"""Channel registry: one module per platform, same interface.

Every channel exposes:
- DESCRIPTION: one line for `reader.py channels`.
- NEEDS_LOGIN: True when at least one action needs the user's own login.
- ACTIONS: dict of action name -> function returning (items, backend, meta).
"""

from channels import browser, github, reddit, v2ex, web, youtube

CHANNELS = {
    "github": github,
    "v2ex": v2ex,
    "youtube": youtube,
    "web": web,
    "reddit": reddit,
    "browser": browser,
}

__all__ = ["CHANNELS"]
