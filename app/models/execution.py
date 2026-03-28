"""Pydantic v2 models for workflow execution tracking."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from pydantic import BaseModel, Field


class ExecutionStatus(str, Enum):
    """Possible states of an execution or step."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"


class StepResult(BaseModel):
    """Outcome of a single workflow step."""

    step_name: str
    status: ExecutionStatus
    input_data: dict | None = None
    output_data: dict | None = None
    error: str | None = None
    started_at: datetime
    completed_at: datetime | None = None
    attempt: int = 1


class Execution(BaseModel):
    """Full record of a single workflow run."""

    id: str = Field(default_factory=lambda: uuid4().hex)
    workflow_name: str
    status: ExecutionStatus = ExecutionStatus.PENDING
    trigger_data: dict = {}
    steps_results: list[StepResult] = []
    context: dict = {}
    started_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    completed_at: datetime | None = None
    error: str | None = None
