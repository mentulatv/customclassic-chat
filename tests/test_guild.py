"""Guild chat to Discord, peer to peer: apps hearing each other's readings agree on one post."""
import guild_relay as g


def test_guild_codes():
    assert g.guild_key(" abcd efgh jklm ") == "ABCD-EFGH-JKLM" == g.guild_key("ABCD-EFGH-JKLM")
    # anything else of letters and digits is a custom code (only the bot's owner binds one), in capitals
    assert g.guild_key("GuildTest") == "GUILDTEST" == g.guild_key(" guildtest ")
    assert g.guild_key("ABCD-EFGH-1234") == "ABCDEFGH1234"
    assert g.guild_key("short") == "" and g.guild_key("x" * 25) == ""
    assert g.guild_key("two words!") == "" and g.guild_key("") == "" and g.guild_key("guild_test") == ""
    assert len(g.new_code()) == 14 and g.guild_key(g.new_code())
    assert g.bot_invite("MTIzNDU2Nzg5MDEyMzQ1Njc4.x.y").endswith("client_id=123456789012345678&scope=bot&permissions=66560")


def test_only_the_guild_can_read_its_channel():
    a, b = g.Seal("ABCD-EFGH-JKLM"), g.Seal("ABCD-EFGH-JKLN")
    blob = a.seal({"t": "hi"})
    assert a.open(blob) == {"t": "hi"} and b.open(blob) is None and a.topic != b.topic
    assert b"hi" not in blob  # sealed, not just encoded


class Net:
    """Stands in for the brokers: what one app says, every app hears (each once)."""

    def __init__(self):
        self.apps, self.posted = [], []

    def app(self, reader, share=True, source="guild", tab=False, admin=None):
        got = []
        peer = g.GuildPeer("ABCD-EFGH-JKLM", reader, got.append, share, tab, source, admin=admin,
                           cfg={"webhook": "https://discord.com/api/webhooks/1/x"}, connect=False,
                           post=lambda url, user, text, *_: self.posted.append((user, text)))
        peer.say = lambda data, retain=False, sub="chat", p=peer: [
            other.heard(p.seal.seal({**data, "id": str(len(self.posted)) + reader + str(id(data)), "from": reader}),
                        now=self.now) for other in self.apps if other is not p]
        peer.got = got
        self.apps.append(peer)
        return peer

    now = 100.0


def msg(text, kind="guild", name="Rowan", stamp="18:49"):
    return {"kind": kind, "name": name, "body": text, "stamp": stamp}


def test_three_members_reading_one_message_post_it_once():
    net = Net()
    a, b, c = net.app("pc-bbb"), net.app("pc-aaa"), net.app("pc-ccc")
    a.send(msg("anyone up for zakurn tonight?"), now=100)  # read a little differently
    b.send(msg("anyone up for zakum tonight?"), now=100.4)
    c.send(msg("anyone up for zakum tonight?"), now=101)
    assert sum(p.decide(now=102) for p in net.apps) == 0  # still waiting for readings
    assert sum(p.decide(now=104) for p in net.apps) == 1  # one post, by one app
    assert net.posted == [("Rowan · guild", "anyone up for zakum tonight?")]  # the wording most saw
    a.send(msg("anyone up for zakum tonight?"), now=110)  # read again later: already decided
    assert sum(p.decide(now=120) for p in net.apps) == 0


def test_the_lowest_id_among_those_who_saw_it_posts():
    net = Net()
    a, _ = net.app("pc-aaa"), net.app("pc-bbb", share=False)  # the second doesn't share: never the poster
    a.send(msg("gl everyone"), now=100)
    for p in net.apps:
        p.decide(now=104)
    assert net.posted == [("Rowan · guild", "gl everyone")]


def test_only_the_chosen_kind_is_ever_shared():
    net = Net()
    a, b = net.app("pc-aaa"), net.app("pc-bbb")
    for kind in ("map", "whisper", "buddy", "party", "mega", "system"):
        a.send(msg("secret", kind=kind), now=100)  # only guild chat ever goes
    assert all(not p.matcher.pending for p in net.apps)
    net.app("pc-ccc", source="whisper").send(msg("test whisper", kind="whisper"), now=100)
    assert not b.matcher.pending  # not even when asked to
    a.send(msg("zakum at 8"), now=100)
    assert b.matcher.pending


