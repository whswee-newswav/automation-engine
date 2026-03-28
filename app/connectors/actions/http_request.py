"""HTTP request action connector."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.connectors.base import BaseAction, ConnectorRegistry

logger = logging.getLogger(__name__)

_ALLOWED_METHODS = {"GET", "POST", "PUT", "DELETE", "PATCH"}


@ConnectorRegistry.register("http")
class HTTPAction(BaseAction):
    """Execute an outbound HTTP request."""

    async def validate_config(self, config: dict[str, Any]) -> list[str]:
        errors: list[str] = []
        if not config.get("url"):
            errors.append("'url' is required")
        method = config.get("method", "GET").upper()
        if method not in _ALLOWED_METHODS:
            errors.append(
                f"Invalid method '{method}'. Allowed: {', '.join(sorted(_ALLOWED_METHODS))}"
            )
        timeout = config.get("timeout", 30)
        if not isinstance(timeout, (int, float)) or timeout <= 0:
            errors.append("'timeout' must be a positive number")
        return errors

    async def execute(
        self,
        config: dict[str, Any],
        input_data: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        url: str = config["url"]
        method: str = config.get("method", "GET").upper()
        headers: dict[str, str] = config.get("headers", {})
        body: dict[str, Any] | str | None = config.get("body")
        timeout: int = config.get("timeout", 30)
        verify_ssl: bool = config.get("verify_ssl", True)

        logger.info("HTTP %s %s (timeout=%ds)", method, url, timeout)

        async with httpx.AsyncClient(
            timeout=httpx.Timeout(timeout),
            verify=verify_ssl,
        ) as client:
            kwargs: dict[str, Any] = {"headers": headers}
            if body is not None:
                if isinstance(body, dict):
                    kwargs["json"] = body
                else:
                    kwargs["content"] = str(body)

            response = await client.request(method, url, **kwargs)

        # Attempt JSON parse; fall back to text.
        try:
            response_body: Any = response.json()
        except Exception:
            response_body = response.text

        return {
            "status_code": response.status_code,
            "headers": dict(response.headers),
            "body": response_body,
        }
