#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import io
import json
import sys
import urllib.request

import pytest

from conftest import BEFORE_ALL, at, write_cursor

URL = "https://collector.example.org/in"
FIRST_RUN = "2026-10-20T11:59:00.000Z"


@pytest.fixture(autouse=True)
def environment(monkeypatch):
    monkeypatch.setenv("EXPORT_URL", URL)
    monkeypatch.delenv("EXPORT_SECRETS", raising=False)
    monkeypatch.delenv("TRAEFIK_HOST", raising=False)


class Endpoint:
    """The export endpoint behind post(). It notes the cursor file at each call, to see when it moves."""

    def __init__(self, sf, state_dir):
        self.posts = []
        self.cursors = []
        self.fail_at = {}
        self.state_dir = state_dir

    def __call__(self, url, token, hits):
        number = len(self.posts)
        path = self.state_dir / "export.cursor"
        self.cursors.append(json.loads(path.read_text()) if path.exists() else None)
        self.posts.append((url, token, [h["_id"] for h in hits]))
        if number in self.fail_at:
            raise self.fail_at[number]


@pytest.fixture
def endpoint(sf, state_dir, monkeypatch):
    endpoint = Endpoint(sf, state_dir)
    monkeypatch.setattr(sf, "post", endpoint)
    return endpoint


def saved(state_dir):
    return json.loads((state_dir / "export.cursor").read_text())


def add_many(indexer, count, first=0):
    for number in range(first, first + count):
        indexer.add(f"f{number:03d}", at(number))


def test_without_a_url_the_cursor_is_forgotten(sf, indexer, endpoint, state_dir, monkeypatch):
    monkeypatch.setenv("EXPORT_URL", "")
    write_cursor(state_dir, "export.cursor")
    assert sf.export(sf.Cursor("export.cursor")) == 0
    assert not (state_dir / "export.cursor").exists()
    assert endpoint.posts == []
    assert indexer.calls == []


def test_nothing_found_sends_nothing_and_saves_the_cursor(sf, indexer, endpoint, state_dir):
    assert sf.export(sf.Cursor("export.cursor")) == 0
    assert endpoint.posts == []
    # A quiet first run: the next one starts here
    assert saved(state_dir) == {"ts": FIRST_RUN, "ids": []}


def test_findings_go_out_by_one_hundred(sf, indexer, endpoint, state_dir):
    write_cursor(state_dir, "export.cursor")
    add_many(indexer, 250)
    sf.export(sf.Cursor("export.cursor"))
    assert [len(ids) for _, _, ids in endpoint.posts] == [100, 100, 50]
    assert endpoint.posts[0][2][0] == "f000"
    assert endpoint.posts[0][2][-1] == "f099"
    assert endpoint.posts[2][2][-1] == "f249"
    assert saved(state_dir) == {"ts": at(249), "ids": ["f249"]}


def test_exactly_one_hundred_is_one_batch(sf, indexer, endpoint, state_dir):
    write_cursor(state_dir, "export.cursor")
    add_many(indexer, 100)
    sf.export(sf.Cursor("export.cursor"))
    assert [len(ids) for _, _, ids in endpoint.posts] == [100]


def test_one_hundred_and_one_make_two_batches(sf, indexer, endpoint, state_dir):
    write_cursor(state_dir, "export.cursor")
    add_many(indexer, 101)
    sf.export(sf.Cursor("export.cursor"))
    assert [len(ids) for _, _, ids in endpoint.posts] == [100, 1]


def test_every_finding_is_sent_once_and_in_order(sf, indexer, endpoint, state_dir, monkeypatch):
    monkeypatch.setattr(sf, "PAGE", 7)
    monkeypatch.setattr(sf, "EXPORT_BATCH", 3)
    write_cursor(state_dir, "export.cursor")
    add_many(indexer, 20)
    sf.export(sf.Cursor("export.cursor"))
    assert [i for _, _, ids in endpoint.posts for i in ids] == [f"f{n:03d}" for n in range(20)]


def test_the_cursor_moves_after_each_page_only(sf, indexer, endpoint, state_dir, monkeypatch):
    monkeypatch.setattr(sf, "PAGE", 3)
    monkeypatch.setattr(sf, "EXPORT_BATCH", 2)
    write_cursor(state_dir, "export.cursor")
    add_many(indexer, 7)
    sf.export(sf.Cursor("export.cursor"))
    before = {"ts": BEFORE_ALL, "ids": []}
    page1, page2, page3 = ({"ts": at(n), "ids": [f"f{n:03d}"]} for n in (2, 5, 6))
    # Pages of 3, 3 and 1 findings, sent in batches of 2: two posts for each of the first two pages
    assert [len(ids) for _, _, ids in endpoint.posts] == [2, 1, 2, 1, 1]
    assert endpoint.cursors == [before, before, page1, page1, page2]
    assert saved(state_dir) == page3


@pytest.mark.parametrize("failing", range(5))
def test_a_failed_post_does_not_move_the_cursor_of_its_page(sf, indexer, endpoint, state_dir, monkeypatch, failing):
    monkeypatch.setattr(sf, "PAGE", 3)
    monkeypatch.setattr(sf, "EXPORT_BATCH", 2)
    write_cursor(state_dir, "export.cursor")
    add_many(indexer, 7)
    endpoint.fail_at = {failing: OSError("down")}
    with pytest.raises(OSError):
        sf.export(sf.Cursor("export.cursor"))
    # Posts 0 and 1 are page 1 (3 findings), 2 and 3 page 2, 4 page 3: `done` findings are saved
    done = [0, 0, 3, 3, 6][failing]
    expected = {"ts": BEFORE_ALL, "ids": []} if done == 0 else {"ts": at(done - 1), "ids": [f"f{done - 1:03d}"]}
    assert saved(state_dir) == expected
    assert len(endpoint.posts) == failing + 1


