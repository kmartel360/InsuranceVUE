from flask import current_app, request, jsonify
from datetime import date
from app.extensions import db
from app.api.home_policy import home_policy_bp
from app.auth import get_current_user
import models


def _serialize_detail(d):
    if d is None:
        return None
    return {
        "id": d.id,
        "policy_id": d.policy_id,
        "policy_type": d.policy_type,
        "risk_address": d.risk_address,
        "risk_city": d.risk_city,
        "risk_province": d.risk_province,
        "risk_postal_code": d.risk_postal_code,
        "year_built": d.year_built,
        "construction_type": d.construction_type,
        "roof_type": d.roof_type,
        "roof_year": d.roof_year,
        "square_footage": d.square_footage,
        "num_stories": d.num_stories,
        "occupancy_type": d.occupancy_type,
        "dwelling_limit": float(d.dwelling_limit) if d.dwelling_limit is not None else None,
        "detached_structures": float(d.detached_structures) if d.detached_structures is not None else None,
        "improvements_limit": float(d.improvements_limit) if d.improvements_limit is not None else None,
        "loss_assessment": float(d.loss_assessment) if d.loss_assessment is not None else None,
        "unit_owners_protection": d.unit_owners_protection,
        "contents_limit": float(d.contents_limit) if d.contents_limit is not None else None,
        "contents_deductible": float(d.contents_deductible) if d.contents_deductible is not None else None,
        "liability_limit": float(d.liability_limit) if d.liability_limit is not None else None,
        "additional_living": float(d.additional_living) if d.additional_living is not None else None,
        "all_risk_contents": d.all_risk_contents,
        "all_peril_deductible": float(d.all_peril_deductible) if d.all_peril_deductible is not None else None,
        "mortgagee_name": d.mortgagee_name,
        "mortgagee_address": d.mortgagee_address,
        "endorsements": d.endorsements or [],
        "created_at": d.created_at.isoformat() if d.created_at else None,
        "updated_at": d.updated_at.isoformat() if d.updated_at else None,
    }


def _serialize_policy(p):
    insureds = []
    for pi in getattr(p, "policy_insureds", []) or []:
        m = pi.member
        if m:
            name = m.company_name or f"{m.first_name or ''} {m.last_name or ''}".strip()
            insureds.append({"id": pi.id, "member_id": m.id, "name": name, "role": pi.role})
    return {
        "id": p.id,
        "policy_number": p.policy_number,
        "policy_status": p.policy_status,
        "issued_at": p.issued_at.isoformat() if p.issued_at else None,
        "insurance_company": p.insurance_company_rel.name if p.insurance_company_rel else None,
        "insurance_company_id": p.insurance_company_id,
        "line_of_business": p.line_of_business_rel.name if p.line_of_business_rel else None,
        "start_date": p.start_date.isoformat() if p.start_date else None,
        "expiry_date": p.expiry_date.isoformat() if p.expiry_date else None,
        "premium": float(p.latest_premium or p.premium) if (p.latest_premium or p.premium) else None,
        "client_customer_code": p.client_customer_code,
        "policy_insureds": insureds,
        "commission_agreement_id": p.commission_agreement_id,
    }


@home_policy_bp.route("/<int:policy_id>", methods=["GET"])
def get_home_policy(policy_id):
    p = (
        models.PolicyTerm.query
        .options(
            db.joinedload(models.PolicyTerm.policy_insureds).joinedload(models.PolicyInsured.member),
            db.joinedload(models.PolicyTerm.insurance_company_rel),
            db.joinedload(models.PolicyTerm.line_of_business_rel),
        )
        .get_or_404(policy_id)
    )
    detail = models.HomePolicyDetail.query.filter_by(policy_id=policy_id).first()
    return jsonify({"success": True, "data": {
        "policy": _serialize_policy(p),
        "detail": _serialize_detail(detail),
    }})


@home_policy_bp.route("/<int:policy_id>", methods=["PUT"])
def upsert_home_policy(policy_id):
    models.PolicyTerm.query.get_or_404(policy_id)
    data = request.get_json() or {}

    detail = models.HomePolicyDetail.query.filter_by(policy_id=policy_id).first()
    if detail is None:
        detail = models.HomePolicyDetail(policy_id=policy_id)
        db.session.add(detail)

    scalar_fields = (
        "policy_type", "risk_address", "risk_city", "risk_province", "risk_postal_code",
        "year_built", "construction_type", "roof_type", "roof_year", "square_footage",
        "num_stories", "occupancy_type", "dwelling_limit", "detached_structures",
        "improvements_limit", "loss_assessment", "unit_owners_protection",
        "contents_limit", "contents_deductible", "liability_limit", "additional_living",
        "all_risk_contents", "all_peril_deductible", "mortgagee_name", "mortgagee_address",
    )
    for field in scalar_fields:
        if field in data:
            setattr(detail, field, data[field])

    if "endorsements" in data:
        detail.endorsements = data["endorsements"]

    db.session.commit()
    return jsonify({"success": True, "data": _serialize_detail(detail)})


@home_policy_bp.route("/<int:policy_id>/bind", methods=["POST"])
def bind_quote(policy_id):
    """Convert a quote Policy into an active issued policy."""
    p = models.PolicyTerm.query.options(
        db.joinedload(models.PolicyTerm.insurance_company_rel),
        db.joinedload(models.PolicyTerm.line_of_business_rel),
    ).get_or_404(policy_id)

    if p.issued_at is not None:
        return jsonify({"success": False, "error": "Policy is not a quote"}), 400

    data = request.get_json() or {}
    current_user = get_current_user()

    for field in ("insurance_company_id", "line_of_business_id",
                  "commission_agreement_id", "billing_type"):
        if data.get(field) is not None:
            setattr(p, field, data[field])

    for date_field in ("start_date", "expiry_date"):
        if data.get(date_field):
            setattr(p, date_field, date.fromisoformat(data[date_field]))

    if data.get("premium") is not None:
        p.premium = data["premium"]
        p.latest_premium = data["premium"]

    for mid in (data.get("named_insured_ids") or []):
        if not models.PolicyInsured.query.filter_by(
            policy_id=p.id, member_id=mid
        ).first():
            db.session.add(models.PolicyInsured(
                policy_id=p.id, member_id=mid, role="named_insured"
            ))

    db.session.flush()

    from app.services.policy.policy_lifecycle_service import (
        PolicyLifecycleService, PolicyLifecycleError,
    )
    try:
        PolicyLifecycleService.issue(p, data, current_user)
    except PolicyLifecycleError as exc:
        db.session.rollback()
        current_app.logger.warning("bind_quote policy=%s lifecycle error: %s", policy_id, exc)
        return jsonify({"success": False, "error": str(exc)}), 400
    except Exception:
        db.session.rollback()
        current_app.logger.exception("bind_quote policy=%s unexpected error", policy_id)
        return jsonify({"success": False, "error": "An unexpected error occurred while issuing the policy"}), 500

    db.session.commit()
    return jsonify({"success": True, "data": _serialize_policy(p)})
