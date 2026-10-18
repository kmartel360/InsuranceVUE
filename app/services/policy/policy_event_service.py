"""
Policy Event Service
====================
API-facing layer for ``PolicyTransaction`` creation (module/class names kept as
``PolicyEventService`` / ``policy_event_service`` for backward compatibility with
existing import sites; the underlying model is ``PolicyTransaction`` since the
Phase C rewrite dropped ``PolicyEvent``).

Routes in ``app/api/policy_event.py`` are thin: they parse the request,
call this service, then serialise and return the response.  All core
business logic lives in :mod:`~app.services.policy_event_handler`.

Design notes
------------
* Methods flush but do **not** commit — committing is the route's
  responsibility so that the DB write and HTTP response stay coupled.
* ``PolicyEventError`` carries a ``status_code`` so the route can map it to
  the right HTTP status without inspecting the message text.
* Directory creation (a post-commit filesystem side-effect) is intentionally
  kept in the route, not here.

Backward-compatibility re-exports
----------------------------------
``PolicyEventHandler``, ``create_activity_for_policy_event``, and
``rebuild_policy_state`` are re-exported from this module so that existing
import sites continue to work without changes.
"""

from __future__ import annotations

import logging
from datetime import date
from typing import Optional, Tuple

import models
from app.extensions import db
from app.services import ledger_service
from app.services.commissions.commission_calculator import CommissionCalculationError
from app.services.policy.policy_event_handler import (  # noqa: F401 — re-exported for backward compat
    PolicyEventHandler,
    create_activity_for_policy_event,
    rebuild_policy_state,
)

logger = logging.getLogger(__name__)


