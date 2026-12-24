#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import json
import smtplib

import pytest

import wazuh_telegram
from conftest import Delivery, add_finding, add_login, at, write_cursor, write_customers

HOST = "wazuh.example.org"
ADMIN = "admin@example.org"
# 2026-10-20T12:00:00Z, the frozen clock of the tests
NOW_TS = 1_792_497_600
FIRST_RUN = "2026-10-20T11:59:00.000Z"
LOGINS_LINK = ("link", "Open the logins dashboard",
               f"https://{HOST}/app/dashboards#/view/ns8-logins?_g=(time:(from:now-24h,to:now))")
NAMES = ["acme", "beta", "zeta"]


@pytest.fixture(autouse=True)
def environment(monkeypatch):
    monkeypatch.setenv("TRAEFIK_HOST", HOST)
    monkeypatch.delenv("NOTIFY_MIN_LEVEL", raising=False)


def cursor_of(state_dir):
    return json.loads((state_dir / "c.cursor").read_text())


def seen_of(state_dir):
    return json.loads((state_dir / "seen.json").read_text())


def recipients(customer):
    return customer.get("recipients")


def three_customers(state_dir, indexer):
    """Customers acme, beta and zeta, one login each, at at(0), at(1) and at(2)."""
    write_customers(state_dir, {name: {"zones": ["IT"], "recipients": [f"{name}@example.org"]} for name in NAMES})
    for number, name in enumerate(NAMES):
        add_login(indexer, f"l-{name}", at(number), customer=name)
    write_cursor(state_dir)


def package_answer(agent, minutes):
    return {"aggregations": {"a": {"buckets": [{"key": agent, "t": {"buckets": [{"key": m} for m in minutes]}}]}}}


def with_events(monkeypatch, sf, indexer, answer=None):
    """The package search goes to the events index: it gets `answer`, or fails the test when there is none."""
    def api(method, path, body=None, admin_cert=False):
        if path.startswith("wazuh-events-"):
            if answer is None:
                pytest.fail("package search not expected")
            return answer
        return indexer.api(method, path, body, admin_cert)

    monkeypatch.setattr(sf, "api", api)


# admin_report


@pytest.mark.parametrize("target, deliver", [("", Delivery()), ([], Delivery()), (None, Delivery()), (ADMIN, None)])
def test_admin_without_target_or_channel_forgets_the_cursor(sf, indexer, state_dir, target, deliver):
    write_cursor(state_dir)
    sf.admin_report(sf.Cursor("c.cursor"), "seen.json", target, deliver)
    assert not (state_dir / "c.cursor").exists()
    assert not (state_dir / "seen.json").exists()
    assert indexer.calls == []


def test_admin_without_target_and_without_a_cursor_file_is_quiet(sf, indexer, state_dir):
    sf.admin_report(sf.Cursor("c.cursor"), "seen.json", "", None)
    assert list(state_dir.iterdir()) == []


def test_admin_nothing_found_sends_nothing_and_saves_the_cursor(sf, indexer, state_dir):
    delivery = Delivery()
    sf.admin_report(sf.Cursor("c.cursor"), "seen.json", ADMIN, delivery)
    assert delivery.sent == []
    # A quiet first run: the next one starts here, not from its own now
    assert cursor_of(state_dir) == {"ts": FIRST_RUN, "ids": []}
    assert seen_of(state_dir) == {}


def test_admin_good_delivery_moves_the_cursor_and_the_seen_file(sf, indexer, state_dir):
    write_cursor(state_dir)
    add_finding(indexer, "f1", at(0), "System service stopped - backup12")
    add_login(indexer, "f2", at(1))
    add_finding(indexer, "f3", at(2), "Group staff created")
    delivery = Delivery()
    sf.admin_report(sf.Cursor("c.cursor"), "seen.json", ADMIN, delivery)
    assert len(delivery.sent) == 1
    assert cursor_of(state_dir) == {"ts": at(2), "ids": ["f3"]}
    assert seen_of(state_dir) == {"acme:alice:1.2.3.4:ssh": NOW_TS}


