"""Resolve which CoverageTemplate supplies the standard (non-specialty) tab
configuration for a given policy / line of business.

A CoverageTemplate is eligible as a default when `is_default=True` and
`is_active=True`. Matching is category-scoped:
  1. Exact match on `CoverageTemplate.category == LineOfBusiness.name`.
  2. Fallback to the CoverageTemplate with `category IS NULL` (global default).

Only one CoverageTemplate may hold `is_default=True` per category — enforced in
app.api.commercial_app.coverage_templates._enforce_single_default.
"""
import models


def resolve_coverage_template(policy_id: int = None, line_of_business_name: str = None):
    """Return the default CoverageTemplate for a policy/LOB, or None if none configured."""
    if policy_id and not line_of_business_name:
        policy = models.Policy.query.get(policy_id)
        if policy and policy.line_of_business_rel:
            line_of_business_name = policy.line_of_business_rel.name

    if line_of_business_name:
        match = models.CoverageTemplate.query.filter_by(
            category=line_of_business_name, is_default=True, is_active=True
        ).first()
        if match:
            return match

    return models.CoverageTemplate.query.filter_by(
        category=None, is_default=True, is_active=True
    ).first()
