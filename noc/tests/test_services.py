from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine

from core.database import check_database_ready
from repositories.report_repo import ReportRepository
from repositories.server_repo import ServerRepository
from schemas.report import DiskIn, ReportIn
from services import report_service, server_service, user_service


def disk_in(mount="/", use_percent=50):
    used = use_percent * 10
    return DiskIn(mount=mount, size_kb=1000, used_kb=used, avail_kb=1000 - used, use_percent=use_percent)


def save_report(db, hostname, received_at, disks):
    """Save a report with a chosen time (the real service always uses 'now')."""
    server = ServerRepository(db).get_or_create(hostname, received_at)
    ReportRepository(db).create_with_disks(server, received_at, disks)
    db.commit()


# --- disk_status, server_status, time_ago ---------------------------------------

@pytest.mark.parametrize(
    ("use_percent", "expected"),
    [(0, "OK"), (79, "OK"), (80, "WARNING"), (89, "WARNING"), (90, "CRITICAL"), (100, "CRITICAL")],
)
def test_disk_status_limits(use_percent, expected):
    assert server_service.disk_status(use_percent) == expected


def test_server_that_stopped_reporting_is_offline():
    three_hours_ago = datetime.now(UTC) - timedelta(hours=3)
    assert server_service.server_status(["CRITICAL"], three_hours_ago) == "OFFLINE"


def test_server_status_is_its_worst_disk():
    now = datetime.now(UTC)
    assert server_service.server_status(["OK", "WARNING"], now) == "WARNING"
    assert server_service.server_status(["WARNING", "CRITICAL", "OK"], now) == "CRITICAL"
    assert server_service.server_status(["OK"], now) == "OK"


def test_time_ago_texts():
    now = datetime.now(UTC)
    assert server_service.time_ago(now) == "just now"
    assert server_service.time_ago(now - timedelta(minutes=5)) == "5 min ago"
    assert server_service.time_ago(now - timedelta(hours=3)) == "3 h ago"
    assert server_service.time_ago(now - timedelta(days=1)) == "1 day ago"
    assert server_service.time_ago(now - timedelta(days=4)) == "4 days ago"


# --- get_servers / count_statuses / get_history -----------------------------------

def test_dashboard_uses_only_the_latest_report(db):
    now = datetime.now(UTC)
    save_report(db, "web-1", now - timedelta(minutes=30), [disk_in("/", 95)])
    save_report(db, "web-1", now, [disk_in("/", 40)])

    [server] = server_service.get_servers(db)
    assert server.hostname == "web-1"
    assert server.status == "OK"
    assert server.disks[0].use_percent == 40


def test_old_report_makes_server_offline(db):
    save_report(db, "sleepy", datetime.now(UTC) - timedelta(hours=5), [disk_in("/", 10)])
    [server] = server_service.get_servers(db)
    assert server.status == "OFFLINE"
    assert server.last_seen_ago == "5 h ago"


def test_disks_are_shown_fullest_first(db):
    save_report(db, "db-1", datetime.now(UTC), [disk_in("/boot", 6), disk_in("/data", 91), disk_in("/", 70)])
    [server] = server_service.get_servers(db)
    assert [disk.mount for disk in server.disks] == ["/data", "/", "/boot"]


def test_count_statuses(db):
    now = datetime.now(UTC)
    save_report(db, "a", now, [disk_in("/", 10)])
    save_report(db, "b", now, [disk_in("/", 85)])
    save_report(db, "c", now - timedelta(hours=3), [disk_in("/", 10)])
    counts = server_service.count_statuses(server_service.get_servers(db))
    assert counts == {"CRITICAL": 0, "WARNING": 1, "OK": 1, "OFFLINE": 1}


def test_history_of_unknown_server_is_none(db):
    assert server_service.get_history(db, "nobody") is None


def test_history_rows_have_status_and_time_text(db):
    save_report(db, "hist", datetime.now(UTC), [disk_in("/", 92)])
    [row] = server_service.get_history(db, "hist")
    assert row.status == "CRITICAL"
    assert row.received_ago == "just now"


# --- report_service / user_service ----------------------------------------------------

def test_receive_report_saves_server_report_and_disks(db):
    count = report_service.receive_report(db, ReportIn(hostname="probe-1", disks=[disk_in("/"), disk_in("/data")]))
    assert count == 2
    [server] = server_service.get_servers(db)
    assert server.hostname == "probe-1"
    assert len(server.disks) == 2


def test_record_login_counts_up(db):
    user_service.record_login(db, "test.user@example.com", "Test User")
    user = user_service.record_login(db, "Test.User@example.com", "Test User")
    assert user.login_count == 2


# --- check_database_ready ----------------------------------------------------------------

def test_empty_database_gives_a_clear_error(tmp_path):
    empty = create_engine(f"sqlite:///{tmp_path / 'empty.db'}")
    with pytest.raises(RuntimeError, match="alembic upgrade head"):
        check_database_ready(empty)


def test_migrated_database_is_ready(db):
    check_database_ready(db.get_bind())
