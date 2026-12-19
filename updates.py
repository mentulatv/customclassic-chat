"""Telling the player when a newer CustomClassic Chat is out on GitHub.

Nothing is downloaded or installed: the app asks GitHub for its releases (the same public page anyone
can open) and, if one is newer than this one, shows a note with a link to it.

Two kinds of release share the repository: the guild relay, worked on and released often (tags
"relay-v2.1.16", always marked latest, so its download links can say releases/latest), and the full
chat app, a stable version released now and then (tags "v2.1.15", never marked latest). Each app only
hears about its own kind.
"""
from __future__ import annotations

import re

VERSION = "2.1.22"  # this version: bump it with every release (its tag is "v" + this)
REPO = "mentulatv/customclassic-chat"
DISCORD = "https://discord.gg/GjyVTF5mgu"  # our Discord: help, news of new versions
LIST = f"https://api.github.com/repos/{REPO}/releases?per_page=30"
RELEASES = f"https://github.com/{REPO}/releases"
PREFIX = {"app": "v", "relay": "relay-v"}  # each kind's tags


def parse(version: str) -> tuple[int, ...] | None:
    """ "v1.4.0" or "1.4" -> (1, 4, 0); None for anything else."""
    m = re.fullmatch(r"\s*v?(\d+)(?:\.(\d+))?(?:\.(\d+))?\s*", version or "")
    return tuple(int(n or 0) for n in m.groups()) if m else None


def newer(latest: str, current: str = VERSION) -> bool:
    a, b = parse(latest), parse(current)
    return bool(a and b and a > b)


def tag_version(tag: str, kind: str = "app") -> str | None:
    """ "relay-v2.1.16" -> "2.1.16" for the relay; None for another kind's tag or anything else."""
    tag = tag or ""
    if not tag.startswith(PREFIX[kind]):
        return None
    version = tag[len(PREFIX[kind]):]
    return version if parse(version) else None


def pick(releases: list, kind: str = "app") -> tuple[str, str] | None:
    """The newest published release of this kind in GitHub's list: (its version, its page)."""
    found = [(parse(v), v, str(r.get("html_url") or RELEASES)) for r in releases
             if not r.get("draft") and not r.get("prerelease") and (v := tag_version(str(r.get("tag_name") or ""), kind))]
    return max(found)[1:] if found else None


def latest_release(kind: str = "app") -> tuple[str, str] | None:
    """The newest release of this kind on GitHub: (its version, its page), or None when GitHub can't be asked."""
    import httpx
    r = httpx.get(LIST, timeout=10, headers={"Accept": "application/vnd.github+json",
                                             "User-Agent": f"CustomClassicChat/{VERSION}"})
    if r.status_code != 200:
        return None
    return pick(r.json(), kind)


def check(put, current: str = VERSION, kind: str = "app") -> None:
    """Ask GitHub once; a newer release of this kind goes to put as ("update", (version, page)). Quiet
    when offline."""
    try:
        found = latest_release(kind)
    except Exception:
        return
    if found and newer(found[0], current):
        put(("update", found))
