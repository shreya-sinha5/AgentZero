"""Project, Connection, Monitoring, GitHub Integration, and Notification API routes."""
import asyncio
import hashlib
import json
import os
import secrets
import time
import uuid
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from ..auth import decrypt_secret, encrypt_secret, get_current_user, require_role
from ..database import db
from ..models import AlertPayload, IncidentSeverity
from ..services.incident_service import incident_service
from ..services.monitoring_service import SSRFProtectionError, run_url_health_check, validate_target_url

router = APIRouter(tags=["Projects & Monitoring"])


class CreateProjectRequest(BaseModel):
    name: str
    environment: str = "production"
    connection_type: str = "url"
    target_url: Optional[str] = None
    github_repo: Optional[str] = None
    github_branch: str = "main"
    monitoring_frequency_sec: int = 60
    automation_level: int = 3


class UpdateProjectRequest(BaseModel):
    name: Optional[str] = None
    environment: Optional[str] = None
    monitoring_frequency_sec: Optional[int] = None
    automation_level: Optional[int] = None
    monitoring_active: Optional[bool] = None


class ConnectUrlRequest(BaseModel):
    target_url: str
    environment: str = "production"
    monitoring_frequency_sec: int = 60


class ConnectGithubRequest(BaseModel):
    github_repo: str
    github_branch: str = "main"
    github_token: Optional[str] = None


class TelemetryIngestRequest(BaseModel):
    metric_name: str
    metric_value: float
    status_code: Optional[int] = 200
    response_time_ms: Optional[float] = 0.0
    error_message: Optional[str] = None


