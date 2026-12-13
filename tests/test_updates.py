"""Telling the player about a newer version on GitHub."""
import updates


def test_versions_compare_as_numbers():
    assert updates.parse("v1.4.0") == (1, 4, 0) and updates.parse("1.10") == (1, 10, 0)
    assert updates.parse("latest") is None and updates.parse("") is None
    assert updates.newer("1.10.0", "1.9.3") and updates.newer("v2.0", "1.99.99")
    assert not updates.newer("1.4.0", "1.4.0") and not updates.newer("1.3.9", "1.4.0")
    assert not updates.newer("junk", "1.0.0")


def test_only_a_newer_release_is_told(monkeypatch):
    page = "https://github.com/mentulatv/customclassic-chat/releases/tag/v9.0.0"
    monkeypatch.setattr(updates, "latest_release", lambda kind="app": ("9.0.0", page))
    told = []
    updates.check(told.append, current="1.4.0")
    assert told == [("update", ("9.0.0", page))]
    told.clear()
    updates.check(told.append, current="9.0.0")
    assert told == []


def test_offline_is_quiet(monkeypatch):
    def offline(kind="app"):
        raise OSError("no network")
    monkeypatch.setattr(updates, "latest_release", offline)
    told = []
    updates.check(told.append)
    assert told == []


def test_each_app_hears_only_about_its_own_releases():
    releases = [{"tag_name": "relay-v2.1.17", "html_url": "r17"}, {"tag_name": "relay-v2.1.16", "html_url": "r16"},
                {"tag_name": "v2.2.0", "html_url": "a220", "prerelease": True}, {"tag_name": "v2.1.15", "html_url": "a215"},
                {"tag_name": "v2.1.9", "html_url": "a219"}]
    assert updates.pick(releases, "relay") == ("2.1.17", "r17")
    assert updates.pick(releases, "app") == ("2.1.15", "a215")  # 2.1.15 > 2.1.9; a prerelease doesn't count
    assert updates.pick([{"tag_name": "relay-v2.1.16"}], "app") is None
    assert updates.tag_version("relay-v2.1.16", "app") is None and updates.tag_version("v2.1.15", "relay") is None
