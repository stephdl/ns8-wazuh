#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import os
import pathlib
import smtplib
import socket
import subprocess
import sys
import time
import urllib.request

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "tests/unit/stubs"), str(ROOT / "imageroot/pypkg")]

import agent  # noqa: E402,F401


@pytest.fixture(autouse=True)
def no_real_world(monkeypatch):
    """A command, a network call or a sleep that a test did not fake fails it."""

    def not_faked(*args, **kwargs):
        # Not an AssertionError: the module catches every Exception in some places
        pytest.fail(f"call not faked by this test: {args}")

    monkeypatch.setattr(subprocess, "run", not_faked)
    monkeypatch.setattr(subprocess, "Popen", not_faked)
    monkeypatch.setattr(os, "system", not_faked)
    monkeypatch.setattr(urllib.request, "urlopen", not_faked)
    monkeypatch.setattr(smtplib.SMTP, "__init__", not_faked)
    monkeypatch.setattr(smtplib.SMTP_SSL, "__init__", not_faked)
    for name in ("connect", "connect_ex", "sendto"):
        monkeypatch.setattr(socket.socket, name, not_faked)
    monkeypatch.setattr(socket, "getaddrinfo", not_faked)
    monkeypatch.setattr(time, "sleep", not_faked)


@pytest.fixture(autouse=True)
def state_dir(tmp_path, monkeypatch):
    """Every path of the module is relative to its state directory."""
    monkeypatch.chdir(tmp_path)
    return tmp_path
