"""Shared locks and financial-history invariants for policy mutations."""

import json

import sqlalchemy as sa

from app.extensions import db
from app.utils.audit import create_audit_log
import models


class PolicyHistoryError(ValueError):
    status_code = 400


CASH_TYPES = {"PREMIUM_RECEIVED", "REMITTANCE_PAID", "COMMISSION_RECEIVED"}


def lock_term(policy):
    """Lock the chain before its terms; preserve pending changes from callers."""
    with db.session.no_autoflush:
        identity = models.Policy.query.filter_by(id=policy.policy_id).with_for_update().first()
        terms = models.PolicyTerm.query.filter_by(policy_id=policy.policy_id).order_by(
            models.PolicyTerm.id,
        ).with_for_update().all()
    if identity is None or policy not in terms:
        raise PolicyHistoryError("Policy chain changed. Reload the policy before continuing.")
    if not sa.inspect(identity).modified:
        db.session.refresh(identity)
    if not sa.inspect(policy).modified:
        db.session.refresh(policy)
    return identity, terms


def require_current_term(policy):
    identity, terms = lock_term(policy)
    if identity.current_term_id != policy.id:
        raise PolicyHistoryError(
            "This policy term has been superseded. Historical issued terms are read-only; "
            "use the current term or an approved historical correction workflow."
        )
    return identity, terms


def lock_transaction(event):
    policy = db.session.get(models.PolicyTerm, event.policy_id)
    if policy is None:
        raise PolicyHistoryError("The transaction's policy no longer exists.")
    lock_term(policy)
    with db.session.no_autoflush:
        row = models.PolicyTransaction.query.filter_by(id=event.id).with_for_update().first()
        if row is None:
            raise PolicyHistoryError("Transaction changed. Reload before continuing.")
        if not sa.inspect(row).modified:
            db.session.refresh(row)
    return policy


def require_mutable_transaction(event, check_current=True):
    policy = lock_transaction(event)
    if check_current:
        require_current_term(policy)
    # A payment with no event attribution cannot safely be assigned to any one
    # transaction, so protect the entire term in that case.
    ledger = models.BillingLedger.query.filter(
        models.BillingLedger.policy_id == policy.id,
        sa.or_(
            models.BillingLedger.policy_event_id == event.id,
            models.BillingLedger.policy_event_id.is_(None),
        ),
    ).order_by(models.BillingLedger.id).with_for_update().all()
    items = models.StatementItem.query.filter(sa.or_(
        models.StatementItem.policy_event_id == event.id,
        models.StatementItem.ledger_entry_id.in_([row.id for row in ledger]),
        sa.and_(
            models.StatementItem.policy_id == policy.id,
            models.StatementItem.policy_event_id.is_(None),
            models.StatementItem.match_status != "unmatched",
        ),
    )).order_by(models.StatementItem.id).with_for_update().all()
    if (
        event.reconciled or event.status == "paid"
        or any(row.reconciled or row.entry_type in CASH_TYPES for row in ledger)
        or items
    ):
        raise PolicyHistoryError(
            "This transaction has matched, reconciled, or paid financial history and cannot be "
            "edited, deleted, or recalculated. Resolve statement matches/reconciliation through "
            "the authorized workflow; paid history requires an audited correction."
        )
    return policy


def require_mutable_term(policy):
    identity, terms = require_current_term(policy)
    events = models.PolicyTransaction.query.filter_by(policy_id=policy.id).order_by(
        models.PolicyTransaction.id,
    ).with_for_update().all()
    for event in events:
        require_mutable_transaction(event)
    rows = models.BillingLedger.query.filter_by(policy_id=policy.id).order_by(
        models.BillingLedger.id,
    ).with_for_update().all()
    if any(row.reconciled or row.entry_type in CASH_TYPES for row in rows):
        raise PolicyHistoryError("This policy has reconciled or paid ledger history and cannot be deleted or reverted.")
    if models.StatementItem.query.filter_by(policy_id=policy.id).with_for_update().first():
        raise PolicyHistoryError("This policy is linked to an insurer statement. Resolve its matches before changing history.")
    return identity, terms, events