def test_the_discord_tab_and_guildcode_through_the_admins_app():
    net = Net()
    admin = net.app("pc-adm", share=False, admin={"name": "Nimbus", "webhook": "https://discord.com/api/webhooks/1/x",
                                                   "webhook_id": "1", "channel_id": "555", "bot": "token"})
    member = net.app("pc-mem", share=False, tab=True)
    pages = [[{"id": "10", "content": "old", "author": {"username": "x"}}],
             [{"id": "11", "content": "see you at 8!", "author": {"global_name": "Pippa"}},
              {"id": "12", "content": "gl everyone", "webhook_id": "1", "author": {}},  # our own relayed line
              {"id": "13", "content": "!guildcode", "author": {"username": "newbie"}}]]
    admin.read = lambda token, channel, after: pages.pop(0)
    member.say({"t": "hi", "share": False, "tab": True})  # a member wants the Discord tab
    admin.read_discord(now=100)  # the first look: only marks where to start
    admin.read_discord(now=103)
    assert [(m[1]["name"], m[1]["body"]) for m in member.got if m[0] == "msg"] == [("Pippa", "see you at 8!")]
    assert net.posted and "ABCD-EFGH-JKLM" in net.posted[-1][1]  # the answer to !guildcode, in the channel


def test_a_closed_guild_stops_sharing():
    net = Net()
    a = net.app("pc-aaa")
    net.app("pc-adm", share=False, admin={"name": "N", "webhook": "https://discord.com/api/webhooks/1/x"}).close_guild()
    a.send(msg("after closing"), now=100)
    assert not a.matcher.pending


def test_leaving_never_waits_for_a_broker_and_hears_nothing_after():
    import time
    import guild_relay as gr

    class SlowBroker:  # a broker still connecting: letting it go takes seconds
        def disconnect(self):
            pass

        def loop_stop(self):
            time.sleep(3)

    heard = []
    peer = gr.GuildPeer("GUILDTEST", "r1", heard.append, True, True, connect=False)
    peer.clients = [SlowBroker()]
    t = time.perf_counter()
    peer.stop()
    assert time.perf_counter() - t < 0.2
    peer.heard(peer.seal.seal({"t": "say", "text": "hi", "id": "x1", "from": "r2"}))
    assert heard == []


def test_the_online_list_names_who_has_the_app_open():
    import guild_relay as gr
    me = gr.GuildPeer("GUILDTEST", "r1", lambda e: None, True, True, connect=False)
    me.game_name = "QuestGuy"
    other = gr.GuildPeer("GUILDTEST", "r2", lambda e: None, True, True, connect=False)
    other.game_name = "Bewitching"
    assert other.hello()["game"] == "Bewitching" and "login" not in other.hello()
    me.heard(other.seal.seal({**other.hello(), "id": "h1", "from": "r2"}), now=1000.0)
    me.heard(other.seal.seal({"t": "hi", "share": True, "tab": True, "id": "h2", "from": "r3"}), now=1000.0)  # an older app
    assert me.online(now=1010.0) == ["QuestGuy", "?", "Bewitching"]
    assert me.online(now=1200.0) == ["QuestGuy"]  # gone quiet for over 90 s


def test_relay_mask_keeps_only_purple():
    import numpy as np
    import relay_app
    px = np.array([[[225, 172, 254], [255, 255, 255], [230, 230, 230], [200, 200, 215], [255, 220, 0]]], dtype=np.uint8)
    m = relay_app.lilac(px)[0]
    assert m[0] == 255           # guild lilac
    assert (m[1:] == 0).all()    # white, grey-white, bluish white, yellow notice


def test_relay_knows_a_line_that_moved_up():
    import numpy as np
    from PIL import Image, ImageDraw
    import relay_app
    def chat(rows):
        img = Image.new("L", (300, 60)); d = ImageDraw.Draw(img)
        for y, text in rows:
            d.text((4, y), text, fill=255)
        return np.asarray(img)
    first = chat([(40, "[05:32] QuestGuy : (all")])
    moved = chat([(24, "[05:32] QuestGuy : (all"), (40, "[05:33] Other : hello")])
    a, b = relay_app.ink(first, 40, 52), relay_app.ink(moved, 24, 36)
    other = relay_app.ink(moved, 40, 52)
    assert relay_app.same_ink(a, b)
    assert not relay_app.same_ink(a, other)
    seen = relay_app.SeenInk(); seen.add(a, 0)
    assert seen.seen(b, 10) and not seen.seen(other, 10) and not seen.seen(b, 20 * 60 + 1)


def test_relay_follows_the_chat_scrolling():
    import numpy as np
    import relay_app
    rng = np.random.default_rng(1)
    scene = rng.integers(0, 255, (16 * 8, 200, 3)).astype(np.int16)  # 8 rows of "text", each 16 px
    moved_up = np.concatenate([scene[32:], rng.integers(0, 255, (32, 200, 3)).astype(np.int16)])
    assert relay_app.scrolled(scene, moved_up, 16) == 32         # two new lines
    assert relay_app.scrolled(scene, scene, 16) == 0             # nothing moved
    assert relay_app.scrolled(scene, rng.integers(0, 255, scene.shape).astype(np.int16), 16) is None  # all new


