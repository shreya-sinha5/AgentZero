"""Tests for SaaS multi-tenant auth, organizations, projects, SSRF protection, and telemetry."""
import uuid
import pytest
from fastapi import HTTPException

from backend.app.api.auth_routes import RegisterRequest, LoginRequest, register, login, me
from backend.app.api.project_routes import (
    CreateProjectRequest,
    ConnectUrlRequest,
    TelemetryIngestRequest,
    create_project,
    list_projects,
    get_project,
    create_project_token,
    ingest_sdk_telemetry,
    get_project_metrics,
)
from backend.app.services.monitoring_service import SSRFProtectionError, validate_target_url


def test_user_registration_and_login():
    email = f"alice-{uuid.uuid4().hex[:6]}@agentzero.dev"
    reg = register(RegisterRequest(
        email=email,
        name="Alice",
        password="securepassword123",
        organization_name="Alice SRE Org",
    ))
    assert "access_token" in reg
    assert reg["user"]["role"] == "Owner"
    assert reg["user"]["org_name"] == "Alice SRE Org"

    # Login with valid credentials
    logged = login(LoginRequest(email=email, password="securepassword123"))
    assert logged["user"]["email"] == email

    # Login with invalid password
    with pytest.raises(HTTPException) as exc:
        login(LoginRequest(email=email, password="wrongpassword"))
    assert exc.value.status_code == 401


def test_organization_tenant_isolation():
    tag = uuid.uuid4().hex[:6]
    org_a = register(RegisterRequest(
        email=f"owner_a_{tag}@example.com",
        name="Owner A",
        password="password123",
        organization_name="Org Alpha",
    ))["user"]
    org_b = register(RegisterRequest(
        email=f"owner_b_{tag}@example.com",
        name="Owner B",
        password="password123",
        organization_name="Org Beta",
    ))["user"]

    # Org A creates a project (no URL so no network call)
    proj = create_project(
        CreateProjectRequest(name="Alpha API", environment="production", connection_type="sdk"),
        user=org_a,
    )
    assert proj["name"] == "Alpha API"

    # Org A sees it
    assert any(p["id"] == proj["id"] for p in list_projects(user=org_a))

    # Org B cannot see or access Org A's project
    assert all(p["id"] != proj["id"] for p in list_projects(user=org_b))
    with pytest.raises(HTTPException) as exc:
        get_project(proj["id"], user=org_b)
    assert exc.value.status_code == 404


def test_ssrf_protection():
    with pytest.raises(SSRFProtectionError):
        validate_target_url("http://169.254.169.254/latest/meta-data/")

    with pytest.raises(SSRFProtectionError):
        validate_target_url("http://localhost:8001/health")

    with pytest.raises(SSRFProtectionError):
        validate_target_url("http://127.0.0.1:8000/health")

    with pytest.raises(SSRFProtectionError):
        validate_target_url("file:///etc/passwd")

    assert validate_target_url("https://example.com") == "https://example.com"


def test_encrypted_github_credentials():
    from backend.app.auth import encrypt_secret, decrypt_secret
    raw = "ghp_superSecretToken12345"
    enc = encrypt_secret(raw)
    assert enc != raw
    assert decrypt_secret(enc) == raw


def test_sdk_token_and_telemetry_ingestion():
    user = register(RegisterRequest(
        email=f"sdk_user_{uuid.uuid4().hex[:6]}@example.com",
        name="SDK User",
        password="password123",
        organization_name="SDK Org",
    ))["user"]

    proj = create_project(
        CreateProjectRequest(name="Checkout Service", environment="staging", connection_type="sdk"),
        user=user,
    )
    tok = create_project_token(proj["id"], label="prod-key", user=user)
    assert tok["token"].startswith("azp_")

    res = ingest_sdk_telemetry(
        TelemetryIngestRequest(metric_name="http_latency_ms", metric_value=142.5, status_code=200, response_time_ms=142.5),
        x_project_token=tok["token"],
    )
    assert res["status"] == "ingested"

    metrics = get_project_metrics(proj["id"], limit=10, user=user)
    assert metrics["summary"]["total_checks"] >= 1
    assert metrics["summary"]["uptime_percentage"] == 100.0