def test_admin_cursor_keeps_every_id_of_the_last_time(sf, indexer, state_dir):
    write_cursor(state_dir)
    add_finding(indexer, "f1", at(0), "Group a created")
    add_finding(indexer, "f2", at(1), "Group b created")
    add_finding(indexer, "f3", at(1), "Group c created")
    sf.admin_report(sf.Cursor("c.cursor"), "seen.json", ADMIN, Delivery())
    assert cursor_of(state_dir) == {"ts": at(1), "ids": ["f2", "f3"]}


@pytest.mark.parametrize("error", [RuntimeError("boom"), OSError("down"), TimeoutError("slow"),
                                   smtplib.SMTPException("refused"), wazuh_telegram.TelegramError(500, "oops")])
def test_admin_failed_delivery_does_not_move_the_cursor(sf, indexer, state_dir, error):
    write_cursor(state_dir)
    add_finding(indexer, "f1", at(0), "System service stopped - backup12")
    add_login(indexer, "f2", at(1))
    before = (state_dir / "c.cursor").read_text()
    with pytest.raises(type(error)):
        sf.admin_report(sf.Cursor("c.cursor"), "seen.json", ADMIN, Delivery(fail_at={0: error}))
    assert (state_dir / "c.cursor").read_text() == before
    assert not (state_dir / "seen.json").exists()


def test_admin_failed_delivery_keeps_the_old_seen_file(sf, indexer, state_dir):
    write_cursor(state_dir)
    (state_dir / "seen.json").write_text(json.dumps({"beta:bob:5.6.7.8:ssh": NOW_TS - 60}))
    add_login(indexer, "f1", at(0))
    with pytest.raises(RuntimeError):
        sf.admin_report(sf.Cursor("c.cursor"), "seen.json", ADMIN, Delivery(fail_at={0: RuntimeError("boom")}))
    assert seen_of(state_dir) == {"beta:bob:5.6.7.8:ssh": NOW_TS - 60}


def test_admin_the_next_run_sends_what_a_failed_one_did_not(sf, indexer, state_dir):
    write_cursor(state_dir)
    add_login(indexer, "f1", at(0))
    with pytest.raises(RuntimeError):
        sf.admin_report(sf.Cursor("c.cursor"), "seen.json", ADMIN, Delivery(fail_at={0: RuntimeError("boom")}))
    delivery = Delivery()
    sf.admin_report(sf.Cursor("c.cursor"), "seen.json", ADMIN, delivery)
    # The login of the failed run was not marked as seen: it is in the summary this time
    assert [subject for _, subject, _ in delivery.sent] == [
        f"Wazuh: 1 login from outside the allowed zones on {HOST}"]
    assert cursor_of(state_dir) == {"ts": at(0), "ids": ["f1"]}


def test_admin_only_known_logins_send_nothing_and_move_the_cursor(sf, indexer, state_dir):
    write_cursor(state_dir)
    (state_dir / "seen.json").write_text(json.dumps({"acme:alice:1.2.3.4:ssh": NOW_TS - 3600}))
    add_login(indexer, "f1", at(0))
    delivery = Delivery()
    sf.admin_report(sf.Cursor("c.cursor"), "seen.json", ADMIN, delivery)
    assert delivery.sent == []
    assert cursor_of(state_dir) == {"ts": at(0), "ids": ["f1"]}
    assert seen_of(state_dir) == {"acme:alice:1.2.3.4:ssh": NOW_TS - 3600}


def test_admin_login_seen_in_this_run_is_listed_once(sf, indexer, state_dir):
    write_cursor(state_dir)
    add_login(indexer, "f1", at(0))
    add_login(indexer, "f2", at(1))
    add_login(indexer, "f3", at(2), user="bob")
    delivery = Delivery()
    sf.admin_report(sf.Cursor("c.cursor"), "seen.json", ADMIN, delivery)
    (_, subject, lines), = delivery.sent
    assert subject == f"Wazuh: 2 logins from outside the allowed zones on {HOST}"
    assert [text for kind, text in (line[:2] for line in lines) if "UTC" in text] == [
        "  2026-10-20 11:00 UTC  alice on ssh from 1.2.3.4 (Paris, France), server srv1",
        "  2026-10-20 11:00 UTC  bob on ssh from 1.2.3.4 (Paris, France), server srv1"]


