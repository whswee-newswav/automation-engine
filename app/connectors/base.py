"""Abstract base classes and registry for action connectors."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class BaseAction(ABC):
    """Base class for all action connectors."""

    action_type: str = ""

    @abstractmethod
    async def execute(
        self,
        config: dict[str, Any],
        input_data: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Execute the action and return result data."""
        ...

    async def validate_config(self, config: dict[str, Any]) -> list[str]:
        """Validate action configuration. Returns list of errors."""
        return []


class ConnectorRegistry:
    """Registry for action connectors with decorator-based registration."""

    _actions: dict[str, type[BaseAction]] = {}

    @classmethod
    def register(cls, action_type: str):
        """Decorator to register an action connector."""

        def wrapper(action_cls: type[BaseAction]) -> type[BaseAction]:
            action_cls.action_type = action_type
            cls._actions[action_type] = action_cls
            return action_cls

        return wrapper

    @classmethod
    def get_action(cls, action_type: str) -> BaseAction:
        """Instantiate and return the action for *action_type*.

        Raises:
            KeyError: If *action_type* is not registered.
        """
        if action_type not in cls._actions:
            raise KeyError(f"Unknown action type: {action_type}")
        return cls._actions[action_type]()

    @classmethod
    def list_actions(cls) -> list[str]:
        """Return all registered action type identifiers."""
        return list(cls._actions.keys())