def _get_org_project(project_id: str, org_id: str) -> Dict[str, Any]:
    with db.connection() as conn:
        row = conn.execute(
            """
            SELECT id, org_id, name, environment, connection_type, target_url,
                   github_repo, github_branch, monitoring_frequency_sec,
                   automation_level, monitoring_active, health_status,
                   last_checked_at, created_at
            FROM projects
            WHERE id = ? AND org_id = ?
            """,
            (project_id, org_id),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
        return dict(row)


@router.post("/projects")
def create_project(body: CreateProjectRequest, user: dict = Depends(require_role("Owner", "Administrator", "Developer"))):
    project_id = f"prj_{uuid.uuid4().hex[:12]}"
    now = time.time()
    clean_url = None
    if body.target_url:
        try:
            clean_url = validate_target_url(body.target_url)
        except SSRFProtectionError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    with db.connection() as conn:
        conn.execute(
            """
            INSERT INTO projects
            (id, org_id, name, environment, connection_type, target_url, github_repo, github_branch,
             monitoring_frequency_sec, automation_level, monitoring_active, health_status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 'unknown', ?)
            """,
            (
                project_id,
                user["org_id"],
                body.name.strip(),
                body.environment,
                body.connection_type,
                clean_url,
                body.github_repo,
                body.github_branch,
                body.monitoring_frequency_sec,
                body.automation_level,
                now,
            ),
        )

    db.record_audit(actor=user["email"], action="project.create", target=project_id, org_id=user["org_id"])
    project = _get_org_project(project_id, user["org_id"])

    if clean_url:
        run_url_health_check(project_id, user["org_id"], project["name"], clean_url)
        project = _get_org_project(project_id, user["org_id"])

    return project


@router.get("/projects")
def list_projects(user: dict = Depends(get_current_user)):
    with db.connection() as conn:
        rows = conn.execute(
            """
            SELECT id, org_id, name, environment, connection_type, target_url,
                   github_repo, github_branch, monitoring_frequency_sec,
                   automation_level, monitoring_active, health_status,
                   last_checked_at, created_at
            FROM projects
            WHERE org_id = ?
            ORDER BY created_at DESC
            """,
            (user["org_id"],),
        ).fetchall()
        return [dict(r) for r in rows]


@router.get("/projects/{project_id}")
def get_project(project_id: str, user: dict = Depends(get_current_user)):
    return _get_org_project(project_id, user["org_id"])


@router.patch("/projects/{project_id}")
def update_project(
    project_id: str,
    body: UpdateProjectRequest,
    user: dict = Depends(require_role("Owner", "Administrator", "Developer")),
):
    project = _get_org_project(project_id, user["org_id"])
    updates = body.model_dump(exclude_unset=True)
    if not updates:
        return project

    fields = []
    values = []
    for k, v in updates.items():
        fields.append(f"{k} = ?")
        values.append(1 if isinstance(v, bool) and v else (0 if isinstance(v, bool) else v))
    values.extend([project_id, user["org_id"]])

    with db.connection() as conn:
        conn.execute(f"UPDATE projects SET {', '.join(fields)} WHERE id = ? AND org_id = ?", tuple(values))

    db.record_audit(actor=user["email"], action="project.update", target=project_id, org_id=user["org_id"], details=updates)
    return _get_org_project(project_id, user["org_id"])


@router.delete("/projects/{project_id}")
def delete_project(project_id: str, user: dict = Depends(require_role("Owner", "Administrator"))):
    _get_org_project(project_id, user["org_id"])
    with db.connection() as conn:
        conn.execute("DELETE FROM projects WHERE id = ? AND org_id = ?", (project_id, user["org_id"]))
    db.record_audit(actor=user["email"], action="project.delete", target=project_id, org_id=user["org_id"])
    return {"status": "deleted", "project_id": project_id}


@router.post("/projects/{project_id}/connect-url")
def connect_url(
    project_id: str,
    body: ConnectUrlRequest,
    user: dict = Depends(require_role("Owner", "Administrator", "Developer")),
):
    project = _get_org_project(project_id, user["org_id"])
    try:
        clean_url = validate_target_url(body.target_url)
    except SSRFProtectionError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    with db.connection() as conn:
        conn.execute(
            """
            UPDATE projects
            SET connection_type = 'url', target_url = ?, environment = ?, monitoring_frequency_sec = ?, monitoring_active = 1
            WHERE id = ? AND org_id = ?
            """,
            (clean_url, body.environment, body.monitoring_frequency_sec, project_id, user["org_id"]),
        )

    health = run_url_health_check(project_id, user["org_id"], project["name"], clean_url)
    db.record_audit(actor=user["email"], action="project.connect_url", target=project_id, org_id=user["org_id"])
    return {"project": _get_org_project(project_id, user["org_id"]), "initial_health_check": health}


@router.post("/projects/{project_id}/connect-github")
def connect_github(
    project_id: str,
    body: ConnectGithubRequest,
    user: dict = Depends(require_role("Owner", "Administrator", "Developer")),
):
    _get_org_project(project_id, user["org_id"])
    token_enc = encrypt_secret(body.github_token) if body.github_token else None
    with db.connection() as conn:
        conn.execute(
            """
            UPDATE projects
            SET github_repo = ?, github_branch = ?, github_token_enc = ?
            WHERE id = ? AND org_id = ?
            """,
            (body.github_repo, body.github_branch, token_enc, project_id, user["org_id"]),
        )
    db.record_agent_event(
        agent_name="connection_layer",
        event_type="github_connected",
        message=f"Connected GitHub repository {body.github_repo} (branch: {body.github_branch})",
        project_id=project_id,
    )
    db.record_audit(actor=user["email"], action="project.connect_github", target=project_id, org_id=user["org_id"])
    return _get_org_project(project_id, user["org_id"])


_oauth_states: Dict[str, Dict[str, Any]] = {}


class GithubOAuthCallbackRequest(BaseModel):
    code: str
    state: str
    project_id: Optional[str] = None


@router.get("/integrations/github/oauth/url")
def get_github_oauth_url(user: dict = Depends(get_current_user)):
    client_id = os.environ.get("GITHUB_CLIENT_ID", "")
    redirect_uri = os.environ.get("GITHUB_REDIRECT_URI", "http://localhost:5173/onboarding")
    state = secrets.token_urlsafe(24)
    _oauth_states[state] = {"user_id": user["id"], "org_id": user["org_id"], "expires_at": time.time() + 600}
    return {
        "configured": bool(client_id),
        "oauth_url": f"https://github.com/login/oauth/authorize?client_id={client_id}&redirect_uri={redirect_uri}&scope=repo&state={state}" if client_id else None,
        "state": state,
    }


@router.post("/integrations/github/oauth/callback")
def github_oauth_callback(body: GithubOAuthCallbackRequest, user: dict = Depends(get_current_user)):
    entry = _oauth_states.pop(body.state, None)
    if not entry or entry["expires_at"] < time.time() or entry["user_id"] != user["id"]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired OAuth state")

    client_id = os.environ.get("GITHUB_CLIENT_ID", "")
    client_secret = os.environ.get("GITHUB_CLIENT_SECRET", "")
    if not client_id or not client_secret:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="GitHub OAuth credentials not configured on server")

    with httpx.Client(timeout=8.0) as client:
        resp = client.post(
            "https://github.com/login/oauth/access_token",
            headers={"Accept": "application/json"},
            data={"client_id": client_id, "client_secret": client_secret, "code": body.code},
        )
        token_data = resp.json()
        access_token = token_data.get("access_token")
        if not access_token:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Failed to exchange GitHub OAuth code")

    enc_token = encrypt_secret(access_token)
    if body.project_id:
        _get_org_project(body.project_id, user["org_id"])
        with db.connection() as conn:
            conn.execute(
                "UPDATE projects SET github_token_enc = ? WHERE id = ? AND org_id = ?",
                (enc_token, body.project_id, user["org_id"]),
            )
    db.record_audit(actor=user["email"], action="github.oauth_connected", target=body.project_id or user["org_id"], org_id=user["org_id"])
    return {"status": "connected", "project_id": body.project_id}


