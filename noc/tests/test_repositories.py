from datetime import UTC, datetime, timedelta

import pytest

from repositories.disk_usage_repo import DiskUsageRepository
from repositories.report_repo import ReportRepository
from repositories.server_repo import ServerRepository
from repositories.user_repo import UserRepository
from schemas.report import DiskIn

NOW = datetime(2026, 12, 29, 12, 0, tzinfo=UTC)


def disk_in(mount="/", use_percent=50):
    used = use_percent * 10
    return DiskIn(mount=mount, size_kb=1000, used_kb=used, avail_kb=1000 - used, use_percent=use_percent)


# --- BaseRepository (shared by every repository) -----------------------------

def test_create_get_update_delete(db):
    servers = ServerRepository(db)
    server = servers.create(hostname="crud-host", first_seen_at=NOW, last_seen_at=NOW)
    assert servers.get(server.id).hostname == "crud-host"

    servers.update(server, hostname="renamed-host")
    assert servers.get(server.id).hostname == "renamed-host"

    servers.delete(server)
    assert servers.get(server.id) is None


def test_update_refuses_unknown_column(db):
    servers = ServerRepository(db)
    server = servers.create(hostname="h", first_seen_at=NOW, last_seen_at=NOW)
    with pytest.raises(AttributeError):
        servers.update(server, hostnme="typo")


# --- ServerRepository ------------------------------------------------------------

def test_get_or_create_creates_once_then_updates_last_seen(db):
    servers = ServerRepository(db)
    first = servers.get_or_create("probe-host", NOW)
    later = servers.get_or_create("probe-host", NOW + timedelta(hours=1))

    assert first.id == later.id
    assert later.first_seen_at == NOW
    assert later.last_seen_at == NOW + timedelta(hours=1)
    assert len(servers.get_all()) == 1


def test_servers_are_sorted_by_name(db):
    servers = ServerRepository(db)
    for name in ["zeta", "alpha", "mike"]:
        servers.get_or_create(name, NOW)
    assert [s.hostname for s in servers.get_all_by_name()] == ["alpha", "mike", "zeta"]


# --- ReportRepository --------------------------------------------------------------

def test_report_is_saved_with_its_disks(db):
    server = ServerRepository(db).get_or_create("disk-host", NOW)
    report = ReportRepository(db).create_with_disks(server, NOW, [disk_in("/", 40), disk_in("/data", 90)])

    assert report.id is not None
    assert sorted(d.mount for d in report.disks) == ["/", "/data"]


def test_latest_report_is_the_newest_one(db):
    server = ServerRepository(db).get_or_create("latest-host", NOW)
    reports = ReportRepository(db)
    reports.create_with_disks(server, NOW, [disk_in("/", 10)])
    reports.create_with_disks(server, NOW + timedelta(hours=2), [disk_in("/", 30)])
    reports.create_with_disks(server, NOW + timedelta(hours=1), [disk_in("/", 20)])

    latest = reports.latest_for_server(server.id)
    assert latest.received_at == NOW + timedelta(hours=2)
    assert latest.disks[0].use_percent == 30


def test_latest_report_of_unknown_server_is_none(db):
    assert ReportRepository(db).latest_for_server(999) is None


# --- DiskUsageRepository -----------------------------------------------------------

def test_history_is_newest_first_and_limited(db):
    server = ServerRepository(db).get_or_create("history-host", NOW)
    reports = ReportRepository(db)
    for hour in range(5):
        reports.create_with_disks(server, NOW + timedelta(hours=hour), [disk_in("/", hour), disk_in("/boot", 1)])

    history = DiskUsageRepository(db).history_for_server(server.id, limit=4)
    times = [received_at for received_at, disk in history]
    assert len(history) == 4
    assert times == sorted(times, reverse=True)
    assert times[0] == NOW + timedelta(hours=4)


def test_history_only_shows_one_server(db):
    servers = ServerRepository(db)
    reports = ReportRepository(db)
    mine = servers.get_or_create("mine", NOW)
    other = servers.get_or_create("other", NOW)
    reports.create_with_disks(mine, NOW, [disk_in("/mine")])
    reports.create_with_disks(other, NOW, [disk_in("/other")])

    mounts = [disk.mount for _, disk in DiskUsageRepository(db).history_for_server(mine.id)]
    assert mounts == ["/mine"]


# --- UserRepository ------------------------------------------------------------------

def test_first_login_creates_the_user(db):
    user = UserRepository(db).record_login("test.user@example.com", "Test User", NOW)
    assert user.login_count == 1
    assert user.first_login_at == NOW


def test_next_login_counts_up_and_keeps_first_login(db):
    users = UserRepository(db)
    users.record_login("a@example.com", "Old Name", NOW)
    user = users.record_login("a@example.com", "New Name", NOW + timedelta(days=1))

    assert user.login_count == 2
    assert user.name == "New Name"
    assert user.first_login_at == NOW
    assert user.last_login_at == NOW + timedelta(days=1)


def test_email_is_not_case_sensitive(db):
    users = UserRepository(db)
    users.record_login("Ozan.Cetin@Example.com", "Ozan", NOW)
    users.record_login("ozan.cetin@example.com", "Ozan", NOW)

    assert len(users.get_all()) == 1
    assert users.get_by_email("OZAN.CETIN@EXAMPLE.COM").login_count == 2


# --- Schemas (what a probe is allowed to send) -----------------------------------------

def test_negative_or_empty_values_are_refused():
    from pydantic import ValidationError

    from schemas.report import ReportIn

    with pytest.raises(ValidationError):
        DiskIn(mount="/", size_kb=-1, used_kb=0, avail_kb=0, use_percent=0)
    with pytest.raises(ValidationError):
        ReportIn(hostname="", disks=[])
