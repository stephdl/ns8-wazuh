#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import json

import pytest

# The clock is at 2026-10-20T12:00:00, so a day ago is this
A_DAY_AGO = "2026-10-19T12:00:00.000Z"


def save(state_dir, ts, ids=()):
    (state_dir / "c.cursor").write_text(json.dumps({"ts": ts, "ids": list(ids)}))


def test_recent_cursor_is_unchanged(sf, indexer, state_dir):
    save(state_dir, "2026-10-20T10:00:00.000Z", ["a"])
    assert sf.catch_up(sf.Cursor("c.cursor"), [], []) == ("2026-10-20T10:00:00.000Z", {"a"}, 0)
    assert indexer.calls == []


def test_first_run_is_recent(sf, indexer):
    assert sf.catch_up(sf.Cursor("c.cursor"), [], []) == ("2026-10-20T11:59:00.000Z", set(), 0)
    assert indexer.calls == []


def test_cursor_of_exactly_a_day_is_unchanged(sf, indexer, state_dir):
    save(state_dir, A_DAY_AGO, ["a"])
    assert sf.catch_up(sf.Cursor("c.cursor"), [], []) == (A_DAY_AGO, {"a"}, 0)
    assert indexer.calls == []


def test_cursor_is_compared_on_the_seconds(sf, indexer, state_dir):
    # A longer fraction sorts before ".000Z" as text, but it is the same second
    save(state_dir, "2026-10-19T12:00:00.0000Z", ["a"])
    assert sf.catch_up(sf.Cursor("c.cursor"), [], []) == ("2026-10-19T12:00:00.0000Z", {"a"}, 0)
    assert indexer.calls == []


def test_cursor_one_second_older_than_a_day_moves(sf, indexer, state_dir):
    save(state_dir, "2026-10-19T11:59:59.000Z")
    assert sf.catch_up(sf.Cursor("c.cursor"), [], []) == (A_DAY_AGO, set(), 0)
    assert len(indexer.calls) == 1


def test_older_cursor_moves_to_a_day_ago_with_the_count(sf, indexer, state_dir):
    save(state_dir, "2026-10-17T08:00:00.000Z", ["sent"])
    indexer.add("sent", "2026-10-17T08:00:00.000Z")
    indexer.add("s1", "2026-10-17T08:00:00.000Z")
    indexer.add("s2", "2026-10-18T09:30:00.000Z")
    indexer.add("s3", "2026-10-19T11:59:59.999Z")
    # From a day ago on, the findings are sent: they are not skipped
    indexer.add("kept1", A_DAY_AGO)
    indexer.add("kept2", "2026-10-20T11:00:00.000Z")
    ts, ids, skipped = sf.catch_up(sf.Cursor("c.cursor"), [], [])
    assert (ts, ids, skipped) == (A_DAY_AGO, set(), 3)


def test_count_query_carries_the_filters_and_the_exclusions(sf, indexer, state_dir):
    save(state_dir, "2026-10-17T08:00:00.000Z", ["b", "a"])
    wanted = {"term": {"x": 1}}
    noise = {"term": {"y": 2}}
    sf.catch_up(sf.Cursor("c.cursor"), [wanted], [noise])
    method, path, body = indexer.calls[0]
    assert (method, path) == ("POST", "wazuh-findings-v5-*/_count")
    assert body["query"]["bool"]["filter"] == [
        {"range": {"@timestamp": {"gte": "2026-10-17T08:00:00.000Z", "lt": A_DAY_AGO}}}, wanted]
    assert body["query"]["bool"]["must_not"] == [noise, {"ids": {"values": ["a", "b"]}}]


def test_count_query_without_ids_has_no_ids_clause(sf, indexer, state_dir):
    save(state_dir, "2026-10-17T08:00:00.000Z")
    sf.catch_up(sf.Cursor("c.cursor"), [], [{"term": {"y": 2}}])
    assert indexer.calls[0][2]["query"]["bool"]["must_not"] == [{"term": {"y": 2}}]


def test_catch_up_does_not_save_the_cursor(sf, state_dir):
    save(state_dir, "2026-10-17T08:00:00.000Z", ["a"])
    sf.catch_up(sf.Cursor("c.cursor"), [], [])
    assert json.loads((state_dir / "c.cursor").read_text()) == {"ts": "2026-10-17T08:00:00.000Z", "ids": ["a"]}


@pytest.mark.parametrize("answer", [{"error": {"type": "x"}}, {}, {"status": 503}])
def test_error_answer_raises(sf, indexer, state_dir, answer):
    save(state_dir, "2026-10-17T08:00:00.000Z")
    indexer.forced = [answer]
    with pytest.raises(RuntimeError, match="count failed"):
        sf.catch_up(sf.Cursor("c.cursor"), [], [])


def test_indexer_that_cannot_be_reached_raises(sf, indexer, state_dir):
    save(state_dir, "2026-10-17T08:00:00.000Z")
    indexer.forced = [RuntimeError("curl failed: refused")]
    with pytest.raises(RuntimeError, match="curl failed"):
        sf.catch_up(sf.Cursor("c.cursor"), [], [])
