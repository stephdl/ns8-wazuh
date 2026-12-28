#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

from wazuh_detectors import stopped_detectors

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
    assert stopped_detectors(indices, aliases, NOW) == []


def test_older_index_left_without_alias():
    indices = [index(IOC + "-000001"), index(FIM + "-000001")]
    assert stopped_detectors(indices, [alias(FIM, FIM + "-000001")], NOW) == ["wazuh-ioc"]


def test_older_index_beside_the_one_of_the_alias():
    indices = [index(IOC + "-000001"), index(IOC + "-000002")]
    assert stopped_detectors(indices, [alias(IOC, IOC + "-000002")], NOW) == []


def test_named_once_and_sorted():
    indices = [index(IOC + "-000001"), index(IOC + "-000002"), index(FIM + "-000001")]
    assert stopped_detectors(indices, [], NOW) == ["wazuh-fim", "wazuh-ioc"]


def test_recent_index_is_ignored():
    assert stopped_detectors([index(IOC + "-000001", age=299)], [], NOW) == []
    assert stopped_detectors([index(IOC + "-000001", age=300)], [], NOW) == ["wazuh-ioc"]


def test_other_index_is_ignored():
    assert stopped_detectors([index(".opensearch-sap-log-types-config")], [], NOW) == []
