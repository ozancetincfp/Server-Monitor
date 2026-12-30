from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from core.database import get_db
from core.security import require_user
from core.templates import templates
from services import server_service

router = APIRouter(dependencies=[Depends(require_user)])


@router.get("/", response_class=HTMLResponse)
def dashboard(request: Request, user: dict = Depends(require_user), db: Session = Depends(get_db)):
    servers = server_service.get_servers(db)
    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {"servers": servers, "counts": server_service.count_statuses(servers), "user": user},
    )


@router.get("/partials/servers", response_class=HTMLResponse)
def servers_partial(request: Request, db: Session = Depends(get_db)):
    servers = server_service.get_servers(db)
    return templates.TemplateResponse(
        request,
        "partials/servers.html",
        {"servers": servers, "counts": server_service.count_statuses(servers)},
    )


@router.get("/servers/{hostname}", response_class=HTMLResponse)
def server_page(request: Request, hostname: str, user: dict = Depends(require_user), db: Session = Depends(get_db)):
    history = server_service.get_history(db, hostname)
    if not history:
        raise HTTPException(status_code=404, detail="Server not found")
    return templates.TemplateResponse(
        request,
        "server.html",
        {"hostname": hostname, "history": history, "user": user},
    )


@router.get("/partials/servers/{hostname}", response_class=HTMLResponse)
def history_partial(request: Request, hostname: str, db: Session = Depends(get_db)):
    history = server_service.get_history(db, hostname)
    if not history:
        raise HTTPException(status_code=404, detail="Server not found")
    return templates.TemplateResponse(request, "partials/history.html", {"history": history})
