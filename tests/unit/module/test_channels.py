#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import io
import sys
import urllib.error

import pytest

import agent
import wazuh_telegram
from conftest import add_login, at, write_cursor, write_customers

HOST = "wazuh.example.org"
TOKEN = "123456:SECRETTOKEN"
LINES = [("head", "Title & more"), ("text", "  detail"), ("link", "Open the dashboard", "https://h/?a=1&b=2")]
SMARTHOST = {"enabled": True, "host": "smtp.example.org", "port": 25, "username": "", "password": "",
             "encrypt_smtp": "none", "tls_verify": True}


@pytest.fixture(autouse=True)
def environment(monkeypatch):
    monkeypatch.setenv("TRAEFIK_HOST", HOST)
    for name in ("NOTIFY_SENDER", "NOTIFY_RECIPIENTS", "NOTIFY_ENABLED", "NOTIFY_MIN_LEVEL", "TELEGRAM_ENABLED",
                 "TELEGRAM_ADMIN_ENABLED", "TELEGRAM_CHAT_ID"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def smarthost(monkeypatch):
    """The cluster smarthost, read through a replica connection as the module does."""
    settings = dict(SMARTHOST)

    def get(connection):
        if connection != "replica":
            pytest.fail(f"smarthost read from {connection}")
        return settings

    def connect(use_replica=False):
        if not use_replica:
            pytest.fail("redis connection without the replica")
        return "replica"

    monkeypatch.setattr(agent, "get_smarthost_settings", get)
    monkeypatch.setattr(agent, "redis_connect", connect)
    return settings


def write_token(state_dir, text=f"TELEGRAM_TOKEN={TOKEN}\n"):
    (state_dir / "secrets").mkdir(exist_ok=True)
    (state_dir / "secrets/telegram.env").write_text(text)


# mailer


def test_mailer_without_a_host_gives_none(sf, smarthost, monkeypatch):
    monkeypatch.delenv("TRAEFIK_HOST")
    assert sf.mailer() is None


def test_mailer_with_an_empty_host_gives_none(sf, smarthost, monkeypatch):
    monkeypatch.setenv("TRAEFIK_HOST", "")
    assert sf.mailer() is None


def test_mailer_without_a_smarthost_gives_none(sf, smarthost):
    smarthost["enabled"] = False
    assert sf.mailer() is None


def test_mailer_with_a_smarthost_without_a_host_gives_none(sf, smarthost):
    smarthost["host"] = ""
    assert sf.mailer() is None


def test_mailer_sends_through_the_smarthost(sf, smarthost, monkeypatch):
    sent = []
    monkeypatch.setattr(sf, "send_mail", lambda *args: sent.append(args))
    sf.mailer()(["a@example.org"], "A subject", LINES)
    assert sent == [(smarthost, f"wazuh@{HOST}", ["a@example.org"], "A subject",
                     "Title & more\n  detail\nOpen the dashboard: https://h/?a=1&b=2")]


def test_mailer_sender_can_be_chosen(sf, smarthost, monkeypatch):
    sent = []
    monkeypatch.setattr(sf, "send_mail", lambda *args: sent.append(args))
    monkeypatch.setenv("NOTIFY_SENDER", "alerts@example.org")
    sf.mailer()(["a@example.org"], "s", LINES)
    assert sent[0][1] == "alerts@example.org"


def test_mailer_empty_sender_falls_back_to_the_default(sf, smarthost, monkeypatch):
    sent = []
    monkeypatch.setattr(sf, "send_mail", lambda *args: sent.append(args))
    monkeypatch.setenv("NOTIFY_SENDER", "")
    sf.mailer()(["a@example.org"], "s", LINES)
    assert sent[0][1] == f"wazuh@{HOST}"


# telegram


def test_telegram_without_a_token_file_gives_none(sf, state_dir):
    assert sf.telegram() is None


@pytest.mark.parametrize("content", ["", "OTHER=x\n", "TELEGRAM_TOKEN=\n"])
def test_telegram_without_a_token_gives_none(sf, state_dir, content):
    write_token(state_dir, content)
    assert sf.telegram() is None


def test_telegram_without_a_host_gives_none(sf, state_dir, monkeypatch):
    write_token(state_dir)
    monkeypatch.delenv("TRAEFIK_HOST")
    assert sf.telegram() is None


def test_telegram_with_an_empty_host_gives_none(sf, state_dir, monkeypatch):
    write_token(state_dir)
    monkeypatch.setenv("TRAEFIK_HOST", "")
    assert sf.telegram() is None


def test_telegram_sends_to_the_chat_with_the_server_name(sf, state_dir, monkeypatch):
    write_token(state_dir)
    sent = []
    monkeypatch.setattr(wazuh_telegram, "send", lambda *args: sent.append(args))
    sf.telegram()("-100", "A subject", LINES)
    assert sent == [(TOKEN, "-100", f"Wazuh on {HOST}\n<b>Title &amp; more</b>\n  detail\n"
                                    '<a href="https://h/?a=1&amp;b=2">Open the dashboard</a>')]


# The token is part of the URL of every request: no line of the log may carry it


def refusing_urlopen(monkeypatch, make_error):
    requests = []

    def fake(request, timeout=None):
        requests.append(request.full_url)
        raise make_error(request.full_url)

    monkeypatch.setattr(wazuh_telegram.urllib.request, "urlopen", fake)
    return requests


def log_of_the_telegram_channels(sf, indexer, state_dir, monkeypatch, capsys):
    write_token(state_dir)
    write_customers(state_dir, {"acme": {"zones": ["IT"], "telegram_enabled": True, "telegram_chat_id": "-200"}})
    # Without a cursor file a run starts one minute before now, the edge of the first run
    add_login(indexer, "l1", at(3540))
    monkeypatch.setenv("TELEGRAM_ENABLED", "True")
    monkeypatch.setenv("TELEGRAM_ADMIN_ENABLED", "True")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "-100")
    monkeypatch.setattr(sf, "mailer", lambda: None)
    monkeypatch.setattr(sys, "argv", ["send-findings", "--email"])
    assert sf.main() == 1
    return capsys.readouterr().err


