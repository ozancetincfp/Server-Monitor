from fastapi import APIRouter, Depends

from core.security import require_user

router = APIRouter()


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/about", dependencies=[Depends(require_user)])
def about():
    return {"project": "NOC", "version": 1}
