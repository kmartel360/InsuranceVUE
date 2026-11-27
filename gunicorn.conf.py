"""Default Gunicorn configuration for the FastAPI ASGI application.

Gunicorn automatically loads ``gunicorn.conf.py`` from the working directory
(``/app`` in Docker). Setting ``worker_class`` here ensures Gunicorn always
uses Uvicorn's ASGI worker instead of falling back to the WSGI ``sync`` worker
when a container or CLI command omits ``-k uvicorn.workers.UvicornWorker``.
"""

from __future__ import annotations

import os

worker_class = "uvicorn.workers.UvicornWorker"

# Graceful drain window on SIGTERM (container restarts / deployments)
graceful_timeout = int(os.getenv("GUNICORN_GRACEFUL_TIMEOUT", "30"))
keepalive = int(os.getenv("GUNICORN_KEEPALIVE", "5"))

# Periodically recycle workers with jitter to prevent gradual memory creep
# from document generation (Pillow / pypdf / reportlab) without thundering herds.
max_requests = int(os.getenv("GUNICORN_MAX_REQUESTS", "2000"))
max_requests_jitter = int(os.getenv("GUNICORN_MAX_REQUESTS_JITTER", "200"))
