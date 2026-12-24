#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import fcntl
import sys

import pytest

CHANNELS = [
    ("admin email", "send-findings-email.cursor"),
    ("customer email", "send-findings-zones.cursor"),
    ("admin telegram", "send-findings-telegram.cursor"),
    ("customer telegram", "send-findings-zones-telegram.cursor"),
]


class Reports:
    """admin_report and zone_report as recorders. A cursor path in `errors` makes its channel raise."""

    def __init__(self):
        self.calls = []
        self.errors = {}

    def record(self, kind, cursor, seen_file, target, deliver):
        self.calls.append((kind, cursor.path, seen_file, target, deliver))
        if cursor.path in self.errors:
            raise self.errors[cursor.path]

    def admin(self, cursor, seen_file, target, deliver):
        self.record("admin", cursor, seen_file, target, deliver)

    def zone(self, cursor, seen_file, target, deliver):
        self.record("zone", cursor, seen_file, target, deliver)

    def paths(self):
        return [path for _, path, _, _, _ in self.calls]


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    for name in ("NOTIFY_RECIPIENTS", "NOTIFY_ENABLED", "TELEGRAM_ENABLED", "TELEGRAM_ADMIN_ENABLED",
                 "TELEGRAM_CHAT_ID", "EXPORT_URL"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def reports(sf, monkeypatch):
    reports = Reports()
    monkeypatch.setattr(sf, "admin_report", reports.admin)
    monkeypatch.setattr(sf, "zone_report", reports.zone)
    monkeypatch.setattr(sf, "mailer", lambda: "MAIL")
    monkeypatch.setattr(sf, "telegram", lambda: "CHAT")
    return reports


def run(monkeypatch, sf, option="--email"):
    monkeypatch.setattr(sys, "argv", ["send-findings", option])
    return sf.main()


def test_every_channel_runs_with_its_own_cursor_and_seen_file(sf, reports, monkeypatch):
    monkeypatch.setenv("NOTIFY_RECIPIENTS", "a@example.org,b@example.org")
    monkeypatch.setenv("TELEGRAM_ENABLED", "True")
    monkeypatch.setenv("TELEGRAM_ADMIN_ENABLED", "True")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "-100")
    assert run(monkeypatch, sf) == 0
    assert [call[:3] + call[4:] for call in reports.calls] == [
        ("admin", "send-findings-email.cursor", "login-zone-admin.json", "MAIL"),
        ("zone", "send-findings-zones.cursor", "login-zone-alerts.json", "MAIL"),
        ("admin", "send-findings-telegram.cursor", "login-zone-admin-telegram.json", "CHAT"),
        ("zone", "send-findings-zones-telegram.cursor", "login-zone-alerts-telegram.json", "CHAT")]
    assert reports.calls[0][3] == ["a@example.org", "b@example.org"]
    assert reports.calls[2][3] == "-100"


def test_customer_email_target_is_its_recipients(sf, reports, monkeypatch):
    run(monkeypatch, sf)
    target = reports.calls[1][3]
    assert target({"recipients": ["a@example.org"]}) == ["a@example.org"]
    assert not target({})


@pytest.mark.parametrize("bot, enabled, chat, expected", [
    ("True", True, "-5", "-5"),
    ("True", True, "", ""),
    ("True", False, "-5", ""),
    ("True", None, "-5", ""),
    ("False", True, "-5", ""),
    (None, True, "-5", ""),
])
def test_customer_telegram_target_is_its_chat(sf, reports, monkeypatch, bot, enabled, chat, expected):
    if bot:
        monkeypatch.setenv("TELEGRAM_ENABLED", bot)
    customer = {"telegram_chat_id": chat}
    if enabled is not None:
        customer["telegram_enabled"] = enabled
    run(monkeypatch, sf)
    assert reports.calls[3][3](customer) == expected


@pytest.mark.parametrize("failing", CHANNELS)
def test_a_channel_that_fails_does_not_stop_the_others_and_the_exit_code_is_1(sf, reports, monkeypatch, capsys,
                                                                            failing):
    name, path = failing
    reports.errors[path] = RuntimeError("boom")
    assert run(monkeypatch, sf) == 1
    assert reports.paths() == [path for _, path in CHANNELS]
    assert capsys.readouterr().err == f"{name} failed: boom\n"


def test_every_channel_that_fails_is_logged_and_the_exit_code_is_1(sf, reports, monkeypatch, capsys):
    for number, (_, path) in enumerate(CHANNELS):
        reports.errors[path] = OSError(f"down {number}")
    assert run(monkeypatch, sf) == 1
    assert capsys.readouterr().err == "".join(f"{name} failed: down {n}\n" for n, (name, _) in enumerate(CHANNELS))


def test_all_channels_well_gives_exit_code_0_and_no_log(sf, reports, monkeypatch, capsys):
    assert run(monkeypatch, sf) == 0
    assert capsys.readouterr().err == ""


def test_the_exit_code_stays_1_when_the_last_channel_is_fine(sf, reports, monkeypatch):
    reports.errors["send-findings-email.cursor"] = RuntimeError("boom")
    assert run(monkeypatch, sf) == 1


