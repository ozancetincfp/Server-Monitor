import re

import pytest
from conftest import API_KEY, disk
from fastapi import FastAPI, HTTPException, Request
from fastapi.testclient import TestClient
from starlette.middleware.sessions import SessionMiddleware

from core.security import PUBLIC_PATHS, require_api_key, require_user
from main import app
from routers import api, auth, pages, probe, system


def app_without_outer_lock() -> FastAPI:
    """The same routers as main.py, but WITHOUT the require_login middleware."""
    bare = FastAPI()
    for module in (system, auth, pages, api, probe):
        bare.include_router(module.router)
    bare.add_middleware(SessionMiddleware, secret_key="test-only")
    return bare


def test_every_endpoint_has_its_own_lock():
    """Even without the middleware, no endpoint answers a stranger. Fails if a new endpoint forgets its lock."""
    stranger = TestClient(app_without_outer_lock())
    checked = 0
    for path, operations in app.openapi()["paths"].items():
        if path in PUBLIC_PATHS:
            continue
        url = re.sub(r"\{[^}]+\}", "1", path)
        for method in operations:
            response = stranger.request(method, url, follow_redirects=False)
            assert response.status_code == 401, f"{method.upper()} {path} answered {response.status_code}"
            checked += 1
    assert checked >= 7


def test_inner_lock_rejects_a_request_without_user():
    request = Request({"type": "http", "session": {}})
    with pytest.raises(HTTPException) as error:
        require_user(request)
    assert error.value.status_code == 401


def test_inner_lock_returns_the_signed_in_user():
    user = {"name": "Test User", "email": "test.user@example.com"}
    request = Request({"type": "http", "session": {"user": user}})
    assert require_user(request) == user


def test_strange_api_key_is_rejected_without_crashing():
    with pytest.raises(HTTPException) as error:
        require_api_key("wrong-ä-key")
    assert error.value.status_code == 401


def test_correct_api_key_passes():
    assert require_api_key(API_KEY) is None


def test_stranger_learns_nothing_about_the_report_format(client):
    """Wrong key + bad data: the answer is 401, not a 422 that explains the expected fields."""
    response = client.post("/api/reports", json={"hostname": "h"}, headers={"X-API-Key": "wrong"})
    assert response.status_code == 401


def test_signed_in_user_still_needs_the_api_key_to_send_reports(signed_in_client):
    response = signed_in_client.post("/api/reports", json={"hostname": "h", "disks": [disk()]})
    assert response.status_code == 401
