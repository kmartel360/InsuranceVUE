"""Shared exception type for reference catalogue domain services."""

from __future__ import annotations


class CatalogError(Exception):
    """Typed domain failure carrying an HTTP status code and optional message."""

    def __init__(self, message: str, status_code: int = 400, *, error: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error = error or message
