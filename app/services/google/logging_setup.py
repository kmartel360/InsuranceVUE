"""Dedicated diagnostic logger for Google OAuth flows (Sign-In + Calendar/Contacts).

Writes full DEBUG-level detail — including stack traces — to
instance/logs/google_auth.log, independent of the app-wide LOG_LEVEL (which
defaults to WARNING and would otherwise hide most of this). Use this whenever
diagnosing connection/token-exchange issues in the Google auth flow.
"""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from flask import current_app

_LOGGER_NAME = 'google_auth'
_configured_app_ids: set[int] = set()


def get_google_auth_logger() -> logging.Logger:
    """Return the 'google_auth' logger, attaching its rotating file handler
    (instance/logs/google_auth.log) on first use per running app instance."""
    logger = logging.getLogger(_LOGGER_NAME)

    app = current_app._get_current_object() if current_app else None
    if app is None or id(app) in _configured_app_ids:
        return logger

    log_dir = Path(app.instance_path) / 'logs'
    log_dir.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(
        '%(asctime)s [%(levelname)s] %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S',
    )
    file_handler = RotatingFileHandler(
        log_dir / 'google_auth.log',
        maxBytes=2 * 1024 * 1024,  # 2 MB per file
        backupCount=5,
        encoding='utf-8',
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(logging.DEBUG)

    logger.addHandler(file_handler)
    logger.setLevel(logging.DEBUG)
    logger.propagate = True  # also still bubbles up to the main app.log

    _configured_app_ids.add(id(app))
    logger.info('Google auth diagnostic logging initialised → %s/google_auth.log', log_dir)
    return logger
