"""Structured JSON logging without exposing raw sensitive transcript content."""

import json
import logging
from datetime import UTC, datetime
from typing import Any


class StructuredJsonFormatter(logging.Formatter):
    """Formats log records as single-line JSON with WatchTower observability fields."""

    _ALLOWED_FIELDS = (
        "call_id",
        "run_id",
        "scenario_id",
        "engine_id",
        "policy_id",
        "severity",
        "processing_duration_ms",
        "outcome",
    )

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for field in self._ALLOWED_FIELDS:
            val = getattr(record, field, None)
            if val is not None:
                payload[field] = val
        return json.dumps(payload, default=str)


def get_structured_logger(name: str = "watchtower") -> logging.Logger:
    """Return a logger configured with StructuredJsonFormatter."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(StructuredJsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger
