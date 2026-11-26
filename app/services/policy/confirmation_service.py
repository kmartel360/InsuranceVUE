"""Shared financial readiness rules, separate from policy lifecycle state."""

import re

NONFINANCIAL_TYPES = frozenset({'NRW', 'LAP'})


def is_financially_ready(policy, event):
    return (
        policy.issued_at is not None
        and event.transaction_type not in NONFINANCIAL_TYPES
        and event.premium is not None
        and event.statement_month is not None
        and re.fullmatch(r'\d{4}-(0[1-9]|1[0-2])', event.statement_month) is not None
    )


def confirmation_status(policy, event):
    if policy.issued_at is None:
        return 'pending'
    if event.transaction_type in NONFINANCIAL_TYPES or is_financially_ready(policy, event):
        return 'confirmed'
    return 'pending'


def validate_edit(event, values):
    from app.validation import DomainValidationError as ValidationError

    if event.status in {'confirmed', 'paid'} and event.transaction_type not in NONFINANCIAL_TYPES:
        errors = {
            field: ['Confirmed transaction inputs cannot be cleared.']
            for field in ('premium', 'statement_month')
            if field in values and values[field] is None
        }
        if errors:
            raise ValidationError(errors)


def clear_finances(event):
    from app.extensions import db
    from app.services.policy import history_service

    history_service.require_mutable_transaction(event)
    history_service.delete_transaction_ledger(event)
    for allocation in event.allocations:
        db.session.delete(allocation)
    event.actual_commission = None
    event.gross_commission = None
