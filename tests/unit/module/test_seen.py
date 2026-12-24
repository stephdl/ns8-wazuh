#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import json

import pytest

# 2026-10-20T12:00:00Z, the frozen clock of the tests
NOW_TS = 1_792_497_600
DAY = 86400


def stored(state_dir, data):
    (state_dir / "seen.json").write_text(json.dumps(data))


def on_disk(state_dir):
    return json.loads((state_dir / "seen.json").read_text())


def login(user="alice", ip="1.2.3.4", service="ssh"):
    return {"user": {"name": user}, "source": {"ip": ip}, "service": {"type": service}}


def test_zone_key_joins_customer_user_address_and_service(sf):
    assert sf.zone_key("acme", login()) == "acme:alice:1.2.3.4:ssh"


def test_zone_key_without_a_customer(sf):
    assert sf.zone_key("", login()) == ":alice:1.2.3.4:ssh"


def test_zone_key_missing_fields_are_question_marks(sf):
    assert sf.zone_key("acme", {}) == "acme:?:?:?"


def test_first_login_is_reported_once(sf):
    seen = sf.SeenLogins("seen.json")
    assert seen.first("k") is True
    assert seen.first("k") is False
    assert seen.known("k") is True


def test_known_does_not_mark_a_login(sf):
    seen = sf.SeenLogins("seen.json")
    assert seen.known("k") is False
    assert seen.known("k") is False
    assert seen.first("k") is True


def test_one_alert_per_user_address_and_service(sf):
    seen = sf.SeenLogins("seen.json")
    assert seen.first(sf.zone_key("acme", login())) is True
    # Each of these differs from the first one by a single field
    assert seen.first(sf.zone_key("acme", login(user="bob"))) is True
    assert seen.first(sf.zone_key("acme", login(ip="1.2.3.5"))) is True
    assert seen.first(sf.zone_key("acme", login(service="imap"))) is True
    assert seen.first(sf.zone_key("beta", login())) is True
    # The first login again, after the four others
    assert seen.first(sf.zone_key("acme", login())) is False
    assert seen.first(sf.zone_key("acme", login(service="imap"))) is False


def test_add_marks_every_key(sf):
    seen = sf.SeenLogins("seen.json")
    seen.add(["k1", "k2"])
    assert seen.known("k1") and seen.known("k2")
    assert seen.first("k1") is False
    assert seen.first("k2") is False


def test_save_writes_the_time_of_each_key(sf, state_dir):
    seen = sf.SeenLogins("seen.json")
    seen.first("k1")
    seen.add(["k2", "k3"])
    seen.save()
    assert on_disk(state_dir) == {"k1": NOW_TS, "k2": NOW_TS, "k3": NOW_TS}


def test_save_leaves_no_temporary_file(sf, state_dir):
    seen = sf.SeenLogins("seen.json")
    seen.first("k")
    seen.save()
    assert sorted(p.name for p in state_dir.iterdir()) == ["seen.json"]


def test_save_then_load_in_a_new_run(sf, state_dir):
    first = sf.SeenLogins("seen.json")
    first.add(["k1", "k2"])
    first.save()
    second = sf.SeenLogins("seen.json")
    assert second.first("k1") is False
    assert second.first("k2") is False
    assert second.first("k3") is True


def test_not_saved_is_not_remembered(sf):
    sf.SeenLogins("seen.json").first("k")
    assert sf.SeenLogins("seen.json").first("k") is True


@pytest.mark.parametrize("age, known", [
    (0, True),
    (3600, True),
    (DAY - 1, True),
    (DAY, False),
    (DAY + 1, False),
    (3 * DAY, False),
])
def test_alert_again_after_a_day(sf, state_dir, age, known):
    stored(state_dir, {"k": NOW_TS - age})
    seen = sf.SeenLogins("seen.json")
    assert seen.known("k") is known
    assert seen.first("k") is not known


def test_only_the_old_keys_are_forgotten(sf, state_dir):
    stored(state_dir, {"old": NOW_TS - 2 * DAY, "recent": NOW_TS - 3600, "edge": NOW_TS - DAY})
    seen = sf.SeenLogins("seen.json")
    assert (seen.known("old"), seen.known("recent"), seen.known("edge")) == (False, True, False)


def test_save_drops_the_old_keys_and_keeps_the_time_of_the_others(sf, state_dir):
    stored(state_dir, {"old": NOW_TS - 2 * DAY, "recent": NOW_TS - 3600})
    seen = sf.SeenLogins("seen.json")
    seen.first("new")
    seen.save()
    assert on_disk(state_dir) == {"recent": NOW_TS - 3600, "new": NOW_TS}


def test_a_login_seen_again_after_a_day_gets_a_new_time(sf, state_dir):
    stored(state_dir, {"k": NOW_TS - DAY - 5})
    seen = sf.SeenLogins("seen.json")
    assert seen.first("k") is True
    seen.save()
    assert on_disk(state_dir) == {"k": NOW_TS}


def test_missing_file_starts_empty(sf):
    seen = sf.SeenLogins("seen.json")
    assert seen.known("k") is False


@pytest.mark.parametrize("content", ["", "{", "not json", '{"k": '])
def test_broken_file_starts_empty(sf, state_dir, content):
    (state_dir / "seen.json").write_text(content)
    seen = sf.SeenLogins("seen.json")
    assert seen.first("k") is True
    seen.save()
    assert on_disk(state_dir) == {"k": NOW_TS}


def test_empty_object_starts_empty(sf, state_dir):
    stored(state_dir, {})
    assert sf.SeenLogins("seen.json").first("k") is True