def test_readings_placed_by_the_line_above_are_one_message():
    import guild_relay as g
    m = g.Matcher()
    above = "05:27 Cins: O"
    assert m.add("a", {"stamp": "05:32", "speaker": "QuestGuy", "text": "(all", "kind": "guild", "after": above}, 0)
    # another member over another map reads it worse, but after the same line: the same message
    m.add("b", {"stamp": "05:32", "speaker": "Questuy", "text": "y (ll", "kind": "guild", "after": above}, 0.5)
    # without that context it would have been a second message
    m.add("c", {"stamp": "05:32", "speaker": "QuestGuy", "text": "y (ll", "kind": "guild"}, 0.6)
    # a different line by the same speaker in the same minute stays its own message
    m.add("a", {"stamp": "05:32", "speaker": "QuestGuy", "text": "brb going to town", "kind": "guild", "after": above}, 0.7)
    due = m.due(10)
    assert [(set(p.versions), sorted(p.readers)) for p in due] == [
        ({"(all", "y (ll"}, ["a", "b"]), ({"y (ll"}, ["c"]), ({"brb going to town"}, ["a"])]


def test_posts_carry_the_characters_classicrank_details():
    asked = []
    found = {"questguy": {"name": "QuestGuy", "level": 31, "job": "Page", "photo": "https://classicrank.com/p.png"}}
    profiles = g.Profiles(fetch=lambda n: asked.append(n) or found.get(n.casefold()))
    assert g.profile_label(profiles.get("questguy", now=0)) == "QuestGuy · Lv. 31 Page"
    assert profiles.get("QuestGuy", now=10) and asked == ["questguy"]  # kept: asked once
    assert profiles.get("Nobody", now=0) is None and profiles.get("y (ll", now=0) is None  # misreads never asked
    assert asked == ["questguy", "Nobody"]
    posted = []
    peer = g.GuildPeer("GUILDTEST", "r1", lambda e: None, True, False, connect=False, cfg={"webhook": "w"},
                        post=lambda url, user, text, avatar="": posted.append((user, avatar)), profile=profiles.get)
    peer.matcher.add("r1", {"stamp": "12:00", "speaker": "QuestGuy", "text": "hi all", "kind": "guild"}, now=0)
    peer.decide(now=100)
    assert posted == [("QuestGuy · Lv. 31 Page", "https://classicrank.com/p.png")]


def test_a_misread_name_is_looked_up_as_it_most_likely_was():
    asked = []
    found = {n.casefold(): {"name": n, "level": 80, "job": "Fighter", "photo": "p"} for n in ("IAmSoSpecial", "Littlewall", "Wille")}
    profiles = g.Profiles(fetch=lambda n: asked.append(n) or found.get(n.casefold()))
    assert profiles.get("lAmSoSpecial", now=0)["name"] == "IAmSoSpecial"  # a capital I read as l
    assert profiles.get("Littlewaii", now=0)["name"] == "Littlewall"      # "ll" read as "ii"
    assert profiles.get("Littlewali", now=0)["name"] == "Littlewall"
    assert asked == ["lAmSoSpecial", "IAmSoSpecial", "Littlewaii", "Littlewall", "Littlewali", "Littlewall"]
    profiles.names.add("Wille")
    assert profiles.get("WiIle", now=0)["name"] == "Wille"  # matched to a name it already knows
    assert profiles.get("Joel", now=0) is None and asked[-1] == "Joel"  # nothing to guess: asked once
    assert g.name_guesses("Littlewall") == [] and g.name_guesses("Bob") == []


def test_garbled_readings_are_not_shared():
    """What a blurred or squashed capture reads (seen in a real guild): never posted."""
    m = g.Matcher()
    junk = [("i18SL181udisb", "Hör.."), ("o7", "domhatarclericsochhowmenl"), ("tile", "irierltclericrer.4me.e.Lee"),
            ("Toti", "mest halance chanaas til hiah leuol mans10.2Ar.-7.AmL.me5Lbalance")]
    for speaker, text in junk:
        assert not g.readable(speaker, text)
        assert not m.add("web", {"stamp": "18:25", "speaker": speaker, "text": text, "kind": "guild"}, 0)
    for speaker, text in [("ARO7ANE", "dom hatar clerics och bowmen"), ("Toti", "og"),
                          ("Wille", "https://www.youtube.com/watch?v=abcdefghijk123"), ("Wille", "我们今天一起去打怪吧然后去组队任务好不好呀朋友们")]:
        assert g.readable(speaker, text)
    assert m.add("app", {"stamp": "18:25", "speaker": "ARO7ANE", "text": "dom hatar clerics och bowmen", "kind": "guild"}, 0)
    assert [p.best() for p in m.due(10)] == ["dom hatar clerics och bowmen"]
