"""Resolve which CoverageTemplate supplies the standard (non-specialty) tab
configuration for a given policy / line of business.

Resolution order:
  1. Explicit `LineOfBusiness.coverage_template_id` assignment (admin-built
     template assigned directly to this LOB in Admin -> Lines of Business).
  2. Exact match on `CoverageTemplate.category == LineOfBusiness.name` with
     `is_default=True` (legacy name-matching fallback).
  3. The CoverageTemplate with `category IS NULL` (global default).

A CoverageTemplate is eligible as a default when `is_default=True` and
`is_active=True`. Only one CoverageTemplate may hold `is_default=True` per
category — enforced in app.api.commercial_app.coverage_templates._enforce_single_default.
"""
import models


def resolve_coverage_template(policy_id: int = None, line_of_business_name: str = None):
    """Return the default CoverageTemplate for a policy/LOB, or None if none configured."""
    lob = None
    if policy_id and not line_of_business_name:
        policy = models.PolicyTerm.query.get(policy_id)
        if policy and policy.line_of_business_rel:
            lob = policy.line_of_business_rel
            line_of_business_name = lob.name
    elif line_of_business_name:
        lob = models.LineOfBusiness.query.filter_by(name=line_of_business_name).first()

    if lob and lob.coverage_template_id:
        explicit = models.CoverageTemplate.query.filter_by(
            id=lob.coverage_template_id, is_active=True
        ).first()
        if explicit:
            return explicit

    if line_of_business_name:
        match = models.CoverageTemplate.query.filter_by(
            category=line_of_business_name, is_default=True, is_active=True
        ).first()
        if match:
            return match

    return models.CoverageTemplate.query.filter_by(
        category=None, is_default=True, is_active=True
    ).first()