@router.get("/integrations/github/repositories")
def list_github_repositories(
    github_token: Optional[str] = Header(None, alias="X-GitHub-Token"),
    project_id: Optional[str] = Query(None),
    username: Optional[str] = Query(None),
    user: dict = Depends(get_current_user),
):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "AgentZero-SRE"}
    url = "https://api.github.com/user/repos?per_page=30&sort=updated"
    effective_token = github_token
    if not effective_token and project_id:
        with db.connection() as conn:
            row = conn.execute(
                "SELECT github_token_enc FROM projects WHERE id = ? AND org_id = ?",
                (project_id, user["org_id"]),
            ).fetchone()
            if row and row["github_token_enc"]:
                effective_token = decrypt_secret(row["github_token_enc"])

    if effective_token:
        headers["Authorization"] = f"Bearer {effective_token}"
    elif username:
        url = f"https://api.github.com/users/{username}/repos?per_page=30&sort=updated"
    else:
        return {"repositories": [], "note": "Provide X-GitHub-Token, project_id with OAuth token, or username"}

    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.get(url, headers=headers)
            if resp.status_code != 200:
                raise HTTPException(status_code=resp.status_code, detail="GitHub API request failed")
            repos = resp.json()
            return {
                "repositories": [
                    {
                        "id": r["id"],
                        "full_name": r["full_name"],
                        "name": r["name"],
                        "private": r["private"],
                        "default_branch": r.get("default_branch", "main"),
                        "html_url": r["html_url"],
                    }
                    for r in repos
                ]
            }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"GitHub API error: {exc}")


@router.get("/projects/{project_id}/health")
def get_project_health(project_id: str, user: dict = Depends(get_current_user)):
    project = _get_org_project(project_id, user["org_id"])
    if project["target_url"]:
        return run_url_health_check(project_id, user["org_id"], project["name"], project["target_url"])
    return {"project_id": project_id, "health_status": project["health_status"], "last_checked_at": project["last_checked_at"]}


@router.post("/projects/{project_id}/health-check")
def trigger_project_health_check(project_id: str, user: dict = Depends(get_current_user)):
    project = _get_org_project(project_id, user["org_id"])
    if not project["target_url"]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Project has no target_url configured")
    return run_url_health_check(project_id, user["org_id"], project["name"], project["target_url"])


@router.get("/projects/{project_id}/metrics")
def get_project_metrics(project_id: str, limit: int = Query(50, ge=1, le=500), user: dict = Depends(get_current_user)):
    _get_org_project(project_id, user["org_id"])
    with db.connection() as conn:
        rows = conn.execute(
            """
            SELECT timestamp, status_code, response_time_ms, is_up, ssl_days_remaining, error_message, metric_name, metric_value
            FROM telemetry_records
            WHERE project_id = ?
            ORDER BY timestamp DESC
            LIMIT ?
            """,
            (project_id, limit),
        ).fetchall()
    samples = [dict(r) for r in reversed(rows)]
    total = len(samples)
    up_count = sum(1 for s in samples if s["is_up"])
    latencies = sorted([s["response_time_ms"] for s in samples if s["response_time_ms"] is not None])
    avg_latency = round(sum(latencies) / len(latencies), 2) if latencies else 0.0
    p95_latency = round(latencies[int(0.95 * (len(latencies) - 1))], 2) if latencies else 0.0
    error_rate = round(((total - up_count) / total) * 100.0, 2) if total else 0.0
    uptime_pct = round((up_count / total) * 100.0, 2) if total else 100.0

    return {
        "project_id": project_id,
        "summary": {
            "total_checks": total,
            "uptime_percentage": uptime_pct,
            "avg_response_time_ms": avg_latency,
            "p95_response_time_ms": p95_latency,
            "error_rate_percentage": error_rate,
        },
        "series": samples,
    }


