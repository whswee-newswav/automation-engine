"""Execution persistence backed by Redis."""

from __future__ import annotations

import json
import logging
from datetime import timezone

from app.config import get_settings
from app.models.execution import Execution, ExecutionStatus
from app.storage.redis_client import RedisClient

logger = logging.getLogger(__name__)

_HASH_PREFIX = "execution:"
_SORTED_SET_ALL = "executions:all"
_SORTED_SET_WORKFLOW = "executions:workflow:"


class ExecutionRepository:
    """CRUD operations for :class:`Execution` objects stored in Redis."""

    def __init__(self, redis: RedisClient) -> None:
        self._redis = redis

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _ttl_seconds(self) -> int:
        return get_settings().execution_ttl_days * 86_400

    def _hash_key(self, execution_id: str) -> str:
        return f"{_HASH_PREFIX}{execution_id}"

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def save_execution(self, execution: Execution) -> None:
        """Persist an execution record to Redis."""
        client = self._redis.get_client()
        key = self._hash_key(execution.id)
        payload = execution.model_dump_json()
        timestamp = execution.started_at.replace(tzinfo=timezone.utc).timestamp()

        pipe = client.pipeline(transaction=True)
        pipe.set(key, payload, ex=self._ttl_seconds())
        pipe.zadd(_SORTED_SET_ALL, {execution.id: timestamp})
        pipe.zadd(
            f"{_SORTED_SET_WORKFLOW}{execution.workflow_name}",
            {execution.id: timestamp},
        )
        await pipe.execute()
        logger.debug("Saved execution %s", execution.id)

    async def get_execution(self, execution_id: str) -> Execution | None:
        """Load a single execution by id, or ``None`` if missing."""
        client = self._redis.get_client()
        raw = await client.get(self._hash_key(execution_id))
        if raw is None:
            return None
        try:
            return Execution.model_validate_json(raw)
        except Exception:
            logger.exception("Failed to deserialize execution %s", execution_id)
            return None

    async def list_executions(
        self,
        workflow_name: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Execution]:
        """Return executions ordered by start time (newest first)."""
        client = self._redis.get_client()
        sorted_key = (
            f"{_SORTED_SET_WORKFLOW}{workflow_name}"
            if workflow_name
            else _SORTED_SET_ALL
        )

        ids: list[str] = await client.zrevrange(
            sorted_key, offset, offset + limit - 1
        )

        executions: list[Execution] = []
        for eid in ids:
            execution = await self.get_execution(eid)
            if execution is not None:
                executions.append(execution)
        return executions

    async def get_workflow_stats(self, workflow_name: str) -> dict:
        """Return aggregate statistics for a given workflow.

        Returns a dict with keys: ``total_runs``, ``success_count``,
        ``failure_count``, ``last_run``.
        """
        executions = await self.list_executions(workflow_name=workflow_name, limit=1000)

        total = len(executions)
        successes = sum(
            1 for e in executions if e.status == ExecutionStatus.COMPLETED
        )
        failures = sum(
            1 for e in executions if e.status == ExecutionStatus.FAILED
        )
        last_run = (
            executions[0].started_at.isoformat() if executions else None
        )

        return {
            "total_runs": total,
            "success_count": successes,
            "failure_count": failures,
            "last_run": last_run,
        }
