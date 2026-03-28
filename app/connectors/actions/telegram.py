"""Telegram Bot API action connector."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.config import get_settings
from app.connectors.base import BaseAction, ConnectorRegistry

logger = logging.getLogger(__name__)

_TELEGRAM_API_BASE = "https://api.telegram.org"


@ConnectorRegistry.register("telegram")
class TelegramAction(BaseAction):
    """Send a message via the Telegram Bot API."""

    async def validate_config(self, config: dict[str, Any]) -> list[str]:
        errors: list[str] = []
        bot_token = config.get("bot_token") or get_settings().telegram_bot_token
        if not bot_token:
            errors.append(
                "'bot_token' is required (or set TELEGRAM_BOT_TOKEN)"
            )
        if not config.get("chat_id"):
            errors.append("'chat_id' is required")
        if not config.get("message"):
            errors.append("'message' is required")
        return errors

    async def execute(
        self,
        config: dict[str, Any],
        input_data: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        settings = get_settings()

        bot_token: str = config.get("bot_token") or settings.telegram_bot_token
        if not bot_token:
            raise ValueError("No Telegram bot token configured")

        chat_id: str | int = config["chat_id"]
        message: str = config["message"]
        parse_mode: str | None = config.get("parse_mode")
        disable_notification: bool = config.get("disable_notification", False)

        url = f"{_TELEGRAM_API_BASE}/bot{bot_token}/sendMessage"

        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "text": message,
            "disable_notification": disable_notification,
        }
        if parse_mode:
            payload["parse_mode"] = parse_mode

        logger.info("Sending Telegram message to chat %s", chat_id)

        async with httpx.AsyncClient(timeout=httpx.Timeout(15)) as client:
            response = await client.post(url, json=payload)

        data = response.json()

        if not data.get("ok"):
            raise RuntimeError(
                f"Telegram API error: {data.get('description', 'unknown error')}"
            )

        result_msg = data.get("result", {})
        return {
            "message_id": result_msg.get("message_id"),
            "chat": {
                "id": result_msg.get("chat", {}).get("id"),
                "type": result_msg.get("chat", {}).get("type"),
            },
            "ok": True,
        }
