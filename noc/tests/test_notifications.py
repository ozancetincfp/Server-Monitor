import json
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta

import pytest
import requests
from conftest import FakeMsalApp, disk, send_report
from pydantic import SecretStr, ValidationError

from core.config import Settings, settings
from schemas.report import DiskIn, ReportIn
from schemas.server import DiskStatus, ServerSummary
from scripts import send_slack_report
from services import notifier_service, notify_templates, report_service, slack_service


@pytest.fixture
def sent(monkeypatch):
    """Catch every Slack message instead of sending it. The test reads the list."""
    messages = []

    def fake_send(text, attachments=None):
        messages.append({"text": text, "attachments": attachments})
        return True

    monkeypatch.setattr(slack_service, "send_to_slack", fake_send)
    return messages


def summary(hostname, status, disks):
    now = datetime.now(UTC)
    return ServerSummary(hostname=hostname, status=status, last_seen=now, last_seen_ago="just now", disks=disks)


# --- notify_templates: the texts --------------------------------------------------------

def test_login_message():
    text = notify_templates.login_message("Test User", "test.user@example.com", 3)
    assert text == ":key: *Test User* (test.user@example.com) signed in to the NOC (login #3)"


def test_disk_report_summary_line_and_colors():
    servers = [
        summary("web-1", "CRITICAL", [DiskStatus(mount="/", use_percent=95, status="CRITICAL")]),
        summary("web-2", "OK", [DiskStatus(mount="/", use_percent=10, status="OK")]),
    ]
    counts = {"CRITICAL": 1, "WARNING": 0, "OK": 1, "OFFLINE": 0}
    text, attachments = notify_templates.disk_report(servers, counts, datetime.now(UTC))
    assert text.startswith("*NOC disk report*")
    assert "2 servers:" in text
    assert [box["color"] for box in attachments] == ["danger", "good"]
    assert "*web-1* — CRITICAL" in attachments[0]["text"]


def test_offline_server_shows_only_its_problem_disks():
    disks = [
        DiskStatus(mount="/", use_percent=85, status="WARNING"),
        DiskStatus(mount="/boot", use_percent=5, status="OK"),
    ]
    offline = summary("sleepy", "OFFLINE", disks)
    _, [box] = notify_templates.disk_report([offline], {"OFFLINE": 1}, datetime.now(UTC))
    assert "_last known:_ `/`  85%  WARNING" in box["text"]
    assert "/boot" not in box["text"]


# --- slack_service: the sending ---------------------------------------------------------

def test_without_webhook_nothing_is_sent(monkeypatch):
    monkeypatch.setattr(settings, "slack_webhook_url", SecretStr(""))

    def must_not_be_called(*args, **kwargs):
        raise AssertionError("requests.post was called without a webhook")

    monkeypatch.setattr(slack_service.requests, "post", must_not_be_called)
    assert slack_service.send_to_slack("hello") is False


def test_message_is_posted_to_the_webhook(monkeypatch):
    monkeypatch.setattr(settings, "slack_webhook_url", SecretStr("https://slack.example.com/hook"))
    calls = []

    class FakeResponse:
        def raise_for_status(self):
            pass

    def fake_post(url, json, timeout):
        calls.append({"url": url, "json": json, "timeout": timeout})
        return FakeResponse()

    monkeypatch.setattr(slack_service.requests, "post", fake_post)
    assert slack_service.send_to_slack("hello", [{"text": "box"}]) is True
    [call] = calls
    assert call["url"] == "https://slack.example.com/hook"
    assert call["json"] == {"text": "hello", "attachments": [{"text": "box"}]}
    assert call["timeout"] == 10


def test_slack_being_down_does_not_crash(monkeypatch):
    monkeypatch.setattr(settings, "slack_webhook_url", SecretStr("https://slack.example.com/hook"))

    def slack_is_down(*args, **kwargs):
        raise requests.ConnectionError("no route to host")

    monkeypatch.setattr(slack_service.requests, "post", slack_is_down)
    assert slack_service.send_to_slack("hello") is False


# --- notifier_service: what is sent when --------------------------------------------

def test_sign_in_sends_a_login_message(client, sent):
    client.get("/login", follow_redirects=False)
    client.get(f"/auth/callback?state={FakeMsalApp.STATE}&code=fake", follow_redirects=False)
    assert len(sent) == 1
    assert sent[0]["text"].startswith(":key: *Test User* (test.user@example.com) signed in to the NOC (login #")


