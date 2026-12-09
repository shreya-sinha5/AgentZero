"""Persistent relational database layer for AgentZero SaaS platform."""
import json
import os
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from typing import Any, Dict, List, Optional

DEFAULT_DB_PATH = os.environ.get("AGENTZERO_DB_PATH", "agentzero.db")


class DatabaseManager:
    """Thread-safe SQLite database manager with tenant-isolated schema."""

    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        self._lock = threading.Lock()
        self.init_schema()

    @contextmanager
    def connection(self):
        with self._lock:
            conn = sqlite3.connect(self.db_path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def init_schema(self):
        with self.connection() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    email TEXT UNIQUE NOT NULL,
                    name TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    is_verified INTEGER DEFAULT 1,
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS organizations (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    slug TEXT UNIQUE NOT NULL,
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS organization_memberships (
                    id TEXT PRIMARY KEY,
                    org_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    UNIQUE(org_id, user_id),
                    FOREIGN KEY(org_id) REFERENCES organizations(id) ON DELETE CASCADE,
                    FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS projects (
                    id TEXT PRIMARY KEY,
                    org_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    environment TEXT NOT NULL DEFAULT 'production',
                    connection_type TEXT NOT NULL DEFAULT 'url',
                    target_url TEXT,
                    github_repo TEXT,
                    github_branch TEXT DEFAULT 'main',
                    github_token_enc TEXT,
                    monitoring_frequency_sec INTEGER DEFAULT 60,
                    automation_level INTEGER DEFAULT 3,
                    monitoring_active INTEGER DEFAULT 1,
                    health_status TEXT DEFAULT 'unknown',
                    last_checked_at REAL,
                    created_at REAL NOT NULL,
                    FOREIGN KEY(org_id) REFERENCES organizations(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS project_tokens (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    token_hash TEXT UNIQUE NOT NULL,
                    label TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS telemetry_records (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    timestamp REAL NOT NULL,
                    status_code INTEGER,
                    response_time_ms REAL,
                    is_up INTEGER DEFAULT 1,
                    ssl_days_remaining INTEGER,
                    error_message TEXT,
                    metric_name TEXT,
                    metric_value REAL,
                    FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_telemetry_project_ts
                    ON telemetry_records(project_id, timestamp DESC);

                CREATE TABLE IF NOT EXISTS incidents (
                    incident_id TEXT PRIMARY KEY,
                    project_id TEXT,
                    org_id TEXT,
                    service TEXT NOT NULL,
                    title TEXT NOT NULL,
                    status TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    failure_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_incidents_project
                    ON incidents(project_id, created_at DESC);

                CREATE TABLE IF NOT EXISTS agent_events (
                    id TEXT PRIMARY KEY,
                    incident_id TEXT,
                    project_id TEXT,
                    agent_name TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    message TEXT NOT NULL,
                    metadata_json TEXT,
                    timestamp REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_agent_events_project
                    ON agent_events(project_id, timestamp DESC);

                CREATE TABLE IF NOT EXISTS notifications (
                    id TEXT PRIMARY KEY,
                    org_id TEXT NOT NULL,
                    project_id TEXT,
                    incident_id TEXT,
                    title TEXT NOT NULL,
                    message TEXT NOT NULL,
                    severity TEXT NOT NULL DEFAULT 'info',
                    is_read INTEGER DEFAULT 0,
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS audit_logs (
                    id TEXT PRIMARY KEY,
                    org_id TEXT,
                    actor TEXT NOT NULL,
                    action TEXT NOT NULL,
                    target TEXT NOT NULL,
                    details_json TEXT,
                    timestamp REAL NOT NULL
                );
            """)

    def record_agent_event(
        self,
        agent_name: str,
        event_type: str,
        message: str,
        project_id: Optional[str] = None,
        incident_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        event_id = f"evt_{uuid.uuid4().hex[:12]}"
        with self.connection() as conn:
            conn.execute(
                """
                INSERT INTO agent_events (id, incident_id, project_id, agent_name, event_type, message, metadata_json, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    incident_id,
                    project_id,
                    agent_name,
                    event_type,
                    message,
                    json.dumps(metadata or {}),
                    time.time(),
                ),
            )
        return event_id

    def create_notification(
        self,
        org_id: str,
        title: str,
        message: str,
        severity: str = "info",
        project_id: Optional[str] = None,
        incident_id: Optional[str] = None,
    ) -> str:
        notif_id = f"ntf_{uuid.uuid4().hex[:12]}"
        with self.connection() as conn:
            conn.execute(
                """
                INSERT INTO notifications (id, org_id, project_id, incident_id, title, message, severity, is_read, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (notif_id, org_id, project_id, incident_id, title, message, severity, time.time()),
            )
        return notif_id

    def record_audit(
        self,
        actor: str,
        action: str,
        target: str,
        org_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        audit_id = f"aud_{uuid.uuid4().hex[:12]}"
        with self.connection() as conn:
            conn.execute(
                """
                INSERT INTO audit_logs (id, org_id, actor, action, target, details_json, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (audit_id, org_id, actor, action, target, json.dumps(details or {}), time.time()),
            )


db = DatabaseManager()
