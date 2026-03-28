"""Email (SMTP) action connector."""

from __future__ import annotations

import logging
from email.message import EmailMessage
from typing import Any

import aiosmtplib

from app.config import get_settings
from app.connectors.base import BaseAction, ConnectorRegistry

logger = logging.getLogger(__name__)


@ConnectorRegistry.register("email")
class EmailAction(BaseAction):
    """Send an email via SMTP."""

    async def validate_config(self, config: dict[str, Any]) -> list[str]:
        errors: list[str] = []
        if not config.get("to"):
            errors.append("'to' is required")
        if not config.get("subject"):
            errors.append("'subject' is required")
        if not config.get("body"):
            errors.append("'body' is required")
        return errors

    async def execute(
        self,
        config: dict[str, Any],
        input_data: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        settings = get_settings()

        to: str = config["to"]
        subject: str = config["subject"]
        body: str = config["body"]
        html: bool = config.get("html", False)
        cc: str | None = config.get("cc")
        bcc: str | None = config.get("bcc")

        msg = EmailMessage()
        msg["From"] = settings.smtp_from_email
        msg["To"] = to
        msg["Subject"] = subject
        if cc:
            msg["Cc"] = cc

        if html:
            msg.set_content(body, subtype="html")
        else:
            msg.set_content(body)

        # Collect all recipients for the envelope.
        recipients: list[str] = [addr.strip() for addr in to.split(",")]
        if cc:
            recipients.extend(addr.strip() for addr in cc.split(","))
        if bcc:
            recipients.extend(addr.strip() for addr in bcc.split(","))

        logger.info("Sending email to %s via %s:%d", to, settings.smtp_host, settings.smtp_port)

        smtp_kwargs: dict[str, Any] = {
            "hostname": settings.smtp_host,
            "port": settings.smtp_port,
            "use_tls": settings.smtp_port == 465,
            "start_tls": settings.smtp_port != 465,
        }
        if settings.smtp_username:
            smtp_kwargs["username"] = settings.smtp_username
            smtp_kwargs["password"] = settings.smtp_password

        response = await aiosmtplib.send(
            msg,
            recipients=recipients,
            **smtp_kwargs,
        )

        # aiosmtplib.send returns a tuple of (dict_of_errors, message) or
        # similar depending on version; normalise.
        message_id = msg.get("Message-ID", "")

        return {
            "sent": True,
            "message_id": message_id,
            "recipients": recipients,
        }
