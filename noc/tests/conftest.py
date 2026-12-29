import os
import tempfile
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

# 1. Test settings. They are set BEFORE the app is imported, and load_dotenv()
#    never overwrites a variable that already exists, so the real noc/.env
#    (real database, real Slack, real Microsoft values) is never used by tests.
TEST_DIR = tempfile.mkdtemp(prefix="noc-tests-")
TEST_DB_NEW = os.path.join(TEST_DIR, "test_new.db")

os.environ["API_KEY"] = "test-api-key"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_NEW}"
os.environ["SLACK_WEBHOOK_URL"] = ""
os.environ["MS_TENANT_ID"] = "test-tenant"
os.environ["MS_CLIENT_ID"] = "test-client"
os.environ["MS_CLIENT_SECRET"] = "test-secret"
os.environ["MS_REDIRECT_URI"] = "http://testserver/auth/callback"
os.environ["SESSION_SECRET"] = "test-session-secret"
os.environ["SESSION_HTTPS_ONLY"] = "false"

# 2. Run from the noc folder, so templates/ and static/ are found.
os.chdir(Path(__file__).resolve().parent.parent)

# 3. Build the test database with the real migrations, before the app starts.
_migrations = Config("alembic.ini")
_migrations.set_main_option("sqlalchemy.url", os.environ["DATABASE_URL"])
command.upgrade(_migrations, "head")

from fastapi.testclient import TestClient  # noqa: E402

from main import app  # noqa: E402
from services import auth_service  # noqa: E402

API_KEY = "test-api-key"


class FakeMsalApp:
    """Pretends to be Microsoft, so tests never contact the internet."""

    STATE = "test-state"

    def __init__(self, *args, **kwargs):
        pass

    def initiate_auth_code_flow(self, scopes, redirect_uri=None, **kwargs):
        return {
            "state": self.STATE,
            "auth_uri": f"https://login.example.com/authorize?state={self.STATE}",
            "redirect_uri": redirect_uri,
        }

    def acquire_token_by_auth_code_flow(self, flow, auth_response, **kwargs):
        if auth_response.get("state") != flow.get("state"):
            raise ValueError("state mismatch")
        return {"id_token_claims": {"name": "Test User", "preferred_username": "test.user@example.com"}}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(auth_service.msal, "ConfidentialClientApplication", FakeMsalApp)
    auth_service.get_msal_app.cache_clear()
    with TestClient(app) as test_client:
        yield test_client
    auth_service.get_msal_app.cache_clear()


@pytest.fixture
def signed_in_client(client):
    client.get("/login", follow_redirects=False)
    response = client.get(f"/auth/callback?state={FakeMsalApp.STATE}&code=fake", follow_redirects=False)
    assert response.status_code in (302, 303, 307)
    return client


def send_report(client, hostname, disks, api_key=API_KEY):
    return client.post("/api/reports", json={"hostname": hostname, "disks": disks}, headers={"X-API-Key": api_key})


def disk(mount="/", use_percent=50):
    return {"mount": mount, "size_kb": 1000, "used_kb": use_percent * 10, "avail_kb": 1000 - use_percent * 10, "use_percent": use_percent}

@pytest.fixture
def db(tmp_path):
    """An empty database built by the real migrations, deleted after the test."""
    url = f"sqlite:///{tmp_path / 'repo.db'}"
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    engine = create_engine(url)
    with Session(engine) as session:
        yield session
    engine.dispose()
