from datetime import datetime

from sqlalchemy import select

from models import DiskUsage, Report
from repositories.base import BaseRepository


class DiskUsageRepository(BaseRepository[DiskUsage]):
    model = DiskUsage

    def history_for_server(self, server_id: int, limit: int = 100) -> list[tuple[datetime, DiskUsage]]:
        """The newest disk rows of one server, each with the time its report arrived."""
        rows = self.db.execute(
            select(Report.received_at, DiskUsage)
            .join(DiskUsage.report)
            .where(Report.server_id == server_id)
            .order_by(Report.received_at.desc(), DiskUsage.id)
            .limit(limit)
        )
        return [(received_at, disk) for received_at, disk in rows]
