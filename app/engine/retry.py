"""Retry logic with configurable backoff strategies."""

from __future__ import annotations

import asyncio
import logging
import random
from typing import Any, Callable, Coroutine

from app.models.workflow import RetryConfig

logger = logging.getLogger(__name__)


def _compute_delay(attempt: int, config: RetryConfig) -> float:
    """Return the sleep duration (in seconds) for the given *attempt*.

    A small random jitter (0 -- 25 % of computed delay) is added to avoid
    thundering-herd scenarios.
    """
    base = config.base_delay

    if config.backoff == "exponential":
        delay = base * (2 ** (attempt - 1))
    elif config.backoff == "linear":
        delay = base * attempt
    else:  # fixed
        delay = base

    jitter = delay * random.uniform(0, 0.25)
    return delay + jitter


async def with_retry(
    func: Callable[..., Coroutine[Any, Any, Any]],
    retry_config: RetryConfig,
    *args: Any,
    on_retry: Callable[[int, Exception], Any] | None = None,
    **kwargs: Any,
) -> Any:
    """Execute *func* up to ``retry_config.max_attempts`` times.

    Parameters
    ----------
    func:
        An async callable to invoke.
    retry_config:
        Backoff and attempt configuration.
    on_retry:
        Optional callback invoked **before** each retry sleep.  Receives the
        upcoming attempt number and the exception that triggered the retry.
    *args / **kwargs:
        Forwarded to *func*.

    Returns
    -------
    Any
        The return value of *func* on the first successful call.

    Raises
    ------
    Exception
        Re-raises the last exception when all attempts are exhausted.
    """
    last_exc: Exception | None = None

    for attempt in range(1, retry_config.max_attempts + 1):
        try:
            return await func(*args, **kwargs)
        except Exception as exc:
            last_exc = exc
            if attempt >= retry_config.max_attempts:
                logger.error(
                    "All %d retry attempts exhausted: %s",
                    retry_config.max_attempts,
                    exc,
                )
                raise

            delay = _compute_delay(attempt, retry_config)
            logger.warning(
                "Attempt %d/%d failed (%s). Retrying in %.2fs ...",
                attempt,
                retry_config.max_attempts,
                exc,
                delay,
            )

            if on_retry is not None:
                on_retry(attempt + 1, exc)

            await asyncio.sleep(delay)

    # Unreachable, but keeps type checkers happy.
    raise last_exc  # type: ignore[misc]
