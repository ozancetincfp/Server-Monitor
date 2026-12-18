from conftest import API_KEY, FakeMsalApp, disk, send_report


# --- Public things -----------------------------------------------------------

def test_health_is_public(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


# --- Everything else is locked without login --------------------------------

def test_dashboard_redirects_to_login_when_signed_out(client):
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == "/login"


def test_server_page_redirects_to_login_when_signed_out(client):
    response = client.get("/servers/anything", follow_redirects=False)
    assert response.status_code == 307


def test_api_and_partials_return_401_when_signed_out(client):
    for path in ["/api/servers", "/api/servers/anything", "/partials/servers", "/partials/servers/anything"]:
        assert client.get(path).status_code == 401, path


def test_docs_are_locked_when_signed_out(client):
    assert client.get("/docs", follow_redirects=False).status_code == 307


def test_forged_cookie_is_rejected(client):
    client.cookies.set("session", "eyJ1c2VyIjogeyJuYW1lIjogImhhY2tlciJ9fQ==.fake.signature")
    assert client.get("/", follow_redirects=False).status_code == 307


# --- Probe reports (API key, not login) --------------------------------------

def test_report_without_api_key_is_rejected(client):
    response = client.post("/api/reports", json={"hostname": "h", "disks": [disk()]})
    assert response.status_code == 401


def test_report_with_wrong_api_key_is_rejected(client):
    assert send_report(client, "h", [disk()], api_key="wrong").status_code == 401


def test_report_with_bad_data_is_rejected(client):
    response = client.post("/api/reports", json={"hostname": "h"}, headers={"X-API-Key": API_KEY})
    assert response.status_code == 422


def test_report_with_api_key_is_accepted(client):
    assert send_report(client, "report-ok-host", [disk()]).status_code == 200


# --- Login and logout ---------------------------------------------------------

def test_login_redirects_to_microsoft(client):
    response = client.get("/login", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"].startswith("https://login.example.com/")


def test_callback_without_login_in_progress_fails(client):
    response = client.get(f"/auth/callback?state={FakeMsalApp.STATE}&code=x", follow_redirects=False)
    assert response.status_code == 400


def test_callback_with_wrong_state_fails_safely(client):
    client.get("/login", follow_redirects=False)
    response = client.get("/auth/callback?state=<script>bad</script>&code=x", follow_redirects=False)
    assert response.status_code == 400
    assert "<script>" not in response.text


def test_signed_in_user_sees_dashboard_with_name(signed_in_client):
    response = signed_in_client.get("/")
    assert response.status_code == 200
    assert "Test User" in response.text
    assert "Sign out" in response.text


def test_logout_locks_the_dashboard_again(signed_in_client):
    signed_in_client.get("/logout")
    assert signed_in_client.get("/", follow_redirects=False).status_code == 307


# --- What a signed-in user sees ------------------------------------------------

def test_reported_server_appears_on_dashboard(signed_in_client):
    send_report(signed_in_client, "dashboard-host", [disk("/", 40)])
    assert "dashboard-host" in signed_in_client.get("/").text
    assert "dashboard-host" in signed_in_client.get("/partials/servers").text


def test_status_levels(signed_in_client):
    send_report(signed_in_client, "status-ok", [disk("/", 50)])
    send_report(signed_in_client, "status-warning", [disk("/", 85)])
    send_report(signed_in_client, "status-critical", [disk("/", 95)])
    servers = {s["hostname"]: s for s in signed_in_client.get("/api/servers").json()}
    assert servers["status-ok"]["status"] == "OK"
    assert servers["status-warning"]["status"] == "WARNING"
    assert servers["status-critical"]["status"] == "CRITICAL"


def test_server_status_is_its_worst_disk(signed_in_client):
    send_report(signed_in_client, "worst-disk-host", [disk("/", 30), disk("/data", 92)])
    servers = {s["hostname"]: s for s in signed_in_client.get("/api/servers").json()}
    assert servers["worst-disk-host"]["status"] == "CRITICAL"


def test_server_page_and_history(signed_in_client):
    send_report(signed_in_client, "history-host", [disk("/", 60), disk("/boot/efi", 6)])
    page = signed_in_client.get("/servers/history-host")
    assert page.status_code == 200
    assert "history-host" in page.text
    assert "/boot/efi" in signed_in_client.get("/partials/servers/history-host").text
    assert signed_in_client.get("/api/servers/history-host").status_code == 200
    