def writing_user(policy):
    user = db.session.get(models.User, policy.writing_user_id) if policy.writing_user_id else None
    if user is None:
        raise PolicyHistoryError("A valid writing agent must be assigned before processing commission-bearing transactions.")
    if policy.branch_id is None:
        raise PolicyHistoryError("Assign the policy's owning branch before processing commission-bearing transactions.")
    return user.id


def lock_coverage_policy(shell):
    if shell is None:
        raise PolicyHistoryError("Coverage policy no longer exists. Reload before continuing.")
    column = models.PolicyTerm.auto_policy_id if isinstance(shell, models.AutoPolicy) else models.PolicyTerm.home_policy_id
    terms = models.PolicyTerm.query.filter(sa.or_(
        column == shell.id, models.PolicyTerm.id == shell.linked_policy_id,
    )).order_by(models.PolicyTerm.policy_id, models.PolicyTerm.id).all()
    for term in terms:
        require_current_term(term)
    type(shell).query.filter_by(id=shell.id).with_for_update().one()


def lock_commercial_coverage(coverage):
    if coverage is None:
        raise PolicyHistoryError("Commercial coverage no longer exists. Reload before continuing.")
    expected_term_id = coverage.policy_id
    if coverage.policy_id is not None:
        require_current_term(db.session.get(models.PolicyTerm, coverage.policy_id))
    models.CommercialPolicyCoverage.query.filter_by(id=coverage.id).with_for_update().one()
    db.session.refresh(coverage)
    if coverage.policy_id != expected_term_id:
        raise PolicyHistoryError("Commercial coverage was relinked. Reload before continuing.")


def guard_coverage_request(shell_model, in_scope):
    """Cover direct asset, detail, and change-log routes as well as bind."""
    from flask import request, jsonify, abort
    from app.auth import get_current_user

    if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
        return None
    # Legacy conversion's policy_id identifies a PolicyTerm, not a coverage shell.
    if request.endpoint.endswith(".convert_legacy_policy"):
        from app.api.utils import policy_in_scope
        term = db.session.get(models.PolicyTerm, (request.view_args or {}).get("policy_id"))
        if term is None or not policy_in_scope(get_current_user(), term):
            abort(404)
        try:
            require_current_term(term)
        except PolicyHistoryError as exc:
            db.session.rollback()
            return jsonify({"success": False, "error": str(exc)}), 400
        return None
    shell_id = (request.view_args or {}).get("policy_id")
    if shell_id is None or request.path.endswith("/changes/start"):
        return None
    shell = db.session.get(shell_model, shell_id)
    if shell is None or not in_scope(get_current_user(), shell):
        abort(404)
    try:
        lock_coverage_policy(shell)
        if request.path.endswith("/financials"):
            log_model = models.AutoChangeLog if shell_model is models.AutoPolicy else models.HomePolicyChangeLog
            log = db.session.get(log_model, request.view_args["log_id"])
            parent_field = "auto_policy_id" if shell_model is models.AutoPolicy else "home_policy_id"
            parent_id = getattr(log, parent_field) if log else None
            if log is None or parent_id != shell.id:
                abort(404)
            if log.linked_policy_event_id:
                require_mutable_transaction(db.session.get(models.PolicyTransaction, log.linked_policy_event_id))
            data = request.get_json(silent=True) or {}
            if "linked_policy_event_id" in data and data["linked_policy_event_id"] != log.linked_policy_event_id:
                if log.linked_policy_event_id is not None:
                    raise PolicyHistoryError("A bound coverage change cannot be detached or reassigned through financial edits.")
                event_id = data["linked_policy_event_id"]
                if not isinstance(event_id, int) or isinstance(event_id, bool):
                    raise PolicyHistoryError("A linked transaction ID must be an integer.")
                event = db.session.get(models.PolicyTransaction, event_id)
                if event is None or event.policy_id != shell.linked_policy_id:
                    raise PolicyHistoryError("The linked transaction must belong to this coverage policy's bound term.")
                require_mutable_transaction(event)
    except PolicyHistoryError as exc:
        db.session.rollback()
        return jsonify({"success": False, "error": str(exc)}), 400
    return None


def audit_history(operation, entity_type, entity_id, before, **changes):
    create_audit_log(
        db, operation, entity_type, entity_id,
        changes=json.loads(json.dumps({"before": before, **changes}, default=str)),
    )


