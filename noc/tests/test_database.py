from datetime import UTC, datetime, timedelta

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models import DiskUsage, Report, Server, User


def alembic_config(database_url):
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", database_url)
    return config


@pytest.fixture
def database_url(tmp_path):
    url = f"sqlite:///{tmp_path / 'migrated.db'}"
    command.upgrade(alembic_config(url), "head")
    return url


@pytest.fixture
def db(database_url):
    engine = create_engine(database_url)
    with Session(engine) as session:
        yield session
    engine.dispose()


def test_migrations_create_all_tables(database_url):
    tables = set(inspect(create_engine(database_url)).get_table_names())
    assert {"servers", "reports", "disk_usages", "users"} <= tables


def test_models_and_migrations_match(database_url):
    # Fails if a model was changed without writing a new migration.
    command.check(alembic_config(database_url))


def test_migrations_can_be_undone_and_redone(database_url):
    command.downgrade(alembic_config(database_url), "base")
    assert "servers" not in inspect(create_engine(database_url)).get_table_names()
    command.upgrade(alembic_config(database_url), "head")
    assert "servers" in inspect(create_engine(database_url)).get_table_names()


def test_server_with_report_and_disks(db):
    now = datetime.now(UTC)
    server = Server(hostname="host-1", first_seen_at=now, last_seen_at=now)
    report = Report(server=server, received_at=now)
    report.disks = [
        DiskUsage(mount="/", size_kb=1000, used_kb=500, avail_kb=500, use_percent=50),
        DiskUsage(mount="/boot/efi", size_kb=100, used_kb=6, avail_kb=94, use_percent=6),
    ]
    db.add(server)
    db.commit()

    saved = db.scalar(select(Server).where(Server.hostname == "host-1"))
    assert len(saved.reports) == 1
    assert sorted(d.mount for d in saved.reports[0].disks) == ["/", "/boot/efi"]


def test_times_come_back_in_utc(db):
    istanbul_time = datetime(2026, 12, 18, 21, 0, tzinfo=UTC) + timedelta(hours=3)
    db.add(Server(hostname="time-host", first_seen_at=istanbul_time, last_seen_at=istanbul_time))
    db.commit()
    db.expire_all()
    saved = db.scalar(select(Server).where(Server.hostname == "time-host"))
    assert saved.first_seen_at.tzinfo is not None
    assert saved.first_seen_at == istanbul_time


def test_time_without_time_zone_is_refused(db):
    db.add(Server(hostname="naive-host", first_seen_at=datetime(2026, 1, 1), last_seen_at=datetime(2026, 1, 1)))
    with pytest.raises(Exception):
        db.commit()


def test_hostname_must_be_unique(db):
    now = datetime.now(UTC)
    db.add(Server(hostname="same", first_seen_at=now, last_seen_at=now))
    db.commit()
    db.add(Server(hostname="same", first_seen_at=now, last_seen_at=now))
    with pytest.raises(IntegrityError):
        db.commit()


def test_deleting_a_server_deletes_its_reports_and_disks(db):
    now = datetime.now(UTC)
    server = Server(hostname="to-delete", first_seen_at=now, last_seen_at=now)
    disk = DiskUsage(mount="/", size_kb=1, used_kb=1, avail_kb=0, use_percent=100)
    server.reports = [Report(received_at=now, disks=[disk])]
    db.add(server)
    db.commit()
    db.delete(server)
    db.commit()
    assert db.scalar(select(Report)) is None
    assert db.scalar(select(DiskUsage)) is None


def test_user_login_count_starts_at_zero(db):
    now = datetime.now(UTC)
    db.add(User(email="a@example.com", name="A", first_login_at=now, last_login_at=now))
    db.commit()
    assert db.scalar(select(User)).login_count == 0
    