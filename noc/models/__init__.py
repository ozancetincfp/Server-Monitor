# Importing every model here puts all tables on Base.metadata,
# so Alembic can see them when it writes migrations.
from models.disk_usage import DiskUsage
from models.report import Report
from models.server import Server
from models.user import User

__all__ = ["DiskUsage", "Report", "Server", "User"]