def test_mailer_that_fails_keeps_the_telegram_channels_going(sf, reports, monkeypatch, capsys):
    def broken():
        raise RuntimeError("redis down")

    monkeypatch.setattr(sf, "mailer", broken)
    assert run(monkeypatch, sf) == 1
    assert capsys.readouterr().err == "email failed: redis down\n"
    assert reports.paths() == [path for _, path in CHANNELS]
    # Without a mailer the email channels get no way to deliver
    assert [call[4] for call in reports.calls] == [None, None, None, None]


def test_no_smarthost_is_not_a_failure(sf, reports, monkeypatch, capsys):
    monkeypatch.setattr(sf, "mailer", lambda: None)
    assert run(monkeypatch, sf) == 0
    assert capsys.readouterr().err == ""
    assert [call[4] for call in reports.calls[:2]] == [None, None]


@pytest.mark.parametrize("listed, switch, expected", [
    ("a@example.org", None, ["a@example.org"]),
    ("a@example.org,b@example.org", None, ["a@example.org", "b@example.org"]),
    ("a@example.org,,b@example.org,", None, ["a@example.org", "b@example.org"]),
    ("", None, []),
    ("a@example.org", "True", ["a@example.org"]),
    ("a@example.org", "False", []),
    ("", "True", []),
    ("", "False", []),
])
def test_admin_recipients(sf, reports, monkeypatch, listed, switch, expected):
    if listed:
        monkeypatch.setenv("NOTIFY_RECIPIENTS", listed)
    if switch:
        monkeypatch.setenv("NOTIFY_ENABLED", switch)
    run(monkeypatch, sf)
    assert reports.calls[0][3] == expected


@pytest.mark.parametrize("bot, admin, chat_id, admin_target, bot_asked", [
    (None, "True", "-1", "", False),
    ("False", "True", "-1", "", False),
    ("True", None, "-1", "", True),
    ("True", "False", "-1", "", True),
    ("True", "True", "-1", "-1", True),
    ("True", "True", "", "", True),
])
def test_telegram_switches(sf, reports, monkeypatch, bot, admin, chat_id, admin_target, bot_asked):
    asked = []
    monkeypatch.setattr(sf, "telegram", lambda: asked.append(1) or "CHAT")
    for name, value in (("TELEGRAM_ENABLED", bot), ("TELEGRAM_ADMIN_ENABLED", admin), ("TELEGRAM_CHAT_ID", chat_id)):
        if value:
            monkeypatch.setenv(name, value)
    run(monkeypatch, sf)
    assert bool(asked) is bot_asked
    assert reports.calls[2][3] == admin_target
    # The bot switch stops the chats of the customers too
    assert [call[4] for call in reports.calls[2:]] == ["CHAT" if bot_asked else None] * 2


@pytest.mark.parametrize("argv", [[], ["--other"], ["--emails"], [""]])
def test_usage_error(sf, reports, monkeypatch, state_dir, argv):
    monkeypatch.setattr(sys, "argv", ["send-findings"] + argv)
    with pytest.raises(SystemExit) as raised:
        sf.main()
    assert raised.value.code == "usage: send-findings --export|--email"
    assert reports.calls == []
    assert list(state_dir.iterdir()) == []


def test_export_runs_with_its_own_cursor(sf, monkeypatch):
    cursors = []
    monkeypatch.setattr(sf, "export", lambda cursor: cursors.append(cursor.path) or 7)
    monkeypatch.setattr(sf, "mailer", lambda: pytest.fail("no email for the export"))
    assert run(monkeypatch, sf, "--export") == 7
    assert cursors == ["send-findings-export.cursor"]


@pytest.fixture
def held(state_dir):
    """Another run of the same output holds its lock."""
    locks = []

    def hold(output):
        lock = open(state_dir / f"send-findings-{output}.lock", "w")
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        locks.append(lock)

    yield hold
    for lock in locks:
        lock.close()


def test_email_run_still_going_is_not_overlapped(sf, reports, monkeypatch, held, capsys):
    held("email")
    assert run(monkeypatch, sf) == 0
    assert reports.calls == []
    assert capsys.readouterr().err == "previous run still going\n"


def test_export_run_still_going_is_not_overlapped(sf, monkeypatch, held, capsys):
    monkeypatch.setattr(sf, "export", lambda cursor: pytest.fail("export must not run"))
    held("export")
    assert run(monkeypatch, sf, "--export") == 0
    assert capsys.readouterr().err == "previous run still going\n"


def test_a_lock_of_one_output_does_not_hold_the_other(sf, reports, monkeypatch, held):
    held("export")
    assert run(monkeypatch, sf) == 0
    assert len(reports.calls) == 4


def test_the_lock_is_free_after_a_run(sf, reports, monkeypatch, state_dir):
    run(monkeypatch, sf)
    with open(state_dir / "send-findings-email.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    assert run(monkeypatch, sf) == 0
    assert len(reports.calls) == 8


def test_the_lock_is_free_after_a_channel_failed(sf, reports, monkeypatch, state_dir):
    reports.errors["send-findings-email.cursor"] = RuntimeError("boom")
    run(monkeypatch, sf)
    with open(state_dir / "send-findings-email.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