def test_disk_report_contains_a_reported_server(db, sent):
    full_disk = DiskIn(mount="/", size_kb=100, used_kb=91, avail_kb=9, use_percent=91)
    report = ReportIn(hostname="report-me", disks=[full_disk])
    report_service.receive_report(db, report)
    notifier_service.send_disk_report(db)
    [message] = sent
    assert "*report-me* — CRITICAL" in message["attachments"][0]["text"]


# --- the report schedule: 3 times a day, Los Angeles time ------------------------------

@pytest.mark.parametrize(
    ("utc_time", "expected"),
    [
        (datetime(2026, 12, 29, 16, 10, tzinfo=UTC), True),  # winter: 08:10 in LA (UTC-8)
        (datetime(2026, 12, 29, 20, 10, tzinfo=UTC), True),  # winter: 12:10 in LA
        (datetime(2026, 12, 30, 0, 10, tzinfo=UTC), True),  # winter: 16:10 in LA (still Dec 29 there)
        (datetime(2026, 12, 29, 17, 10, tzinfo=UTC), False),  # winter: 09:10 in LA
        (datetime(2027, 7, 1, 15, 10, tzinfo=UTC), True),  # summer: 08:10 in LA (UTC-7)
        (datetime(2027, 7, 1, 16, 10, tzinfo=UTC), False),  # summer: 09:10 in LA
    ],
)
def test_report_hours_follow_los_angeles_time(utc_time, expected):
    assert notifier_service.is_report_time(utc_time) is expected


@pytest.mark.parametrize("day", [datetime(2026, 12, 29, tzinfo=UTC), datetime(2027, 7, 1, tzinfo=UTC)])
def test_exactly_three_reports_a_day(day):
    """Cron starts the script at :10 of every hour: only 3 of those 24 runs may send."""
    runs = [day + timedelta(hours=hour, minutes=10) for hour in range(24)]
    assert sum(notifier_service.is_report_time(run) for run in runs) == 3


def test_unknown_time_zone_is_refused():
    with pytest.raises(ValidationError):
        Settings(slack_report_timezone="America/LosAngeles")


def test_impossible_hour_is_refused():
    with pytest.raises(ValidationError):
        Settings(slack_report_hours=[8, 25])


# --- the report script ---------------------------------------------------------------

def test_script_sends_nothing_outside_the_report_hours(monkeypatch, sent):
    monkeypatch.setattr(notifier_service, "is_report_time", lambda now=None: False)
    send_slack_report.main([])
    assert sent == []


def test_script_sends_one_report_during_a_report_hour(client, sent, monkeypatch):
    monkeypatch.setattr(notifier_service, "is_report_time", lambda now=None: True)
    send_report(client, "script-host", [disk("/", 40)])
    send_slack_report.main([])
    [message] = sent
    assert message["text"].startswith("*NOC disk report*")
    assert any("*script-host*" in box["text"] for box in message["attachments"])


def test_now_flag_sends_whatever_the_time(monkeypatch, sent):
    monkeypatch.setattr(notifier_service, "is_report_time", lambda now=None: False)
    send_slack_report.main(["--now"])
    assert len(sent) == 1


def run_like_cron(command, report_hours):
    """Runs the real command in its own process, like cron does, with chosen report hours."""
    env = {**os.environ, "SLACK_REPORT_HOURS": json.dumps(report_hours)}
    return subprocess.run(command, capture_output=True, text=True, timeout=30, env=env)


@pytest.mark.parametrize(
    "command",
    [
        [sys.executable, "-m", "scripts.send_slack_report"],  # the new cron command (from R8)
        [sys.executable, "slack_report.py"],  # the old cron command, still working until R8
    ],
)
def test_cron_commands_send_during_a_report_hour(command):
    result = run_like_cron(command, report_hours=list(range(24)))  # every hour is a report hour
    assert result.returncode == 0, result.stderr
    assert "*NOC disk report*" in result.stderr


def test_cron_command_stays_quiet_outside_the_report_hours():
    result = run_like_cron([sys.executable, "-m", "scripts.send_slack_report"], report_hours=[])
    assert result.returncode == 0, result.stderr
    assert "nothing sent" in result.stderr
    assert "*NOC disk report*" not in result.stderr
