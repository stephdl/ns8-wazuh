#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import importlib.machinery
import importlib.util

import pytest
import wazuh_detectors
from conftest import ROOT
from wazuh_detectors import without_alias

NOW = 1_800_000_000
IOC = ".opensearch-sap-wazuh-ioc-detectors-queries-optimized-9fc60a7b-e193-4b50-aaf3-a13a61225c70"
FIM = ".opensearch-sap-wazuh-fim-detectors-queries-optimized-1d3556ff-b15c-476d-b3bc-55e79290dce9"


def index(name, age=86400):
    return {"index": name, "creation.date": str((NOW - age) * 1000)}


def alias(name, target):
    return {"alias": name, "index": target}


def test_every_detector_has_its_alias():
    indices = [index(IOC + "-000002"), index(FIM + "-000001")]
    aliases = [alias(IOC, IOC + "-000002"), alias(FIM, FIM + "-000001")]
    assert without_alias(indices, aliases, NOW) == {}


def test_older_index_left_without_alias():
    indices = [index(IOC + "-000001"), index(FIM + "-000001")]
    assert without_alias(indices, [alias(FIM, FIM + "-000001")], NOW) == {"wazuh-ioc": [IOC + "-000001"]}


def test_older_index_beside_the_one_of_the_alias():
    indices = [index(IOC + "-000001"), index(IOC + "-000002")]
    assert without_alias(indices, [alias(IOC, IOC + "-000002")], NOW) == {}


def test_named_once_and_sorted():
    indices = [index(IOC + "-000001"), index(IOC + "-000002"), index(FIM + "-000001")]
    assert without_alias(indices, [], NOW) == {
        "wazuh-fim": [FIM + "-000001"], "wazuh-ioc": [IOC + "-000001", IOC + "-000002"]}


def test_recent_index_is_ignored():
    assert without_alias([index(IOC + "-000001", age=299)], [], NOW) == {}
    assert without_alias([index(IOC + "-000001", age=300)], [], NOW) == {"wazuh-ioc": [IOC + "-000001"]}


def test_other_index_is_ignored():
    assert without_alias([index(".opensearch-sap-log-types-config")], [], NOW) == {}


def test_detector_being_created_again_is_left_alone():
    assert without_alias([index(IOC + "-000001"), index(IOC + "-000002", age=10)], [], NOW) == {}


def test_refused_reading_is_an_error(monkeypatch):
    monkeypatch.setattr(wazuh_detectors, "api", lambda *args, **kwargs: {"error": "no permission", "status": 403})
    with pytest.raises(RuntimeError, match="no permission"):
        wazuh_detectors.stopped_detectors()


@pytest.fixture
def repair(monkeypatch):
    """Run repair-detectors on the given readings, and return its exit code and what it deleted."""
    loader = importlib.machinery.SourceFileLoader("repair_detectors", str(ROOT / "imageroot/bin/repair-detectors"))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)

    def run(*readings, answer=None):
        left, calls = list(readings), []
        monkeypatch.setattr(module, "stopped_detectors", lambda: left.pop(0))
        monkeypatch.setattr(module.time, "sleep", lambda seconds: None)

        def api(method, path, admin_cert=False):
            assert admin_cert
            calls.append((method, path))
            return answer or {"acknowledged": True}

        monkeypatch.setattr(module, "api", api)
        return module.main(), calls

    return run


def test_repair_nothing_to_do(repair):
    assert repair({}) == (0, [])


def test_repair_removes_every_index_by_its_name(repair):
    stopped = {"wazuh-ioc": [IOC + "-000001", IOC + "-000002"]}
    assert repair(stopped, stopped) == (0, [("DELETE", IOC + "-000001"), ("DELETE", IOC + "-000002")])


def test_repair_leaves_what_wazuh_repaired_meanwhile(repair):
    assert repair({"wazuh-ioc": [IOC + "-000001"]}, {}) == (0, [])


def test_repair_waits_before_it_removes_a_new_one(repair):
    assert repair({"wazuh-ioc": [IOC + "-000001"]}, {"wazuh-fim": [FIM + "-000001"]}) == (0, [])


def test_repair_reports_a_refusal(repair):
    stopped = {"wazuh-ioc": [IOC + "-000001"]}
    assert repair(stopped, stopped, answer={"error": "refused"})[0] == 1
