"""Structured logging with automatic secret redaction."""

import logging
import sys

from app.core.security import redact_secrets


class RedactingFormatter(logging.Formatter):
    """Formatter that masks API keys and bearer tokens before emitting log lines."""

    def format(self, record: logging.LogRecord) -> str:
        formatted = super().format(record)
        return redact_secrets(formatted)


def configure_logging(level: int = logging.INFO) -> None:
    """Configure root logger with secret-redacting formatter."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        RedactingFormatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    )
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)
