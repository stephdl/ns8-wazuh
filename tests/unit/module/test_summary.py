#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

from collections import Counter

import pytest

HOUR = 3600 * 1000
WINDOW = 13 * HOUR
NOW_MS = 1_800_000_000_000


@pytest.mark.parametrize("title, expected", [
    ("New user account wztest-a created", ("New user account created", "wztest-a")),
    ("User account wztest-a deleted", ("User account deleted", "wztest-a")),
    ("User account bob modified", ("User account modified", "bob")),
    ("Group staff created", ("Group created", "staff")),
    ("Group staff deleted", ("Group deleted", "staff")),
    ("User account deleted", ("User account deleted", "")),
    ("Wazuh VD - Vulnerability CVE-2024-1234 detected", ("Wazuh VD detected", "CVE-2024-1234")),
    ("Wazuh VD - Vulnerability CVE-2024-1234 remediated", ("Wazuh VD remediated", "CVE-2024-1234")),
    ("Wazuh FIM - File deleted - /boot/x", ("Wazuh FIM - File deleted", "/boot/x")),
    ("Wazuh FIM - File modified - /etc/passwd", ("Wazuh FIM - File modified", "/etc/passwd")),
    ("System service stopped - backup12", ("System service stopped", "backup12")),
    ("System service stopped - backup12 ", ("System service stopped", "backup12")),
    ("Rootcheck scan", ("Rootcheck scan", "")),
    ("", ("", "")),
])
def test_split_title(sf, title, expected):
    assert sf.split_title(title) == expected


@pytest.mark.parametrize("gap, expected", [
    (59_999, False),
    (59_000, False),
    (60_000, True),
    (60_001, True),
    (WINDOW - 1, True),
    (WINDOW, True),
    (WINDOW + 1, False),
    (WINDOW + HOUR, False),
    (0, False),
    (-60_000, False),
])
def test_after_update_limits(sf, gap, expected):
    assert sf.after_update([NOW_MS - gap], NOW_MS) is expected


def test_after_update_without_a_package_change(sf):
    assert sf.after_update([], NOW_MS) is False
    assert sf.after_update((), NOW_MS) is False


def test_after_update_any_change_in_the_window_is_enough(sf):
    far, inside, future = NOW_MS - 2 * WINDOW, NOW_MS - 5 * HOUR, NOW_MS + HOUR
    assert sf.after_update([far, inside], NOW_MS) is True
    assert sf.after_update([inside, far], NOW_MS) is True
    assert sf.after_update([far, future], NOW_MS) is False


def package_answer(*agents):
    return {"aggregations": {"a": {"buckets": [
        {"key": name, "t": {"buckets": [{"key": k} for k in keys]}} for name, keys in agents]}}}


def test_package_updates_one_list_of_minutes_per_agent(sf, indexer):
    indexer.forced = [package_answer(("srv1", [1000, 2000]), ("srv2", []), ("srv3", [3000]))]
    assert sf.package_updates("2026-10-20T11:00:00.000Z") == {"srv1": [1000, 2000], "srv2": [], "srv3": [3000]}


def test_package_updates_query(sf, indexer):
    indexer.forced = [package_answer()]
    sf.package_updates("2026-10-20T11:00:00.000Z")
    method, path, body = indexer.calls[0]
    assert (method, path) == ("POST", "wazuh-events-v5-*/_search")
    assert body["size"] == 0
    # The window starts before the cursor: an update may come hours before its files are found
    assert body["query"]["bool"]["filter"] == [
        {"range": {"@timestamp": {"gte": "2026-10-20T11:00:00.000Z||-14h"}}},
        {"term": {"event.category": "package"}}]


def test_package_updates_that_fails_gives_nothing_and_warns(sf, indexer, capsys):
    indexer.forced = [RuntimeError("curl failed: refused")]
    assert sf.package_updates("2026-10-20T11:00:00.000Z") == {}
    assert "Warning: package search failed" in capsys.readouterr().err


@pytest.mark.parametrize("answer", [{"error": {"type": "x"}}, {}, {"hits": {}}])
def test_package_updates_without_aggregations_gives_nothing_and_warns(sf, indexer, capsys, answer):
    indexer.forced = [answer]
    assert sf.package_updates("2026-10-20T11:00:00.000Z") == {}
    assert "Warning: package search failed" in capsys.readouterr().err


def test_package_updates_without_agents(sf, indexer, capsys):
    indexer.forced = [package_answer()]
    assert sf.package_updates("2026-10-20T11:00:00.000Z") == {}
    assert capsys.readouterr().err == ""


