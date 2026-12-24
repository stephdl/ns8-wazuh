#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import io
import json
import time
import urllib.error

import pytest

import wazuh_telegram as tg


def test_escape_keeps_quotes():
    assert tg.escape('a < b & "c" > d') == 'a &lt; b &amp; "c" &gt; d'


def test_chunks_empty_text():
    assert tg.chunks("") == []
    assert tg.chunks("  \n ") == []


def test_chunks_under_the_limit():
    assert tg.chunks("one\ntwo\nthree") == ["one\ntwo\nthree"]


def test_chunks_cut_at_a_line_break():
    line = "x" * 3000
    assert tg.chunks(f"{line}\n{line}") == [line, line]


def test_chunks_exactly_the_limit():
    line = "x" * 4096
    assert tg.chunks(line) == [line]
    half = "y" * 2047
    # 2047 + 1 + 2048 is 4096 characters
    assert tg.chunks(f"{half}\n{'z' * 2048}") == [f"{half}\n{'z' * 2048}"]


def test_chunks_one_over_the_limit_after_a_break():
    first, second = "a" * 2048, "b" * 2048
    # 2048 + 1 + 2048 is 4097 characters
    assert tg.chunks(f"{first}\n{second}") == [first, second]


def test_chunks_line_longer_than_the_limit():
    line = "x" * 5000
    assert tg.chunks(line) == ["x" * 4096, "x" * 904]


def test_chunks_line_longer_than_the_limit_after_short_lines():
    parts = tg.chunks("head\n" + "x" * 5000 + "\ntail")
    assert parts == ["head", "x" * 4096, "x" * 904 + "\ntail"]


def test_chunks_line_three_times_the_limit():
    parts = tg.chunks("x" * 9000)
    assert parts == ["x" * 4096, "x" * 4096, "x" * 808]


def test_chunks_lose_no_text_and_stay_in_the_limit():
    lines = [f"line {n} " + "w" * (n * 37 % 900) for n in range(120)]
    text = "\n".join(lines)
    parts = tg.chunks(text)
    assert len(parts) > 1
    assert all(0 < len(part) <= 4096 for part in parts)
    assert "\n".join(parts) == text


def test_chunks_no_empty_part():
    parts = tg.chunks("a" * 4096 + "\n" + "b" * 4096)
    assert parts == ["a" * 4096, "b" * 4096]


def test_chunks_blank_lines_are_kept_inside_a_part():
    assert tg.chunks("one\n\ntwo") == ["one\n\ntwo"]


@pytest.mark.parametrize("status,lasting", [
    (0, False), (400, True), (401, True), (403, True), (404, True),
    (409, False), (429, False), (500, False), (502, False),
])
def test_error_lasting(status, lasting):
    assert tg.TelegramError(status, "x").lasting is lasting


def test_error_message_and_fields():
    error = tg.TelegramError(429, "Too Many Requests", 7)
    assert str(error) == "Telegram answered 429: Too Many Requests"
    assert (error.status, error.description, error.retry_after) == (429, "Too Many Requests", 7)


def flood(seconds):
    return tg.TelegramError(429, "Too Many Requests", seconds)


def faked_calls(monkeypatch, outcomes):
    """Replace the request: each call takes the next outcome, an error is raised."""
    seen = []

    def fake(bot_token, method, payload, timeout):
        seen.append((bot_token, method, payload, timeout))
        outcome = outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(tg, "_call", fake)
    return seen


def test_call_retried_once_after_retry_after(monkeypatch):
    sleeps = []
    monkeypatch.setattr(time, "sleep", sleeps.append)
    seen = faked_calls(monkeypatch, [flood(4), "ok"])
    assert tg.call("tok", "sendMessage", {"a": 1}) == "ok"
    assert sleeps == [4]
    assert len(seen) == 2


def test_call_waits_one_second_when_no_retry_after(monkeypatch):
    sleeps = []
    monkeypatch.setattr(time, "sleep", sleeps.append)
    faked_calls(monkeypatch, [flood(0), "ok"])
    assert tg.call("tok", "m", {}) == "ok"
    assert sleeps == [1]


def test_call_flood_twice_raises(monkeypatch):
    sleeps = []
    monkeypatch.setattr(time, "sleep", sleeps.append)
    seen = faked_calls(monkeypatch, [flood(2), flood(2)])
    with pytest.raises(tg.TelegramError) as raised:
        tg.call("tok", "m", {})
    assert raised.value.status == 429
    assert sleeps == [2]
    assert len(seen) == 2


def test_call_long_wait_is_not_retried(monkeypatch):
    seen = faked_calls(monkeypatch, [flood(31)])
    with pytest.raises(tg.TelegramError):
        tg.call("tok", "m", {})
    assert len(seen) == 1


def test_call_wait_at_the_maximum_is_retried(monkeypatch):
    sleeps = []
    monkeypatch.setattr(time, "sleep", sleeps.append)
    faked_calls(monkeypatch, [flood(30), "ok"])
    assert tg.call("tok", "m", {}) == "ok"
    assert sleeps == [30]