def test_admin_summary_of_findings_updates_zone_logins_and_skipped(sf, indexer, state_dir, monkeypatch, capsys):
    write_customers(state_dir, {"acme": {"zones": ["IT", "@EU"]}})
    # Two days old: the findings before the last day are counted, not sent
    write_cursor(state_dir, ts="2026-10-18T12:00:00.000Z")
    add_finding(indexer, "old1", "2026-10-18T13:00:00.000Z", "Group old created")
    add_finding(indexer, "old2", "2026-10-19T11:59:59.999Z", "Group old created")
    add_finding(indexer, "f1", at(0), "System service stopped - backup12", groups=("default", "acme"))
    add_finding(indexer, "f2", at(1), "User account bob deleted", groups=("default", "acme"))
    add_finding(indexer, "f3", at(2), "Wazuh FIM - File modified - /etc/hosts", agent="srv2")
    add_login(indexer, "f4", at(3))
    add_login(indexer, "f5", at(4))
    add_finding(indexer, "f6", at(5), "User account eve deleted", groups=("default", "acme"))
    add_finding(indexer, "f7", at(5), "User account eve deleted", groups=("default", "acme"))
    # An update of srv2 at 09:00:00, two hours before its file changed
    with_events(monkeypatch, sf, indexer, package_answer("srv2", [1_792_486_800_000]))
    delivery = Delivery()
    sf.admin_report(sf.Cursor("c.cursor"), "seen.json", ADMIN, delivery)
    summary = "1 login from outside the allowed zones and 4 new findings and 1 file change after package updates"
    assert delivery.sent == [(ADMIN, f"Wazuh: {summary} on {HOST}", [
        ("head", f"{summary}."),
        ("text", ""),
        ("head", "No customer"),
        ("text", ""),
        ("head", "srv2"),
        ("text", "  1 x Files changed after a package update"),
        ("text", "      modified /etc/hosts"),
        ("text", ""),
        ("head", "Customer acme"),
        ("text", ""),
        ("head", "Logins from outside the allowed zones"),
        ("text", "  Allowed: Italy (IT), Europe (continent)"),
        ("text", "  2026-10-20 11:00 UTC  alice on ssh from 1.2.3.4 (Paris, France), server srv1"),
        ("text", ""),
        ("head", "srv1"),
        ("text", "  3 x User account deleted"),
        ("text", "      eve (2), bob"),
        ("text", "  1 x System service stopped"),
        ("text", "      backup12"),
        ("text", ""),
        ("text", "2 older findings not sent: this channel was down for more than a day."),
        ("text", ""),
        ("link", "Open the dashboard", f"https://{HOST}/"),
    ])]
    assert capsys.readouterr().err == ("summary sent, 4 findings, 1 file changes after updates, 1 zone logins,"
                                       " 2 skipped\n")
    assert cursor_of(state_dir) == {"ts": at(5), "ids": ["f6", "f7"]}


def test_admin_skipped_findings_alone_are_announced(sf, indexer, state_dir):
    write_cursor(state_dir, ts="2026-10-18T12:00:00.000Z")
    add_finding(indexer, "old1", "2026-10-18T13:00:00.000Z", "Group old created")
    add_finding(indexer, "old2", "2026-10-18T14:00:00.000Z", "Group old created")
    add_finding(indexer, "old3", "2026-10-18T15:00:00.000Z", "Group old created")
    delivery = Delivery()
    sf.admin_report(sf.Cursor("c.cursor"), "seen.json", ADMIN, delivery)
    assert delivery.sent == [(ADMIN, f"Wazuh: findings not sent during an outage on {HOST}", [
        ("head", "Findings not sent during an outage."),
        ("text", ""),
        ("text", "3 older findings not sent: this channel was down for more than a day."),
        ("text", ""),
        ("link", "Open the dashboard", f"https://{HOST}/"),
    ])]
    # The cursor goes to a day ago: nothing newer was found
    assert cursor_of(state_dir) == {"ts": "2026-10-19T12:00:00.000Z", "ids": []}


