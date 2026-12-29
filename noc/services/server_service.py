from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from core.config import settings
from repositories.disk_usage_repo import DiskUsageRepository
from repositories.report_repo import ReportRepository
from repositories.server_repo import ServerRepository
from schemas.server import DiskStatus, HistoryRow, ServerSummary, Status


def disk_status(use_percent: int) -> Status:
    if use_percent >= settings.critical_percent:
        return "CRITICAL"
    if use_percent >= settings.warning_percent:
        return "WARNING"
    return "OK"


def server_status(disk_statuses: list[Status], last_seen: datetime) -> Status:
    """A server is as bad as its worst disk, or OFFLINE if it stopped reporting."""
    offline_limit = datetime.now(UTC) - timedelta(hours=settings.offline_hours)
    if last_seen < offline_limit:
        return "OFFLINE"
    if "CRITICAL" in disk_statuses:
        return "CRITICAL"
    if "WARNING" in disk_statuses:
        return "WARNING"
    return "OK"


def time_ago(moment: datetime) -> str:
    seconds = int((datetime.now(UTC) - moment).total_seconds())
    if seconds < 60:
        return "just now"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes} min ago"
    hours = minutes // 60
    if hours < 24:
        return f"{hours} h ago"
    days = hours // 24
    if days == 1:
        return "1 day ago"
    return f"{days} days ago"


def get_servers(db: Session) -> list[ServerSummary]:
    """Every server with its latest report: what the dashboard and Slack report show."""
    reports = ReportRepository(db)
    summaries = []
    for server in ServerRepository(db).get_all_by_name():
        latest = reports.latest_for_server(server.id)
        if latest is None:
            continue
        fullest_first = sorted(latest.disks, key=lambda disk: disk.use_percent, reverse=True)
        disks = [
            DiskStatus(mount=disk.mount, use_percent=disk.use_percent, status=disk_status(disk.use_percent))
            for disk in fullest_first
        ]
        summaries.append(
            ServerSummary(
                hostname=server.hostname,
                status=server_status([disk.status for disk in disks], latest.received_at),
                last_seen=latest.received_at,
                last_seen_ago=time_ago(latest.received_at),
                disks=disks,
            )
        )
    return summaries


def count_statuses(servers: list[ServerSummary]) -> dict[str, int]:
    counts = {"CRITICAL": 0, "WARNING": 0, "OK": 0, "OFFLINE": 0}
    for server in servers:
        counts[server.status] += 1
    return counts


def get_history(db: Session, hostname: str) -> list[HistoryRow] | None:
    """The newest disk rows of one server, or None if the server is unknown."""
    server = ServerRepository(db).get_by_hostname(hostname)
    if server is None:
        return None
    return [
        HistoryRow(
            received_at=received_at,
            received_ago=time_ago(received_at),
            mount=disk.mount,
            use_percent=disk.use_percent,
            status=disk_status(disk.use_percent),
        )
        for received_at, disk in DiskUsageRepository(db).history_for_server(server.id)
    ]
