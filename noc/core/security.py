import secrets

from fastapi import Header, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse

from core.config import settings

PUBLIC_PATHS = {"/health", "/login", "/auth/callback", "/logout"}


async def require_login(request: Request, call_next):
    """Outer lock (middleware): runs before every request. Anything not public needs a signed-in user."""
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


def require_user(request: Request) -> dict:
    """Inner lock (dependency) for routers: the signed-in user, or 401."""
    user = request.session.get("user")
    if not user:
        raise HTTPException(status_code=401, detail="Not signed in")
    return user


def require_api_key(x_api_key: str = Header(default="")) -> None:
    """Lock for probe endpoints: the shared API key from the probe's settings."""
    api_key = settings.api_key.get_secret_value()
    if not api_key or not secrets.compare_digest(x_api_key.encode(), api_key.encode()):
        raise HTTPException(status_code=401, detail="Invalid API key")