def test_admin_single_skipped_finding_is_not_plural(sf, indexer, state_dir):
    write_cursor(state_dir, ts="2026-10-18T12:00:00.000Z")
    add_finding(indexer, "old1", "2026-10-18T13:00:00.000Z", "Group old created")
    delivery = Delivery()
    sf.admin_report(sf.Cursor("c.cursor"), "seen.json", ADMIN, delivery)
    assert delivery.sent[0][2][2] == ("text", "1 older finding not sent: this channel was down for more than a day.")


def test_admin_file_change_without_an_update_stays_a_finding(sf, indexer, state_dir, monkeypatch):
    write_cursor(state_dir)
    add_finding(indexer, "f1", at(0), "Wazuh FIM - File modified - /etc/hosts", agent="srv2")
    # srv2 has no package change
    with_events(monkeypatch, sf, indexer, package_answer("srv3", [1_792_486_800_000]))
    delivery = Delivery()
    sf.admin_report(sf.Cursor("c.cursor"), "seen.json", ADMIN, delivery)
    (_, subject, lines), = delivery.sent
    assert subject == f"Wazuh: 1 new finding on {HOST}"
    assert lines[2:] == [
        ("head", "srv2"),
        ("text", "  1 x Wazuh FIM - File modified"),
        ("text", "      /etc/hosts"),
        ("text", ""),
        ("link", "Open the dashboard", f"https://{HOST}/")]


def test_admin_package_search_only_when_a_file_finding_comes(sf, indexer, state_dir, monkeypatch):
    write_cursor(state_dir)
    add_finding(indexer, "f1", at(0), "Group staff created")
    with_events(monkeypatch, sf, indexer, None)
    sf.admin_report(sf.Cursor("c.cursor"), "seen.json", ADMIN, Delivery())


def test_admin_file_changes_alone_are_counted_as_updates(sf, indexer, state_dir, monkeypatch):
    write_cursor(state_dir)
    add_finding(indexer, "f1", at(0), "Wazuh FIM - File deleted - /boot/x", agent="srv2")
    with_events(monkeypatch, sf, indexer, package_answer("srv2", [1_792_486_800_000]))
    delivery = Delivery()
    sf.admin_report(sf.Cursor("c.cursor"), "seen.json", ADMIN, delivery)
    assert delivery.sent[0][1] == f"Wazuh: 1 file change after package updates on {HOST}"
    assert delivery.sent[0][2][0] == ("head", "1 file change after package updates.")


def test_admin_customers_get_one_block_each_without_the_no_customer_block(sf, indexer, state_dir):
    write_cursor(state_dir)
    add_finding(indexer, "f1", at(0), "Group a created", agent="srv1", groups=("default", "beta"))
    add_finding(indexer, "f2", at(1), "Group b created", agent="srv2", groups=("acme",))
    delivery = Delivery()
    sf.admin_report(sf.Cursor("c.cursor"), "seen.json", ADMIN, delivery)
    assert [line for line in delivery.sent[0][2] if line[0] == "head"] == [
        ("head", "2 new findings."), ("head", "Customer acme"), ("head", "srv2"),
        ("head", "Customer beta"), ("head", "srv1")]


def test_admin_one_customer_less_agents_have_no_customer_header(sf, indexer, state_dir):
    write_cursor(state_dir)
    add_finding(indexer, "f1", at(0), "Group a created")
    delivery = Delivery()
    sf.admin_report(sf.Cursor("c.cursor"), "seen.json", ADMIN, delivery)
    assert [line for line in delivery.sent[0][2] if line[0] == "head"] == [("head", "1 new finding."), ("head", "srv1")]


