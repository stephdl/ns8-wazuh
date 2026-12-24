#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import json

import pytest

from conftest import at

FIRST_RUN = "2026-10-20T11:59:00.000Z"


def test_load_first_run_starts_now(sf):
    # One settle minute before the clock: now itself is not searchable yet
    assert sf.Cursor("c.cursor").load() == (FIRST_RUN, set())


@pytest.mark.parametrize("content", ["", "{", "not json", '{"ts": '])
def test_load_broken_file_starts_now(sf, state_dir, content):
    (state_dir / "c.cursor").write_text(content)
    assert sf.Cursor("c.cursor").load() == (FIRST_RUN, set())


@pytest.mark.parametrize("content", ['{"ts": "2026-10-20T11:00:00.000Z"}', '{"ids": ["a"]}', "{}"])
def test_load_file_with_a_missing_key_starts_now(sf, state_dir, content):
    (state_dir / "c.cursor").write_text(content)
    assert sf.Cursor("c.cursor").load() == (FIRST_RUN, set())


def test_load_saved_position_comes_back(sf, state_dir):
    (state_dir / "c.cursor").write_text('{"ts": "2026-10-20T11:00:00.000Z", "ids": ["b", "a"]}')
    assert sf.Cursor("c.cursor").load() == ("2026-10-20T11:00:00.000Z", {"a", "b"})


def test_first_run_does_not_send_the_history(sf, indexer):
    for name, stamp in [("old", "2026-01-01T00:00:00.000Z"), ("before", at(3539, 999)),
                        ("edge", at(3540)), ("after", at(3570))]:
        indexer.add(name, stamp)
    ts, ids = sf.Cursor("c.cursor").load()
    sent = [h["_id"] for hits, _, _ in sf.pages(ts, ids, [], []) for h in hits]
    # "after" is newer than the settle minute: the next run takes it
    assert sent == ["edge"]


def test_save_then_load(sf):
    cursor = sf.Cursor("c.cursor")
    cursor.save("2026-10-20T11:00:00.000Z", {"b", "a"})
    assert cursor.load() == ("2026-10-20T11:00:00.000Z", {"a", "b"})


def test_save_writes_the_ids_sorted(sf, state_dir):
    sf.Cursor("c.cursor").save("2026-10-20T11:00:00.000Z", {"b", "c", "a"})
    assert json.loads((state_dir / "c.cursor").read_text()) == {"ts": "2026-10-20T11:00:00.000Z",
                                                                "ids": ["a", "b", "c"]}


def test_save_replaces_the_old_position(sf):
    cursor = sf.Cursor("c.cursor")
    cursor.save("2026-10-20T11:00:00.000Z", {"a"})
    cursor.save("2026-10-20T11:05:00.000Z", {"b"})
    assert cursor.load() == ("2026-10-20T11:05:00.000Z", {"b"})


def test_save_leaves_no_temporary_file(sf, state_dir):
    sf.Cursor("c.cursor").save("2026-10-20T11:00:00.000Z", set())
    assert [p.name for p in state_dir.iterdir()] == ["c.cursor"]


def test_save_that_fails_keeps_the_old_position(sf, monkeypatch):
    cursor = sf.Cursor("c.cursor")
    cursor.save("2026-10-20T11:00:00.000Z", {"a"})

    def broken(data, f):
        f.write('{"ts": ')
        raise OSError("disk full")

    with monkeypatch.context() as patch:
        patch.setattr(sf.json, "dump", broken)
        with pytest.raises(OSError):
            cursor.save("2026-10-20T11:05:00.000Z", {"b"})
    assert cursor.load() == ("2026-10-20T11:00:00.000Z", {"a"})


def test_forget_removes_the_file(sf, state_dir):
    cursor = sf.Cursor("c.cursor")
    cursor.save("2026-10-20T11:00:00.000Z", {"a"})
    cursor.forget()
    assert not (state_dir / "c.cursor").exists()
    assert cursor.load() == (FIRST_RUN, set())


def test_forget_without_a_file_is_fine(sf):
    sf.Cursor("c.cursor").forget()
