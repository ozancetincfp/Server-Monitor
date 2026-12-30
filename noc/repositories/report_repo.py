from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from models import DiskUsage, Report, Server
from repositories.base import BaseRepository
from schemas.report import DiskIn


class ReportRepository(BaseRepository[Report]):
    model = Report

    def create_with_disks(self, server: Server, received_at: datetime, disks: list[DiskIn]) -> Report:
        """Save one report and all its disks together."""
        report = Report(
            server=server,
            received_at=received_at,
            disks=[DiskUsage(**disk.model_dump()) for disk in disks],
        )
        self.db.add(report)
        self.db.flush()
        return report

    def latest_for_server(self, server_id: int) -> Report | None:
        """The newest report of one server, with its disks already loaded."""
        return self.db.scalar(
            select(Report)
            .where(Report.server_id == server_id)
            .order_by(Report.received_at.desc())
            .limit(1)
            .options(selectinload(Report.disks))
        )
