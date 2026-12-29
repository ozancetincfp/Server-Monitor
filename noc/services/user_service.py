from sqlalchemy.orm import Session

from core.database import utc_now
from models import User
from repositories.user_repo import UserRepository


def record_login(db: Session, email: str, name: str) -> User:
    """Remember a sign-in: create the user the first time, otherwise count up."""
    user = UserRepository(db).record_login(email, name, utc_now())
    db.commit()
    return user
