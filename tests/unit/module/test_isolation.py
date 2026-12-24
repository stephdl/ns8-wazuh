#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""A call that a test did not fake must fail it, even where the module catches every Exception."""

import os
import smtplib
import socket
import subprocess
import time
import urllib.request

import pytest

import agent
import wazuh_api
import wazuh_telegram


def swallow(call):
    try:
        call()
    except Exception:
        pass


def test_agent_call_not_faked():
    with pytest.raises(pytest.fail.Exception, match="agent call not faked"):
        swallow(lambda: agent.assert_exp(False, "x"))


def test_unknown_agent_names_not_faked():
    # The stub does not define these, and a plain AttributeError would be swallowed
    with pytest.raises(pytest.fail.Exception, match="agent call not faked"):
        swallow(lambda: agent.set_env("X", "1"))
    with pytest.raises(pytest.fail.Exception, match="agent call not faked"):
        swallow(lambda: agent.tasks.run("module/x", "action"))
    with pytest.raises(pytest.fail.Exception, match="agent call not faked"):
        swallow(lambda: agent.tasks.other())


def test_dunder_names_stay_attribute_errors():
    assert not hasattr(agent, "__wrapped__")
    assert not hasattr(agent.tasks, "__wrapped__")


def test_indexer_command_not_faked(monkeypatch):
    monkeypatch.setattr(wazuh_api, "_password", "pw")
    with pytest.raises(pytest.fail.Exception, match="call not faked"):
        swallow(lambda: wazuh_api.api("GET", "_cluster/health"))


def test_telegram_request_not_faked():
    with pytest.raises(pytest.fail.Exception, match="call not faked"):
        swallow(lambda: wazuh_telegram.call("token", "getMe", {}))


@pytest.mark.parametrize("call", [
    lambda: subprocess.run(["true"]),
    lambda: subprocess.Popen(["true"]),
    lambda: os.system("true"),
    lambda: urllib.request.urlopen("http://localhost/"),
    lambda: smtplib.SMTP("localhost"),
    lambda: smtplib.SMTP_SSL("localhost"),
    lambda: socket.socket().connect(("127.0.0.1", 9)),
    lambda: socket.socket().connect_ex(("127.0.0.1", 9)),
    lambda: socket.socket(type=socket.SOCK_DGRAM).sendto(b"x", ("127.0.0.1", 9)),
    lambda: socket.getaddrinfo("localhost", 80),
    lambda: time.sleep(1),
])
def test_real_call_not_faked(call):
    with pytest.raises(pytest.fail.Exception, match="call not faked"):
        swallow(call)
