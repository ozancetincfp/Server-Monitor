from sqlalchemy import BigInteger, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.database import Base


class DiskUsage(Base):
    __tablename__ = "disk_usages"

    id: Mapped[int] = mapped_column(primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("reports.id", ondelete="CASCADE"), index=True)
    mount: Mapped[str] = mapped_column(String(255))
    size_kb: Mapped[int] = mapped_column(BigInteger)
    used_kb: Mapped[int] = mapped_column(BigInteger)
    avail_kb: Mapped[int] = mapped_column(BigInteger)
    use_percent: Mapped[int]

    report: Mapped["Report"] = relationship(back_populates="disks")  # noqa: F821
    