from datetime import date, datetime
import os, tempfile
from flask import request, jsonify, abort
from marshmallow import ValidationError
from app.extensions import db
from app.api.auto_policy import auto_policy_bp
from app.api.schemas import AutoPolicyCreateSchema, AutoPolicyUpdateSchema, PolicyInsuredReplacementSchema, AutoCoverageCatalogueQuerySchema
from app.api.utils import apply_auto_policy_visibility, auto_policy_in_scope, policy_in_scope, scoped_to
from app.auth import get_current_user
from app.utils.optimistic_locking import (
    check_version, increment_version, required_version, version_conflict_response,
    VersionMismatchError,
)
import models

_create_schema = AutoPolicyCreateSchema()
_update_schema = AutoPolicyUpdateSchema()
_catalogue_schema = AutoCoverageCatalogueQuerySchema()


@auto_policy_bp.route("/coverage-catalogue", methods=["GET"])
def coverage_catalogue():
    if get_current_user() is None:
        return jsonify({
            "success": False, "error": "Unauthorized", "message": "Authentication required.",
        }), 401
    try:
        query = _catalogue_schema.load(request.args.to_dict())
    except ValidationError as exc:
        return jsonify({
            "success": False, "error": "Validation failed",
            "message": "Invalid coverage catalogue query.", "details": exc.messages,
        }), 422
    from app.services.auto_policy.coverage_catalogue import get_coverage_catalogue

    catalogue = get_coverage_catalogue(query["effective_date"], query["ownership"])
    return jsonify({"success": True, "data": catalogue})

# Once an AutoPolicy is bound (policy_status != 'quote'), its linked PolicyTerm
# becomes the lifecycle/financial source of truth (issue/cancel/reinstate/renew
# all live there and mirror status back via PolicyEventHandler._sync_auto_policy_status).
# These fields must not be edited directly on the AutoPolicy afterward — doing so
# would let the two records drift (Finding #3). Use the main Policy's own update/
# lifecycle-action routes instead.
_LOCKED_AFTER_BIND = (
    "policy_number", "insurance_company_id", "start_date", "expiry_date",
    "premium", "policy_status", "client_customer_code", "linked_policy_id",
)


def _resolve_branch_id(current_user):
    """Resolve the branch to stamp on a new/bound AutoPolicy from the writing
    user's own branch_id, falling back to their active UserCommissionAgreement
    (mirrors app/api/policy.py:_resolve_policy_user_context)."""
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


def _serialize_policy(p, include_vehicles=False, include_drivers=False):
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
    if include_vehicles:
        from app.api.auto_policy.vehicles import _serialize_vehicle
        active = models.AutoVehicle.query.filter_by(auto_policy_id=p.id, removed_date=None).all()
        data["vehicles"] = [_serialize_vehicle(v) for v in active]
    if include_drivers:
        from app.api.auto_policy.drivers import _serialize_driver
        active = models.AutoDriver.query.filter_by(auto_policy_id=p.id, removed_date=None).all()
        data["drivers"] = [_serialize_driver(d) for d in active]
    return data


@auto_policy_bp.route("/", methods=["GET"])
def list_policies():
    status = request.args.get("status")
    search = request.args.get("search", "").strip()
    page = int(request.args.get("page", 1))
    per_page = min(int(request.args.get("per_page", 25)), 500)

    q = apply_auto_policy_visibility(models.AutoPolicy.query, get_current_user())
    if status:
        q = q.filter_by(policy_status=status)
    customer_code = request.args.get("customer_code")
    if customer_code:
        q = q.filter_by(client_customer_code=customer_code)
    if search:
        like = f"%{search}%"
        q = q.filter(
            models.AutoPolicy.policy_number.ilike(like) |
            models.AutoPolicy.insured_name.ilike(like)
        )
    q = q.order_by(models.AutoPolicy.updated_at.desc())
    total = q.count()
    items = q.offset((page - 1) * per_page).limit(per_page).all()
    return jsonify({"success": True, "data": [_serialize_policy(p) for p in items], "total": total, "page": page})


