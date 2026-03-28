"""Load and validate workflow definitions from YAML files."""

from __future__ import annotations

import logging
from pathlib import Path

import yaml
from pydantic import ValidationError

from app.models.workflow import WorkflowDefinition

logger = logging.getLogger(__name__)


class WorkflowLoader:
    """Discover and parse ``WorkflowDefinition`` objects from disk."""

    def __init__(self, workflows_dir: str | Path) -> None:
        self._dir = Path(workflows_dir)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def load_workflow(self, file_path: Path) -> WorkflowDefinition:
        """Parse a single YAML file into a :class:`WorkflowDefinition`.

        Raises:
            FileNotFoundError: If *file_path* does not exist.
            ValueError: If the YAML is malformed or fails validation.
        """
        if not file_path.exists():
            raise FileNotFoundError(f"Workflow file not found: {file_path}")

        try:
            raw = yaml.safe_load(file_path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            raise ValueError(
                f"Malformed YAML in {file_path}: {exc}"
            ) from exc

        if not isinstance(raw, dict):
            raise ValueError(
                f"Expected a YAML mapping in {file_path}, got {type(raw).__name__}"
            )

        try:
            return WorkflowDefinition.model_validate(raw)
        except ValidationError as exc:
            raise ValueError(
                f"Validation failed for {file_path}:\n{exc}"
            ) from exc

    def load_all(self) -> dict[str, WorkflowDefinition]:
        """Load every ``.yml`` / ``.yaml`` file in the configured directory.

        Returns a mapping of ``workflow_name -> WorkflowDefinition``.
        Logs warnings for files that cannot be loaded but does **not** raise.
        """
        if not self._dir.is_dir():
            logger.warning("Workflows directory does not exist: %s", self._dir)
            return {}

        workflows: dict[str, WorkflowDefinition] = {}

        for path in sorted(self._dir.iterdir()):
            if path.suffix not in (".yml", ".yaml"):
                continue
            try:
                definition = self.load_workflow(path)
                workflows[definition.name] = definition
                logger.info(
                    "Loaded workflow '%s' (v%d) from %s",
                    definition.name,
                    definition.version,
                    path.name,
                )
            except (FileNotFoundError, ValueError) as exc:
                logger.warning("Skipping %s: %s", path.name, exc)

        logger.info("Loaded %d workflow(s) from %s", len(workflows), self._dir)
        return workflows

    @staticmethod
    def validate_workflow(definition: WorkflowDefinition) -> list[str]:
        """Return a list of non-fatal warnings for *definition*."""
        warnings: list[str] = []

        if not definition.description:
            warnings.append(
                f"Workflow '{definition.name}' has no description"
            )

        if not definition.steps:
            warnings.append(
                f"Workflow '{definition.name}' has no steps defined"
            )

        seen_names: set[str] = set()
        for step in definition.steps:
            if step.name in seen_names:
                warnings.append(
                    f"Duplicate step name '{step.name}' in workflow "
                    f"'{definition.name}'"
                )
            seen_names.add(step.name)

            if step.type == "transform" and step.input_template is None:
                warnings.append(
                    f"Transform step '{step.name}' has no input_template"
                )

        return warnings
