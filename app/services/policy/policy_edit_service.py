"""Validated quote inputs and issued-policy metadata edits."""

from app.validation import DomainValidationError as ValidationError

import models
from app.extensions import db
from app.services.policy import history_service
from app.services.policy.policy_event_handler import PolicyEventHandler
from app.utils.core.optimistic_locking import check_version, increment_version


ISSUED_INPUTS = {
    'branch_id', 'writing_user_id', 'commission_rate',
    'commission_agreement_id', 'insurance_company_id', 'line_of_business_id',
    'start_date', 'expiry_date', 'premium',
}


def validate_context(policy, values, operator, creation=False):
    from app.api.utils import _branch_in_scope

    branch_id = values.get('branch_id', policy.branch_id)
    if creation or {'branch_id', 'writing_user_id'}.intersection(values):
        branch = db.session.get(models.Branch, branch_id) if branch_id else None
        if branch is None or not branch.is_active:
            raise ValidationError({'branch_id': ['Select a valid active branch.']})
        if not _branch_in_scope(operator, branch.id, branch):
            raise ValidationError({'branch_id': ['The selected branch is outside your access scope.']})
        writer_id = values.get('writing_user_id', policy.writing_user_id)
        writer = db.session.get(models.User, writer_id) if writer_id else None
        if writer is None or not writer.active or writer.branch_id != branch.id:
            raise ValidationError({'writing_user_id': ['Select an active writing agent in the owning branch.']})
    servicer_id = values.get('servicing_user_id', policy.servicing_user_id)
    if servicer_id and (creation or {'branch_id', 'servicing_user_id'}.intersection(values)):
        servicer = db.session.get(models.User, servicer_id)
        branch = db.session.get(models.Branch, branch_id) if branch_id else None
        servicing_branch = servicer.branch if servicer else None
        if (
            servicer is None or not servicer.active or branch is None
            or servicing_branch is None or servicing_branch.brokerage_id != branch.brokerage_id
        ):
            raise ValidationError({'servicing_user_id': ['Select an active servicing agent in the owning brokerage.']})
    for field, model in (
        ('insurance_company_id', models.InsuranceCompany),
        ('line_of_business_id', models.LineOfBusiness),
        ('commission_agreement_id', models.CommissionCompanyAgreement),
    ):
        selected_id = values.get(field, getattr(policy, field))
        if (creation or field in values) and selected_id is not None and db.session.get(model, selected_id) is None:
            raise ValidationError({field: ['The selected record does not exist.']})
    agreement_id = values.get('commission_agreement_id', policy.commission_agreement_id)
    if agreement_id and (creation or {'insurance_company_id', 'line_of_business_id', 'commission_agreement_id'}.intersection(values)):
        agreement = db.session.get(models.CommissionCompanyAgreement, agreement_id)
        if agreement is not None and (
            agreement.insurance_company_id != values.get('insurance_company_id', policy.insurance_company_id)
            or agreement.line_of_business_id != values.get('line_of_business_id', policy.line_of_business_id)
        ):
            raise ValidationError({'commission_agreement_id': ['Agreement must match the selected insurer and line of business.']})
    start = values.get('start_date', policy.start_date)
    expiry = values.get('expiry_date', policy.expiry_date)
    if start and expiry and expiry <= start:
        raise ValidationError({'expiry_date': ['Expiry must be after the start date.']})


def update_policy(policy, values, operator):
    history_service.require_current_term(policy)
    if 'version' in values:
        check_version(policy, values['version'])
    if policy.issued_at is not None:
        forbidden = sorted(ISSUED_INPUTS.intersection(values))
        if forbidden:
            raise history_service.PolicyHistoryError(
                f"Fields {', '.join(forbidden)} are locked after issue; use an explicit policy command."
            )
    else:
        history_service.require_mutable_term(policy)
    validate_context(policy, values, operator)
    events = []
    if policy.issued_at is None:
        events = models.PolicyTransaction.query.filter_by(policy_id=policy.id).all()
        if any(event.transaction_type != 'NBS' for event in events):
            raise history_service.PolicyHistoryError('A quote contains non-inception transactions. Correct its history before editing.')
    before = {
        'policy': history_service.row_snapshot(policy),
        'transactions': [{
            'transaction': history_service.row_snapshot(event),
            'ledger': [history_service.row_snapshot(row) for row in event.ledger_entries],
            'allocations': [history_service.row_snapshot(row) for row in event.allocations],
        } for event in events],
    }
    previous_version = policy.version
    for field, value in values.items():
        if field != 'version':
            setattr(policy, field, value)
    if policy.issued_at is None:
        for event in events:
            for field in (
                'policy_number', 'start_date', 'expiry_date', 'premium', 'commission_rate',
                'commission_agreement_id', 'insurance_company_id', 'line_of_business_id',
                'branch_id', 'writing_user_id',
            ):
                setattr(event, field, getattr(policy, field))
            event.status = 'pending'
            from app.services.policy.confirmation_service import clear_finances
            clear_finances(event)
        PolicyEventHandler().rebuild_policy_state(policy)
    elif policy.identity:
        policy.identity.refresh_cache_from_term(policy)
    if policy.version == previous_version:
        increment_version(policy)
    history_service.audit_history('update', 'policy', policy.id, before)
    db.session.flush()
    return policy