# zone_report


def test_zone_without_target_or_channel_forgets_the_cursor(sf, indexer, state_dir):
    write_customers(state_dir, {"acme": {"zones": ["IT"]}})
    write_cursor(state_dir)
    # No customer has an address on this channel
    sf.zone_report(sf.Cursor("c.cursor"), "seen.json", recipients, Delivery())
    assert not (state_dir / "c.cursor").exists()
    assert indexer.calls == []


def test_zone_without_a_channel_forgets_the_cursor(sf, indexer, state_dir):
    write_customers(state_dir, {"acme": {"recipients": ["a@example.org"]}})
    write_cursor(state_dir)
    sf.zone_report(sf.Cursor("c.cursor"), "seen.json", recipients, None)
    assert not (state_dir / "c.cursor").exists()
    assert indexer.calls == []


def test_zone_without_any_customer_forgets_the_cursor(sf, indexer, state_dir):
    write_cursor(state_dir)
    sf.zone_report(sf.Cursor("c.cursor"), "seen.json", recipients, Delivery())
    assert not (state_dir / "c.cursor").exists()
    assert indexer.calls == []


def test_zone_nothing_found_sends_nothing_and_saves_the_cursor(sf, indexer, state_dir):
    write_customers(state_dir, {"acme": {"zones": ["IT"], "recipients": ["a@example.org"]}})
    delivery = Delivery()
    sf.zone_report(sf.Cursor("c.cursor"), "seen.json", recipients, delivery)
    assert delivery.sent == []
    assert cursor_of(state_dir) == {"ts": FIRST_RUN, "ids": []}


def test_zone_good_delivery_sends_each_customer_its_logins(sf, indexer, state_dir):
    write_customers(state_dir, {
        "acme": {"zones": ["IT"], "recipients": ["a@example.org"]},
        "beta": {"zones": ["@EU", "FR"], "recipients": ["b@example.org", "c@example.org"]},
        "gamma": {"zones": ["US"], "recipients": []}})
    write_cursor(state_dir)
    add_login(indexer, "l1", at(0))
    add_login(indexer, "l2", at(1), customer="beta", user="bob", ip="5.6.7.8", service="imap", agent="srv9")
    # gamma has no address on this channel, and the last agent has no customer
    add_login(indexer, "l3", at(2), customer="gamma")
    add_login(indexer, "l4", at(3), customer="")
    delivery = Delivery()
    sf.zone_report(sf.Cursor("c.cursor"), "seen.json", recipients, delivery)
    assert delivery.sent == [
        (["a@example.org"], "Wazuh: 1 login from outside the allowed zones (acme)", [
            ("head", "Logins of acme from outside its allowed zones (Italy (IT)):"),
            ("text", ""),
            ("text", "2026-10-20 11:00 UTC  alice on ssh from 1.2.3.4 (Paris, France), server srv1"),
            ("text", ""),
            ("text", "Each user, address and service is reported once a day."),
            LOGINS_LINK]),
        (["b@example.org", "c@example.org"], "Wazuh: 1 login from outside the allowed zones (beta)", [
            ("head", "Logins of beta from outside its allowed zones (Europe (continent), France (FR)):"),
            ("text", ""),
            ("text", "2026-10-20 11:00 UTC  bob on imap from 5.6.7.8 (Paris, France), server srv9"),
            ("text", ""),
            ("text", "Each user, address and service is reported once a day."),
            LOGINS_LINK])]
    assert seen_of(state_dir) == {"acme:alice:1.2.3.4:ssh": NOW_TS, "beta:bob:5.6.7.8:imap": NOW_TS}
    assert cursor_of(state_dir) == {"ts": at(3), "ids": ["l4"]}


