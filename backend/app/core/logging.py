"""
core/logging.py

Structured logging setup for production.

- JSON format in production (parseable by Datadog, CloudWatch, etc.)
- Human-readable format in development
- Request-ID injected into every log record via contextvars
- Log level controlled by settings
"""

import logging
import json
import sys
import time
from contextvars import ContextVar
from typing import Any

# Per-request correlation ID — set by the logging middleware
request_id_var: ContextVar[str] = ContextVar("request_id", default="-")


class JSONFormatter(logging.Formatter):
    """
    Emits one JSON object per log line.
    Compatible with log aggregators (Datadog, CloudWatch, Loki).
    """

    RESERVED = {"message", "timestamp", "level", "logger", "request_id"}

    def format(self, record: logging.LogRecord) -> str:
        log: dict[str, Any] = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S.%f"),
            "level":     record.levelname,
            "logger":    record.name,
            "request_id": request_id_var.get(),
            "message":   record.getMessage(),
        }

        # Attach exception info if present
        if record.exc_info:
            log["exception"] = self.formatException(record.exc_info)

        # Attach any extra fields passed via logger.info("msg", extra={...})
        for key, val in record.__dict__.items():
            if key not in logging.LogRecord.__dict__ and key not in self.RESERVED:
                log[key] = val

        return json.dumps(log, default=str)


class DevFormatter(logging.Formatter):
    """Coloured, human-readable format for local development."""

    COLOURS = {
        "DEBUG":    "\033[36m",   # cyan
        "INFO":     "\033[32m",   # green
        "WARNING":  "\033[33m",   # yellow
        "ERROR":    "\033[31m",   # red
        "CRITICAL": "\033[35m",   # magenta
    }
    RESET = "\033[0m"

    def format(self, record: logging.LogRecord) -> str:
        colour = self.COLOURS.get(record.levelname, "")
        rid = request_id_var.get()
        prefix = f"{colour}[{record.levelname}]{self.RESET} [{rid}] {record.name}: "
        return prefix + record.getMessage()


def configure_logging(debug: bool = False) -> None:
    """
    Call once at application startup.
    Sets up root logger and silences noisy third-party loggers.
    """
    level = logging.DEBUG if debug else logging.INFO
    formatter: logging.Formatter = DevFormatter() if debug else JSONFormatter()

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root = logging.getLogger()
    root.setLevel(level)
    root.handlers.clear()
    root.addHandler(handler)

    # Silence noisy libraries
    for noisy in ("uvicorn.access", "httpx", "httpcore", "openai._base_client"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    logging.getLogger("uvicorn.error").setLevel(logging.INFO)
    logging.getLogger("sqlalchemy.engine").setLevel(
        logging.INFO if debug else logging.WARNING
    )
