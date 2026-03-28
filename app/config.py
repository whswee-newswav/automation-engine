"""Application configuration using pydantic-settings."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Central configuration loaded from environment variables and .env file."""

    app_name: str = "Automation Engine"
    log_level: str = "INFO"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Workflow storage
    workflows_dir: str = "./workflows"

    # SMTP / Email
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""

    # Integrations
    slack_default_webhook_url: str = ""
    telegram_bot_token: str = ""

    # Security
    webhook_secret: str = "change-me-in-production"

    # Execution
    execution_ttl_days: int = 7
    max_retry_attempts: int = 3
    retry_base_delay: float = 1.0

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
    }


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
