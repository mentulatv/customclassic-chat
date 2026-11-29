"""Links in chat lines: which become clickable, written out how, and which may be opened."""
import links


def found(text):
    return [(text[a:z], url) for a, z, url in links.find(text)]


def test_discord_invites_in_every_form_become_discord_gg():
    assert found("LF guild discord.gg/maple4life pm me") == [("discord.gg/maple4life", "https://discord.gg/maple4life")]
    assert found("https://discord.com/invite/xyz-9")[0][1] == "https://discord.gg/xyz-9"
    assert found("discordapp.com/invite/Q1w2")[0][1] == "https://discord.gg/Q1w2"


def test_misreads_of_the_dot_and_slash_still_link():
    assert found("discord. gg/ GjyVTF5mgu !") == [("discord. gg/ GjyVTF5mgu", "https://discord.gg/GjyVTF5mgu")]
    assert found("discord,gg/abcd")[0][1] == "https://discord.gg/abcd"


def test_megaphones_from_the_chat_log():
    assert found("R> Guild! Canada! Discod: dsc.gg/canadar S") == [("dsc.gg/canadar", "https://dsc.gg/canadar")]
    assert found("R> Sleepywood (OG guild from OSM) ~ discord.gg/ethics ;joi")[0][1] == "https://discord.gg/ethics"
    assert found("discord.gg/ethics; join!")[0][1] == "https://discord.gg/ethics"


def test_trusted_sites_with_their_paths():
    assert found("(see www.youtube.com/watch?v=abc&t=10)")[0][1] == "https://www.youtube.com/watch?v=abc&t=10"
    assert found("clips.twitch.tv/FunnyClip-abc")[0][1] == "https://clips.twitch.tv/FunnyClip-abc"
    assert found("visit docs.google.com/document/d/1AbC/edit.")[0][1] == "https://docs.google.com/document/d/1AbC/edit"


def test_look_alikes_are_not_links():
    for text in ("mydiscord.gg/nope", "discord.gg/a", "discord.gg", "max.com is not", "evilx.com/a",
                 "google.com.evil.ru/x", "twitch.tv-fake.com/x", "user@x.com email", "example.com/x"):
        assert found(text) == [], text


def test_only_trusted_https_links_are_opened():
    assert links.trusted("https://dsc.gg/x") and links.trusted("https://docs.google.com/a")
    for url in ("http://discord.gg/x", "https://google.com.evil.ru/x", "https://evil.com@discord.gg/x",
                "https://example.com", "javascript:alert(1)"):
        assert not links.trusted(url), url
