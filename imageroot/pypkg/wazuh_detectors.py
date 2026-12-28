#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""Find the Wazuh detectors that stopped, from the indices that hold their queries."""

import re
import time

from wazuh_api import api

QUERY_INDICES = ".opensearch-sap-*-detectors-queries-*"
# Wazuh deletes and creates these indices again during an update: give it the time
GRACE_SECONDS = 300

_INDEX = re.compile(r"(\.opensearch-sap-(.+)-detectors-queries-.+)-\d{6}")


def without_alias(indices, aliases, now):
    """Return the stopped detectors, each with the indices left without an alias.

    A detector writes its queries through an alias, the index name without its final number.
    Without this alias it skips every run, and Wazuh still lists it as enabled."""
    known = {row["alias"] for row in aliases}
    lost = {}
    for row in indices:
        match = _INDEX.fullmatch(row["index"])
        if match and match[1] not in known:
            lost.setdefault((match[2], match[1]), []).append(row)
    stopped = {}
    for (name, _), rows in sorted(lost.items()):
        if all(now - int(row["creation.date"]) / 1000 >= GRACE_SECONDS for row in rows):
            stopped.setdefault(name, []).extend(sorted(row["index"] for row in rows))
    return stopped


def _read(path):
    # Only the admin certificate may read these indices
    answer = api("GET", path, admin_cert=True)
    # An empty list comes back as an empty answer
    if not isinstance(answer, list) and answer:
        raise RuntimeError(f"{path}: {answer.get('error', answer)}")
    return answer or []


def stopped_detectors():
    # The aliases last: an index created in between is then seen with its alias, not without
    indices = _read(f"_cat/indices/{QUERY_INDICES}?h=index,creation.date&expand_wildcards=all&format=json")
    aliases = _read(f"_cat/aliases/{QUERY_INDICES}?h=alias&format=json")
    return without_alias(indices, aliases, time.time())
