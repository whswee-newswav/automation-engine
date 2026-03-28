"""Jinja2-based template rendering for workflow data transformation."""

from __future__ import annotations

import json
import logging
from typing import Any

from jinja2 import BaseLoader, Environment, TemplateSyntaxError, UndefinedError

logger = logging.getLogger(__name__)


def _filter_to_json(value: Any) -> str:
    """Serialize a value to a JSON string."""
    return json.dumps(value, default=str)


def _filter_from_json(value: str) -> Any:
    """Deserialize a JSON string."""
    return json.loads(value)


def _filter_default_if_none(value: Any, default: Any = "") -> Any:
    """Return *default* when *value* is ``None``."""
    return default if value is None else value


def _filter_truncate(value: str, length: int = 255, end: str = "...") -> str:
    """Truncate a string to *length* characters, appending *end* if trimmed."""
    if len(value) <= length:
        return value
    return value[: length - len(end)] + end


class TransformEngine:
    """Render Jinja2 templates used in workflow step definitions."""

    def __init__(self) -> None:
        self._env = Environment(
            loader=BaseLoader(),
            autoescape=False,
            keep_trailing_newline=False,
        )
        self._env.filters["to_json"] = _filter_to_json
        self._env.filters["from_json"] = _filter_from_json
        self._env.filters["default_if_none"] = _filter_default_if_none
        self._env.filters["truncate"] = _filter_truncate

    def render(self, template_str: str, context: dict) -> str:
        """Render a single Jinja2 template string against *context*.

        Raises:
            ValueError: On syntax or undefined-variable errors.
        """
        try:
            template = self._env.from_string(template_str)
            return template.render(**context)
        except TemplateSyntaxError as exc:
            msg = f"Template syntax error: {exc}"
            logger.error(msg)
            raise ValueError(msg) from exc
        except UndefinedError as exc:
            msg = f"Undefined variable in template: {exc}"
            logger.error(msg)
            raise ValueError(msg) from exc

    def render_dict(self, template_dict: dict, context: dict) -> dict:
        """Recursively render every string value in *template_dict*."""
        result: dict = {}
        for key, value in template_dict.items():
            if isinstance(value, str):
                result[key] = self.render(value, context)
            elif isinstance(value, dict):
                result[key] = self.render_dict(value, context)
            elif isinstance(value, list):
                result[key] = [
                    self.render(item, context)
                    if isinstance(item, str)
                    else item
                    for item in value
                ]
            else:
                result[key] = value
        return result
