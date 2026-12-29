from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from core.database import get_db
from core.security import require_user
from schemas.server import HistoryRow, ServerSummary
from services import server_service

router = APIRouter(prefix="/api", dependencies=[Depends(require_user)])


@router.get("/servers")
def list_servers(db: Session = Depends(get_db)) -> list[ServerSummary]:
    return server_service.get_servers(db)


@router.get("/servers/{hostname}")
def server_history(hostname: str, db: Session = Depends(get_db)) -> list[HistoryRow]:
    history = server_service.get_history(db, hostname)
    if not history:
        raise HTTPException(status_code=404, detail="Server not found")
    return history
