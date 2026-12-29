from datetime import datetime

from sqlalchemy import select

from models import Server
from repositories.base import BaseRepository


class ServerRepository(BaseRepository[Server]):
    model = Server

    def get_by_hostname(self, hostname: str) -> Server | None:
        return self.db.scalar(select(Server).where(Server.hostname == hostname))

    def get_or_create(self, hostname: str, seen_at: datetime) -> Server:
        """Return the server with this name, creating it the first time it reports."""
        server = self.get_by_hostname(hostname)
        if server is None:
            return self.create(hostname=hostname, first_seen_at=seen_at, last_seen_at=seen_at)
        return self.update(server, last_seen_at=seen_at)

    def get_all_by_name(self) -> list[Server]:
        return list(self.db.scalars(select(Server).order_by(Server.hostname)))
