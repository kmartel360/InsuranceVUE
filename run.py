"""Application runner for pure FastAPI ASGI serving."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

env_path = Path(__file__).parent / ".env"
if env_path.exists():
    load_dotenv(env_path)


def __getattr__(name: str) -> Any:
    if name == "app":
        from app.asgi import app as asgi_app

        return asgi_app
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


if __name__ == "__main__":
    import uvicorn

    from app.config import is_development_env

    debug = is_development_env()
    uvicorn.run(
        "app.asgi:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "5000")),
        reload=debug,
    )
