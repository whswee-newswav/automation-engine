"""Core workflow execution engine."""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Protocol

from app.engine.retry import with_retry
from app.engine.transform import TransformEngine
from app.models.execution import Execution, ExecutionStatus, StepResult
from app.models.workflow import RetryConfig, StepDefinition, WorkflowDefinition
from app.storage.repository import ExecutionRepository

logger = logging.getLogger(__name__)


class Connector(Protocol):
    """Minimal interface that every connector must satisfy."""

    async def execute(self, config: dict[str, Any]) -> dict[str, Any]: ...


class ConnectorRegistry(Protocol):
    """Lookup table for available connectors."""

    def get(self, name: str) -> Connector | None: ...


class WorkflowExecutor:
    """Orchestrate the execution of a :class:`WorkflowDefinition`."""

    def __init__(
        self,
        connector_registry: ConnectorRegistry,
        transform_engine: TransformEngine,
        repository: ExecutionRepository,
    ) -> None:
        self._connectors = connector_registry
        self._transform = transform_engine
        self._repository = repository

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def execute(
        self,
        workflow: WorkflowDefinition,
        trigger_data: dict[str, Any],
    ) -> Execution:
        """Run all steps of *workflow* and return the resulting :class:`Execution`."""
        execution = Execution(
            workflow_name=workflow.name,
            status=ExecutionStatus.RUNNING,
            trigger_data=trigger_data,
        )

        context: dict[str, Any] = {
            "trigger": trigger_data,
            "env": dict(os.environ),
            "steps": {},
        }

        logger.info(
            "Starting execution %s for workflow '%s'",
            execution.id,
            workflow.name,
        )

        try:
            for step_def in workflow.steps:
                step_result = await self._execute_step(step_def, context)
                execution.steps_results.append(step_result)

                if step_result.status == ExecutionStatus.FAILED:
                    execution.status = ExecutionStatus.FAILED
                    execution.error = step_result.error
                    break

                # Expose step output for downstream steps.
                context["steps"][step_def.name] = step_result.output_data
            else:
                execution.status = ExecutionStatus.COMPLETED

        except Exception as exc:
            logger.exception(
                "Unexpected error in execution %s", execution.id
            )
            execution.status = ExecutionStatus.FAILED
            execution.error = str(exc)

        execution.completed_at = datetime.now(timezone.utc)
        execution.context = context

        await self._save(execution)

        logger.info(
            "Execution %s finished with status %s",
            execution.id,
            execution.status.value,
        )
        return execution

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _execute_step(
        self,
        step_def: StepDefinition,
        context: dict[str, Any],
    ) -> StepResult:
        """Execute a single step (transform or action)."""
        started_at = datetime.now(timezone.utc)
        logger.info("Executing step '%s' (type=%s)", step_def.name, step_def.type)

        try:
            if step_def.type == "transform":
                output = self._run_transform(step_def, context)
            else:
                output = await self._run_action(step_def, context)

            return StepResult(
                step_name=step_def.name,
                status=ExecutionStatus.COMPLETED,
                input_data=step_def.config,
                output_data=output,
                started_at=started_at,
                completed_at=datetime.now(timezone.utc),
            )

        except Exception as exc:
            logger.error("Step '%s' failed: %s", step_def.name, exc)
            return StepResult(
                step_name=step_def.name,
                status=ExecutionStatus.FAILED,
                input_data=step_def.config,
                error=str(exc),
                started_at=started_at,
                completed_at=datetime.now(timezone.utc),
            )

    def _run_transform(
        self,
        step_def: StepDefinition,
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Render the step's input_template and config through Jinja2."""
        result: dict[str, Any] = {}

        if step_def.input_template:
            rendered = self._transform.render(step_def.input_template, context)
            # Attempt to parse as JSON; fall back to raw string.
            try:
                result["rendered"] = json.loads(rendered)
            except (json.JSONDecodeError, TypeError):
                result["rendered"] = rendered

        if step_def.config:
            result["config"] = self._transform.render_dict(
                step_def.config, context
            )

        logger.debug("Transform step '%s' produced: %s", step_def.name, result)
        return result

    async def _run_action(
        self,
        step_def: StepDefinition,
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Invoke the connector for an action step, with optional retry."""
        connector_name = step_def.connector
        assert connector_name is not None  # guaranteed by model validator

        connector = self._connectors.get(connector_name)
        if connector is None:
            raise RuntimeError(
                f"Connector '{connector_name}' not found in registry"
            )

        # Resolve any templates inside the step config.
        resolved_config = self._transform.render_dict(step_def.config, context)

        retry_config = step_def.retry or RetryConfig(max_attempts=1)

        attempt_counter = {"current": 1}

        def _on_retry(attempt: int, exc: Exception) -> None:
            attempt_counter["current"] = attempt
            logger.warning(
                "Retrying step '%s' (attempt %d): %s",
                step_def.name,
                attempt,
                exc,
            )

        output = await with_retry(
            connector.execute,
            retry_config,
            resolved_config,
            on_retry=_on_retry,
        )

        logger.debug(
            "Action step '%s' (connector=%s) produced: %s",
            step_def.name,
            connector_name,
            output,
        )
        return output  # type: ignore[return-value]

    async def _save(self, execution: Execution) -> None:
        """Persist execution, logging but not raising on failure."""
        try:
            await self._repository.save_execution(execution)
        except Exception:
            logger.exception(
                "Failed to persist execution %s", execution.id
            )