@router.get("/projects/{project_id}/monitoring")
def get_project_monitoring(project_id: str, user: dict = Depends(get_current_user)):
    project = _get_org_project(project_id, user["org_id"])
    return {
        "project_id": project_id,
        "connection_type": project["connection_type"],
        "target_url": project["target_url"],
        "monitoring_frequency_sec": project["monitoring_frequency_sec"],
        "automation_level": project["automation_level"],
        "monitoring_active": bool(project["monitoring_active"]),
    }


@router.post("/projects/{project_id}/tokens")
def create_project_token(
    project_id: str,
    label: str = Query("default-sdk-token"),
    user: dict = Depends(require_role("Owner", "Administrator", "Developer")),
):
    _get_org_project(project_id, user["org_id"])
    raw_token = f"azp_{secrets.token_urlsafe(24)}"
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
    token_id = f"tok_{uuid.uuid4().hex[:12]}"
    with db.connection() as conn:
        conn.execute(
            "INSERT INTO project_tokens (id, project_id, token_hash, label, created_at) VALUES (?, ?, ?, ?, ?)",
            (token_id, project_id, token_hash, label, time.time()),
        )
    db.record_audit(actor=user["email"], action="project.token_create", target=project_id, org_id=user["org_id"])
    return {"token_id": token_id, "token": raw_token, "label": label}