class PolicyEventError(Exception):
    """Raised for expected policy-event failures (bad input, conflicts, etc.)."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class PolicyEventService:
    """API-facing service for creating and managing policy events.

    All public methods flush the session but do **not** commit — that is the
    caller's responsibility.
    """

    # Fields required for every event type.
    # expiry_date is intentionally excluded — it is only meaningful for NBS/RWL
    # and is optional for endorsements, cancellations, and reinstatements.
    _BASE_REQUIRED = ['transaction_type', 'start_date', 'premium', 'statement_month']

    # Extra fields required only for NBS (creates a brand-new policy).
    _NBS_REQUIRED = [
        'client_customer_code', 'policy_number',
        'insurance_company_id', 'line_of_business_id',
    ]

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_date(value, field_name: str) -> date:
        """Coerce *value* to :class:`datetime.date`.

        Raises:
            PolicyEventError: If the value cannot be parsed.
        """
        if isinstance(value, date):
            return value
        try:
            return date.fromisoformat(str(value))
        except (ValueError, TypeError):
            raise PolicyEventError(
                f"Invalid date format for '{field_name}': expected YYYY-MM-DD"
            )

    @classmethod
    def _validate_base(cls, data: dict) -> None:
        """Raise :class:`PolicyEventError` if any base-required fields are absent."""
        missing = [f for f in cls._BASE_REQUIRED if f not in data]
        if missing:
            raise PolicyEventError(f"Missing required fields: {', '.join(missing)}")

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @classmethod
    def create_new_business(
        cls,
        data: dict,
        current_user=None,
    ) -> Tuple[models.PolicyTerm, models.PolicyTransaction]:
        """Create a new :class:`~models.PolicyTerm` and its ``NBS`` transaction.

        Args:
            data:         Validated request payload (dict).
            current_user: Authenticated :class:`~models.User`, or ``None``.

        Returns:
            ``(policy, event)`` — both flushed but not yet committed.

        Raises:
            PolicyEventError: Validation failure, duplicate policy number,
                              or client not found.
        """
        # Avoid circular import: PolicySchema imports db which imports extensions
        from app.api.schemas import PolicySchema

        cls._validate_base(data)

        missing_nbs = [f for f in cls._NBS_REQUIRED if f not in data]
        if missing_nbs:
            raise PolicyEventError(f"NBS requires: {', '.join(missing_nbs)}")

        client = models.Account.query.get(data['client_customer_code'])
        if not client:
            raise PolicyEventError(
                f"Client {data['client_customer_code']} not found",
                status_code=404,
            )

        if models.PolicyTerm.query.filter_by(policy_number=data['policy_number']).first():
            raise PolicyEventError(
                f"Policy number {data['policy_number']} already exists"
            )

        start_date = cls._parse_date(data['start_date'], 'start_date')
        expiry_date = cls._parse_date(data['expiry_date'], 'expiry_date')
        tx_date_raw = data.get('transaction_date')
        transaction_date = (
            cls._parse_date(tx_date_raw, 'transaction_date') if tx_date_raw else start_date
        )

        branch_id = data.get('branch_id') or (
            current_user.branch_id if current_user else None
        )
        writing_user_id = data.get('writing_user_id') or (
            current_user.id if current_user else None
        )
        commission_agreement_id = data.get('commission_agreement_id')
        commission_rate = float(data.get('commission_rate') or 0)

        policy_schema = PolicySchema()
        policy = policy_schema.load(
            {
                'policy_number': data['policy_number'],
                'client_customer_code': data['client_customer_code'],
                'insurance_company_id': data['insurance_company_id'],
                'line_of_business_id': data['line_of_business_id'],
                'start_date': start_date,
                'expiry_date': expiry_date,
                'premium': data['premium'],
                'latest_premium': data['premium'],
                'commission_rate': commission_rate,
                'commission_agreement_id': commission_agreement_id,
                'branch_id': branch_id,
                'writing_user_id': writing_user_id,
                'is_active': True,
                'is_renewal': False,
                'term_type': 'NBS',
                'policy_status': 'pending',  # unissued quote — issue() sets 'active'
            },
            session=db.session,
        )
        models.Policy.create_for_new_term(policy)  # adds+flushes policy.id too

        event_data: dict = {
            'transaction_type': 'NBS',
            'start_date': start_date,
            'expiry_date': expiry_date,
            'transaction_date': transaction_date,
            'premium': data['premium'],          # pass raw — handler coerces to Decimal
            'commission_rate': data.get('commission_rate'),
            'commission_agreement_id': commission_agreement_id,
            'statement_month': data['statement_month'],
            'user_id': current_user.id if current_user else None,
        }
        if 'activity' in data:
            event_data['activity_params'] = data['activity']

        handler = PolicyEventHandler()
        try:
            event = handler.create_event(policy=policy, event_data=event_data)
        except CommissionCalculationError as ce:
            raise PolicyEventError(f'Commission calculation failed: {ce}')

        # Ledger entries only apply to issued (non-quote) policies.
        if ledger_service.should_write_ledger_entries(policy, event):
            ledger_service.write_transaction_entries(policy, event)

        return policy, event

    @classmethod
    def create_event(
        cls,
        data: dict,
        current_user=None,
    ) -> Tuple[models.PolicyTerm, models.PolicyTransaction]:
        """Add a non-NBS transaction to an existing :class:`~models.PolicyTerm`.

        Args:
            data:         Validated request payload (dict).
                          Must include ``policy_id``.
            current_user: Authenticated :class:`~models.User`, or ``None``.

        Returns:
            ``(policy, event)`` — both flushed but not yet committed.

        Raises:
            PolicyEventError: Missing ``policy_id`` or policy not found.
        """
        cls._validate_base(data)

        if 'policy_id' not in data:
            raise PolicyEventError("policy_id required for non-NBS events")

        policy = models.PolicyTerm.query.get(data['policy_id'])
        if not policy:
            raise PolicyEventError(
                f"Policy {data['policy_id']} not found", status_code=404
            )

        tx_type = data['transaction_type'].upper()
        start_date = cls._parse_date(data['start_date'], 'start_date')
        expiry_date_raw = data.get('expiry_date')
        expiry_date = (
            cls._parse_date(expiry_date_raw, 'expiry_date') if expiry_date_raw else None
        )
        tx_date_raw = data.get('transaction_date')
        transaction_date = (
            cls._parse_date(tx_date_raw, 'transaction_date') if tx_date_raw else start_date
        )

        handler = PolicyEventHandler()
        try:
            event = handler.create_event(
                policy=policy,
                event_data={
                    'transaction_type': tx_type,
                    'start_date': start_date,
                    'expiry_date': expiry_date,
                    'transaction_date': transaction_date,
                    'premium': data['premium'],          # pass raw — handler coerces to Decimal
                    'commission_rate': data.get('commission_rate'),
                    'commission_agreement_id': data.get('commission_agreement_id'),
                    'statement_month': data['statement_month'],
                    'notes': data.get('notes'),
                    'user_id': current_user.id if current_user else None,
                    'activity_params': data.get('activity'),
                },
            )
        except CommissionCalculationError as ce:
            raise PolicyEventError(f'Commission calculation failed: {ce}')

        if ledger_service.should_write_ledger_entries(policy, event):
            ledger_service.write_transaction_entries(policy, event)
        return policy, event