def test_log_of_a_network_error_has_no_token(sf, indexer, state_dir, monkeypatch, capsys):
    requests = refusing_urlopen(monkeypatch, lambda url: urllib.error.URLError(f"cannot reach {url}"))
    err = log_of_the_telegram_channels(sf, indexer, state_dir, monkeypatch, capsys)
    # Both channels went out: the test would pass for nothing if the token was never in a request
    assert requests == [f"https://api.telegram.org/bot{TOKEN}/sendMessage"] * 2
    assert TOKEN not in err
    assert "SECRETTOKEN" not in err
    assert err.splitlines() == [
        "admin telegram failed: Telegram answered 0: cannot reach https://api.telegram.org/bot***/sendMessage",
        "zone alert to acme failed, retried at the next run: Telegram answered 0: cannot reach"
        " https://api.telegram.org/bot***/sendMessage",
        "customer telegram failed: zone alerts not sent to acme"]


def test_log_of_an_http_error_has_no_token(sf, indexer, state_dir, monkeypatch, capsys):
    def error(url):
        return urllib.error.HTTPError(url, 500, "Server Error", {}, io.BytesIO(b'{"description": "oops"}'))

    refusing_urlopen(monkeypatch, error)
    err = log_of_the_telegram_channels(sf, indexer, state_dir, monkeypatch, capsys)
    assert "SECRETTOKEN" not in err
    assert err.splitlines() == [
        "admin telegram failed: Telegram answered 500: oops",
        "zone alert to acme failed, retried at the next run: Telegram answered 500: oops",
        "customer telegram failed: zone alerts not sent to acme"]


def test_log_of_a_lasting_error_has_no_token(sf, indexer, state_dir, monkeypatch, capsys):
    def error(url):
        return urllib.error.HTTPError(url, 403, "Forbidden", {}, io.BytesIO(b'{"description": "bot was blocked"}'))

    refusing_urlopen(monkeypatch, error)
    write_token(state_dir)
    write_customers(state_dir, {"acme": {"zones": ["IT"], "telegram_enabled": True, "telegram_chat_id": "-200"}})
    add_login(indexer, "l1", at(3540))
    monkeypatch.setenv("TELEGRAM_ENABLED", "True")
    monkeypatch.setattr(sf, "mailer", lambda: None)
    monkeypatch.setattr(sys, "argv", ["send-findings", "--email"])
    assert sf.main() == 0
    err = capsys.readouterr().err
    assert "SECRETTOKEN" not in err
    assert err == "zone alert to acme dropped, check its Telegram chat: Telegram answered 403: bot was blocked\n"
