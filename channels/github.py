"""GitHub channel: public REST API, no login needed.

Optional token: set GITHUB_TOKEN in the environment for the higher
rate limit. The token is read, never stored or printed.
"""

from channels.http import ChannelError, fetch_json
from config import github_token

DESCRIPTION = "Public GitHub repos, users and search via the REST API."
NEEDS_LOGIN = False

_API = "https://api.github.com"


def _headers():
    headers = {"Accept": "application/vnd.github+json"}
    token = github_token()
    if token:
        headers["Authorization"] = "Bearer " + token
    return headers


def repo(owner, repo):
    """One public repo: stars, forks, language, licence, description."""
    data = fetch_json("%s/repos/%s/%s" % (_API, owner, repo), _headers())
    licence = data.get("license") or {}
    item = {
        "full_name": data.get("full_name"),
        "description": data.get("description"),
        "stars": data.get("stargazers_count"),
        "forks": data.get("forks_count"),
        "language": data.get("language"),
        "license": licence.get("spdx_id") or licence.get("name"),
        "topics": data.get("topics") or [],
        "url": data.get("html_url"),
        "created_at": data.get("created_at"),
    }
    return [item], "github-api", {"owner": owner, "repo": repo}


def user(username):
    """One public GitHub user."""
    data = fetch_json("%s/users/%s" % (_API, username), _headers())
    item = {
        "login": data.get("login"),
        "name": data.get("name"),
        "bio": data.get("bio"),
        "public_repos": data.get("public_repos"),
        "followers": data.get("followers"),
        "following": data.get("following"),
        "url": data.get("html_url"),
    }
    return [item], "github-api", {"username": username}


def search(query, per_page=5):
    """Search public repos. Returns up to per_page matches."""
    data = fetch_json(
        "%s/search/repositories?q=%s&per_page=%d&sort=stars" % (_API, _quote(query), per_page),
        _headers(),
    )
    items = []
    for hit in data.get("items") or []:
        items.append(
            {
                "full_name": hit.get("full_name"),
                "description": hit.get("description"),
                "stars": hit.get("stargazers_count"),
                "language": hit.get("language"),
                "url": hit.get("html_url"),
            }
        )
    return items, "github-api", {"query": query, "total": data.get("total_count")}


def _quote(text):
    from urllib.parse import quote_plus

    return quote_plus(text)


ACTIONS = {"repo": repo, "user": user, "search": search}
