"""FastAPI routers package (Phase 2+ incremental strangler routes)."""

from fastapi import APIRouter

from .auth import router as auth_router
from .catalog import router as catalog_router
from .iam import router as iam_router
from .oauth import router as oauth_router
from .policy_rewrite_analytics import router as policy_rewrite_analytics_router

__all__ = [
    "all_routers",
    "auth_router",
    "catalog_router",
    "iam_router",
    "oauth_router",
    "policy_rewrite_analytics_router",
]


def all_routers() -> list[APIRouter]:
    """Return every active FastAPI router to mount ahead of the Flask WSGI fallback."""
    return [
        auth_router,
        oauth_router,
        catalog_router,
        iam_router,
        policy_rewrite_analytics_router,
    ]
