"""Query optimization utilities for efficient database access."""
from sqlalchemy.orm import joinedload, selectinload, subqueryload
import models


def optimize_client_query(query, include_policies=False, include_events=False):
    """
    Optimize Client query with eager loading.
    
    Args:
        query: SQLAlchemy query object for Client model
        include_policies: Whether to eager load policies
        include_events: Whether to eager load policy events
        
    Returns:
        Optimized query with eager loading applied
    """
    if include_policies:
        # Use selectinload for one-to-many relationships (more efficient than joinedload)
        # Note: AccountSchema's "policies" field serializes Account.policy_terms, not
        # Account.policies (the separate Policy anchor model).
        query = query.options(
            selectinload(models.Account.policy_terms)
            .selectinload(models.PolicyTerm.line_of_business_rel)
        )
        query = query.options(
            selectinload(models.Account.policy_terms)
            .selectinload(models.PolicyTerm.insurance_company_rel)
        )
        # Always load named insureds + member details so named_insureds_display populates
        query = query.options(
            selectinload(models.Account.policy_terms)
            .selectinload(models.PolicyTerm.policy_insureds)
            .joinedload(models.PolicyInsured.member)
        )

        if include_events:
            # Load events for each policy
            query = query.options(
                selectinload(models.Account.policy_terms)
                .selectinload(models.PolicyTerm.transactions)
            )
    
    return query


def optimize_policy_query(query, include_events=False, include_client=False):
    """
    Optimize Policy query with eager loading.
    
    Args:
        query: SQLAlchemy query object for Policy model
        include_events: Whether to eager load policy events
        include_client: Whether to eager load client
        
    Returns:
        Optimized query with eager loading applied
    """
    if include_client:
        query = query.options(joinedload(models.PolicyTerm.account_rel))
        
    if include_events:
        query = query.options(selectinload(models.PolicyTerm.transactions))
        
    # Always load related lookups
    query = query.options(joinedload(models.PolicyTerm.line_of_business_rel))
    query = query.options(joinedload(models.PolicyTerm.insurance_company_rel))
    # Always load named insureds + member details so named_insureds_display populates
    query = query.options(
        selectinload(models.PolicyTerm.policy_insureds)
        .joinedload(models.PolicyInsured.member)
    )

    return query


def load_commercial_coverage_flags(policy_terms):
    """Load coverage existence for a group of terms in one query."""
    if not policy_terms:
        return

    policy_terms = [
        term for term in policy_terms
        if '_has_commercial_coverage' not in term.__dict__
    ]
    if not policy_terms:
        return

    from sqlalchemy import select
    from app.extensions import db

    policy_ids = [term.id for term in policy_terms]
    covered_ids = set(db.session.execute(
        select(models.CommercialPolicyCoverage.policy_id)
        .where(models.CommercialPolicyCoverage.policy_id.in_(policy_ids))
        .distinct()
    ).scalars())
    for term in policy_terms:
        term._has_commercial_coverage = term.id in covered_ids
