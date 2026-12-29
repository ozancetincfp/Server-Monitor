from datetime import datetime

from sqlalchemy import select

from models import User
from repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    model = User

    def get_by_email(self, email: str) -> User | None:
        return self.db.scalar(select(User).where(User.email == email.lower()))

    def record_login(self, email: str, name: str, logged_in_at: datetime) -> User:
        """Create the user on their first login, otherwise update them."""
        user = self.get_by_email(email)
        if user is None:
            return self.create(
                email=email.lower(),
                name=name,
                first_login_at=logged_in_at,
                last_login_at=logged_in_at,
                login_count=1,
            )
        return self.update(user, name=name, last_login_at=logged_in_at, login_count=user.login_count + 1)
