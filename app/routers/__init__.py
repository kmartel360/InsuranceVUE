"""FastAPI routers package (Phase 2+ incremental strangler routes)."""

from fastapi import APIRouter

from .accounts import router as accounts_router
from .activities import router as activities_router
from .auth import router as auth_router
from .catalog import router as catalog_router
from .commissions import router as commissions_router
from .component_library import router as component_library_router
from .coverage_builder_rewrite import router as coverage_builder_rewrite_router
from .crm import router as crm_router
from .document_templates import router as document_templates_router
from .documents import router as documents_router
from .email_templates import router as email_templates_router
from .finance import router as finance_router
from .google_calendar import router as google_calendar_router
from .google_contacts import router as google_contacts_router
from .iam import router as iam_router
from .members import router as members_router
from .oauth import router as oauth_router
from .organizations import router as organizations_router
from .policy_rewrite import router as policy_rewrite_router
from .policy_rewrite_analytics import router as policy_rewrite_analytics_router
from .policy_rewrite_cancellations import router as policy_rewrite_cancellations_router
from .policy_rewrite_changes import router as policy_rewrite_changes_router
from .policy_rewrite_corrections import router as policy_rewrite_corrections_router
from .policy_rewrite_documents import router as policy_rewrite_documents_router
from .policy_rewrite_renewals import router as policy_rewrite_renewals_router
from .policy_rewrite_template import router as policy_rewrite_template_router
from .policy_rewrite_work_queue import router as policy_rewrite_work_queue_router
from .prospects import router as prospects_router
from .social_content import router as social_content_router
from .system_settings import router as system_settings_router

__all__ = [
    "accounts_router",
    "activities_router",
    "all_routers",
    "auth_router",
    "catalog_router",
    "commissions_router",
    "component_library_router",
    "coverage_builder_rewrite_router",
    "crm_router",
    "document_templates_router",
    "documents_router",
    "email_templates_router",
    "finance_router",
    "google_calendar_router",
    "google_contacts_router",
    "iam_router",
    "members_router",
    "oauth_router",
    "organizations_router",
    "policy_rewrite_analytics_router",
    "policy_rewrite_cancellations_router",
    "policy_rewrite_changes_router",
    "policy_rewrite_corrections_router",
    "policy_rewrite_documents_router",
    "policy_rewrite_renewals_router",
    "policy_rewrite_router",
    "policy_rewrite_template_router",
    "policy_rewrite_work_queue_router",
    "prospects_router",
    "social_content_router",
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
        component_library_router,
        coverage_builder_rewrite_router,
        crm_router,
        document_templates_router,
        documents_router,
        email_templates_router,
        finance_router,
        google_calendar_router,
        google_contacts_router,
        iam_router,
        members_router,
        organizations_router,
        policy_rewrite_router,
        policy_rewrite_analytics_router,
        policy_rewrite_cancellations_router,
        policy_rewrite_changes_router,
        policy_rewrite_corrections_router,
        policy_rewrite_documents_router,
        policy_rewrite_renewals_router,
        policy_rewrite_template_router,
        policy_rewrite_work_queue_router,
        prospects_router,
        social_content_router,
        system_settings_router,
    ]
