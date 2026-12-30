from sqlalchemy.orm import Session

from core.database import utc_now
from repositories.report_repo import ReportRepository
from repositories.server_repo import ServerRepository
from schemas.report import ReportIn


def receive_report(db: Session, report: ReportIn) -> int:
    """Save a probe's report: the server, the report and its disks, all together."""
    received_at = utc_now()
    server = ServerRepository(db).get_or_create(report.hostname, received_at)
    ReportRepository(db).create_with_disks(server, received_at, report.disks)
    db.commit()
    return len(report.disks)
