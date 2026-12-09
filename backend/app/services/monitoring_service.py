"""URL-based health monitoring, SSRF protection, and telemetry recording."""
import ipaddress
import os
import socket
import ssl
import time
import uuid
from typing import Any, Dict, Optional
from urllib.parse import urljoin, urlparse

import httpx

from ..database import db
from ..models import AlertPayload, IncidentSeverity
from .incident_service import incident_service


class SSRFProtectionError(ValueError):
    """Raised when a target URL resolves to a blocked internal/metadata address."""
    pass


def validate_target_url(url: str, allow_local_demo: Optional[bool] = None) -> str:
    if allow_local_demo is None:
        allow_local_demo = os.environ.get("AGENTZERO_ALLOW_LOCAL_URLS", "false").lower() == "true"

    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https"):
        raise SSRFProtectionError("Only http and https URLs are supported")
    if not parsed.hostname:
        raise SSRFProtectionError("Invalid hostname in URL")

    hostname = parsed.hostname.lower()
    if hostname in ("169.254.169.254", "metadata.google.internal"):
        raise SSRFProtectionError("Access to cloud metadata endpoints is forbidden")

    if not allow_local_demo:
        if hostname in ("localhost", "127.0.0.1", "::1", "0.0.0.0"):
            raise SSRFProtectionError(f"Loopback hostname '{hostname}' is blocked")
        try:
            addr_info = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
            for family, _, _, _, sockaddr in addr_info:
                ip = ipaddress.ip_address(sockaddr[0])
                if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                    raise SSRFProtectionError(f"Private, loopback, or reserved IP '{ip}' is blocked")
        except socket.gaierror:
            pass

    return url.strip()


def _get_ssl_days_remaining(hostname: str, port: int = 443, resolved_ip: Optional[str] = None) -> Optional[int]:
    try:
        target_host = resolved_ip or hostname
        ctx = ssl.create_default_context()
        with socket.create_connection((target_host, port), timeout=3.0) as sock:
            with ctx.wrap_socket(sock, server_hostname=hostname) as ssock:
                cert = ssock.getpeercert()
                if cert and "notAfter" in cert:
                    import datetime
                    exp = datetime.datetime.strptime(cert["notAfter"], "%b %d %H:%M:%S %Y %Z")
                    delta = exp - datetime.datetime.utcnow()
                    return max(0, delta.days)
    except Exception:
        return None
    return None


def run_url_health_check(project_id: str, org_id: str, project_name: str, target_url: str) -> Dict[str, Any]:
    """Perform a real HTTP health check against the connected URL and store telemetry."""
    now = time.time()
    status_code: Optional[int] = None
    response_time_ms: float = 0.0
    is_up: bool = False
    error_message: Optional[str] = None
    ssl_days: Optional[int] = None

    parsed = urlparse(target_url)
    current_url = validate_target_url(target_url)
    if parsed.scheme == "https" and parsed.hostname:
        resolved_ip = None
        try:
            resolved_ip = socket.getaddrinfo(parsed.hostname, parsed.port or 443)[0][4][0]
        except Exception:
            pass
        ssl_days = _get_ssl_days_remaining(parsed.hostname, parsed.port or 443, resolved_ip=resolved_ip)

    start = time.perf_counter()
    try:
        with httpx.Client(timeout=8.0, follow_redirects=False) as client:
            for _ in range(5):
                resp = client.get(current_url)
                if resp.is_redirect and "location" in resp.headers:
                    next_url = urljoin(current_url, resp.headers["location"])
                    current_url = validate_target_url(next_url)
                    continue
                break
            response_time_ms = round((time.perf_counter() - start) * 1000.0, 2)
            status_code = resp.status_code
            is_up = 200 <= resp.status_code < 400
            if not is_up:
                error_message = f"HTTP {resp.status_code}"
    except Exception as exc:
        response_time_ms = round((time.perf_counter() - start) * 1000.0, 2)
        is_up = False
        error_message = str(exc)[:200]

    health_status = "healthy" if is_up and response_time_ms < 1500 else ("degraded" if is_up else "down")

    with db.connection() as conn:
        conn.execute(
            """
            INSERT INTO telemetry_records
            (id, project_id, timestamp, status_code, response_time_ms, is_up, ssl_days_remaining, error_message, metric_name, metric_value)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'http_response_time_ms', ?)
            """,
            (
                f"tel_{uuid.uuid4().hex[:12]}",
                project_id,
                now,
                status_code,
                response_time_ms,
                1 if is_up else 0,
                ssl_days,
                error_message,
                response_time_ms,
            ),
        )
        conn.execute(
            "UPDATE projects SET health_status = ?, last_checked_at = ? WHERE id = ?",
            (health_status, now, project_id),
        )

    db.record_agent_event(
        agent_name="monitoring_agent",
        event_type="health_check",
        message=f"Health check on {target_url}: {health_status.upper()} ({response_time_ms} ms, HTTP {status_code or 'ERR'})",
        project_id=project_id,
        metadata={"status_code": status_code, "response_time_ms": response_time_ms, "is_up": is_up},
    )

    # Trigger incident automatically on failure or high latency
    if not is_up or response_time_ms >= 1500:
        severity = IncidentSeverity.CRITICAL if not is_up else IncidentSeverity.HIGH
        metric_name = "http_availability" if not is_up else "http_response_time_ms"
        observed = float(status_code or 0) if not is_up else response_time_ms
        baseline = 200.0 if not is_up else 300.0
        alert = AlertPayload(
            service=project_name,
            metric=metric_name,
            observed_value=observed,
            baseline_value=baseline,
            severity=severity,
            description=error_message or f"High latency detected ({response_time_ms} ms)",
            timestamp=now,
        )
        inc = incident_service.process_alert(alert, project_id=project_id, org_id=org_id)
        db.create_notification(
            org_id=org_id,
            project_id=project_id,
            incident_id=inc.incident_id,
            title=f"Incident {inc.incident_id}: {project_name}",
            message=alert.description or "Anomaly detected",
            severity=severity.value,
        )
        # Automatically trigger multi-agent investigation when automation_level >= 2
        with db.connection() as conn:
            proj_row = conn.execute("SELECT automation_level FROM projects WHERE id = ?", (project_id,)).fetchone()
            auto_level = int(proj_row["automation_level"]) if proj_row else 1
        if auto_level >= 2 and inc.status.value == "DETECTED":
            from ..orchestration.workflow import orchestrator
            last_err = None
            for attempt in range(1, 3):
                try:
                    orchestrator.run_investigation(inc.incident_id)
                    last_err = None
                    break
                except Exception as exc:
                    last_err = exc
            if last_err is not None:
                db.record_agent_event(
                    agent_name="orchestrator",
                    event_type="investigation_failed",
                    message=f"Automated investigation failed for {inc.incident_id} after 2 attempts: {last_err}",
                    project_id=project_id,
                    incident_id=inc.incident_id,
                )

    return {
        "project_id": project_id,
        "target_url": target_url,
        "health_status": health_status,
        "status_code": status_code,
        "response_time_ms": response_time_ms,
        "is_up": is_up,
        "ssl_days_remaining": ssl_days,
        "error_message": error_message,
        "checked_at": now,
    }
