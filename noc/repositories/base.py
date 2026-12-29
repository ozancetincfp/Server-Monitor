from sqlalchemy import select
from sqlalchemy.orm import Session

from core.database import Base


class BaseRepository[ModelT: Base]:
    """get / get_all / create / update / delete for one table.

    Repositories only "flush": they send changes to the database inside the
    current transaction. The service that uses them decides when to commit,
    so several steps are saved together, or not at all.
    """

    model: type[ModelT]

    def __init__(self, db: Session):
        self.db = db

    def get(self, id: int) -> ModelT | None:
        return self.db.get(self.model, id)

    def get_all(self, limit: int = 100) -> list[ModelT]:
        return list(self.db.scalars(select(self.model).limit(limit)))

    def create(self, **fields) -> ModelT:
        obj = self.model(**fields)
        self.db.add(obj)
        self.db.flush()
        return obj

    def update(self, obj: ModelT, **fields) -> ModelT:
        for name, value in fields.items():
            if not hasattr(self.model, name):
                raise AttributeError(f"{self.model.__name__} has no column '{name}'")
            setattr(obj, name, value)
        self.db.flush()
        return obj

    def delete(self, obj: ModelT) -> None:
        self.db.delete(obj)
        self.db.flush()