@auto_policy_bp.route("/convert-legacy/<int:policy_id>", methods=["POST"])
def convert_legacy_policy(policy_id):
    """Ensure a Policy has a linked AutoPolicy stub in this module, creating one
    on-demand if it doesn't exist yet. Idempotent. (The legacy AutoCoverage
    JSON-blob table this originally converted from has been fully retired.)"""
    policy_term = models.PolicyTerm.query.get_or_404(policy_id)
    if not policy_in_scope(get_current_user(), policy_term):
        abort(404)

    from app.services.auto_policy.legacy_migration_service import convert_legacy_policy as do_convert
    try:
        auto_policy = do_convert(policy_id)
        db.session.commit()
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"success": False, "error": str(exc)}), 404
    except Exception as exc:
        db.session.rollback()
        return jsonify({"success": False, "error": "Conversion failed", "message": str(exc)}), 500
    return jsonify({"success": True, "data": _serialize_policy(auto_policy, include_vehicles=True, include_drivers=True)})


@auto_policy_bp.route("/", methods=["POST"])
def create_policy():
    try:
        data = _create_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({"success": False, "error": "Validation failed", "details": err.messages}), 422

    p = models.AutoPolicy(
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


@auto_policy_bp.route("/<int:policy_id>/assets", methods=["PUT"])
@scoped_to(models.AutoPolicy, auto_policy_in_scope, param='policy_id', target='policy')
def update_assets(policy):
    """Directly update vehicles and drivers without creating a change log.

    Used for initial data entry on policies that have no assets yet.
    """
    from app.services.auto_policy.state_service import AutoPolicyStateService
    policy_id = policy.id
    data = request.get_json() or {}
    after_state = {
        "vehicles": data.get("vehicles", []),
        "drivers": data.get("drivers", []),
    }
    try:
        AutoPolicyStateService.apply_state(policy_id, after_state, date.today())
        db.session.commit()
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"success": False, "error": str(exc)}), 400
    except Exception as exc:
        db.session.rollback()
        return jsonify({"success": False, "error": str(exc)}), 500
    p = models.AutoPolicy.query.get(policy_id)
    return jsonify({"success": True, "data": _serialize_policy(p, include_vehicles=True, include_drivers=True)})


@auto_policy_bp.route("/<int:policy_id>", methods=["GET"])
@scoped_to(models.AutoPolicy, auto_policy_in_scope, param='policy_id', target='policy')
def get_policy(policy):
    return jsonify({"success": True, "data": _serialize_policy(policy, include_vehicles=True, include_drivers=True)})


@auto_policy_bp.route("/by-policy/<int:policy_id>", methods=["GET"])
def get_by_linked_policy(policy_id):
    """Return the AutoPolicy linked to a main Policy record, or null if none."""
    p = models.AutoPolicy.query.filter_by(linked_policy_id=policy_id).first()
    if p and not auto_policy_in_scope(get_current_user(), p):
        abort(404)
    return jsonify({"success": True, "data": _serialize_policy(p) if p else None})


@auto_policy_bp.route("/<int:policy_id>", methods=["PUT"])
@scoped_to(models.AutoPolicy, auto_policy_in_scope, param='policy_id', target='policy')
def update_policy(policy):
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
                    "actions), not directly on the AutoPolicy record."
                ),
            }), 400

    fields = ("policy_number", "insured_name", "insurer_name", "insurance_company_id", "broker_name", "broker_branch",
              "start_date", "expiry_date", "premium", "policy_status", "notes", "linked_policy_id", "client_customer_code")
    for f in fields:
        if f in validated:
            setattr(p, f, validated[f])
    p.updated_at = datetime.utcnow()
    increment_version(p)
    db.session.commit()
    return jsonify({"success": True, "data": _serialize_policy(p)})


