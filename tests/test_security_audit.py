"""Security audit regression tests: tenant isolation, alert auth, SSRF, OAuth state, scheduler, and SSE."""
import uuid
import pytest
from fastapi import HTTPException

from backend.app.api.auth_routes import RegisterRequest, register
from backend.app.api.routes import ingest_alert, list_incidents, get_dashboard_overview
from backend.app.api.project_routes import (
    CreateProjectRequest,
    GithubOAuthCallbackRequest,
    create_project,
    create_project_token,
    get_github_oauth_url,
    github_oauth_callback,
    issue_stream_token,
)
from backend.app.auth import decode_access_token
from backend.app.models import AlertPayload
from backend.app.services.monitoring_service import SSRFProtectionError, validate_target_url
from backend.app.services.scheduler import MonitoringScheduler


def test_cross_org_incident_and_overview_isolation():
    tag = uuid.uuid4().hex[:6]
    org_a = register(RegisterRequest(email=f"a_{tag}@ex.com", name="A", password="password123", organization_name="OrgA"))["user"]
    org_b = register(RegisterRequest(email=f"b_{tag}@ex.com", name="B", password="password123", organization_name="OrgB"))["user"]

    proj_a = create_project(CreateProjectRequest(name="SvcA", connection_type="sdk"), user=org_a)
    tok_a = create_project_token(proj_a["id"], label="tok-a", user=org_a)["token"]

    ingest_alert(
        AlertPayload(service="SvcA", metric="latency", observed_value=999, baseline_value=100),
        x_project_token=tok_a,
    )

    # Org A sees the incident
    assert len(list_incidents(user=org_a)) >= 1
    assert get_dashboard_overview(user=org_a)["total_incidents"] >= 1

    # Org B sees 0 incidents for Org A
    assert len(list_incidents(user=org_b)) == 0
    assert get_dashboard_overview(user=org_b)["total_incidents"] == 0


def test_unauthorized_alert_ingestion_blocked():
    with pytest.raises(HTTPException) as exc:
        ingest_alert(AlertPayload(service="x", metric="m", observed_value=1, baseline_value=0))
    assert exc.value.status_code == 401

    with pytest.raises(HTTPException) as exc2:
        ingest_alert(AlertPayload(service="x", metric="m", observed_value=1, baseline_value=0), x_project_token="invalid_tok")
    assert exc2.value.status_code == 401


def test_ssrf_ipv4_ipv6_metadata_blocked():
    for bad_url in [
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.1/admin",
        "http://192.168.1.1/status",
        "http://[::1]:8000/health",
        "http://127.0.0.1:8000/health",
        "file:///etc/passwd",
    ]:
        with pytest.raises(SSRFProtectionError):
            validate_target_url(bad_url, allow_local_demo=False)


def test_github_oauth_state_single_use():
    tag = uuid.uuid4().hex[:6]
    user = register(RegisterRequest(email=f"gh_{tag}@ex.com", name="GH", password="password123"))["user"]
    oauth_info = get_github_oauth_url(user=user)
    state = oauth_info["state"]

    # Invalid state is rejected
    with pytest.raises(HTTPException) as exc:
        github_oauth_callback(GithubOAuthCallbackRequest(code="abc", state="wrong-state"), user=user)
    assert exc.value.status_code == 400

    # Valid state is consumed (even if server OAuth client_id isn't configured, state is single-use)
    with pytest.raises(HTTPException):
        github_oauth_callback(GithubOAuthCallbackRequest(code="abc", state=state), user=user)
    with pytest.raises(HTTPException) as exc2:
        github_oauth_callback(GithubOAuthCallbackRequest(code="abc", state=state), user=user)
    assert exc2.value.detail == "Invalid or expired OAuth state"


def test_sse_stream_token_scoping():
    tag = uuid.uuid4().hex[:6]
    user = register(RegisterRequest(email=f"sse_{tag}@ex.com", name="SSE", password="password123"))["user"]
    tok = issue_stream_token(user=user)["stream_token"]
    payload = decode_access_token(tok)
    assert payload["scope"] == "sse"
    assert payload["org_id"] == user["org_id"]


def test_scheduler_runs_cleanly():
    sched = MonitoringScheduler(poll_interval_sec=60.0)
    count = sched.run_due_checks_once()
    assert isinstance(count, int)
