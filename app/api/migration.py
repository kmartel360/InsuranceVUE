"""
Data Migration API
==================
Smart migration endpoints with auto-recommendation and per-group
agreement confirmation before applying.

Endpoints
---------
GET  /api/migration/status
GET  /api/migration/recommend-user
POST /api/migration/assign-user
GET  /api/migration/preview-agreements
POST /api/migration/assign-agreements
POST /api/migration/recalculate-commissions
POST /api/migration/run-all
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal

from flask import Blueprint, jsonify, request
from marshmallow import ValidationError
from sqlalchemy import func

from app.extensions import db
from models import (
    Branch,
    Brokerage,
    CommissionAllocation,
    CommissionCompanyAgreement,
    InsuranceCompany,
    LineOfBusiness,
    PolicyTerm,
    PolicyTransaction,
    User,
    UserCommissionAgreement,
)
import models
from app.services.commission_calculator import CommissionCalculator
from .schemas import (
    AssignUserSchema, UpdatePolicyLobSchema, UpdatePolicyAgreementSchema,
    AssignAgreementsSchema, RunAllSchema,
)

migration_bp = Blueprint("migration", __name__, url_prefix="/migration")

_assign_user_schema       = AssignUserSchema()
_update_lob_schema        = UpdatePolicyLobSchema()
_update_agreement_schema  = UpdatePolicyAgreementSchema()
_assign_agreements_schema = AssignAgreementsSchema()
_run_all_schema           = RunAllSchema()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _user_summary(u: User) -> dict:
    branch = db.session.get(Branch, u.branch_id) if u.branch_id else None
    brokerage = db.session.get(Brokerage, u.brokerage_id) if u.brokerage_id else None
    full_name = ""
    if u.personal_info:
        full_name = u.personal_info.full_name or ""
    return {
        "id": u.id,
        "email": u.email,
        "full_name": full_name,
        "is_admin": u.is_admin,
        "branch_id": u.branch_id,
        "branch_name": branch.name if branch else None,
        "brokerage_id": u.brokerage_id,
        "brokerage_name": brokerage.name if brokerage else None,
    }


def _find_agreements_for(
    insurance_company_id: int,
    line_of_business_id: int,
) -> list[CommissionCompanyAgreement]:
    """All agreements for an insurer+LOB combo, sorted best-first (priority desc)."""
    return (
        CommissionCompanyAgreement.query
        .filter_by(
            insurance_company_id=insurance_company_id,
            line_of_business_id=line_of_business_id,
        )
        .order_by(CommissionCompanyAgreement.priority.desc())
        .all()
    )


def _pick_best_agreement(
    agreements: list[CommissionCompanyAgreement],
    transaction_type: str | None,
    on_date: date | None,
) -> CommissionCompanyAgreement | None:
    on_date = on_date or date.today()
    for ag in agreements:  # already priority-sorted
        if ag.effective_date and ag.effective_date > on_date:
            continue
        if ag.end_date and ag.end_date < on_date:
            continue
        if ag.transaction_types and transaction_type:
            types = [t.strip() for t in ag.transaction_types.split(",")]
            if transaction_type not in types:
                continue
        return ag
    return None


# ---------------------------------------------------------------------------
# GET /api/migration/status
# ---------------------------------------------------------------------------

@migration_bp.route("/status", methods=["GET"])
def migration_status():
    """Current migration gap counts."""
    total_policies = PolicyTerm.query.count()
    null_branch = PolicyTerm.query.filter(PolicyTerm.branch_id.is_(None)).count()
    null_writing_user = PolicyTerm.query.filter(PolicyTerm.writing_user_id.is_(None)).count()
    null_agreement = PolicyTerm.query.filter(PolicyTerm.commission_agreement_id.is_(None)).count()

    total_events = PolicyTransaction.query.filter(PolicyTransaction.deleted_at.is_(None)).count()
    events_no_calc = (
        db.session.query(PolicyTransaction)
        .outerjoin(
            CommissionAllocation,
            CommissionAllocation.transaction_id == PolicyTransaction.id
        )
        .filter(CommissionAllocation.id.is_(None))
        .count()
    )
    events_no_agreement = (
        PolicyTransaction.query
        .filter(PolicyTransaction.deleted_at.is_(None))
        .filter(PolicyTransaction.commission_agreement_id.is_(None))
        .count()
    )

    return jsonify({
        "policies": {
            "total": total_policies,
            "null_branch_id": null_branch,
            "null_writing_user_id": null_writing_user,
            "null_commission_agreement_id": null_agreement,
            "has_commission_agreement_id": total_policies - null_agreement,
        },
        "events": {
            "total": total_events,
            "missing_commission_calculation": events_no_calc,
            "missing_commission_agreement": events_no_agreement,
        },
        "complete": (
            null_branch == 0
            and null_writing_user == 0
            and null_agreement == 0
            and events_no_calc == 0
        ),
    })


# ---------------------------------------------------------------------------
# GET /api/migration/recommend-user
# ---------------------------------------------------------------------------

@migration_bp.route("/recommend-user", methods=["GET"])
def recommend_user():
    """
    Auto-detect and rank all active users as candidates for the primary
    writing-user assignment.

    Scoring (additive):
      +30  user has active UserCommissionAgreement records
      +20  user is an admin
      +10  user belongs to the brokerage with the most existing policy assignments
      +5   user already has branch_id set
      +1   per active UserCommissionAgreement row (volume bonus)

    Returns: { recommended: {...}, all_candidates: [...] }
    """
    users = User.query.filter_by(active=True).all()

    # Brokerage with the most existing writing_user policy assignments
    brokerage_policy_counts: dict[int, int] = defaultdict(int)
    for p in PolicyTerm.query.all():
        if p.writing_user_id:
            u = db.session.get(User, p.writing_user_id)
            if u and u.brokerage_id:
                brokerage_policy_counts[u.brokerage_id] += 1
        elif p.branch_id:
            branch = db.session.get(Branch, p.branch_id)
            if branch:
                brokerage_policy_counts[branch.brokerage_id] += 1

    # Fallback: biggest brokerage by branch count
    if not brokerage_policy_counts:
        for b in Branch.query.all():
            brokerage_policy_counts[b.brokerage_id] += 1

    top_brokerage_id = (
        max(brokerage_policy_counts, key=lambda k: brokerage_policy_counts[k])
        if brokerage_policy_counts else None
    )

    uca_counts: dict[int, int] = defaultdict(int)
    for uca in UserCommissionAgreement.query.filter_by(is_active=True).all():
        uca_counts[uca.user_id] += 1

    candidates = []
    for u in users:
        score = 0
        reasons = []

        if uca_counts[u.id] > 0:
            score += 30 + uca_counts[u.id]
            reasons.append(f"{uca_counts[u.id]} commission agreement(s) configured")

        if u.is_admin:
            score += 20
            reasons.append("Administrator")

        if u.brokerage_id and u.brokerage_id == top_brokerage_id:
            score += 10
            reasons.append("Primary brokerage")

        if u.branch_id:
            score += 5
            reasons.append("Branch assigned")

        candidates.append({
            "score": score,
            "reasons": reasons,
            **_user_summary(u),
        })

    candidates.sort(key=lambda c: -c["score"])
    return jsonify({
        "recommended": candidates[0] if candidates else None,
        "all_candidates": candidates,
    })


# ---------------------------------------------------------------------------
# GET /api/migration/users  (kept for backwards compat)
# ---------------------------------------------------------------------------

@migration_bp.route("/users", methods=["GET"])
def list_users():
    users = User.query.filter_by(active=True).order_by(User.id).all()
    return jsonify([_user_summary(u) for u in users])


# ---------------------------------------------------------------------------
# POST /api/migration/assign-user
# ---------------------------------------------------------------------------

@migration_bp.route("/assign-user", methods=["POST"])
def assign_user():
    """
    Assign branch_id + writing_user_id to policies with NULL assignment.

    Body:  { "user_id": 1, "dry_run": true, "overwrite_existing": false }
    """
    try:
        data = _assign_user_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    user_id  = data['user_id']
    dry_run  = data['dry_run']
    overwrite = data['overwrite_existing']

    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"error": f"User {user_id} not found"}), 404
    if not user.branch_id:
        return jsonify({"error": f"User {user_id} has no branch_id — assign them to a branch first"}), 422

    if overwrite:
        policies_to_update = PolicyTerm.query.all()
    else:
        ids = {
            p.id for p in
            PolicyTerm.query.filter(
                (PolicyTerm.branch_id.is_(None)) | (PolicyTerm.writing_user_id.is_(None))
            ).all()
        }
        policies_to_update = PolicyTerm.query.filter(PolicyTerm.id.in_(ids)).all() if ids else []

    branch_updated = user_updated = 0
    sample: list[dict] = []

    for p in policies_to_update:
        changed = False
        if p.branch_id is None or overwrite:
            if not dry_run:
                p.branch_id = user.branch_id
            branch_updated += 1
            changed = True
        if p.writing_user_id is None or overwrite:
            if not dry_run:
                p.writing_user_id = user.id
            user_updated += 1
            changed = True
        if changed and len(sample) < 5:
            sample.append({
                "policy_id": p.id,
                "policy_number": p.policy_number,
                "new_branch_id": user.branch_id,
                "new_writing_user_id": user.id,
            })

    if not dry_run:
        db.session.commit()

    return jsonify({
        "dry_run": dry_run,
        "target_user": _user_summary(user),
        "policies_evaluated": len(policies_to_update),
        "branch_id_updated": branch_updated,
        "writing_user_id_updated": user_updated,
        "sample_changes": sample,
    })


# ---------------------------------------------------------------------------
# GET /api/migration/lobs
# ---------------------------------------------------------------------------

@migration_bp.route("/lobs", methods=["GET"])
def list_lobs():
    """List all Lines of Business for dropdown use."""
    lobs = LineOfBusiness.query.order_by(LineOfBusiness.name).all()
    return jsonify([{"id": l.id, "name": l.name} for l in lobs])


# ---------------------------------------------------------------------------
# GET /api/migration/policies-by-company
# ---------------------------------------------------------------------------

# LOB names that are considered "personal" auto (not commercial)
_PERSONAL_AUTO_LOBS = {"auto", "automobile", "personal auto"}
# LOB names that are considered commercial
_COMMERCIAL_LOBS = {"commercial auto", "fleet", "garage", "commercial"}


def _client_display_name(client) -> str:
    if not client:
        return "(no client)"
    return client.name or "(unnamed)"


def _is_suspected_mismatch(client, lob_name: str) -> bool:
    """Flag commercial clients stuck in personal-auto LOBs."""
    if not client or not lob_name:
        return False
    lob_lower = lob_name.strip().lower()
    client_type = (client.customer_type or "").lower()
    is_personal_auto = lob_lower in _PERSONAL_AUTO_LOBS
    is_commercial_client = client_type == "commercial"
    return is_personal_auto and is_commercial_client


@migration_bp.route("/policies-by-company", methods=["GET"])
def policies_by_company():
    """
    Return all policies sorted by insurance company → LOB → policy number.
    Each policy row includes:
      - client info + suspected LOB mismatch flag
      - current commission_agreement_id / label
      - company_agreements: all CommissionCompanyAgreements for that insurer
        (across all LOBs) so the frontend can offer a per-policy picker

    Query params:
      ic_id           filter to a single insurance_company_id
      mismatch_only=1 only return suspected mismatches
    """
    ic_filter = request.args.get("ic_id", type=int)
    mismatch_only = request.args.get("mismatch_only", "0") == "1"

    q = PolicyTerm.query
    if ic_filter:
        q = q.filter(PolicyTerm.insurance_company_id == ic_filter)
    policies = q.order_by(
        PolicyTerm.insurance_company_id,
        PolicyTerm.line_of_business_id,
        PolicyTerm.policy_number,
    ).all()

    # Pre-fetch lookups
    ic_cache: dict[int, InsuranceCompany] = {}
    lob_cache: dict[int, LineOfBusiness] = {}
    # All agreements keyed by insurance_company_id
    company_agreements_cache: dict[int, list] = {}

    def _get_company_agreements(ic_id: int) -> list:
        if ic_id not in company_agreements_cache:
            ags = (
                CommissionCompanyAgreement.query
                .filter_by(insurance_company_id=ic_id)
                .order_by(
                    CommissionCompanyAgreement.line_of_business_id,
                    CommissionCompanyAgreement.priority.desc(),
                )
                .all()
            )
            lob_ids = {ag.line_of_business_id for ag in ags if ag.line_of_business_id}
            for lid in lob_ids:
                if lid not in lob_cache:
                    lob_cache[lid] = db.session.get(LineOfBusiness, lid)
            company_agreements_cache[ic_id] = [
                {
                    "id": ag.id,
                    "label": ag.label or f"Agreement #{ag.id}",
                    "line_of_business_id": ag.line_of_business_id,
                    "line_of_business_name": (
                        lob_cache.get(ag.line_of_business_id).name
                        if ag.line_of_business_id and lob_cache.get(ag.line_of_business_id)
                        else "All LOBs"
                    ),
                    "commission_rate": float(ag.commission_rate),
                    "transaction_types": ag.transaction_types or "All",
                    "effective_date": ag.effective_date.isoformat() if ag.effective_date else None,
                    "end_date": ag.end_date.isoformat() if ag.end_date else None,
                    "priority": ag.priority,
                }
                for ag in ags
            ]
        return company_agreements_cache[ic_id]

    rows = []
    for p in policies:
        ic_id = p.insurance_company_id
        lob_id = p.line_of_business_id

        if ic_id and ic_id not in ic_cache:
            ic_cache[ic_id] = db.session.get(InsuranceCompany, ic_id)
        if lob_id and lob_id not in lob_cache:
            lob_cache[lob_id] = db.session.get(LineOfBusiness, lob_id)

        ic = ic_cache.get(ic_id)
        lob = lob_cache.get(lob_id)
        client = p.account_rel

        lob_name = lob.name if lob else "(unknown)"
        mismatch = _is_suspected_mismatch(client, lob_name)

        if mismatch_only and not mismatch:
            continue

        # Current agreement label
        current_ag = None
        if p.commission_agreement_id:
            current_ag = db.session.get(CommissionCompanyAgreement, p.commission_agreement_id)

        rows.append({
            "policy_id": p.id,
            "policy_number": p.policy_number,
            "client_code": p.client_customer_code,
            "client_name": _client_display_name(client),
            "client_type": (client.customer_type or "").lower() if client else None,
            "is_commercial_client": bool(
                client and (client.customer_type or "").lower() == "commercial"
            ) if client else False,
            "insurance_company_id": ic_id,
            "insurance_company_name": ic.name if ic else "(unknown)",
            "line_of_business_id": lob_id,
            "line_of_business_name": lob_name,
            "start_date": p.start_date.isoformat() if p.start_date else None,
            "expiry_date": p.expiry_date.isoformat() if p.expiry_date else None,
            "premium": float(p.premium) if p.premium is not None else None,
            "commission_rate": float(p.commission_rate) if p.commission_rate is not None else None,
            "commission_agreement_id": p.commission_agreement_id,
            "commission_agreement_label": current_ag.label if current_ag else None,
            "company_agreements": _get_company_agreements(ic_id) if ic_id else [],
            "suspected_mismatch": mismatch,
        })

    return jsonify(rows)


# ---------------------------------------------------------------------------
# PATCH /api/migration/policy/<id>/lob
# ---------------------------------------------------------------------------

@migration_bp.route("/policy/<int:policy_id>/lob", methods=["PATCH"])
def update_policy_lob(policy_id: int):
    """
    Change the line_of_business_id on a single policy.
    Also clears commission_agreement_id so it gets re-matched on next run.

    Body: { "line_of_business_id": 15 }
    """
    try:
        data = _update_lob_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    new_lob_id = data['line_of_business_id']

    lob = db.session.get(LineOfBusiness, new_lob_id)
    if not lob:
        return jsonify({"error": f"LOB {new_lob_id} not found"}), 404

    policy = db.session.get(PolicyTerm, policy_id)
    if not policy:
        return jsonify({"error": f"PolicyTerm {policy_id} not found"}), 404

    old_lob_id = policy.line_of_business_id
    policy.line_of_business_id = new_lob_id
    # Clear stale agreement so next assign-agreements gets a fresh match
    policy.commission_agreement_id = None
    db.session.commit()

    return jsonify({
        "policy_id": policy_id,
        "old_line_of_business_id": old_lob_id,
        "new_line_of_business_id": new_lob_id,
        "new_line_of_business_name": lob.name,
        "commission_agreement_cleared": True,
    })


# ---------------------------------------------------------------------------
# PATCH /api/migration/policy/<id>/agreement
# ---------------------------------------------------------------------------

@migration_bp.route("/policy/<int:policy_id>/agreement", methods=["PATCH"])
def update_policy_agreement(policy_id: int):
    """
    Directly set commission_agreement_id on a policy.
    Pass null agreement_id to clear it.

    Body: { "agreement_id": 12 }   or  { "agreement_id": null }
    """
    try:
        data = _update_agreement_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    agreement_id = data['agreement_id']

    policy = db.session.get(PolicyTerm, policy_id)
    if not policy:
        return jsonify({"error": f"PolicyTerm {policy_id} not found"}), 404

    ag = None
    if agreement_id is not None:
        ag = db.session.get(CommissionCompanyAgreement, agreement_id)
        if not ag:
            return jsonify({"error": f"Agreement {agreement_id} not found"}), 404

    old_id = policy.commission_agreement_id
    policy.commission_agreement_id = agreement_id
    db.session.commit()

    return jsonify({
        "policy_id": policy_id,
        "old_agreement_id": old_id,
        "new_agreement_id": agreement_id,
        "new_agreement_label": ag.label if ag else None,
        "new_commission_rate": float(ag.commission_rate) if ag else None,
    })


# ---------------------------------------------------------------------------
# GET /api/migration/preview-agreements
# ---------------------------------------------------------------------------

@migration_bp.route("/preview-agreements", methods=["GET"])
def preview_agreements():
    """
    Group all policies by (insurance_company, line_of_business) and for each
    group return the auto-proposed agreement + fallback data so the frontend
    can render a confirmation table.

    Each row:
      match_type       'agreement' | 'policy_rate' | 'no_data'
      proposed_agreement_id  id of best CommissionCompanyAgreement, or null
      proposed_rate    from the agreement, or avg of existing policy rates
      fallback_rate    avg commission_rate across policies in this group
      fallback_rate_count  how many policies have a non-null commission_rate
      available_agreements  all agreements for this combo (may be empty)
    """
    rows = (
        db.session.query(
            PolicyTerm.insurance_company_id,
            PolicyTerm.line_of_business_id,
            func.count(PolicyTerm.id).label("policy_count"),
        )
        .group_by(PolicyTerm.insurance_company_id, PolicyTerm.line_of_business_id)
        .all()
    )

    result = []
    for row in rows:
        ic_id = row.insurance_company_id
        lob_id = row.line_of_business_id

        ic = db.session.get(InsuranceCompany, ic_id) if ic_id else None
        lob = db.session.get(LineOfBusiness, lob_id) if lob_id else None

        # Average commission_rate for existing policies in this group
        rate_rows = (
            db.session.query(PolicyTerm.commission_rate)
            .filter(
                PolicyTerm.insurance_company_id == ic_id,
                PolicyTerm.line_of_business_id == lob_id,
                PolicyTerm.commission_rate.isnot(None),
            )
            .all()
        )
        rates = [float(r.commission_rate) for r in rate_rows if r.commission_rate]
        fallback_rate = round(sum(rates) / len(rates), 4) if rates else None

        agreements = _find_agreements_for(ic_id, lob_id) if ic_id and lob_id else []
        proposed = _pick_best_agreement(agreements, None, date.today()) if agreements else None

        if proposed:
            match_type = "agreement"
            proposed_rate = float(proposed.commission_rate)
        elif fallback_rate is not None:
            match_type = "policy_rate"
            proposed_rate = fallback_rate
        else:
            match_type = "no_data"
            proposed_rate = None

        result.append({
            "insurance_company_id": ic_id,
            "insurance_company_name": ic.name if ic else "(unknown)",
            "line_of_business_id": lob_id,
            "line_of_business_name": lob.name if lob else "(unknown)",
            "policy_count": row.policy_count,
            "match_type": match_type,
            "proposed_agreement_id": proposed.id if proposed else None,
            "proposed_agreement_label": proposed.label if proposed else None,
            "proposed_rate": proposed_rate,
            "fallback_rate": fallback_rate,
            "fallback_rate_count": len(rates),
            "available_agreements": [
                {
                    "id": ag.id,
                    "label": ag.label or f"Agreement #{ag.id}",
                    "commission_rate": float(ag.commission_rate),
                    "effective_date": ag.effective_date.isoformat() if ag.effective_date else None,
                    "end_date": ag.end_date.isoformat() if ag.end_date else None,
                    "transaction_types": ag.transaction_types,
                    "priority": ag.priority,
                }
                for ag in agreements
            ],
        })

    # Sort: formal agreements first, then by policy count
    mt_order = {"agreement": 0, "policy_rate": 1, "no_data": 2}
    result.sort(key=lambda r: (mt_order.get(r["match_type"], 9), -(r["policy_count"] or 0)))

    return jsonify(result)


# ---------------------------------------------------------------------------
# POST /api/migration/assign-agreements
# ---------------------------------------------------------------------------

@migration_bp.route("/assign-agreements", methods=["POST"])
def assign_agreements():
    """
    Apply company agreement assignments, respecting per-group user overrides.

    Body
    ----
    {
        "dry_run": false,
        "overrides": [
            {
                "insurance_company_id": 5,
                "line_of_business_id": 2,
                "agreement_id": 12        // null = skip this group
            }
        ]
    }
    """
    try:
        data = _assign_agreements_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    dry_run       = data['dry_run']
    overrides_raw = data['overrides']

    override_map: dict[tuple, int | None] = {
        (o['insurance_company_id'], o['line_of_business_id']): o['agreement_id']
        for o in overrides_raw
    }

    def _resolve(ic_id, lob_id, tx_type, on_date) -> int | None:
        key = (ic_id, lob_id)
        if key in override_map:
            return override_map[key]
        ags = _find_agreements_for(ic_id, lob_id)
        ag = _pick_best_agreement(ags, tx_type, on_date)
        return ag.id if ag else None

    pm = pu = pnd = em = eu = end_ = 0

    for p in PolicyTerm.query.filter(PolicyTerm.commission_agreement_id.is_(None)).all():
        if not p.insurance_company_id or not p.line_of_business_id:
            pnd += 1; continue
        ag_id = _resolve(p.insurance_company_id, p.line_of_business_id, None, p.start_date)
        if ag_id:
            if not dry_run: p.commission_agreement_id = ag_id
            pm += 1
        else:
            pu += 1

    for ev in (PolicyTransaction.query
               .filter(PolicyTransaction.deleted_at.is_(None))
               .filter(PolicyTransaction.commission_agreement_id.is_(None)).all()):
        ic_id = ev.insurance_company_id or (ev.policy.insurance_company_id if ev.policy else None)
        lob_id = ev.line_of_business_id or (ev.policy.line_of_business_id if ev.policy else None)
        if not ic_id or not lob_id:
            end_ += 1; continue
        ag_id = _resolve(ic_id, lob_id, ev.transaction_type,
                         ev.start_date or (ev.policy.start_date if ev.policy else None))
        if ag_id:
            if not dry_run: ev.commission_agreement_id = ag_id
            em += 1
        else:
            eu += 1

    if not dry_run:
        db.session.commit()

    return jsonify({
        "dry_run": dry_run,
        "policies": {"evaluated": pm + pu + pnd, "matched": pm, "unmatched": pu, "skipped_no_data": pnd},
        "events":   {"evaluated": em + eu + end_, "matched": em, "unmatched": eu, "skipped_no_data": end_},
    })


# ---------------------------------------------------------------------------
# POST /api/migration/recalculate-commissions
# ---------------------------------------------------------------------------

@migration_bp.route("/recalculate-commissions", methods=["POST"])
def recalculate_commissions():
    """Run CommissionCalculator on events with no commission_calculation_id."""
    data = request.get_json() or {}
    dry_run = bool(data.get("dry_run", False))
    override_user_id = data.get("user_id")

    # Transactions without any allocations are the recalculation targets
    events = (
        db.session.query(PolicyTransaction)
        .outerjoin(
            CommissionAllocation,
            CommissionAllocation.transaction_id == PolicyTransaction.id
        )
        .filter(CommissionAllocation.id.is_(None))
        .filter(PolicyTransaction.premium.isnot(None))
        .order_by(PolicyTransaction.id)
        .all()
    )

    calculated = skipped_zero = 0
    errors: list[dict] = []
    total_commission = Decimal("0")

    for ev in events:
        try:
            premium = ev.premium or Decimal("0")
            if premium == 0:
                skipped_zero += 1; continue
            if dry_run:
                calculated += 1; continue
            uid = override_user_id or ev.writing_user_id or (ev.policy.writing_user_id if ev.policy else None)
            allocs = CommissionCalculator.calculate_for_transaction(transaction=ev, user_id=uid, commit=False)
            if allocs:
                calculated += 1
                agent_alloc = next((a for a in allocs if a.recipient_type == 'agent'), None)
                total_commission += (agent_alloc.amount if agent_alloc else Decimal("0"))
        except Exception as exc:
            errors.append({"transaction_id": ev.id, "policy_number": ev.policy_number, "error": str(exc)})

    if not dry_run and calculated > 0:
        db.session.commit()

    return jsonify({
        "dry_run": dry_run,
        "events_evaluated": len(events),
        "calculated": calculated,
        "skipped_zero_premium": skipped_zero,
        "error_count": len(errors),
        "errors": errors[:20],
        "total_user_commission": float(total_commission),
    })


# ---------------------------------------------------------------------------
# POST /api/migration/run-all
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# POST /api/migration/data-reconciliation
# ---------------------------------------------------------------------------

# Maps transaction_type → transaction_category
_TX_CATEGORY = {
    'NBS': 'inception', 'RWL': 'inception', 'REW': 'inception',
    'PCH': 'endorsement',
    'RII': 'reinstatement', 'REI': 'reinstatement',
    'XLC': 'cancellation',
}


@migration_bp.route("/data-reconciliation", methods=["POST"])
def data_reconciliation():
    """
    Full data reconciliation pipeline with dry-run support.

    Runs the following steps in order:
      1. Sync PolicyTransaction LOB / insurance_company from parent PolicyTerm (policy is authoritative;
         overwrites stale event values, not just NULLs). Also backfills commission_agreement
         from policy where event has none.
      2. Backfill PolicyTransaction.transaction_date (first of statement_month) where NULL
      3. Backfill PolicyTerm.premium from earliest NBS/RWL event where PolicyTerm.premium is NULL
      4. Backfill PolicyTransaction.branch_id / writing_user_id from parent PolicyTerm
      5. Set PolicyTransaction.transaction_category from transaction_type
      6. Set PolicyTerm.policy_status from event history (XLC → cancelled; lapsed if expired)
      7. Recalculate CommissionCalculation records — reports before/after totals and drift

    Body: { "dry_run": true }
    """
    from datetime import date as _date
    import calendar

    data = request.get_json() or {}
    dry_run = bool(data.get("dry_run", True))
    steps = []

    # ── helpers ──────────────────────────────────────────────────────────────
    def _first_of_month(ym_str):
        """'2025-06' or date(2025,6,x) → date(2025, 6, 1)"""
        try:
            if hasattr(ym_str, 'year'):   # already a date/datetime object
                return _date(ym_str.year, ym_str.month, 1)
            return _date(int(str(ym_str)[:4]), int(str(ym_str)[5:7]), 1)
        except Exception:
            return None

    # ── capture commission totals BEFORE any changes (issued policies only) ──
    _issued_events_q = (
        db.session.query(PolicyTransaction)
        .join(PolicyTerm, PolicyTerm.id == PolicyTransaction.policy_id)
        .filter(PolicyTransaction.deleted_at.is_(None))
        .filter(PolicyTerm.issued_at.isnot(None))
    )
    before_premium = db.session.query(
        func.coalesce(func.sum(PolicyTransaction.premium), 0)
    ).select_from(PolicyTransaction).join(PolicyTerm, PolicyTerm.id == PolicyTransaction.policy_id)\
     .filter(PolicyTransaction.deleted_at.is_(None)).filter(PolicyTerm.issued_at.isnot(None))\
     .scalar() or Decimal("0")

    before_commission = db.session.query(
        func.coalesce(func.sum(PolicyTransaction.actual_commission), 0)
    ).select_from(PolicyTransaction).join(PolicyTerm, PolicyTerm.id == PolicyTransaction.policy_id)\
     .filter(PolicyTransaction.deleted_at.is_(None)).filter(PolicyTerm.issued_at.isnot(None))\
     .scalar() or Decimal("0")

    # ─────────────────────────────────────────────────────────────────────────
    # STEP 1 – Backfill event LOB / insurance_company / commission_agreement
    # ─────────────────────────────────────────────────────────────────────────
    s1_lob = s1_ic = s1_ag = 0
    s1_samples = []

    events_missing = (
        PolicyTransaction.query
        .join(PolicyTerm, PolicyTerm.id == PolicyTransaction.policy_id)
        .filter(PolicyTransaction.deleted_at.is_(None))
        .filter(PolicyTerm.issued_at.isnot(None))
        .all()
    )

    for ev in events_missing:
        p = ev.policy
        if not p:
            continue
        changed = {}
        # PolicyTerm is the source of truth — overwrite stale or missing event values
        if p.line_of_business_id and ev.line_of_business_id != p.line_of_business_id:
            changed['line_of_business_id'] = (ev.line_of_business_id, p.line_of_business_id)
            if not dry_run:
                ev.line_of_business_id = p.line_of_business_id
            s1_lob += 1
        if p.insurance_company_id and ev.insurance_company_id != p.insurance_company_id:
            changed['insurance_company_id'] = (ev.insurance_company_id, p.insurance_company_id)
            if not dry_run:
                ev.insurance_company_id = p.insurance_company_id
            s1_ic += 1
        if ev.commission_agreement_id is None and p.commission_agreement_id:
            changed['commission_agreement_id'] = (None, p.commission_agreement_id)
            if not dry_run:
                ev.commission_agreement_id = p.commission_agreement_id
            s1_ag += 1
        if changed and len(s1_samples) < 5:
            s1_samples.append({
                "event_id": ev.id,
                "policy_number": ev.policy_number,
                "fields": {k: {"before": v[0], "after": v[1]} for k, v in changed.items()},
            })

    steps.append({
        "step": 1,
        "name": "Sync event LOB / company from policy (overwrites mismatches)",
        "events_evaluated": len(events_missing),
        "lob_synced": s1_lob,
        "insurance_company_synced": s1_ic,
        "agreement_filled": s1_ag,
        "samples": s1_samples,
    })

    # ─────────────────────────────────────────────────────────────────────────
    # STEP 2 – Backfill transaction_date from statement_month
    # ─────────────────────────────────────────────────────────────────────────
    events_no_tx_date = (
        PolicyTransaction.query
        .join(PolicyTerm, PolicyTerm.id == PolicyTransaction.policy_id)
        .filter(PolicyTransaction.deleted_at.is_(None))
        .filter(PolicyTerm.issued_at.isnot(None))
        .filter(PolicyTransaction.transaction_date.is_(None))
        .filter(PolicyTransaction.statement_month.isnot(None))
        .all()
    )

    s2_filled = 0
    s2_samples = []
    for ev in events_no_tx_date:
        td = _first_of_month(ev.statement_month)
        if td:
            if len(s2_samples) < 5:
                s2_samples.append({
                    "event_id": ev.id,
                    "policy_number": ev.policy_number,
                    "statement_month": ev.statement_month,
                    "transaction_date_set": td.isoformat(),
                })
            if not dry_run:
                ev.transaction_date = td
            s2_filled += 1

    steps.append({
        "step": 2,
        "name": "Backfill transaction_date from statement_month",
        "events_evaluated": len(events_no_tx_date),
        "filled": s2_filled,
        "samples": s2_samples,
    })

    # ─────────────────────────────────────────────────────────────────────────
    # STEP 3 – Backfill PolicyTerm.premium from earliest NBS/RWL event
    # ─────────────────────────────────────────────────────────────────────────
    policies_no_premium = PolicyTerm.query.filter(PolicyTerm.premium.is_(None)).filter(PolicyTerm.issued_at.isnot(None)).all()
    s3_filled = 0
    s3_samples = []

    for p in policies_no_premium:
        earliest = (
            PolicyTransaction.query
            .filter(
                PolicyTransaction.policy_id == p.id,
                PolicyTransaction.transaction_type.in_(['NBS', 'RWL']),
                PolicyTransaction.premium.isnot(None),
                PolicyTransaction.deleted_at.is_(None),
            )
            .order_by(PolicyTransaction.start_date.asc(), PolicyTransaction.id.asc())
            .first()
        )
        if earliest and earliest.premium:
            if len(s3_samples) < 5:
                s3_samples.append({
                    "policy_id": p.id,
                    "policy_number": p.policy_number,
                    "source_event_id": earliest.id,
                    "premium_set": float(earliest.premium),
                })
            if not dry_run:
                p.premium = earliest.premium
            s3_filled += 1

    steps.append({
        "step": 3,
        "name": "Backfill PolicyTerm.premium from earliest NBS/RWL event",
        "policies_evaluated": len(policies_no_premium),
        "filled": s3_filled,
        "samples": s3_samples,
    })

    # ─────────────────────────────────────────────────────────────────────────
    # STEP 4 – Backfill PolicyTransaction.branch_id / writing_user_id
    # ─────────────────────────────────────────────────────────────────────────
    events_no_branch = (
        PolicyTransaction.query
        .join(PolicyTerm, PolicyTerm.id == PolicyTransaction.policy_id)
        .filter(PolicyTransaction.deleted_at.is_(None))
        .filter(PolicyTerm.issued_at.isnot(None))
        .filter(
            (PolicyTransaction.branch_id.is_(None)) |
            (PolicyTransaction.writing_user_id.is_(None))
        )
        .all()
    )

    s4_branch = s4_user = 0
    for ev in events_no_branch:
        p = ev.policy
        if not p:
            continue
        if ev.branch_id is None and p.branch_id:
            if not dry_run:
                ev.branch_id = p.branch_id
            s4_branch += 1
        if ev.writing_user_id is None and p.writing_user_id:
            if not dry_run:
                ev.writing_user_id = p.writing_user_id
            s4_user += 1

    steps.append({
        "step": 4,
        "name": "Backfill PolicyTransaction branch_id / writing_user_id",
        "events_evaluated": len(events_no_branch),
        "branch_filled": s4_branch,
        "writing_user_filled": s4_user,
    })

    # ─────────────────────────────────────────────────────────────────────────
    # STEP 5 – Set PolicyTransaction.transaction_category
    # ─────────────────────────────────────────────────────────────────────────
    events_no_cat = (
        PolicyTransaction.query
        .join(PolicyTerm, PolicyTerm.id == PolicyTransaction.policy_id)
        .filter(PolicyTransaction.deleted_at.is_(None))
        .filter(PolicyTerm.issued_at.isnot(None))
        .filter(PolicyTransaction.transaction_category.is_(None))
        .all()
    )

    s5_filled = s5_unknown = 0
    for ev in events_no_cat:
        cat = _TX_CATEGORY.get((ev.transaction_type or '').upper())
        if cat:
            if not dry_run:
                ev.transaction_category = cat
            s5_filled += 1
        else:
            s5_unknown += 1

    steps.append({
        "step": 5,
        "name": "Set transaction_category from transaction_type",
        "events_evaluated": len(events_no_cat),
        "filled": s5_filled,
        "unknown_types": s5_unknown,
    })

    # ─────────────────────────────────────────────────────────────────────────
    # STEP 6 – Set PolicyTerm.policy_status
    # ─────────────────────────────────────────────────────────────────────────
    policies_default = PolicyTerm.query.filter(PolicyTerm.policy_status == 'active').filter(PolicyTerm.issued_at.isnot(None)).all()
    today = _date.today()
    s6_cancelled = s6_lapsed = s6_expired = s6_samples = 0
    s6_sample_list = []

    for p in policies_default:
        # Check for XLC event → cancelled
        xlc = (
            PolicyTransaction.query
            .filter(
                PolicyTransaction.policy_id == p.id,
                PolicyTransaction.transaction_type == 'XLC',
                PolicyTransaction.deleted_at.is_(None),
            )
            .order_by(PolicyTransaction.transaction_date.desc(), PolicyTransaction.id.desc())
            .first()
        )
        if xlc:
            new_status = 'cancelled'
            cancel_date = xlc.transaction_date or xlc.start_date
            if not dry_run:
                p.policy_status = new_status
                p.cancellation_date = cancel_date
            s6_cancelled += 1
            if len(s6_sample_list) < 5:
                s6_sample_list.append({
                    "policy_id": p.id, "policy_number": p.policy_number,
                    "new_status": new_status, "cancellation_date": cancel_date.isoformat() if cancel_date else None,
                })
            continue

        # Check if past expiry with no renewal → lapsed
        if p.expiry_date and p.expiry_date < today and not p.is_active:
            # See if there's a successor term in this identity chain
            successor = None
            if p.policy_id:
                successor = PolicyTerm.query.filter(
                    PolicyTerm.policy_id == p.policy_id,
                    PolicyTerm.id != p.id,
                    PolicyTerm.start_date > p.start_date,
                ).first()
            if not successor:
                if not dry_run:
                    p.policy_status = 'lapsed'
                s6_lapsed += 1
            else:
                if not dry_run:
                    p.policy_status = 'expired'
                s6_expired += 1

    steps.append({
        "step": 6,
        "name": "Set PolicyTerm.policy_status",
        "policies_evaluated": len(policies_default),
        "set_cancelled": s6_cancelled,
        "set_lapsed": s6_lapsed,
        "set_expired": s6_expired,
        "samples": s6_sample_list,
    })

    # ─────────────────────────────────────────────────────────────────────────
    # STEP 7 – Recalculate CommissionAllocation records
    # ─────────────────────────────────────────────────────────────────────────
    events_for_calc = (
        db.session.query(PolicyTransaction)
        .join(PolicyTerm, PolicyTerm.id == PolicyTransaction.policy_id)
        .outerjoin(
            CommissionAllocation,
            CommissionAllocation.transaction_id == PolicyTransaction.id
        )
        .filter(CommissionAllocation.id.is_(None))
        .filter(PolicyTerm.issued_at.isnot(None))
        .filter(PolicyTransaction.premium.isnot(None))
        .order_by(PolicyTransaction.id)
        .all()
    )

    s7_calculated = s7_skipped = 0
    s7_errors = []
    s7_new_commission = Decimal("0")   # live run: actual user_amount; dry run: gross estimate
    s7_drift_policies = []

    # Sum of actual_commission ON THE EVENTS BEING RECALCULATED (what will be replaced).
    # These are already included in before_commission, so we must subtract them before
    # adding new estimates to avoid double-counting.
    s7_current_commission_on_targets = sum(
        (ev.actual_commission or Decimal("0")) for ev in events_for_calc
    )

    # Gross ceiling for dry run: premium × rate (before brokerage/branch split)
    s7_gross_estimate = sum(
        (ev.premium or Decimal("0")) * (ev.commission_rate or Decimal("0"))
        for ev in events_for_calc
        if (ev.premium or Decimal("0")) != 0
    )

    # Per-policy before totals for drift detection (live run only)
    policy_before = {}
    for ev in events_for_calc:
        pid = ev.policy_id
        amt = Decimal(str(ev.actual_commission or 0))
        policy_before[pid] = policy_before.get(pid, Decimal("0")) + amt

    # ── Dry run: run calculator inside a savepoint, collect exact user_amounts, rollback ──
    # IMPORTANT: steps 1-4 are skipped in dry_run mode (no DB writes), so events may still
    # have NULL insurance_company_id / line_of_business_id / commission_agreement_id /
    # branch_id / writing_user_id.  We apply those backfills INSIDE the savepoint so the
    # calculator sees fully-populated events — everything is rolled back afterwards.
    s7_dry_run_user_commission = Decimal("0")
    s7_dry_run_errors = []
    s7_dry_run_policy_after = {}   # policy_id → projected user_amount total after recalc
    s7_savepoint_backfilled = 0
    if dry_run:
        savepoint = db.session.begin_nested()
        try:
            # Apply steps 1-4 backfills within the savepoint so the calculator has full context
            s7_savepoint_backfilled = 0
            for ev in events_for_calc:
                p = ev.policy
                if not p:
                    continue
                patched = False
                if ev.line_of_business_id is None and p.line_of_business_id:
                    ev.line_of_business_id = p.line_of_business_id
                    patched = True
                if ev.insurance_company_id is None and p.insurance_company_id:
                    ev.insurance_company_id = p.insurance_company_id
                    patched = True
                if ev.commission_agreement_id is None and p.commission_agreement_id:
                    ev.commission_agreement_id = p.commission_agreement_id
                    patched = True
                if ev.branch_id is None and p.branch_id:
                    ev.branch_id = p.branch_id
                    patched = True
                if ev.writing_user_id is None and p.writing_user_id:
                    ev.writing_user_id = p.writing_user_id
                    patched = True
                if ev.transaction_date is None and ev.statement_month:
                    _td = _first_of_month(ev.statement_month)
                    if _td:
                        ev.transaction_date = _td
                    patched = True
                if patched:
                    s7_savepoint_backfilled += 1

            for ev in events_for_calc:
                if (ev.premium or Decimal("0")) == 0:
                    continue
                try:
                    uid = ev.writing_user_id or (ev.policy.writing_user_id if ev.policy else None)
                    allocs = CommissionCalculator.calculate_for_transaction(transaction=ev, user_id=uid, commit=False)
                    if allocs:
                        agent_alloc = next((a for a in allocs if a.recipient_type == 'agent'), None)
                        ua = (agent_alloc.amount if agent_alloc else Decimal("0")) or Decimal("0")
                        s7_dry_run_user_commission += ua
                        pid = ev.policy_id
                        s7_dry_run_policy_after[pid] = s7_dry_run_policy_after.get(pid, Decimal("0")) + ua
                except Exception as exc:
                    s7_dry_run_errors.append({"event_id": ev.id, "policy_number": ev.policy_number, "error": str(exc)})
        finally:
            savepoint.rollback()  # undo all session.add / flush / event mutations — DB untouched

        # Build per-policy drift list for dry run
        for pid, after_amt in s7_dry_run_policy_after.items():
            before_amt = policy_before.get(pid, Decimal("0"))
            delta = after_amt - before_amt
            if abs(delta) > Decimal("0.01"):
                pol = db.session.get(PolicyTerm, pid)
                s7_drift_policies.append({
                    "policy_id": pid,
                    "policy_number": pol.policy_number if pol else None,
                    "commission_before": float(before_amt),
                    "commission_after": float(after_amt),
                    "delta": float(delta),
                })

    for ev in events_for_calc:
        if dry_run:
            break  # all dry-run work done in savepoint above
        try:
            if (ev.premium or Decimal("0")) == 0:
                s7_skipped += 1
                continue
            if dry_run:
                s7_calculated += 1
                continue
            uid = ev.writing_user_id or (ev.policy.writing_user_id if ev.policy else None)
            allocs = CommissionCalculator.calculate_for_transaction(transaction=ev, user_id=uid, commit=False)
            if allocs:
                s7_calculated += 1
                agent_alloc = next((a for a in allocs if a.recipient_type == 'agent'), None)
                s7_new_commission += (agent_alloc.amount if agent_alloc else Decimal("0")) or Decimal("0")
        except Exception as exc:
            s7_errors.append({"transaction_id": ev.id, "policy_number": ev.policy_number, "error": str(exc)})

    if not dry_run and s7_calculated > 0:
        db.session.flush()
        # After flush: collect per-policy after totals for drift
        for pid in policy_before:
            after_amt = db.session.query(
                func.coalesce(func.sum(PolicyTransaction.actual_commission), 0)
            ).filter(PolicyTransaction.policy_id == pid).scalar() or Decimal("0")
            delta = after_amt - policy_before[pid]
            if abs(delta) > Decimal("0.01"):
                pol = db.session.get(PolicyTerm, pid)
                s7_drift_policies.append({
                    "policy_id": pid,
                    "policy_number": pol.policy_number if pol else None,
                    "commission_before": float(policy_before[pid]),
                    "commission_after": float(after_amt),
                    "delta": float(delta),
                })

    # Capture after-totals
    after_premium = before_premium  # premium itself doesn't change
    if dry_run:
        # Use the exact user_amount from the savepoint calculator run.
        # (before - what those events currently hold) + what the calculator will set them to.
        after_commission = (before_commission - s7_current_commission_on_targets) + s7_dry_run_user_commission
    else:
        after_commission = db.session.query(
            func.coalesce(func.sum(PolicyTransaction.actual_commission), 0)
        ).scalar() or Decimal("0")

    steps.append({
        "step": 7,
        "name": "Recalculate commission calculations",
        "events_evaluated": len(events_for_calc),
        "calculated": s7_calculated,
        "skipped_zero_premium": s7_skipped,
        "error_count": len(s7_errors) + len(s7_dry_run_errors),
        "errors": (s7_errors + s7_dry_run_errors)[:10],
        "drift_policies": s7_drift_policies[:20],
        "current_commission_on_targets": float(s7_current_commission_on_targets),
        "gross_estimate_on_targets": float(s7_gross_estimate),
        "calculated_user_commission": float(s7_dry_run_user_commission) if dry_run else None,
        "savepoint_backfilled": s7_savepoint_backfilled if dry_run else None,
    })

    if not dry_run:
        db.session.commit()

    return jsonify({
        "dry_run": dry_run,
        "totals": {
            "premium_before": float(before_premium),
            "premium_after": float(after_premium),
            "commission_before": float(before_commission),
            "commission_after": float(after_commission),
            "commission_delta": float(after_commission - before_commission),
        },
        "steps": steps,
    })


@migration_bp.route("/run-all", methods=["POST"])
def run_all():
    """
    Full pipeline with user-confirmed agreement overrides.

    Body
    ----
    {
        "user_id": 1,
        "dry_run": false,
        "overwrite_existing": false,
        "agreement_overrides": [
            { "insurance_company_id": 5, "line_of_business_id": 2, "agreement_id": 12 }
        ]
    }
    """
    try:
        data = _run_all_schema.load(request.get_json() or {})
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'details': err.messages}), 422

    user_id             = data['user_id']
    dry_run             = data['dry_run']
    overwrite           = data['overwrite_existing']
    agreement_overrides = data['agreement_overrides']

    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"error": f"User {user_id} not found"}), 404
    if not user.branch_id:
        return jsonify({"error": f"User {user_id} has no branch_id"}), 422

    results: dict = {"dry_run": dry_run, "steps": {}}

    # Step 1 — assign user -----------------------------------------------
    if overwrite:
        policies = PolicyTerm.query.all()
    else:
        ids = {
            p.id for p in
            PolicyTerm.query.filter(
                (PolicyTerm.branch_id.is_(None)) | (PolicyTerm.writing_user_id.is_(None))
            ).all()
        }
        policies = PolicyTerm.query.filter(PolicyTerm.id.in_(ids)).all() if ids else []

    b_set = u_set = 0
    for p in policies:
        if p.branch_id is None or overwrite:
            if not dry_run: p.branch_id = user.branch_id
            b_set += 1
        if p.writing_user_id is None or overwrite:
            if not dry_run: p.writing_user_id = user.id
            u_set += 1

    results["steps"]["assign_user"] = {
        "target_user": _user_summary(user),
        "policies_evaluated": len(policies),
        "branch_id_set": b_set,
        "writing_user_id_set": u_set,
    }

    # Step 2 — assign agreements -----------------------------------------
    override_map: dict[tuple, int | None] = {
        (o["insurance_company_id"], o["line_of_business_id"]): o.get("agreement_id")
        for o in agreement_overrides
        if o.get("insurance_company_id") and o.get("line_of_business_id")
    }

    def _res(ic, lb, tx, dt):
        key = (ic, lb)
        if key in override_map:
            return override_map[key]
        ag = _pick_best_agreement(_find_agreements_for(ic, lb), tx, dt)
        return ag.id if ag else None

    pm = pu = pnd = em = eu = end_ = 0
    for p in PolicyTerm.query.filter(PolicyTerm.commission_agreement_id.is_(None)).all():
        if not p.insurance_company_id or not p.line_of_business_id:
            pnd += 1; continue
        ag_id = _res(p.insurance_company_id, p.line_of_business_id, None, p.start_date)
        if ag_id:
            if not dry_run: p.commission_agreement_id = ag_id
            pm += 1
        else:
            pu += 1

    for ev in (PolicyTransaction.query.filter(PolicyTransaction.deleted_at.is_(None))
               .filter(PolicyTransaction.commission_agreement_id.is_(None)).all()):
        ic = ev.insurance_company_id or (ev.policy.insurance_company_id if ev.policy else None)
        lb = ev.line_of_business_id or (ev.policy.line_of_business_id if ev.policy else None)
        if not ic or not lb:
            end_ += 1; continue
        ag_id = _res(ic, lb, ev.transaction_type,
                     ev.start_date or (ev.policy.start_date if ev.policy else None))
        if ag_id:
            if not dry_run: ev.commission_agreement_id = ag_id
            em += 1
        else:
            eu += 1

    results["steps"]["assign_agreements"] = {
        "policies_matched": pm, "policies_unmatched": pu, "policies_skipped_no_data": pnd,
        "events_matched": em, "events_unmatched": eu, "events_skipped_no_data": end_,
    }

    if not dry_run:
        db.session.flush()

    # Step 3 — recalculate commissions -----------------------------------
    all_txs = (
        db.session.query(PolicyTransaction)
        .outerjoin(
            CommissionAllocation,
            CommissionAllocation.transaction_id == PolicyTransaction.id
        )
        .filter(CommissionAllocation.id.is_(None))
        .filter(PolicyTransaction.premium.isnot(None))
        .order_by(PolicyTransaction.id)
        .all()
    )

    cd = cs = 0
    cerr: list[dict] = []
    total_uc = Decimal("0")

    for tx in all_txs:
        try:
            if (tx.premium or Decimal("0")) == 0:
                cs += 1; continue
            if dry_run:
                cd += 1; continue
            uid = tx.writing_user_id or (tx.policy.writing_user_id if tx.policy else None) or user_id
            allocs = CommissionCalculator.calculate_for_transaction(transaction=tx, user_id=uid, commit=False)
            if allocs:
                cd += 1
                agent = next((a for a in allocs if a.recipient_type == 'agent'), None)
                total_uc += (agent.amount if agent else Decimal("0")) or Decimal("0")
        except Exception as exc:
            cerr.append({"transaction_id": tx.id, "error": str(exc)})

    results["steps"]["recalculate_commissions"] = {
        "transactions_evaluated": len(all_txs),
        "calculated": cd,
        "skipped_zero_premium": cs,
        "errors": len(cerr),
        "error_details": cerr[:10],
        "total_user_commission": float(total_uc),
    }

    if not dry_run:
        db.session.commit()

    results["final_status"] = {
        "policies_null_branch": PolicyTerm.query.filter(PolicyTerm.branch_id.is_(None)).count(),
        "policies_null_writing_user": PolicyTerm.query.filter(PolicyTerm.writing_user_id.is_(None)).count(),
        "policies_null_agreement": PolicyTerm.query.filter(PolicyTerm.commission_agreement_id.is_(None)).count(),
        "transactions_no_allocations": (
            db.session.query(PolicyTransaction)
            .outerjoin(CommissionAllocation, CommissionAllocation.transaction_id == PolicyTransaction.id)
            .filter(CommissionAllocation.id.is_(None))
            .count()
        ),
    }
    results["final_status"]["all_complete"] = all(
        v == 0 for v in results["final_status"].values() if isinstance(v, int)
    )
    return jsonify(results)
