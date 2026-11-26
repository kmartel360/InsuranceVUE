"""Typed CRM service package (Global Search, Dashboard Card Stats, Additional Interests, Referrals, etc.)."""

from .activity_service import (
    bulk_close_activities,
    bulk_open_activities,
    create_activity,
    delete_activity,
    export_activities_ics,
    get_activity,
    get_activity_statistics,
    list_activities,
    update_activity,
)
from .additional_interest_service import (
    CrmServiceError,
    create_additional_interest,
    delete_additional_interest,
    get_additional_interest,
    list_additional_interests,
    update_additional_interest,
)
from .dashboard_service import get_dashboard_card_stats
from .referral_service import (
    create_referral,
    delete_referral,
    get_referral,
    list_referrals,
    update_referral,
)
from .search_service import run_global_search

__all__ = [
    "CrmServiceError",
    "bulk_close_activities",
    "bulk_open_activities",
    "create_activity",
    "create_additional_interest",
    "create_referral",
    "delete_activity",
    "delete_additional_interest",
    "delete_referral",
    "export_activities_ics",
    "get_activity",
    "get_activity_statistics",
    "get_additional_interest",
    "get_dashboard_card_stats",
    "get_referral",
    "list_activities",
    "list_additional_interests",
    "list_referrals",
    "run_global_search",
    "update_activity",
    "update_additional_interest",
    "update_referral",
]
