"""Pydantic v2 models for workflow definitions."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, model_validator


class RetryConfig(BaseModel):
    """Configuration for step retry behaviour."""

    max_attempts: int = 3
    backoff: Literal["exponential", "linear", "fixed"] = "exponential"
    base_delay: float = 1.0


class TriggerConfig(BaseModel):
    """How a workflow is triggered."""

    type: Literal["webhook", "cron"]
    config: dict[str, Any] = {}


class StepDefinition(BaseModel):
    """A single step inside a workflow."""

    name: str
    type: Literal["transform", "action"]
    connector: str | None = None
    config: dict[str, Any] = {}
    input_template: str | None = None
    retry: RetryConfig | None = None

    @model_validator(mode="after")
    def _action_requires_connector(self) -> StepDefinition:
        if self.type == "action" and not self.connector:
            raise ValueError(
                f"Step '{self.name}': action steps must specify a connector"
            )
        return self


class WorkflowDefinition(BaseModel):
    """Top-level workflow definition, typically loaded from YAML."""

    name: str
    description: str = ""
    version: int = 1
    enabled: bool = True
    trigger: TriggerConfig
    steps: list[StepDefinition]
