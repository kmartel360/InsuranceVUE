from datetime import date, datetime
import os, tempfile
from flask import request, jsonify
from app.extensions import db
from app.api.auto_policy import auto_policy_bp
from app.auth import get_current_user
import models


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
    per_page = int(request.args.get("per_page", 25))

    q = models.AutoPolicy.query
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


@auto_policy_bp.route("/", methods=["POST"])
def create_policy():
    data = request.get_json() or {}
    required = ("policy_number", "insured_name", "start_date")
    missing = [f for f in required if not data.get(f)]
    if missing:
        return jsonify({"success": False, "error": f"Missing required fields: {', '.join(missing)}"}), 400

    p = models.AutoPolicy(
        policy_number=data["policy_number"].strip(),
        insured_name=data["insured_name"].strip(),
        insurer_name=data.get("insurer_name", "").strip() or None,
        insurance_company_id=data.get("insurance_company_id"),
        broker_name=data.get("broker_name", "").strip() or None,
        broker_branch=data.get("broker_branch", "").strip() or None,
        start_date=date.fromisoformat(data["start_date"]),
        expiry_date=date.fromisoformat(data["expiry_date"]) if data.get("expiry_date") else None,
        premium=data.get("premium"),
        policy_status=data.get("policy_status", "active"),
        notes=data.get("notes"),
        linked_policy_id=data.get("linked_policy_id"),
        client_customer_code=data.get("client_customer_code"),
    )
    db.session.add(p)
    db.session.commit()
    return jsonify({"success": True, "data": _serialize_policy(p)}), 201


@auto_policy_bp.route("/<int:policy_id>", methods=["GET"])
def get_policy(policy_id):
    p = models.AutoPolicy.query.get_or_404(policy_id)
    return jsonify({"success": True, "data": _serialize_policy(p, include_vehicles=True, include_drivers=True)})


@auto_policy_bp.route("/by-policy/<int:policy_id>", methods=["GET"])
def get_by_linked_policy(policy_id):
    """Return the AutoPolicy linked to a main Policy record, or null if none."""
    p = models.AutoPolicy.query.filter_by(linked_policy_id=policy_id).first()
    return jsonify({"success": True, "data": _serialize_policy(p) if p else None})


@auto_policy_bp.route("/<int:policy_id>", methods=["PUT"])
def update_policy(policy_id):
    p = models.AutoPolicy.query.get_or_404(policy_id)
    data = request.get_json() or {}
    fields = ("policy_number", "insured_name", "insurer_name", "insurance_company_id", "broker_name", "broker_branch",
              "premium", "policy_status", "notes", "linked_policy_id", "client_customer_code")
    for f in fields:
        if f in data:
            setattr(p, f, data[f])
    if "start_date" in data:
        p.start_date = date.fromisoformat(data["start_date"])
    if "expiry_date" in data:
        p.expiry_date = date.fromisoformat(data["expiry_date"]) if data["expiry_date"] else None
    p.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify({"success": True, "data": _serialize_policy(p)})


@auto_policy_bp.route("/<int:policy_id>", methods=["DELETE"])
def delete_policy(policy_id):
    p = models.AutoPolicy.query.get_or_404(policy_id)
    p.policy_status = "cancelled"
    p.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify({"success": True})


