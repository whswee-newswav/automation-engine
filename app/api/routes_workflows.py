"""API routes for workflow CRUD and manual triggering."""

from __future__ import annotations

import logging
from typing import Any

import yaml
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from app.dependencies import (
    get_execution_repository,
    get_workflow_definitions,
    get_workflow_engine,
)
from app.models.workflow import WorkflowDefinition
from app.storage.repository import ExecutionRepository

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/workflows", tags=["workflows"])


# ------------------------------------------------------------------
# Request / response schemas
# ------------------------------------------------------------------


class WorkflowCreateRequest(BaseModel):
    """JSON request body carrying raw YAML content."""

    yaml_content: str


class WorkflowSummary(BaseModel):
    name: str
    description: str
    trigger_type: str
    enabled: bool
    stats: dict[str, Any]


class WorkflowDetail(BaseModel):
    definition: dict[str, Any]
    stats: dict[str, Any]


class TriggerRequest(BaseModel):
    data: dict[str, Any] = {}


# ------------------------------------------------------------------
# Routes
# ------------------------------------------------------------------


@router.get("/", response_model=list[WorkflowSummary])
async def list_workflows(
    workflows: dict[str, WorkflowDefinition] = Depends(get_workflow_definitions),
    repo: ExecutionRepository = Depends(get_execution_repository),
) -> list[WorkflowSummary]:
    """Return a summary of every loaded workflow."""
    summaries: list[WorkflowSummary] = []
    for name, wf in workflows.items():
        try:
            stats = await repo.get_workflow_stats(name)
        except Exception:
            stats = {"total_runs": 0, "success_count": 0, "failure_count": 0, "last_run": None}
        summaries.append(
            WorkflowSummary(
                name=wf.name,
                description=wf.description,
                trigger_type=wf.trigger.type,
                enabled=wf.enabled,
                stats=stats,
            )
        )
    return summaries


@router.get("/{name}", response_model=WorkflowDetail)
async def get_workflow(
    name: str,
    workflows: dict[str, WorkflowDefinition] = Depends(get_workflow_definitions),
    repo: ExecutionRepository = Depends(get_execution_repository),
) -> WorkflowDetail:
    """Return full definition and stats for a single workflow."""
    wf = workflows.get(name)
    if wf is None:
        raise HTTPException(status_code=404, detail=f"Workflow '{name}' not found")
    try:
        stats = await repo.get_workflow_stats(name)
    except Exception:
        stats = {"total_runs": 0, "success_count": 0, "failure_count": 0, "last_run": None}
    return WorkflowDetail(definition=wf.model_dump(), stats=stats)


@router.post("/", status_code=201)
async def create_workflow(
    request: Request,
    workflows: dict[str, WorkflowDefinition] = Depends(get_workflow_definitions),
) -> dict[str, Any]:
    """Create a new workflow from a YAML payload.

    Accepts either ``Content-Type: text/yaml`` with raw YAML in the body,
    or ``application/json`` with a ``yaml_content`` field.
    """
    content_type = request.headers.get("content-type", "")

    if "yaml" in content_type:
        raw = (await request.body()).decode()
    else:
        body = await request.json()
        raw = body.get("yaml_content", "")

    if not raw:
        raise HTTPException(status_code=400, detail="No YAML content provided")

    try:
        data = yaml.safe_load(raw)
        wf = WorkflowDefinition.model_validate(data)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Invalid workflow YAML: {exc}")

    if wf.name in workflows:
        raise HTTPException(
            status_code=409, detail=f"Workflow '{wf.name}' already exists"
        )

    workflows[wf.name] = wf
    logger.info("Created workflow '%s'", wf.name)
    return {"name": wf.name, "created": True}


@router.delete("/{name}")
async def delete_workflow(
    name: str,
    workflows: dict[str, WorkflowDefinition] = Depends(get_workflow_definitions),
) -> dict[str, Any]:
    """Delete a workflow by name."""
    if name not in workflows:
        raise HTTPException(status_code=404, detail=f"Workflow '{name}' not found")
    del workflows[name]
    logger.info("Deleted workflow '%s'", name)
    return {"name": name, "deleted": True}


@router.post("/{name}/run")
async def run_workflow(
    name: str,
    trigger: TriggerRequest | None = None,
    workflows: dict[str, WorkflowDefinition] = Depends(get_workflow_definitions),
    engine: Any = Depends(get_workflow_engine),
) -> dict[str, Any]:
    """Manually trigger execution of a workflow."""
    wf = workflows.get(name)
    if wf is None:
        raise HTTPException(status_code=404, detail=f"Workflow '{name}' not found")
    if not wf.enabled:
        raise HTTPException(status_code=400, detail=f"Workflow '{name}' is disabled")

    trigger_data = trigger.data if trigger else {}
    execution_id: str = await engine.run(wf, trigger_data)
    return {"execution_id": execution_id, "workflow_name": name}
