"""Application runner & backwards-compatible WSGI/ASGI entrypoint.

- Running ``python run.py`` starts Uvicorn serving ``app.asgi:app`` (FastAPI front
  door + mounted Flask fallback).
- Legacy WSGI commands like ``gunicorn ... run:app`` receive an ``ASGIMiddleware``
  adapter wrapping ``app.asgi:app`` so FastAPI routes (``/api/auth/*``,
  ``/api/users/*``, ``/api/iam/*``, etc.) continue to work even if a deployment
  override hasn't switched to ``gunicorn -k uvicorn.workers.UvicornWorker app.asgi:app`` yet.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

env_path = Path(__file__).parent / ".env"
if env_path.exists():
    load_dotenv(env_path)

_cached_wsgi_app: Any = None


def __getattr__(name: str) -> Any:
    global _cached_wsgi_app
    if name == "app":
        if _cached_wsgi_app is None:
            from a2wsgi import ASGIMiddleware

            from app.asgi import create_asgi_app

            _cached_wsgi_app = ASGIMiddleware(create_asgi_app())
        return _cached_wsgi_app
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


if __name__ == "__main__":
    import uvicorn

    debug = os.getenv("FLASK_ENV", "production") == "development"
    uvicorn.run(
        "app.asgi:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "5000")),
        reload=debug,
    )