def test_epoch_ms(sf):
    assert sf.epoch_ms("2026-10-20T12:00:00.000Z") == 1_792_497_600_000
    assert sf.epoch_ms("2026-10-20T12:00:00.123Z") == 1_792_497_600_123


def test_summary_one_subject(sf):
    assert sf.summary_lines(Counter({"System service stopped - backup12": 1})) == [
        "  1 x System service stopped", "      backup12"]


def test_summary_accounts_are_grouped_with_their_counts(sf):
    found = Counter({"User account a deleted": 1, "User account b deleted": 2, "User account c deleted": 1})
    assert sf.summary_lines(found) == ["  4 x User account deleted", "      b (2), a, c"]


def test_summary_vulnerabilities(sf):
    found = Counter({"Wazuh VD - Vulnerability CVE-2024-2 detected": 1,
                     "Wazuh VD - Vulnerability CVE-2024-1 detected": 1,
                     "Wazuh VD - Vulnerability CVE-2024-1 remediated": 1})
    assert sf.summary_lines(found) == [
        "  2 x Wazuh VD detected", "      CVE-2024-1, CVE-2024-2",
        "  1 x Wazuh VD remediated", "      CVE-2024-1"]


def test_summary_files(sf):
    found = Counter({"Wazuh FIM - File modified - /etc/hosts": 2, "Wazuh FIM - File modified - /etc/fstab": 1,
                     "Wazuh FIM - File deleted - /boot/x": 1})
    assert sf.summary_lines(found) == [
        "  3 x Wazuh FIM - File modified", "      /etc/hosts (2), /etc/fstab",
        "  1 x Wazuh FIM - File deleted", "      /boot/x"]


def test_summary_title_without_a_subject_has_no_detail_line(sf):
    assert sf.summary_lines(Counter({"Rootcheck scan": 4})) == ["  4 x Rootcheck scan"]


def test_summary_kinds_by_count_then_name(sf):
    found = Counter({"B - x": 1, "A - y": 1, "C - z": 5, "D": 1})
    assert sf.summary_lines(found) == [
        "  5 x C", "      z (5)", "  1 x A", "      y", "  1 x B", "      x", "  1 x D"]


def test_summary_nothing(sf):
    assert sf.summary_lines(Counter()) == []


def test_summary_ten_details_are_all_shown(sf):
    found = Counter({f"Group g{n:02d} created": 1 for n in range(10)})
    assert sf.summary_lines(found) == [
        "  10 x Group created", "      g00, g01, g02, g03, g04, g05, g06, g07, g08, g09"]


def test_summary_more_than_ten_details_say_and_n_more(sf):
    found = Counter({f"Group g{n:02d} created": 1 for n in range(13)})
    assert sf.summary_lines(found) == [
        "  13 x Group created", "      g00, g01, g02, g03, g04, g05, g06, g07, g08, g09 and 3 more"]


def test_summary_eleven_details_say_and_one_more(sf):
    found = Counter({f"Group g{n:02d} created": 1 for n in range(11)})
    assert sf.summary_lines(found)[1].endswith("g09 and 1 more")


def test_summary_the_most_frequent_details_are_the_ones_shown(sf):
    found = Counter({f"Group g{n:02d} created": 1 for n in range(11)})
    found["Group late created"] = 3
    assert sf.summary_lines(found)[1] == "      late (3), g00, g01, g02, g03, g04, g05, g06, g07, g08 and 2 more"


def test_summary_detail_of_sixty_characters_is_kept(sf):
    detail = "d" * 60
    assert sf.summary_lines(Counter({f"Kind - {detail}": 1})) == ["  1 x Kind", f"      {detail}"]


def test_summary_detail_over_sixty_characters_is_cut(sf):
    assert sf.summary_lines(Counter({f"Kind - {'d' * 61}": 1})) == ["  1 x Kind", f"      {'d' * 57}..."]


def test_summary_details_wrap_without_breaking_a_name(sf):
    # Line 1 has room for "host-" of the sixth name: only a break at the hyphen would use it
    found = Counter({f"Kind - host-{letter * 5}": 1 for letter in "abcdefghij"})
    assert sf.summary_lines(found) == [
        "  10 x Kind",
        "      host-aaaaa, host-bbbbb, host-ccccc, host-ddddd, host-eeeee,",
        "      host-fffff, host-ggggg, host-hhhhh, host-iiiii, host-jjjjj"]