def test_zone_logins_of_one_customer_come_in_one_message(sf, indexer, state_dir):
    write_customers(state_dir, {"acme": {"zones": ["IT"], "recipients": ["a@example.org"]}})
    write_cursor(state_dir)
    add_login(indexer, "l1", at(0))
    add_login(indexer, "l2", at(1), service="imap")
    # The same user, address and service again: one line, the first
    add_login(indexer, "l3", at(2))
    delivery = Delivery()
    sf.zone_report(sf.Cursor("c.cursor"), "seen.json", recipients, delivery)
    (_, subject, lines), = delivery.sent
    assert subject == "Wazuh: 2 logins from outside the allowed zones (acme)"
    assert [text for kind, text in (line[:2] for line in lines) if "UTC" in text] == [
        "2026-10-20 11:00 UTC  alice on ssh from 1.2.3.4 (Paris, France), server srv1",
        "2026-10-20 11:00 UTC  alice on imap from 1.2.3.4 (Paris, France), server srv1"]
    assert seen_of(state_dir) == {"acme:alice:1.2.3.4:ssh": NOW_TS, "acme:alice:1.2.3.4:imap": NOW_TS}


def test_zone_known_login_is_not_sent_again(sf, indexer, state_dir):
    write_customers(state_dir, {"acme": {"zones": ["IT"], "recipients": ["a@example.org"]}})
    write_cursor(state_dir)
    (state_dir / "seen.json").write_text(json.dumps({"acme:alice:1.2.3.4:ssh": NOW_TS - 3600}))
    add_login(indexer, "l1", at(0))
    delivery = Delivery()
    sf.zone_report(sf.Cursor("c.cursor"), "seen.json", recipients, delivery)
    assert delivery.sent == []
    assert cursor_of(state_dir) == {"ts": at(0), "ids": ["l1"]}


def test_zone_login_known_for_another_customer_is_still_sent(sf, indexer, state_dir):
    write_customers(state_dir, {"acme": {"zones": ["IT"], "recipients": ["a@example.org"]}})
    write_cursor(state_dir)
    (state_dir / "seen.json").write_text(json.dumps({"beta:alice:1.2.3.4:ssh": NOW_TS - 3600}))
    add_login(indexer, "l1", at(0))
    delivery = Delivery()
    sf.zone_report(sf.Cursor("c.cursor"), "seen.json", recipients, delivery)
    assert len(delivery.sent) == 1


def test_zone_skipped_logins_are_logged(sf, indexer, state_dir, capsys):
    write_customers(state_dir, {"acme": {"zones": ["IT"], "recipients": ["a@example.org"]}})
    write_cursor(state_dir, ts="2026-10-18T12:00:00.000Z")
    add_login(indexer, "old1", "2026-10-18T13:00:00.000Z")
    add_login(indexer, "old2", "2026-10-18T14:00:00.000Z")
    delivery = Delivery()
    sf.zone_report(sf.Cursor("c.cursor"), "seen.json", recipients, delivery)
    assert delivery.sent == []
    assert capsys.readouterr().err == "2 zone logins older than a day skipped\n"


def test_zone_failed_delivery_does_not_move_the_cursor(sf, indexer, state_dir):
    write_customers(state_dir, {"acme": {"zones": ["IT"], "recipients": ["a@example.org"]}})
    write_cursor(state_dir)
    add_login(indexer, "l1", at(0))
    before = (state_dir / "c.cursor").read_text()
    with pytest.raises(RuntimeError, match="^zone alerts not sent to acme$"):
        sf.zone_report(sf.Cursor("c.cursor"), "seen.json", recipients, Delivery(fail_at={0: OSError("down")}))
    assert (state_dir / "c.cursor").read_text() == before
    assert not (state_dir / "seen.json").exists()


