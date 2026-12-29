from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from core.database import get_db
from core.security import require_api_key
from schemas.report import ReportIn
from services import report_service

router = APIRouter(prefix="/api", dependencies=[Depends(require_api_key)])


@router.post("/reports")
def receive_report(report: ReportIn, db: Session = Depends(get_db)):
    disk_count = report_service.receive_report(db, report)
    return {"received": True, "disk_count": disk_count}
