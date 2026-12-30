from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from core.config import settings
from core.database import check_database_ready
from core.security import require_login
from routers import api, auth, pages, probe, system

if not settings.session_secret.get_secret_value():
    raise RuntimeError("SESSION_SECRET is missing in noc/.env")

check_database_ready()

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")

app.include_router(system.router)
app.include_router(auth.router)
app.include_router(pages.router)
app.include_router(api.router)
app.include_router(probe.router)

# Order matters: the middleware added LAST runs FIRST.
# SessionMiddleware is added after require_login, so it runs first and reads the cookie for it.
app.middleware("http")(require_login)
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.session_secret.get_secret_value(),
    max_age=settings.session_hours * 3600,
    same_site="lax",
    https_only=settings.session_https_only,
)
