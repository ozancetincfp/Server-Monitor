import os
import secrets
import sqlite3
from datetime import UTC, datetime, timedelta

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from config import SESSION_HOURS, SESSION_SECRET, SESSION_HTTPS_ONLY
from routers.auth import router as auth_router
from services.user_service import init_users_table

load_dotenv()

API_KEY = os.environ.get("API_KEY", "")
DB_PATH = os.environ.get("DB_PATH", "noc.db")
WARNING_PERCENT = int(os.environ.get("WARNING_PERCENT", "80"))
CRITICAL_PERCENT = int(os.environ.get("CRITICAL_PERCENT", "90"))
OFFLINE_HOURS = int(os.environ.get("OFFLINE_HOURS", "2"))

app = FastAPI()
templates = Jinja2Templates(directory="templates")
app.mount("/static", StaticFiles(directory="static"), name="static")
app.include_router(auth_router)

if not SESSION_SECRET:
    raise RuntimeError("SESSION_SECRET is missing in noc/.env")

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
    secret_key=SESSION_SECRET,
    max_age=SESSION_HOURS * 3600,
    same_site="lax",
    https_only=SESSION_HTTPS_ONLY,
)


class Disk(BaseModel):
    mount: str
    size_kb: int
    used_kb: int
    avail_kb: int
    use_percent: int


class Report(BaseModel):
    disks: list[Disk]
    hostname: str


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS disk_usage (id INTEGER PRIMARY KEY, hostname TEXT, received_at TEXT, mount TEXT, size_kb INTEGER, used_kb INTEGER, avail_kb INTEGER, use_percent INTEGER)"
    )
    conn.commit()
    conn.close()


def disk_status(use_percent: int):
    if use_percent >= CRITICAL_PERCENT:
        return "CRITICAL"
    elif use_percent >= WARNING_PERCENT:
        return "WARNING"
    else:
        return "OK"


def time_ago(moment):
    seconds = int((datetime.now(UTC) - moment).total_seconds())
    if seconds < 60:
        return "just now"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes} min ago"
    hours = minutes // 60
    if hours < 24:
        return f"{hours} h ago"
    days = hours // 24
    if days == 1:
        return "1 day ago"
    return f"{days} days ago"


init_db()
init_users_table()


def get_servers():
    conn = sqlite3.connect(DB_PATH)
    servers = conn.execute(
        "SELECT hostname, MAX(received_at) FROM disk_usage GROUP BY hostname"
    ).fetchall()

    result = []
    for hostname, last_seen in servers:
        rows = conn.execute(
                 "SELECT mount, use_percent FROM disk_usage WHERE hostname = ? AND received_at = ? ORDER BY use_percent DESC",
            (hostname, last_seen),
        ).fetchall()

        disks = []
        statuses = []
        for mount, use_percent in rows:
            status = disk_status(use_percent)
            statuses.append(status)
            disks.append({"mount": mount, "use_percent": use_percent, "status": status})

        seen_at = datetime.fromisoformat(last_seen)
        offline_limit = datetime.now(UTC) - timedelta(hours=OFFLINE_HOURS)

        if seen_at < offline_limit:
            server_status = "OFFLINE"
        elif "CRITICAL" in statuses:
            server_status = "CRITICAL"
        elif "WARNING" in statuses:
            server_status = "WARNING"
        else:
            server_status = "OK"

        result.append(
            {
                "hostname": hostname,
                "last_seen": last_seen,
                "status": server_status,
                "disks": disks,
                "last_seen_ago": time_ago(seen_at),
            }
        )

    conn.close()
    return result


def count_statuses(servers):
    counts = {"CRITICAL": 0, "WARNING": 0, "OK": 0, "OFFLINE": 0}
    for server in servers:
        counts[server["status"]] += 1
    return counts


def get_history(hostname):
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT received_at, mount, use_percent FROM disk_usage WHERE hostname = ? ORDER BY received_at DESC LIMIT 100",
        (hostname,),
    ).fetchall()
    conn.close()

    history = []
    for received_at, mount, use_percent in rows:
        history.append(
            {
                "received_at": received_at,
                "received_ago": time_ago(datetime.fromisoformat(received_at)),
                "mount": mount,
                "use_percent": use_percent,
                "status": disk_status(use_percent),
            }
        )
    return history


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/about")
def about():
    return {"project": "NOC", "version": 1}


@app.post("/api/reports")
def receive_report(report: Report, x_api_key: str = Header(default="")):
    if not API_KEY or not secrets.compare_digest(x_api_key, API_KEY):
        raise HTTPException(status_code=401, detail="Invalid API key")

    received_at = datetime.now(UTC).isoformat()
    conn = sqlite3.connect(DB_PATH)
    for disk in report.disks:
        conn.execute(
            "INSERT INTO disk_usage (hostname, received_at, mount, size_kb, used_kb, avail_kb, use_percent) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                report.hostname,
                received_at,
                disk.mount,
                disk.size_kb,
                disk.used_kb,
                disk.avail_kb,
                disk.use_percent,
            ),
        )
    conn.commit()
    conn.close()

    return {"received": True, "disk_count": len(report.disks)}


@app.get("/api/servers")
def list_servers():
    return get_servers()


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    servers = get_servers()
    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {"servers": servers, "counts": count_statuses(servers), "user": request.session.get("user")},
    )

@app.get("/partials/servers", response_class=HTMLResponse)
def servers_partial(request: Request):
    servers = get_servers()
    return templates.TemplateResponse(
        request,
        "partials/servers.html",
        {"servers": servers, "counts": count_statuses(servers)},
    )

@app.get("/servers/{hostname}", response_class=HTMLResponse)
def server_page(request: Request, hostname: str):
    history = get_history(hostname)
    if not history:
        raise HTTPException(status_code=404, detail="Server not found")
    return templates.TemplateResponse(
        request,
        "server.html",
        {"hostname": hostname, "history": history, "user": request.session.get("user")},
    )

@app.get("/partials/servers/{hostname}", response_class=HTMLResponse)
def history_partial(request: Request, hostname: str):
    history = get_history(hostname)
    if not history:
        raise HTTPException(status_code=404, detail="Server not found")
    return templates.TemplateResponse(
        request,
        "partials/history.html",
        {"history": history},
    )

@app.get("/api/servers/{hostname}")
def server_history(hostname: str):
    history = get_history(hostname)
    if not history:
        raise HTTPException(status_code=404, detail="Server not found")
    return history
