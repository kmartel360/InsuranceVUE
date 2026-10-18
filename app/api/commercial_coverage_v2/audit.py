"""Admin audit: commercial Policies that have no v2 CommercialPolicyCoverage record yet.

Used by the admin 'Commercial Coverage Gaps' page to track v2 migration/cutover
progress — the legacy CommercialCoverage table (Policy.has_commercial_coverage)
is intentionally not considered here.
"""
from flask import jsonify, request
from sqlalchemy import exists, or_
from app.api.commercial_coverage_v2 import commercial_coverage_v2_bp
from app.api.utils import require_admin
import models


@commercial_coverage_v2_bp.route("/audit/missing-coverage", methods=["GET"])
def get_policies_missing_coverage():
    """Commercial policies (by LineOfBusiness.coverage_type or name heuristic)
    with no linked CommercialPolicyCoverage row.

    Query params: page (default 1), per_page (default 25, max 200).
    """
    err = require_admin()
    if err:
        return err

    page = max(1, request.args.get('page', 1, type=int))
    per_page = min(200, max(1, request.args.get('per_page', 25, type=int)))

    has_coverage_v2 = (
        models.CommercialPolicyCoverage.query
        .filter(models.CommercialPolicyCoverage.policy_id == models.PolicyTerm.id)
        .exists()
    )

    query = (
        models.PolicyTerm.query
        .join(models.LineOfBusiness, models.PolicyTerm.line_of_business_id == models.LineOfBusiness.id)
        .filter(
            or_(
                models.LineOfBusiness.coverage_type == 'commercial',
                models.LineOfBusiness.name.ilike('%commercial%'),
                models.LineOfBusiness.name.ilike('%liability%'),
            ),
            ~has_coverage_v2,
        )
        .order_by(models.PolicyTerm.created_at.desc())
    )

    total = query.count()
    policies = query.offset((page - 1) * per_page).limit(per_page).all()

    account_codes = {p.client_customer_code for p in policies if p.client_customer_code}
    accounts = {
        a.customer_code: a.name
        for a in models.Account.query.filter(models.Account.customer_code.in_(account_codes)).all()
    } if account_codes else {}

    results = [{
        'id': p.id,
        'policy_number': p.policy_number,
        'client_customer_code': p.client_customer_code,
        'client_name': accounts.get(p.client_customer_code),
        'line_of_business': p.line_of_business_rel.name if p.line_of_business_rel else None,
        'insurance_company': p.insurance_company_rel.name if p.insurance_company_rel else None,
        'policy_status': p.policy_status,
        'term_type': p.term_type,
        'start_date': p.start_date.isoformat() if p.start_date else None,
        'expiry_date': p.expiry_date.isoformat() if p.expiry_date else None,
        'premium': float(p.premium) if p.premium is not None else None,
    } for p in policies]

    return jsonify({
        'success': True,
        'data': {
            'policies': results,
            'total': total,
            'page': page,
            'per_page': per_page,
        },
    })