def row_snapshot(row):
    return {attr.key: getattr(row, attr.key) for attr in sa.inspect(type(row)).column_attrs}


def delete_transaction_ledger(event):
    """Delete accruals, never detach their amounts from their provenance."""
    rows = models.BillingLedger.query.filter_by(policy_event_id=event.id).all()
    for row in rows:
        db.session.delete(row)
    db.session.flush()


def detach_coverage_events(event_ids):
    snapshots = []
    for model in (models.AutoChangeLog, models.HomePolicyChangeLog, models.CommercialCoverageChangeLog):
        rows = model.query.filter(model.linked_policy_event_id.in_(event_ids)).order_by(
            model.id,
        ).with_for_update().all()
        for row in rows:
            snapshots.append({"model": model.__tablename__, "row": row_snapshot(row)})
            row.linked_policy_event_id = None
    db.session.flush()
    return snapshots


def delete_term(policy):
    """Delete a mutable current term and restore only its immediate predecessor."""
    identity, terms, events = require_mutable_term(policy)
    others = [term for term in terms if term.id != policy.id]
    def key(term):
        return (term.start_date, term.term_sequence if term.term_sequence is not None else -1, term.id)
    predecessors = [term for term in others if term.start_date < policy.start_date]
    previous = max(predecessors, key=key) if predecessors else None
    if others and (previous is None or len(predecessors) != len(others)):
        raise PolicyHistoryError("This chain has later or ambiguous terms. Correct the chain before deleting its current term.")
    before = {
        "term": row_snapshot(policy), "identity": row_snapshot(identity),
        "transactions": [row_snapshot(event) for event in events],
        "allocations": [
            row_snapshot(row) for row in models.CommissionAllocation.query.filter(
                models.CommissionAllocation.transaction_id.in_([event.id for event in events]),
            ).all()
        ],
        "ledger": [row_snapshot(row) for row in models.BillingLedger.query.filter_by(policy_id=policy.id).all()],
    }
    event_ids = [event.id for event in events]
    # Keep independently stored coverage/documents; explicitly detach blocking
    # references before deleting the transaction/term they reference.
    before["coverage_links"] = detach_coverage_events(event_ids)
    models.BillingLedger.query.filter_by(policy_id=policy.id).delete(synchronize_session="fetch")
    models.ClientDocument.query.filter_by(policy_id=policy.id).update(
        {"policy_id": None}, synchronize_session="fetch",
    )
    models.ClientActivity.query.filter_by(related_policy_id=policy.id).update(
        {"related_policy_id": None}, synchronize_session="fetch",
    )
    models.Document.query.filter_by(policy_id=policy.id).update({"policy_id": None}, synchronize_session="fetch")
    models.CommercialPolicyCoverage.query.filter_by(policy_id=policy.id).update(
        {"policy_id": None}, synchronize_session="fetch",
    )
    for model in (models.AutoPolicy, models.HomePolicy):
        model.query.filter_by(linked_policy_id=policy.id).update(
            {"linked_policy_id": None, "policy_status": "quote"}, synchronize_session="fetch",
        )
    for event in events:
        db.session.delete(event)
    identity.current_term_id = None
    db.session.flush()
    db.session.delete(policy)
    db.session.flush()
    previous_info = None
    if previous:
        # Replay will refresh projections without promoting historical terms.
        identity.current_term_id = previous.id
        from app.services.policy.policy_event_handler import PolicyEventHandler
        PolicyEventHandler().rebuild_policy_state(previous)
        identity.refresh_cache_from_term(previous)
        previous_info = {
            "id": previous.id, "policy_number": previous.policy_number,
            "term_type": previous.term_type, "start_date": previous.start_date.isoformat(),
        }
    else:
        db.session.delete(identity)
    audit_history("delete", "policy", before["term"]["id"], before, prior_term_restored=previous_info)
    db.session.flush()
    return {
        "deleted": {
            "policy_id": before["term"]["id"], "policy_number": before["term"]["policy_number"],
            "term_type": before["term"]["term_type"], "events": len(events),
            "commission_allocations": len(before["allocations"]), "ledger_entries": len(before["ledger"]),
        },
        "prior_term_restored": previous_info,
    }
