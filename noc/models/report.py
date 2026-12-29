from datetime import datetime

from sqlalchemy import ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.database import Base, UTCDateTime


class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (Index("ix_reports_server_id_received_at", "server_id", "received_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    server_id: Mapped[int] = mapped_column(ForeignKey("servers.id", ondelete="CASCADE"))
    received_at: Mapped[datetime] = mapped_column(UTCDateTime())

    server: Mapped["Server"] = relationship(back_populates="reports")  # noqa: F821
    disks: Mapped[list["DiskUsage"]] = relationship(back_populates="report", cascade="all, delete-orphan")  # noqa: F821