@auto_policy_bp.route("/<int:policy_id>/bind", methods=["POST"])
@scoped_to(models.AutoPolicy, auto_policy_in_scope, param='policy_id', target='policy')
def bind_quote(policy):
    """Convert a quote AutoPolicy into an active bound policy.

    Creates the linked main Policy record (if none exists), then runs the
    NBS issue lifecycle to stamp issued_at, create the NBS event, and
    calculate commission.  The AutoPolicy status is set to 'active'.
    """
    auto_p = policy
    data = request.get_json() or {}
    try:
        expected_version = required_version(data)
        if auto_p.linked_policy_id:
            main_policy = (
                models.PolicyTerm.query.filter_by(id=auto_p.linked_policy_id)
                .populate_existing().with_for_update().first_or_404()
            )
            from app.services.policy import history_service
            history_service.lock_term(main_policy)
            check_version(main_policy, expected_version)
            auto_p = (
                models.AutoPolicy.query.filter_by(id=auto_p.id)
                .populate_existing().with_for_update().first_or_404()
            )
            if auto_p.linked_policy_id != main_policy.id:
                db.session.rollback()
                return jsonify({
                    "success": False, "error": "Policy changed",
                    "message": "Reload the quote before binding.",
                }), 409
        else:
            auto_p = (
                models.AutoPolicy.query.filter_by(id=auto_p.id)
                .populate_existing().with_for_update().first_or_404()
            )
            if auto_p.linked_policy_id:
                db.session.rollback()
                return jsonify({
                    "success": False, "error": "Policy changed",
                    "message": "Reload the quote before binding.",
                }), 409
            check_version(auto_p, expected_version)
    except ValidationError as err:
        db.session.rollback()
        return jsonify({"success": False, "error": "Validation failed", "details": err.messages}), 422
    except VersionMismatchError as err:
        db.session.rollback()
        return version_conflict_response(err)

    if auto_p.policy_status != "quote":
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

    # Resolve main Policy — create one if the quote has no linked Policy yet
    main_policy = (
        models.PolicyTerm.query.get(auto_p.linked_policy_id)
        if auto_p.linked_policy_id else None
    )

    if not main_policy:
        branch_id = _resolve_branch_id(current_user)
        writing_user_id = current_user.id if current_user else None

        start_date = date.fromisoformat(data["start_date"]) if data.get("start_date") else auto_p.start_date
        expiry_date = date.fromisoformat(data["expiry_date"]) if data.get("expiry_date") else auto_p.expiry_date
        premium = data.get("premium") if data.get("premium") is not None else auto_p.premium

        main_policy = models.PolicyTerm(
            client_customer_code=auto_p.client_customer_code,
            policy_number=auto_p.policy_number,
            policy_status="pending",
            insurance_company_id=data.get("insurance_company_id") or auto_p.insurance_company_id,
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
            # Link back to the AutoPolicy so the auto-create guard skips
            auto_policy_id=auto_p.id,
        )
        models.Policy.create_for_new_term(main_policy)  # adds+flushes main_policy.id too
        auto_p.linked_policy_id = main_policy.id
        if not auto_p.branch_id:
            auto_p.branch_id = branch_id
        db.session.flush()
    else:
        if not auto_p.branch_id and main_policy.branch_id:
            auto_p.branch_id = main_policy.branch_id
        # Update mutable fields from the bind request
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

    # Issue the policy (creates NBS event, runs commission)
    from app.services.policy.policy_lifecycle_service import PolicyLifecycleService, PolicyLifecycleError
    try:
        PolicyLifecycleService.issue(main_policy, data, current_user)
    except PolicyLifecycleError as exc:
        db.session.rollback()
        return jsonify({"success": False, "error": str(exc)}), 400

    auto_p.policy_status = "active"
    auto_p.updated_at = datetime.utcnow()
    db.session.commit()

    return jsonify({"success": True, "data": _serialize_policy(auto_p, include_vehicles=True, include_drivers=True)})


@auto_policy_bp.route("/parse-quote", methods=["POST"])
def parse_quote():
    """Parse an Applied Rating Services quote PDF and return extracted data without saving."""
    if "file" not in request.files:
        return jsonify({"success": False, "error": "No file uploaded"}), 400
    f = request.files["file"]
    if not f.filename or not f.filename.lower().endswith(".pdf"):
        return jsonify({"success": False, "error": "File must be a PDF"}), 400

    from app.services.auto_policy.quote_preview import parse_auto_quote_preview
    tmp = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
    try:
        f.save(tmp.name)
        tmp.close()
        result = parse_auto_quote_preview(tmp.name)
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400
    finally:
        os.unlink(tmp.name)

    return jsonify({"success": True, "data": result})
