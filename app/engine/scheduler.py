"""Cron-based workflow scheduling using APScheduler."""

from __future__ import annotations

import logging
from typing import Any

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.engine.executor import WorkflowExecutor
from app.models.workflow import WorkflowDefinition

logger = logging.getLogger(__name__)


class WorkflowScheduler:
    """Register and manage cron-triggered workflows."""

    def __init__(self, executor: WorkflowExecutor) -> None:
        self._executor = executor
        self._scheduler = AsyncIOScheduler()
        self._registered: dict[str, str] = {}  # workflow_name -> job_id

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Start the underlying APScheduler event loop."""
        if self._scheduler.running:
            logger.debug("Scheduler is already running")
            return
        self._scheduler.start()
        logger.info("Workflow scheduler started")

    def stop(self) -> None:
        """Shut down the scheduler gracefully."""
        if not self._scheduler.running:
            return
        self._scheduler.shutdown(wait=False)
        logger.info("Workflow scheduler stopped")

    # ------------------------------------------------------------------
    # Workflow management
    # ------------------------------------------------------------------

    def schedule_workflow(self, workflow: WorkflowDefinition) -> None:
        """Register a cron job for *workflow*.

        The ``trigger.config`` dict must contain a ``cron`` key whose value is
        a standard cron expression (e.g. ``"*/5 * * * *"``).

        If the workflow is already scheduled it will be replaced.
        """
        if workflow.trigger.type != "cron":
            logger.debug(
                "Workflow '%s' is not cron-triggered; skipping scheduling",
                workflow.name,
            )
            return

        cron_expr: str | None = workflow.trigger.config.get("cron")
        if not cron_expr:
            logger.warning(
                "Workflow '%s' has a cron trigger but no 'cron' expression in "
                "trigger config",
                workflow.name,
            )
            return

        # Remove existing job if already registered.
        self.unschedule_workflow(workflow.name)

        trigger = CronTrigger.from_crontab(cron_expr)
        job = self._scheduler.add_job(
            self._run_workflow,
            trigger=trigger,
            args=[workflow],
            id=f"workflow:{workflow.name}",
            name=workflow.name,
            replace_existing=True,
        )

        self._registered[workflow.name] = job.id
        logger.info(
            "Scheduled workflow '%s' with cron '%s' (job %s)",
            workflow.name,
            cron_expr,
            job.id,
        )

    def unschedule_workflow(self, name: str) -> None:
        """Remove the cron job for the given workflow name, if any."""
        job_id = self._registered.pop(name, None)
        if job_id is None:
            return

        try:
            self._scheduler.remove_job(job_id)
            logger.info("Unscheduled workflow '%s' (job %s)", name, job_id)
        except Exception:
            logger.debug(
                "Job %s for workflow '%s' was already removed", job_id, name
            )

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    async def _run_workflow(self, workflow: WorkflowDefinition) -> None:
        """Callback invoked by APScheduler on each cron tick."""
        logger.info("Cron triggered workflow '%s'", workflow.name)
        try:
            await self._executor.execute(workflow, trigger_data={"source": "cron"})
        except Exception:
            logger.exception(
                "Cron execution of workflow '%s' failed", workflow.name
            )
