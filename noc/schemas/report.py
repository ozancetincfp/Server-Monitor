from pydantic import BaseModel, Field


class DiskIn(BaseModel):
    """One disk, as a probe sends it."""

    mount: str = Field(min_length=1, max_length=255)
    size_kb: int = Field(ge=0)
    used_kb: int = Field(ge=0)
    avail_kb: int = Field(ge=0)
    use_percent: int = Field(ge=0)


class ReportIn(BaseModel):
    """A full report from one probe: the server's name and all its disks."""

    hostname: str = Field(min_length=1, max_length=255)
    disks: list[DiskIn]
    