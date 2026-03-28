"""Webhook trigger helper for incoming HTTP webhook events."""

from __future__ import annotations

import hashlib
import hmac
import logging
from dataclasses import dataclass, field
from typing import Any

from starlette.requests import Request

logger = logging.getLogger(__name__)


@dataclass
class _WebhookRegistration:
    """Internal record for a registered webhook path."""

    path: str
    workflow_name: str
    secret: str | None = None


class WebhookTrigger:
    """Manages registered webhook paths and maps them to workflows."""

    def __init__(self) -> None:
        self._registrations: dict[str, _WebhookRegistration] = {}

    # ------------------------------------------------------------------
    # Registration
    # ------------------------------------------------------------------

    def register(
        self,
        path: str,
        workflow_name: str,
        secret: str | None = None,
    ) -> None:
        """Register a webhook *path* that triggers *workflow_name*."""
        normalized = path.strip("/")
        self._registrations[normalized] = _WebhookRegistration(
            path=normalized,
            workflow_name=workflow_name,
            secret=secret,
        )
        logger.info(
            "Registered webhook path /%s -> workflow '%s'",
            normalized,
            workflow_name,
        )

    def unregister(self, path: str) -> None:
        """Remove a previously registered webhook path."""
        normalized = path.strip("/")
        self._registrations.pop(normalized, None)

    def get_workflow_name(self, path: str) -> str | None:
        """Return the workflow name for a given *path*, or ``None``."""
        normalized = path.strip("/")
        reg = self._registrations.get(normalized)
        return reg.workflow_name if reg else None

    def get_secret(self, path: str) -> str | None:
        """Return the configured secret for *path*, or ``None``."""
        normalized = path.strip("/")
        reg = self._registrations.get(normalized)
        return reg.secret if reg else None

    def list_paths(self) -> list[dict[str, Any]]:
        """Return a list of all registered webhook paths."""
        return [
            {"path": f"/{reg.path}", "workflow_name": reg.workflow_name}
            for reg in self._registrations.values()
        ]

    # ------------------------------------------------------------------
    # Security
    # ------------------------------------------------------------------

    @staticmethod
    async def validate_secret(
        request: Request,
        expected_secret: str,
    ) -> bool:
        """Validate an incoming webhook request using HMAC-SHA256.

        The caller is expected to send the HMAC digest in the
        ``X-Webhook-Signature`` header as a hex string.  The digest is
        computed over the raw request body using *expected_secret* as the
        key.
        """
        signature_header = request.headers.get("x-webhook-signature", "")
        if not signature_header:
            logger.warning("Webhook request missing X-Webhook-Signature header")
            return False

        body = await request.body()
        expected = hmac.new(
            expected_secret.encode(),
            body,
            hashlib.sha256,
        ).hexdigest()

        if not hmac.compare_digest(signature_header, expected):
            logger.warning("Webhook HMAC validation failed")
            return False

        return True
