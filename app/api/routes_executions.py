"""API routes for execution history and live streaming."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sse_starlette.sse import EventSourceResponse
from starlette.requests import Request

from app.dependencies import get_execution_repository
from app.models.execution import Execution, ExecutionStatus
from app.storage.repository import ExecutionRepository

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/executions", tags=["executions"])


# ------------------------------------------------------------------
# Routes
# ------------------------------------------------------------------


@router.get("/stream")
async def stream_executions(
    request: Request,
    workflow_name: str | None = Query(None),
    repo: ExecutionRepository = Depends(get_execution_repository),
) -> EventSourceResponse:
    """SSE endpoint that streams execution updates.

    The client receives a new event whenever the most-recent execution
    list changes.  A ``ping`` event is sent every 15 seconds as a
    keep-alive.
    """

    async def _event_generator():
        last_seen_ids: set[str] = set()
        while True:
            if await request.is_disconnected():
                break
            try:
                executions = await repo.list_executions(
                    workflow_name=workflow_name, limit=20
                )
                current_ids = {e.id for e in executions}
                # Emit when the set of recent executions changes.
                if current_ids != last_seen_ids:
                    last_seen_ids = current_ids
                    payload = [
                        {
                            "id": e.id,
                            "workflow_name": e.workflow_name,
                            "status": e.status.value,
                            "started_at": e.started_at.isoformat(),
                        }
                        for e in executions
                    ]
                    yield {"event": "executions", "data": json.dumps(payload)}
                else:
                    yield {"event": "ping", "data": ""}
            except Exception:
                yield {"event": "ping", "data": ""}
            await asyncio.sleep(2)

    return EventSourceResponse(_event_generator())


@router.get("/", response_model=list[dict[str, Any]])
async def list_executions(
    workflow_name: str | None = Query(None),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    repo: ExecutionRepository = Depends(get_execution_repository),
) -> list[dict[str, Any]]:
    """List executions, optionally filtered by workflow name."""
    executions = await repo.list_executions(
        workflow_name=workflow_name,
        limit=limit,
        offset=offset,
    )
    return [
        {
            "id": e.id,
            "workflow_name": e.workflow_name,
            "status": e.status.value,
            "trigger_data": e.trigger_data,
            "started_at": e.started_at.isoformat(),
            "completed_at": e.completed_at.isoformat() if e.completed_at else None,
            "error": e.error,
            "steps_count": len(e.steps_results),
        }
        for e in executions
    ]


@router.get("/{execution_id}")
async def get_execution(
    execution_id: str,
    repo: ExecutionRepository = Depends(get_execution_repository),
) -> dict[str, Any]:
    """Return full execution detail including all step results."""
    execution = await repo.get_execution(execution_id)
    if execution is None:
        raise HTTPException(status_code=404, detail="Execution not found")
    return execution.model_dump(mode="json")