@pytest.mark.parametrize("failing", [0, 1, 2])
def test_zone_one_customer_that_fails_does_not_stop_the_others(sf, indexer, state_dir, capsys, failing):
    three_customers(state_dir, indexer)
    before = (state_dir / "c.cursor").read_text()
    delivery = Delivery(fail_at={failing: RuntimeError("refused")})
    with pytest.raises(RuntimeError) as raised:
        sf.zone_report(sf.Cursor("c.cursor"), "seen.json", recipients, delivery)
    assert str(raised.value) == f"zone alerts not sent to {NAMES[failing]}"
    assert delivery.calls == 3
    others = [name for number, name in enumerate(NAMES) if number != failing]
    assert [target for target, _, _ in delivery.sent] == [[f"{name}@example.org"] for name in others]
    assert (state_dir / "c.cursor").read_text() == before
    # Saved per customer: the failed one is not in the file
    assert seen_of(state_dir) == {f"{name}:alice:1.2.3.4:ssh": NOW_TS for name in others}
    assert f"zone alert to {NAMES[failing]} failed: refused\n" in capsys.readouterr().err


@pytest.mark.parametrize("failing", [0, 1, 2])
def test_zone_only_the_customer_that_failed_is_sent_again(sf, indexer, state_dir, failing):
    three_customers(state_dir, indexer)
    with pytest.raises(RuntimeError):
        sf.zone_report(sf.Cursor("c.cursor"), "seen.json", recipients,
                       Delivery(fail_at={failing: RuntimeError("refused")}))
    again = Delivery()
    sf.zone_report(sf.Cursor("c.cursor"), "seen.json", recipients, again)
    assert [target for target, _, _ in again.sent] == [[f"{NAMES[failing]}@example.org"]]
    assert cursor_of(state_dir) == {"ts": at(2), "ids": ["l-zeta"]}
    assert set(seen_of(state_dir)) == {f"{name}:alice:1.2.3.4:ssh" for name in NAMES}


def test_zone_two_customers_that_fail_are_both_named_and_sent_again(sf, indexer, state_dir):
    three_customers(state_dir, indexer)
    with pytest.raises(RuntimeError, match="^zone alerts not sent to acme, zeta$"):
        sf.zone_report(sf.Cursor("c.cursor"), "seen.json", recipients,
                       Delivery(fail_at={0: OSError("down"), 2: OSError("down")}))
    again = Delivery()
    sf.zone_report(sf.Cursor("c.cursor"), "seen.json", recipients, again)
    assert [target for target, _, _ in again.sent] == [["acme@example.org"], ["zeta@example.org"]]


def test_zone_every_customer_that_fails_leaves_the_cursor_and_the_seen_file(sf, indexer, state_dir):
    three_customers(state_dir, indexer)
    before = (state_dir / "c.cursor").read_text()
    with pytest.raises(RuntimeError, match="^zone alerts not sent to acme, beta, zeta$"):
        sf.zone_report(sf.Cursor("c.cursor"), "seen.json", recipients,
                       Delivery(fail_at={n: OSError("down") for n in range(3)}))
    assert (state_dir / "c.cursor").read_text() == before
    assert not (state_dir / "seen.json").exists()


# A mail failure and a short Telegram failure are the same to the report: sent again at the next run
@pytest.mark.parametrize("error", [
    smtplib.SMTPException("refused"),
    smtplib.SMTPAuthenticationError(535, b"bad login"),
    OSError("no route"),
    TimeoutError("slow"),
    wazuh_telegram.TelegramError(0, "no network"),
    wazuh_telegram.TelegramError(429, "Too Many Requests"),
    wazuh_telegram.TelegramError(500, "Internal Server Error"),
    wazuh_telegram.TelegramError(502, "Bad Gateway"),
])
def test_zone_mail_error_or_short_telegram_error_keeps_the_alert_for_the_next_run(sf, indexer, state_dir, error):
    three_customers(state_dir, indexer)
    before = (state_dir / "c.cursor").read_text()
    with pytest.raises(RuntimeError, match="^zone alerts not sent to beta$"):
        sf.zone_report(sf.Cursor("c.cursor"), "seen.json", recipients, Delivery(fail_at={1: error}))
    assert (state_dir / "c.cursor").read_text() == before
    again = Delivery()
    sf.zone_report(sf.Cursor("c.cursor"), "seen.json", recipients, again)
    assert [target for target, _, _ in again.sent] == [["beta@example.org"]]


