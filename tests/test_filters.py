

def test_discord_invites_in_chat_become_links():
    import customclassic_chat as mc
    assert mc.discord_links("LF guild discord.gg/maple4life pm me") == [(9, 30, "https://discord.gg/maple4life")]
    assert [u for _, _, u in mc.discord_links("https://discord.com/invite/xyz-9")] == ["https://discord.gg/xyz-9"]
    assert [u for _, _, u in mc.discord_links("discord. gg/ GjyVTF5mgu !")] == ["https://discord.gg/GjyVTF5mgu"]
    assert [u for _, _, u in mc.discord_links("discord,gg/abcd")] == ["https://discord.gg/abcd"]
    assert mc.discord_links("mydiscord.gg/nope") == [] and mc.discord_links("discord.gg/a") == []