def test_call_already_retried_does_not_retry(monkeypatch):
    seen = faked_calls(monkeypatch, [flood(1)])
    with pytest.raises(tg.TelegramError):
        tg.call("tok", "m", {}, retried=True)
    assert len(seen) == 1


@pytest.mark.parametrize("status", [400, 401, 403, 404, 500])
def test_call_other_errors_are_not_retried(monkeypatch, status):
    seen = faked_calls(monkeypatch, [tg.TelegramError(status, "x")])
    with pytest.raises(tg.TelegramError) as raised:
        tg.call("tok", "m", {})
    assert raised.value.status == status
    assert len(seen) == 1


def test_call_passes_the_timeout(monkeypatch):
    seen = faked_calls(monkeypatch, ["ok"])
    tg.call("tok", "getChat", {"chat_id": 1}, timeout=5)
    assert seen == [("tok", "getChat", {"chat_id": 1}, 5)]


class Answer(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_request_url_body_and_result(monkeypatch):
    sent = []

    def fake(request, timeout):
        sent.append((request, timeout))
        return Answer(b'{"ok": true, "result": {"id": 5}}')

    monkeypatch.setattr(tg.urllib.request, "urlopen", fake)
    assert tg._call("tok", "getChat", {"chat_id": 9}, 30) == {"id": 5}
    request, timeout = sent[0]
    assert request.full_url == "https://api.telegram.org/bottok/getChat"
    assert request.get_method() == "POST"
    assert json.loads(request.data) == {"chat_id": 9}
    assert request.get_header("Content-type") == "application/json"
    assert timeout == 30


def test_request_http_error_carries_the_description(monkeypatch):
    body = io.BytesIO(b'{"description": "Bad Request: chat not found"}')

    def fake(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 400, "Bad Request", {}, body)

    monkeypatch.setattr(tg.urllib.request, "urlopen", fake)
    with pytest.raises(tg.TelegramError) as raised:
        tg._call("tok", "m", {}, 30)
    assert raised.value.status == 400
    assert raised.value.description == "Bad Request: chat not found"
    # The URL of the request holds the token: it must not show in a traceback
    assert raised.value.__cause__ is None
    assert raised.value.__suppress_context__


def test_request_http_error_carries_retry_after(monkeypatch):
    body = io.BytesIO(b'{"description": "Too Many Requests", "parameters": {"retry_after": 12}}')

    def fake(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 429, "Too Many Requests", {}, body)

    monkeypatch.setattr(tg.urllib.request, "urlopen", fake)
    with pytest.raises(tg.TelegramError) as raised:
        tg._call("tok", "m", {}, 30)
    assert raised.value.retry_after == 12


def test_request_http_error_with_a_body_that_is_not_json(monkeypatch):
    def fake(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 502, "Bad Gateway", {}, io.BytesIO(b"<html>"))

    monkeypatch.setattr(tg.urllib.request, "urlopen", fake)
    with pytest.raises(tg.TelegramError) as raised:
        tg._call("tok", "m", {}, 30)
    assert (raised.value.status, raised.value.description) == (502, "Bad Gateway")


def test_request_network_error_hides_the_token(monkeypatch):
    def fake(request, timeout):
        raise urllib.error.URLError("cannot reach https://api.telegram.org/bot123:SECRET/getMe")

    monkeypatch.setattr(tg.urllib.request, "urlopen", fake)
    with pytest.raises(tg.TelegramError) as raised:
        tg._call("123:SECRET", "getMe", {}, 30)
    assert raised.value.status == 0
    assert "123:SECRET" not in str(raised.value)
    assert "bot***/getMe" in str(raised.value)
    assert raised.value.__cause__ is None
    assert raised.value.__suppress_context__


def test_send_one_message(monkeypatch):
    seen = faked_calls(monkeypatch, [None])
    tg.send("tok", "-100", "hello")
    assert seen == [("tok", "sendMessage", {"chat_id": "-100", "text": "hello", "parse_mode": "HTML",
                                           "disable_web_page_preview": True}, 30)]


def test_send_long_text_in_several_messages(monkeypatch):
    seen = faked_calls(monkeypatch, [None, None])
    tg.send("tok", "1", "a" * 3000 + "\n" + "b" * 3000)
    assert [call[2]["text"] for call in seen] == ["a" * 3000, "b" * 3000]


def test_send_stops_at_five_messages(monkeypatch):
    seen = faked_calls(monkeypatch, [None] * 5)
    tg.send("tok", "1", "\n".join(str(n) * 4000 for n in range(1, 8)))
    texts = [call[2]["text"] for call in seen]
    assert texts == ["1" * 4000, "2" * 4000, "3" * 4000, "4" * 4000, "… more in the dashboard."]


def test_send_exactly_five_messages_are_all_sent(monkeypatch):
    seen = faked_calls(monkeypatch, [None] * 5)
    tg.send("tok", "1", "\n".join(str(n) * 4000 for n in range(1, 6)))
    texts = [call[2]["text"] for call in seen]
    assert texts == ["1" * 4000, "2" * 4000, "3" * 4000, "4" * 4000, "5" * 4000]
