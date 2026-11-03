from datetime import date, datetime
from flask import request, jsonify, abort
from marshmallow import ValidationError
from app.extensions import db
from app.api.home_policy import home_policy_bp
from app.api.schemas import HomePolicyCreateSchema, HomePolicyUpdateSchema, PolicyInsuredReplacementSchema
from app.api.utils import apply_home_policy_visibility, home_policy_in_scope, policy_in_scope, scoped_to
from app.auth import get_current_user
from app.utils.optimistic_locking import (
    check_version, increment_version, required_version, version_conflict_response,
    VersionMismatchError,
)
import models

_create_schema = HomePolicyCreateSchema()
_update_schema = HomePolicyUpdateSchema()

# Once a HomePolicy is bound (policy_status != 'quote'), its linked PolicyTerm
# becomes the lifecycle/financial source of truth (issue/cancel/reinstate/renew
# all live there and mirror status back via PolicyEventHandler._sync_home_policy_status).
# These fields must not be edited directly on the HomePolicy afterward — doing so
# would let the two records drift (mirrors Auto Policy's Finding #3 fix). Use the
# main Policy's own update/lifecycle-action routes instead.
_LOCKED_AFTER_BIND = (
    "policy_number", "insurance_company_id", "start_date", "expiry_date",
    "premium", "policy_status", "client_customer_code", "linked_policy_id",
)


def _resolve_branch_id(current_user):
    """Resolve the branch to stamp on a new/bound HomePolicy from the writing
    user's own branch_id, falling back to their active UserCommissionAgreement
    (mirrors app/api/auto_policy/policies.py:_resolve_branch_id)."""
    if not current_user:
        return None
    branch_id = current_user.branch_id
    if not branch_id:
        uca = models.UserCommissionAgreement.query.filter_by(
            user_id=current_user.id, is_active=True
        ).order_by(models.UserCommissionAgreement.id.desc()).first()
        if uca:
            branch_id = uca.branch_id
    return branch_id


