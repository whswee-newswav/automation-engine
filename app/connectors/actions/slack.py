"""Slack webhook action connector."""

from __future__ import annotations

import logging
import re
from typing import Any

import httpx

from app.config import get_settings
from app.connectors.base import BaseAction, ConnectorRegistry

logger = logging.getLogger(__name__)

_SLACK_WEBHOOK_RE = re.compile(
    r"^https://hooks\.slack\.com/services/T[A-Z0-9]+/B[A-Z0-9]+/[A-Za-z0-9]+$"
)


@ConnectorRegistry.register("slack")
class SlackAction(BaseAction):
    """Post a message to Slack via an incoming webhook."""

    async def validate_config(self, config: dict[str, Any]) -> list[str]:
        errors: list[str] = []
        webhook_url = config.get("webhook_url") or get_settings().slack_default_webhook_url
        if not webhook_url:
            errors.append(
                "'webhook_url' is required (or set SLACK_DEFAULT_WEBHOOK_URL)"
            )
        elif not _SLACK_WEBHOOK_RE.match(webhook_url):
            errors.append(f"Invalid Slack webhook URL format: {webhook_url}")
        if not config.get("message") and not config.get("blocks"):
            errors.append("Either 'message' or 'blocks' must be provided")
        return errors

    async def execute(
        self,
        config: dict[str, Any],
        input_data: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        settings = get_settings()

        webhook_url: str = config.get("webhook_url") or settings.slack_default_webhook_url
        if not webhook_url:
            raise ValueError("No Slack webhook URL configured")

        payload: dict[str, Any] = {}
        if config.get("message"):
            payload["text"] = config["message"]
        if config.get("blocks"):
            payload["blocks"] = config["blocks"]
        if config.get("channel"):
            payload["channel"] = config["channel"]
        if config.get("username"):
            payload["username"] = config["username"]
        if config.get("icon_emoji"):
            payload["icon_emoji"] = config["icon_emoji"]

        logger.info("Posting message to Slack webhook")

        async with httpx.AsyncClient(timeout=httpx.Timeout(15)) as client:
            response = await client.post(webhook_url, json=payload)

        return {
            "status_code": response.status_code,
            "response": response.text,
            "ok": response.status_code == 200,
        }
