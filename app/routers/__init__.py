"""FastAPI routers package (Phase 2+ incremental strangler routes)."""

from fastapi import APIRouter

from .accounts import router as accounts_router
from .activities import router as activities_router
from .auth import router as auth_router
from .catalog import router as catalog_router
from .commissions import router as commissions_router
from .crm import router as crm_router
from .iam import router as iam_router
from .members import router as members_router
from .oauth import router as oauth_router
from .organizations import router as organizations_router
from .policy_rewrite import router as policy_rewrite_router
from .policy_rewrite_analytics import router as policy_rewrite_analytics_router
from .policy_rewrite_documents import router as policy_rewrite_documents_router
from .policy_rewrite_template import router as policy_rewrite_template_router
from .policy_rewrite_work_queue import router as policy_rewrite_work_queue_router
from .prospects import router as prospects_router
from .system_settings import router as system_settings_router

__all__ = [
    "accounts_router",
    "activities_router",
    "all_routers",
    "auth_router",
    "catalog_router",
    "commissions_router",
    "crm_router",
    "iam_router",
    "members_router",
    "oauth_router",
    "organizations_router",
    "policy_rewrite_analytics_router",
    "policy_rewrite_documents_router",
    "policy_rewrite_router",
    "policy_rewrite_template_router",
    "policy_rewrite_work_queue_router",
    "prospects_router",
    "system_settings_router",
]


def all_routers() -> list[APIRouter]:
    """Return every active FastAPI router to mount ahead of the Flask WSGI fallback."""
    return [
        auth_router,
        oauth_router,
        accounts_router,
        activities_router,
        catalog_router,
        commissions_router,
        crm_router,
        iam_router,
        members_router,
        organizations_router,
        policy_rewrite_router,
        policy_rewrite_analytics_router,
        policy_rewrite_documents_router,
        policy_rewrite_template_router,
        policy_rewrite_work_queue_router,
        prospects_router,
        system_settings_router,
    ]
