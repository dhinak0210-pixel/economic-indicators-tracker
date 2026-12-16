"""Structured logging with automatic secret redaction."""

from __future__ import annotations

import json
import logging
import os
import re
from datetime import UTC, datetime
from typing import Any

_API_KEY_PARAM_RE = re.compile(r"(api_key=)(?!%[sdfr])[^&\s\"']+", re.IGNORECASE)


class SecretRedactionFilter(logging.Filter):
    """Redact any occurrence of FRED_API_KEY or api_key query parameters from logs."""

    def __init__(self, secrets: list[str] | None = None) -> None:
        super().__init__()
        self._secrets = [s for s in (secrets or []) if s and len(s) >= 4]

    def _redact(self, text: str) -> str:
        redacted = _API_KEY_PARAM_RE.sub(r"\1***REDACTED***", text)
        env_key = os.environ.get("FRED_API_KEY", "").strip()
        for secret in [*self._secrets, env_key]:
            if secret and len(secret) >= 4 and secret in redacted:
                redacted = redacted.replace(secret, "***REDACTED***")
        return redacted

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = self._redact(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    self._redact(a) if isinstance(a, str) else a for a in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: self._redact(v) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
        return True


class JsonFormatter(logging.Formatter):
    """Emit log records as single-line JSON objects."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if hasattr(record, "extra_fields") and isinstance(record.extra_fields, dict):
            payload.update(record.extra_fields)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(
    level: int = logging.INFO,
    json_format: bool = True,
    secrets: list[str] | None = None,
) -> logging.Logger:
    """Configure root logger for the economic_tracker package."""
    logger = logging.getLogger("economic_tracker")
    logger.setLevel(level)
    logger.handlers.clear()
    logger.propagate = False

    handler = logging.StreamHandler()
    handler.setLevel(level)
    handler.addFilter(SecretRedactionFilter(secrets=secrets))
    if json_format:
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        )
    logger.addHandler(handler)
    return logger
