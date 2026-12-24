#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import pytest

from conftest import at


def run(sf, ts=None, ids=(), filters=(), must_not=()):
    """The pages as (ids of the hits, ts, ids) triples."""
    result = []
    for hits, t, i in sf.pages(ts or at(0), set(ids), list(filters), list(must_not)):
        result.append(([h["_id"] for h in hits], t, i))
        # A loop that never ends must fail the test, not hang it
        if len(result) > 10:
            pytest.fail("pages does not end")
    return result


def fill(indexer, count, start=0, prefix="f"):
    for n in range(start, start + count):
        indexer.add(f"{prefix}{n:04d}", at(n))


def test_no_finding(sf, indexer):
    assert run(sf) == []
    assert len(indexer.calls) == 1


def test_one_page(sf, indexer):
    fill(indexer, 3)
    assert run(sf) == [(["f0000", "f0001", "f0002"], at(2), {"f0002"})]
    assert len(indexer.calls) == 1


def test_exactly_one_full_page(sf, indexer):
    fill(indexer, 500)
    pages = run(sf)
    assert [len(p[0]) for p in pages] == [500]
    # A full page may have a next one: the empty answer ends the loop
    assert len(indexer.calls) == 2


def test_one_over_a_full_page(sf, indexer):
    fill(indexer, 501)
    pages = run(sf)
    assert [len(p[0]) for p in pages] == [500, 1]
    assert pages[0][1:] == (at(499), {"f0499"})
    assert pages[1][1:] == (at(500), {"f0500"})
    assert len(indexer.calls) == 2


def test_ids_of_the_last_time_only_go_to_the_next_page(sf, indexer):
    fill(indexer, 498)
    indexer.add("x1", at(498))
    indexer.add("x2", at(498))
    indexer.add("x3", at(498))
    first, second = run(sf)
    # 500 hits: the 498 earlier ones and x1, x2. Only the ids of the last time are kept
    assert first[1:] == (at(498), {"x1", "x2"})
    assert second == (["x3"], at(498), {"x1", "x2", "x3"})


def test_same_time_across_two_pages_comes_once_each(sf, indexer):
    fill(indexer, 499)
    for n in range(1, 6):
        indexer.add(f"same{n}", at(499))
    sent = [i for ids, _, _ in run(sf) for i in ids]
    assert sorted(sent) == sorted([f"f{n:04d}" for n in range(499)] + [f"same{n}" for n in range(1, 6)])
    assert len(sent) == len(set(sent))


def test_same_time_across_three_pages_comes_once_each(sf, indexer):
    for n in range(1200):
        indexer.add(f"s{n:04d}", at(10))
    pages = run(sf)
    assert [len(p[0]) for p in pages] == [500, 500, 200]
    sent = [i for ids, _, _ in pages for i in ids]
    assert sorted(sent) == [f"s{n:04d}" for n in range(1200)]
    # The ids of the pages before are still excluded on the last one
    assert pages[2][2] == set(sent)


def test_new_time_forgets_the_old_ids(sf, indexer):
    for n in range(500):
        indexer.add(f"a{n:03d}", at(10))
    indexer.add("b", at(20))
    first, second = run(sf)
    assert first[2] == {f"a{n:03d}" for n in range(500)}
    assert second == (["b"], at(20), {"b"})
    # The second query asked for the later time only, with the ids of the first time out
    assert indexer.calls[1][2]["query"]["bool"]["filter"][0]["range"]["@timestamp"]["gte"] == at(10)


def test_cursor_ids_are_not_sent_again(sf, indexer):
    indexer.add("a", at(5))
    indexer.add("b", at(5))
    indexer.add("c", at(6))
    assert run(sf, ts=at(5), ids={"a"}) == [(["b", "c"], at(6), {"c"})]


def test_findings_before_the_cursor_are_not_sent(sf, indexer):
    indexer.add("old", at(4))
    indexer.add("new", at(5))
    assert run(sf, ts=at(5)) == [(["new"], at(5), {"new"})]


def test_nothing_after_the_settle_minute(sf, indexer):
    # The clock is at 12:00:00: the settle minute ends at 11:59:00.000
    indexer.add("settled", at(3540))
    indexer.add("too_new", at(3540, 1))
    indexer.add("now", at(3600))
    indexer.add("half_minute", at(3570))
    assert run(sf, ts=at(3000)) == [(["settled"], at(3540), {"settled"})]


def test_query_carries_the_filters_and_the_exclusions(sf, indexer):
    wanted = {"term": {"x": 1}}
    noise = {"term": {"y": 2}}
    run(sf, filters=[wanted], must_not=[noise], ids={"a"})
    method, path, body = indexer.calls[0]
    assert (method, path) == ("POST", "wazuh-findings-v5-*/_search")
    assert body["size"] == 500
    assert body["query"]["bool"]["filter"][1:] == [wanted]
    assert body["query"]["bool"]["must_not"] == [noise, {"ids": {"values": ["a"]}}]


def test_query_without_ids_has_no_ids_clause(sf, indexer):
    run(sf, must_not=[{"term": {"y": 2}}])
    assert indexer.calls[0][2]["query"]["bool"]["must_not"] == [{"term": {"y": 2}}]


@pytest.mark.parametrize("answer", [{"error": {"type": "search_phase_execution_exception"}}, {}, {"status": 503}])
def test_error_answer_raises(sf, indexer, answer):
    indexer.forced = [answer]
    with pytest.raises(RuntimeError, match="search failed"):
        run(sf)


def test_error_answer_on_the_second_page_raises(sf, indexer):
    fill(indexer, 500)
    pages = sf.pages(at(0), set(), [], [])
    hits, _, _ = next(pages)
    assert len(hits) == 500
    indexer.forced = [{"error": "boom"}]
    with pytest.raises(RuntimeError, match="search failed"):
        next(pages)


def test_indexer_that_cannot_be_reached_raises(sf, indexer):
    indexer.forced = [RuntimeError("curl failed: refused")]
    with pytest.raises(RuntimeError, match="curl failed"):
        run(sf)
