"""FastAPI routers package (Phase 2+ incremental strangler routes)."""

from fastapi import APIRouter

from .policy_rewrite_analytics import router as policy_rewrite_analytics_router

__all__ = [
    "all_routers",
    "policy_rewrite_analytics_router",
]


def all_routers() -> list[APIRouter]:
    """Return every active FastAPI router to mount ahead of the Flask WSGI fallback."""
    return [
        policy_rewrite_analytics_router,
    ]
