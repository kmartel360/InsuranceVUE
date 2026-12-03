"""Unified structlog + stdlib logging configuration for Flask and FastAPI."""

from __future__ import annotations

import logging
import os
import sys
from collections.abc import MutableMapping
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

import structlog

from .context import (
    branch_id_var,
    brokerage_id_var,
    request_id_var,
    request_method_var,
    request_path_var,
    user_id_var,
)
from .redaction import redact_processor

_HANDLER_TAG = "_insure_observability_handler"
_NOISY_LOGGERS = ("urllib3", "httpx", "httpcore", "httpx2", "httpcore2", "watchfiles", "pdfminer", "PIL")


def _inject_request_context(
    _logger: Any,
    _method_name: str,
    event_dict: MutableMapping[str, Any],
) -> MutableMapping[str, Any]:
    """Attach active request correlation and tenant fields to both structlog and stdlib records."""
    request_id = request_id_var.get()
    if request_id is not None:
        event_dict.setdefault("request_id", request_id)
    user_id = user_id_var.get()
    if user_id is not None:
        event_dict.setdefault("user_id", user_id)
    brokerage_id = brokerage_id_var.get()
    if brokerage_id is not None:
        event_dict.setdefault("brokerage_id", brokerage_id)
    branch_id = branch_id_var.get()
    if branch_id is not None:
        event_dict.setdefault("branch_id", branch_id)
    method = request_method_var.get()
    if method is not None:
        event_dict.setdefault("method", method)
    path = request_path_var.get()
    if path is not None:
        event_dict.setdefault("path", path)
    return event_dict


def _should_log_to_file(instance_path: str | Path | None) -> bool:
    """Avoid multiprocess-unsafe RotatingFileHandler in production/Gunicorn containers."""
    if instance_path is None:
        return False
    explicit = os.getenv("LOG_TO_FILE", "").strip().lower()
    if explicit in ("0", "false", "no"):
        return False
    if explicit in ("1", "true", "yes"):
        return True
    if "gunicorn" in os.getenv("SERVER_SOFTWARE", "").lower():
        return False
    from app.config import is_development_env

    return is_development_env()


def _use_json_logs(explicit: bool | None) -> bool:
    if explicit is not None:
        return explicit
    fmt = os.getenv("LOG_FORMAT", "").strip().lower()
    if fmt == "json":
        return True
    if fmt == "console":
        return False
    from app.config import is_development_env

    return not is_development_env()


_LEADING_KEYS = (
    "timestamp",
    "level",
    "logger",
    "request_id",
    "user_id",
    "brokerage_id",
    "branch_id",
    "method",
    "path",
    "event",
)
_TRAILING_KEYS = ("stack", "exception")


def _order_log_fields(
    _logger: Any,
    _method_name: str,
    event_dict: MutableMapping[str, Any],
) -> MutableMapping[str, Any]:
    """Place ``timestamp`` and core metadata at the start of every rendered log line."""
    ordered: dict[str, Any] = {}
    for key in _LEADING_KEYS:
        if key in event_dict:
            ordered[key] = event_dict[key]
    for key, value in event_dict.items():
        if key not in ordered and key not in _TRAILING_KEYS:
            ordered[key] = value
    for key in _TRAILING_KEYS:
        if key in event_dict:
            ordered[key] = event_dict[key]
    return ordered


def _shared_processors() -> list[Any]:
    return [
        structlog.contextvars.merge_contextvars,
        _inject_request_context,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        redact_processor,
    ]


def configure_logging(
    *,
    log_level: str = "INFO",
    instance_path: str | Path | None = None,
    json_logs: bool | None = None,
) -> None:
    """Configure root stdlib logging and structlog idempotently.

    Preserves non-observability handlers (such as pytest's ``caplog`` handler)
    while replacing prior observability handlers so repeated ``create_app()``
    invocations never duplicate output.
    """
    level_num = getattr(logging, log_level.upper(), logging.INFO)
    use_json = _use_json_logs(json_logs)
    shared = _shared_processors()

    structlog.configure(
        processors=[
            *shared,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    console_renderer: Any = (
        structlog.processors.JSONRenderer()
        if use_json
        else structlog.dev.ConsoleRenderer(colors=sys.stderr.isatty())
    )
    file_renderer: Any = structlog.processors.JSONRenderer()

    stream_formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            _order_log_fields,
            console_renderer,
        ],
    )
    file_formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            _order_log_fields,
            file_renderer,
        ],
    )

    root = logging.getLogger()
    root.setLevel(level_num)
    for existing in list(root.handlers):
        if getattr(existing, _HANDLER_TAG, False):
            root.removeHandler(existing)
            existing.close()

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(stream_formatter)
    stream_handler.setLevel(level_num)
    setattr(stream_handler, _HANDLER_TAG, True)
    root.addHandler(stream_handler)

    if instance_path is not None and _should_log_to_file(instance_path):
        log_dir = Path(instance_path) / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_dir / "app.log",
            maxBytes=2 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setFormatter(file_formatter)
        file_handler.setLevel(level_num)
        setattr(file_handler, _HANDLER_TAG, True)
        root.addHandler(file_handler)

    # Clear duplicate server handlers before propagating errors into the unified JSON pipeline.
    for server_logger_name in ("gunicorn.error", "uvicorn.error"):
        server_logger = logging.getLogger(server_logger_name)
        server_logger.handlers.clear()
        server_logger.propagate = True

    # Silence plain-text server access loggers; gateway_guards emits structured JSON http.request logs.
    for access_logger_name in ("gunicorn.access", "uvicorn.access"):
        access_logger = logging.getLogger(access_logger_name)
        access_logger.handlers.clear()
        access_logger.propagate = False

    for noisy in _NOISY_LOGGERS:
        logging.getLogger(noisy).setLevel(max(level_num, logging.WARNING))


def get_logger(name: str | None = None) -> structlog.stdlib.BoundLogger:
    """Return a structured logger bound to ``name``."""
    return structlog.stdlib.get_logger(name)