@auto_policy_bp.route("/<int:policy_id>/bind", methods=["POST"])
def bind_quote(policy_id):
    """Convert a quote AutoPolicy into an active bound policy.

    Creates (or re-uses) the linked main Policy, then calls the NBS
    issue lifecycle which stamps issued_at, creates the NBS PolicyEvent,
    and runs commission calculations.
    """
    from app.services.policy.policy_lifecycle_service import PolicyLifecycleService, PolicyLifecycleError

    auto_policy = models.AutoPolicy.query.get_or_404(policy_id)
    if auto_policy.policy_status != "quote":
        return jsonify({"success": False, "error": "Policy is not a quote"}), 400

    data = request.get_json() or {}
    current_user = get_current_user()

    # Resolve branch / writing user from the current user
    resolved_branch_id = None
    resolved_user_id = None
    if current_user:
        resolved_branch_id = current_user.branch_id
        resolved_user_id = current_user.id

    main_policy = None
    if auto_policy.linked_policy_id:
        main_policy = models.Policy.query.get(auto_policy.linked_policy_id)

    if not main_policy:
        start = (date.fromisoformat(data["start_date"]) if data.get("start_date")
                 else auto_policy.start_date or date.today())
        expiry = (date.fromisoformat(data["expiry_date"]) if data.get("expiry_date")
                  else auto_policy.expiry_date)
        premium_val = (data.get("premium") if data.get("premium") is not None
                       else auto_policy.premium)

        main_policy = models.Policy(
            client_customer_code=auto_policy.client_customer_code,
            policy_number=auto_policy.policy_number,
            policy_status="pending",
            insurance_company_id=data.get("insurance_company_id") or auto_policy.insurance_company_id,
            line_of_business_id=data.get("line_of_business_id"),
            commission_agreement_id=data.get("commission_agreement_id"),
            billing_type=data.get("billing_type", "company_bill"),
            premium=premium_val,
            latest_premium=premium_val,
            start_date=start,
            expiry_date=expiry,
            term_type="NBS",
            branch_id=resolved_branch_id,
            writing_user_id=resolved_user_id,
            auto_policy_id=auto_policy.id,
        )
        db.session.add(main_policy)
        db.session.flush()
        auto_policy.linked_policy_id = main_policy.id
        db.session.flush()

        # Add named insureds if provided
        for mid in (data.get("named_insured_ids") or []):
            db.session.add(models.PolicyInsured(
                policy_id=main_policy.id,
                member_id=mid,
                role="named_insured",
            ))
        db.session.flush()

    else:
        # Update any provided fields onto the existing pending Policy
        for field in ("insurance_company_id", "line_of_business_id",
                      "commission_agreement_id", "billing_type"):
            if data.get(field) is not None:
                setattr(main_policy, field, data[field])
        if data.get("premium") is not None:
            main_policy.premium = data["premium"]
            main_policy.latest_premium = data["premium"]
        db.session.flush()

    try:
        PolicyLifecycleService.issue(main_policy, data, current_user)
    except PolicyLifecycleError as exc:
        db.session.rollback()
        return jsonify({"success": False, "error": str(exc)}), 400
    except Exception as exc:
        db.session.rollback()
        return jsonify({"success": False, "error": "Issue failed", "message": str(exc)}), 500

    auto_policy.policy_status = "active"
    auto_policy.updated_at = datetime.utcnow()
    db.session.commit()

    return jsonify({"success": True, "data": _serialize_policy(auto_policy, include_vehicles=True, include_drivers=True)})


@auto_policy_bp.route("/<int:policy_id>/bind", methods=["POST"])
def bind_quote(policy_id):
    """Convert a quote AutoPolicy into an active bound policy.

    Creates the linked main Policy record (if none exists), then runs the
    NBS issue lifecycle to stamp issued_at, create the NBS event, and
    calculate commission.  The AutoPolicy status is set to 'active'.
    """
    auto_p = models.AutoPolicy.query.get_or_404(policy_id)
    if auto_p.policy_status != "quote":
        return jsonify({"success": False, "error": "Policy is not a quote"}), 400

    data = request.get_json() or {}
    current_user = get_current_user()

    # Resolve main Policy — create one if the quote has no linked Policy yet
    main_policy = None
    if auto_p.linked_policy_id:
        main_policy = models.Policy.query.get(auto_p.linked_policy_id)

    if not main_policy:
        branch_id = current_user.branch_id if current_user else None
        writing_user_id = current_user.id if current_user else None
        if not branch_id and current_user:
            from app.models import UserCommissionAgreement
            uca = models.UserCommissionAgreement.query.filter_by(
                user_id=current_user.id, is_active=True
            ).order_by(models.UserCommissionAgreement.id.desc()).first()
            if uca:
                branch_id = uca.branch_id

        start_date = date.fromisoformat(data["start_date"]) if data.get("start_date") else auto_p.start_date
        expiry_date = date.fromisoformat(data["expiry_date"]) if data.get("expiry_date") else auto_p.expiry_date
        premium = data.get("premium") if data.get("premium") is not None else auto_p.premium

        main_policy = models.Policy(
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
        db.session.add(main_policy)
        db.session.flush()
        auto_p.linked_policy_id = main_policy.id
        db.session.flush()
    else:
        # Update mutable fields from the bind request
        for field in ("insurance_company_id", "line_of_business_id", "commission_agreement_id", "billing_type"):
            if data.get(field) is not None:
                setattr(main_policy, field, data[field])
        if data.get("premium") is not None:
            main_policy.premium = data["premium"]
            main_policy.latest_premium = data["premium"]
        db.session.flush()

    # Add named insureds when provided
    named_insured_ids = data.get("named_insured_ids") or []
    for mid in named_insured_ids:
        if not models.PolicyInsured.query.filter_by(policy_id=main_policy.id, member_id=mid).first():
            db.session.add(models.PolicyInsured(
                policy_id=main_policy.id, member_id=mid, role="named_insured"
            ))
    db.session.flush()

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

    from app.services.auto_policy.applied_quote_parser import parse_applied_quote
    tmp = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
    try:
        f.save(tmp.name)
        tmp.close()
        result = parse_applied_quote(tmp.name)
    finally:
        os.unlink(tmp.name)

    return jsonify({"success": True, "data": result})
