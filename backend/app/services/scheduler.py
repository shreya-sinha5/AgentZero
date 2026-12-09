"""Persistent background monitoring scheduler for AgentZero."""
import asyncio
import logging
import time
from typing import Optional

from ..database import db
from .monitoring_service import run_url_health_check

logger = logging.getLogger("agentzero.scheduler")


class MonitoringScheduler:
    """Runs periodic URL health checks for all active projects based on their configured frequency."""

    def __init__(self, poll_interval_sec: float = 10.0):
        self.poll_interval_sec = poll_interval_sec
        self._running = False
        self._task: Optional[asyncio.Task] = None

    def run_due_checks_once(self) -> int:
        """Synchronously check all projects whose monitoring interval has elapsed."""
        now = time.time()
        checked = 0
        with db.connection() as conn:
            rows = conn.execute(
                """
                SELECT id, org_id, name, target_url, monitoring_frequency_sec, last_checked_at
                FROM projects
                WHERE monitoring_active = 1 AND target_url IS NOT NULL
                """
            ).fetchall()

        for row in rows:
            freq = max(10, int(row["monitoring_frequency_sec"] or 60))
            last_checked = float(row["last_checked_at"] or 0.0)
            if (now - last_checked) >= freq:
                try:
                    run_url_health_check(
                        project_id=row["id"],
                        org_id=row["org_id"],
                        project_name=row["name"],
                        target_url=row["target_url"],
                    )
                    checked += 1
                except Exception as exc:
                    logger.warning("Scheduled check failed for %s: %s", row["id"], exc)
        return checked

    async def _loop(self):
        while self._running:
            try:
                await asyncio.to_thread(self.run_due_checks_once)
            except Exception as exc:
                logger.error("Scheduler loop error: %s", exc)
            await asyncio.sleep(self.poll_interval_sec)

    def start(self):
        if not self._running:
            self._running = True
            self._task = asyncio.create_task(self._loop())

    async def stop(self):
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass


scheduler = MonitoringScheduler()
