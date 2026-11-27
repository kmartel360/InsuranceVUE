"""Default Gunicorn configuration for the FastAPI ASGI application.

Gunicorn automatically loads ``gunicorn.conf.py`` from the working directory
(``/app`` in Docker). Setting ``worker_class`` here ensures Gunicorn always
uses Uvicorn's ASGI worker instead of falling back to the WSGI ``sync`` worker
when a container or CLI command omits ``-k uvicorn.workers.UvicornWorker``.
"""

worker_class = "uvicorn.workers.UvicornWorker"