def test_zone_short_telegram_error_is_logged_as_retried(sf, indexer, state_dir, capsys):
    three_customers(state_dir, indexer)
    with pytest.raises(RuntimeError):
        sf.zone_report(sf.Cursor("c.cursor"), "seen.json", recipients,
                       Delivery(fail_at={0: wazuh_telegram.TelegramError(500, "oops")}))
    assert ("zone alert to acme failed, retried at the next run: Telegram answered 500: oops\n"
            in capsys.readouterr().err)


@pytest.mark.parametrize("status", [400, 401, 403, 404])
@pytest.mark.parametrize("failing", [0, 1, 2])
def test_zone_lasting_telegram_error_drops_the_alert_and_the_others_go_on(sf, indexer, state_dir, capsys,
                                                                        failing, status):
    three_customers(state_dir, indexer)
    delivery = Delivery(fail_at={failing: wazuh_telegram.TelegramError(status, "chat not found")})
    sf.zone_report(sf.Cursor("c.cursor"), "seen.json", recipients, delivery)
    assert delivery.calls == 3
    others = [name for number, name in enumerate(NAMES) if number != failing]
    assert [target for target, _, _ in delivery.sent] == [[f"{name}@example.org"] for name in others]
    # Dropped: the cursor moves on, so the alert is not retried at each run
    assert cursor_of(state_dir) == {"ts": at(2), "ids": ["l-zeta"]}
    assert (f"zone alert to {NAMES[failing]} dropped, check its Telegram chat: Telegram answered {status}:"
            " chat not found\n") in capsys.readouterr().err


def test_zone_lasting_telegram_error_is_not_sent_again_at_the_next_run(sf, indexer, state_dir):
    three_customers(state_dir, indexer)
    sf.zone_report(sf.Cursor("c.cursor"), "seen.json", recipients,
                   Delivery(fail_at={1: wazuh_telegram.TelegramError(403, "bot was blocked")}))
    again = Delivery()
    sf.zone_report(sf.Cursor("c.cursor"), "seen.json", recipients, again)
    assert again.calls == 0


def test_zone_every_chat_with_a_lasting_error_moves_the_cursor(sf, indexer, state_dir):
    three_customers(state_dir, indexer)
    delivery = Delivery(fail_at={n: wazuh_telegram.TelegramError(400, "chat not found") for n in range(3)})
    sf.zone_report(sf.Cursor("c.cursor"), "seen.json", recipients, delivery)
    assert cursor_of(state_dir) == {"ts": at(2), "ids": ["l-zeta"]}


def test_zone_lasting_and_short_errors_together_name_only_the_short_one(sf, indexer, state_dir):
    three_customers(state_dir, indexer)
    before = (state_dir / "c.cursor").read_text()
    delivery = Delivery(fail_at={0: wazuh_telegram.TelegramError(403, "blocked"),
                                 1: wazuh_telegram.TelegramError(502, "bad gateway")})
    with pytest.raises(RuntimeError, match="^zone alerts not sent to beta$"):
        sf.zone_report(sf.Cursor("c.cursor"), "seen.json", recipients, delivery)
    assert [target for target, _, _ in delivery.sent] == [["zeta@example.org"]]
    assert (state_dir / "c.cursor").read_text() == before


def test_zone_a_chat_id_is_the_target_on_telegram(sf, indexer, state_dir):
    write_customers(state_dir, {"acme": {"zones": ["IT"], "telegram_chat_id": "-1001"},
                                "beta": {"zones": ["IT"], "telegram_chat_id": ""}})
    write_cursor(state_dir)
    add_login(indexer, "l1", at(0))
    add_login(indexer, "l2", at(1), customer="beta")
    delivery = Delivery()
    sf.zone_report(sf.Cursor("c.cursor"), "seen.json", lambda c: c.get("telegram_chat_id"), delivery)
    assert [target for target, _, _ in delivery.sent] == ["-1001"]
