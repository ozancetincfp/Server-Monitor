from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from core.database import get_db
from services import auth_service

router = APIRouter()
templates = Jinja2Templates(directory="templates")


@router.get("/login")
def login(request: Request):
    if request.session.get("user"):
        return RedirectResponse("/")
    auth_url = auth_service.start_login(request.session)
    return RedirectResponse(auth_url)


@router.get("/auth/callback")
def auth_callback(request: Request, db: Session = Depends(get_db)):
    try:
        user = auth_service.finish_login(db, request.session, dict(request.query_params))
    except auth_service.LoginError as error:
        return templates.TemplateResponse(
            request,
            "auth_message.html",
            {"title": "Sign-in failed", "message": str(error)},
            status_code=400,
        )
    request.session.clear()
    request.session["user"] = user
    return RedirectResponse("/")


@router.get("/logout")
def logout(request: Request):
    request.session.clear()
    return templates.TemplateResponse(
        request,
        "auth_message.html",
        {"title": "Signed out", "message": "You have been signed out of the NOC."},
    )
