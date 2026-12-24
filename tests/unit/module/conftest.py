#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import datetime
import importlib.machinery
import importlib.util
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


# Fixed "now" of the findings tests, written the way iso() of send-findings writes it
NOW = datetime.datetime(2026, 10, 20, 12, 0, 0, tzinfo=datetime.timezone.utc)


def at(seconds, millis=0):
    """The @timestamp of a finding, `seconds` after 2026-10-20T11:00:00."""
    moment = datetime.datetime(2026, 10, 20, 11, 0, 0) + datetime.timedelta(seconds=seconds, milliseconds=millis)
    return moment.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


class FakeIndexer:
    """The findings index: it applies the range, the excluded ids, the sort and the size of a query."""

    def __init__(self):
        self.findings = []
        self.calls = []
        # Answers given before the real ones: a dict is returned, an exception is raised
        self.forced = []

    def add(self, finding_id, stamp):
        self.findings.append({"_id": finding_id, "_source": {"@timestamp": stamp}})

    def api(self, method, path, body=None, admin_cert=False):
        self.calls.append((method, path, body))
        if self.forced:
            answer = self.forced.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer
        clauses = body["query"]["bool"]
        window = clauses["filter"][0]["range"]["@timestamp"]
        excluded = set()
        for clause in clauses["must_not"]:
            excluded |= set(clause.get("ids", {}).get("values", []))
        found = [f for f in self.findings
                 if f["_id"] not in excluded
                 and f["_source"]["@timestamp"] >= window["gte"]
                 and ("lte" not in window or f["_source"]["@timestamp"] <= window["lte"])
                 and ("lt" not in window or f["_source"]["@timestamp"] < window["lt"])]
        if path.endswith("/_count"):
            return {"count": len(found)}
        assert body["sort"] == [{"@timestamp": "asc"}], body["sort"]
        found.sort(key=lambda f: f["_source"]["@timestamp"])
        return {"hits": {"hits": found[:body["size"]]}}


@pytest.fixture
def indexer():
    return FakeIndexer()


@pytest.fixture
def sf(monkeypatch, indexer):
    """send-findings loaded by its path, with the fake indexer and the clock at NOW."""
    # The script has no .py suffix and a __pycache__ must not appear in the source tree
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    path = str(ROOT / "imageroot/bin/send-findings")
    loader = importlib.machinery.SourceFileLoader("send_findings", path)
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("send_findings", loader))
    loader.exec_module(module)

    class FrozenDatetime(datetime.datetime):
        @classmethod
        def now(cls, tz=None):
            return NOW.astimezone(tz) if tz else NOW.replace(tzinfo=None)

    monkeypatch.setattr(module, "datetime", FrozenDatetime)
    monkeypatch.setattr(module, "api", indexer.api)
    return module
