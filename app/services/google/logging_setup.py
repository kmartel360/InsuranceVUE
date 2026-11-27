"""Diagnostic logger for Google OAuth flows (Sign-In + Calendar/Contacts).

Routes through the unified ``app.observability`` redacted logging pipeline so
Google OAuth diagnostics inherit request correlation (``request_id``/``user_id``)
and automatic secret redaction without a multiprocess-unsafe raw file handler.
"""

from __future__ import annotations

import logging
import os

_LOGGER_NAME = "google_auth"


def get_google_auth_logger() -> logging.Logger:
    """Return the ``google_auth`` stdlib logger attached to the unified redacted pipeline."""
    logger = logging.getLogger(_LOGGER_NAME)
    debug_enabled = os.getenv("GOOGLE_AUTH_DEBUG", "").strip().lower() in ("1", "true", "yes")
    logger.setLevel(logging.DEBUG if debug_enabled else logging.INFO)
    logger.propagate = True
    return logger
