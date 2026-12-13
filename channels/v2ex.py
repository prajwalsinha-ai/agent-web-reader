"""V2EX channel: public JSON API, no login needed."""

from channels.http import fetch_json

DESCRIPTION = "V2EX topics and members via the public JSON API."
NEEDS_LOGIN = False

_API = "https://www.v2ex.com/api"


def _topic(item):
    member = item.get("member") or {}
    node = item.get("node") or {}
    return {
        "id": item.get("id"),
        "title": item.get("title"),
        "url": item.get("url"),
        "replies": item.get("replies"),
        "author": member.get("username"),
        "node": node.get("title"),
    }


def latest():
    """Newest topics across V2EX."""
    data = fetch_json("%s/topics/latest.json" % _API)
    return [_topic(t) for t in data], "v2ex-api", {"count": len(data)}


def hot():
    """Hottest topics on V2EX right now."""
    data = fetch_json("%s/topics/hot.json" % _API)
    return [_topic(t) for t in data], "v2ex-api", {"count": len(data)}


def topic(topic_id):
    """One topic by id."""
    data = fetch_json("%s/topics/show.json?id=%s" % (_API, topic_id))
    if not data:
        from channels.http import ChannelError

        raise ChannelError("NOT_FOUND", "No V2EX topic with id %s." % topic_id)
    return [_topic(data[0])], "v2ex-api", {"id": topic_id}


def member(username):
    """One V2EX member."""
    data = fetch_json("%s/members/show.json?username=%s" % (_API, username))
    item = {
        "username": data.get("username"),
        "tagline": data.get("tagline"),
        "url": data.get("url"),
        "created": data.get("created"),
    }
    return [item], "v2ex-api", {"username": username}


ACTIONS = {"latest": latest, "hot": hot, "topic": topic, "member": member}
