"""Structured logging configuration for Athena."""

from __future__ import annotations

import logging
import os
import sys
from typing import Any


def configure_logging(level: str | None = None) -> None:
    """Configure structured logging to stderr (MCP-safe)."""
    log_level = (level or os.environ.get("ATHENA_LOG_LEVEL", "INFO")).upper()
    logging.basicConfig(
        level=getattr(logging, log_level, logging.INFO),
        format="%(message)s",
        stream=sys.stderr,
        force=True,
    )


def log_event(logger: logging.Logger, event: str, **fields: Any) -> None:
    """Emit a single-line structured log entry."""
    parts = [f"event={event}"]
    for key, value in fields.items():
        parts.append(f"{key}={value!r}")
    logger.info(" ".join(parts))
