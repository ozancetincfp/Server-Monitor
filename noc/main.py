import secrets

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from starlette.middleware.sessions import SessionMiddleware

from core.config import settings
from core.database import check_database_ready, get_db
from routers.auth import router as auth_router
from schemas.report import ReportIn
from services import report_service, server_service

if not settings.session_secret.get_secret_value():
    raise RuntimeError("SESSION_SECRET is missing in noc/.env")

check_database_ready()

app = FastAPI()
templates = Jinja2Templates(directory="templates")
app.mount("/static", StaticFiles(directory="static"), name="static")
app.include_router(auth_router)

PUBLIC_PATHS = {"/health", "/login", "/auth/callback", "/logout"}


@app.middleware("http")
async def require_login(request: Request, call_next):
    path = request.url.path
    if path in PUBLIC_PATHS or path.startswith("/static/"):
        return await call_next(request)
    if path == "/api/reports" and request.method == "POST":
        return await call_next(request)
    if request.session.get("user"):
        return await call_next(request)
    if path.startswith("/api/") or path.startswith("/partials/"):
        return JSONResponse({"detail": "Not signed in"}, status_code=401)
    return RedirectResponse("/login")


app.add_middleware(
    SessionMiddleware,
    secret_key=settings.session_secret.get_secret_value(),
    max_age=settings.session_hours * 3600,
    same_site="lax",
    https_only=settings.session_https_only,
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/about")
def about():
    return {"project": "NOC", "version": 1}


@app.post("/api/reports")
def receive_report(report: ReportIn, x_api_key: str = Header(default=""), db: Session = Depends(get_db)):
    api_key = settings.api_key.get_secret_value()
    if not api_key or not secrets.compare_digest(x_api_key, api_key):
        raise HTTPException(status_code=401, detail="Invalid API key")
    disk_count = report_service.receive_report(db, report)
    return {"received": True, "disk_count": disk_count}


@app.get("/api/servers")
def list_servers(db: Session = Depends(get_db)):
    return server_service.get_servers(db)


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)):
    servers = server_service.get_servers(db)
    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {"servers": servers, "counts": server_service.count_statuses(servers), "user": request.session.get("user")},
    )


@app.get("/partials/servers", response_class=HTMLResponse)
def servers_partial(request: Request, db: Session = Depends(get_db)):
    servers = server_service.get_servers(db)
    return templates.TemplateResponse(
        request,
        "partials/servers.html",
        {"servers": servers, "counts": server_service.count_statuses(servers)},
    )


@app.get("/servers/{hostname}", response_class=HTMLResponse)
def server_page(request: Request, hostname: str, db: Session = Depends(get_db)):
    history = server_service.get_history(db, hostname)
    if not history:
        raise HTTPException(status_code=404, detail="Server not found")
    return templates.TemplateResponse(
        request,
        "server.html",
        {"hostname": hostname, "history": history, "user": request.session.get("user")},
    )


@app.get("/partials/servers/{hostname}", response_class=HTMLResponse)
def history_partial(request: Request, hostname: str, db: Session = Depends(get_db)):
    history = server_service.get_history(db, hostname)
    if not history:
        raise HTTPException(status_code=404, detail="Server not found")
    return templates.TemplateResponse(request, "partials/history.html", {"history": history})


@app.get("/api/servers/{hostname}")
def server_history(hostname: str, db: Session = Depends(get_db)):
    history = server_service.get_history(db, hostname)
    if not history:
        raise HTTPException(status_code=404, detail="Server not found")
    return history
