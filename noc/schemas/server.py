from datetime import datetime
from typing import Literal

from pydantic import BaseModel

Status = Literal["OK", "WARNING", "CRITICAL", "OFFLINE"]


class DiskStatus(BaseModel):
    """One disk of a server's latest report, with its status."""

    mount: str
    use_percent: int
    status: Status


class ServerSummary(BaseModel):
    """One row of the dashboard."""

    hostname: str
    status: Status
    last_seen: datetime
    last_seen_ago: str
    disks: list[DiskStatus]


class HistoryRow(BaseModel):
    """One row of a server's history page."""

    received_at: datetime
    received_ago: str
    mount: str
    use_percent: int
    status: Status
