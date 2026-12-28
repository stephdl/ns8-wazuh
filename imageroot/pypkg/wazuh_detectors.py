#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""Find the Wazuh detectors that stopped, from the indices that hold their queries."""

import re

QUERY_INDICES = ".opensearch-sap-*-detectors-queries-*"
# Wazuh deletes and creates these indices again during an update: give it the time
GRACE_SECONDS = 300

_INDEX = re.compile(r"(\.opensearch-sap-(.+)-detectors-queries-.+)-\d{6}")


def stopped_detectors(indices, aliases, now):
    """A detector writes its queries through an alias, the index name without its final number.
    Without this alias it skips every run, and Wazuh still lists it as enabled."""
    known = {row["alias"] for row in aliases}
    stopped = set()
    for row in indices:
        match = _INDEX.fullmatch(row["index"])
        if not match or match[1] in known:
            continue
        if now - int(row["creation.date"]) / 1000 >= GRACE_SECONDS:
            stopped.add(match[2])
    return sorted(stopped)