@router.post("/telemetry/ingest")
def ingest_sdk_telemetry(
    body: TelemetryIngestRequest,
    x_project_token: str = Header(..., alias="X-Project-Token"),
):
    token_hash = hashlib.sha256(x_project_token.encode()).hexdigest()
    with db.connection() as conn:
        row = conn.execute(
            """
            SELECT pt.project_id, p.org_id, p.name
            FROM project_tokens pt
            JOIN projects p ON pt.project_id = p.id
            WHERE pt.token_hash = ?
            """,
            (token_hash,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid project token")

        now = time.time()
        is_up = 1 if (body.status_code or 200) < 500 else 0
        conn.execute(
            """
            INSERT INTO telemetry_records
            (id, project_id, timestamp, status_code, response_time_ms, is_up, error_message, metric_name, metric_value)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f"tel_{uuid.uuid4().hex[:12]}",
                row["project_id"],
                now,
                body.status_code,
                body.response_time_ms,
                is_up,
                body.error_message,
                body.metric_name,
                body.metric_value,
            ),
        )

    if not is_up or (body.response_time_ms or 0) > 1500:
        alert = AlertPayload(
            service=row["name"],
            metric=body.metric_name,
            observed_value=body.metric_value,
            baseline_value=200.0,
            severity=IncidentSeverity.CRITICAL if not is_up else IncidentSeverity.HIGH,
            description=body.error_message or f"SDK anomaly on {body.metric_name}",
        )
        incident_service.process_alert(alert, project_id=row["project_id"], org_id=row["org_id"])

    return {"status": "ingested", "project_id": row["project_id"]}


@router.get("/projects/{project_id}/incidents")
def list_project_incidents(project_id: str, user: dict = Depends(get_current_user)):
    _get_org_project(project_id, user["org_id"])
    with db.connection() as conn:
        rows = conn.execute(
            "SELECT payload_json FROM incidents WHERE project_id = ? ORDER BY created_at DESC",
            (project_id,),
        ).fetchall()
    return [json.loads(r["payload_json"]) for r in rows]


@router.get("/projects/{project_id}/agents")
def list_project_agent_events(project_id: str, limit: int = Query(40, ge=1, le=200), user: dict = Depends(get_current_user)):
    _get_org_project(project_id, user["org_id"])
    with db.connection() as conn:
        rows = conn.execute(
            """
            SELECT id, incident_id, project_id, agent_name, event_type, message, metadata_json, timestamp
            FROM agent_events
            WHERE project_id = ?
            ORDER BY timestamp DESC
            LIMIT ?
            """,
            (project_id, limit),
        ).fetchall()
    return [
        {**dict(r), "metadata": json.loads(r["metadata_json"] or "{}")}
        for r in rows
    ]


@router.get("/incidents/{incident_id}/timeline")
def get_incident_timeline(incident_id: str, user: dict = Depends(get_current_user)):
    with db.connection() as conn:
        inc_row = conn.execute("SELECT org_id FROM incidents WHERE incident_id = ?", (incident_id,)).fetchone()
        if inc_row and inc_row["org_id"] and inc_row["org_id"] != user["org_id"]:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
        rows = conn.execute(
            """
            SELECT id, incident_id, project_id, agent_name, event_type, message, metadata_json, timestamp
            FROM agent_events
            WHERE incident_id = ?
            ORDER BY timestamp ASC
            """,
            (incident_id,),
        ).fetchall()
    return [
        {**dict(r), "metadata": json.loads(r["metadata_json"] or "{}")}
        for r in rows
    ]


@router.get("/incidents/{incident_id}/repairs")
def get_incident_repairs(incident_id: str, user: dict = Depends(get_current_user)):
    with db.connection() as conn:
        inc_row = conn.execute("SELECT org_id FROM incidents WHERE incident_id = ?", (incident_id,)).fetchone()
        if inc_row and inc_row["org_id"] and inc_row["org_id"] != user["org_id"]:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    inc = incident_service.get_incident(incident_id)
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    return {
        "incident_id": inc.incident_id,
        "repair_patch": inc.repair_patch,
        "test_results": inc.test_results,
        "security_results": inc.security_results,
        "status": inc.status,
    }


@router.get("/notifications")
def list_notifications(user: dict = Depends(get_current_user)):
    with db.connection() as conn:
        rows = conn.execute(
            """
            SELECT id, org_id, project_id, incident_id, title, message, severity, is_read, created_at
            FROM notifications
            WHERE org_id = ?
            ORDER BY created_at DESC
            LIMIT 50
            """,
            (user["org_id"],),
        ).fetchall()
    return [dict(r) for r in rows]


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(notification_id: str, user: dict = Depends(get_current_user)):
    with db.connection() as conn:
        conn.execute(
            "UPDATE notifications SET is_read = 1 WHERE id = ? AND org_id = ?",
            (notification_id, user["org_id"]),
        )
    return {"status": "read", "notification_id": notification_id}


@router.post("/stream/token")
def issue_stream_token(user: dict = Depends(get_current_user)):
    """Issue a short-lived (60s) token for SSE connections so long-lived JWTs stay out of URLs."""
    from ..auth import create_stream_token
    return {"stream_token": create_stream_token(user["id"], user["org_id"])}


@router.get("/stream/projects/{project_id}")
async def stream_project_events(project_id: str, token: str = Query(...)):
    """Server-Sent Events (SSE) stream for live dashboard updates."""
    from ..auth import decode_access_token
    payload = decode_access_token(token)
    _get_org_project(project_id, payload["org_id"])

    async def event_generator():
        last_ts = time.time() - 5.0
        ticks = 0
        try:
            while True:
                with db.connection() as conn:
                    proj = conn.execute(
                        "SELECT health_status, last_checked_at FROM projects WHERE id = ?",
                        (project_id,),
                    ).fetchone()
                    events = conn.execute(
                        "SELECT id, agent_name, event_type, message, timestamp FROM agent_events WHERE project_id = ? AND timestamp > ? ORDER BY timestamp ASC",
                        (project_id, last_ts),
                    ).fetchall()
                if events:
                    last_ts = events[-1]["timestamp"]
                data = {
                    "health_status": proj["health_status"] if proj else "unknown",
                    "last_checked_at": proj["last_checked_at"] if proj else None,
                    "new_events": [dict(e) for e in events],
                }
                yield f"data: {json.dumps(data)}\n\n"
                ticks += 1
                if ticks % 5 == 0:
                    yield ": heartbeat\n\n"
                await asyncio.sleep(3.0)
        finally:
            pass

    return StreamingResponse(event_generator(), media_type="text/event-stream")
