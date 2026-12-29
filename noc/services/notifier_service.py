from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from core.config import settings
from services import notify_templates, server_service, slack_service


def notify_login(name: str, email: str, login_count: int) -> bool:
    return slack_service.send_to_slack(notify_templates.login_message(name, email, login_count))


def is_report_time(now: datetime | None = None) -> bool:
    """True during the report hours, counted in the report time zone (Los Angeles by default)."""
    now = now or datetime.now(UTC)
    local_time = now.astimezone(ZoneInfo(settings.slack_report_timezone))
    return local_time.hour in settings.slack_report_hours


def send_disk_report(db: Session) -> bool:
    servers = server_service.get_servers(db)
    counts = server_service.count_statuses(servers)
    text, attachments = notify_templates.disk_report(servers, counts, datetime.now(UTC))
    return slack_service.send_to_slack(text, attachments)
