"""Links in chat lines, made clickable: Discord invites and their shorteners, and a short list of
well-known sites. Only these: a click never opens anything else, since anyone can type in chat.

Lines are read off the screen, so text recognition may put a space around a dot or slash, or
read a dot as a comma ("discord. gg/ abc", "discord,gg/abc"). Each link found is written out
properly (https://, no spaces) before it's opened; Discord's own invite forms all become
https://discord.gg/<code>."""
from __future__ import annotations

import re
from urllib.parse import urlsplit

# Discord invites and the invite shorteners guilds use in megaphones ("dsc.gg/canadar")
INVITE_HOSTS = ["discord.gg", "dsc.gg", "discord.me", "discord.io", "discord.link", "invite.gg", "disboard.org"]
# well-known sites people share in chat (a subdomain counts too: www., docs.google.com, clips.twitch.tv)
SITES = ["discord.com", "discordapp.com",
         "youtube.com", "youtu.be", "twitch.tv", "kick.com",
         "reddit.com", "redd.it", "imgur.com", "github.com", "x.com", "twitter.com", "bsky.app",
         "tiktok.com", "instagram.com", "google.com", "forms.gle", "wikipedia.org",
         "nexon.com", "nexon.net", "maplestory.wiki", "steampowered.com", "steamcommunity.com",
         "customclassic.chat", "mscw.chat"]
TRUSTED = INVITE_HOSTS + SITES


def host_pattern(host: str) -> str:
    return r"\s?[.,]\s?".join(re.escape(part) for part in host.split("."))


_HOSTS = "|".join(host_pattern(h) for h in sorted(TRUSTED, key=len, reverse=True))
LINK = re.compile(
    r"(?i)(?<![\w.@-])(?:https?\s?:\s?/\s?/\s?)?"          # https:// (often left out)
    r"((?:[a-z0-9-]+\s?\.\s?)*?(?:" + _HOSTS + r"))\b(?![.-]\w)"  # a trusted host (a subdomain too), not inside a longer one
    r"(?:\s?/\s?([\w\-.~/?#=&%+:@]*))?")                   # its path, up to a space
DISCORD_INVITE = re.compile(r"(?i)^(?:www\.)?(?:discord(?:app)?\.com/invite)/([A-Za-z0-9-]{2,32})")
TRAILING = ".,;:!?)]}'\""


def find(text: str) -> list[tuple[int, int, str]]:
    """(start, end, link) of each trusted link in a chat line, the link written out properly."""
    out = []
    for m in LINK.finditer(text):
        host = re.sub(r"\s", "", m.group(1)).replace(",", ".").lower()
        path, end = m.group(2) or "", m.end()
        while path and path[-1] in TRAILING:  # "discord.gg/ethics;" or "(youtu.be/abc)": not the link's
            path, end = path[:-1], end - 1
        invite = DISCORD_INVITE.match(f"{host}/{path}")
        if invite:
            host, path = "discord.gg", invite.group(1)
        if host.removeprefix("www.") in INVITE_HOSTS and not re.fullmatch(r"[A-Za-z0-9-]{2,40}(?:/[\w-]*)*", path):
            continue  # an invite host needs its code ("discord.gg" on its own, or "discord.gg/a", isn't one)
        while m.group(0)[end - m.start() - 1:end - m.start()].isspace():
            end -= 1
        out.append((m.start(), end, f"https://{host}" + (f"/{path}" if path else "")))
    return out


def trusted(url: str) -> bool:
    """Whether a link may be opened: https, on one of the trusted hosts (or a subdomain of one)."""
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    host = (parts.hostname or "").lower()
    return parts.scheme == "https" and not parts.username and not parts.port and \
        any(host == h or host.endswith("." + h) for h in TRUSTED)


def open_link(url: str) -> None:
    import webbrowser
    if trusted(url):
        webbrowser.open(url)