def _serialize_detail(d):
    if d is None:
        return None
    return {
        "id": d.id,
        "home_policy_id": d.home_policy_id,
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


def _serialize_policy(p, include_detail=False):
    data = {
        "id": p.id,
        "policy_number": p.policy_number,
        "insured_name": p.insured_name,
        "insurer_name": p.insurer_name,
        "insurance_company_id": p.insurance_company_id,
        "broker_name": p.broker_name,
        "broker_branch": p.broker_branch,
        "start_date": p.start_date.isoformat() if p.start_date else None,
        "expiry_date": p.expiry_date.isoformat() if p.expiry_date else None,
        "premium": float(p.premium) if p.premium is not None else None,
        "policy_status": p.policy_status,
        "notes": p.notes,
        "linked_policy_id": p.linked_policy_id,
        "client_customer_code": p.client_customer_code,
        "branch_id": p.branch_id,
        "version": p.version,
        "created_at": p.created_at.isoformat() if p.created_at else None,
        "updated_at": p.updated_at.isoformat() if p.updated_at else None,
    }
    if include_detail:
        detail = models.HomePolicyDetail.query.filter_by(home_policy_id=p.id).first()
        data["detail"] = _serialize_detail(detail)
    return data


@home_policy_bp.route("/", methods=["GET"])
def list_policies():
    status = request.args.get("status")
    search = request.args.get("search", "").strip()
    page = int(request.args.get("page", 1))
    per_page = min(int(request.args.get("per_page", 25)), 500)

    q = apply_home_policy_visibility(models.HomePolicy.query, get_current_user())
    if status:
        q = q.filter_by(policy_status=status)
    customer_code = request.args.get("customer_code")
    if customer_code:
        q = q.filter_by(client_customer_code=customer_code)
    if search:
        like = f"%{search}%"
        q = q.filter(
            models.HomePolicy.policy_number.ilike(like) |
            models.HomePolicy.insured_name.ilike(like)
        )
    q = q.order_by(models.HomePolicy.updated_at.desc())
    total = q.count()
    items = q.offset((page - 1) * per_page).limit(per_page).all()
    return jsonify({"success": True, "data": [_serialize_policy(p) for p in items], "total": total, "page": page})


@home_policy_bp.route("/convert-legacy/<int:policy_id>", methods=["POST"])
def convert_legacy_policy(policy_id):
    """Ensure a Policy has a linked HomePolicy stub in this module, creating one
    on-demand if it doesn't exist yet. Idempotent. Mirrors
    app/api/auto_policy/policies.py:convert_legacy_policy (name kept for frontend
    pattern consistency — Home has no separate legacy JSON-blob table to migrate
    from, this just backfills the HomePolicy shell for an existing PolicyTerm)."""
    policy_term = models.PolicyTerm.query.get_or_404(policy_id)
    if not policy_in_scope(get_current_user(), policy_term):
        abort(404)

    home_policy = models.HomePolicy.query.filter_by(linked_policy_id=policy_id).first()
    if not home_policy:
        client = models.Account.query.filter_by(customer_code=policy_term.client_customer_code).first()
        insured_name = (client.name if client else None) or policy_term.client_customer_code
        home_policy = models.HomePolicy(
            policy_number=policy_term.policy_number,
            insured_name=insured_name,
            insurance_company_id=policy_term.insurance_company_id,
            start_date=policy_term.start_date,
            expiry_date=policy_term.expiry_date,
            premium=policy_term.latest_premium if policy_term.latest_premium is not None else policy_term.premium,
            client_customer_code=policy_term.client_customer_code,
            linked_policy_id=policy_term.id,
            policy_status="active" if policy_term.issued_at is not None else "quote",
            branch_id=policy_term.branch_id,
        )
        db.session.add(home_policy)
        db.session.flush()
        policy_term.home_policy_id = home_policy.id
        db.session.commit()

    return jsonify({"success": True, "data": _serialize_policy(home_policy, include_detail=True)})


@home_policy_bp.route("/", methods=["POST"])
def create_policy():
    try:
        data = _create_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({"success": False, "error": "Validation failed", "details": err.messages}), 422

    p = models.HomePolicy(
        policy_number=data["policy_number"].strip(),
        insured_name=data["insured_name"].strip(),
        insurer_name=(data["insurer_name"] or "").strip() or None,
        insurance_company_id=data["insurance_company_id"],
        broker_name=(data["broker_name"] or "").strip() or None,
        broker_branch=(data["broker_branch"] or "").strip() or None,
        start_date=data["start_date"],
        expiry_date=data["expiry_date"],
        premium=data["premium"],
        policy_status=data["policy_status"],
        notes=data["notes"],
        linked_policy_id=data["linked_policy_id"],
        client_customer_code=data["client_customer_code"],
        branch_id=_resolve_branch_id(get_current_user()),
    )
    db.session.add(p)
    db.session.commit()
    return jsonify({"success": True, "data": _serialize_policy(p)}), 201


@home_policy_bp.route("/<int:policy_id>", methods=["GET"])
@scoped_to(models.HomePolicy, home_policy_in_scope, param='policy_id', target='policy')
def get_policy(policy):
    return jsonify({"success": True, "data": _serialize_policy(policy, include_detail=True)})


@home_policy_bp.route("/by-policy/<int:policy_id>", methods=["GET"])
def get_by_linked_policy(policy_id):
    """Return the HomePolicy linked to a main Policy record, or null if none."""
    p = models.HomePolicy.query.filter_by(linked_policy_id=policy_id).first()
    if p and not home_policy_in_scope(get_current_user(), p):
        abort(404)
    return jsonify({"success": True, "data": _serialize_policy(p) if p else None})


@home_policy_bp.route("/<int:policy_id>", methods=["PUT"])
@scoped_to(models.HomePolicy, home_policy_in_scope, param='policy_id', target='policy')
def update_policy(policy):
    """Update HomePolicy quote-shell fields AND/OR the HomePolicyDetail coverage
    fields in a single call — mirrors the old upsert_home_policy() behaviour for
    the detail sub-fields (payload may include both shapes at once, since the
    frontend's single coverage-edit form historically submitted them together)."""
    p = policy
    data = request.get_json() or {}
    try:
        validated = _update_schema.load(data)
    except ValidationError as err:
        return jsonify({"success": False, "error": "Validation failed", "details": err.messages}), 422

    if validated.get("version") is not None:
        try:
            check_version(p, validated["version"])
        except VersionMismatchError as e:
            return jsonify({
                "success": False,
                "error": "Version conflict",
                "message": "Policy was modified by another user",
                "current_version": e.current_version,
                "provided_version": e.provided_version,
            }), 409

    if p.policy_status != "quote":
        locked_attempted = [f for f in _LOCKED_AFTER_BIND if f in validated]
        if locked_attempted:
            return jsonify({
                "success": False,
                "error": "Field locked",
                "message": (
                    "This policy is bound — " + ", ".join(locked_attempted) +
                    " must be updated on the linked policy instead (via its lifecycle "
                    "actions), not directly on the HomePolicy record."
                ),
            }), 400

    shell_fields = ("policy_number", "insured_name", "insurer_name", "insurance_company_id", "broker_name", "broker_branch",
                    "start_date", "expiry_date", "premium", "policy_status", "notes", "linked_policy_id", "client_customer_code")
    for f in shell_fields:
        if f in validated:
            setattr(p, f, validated[f])
    p.updated_at = datetime.utcnow()
    increment_version(p)
    db.session.commit()
    return jsonify({"success": True, "data": _serialize_policy(p)})


@home_policy_bp.route("/<int:policy_id>/detail", methods=["PUT"])
@scoped_to(models.HomePolicy, home_policy_in_scope, param='policy_id', target='policy')
def upsert_home_policy_detail(policy):
    """Direct update of the HomePolicyDetail coverage fields without creating a
    change log — used for initial data entry on a quote that has no detail yet
    (mirrors app/api/auto_policy/policies.py:update_assets)."""
    data = request.get_json() or {}

    detail = models.HomePolicyDetail.query.filter_by(home_policy_id=policy.id).first()
    if detail is None:
        detail = models.HomePolicyDetail(home_policy_id=policy.id)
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
@scoped_to(models.HomePolicy, home_policy_in_scope, param='policy_id', target='policy')
def bind_quote(policy):
    """Convert a quote HomePolicy into an active bound policy.

    Creates the linked main Policy record (if none exists), then runs the
    NBS issue lifecycle to stamp issued_at, create the NBS event, and
    calculate commission. The HomePolicy status is set to 'active'.
    Mirrors app/api/auto_policy/policies.py:bind_quote exactly.
    """
    home_p = policy
    data = request.get_json() or {}
    try:
        expected_version = required_version(data)
        if home_p.linked_policy_id:
            main_policy = (
                models.PolicyTerm.query.filter_by(id=home_p.linked_policy_id)
                .populate_existing().with_for_update().first_or_404()
            )
            from app.services.policy import history_service
            history_service.lock_term(main_policy)
            check_version(main_policy, expected_version)
            home_p = (
                models.HomePolicy.query.filter_by(id=home_p.id)
                .populate_existing().with_for_update().first_or_404()
            )
            if home_p.linked_policy_id != main_policy.id:
                db.session.rollback()
                return jsonify({
                    "success": False, "error": "Policy changed",
                    "message": "Reload the quote before binding.",
                }), 409
        else:
            home_p = (
                models.HomePolicy.query.filter_by(id=home_p.id)
                .populate_existing().with_for_update().first_or_404()
            )
            if home_p.linked_policy_id:
                db.session.rollback()
                return jsonify({
                    "success": False, "error": "Policy changed",
                    "message": "Reload the quote before binding.",
                }), 409
            check_version(home_p, expected_version)
    except ValidationError as err:
        db.session.rollback()
        return jsonify({"success": False, "error": "Validation failed", "details": err.messages}), 422
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)

    if home_p.policy_status != "quote":
        return jsonify({"success": False, "error": "Policy is not a quote"}), 400

    current_user = get_current_user()
    insured_ids = None
    if "named_insured_ids" in data:
        try:
            insured_ids = PolicyInsuredReplacementSchema().load({
                "member_ids": data["named_insured_ids"],
            })["member_ids"]
        except ValidationError as err:
            return jsonify({"success": False, "error": "Validation failed", "details": err.messages}), 422

    main_policy = (
        models.PolicyTerm.query.get(home_p.linked_policy_id)
        if home_p.linked_policy_id else None
    )

    if not main_policy:
        branch_id = _resolve_branch_id(current_user)
        writing_user_id = current_user.id if current_user else None

        start_date = date.fromisoformat(data["start_date"]) if data.get("start_date") else home_p.start_date
        expiry_date = date.fromisoformat(data["expiry_date"]) if data.get("expiry_date") else home_p.expiry_date
        premium = data.get("premium") if data.get("premium") is not None else home_p.premium

        main_policy = models.PolicyTerm(
            client_customer_code=home_p.client_customer_code,
            policy_number=home_p.policy_number,
            policy_status="pending",
            insurance_company_id=data.get("insurance_company_id") or home_p.insurance_company_id,
            line_of_business_id=data.get("line_of_business_id"),
            commission_agreement_id=data.get("commission_agreement_id"),
            premium=premium,
            latest_premium=premium,
            start_date=start_date,
            expiry_date=expiry_date,
            billing_type=data.get("billing_type", "company_bill"),
            term_type="NBS",
            branch_id=branch_id,
            writing_user_id=writing_user_id,
            # Link back to the HomePolicy so the auto-create guard skips
            home_policy_id=home_p.id,
        )
        models.Policy.create_for_new_term(main_policy)  # adds+flushes main_policy.id too
        home_p.linked_policy_id = main_policy.id
        if not home_p.branch_id:
            home_p.branch_id = branch_id
        db.session.flush()
    else:
        if not home_p.branch_id and main_policy.branch_id:
            home_p.branch_id = main_policy.branch_id
        for field in ("insurance_company_id", "line_of_business_id", "commission_agreement_id", "billing_type"):
            if data.get(field) is not None:
                setattr(main_policy, field, data[field])
        if data.get("premium") is not None:
            main_policy.premium = data["premium"]
            main_policy.latest_premium = data["premium"]
        db.session.flush()

    if insured_ids is not None:
        from app.services.policy.policy_insured_service import replace_policy_insureds
        try:
            replace_policy_insureds(main_policy, insured_ids)
        except ValidationError as err:
            db.session.rollback()
            return jsonify({"success": False, "error": "Validation failed", "details": err.messages}), 422
        except Exception:
            db.session.rollback()
            raise

    from app.services.policy.policy_lifecycle_service import PolicyLifecycleService, PolicyLifecycleError
    try:
        PolicyLifecycleService.issue(main_policy, data, current_user)
    except PolicyLifecycleError as exc:
        db.session.rollback()
        return jsonify({"success": False, "error": str(exc)}), 400

    home_p.policy_status = "active"
    home_p.updated_at = datetime.utcnow()
    db.session.commit()

    return jsonify({"success": True, "data": _serialize_policy(home_p, include_detail=True)})