def test_after_a_failure_the_next_run_starts_at_the_cursor(sf, indexer, endpoint, state_dir, monkeypatch):
    monkeypatch.setattr(sf, "PAGE", 3)
    monkeypatch.setattr(sf, "EXPORT_BATCH", 3)
    write_cursor(state_dir, "export.cursor")
    add_many(indexer, 7)
    endpoint.fail_at = {1: OSError("down")}
    with pytest.raises(OSError):
        sf.export(sf.Cursor("export.cursor"))
    endpoint.posts.clear()
    endpoint.fail_at = {}
    sf.export(sf.Cursor("export.cursor"))
    # Page 1 went out before the failure: the retry sends the rest, not the whole run again
    assert [i for _, _, ids in endpoint.posts for i in ids] == ["f003", "f004", "f005", "f006"]


def test_a_failed_search_does_not_move_the_cursor(sf, indexer, endpoint, state_dir):
    write_cursor(state_dir, "export.cursor")
    before = (state_dir / "export.cursor").read_text()
    indexer.forced = [RuntimeError("curl failed")]
    with pytest.raises(RuntimeError):
        sf.export(sf.Cursor("export.cursor"))
    assert (state_dir / "export.cursor").read_text() == before


def test_the_token_comes_from_the_secrets_file(sf, indexer, endpoint, state_dir):
    (state_dir / "secrets").mkdir()
    (state_dir / "secrets/export.env").write_text("OTHER=x\nEXPORT_TOKEN=s3cret\n")
    write_cursor(state_dir, "export.cursor")
    add_many(indexer, 1)
    sf.export(sf.Cursor("export.cursor"))
    assert endpoint.posts == [(URL, "s3cret", ["f000"])]


def test_the_secrets_file_can_be_moved(sf, indexer, endpoint, state_dir, monkeypatch):
    (state_dir / "elsewhere.env").write_text("EXPORT_TOKEN=moved\n")
    monkeypatch.setenv("EXPORT_SECRETS", "elsewhere.env")
    write_cursor(state_dir, "export.cursor")
    add_many(indexer, 1)
    sf.export(sf.Cursor("export.cursor"))
    assert endpoint.posts[0][1] == "moved"


def test_without_a_secrets_file_the_token_is_empty(sf, indexer, endpoint, state_dir):
    write_cursor(state_dir, "export.cursor")
    add_many(indexer, 1)
    sf.export(sf.Cursor("export.cursor"))
    assert endpoint.posts == [(URL, "", ["f000"])]


def test_export_through_main_returns_0_and_logs_the_count(sf, indexer, endpoint, state_dir, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["send-findings", "--export"])
    (state_dir / "send-findings-export.cursor").write_text(json.dumps({"ts": BEFORE_ALL, "ids": []}))
    add_many(indexer, 3)
    assert sf.main() == 0
    assert capsys.readouterr().err == "3 findings exported\n"
    assert json.loads((state_dir / "send-findings-export.cursor").read_text()) == {"ts": at(2), "ids": ["f002"]}


def test_a_failed_export_through_main_is_not_hidden(sf, indexer, endpoint, state_dir, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["send-findings", "--export"])
    add_many(indexer, 1)
    (state_dir / "send-findings-export.cursor").write_text(json.dumps({"ts": BEFORE_ALL, "ids": []}))
    endpoint.fail_at = {0: OSError("down")}
    with pytest.raises(OSError):
        sf.main()


# post: the real one, with urlopen faked


class Answer(io.BytesIO):
    def __init__(self, status):
        super().__init__(b"")
        self.status = status


@pytest.fixture
def urlopen(monkeypatch):
    calls = []
    status = {"code": 200}

    def fake(request, timeout=None):
        calls.append((request, timeout))
        return Answer(status["code"])

    monkeypatch.setattr(urllib.request, "urlopen", fake)
    fake.calls, fake.status = calls, status
    return fake


def test_post_sends_the_findings_as_json_with_the_token(sf, urlopen, monkeypatch):
    monkeypatch.setenv("TRAEFIK_HOST", "wazuh.example.org")
    sf.post(URL, "s3cret", [{"_id": "f1"}])
    (request, timeout), = urlopen.calls
    assert (request.full_url, request.get_method(), timeout) == (URL, "POST", 30)
    assert request.get_header("Authorization") == "Bearer s3cret"
    assert request.get_header("Content-type") == "application/json"
    assert json.loads(request.data) == {"source": "ns8-wazuh", "host": "wazuh.example.org",
                                        "findings": [{"_id": "f1"}]}


def test_post_without_a_token_sends_no_authorization(sf, urlopen):
    sf.post(URL, "", [])
    assert urlopen.calls[0][0].get_header("Authorization") is None


@pytest.mark.parametrize("code", [200, 201, 299])
def test_post_accepts_a_2xx_answer(sf, urlopen, code):
    urlopen.status["code"] = code
    sf.post(URL, "", [])


@pytest.mark.parametrize("code", [199, 300, 302, 500])
def test_post_refuses_any_other_answer(sf, urlopen, code):
    urlopen.status["code"] = code
    with pytest.raises(RuntimeError, match=f"^the endpoint answered {code}$"):
        sf.post(URL, "", [])
