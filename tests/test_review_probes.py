"""Fresh design-review probes using the application's isolated PostgreSQL fixture.

Run: .venv/bin/python -m pytest tests/test_review_probes.py -q -rx

Strict xfails assert desirable invariants that the reviewed code currently breaks.
Unexpected passes mean the finding needs re-evaluation. Tests use the shared,
disposable PostgreSQL schema and never target the development or production DB.
No external services, production data, or files are used.
"""

import inspect
from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from marshmallow import ValidationError
from sqlalchemy import event as sa_event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import models
from app.extensions import db
from app.api import policy as policy_api
from app.api.schemas import (
    AccountMemberSchema, AccountSchema, CommissionStructureInputSchema,
    PolicyEventCreateSchema, PolicyListSchema, PolicySchema,
    TransactionFinancialInputsSchema,
)
from app.api.utils import account_in_scope
from app.services import member_service
from app.services.crm import account_crm_service, member_crm_service
from app.services.crm.additional_interest_service import CrmServiceError
from app.services.policy.policy_event_handler import PolicyEventHandler
from app.services.policy.policy_lifecycle_service import PolicyLifecycleError, PolicyLifecycleService
from app.utils.core.optimistic_locking import check_version, increment_version
from app.utils.document_service import DocumentService
from app.utils.query_optimization import load_commercial_coverage_flags


@pytest.fixture
def application(app, db, test_user):
    with patch.object(account_crm_service, 'account_in_scope', return_value=True), \
            patch.object(member_crm_service, 'account_in_scope', return_value=True), \
            patch.object(DocumentService, 'rename_client_directory'):
        yield app


def _actor():
    return models.User.query.order_by(models.User.id).first()


def make_account(code='123456', name='Original'):
    row = models.Account(customer_code=code, name=name, customer_type='personal')
    db.session.add(row)
    db.session.flush()
    return row


def make_term(owner, start=date(2026, 1, 1), issued=True, number=None):
    writer = models.User.query.order_by(models.User.id).first()
    row = models.PolicyTerm(
        client_customer_code=owner.customer_code,
        policy_number=number or f'REVIEW-{owner.customer_code}',
        start_date=start, expiry_date=date(start.year + 1, 1, 1),
        premium=Decimal('1000'), latest_premium=Decimal('1000'),
        policy_status='active' if issued else 'pending',
        issued_at=datetime(2026, 1, 1) if issued else None,
        writing_user_id=writer.id, branch_id=writer.branch_id,
    )
    models.Policy.create_for_new_term(row)
    return row


def add_transaction(term, kind, amount, effective):
    row = models.PolicyTransaction(
        policy_id=term.id, client_customer_code=term.client_customer_code,
        policy_number=term.policy_number, transaction_type=kind,
        premium=Decimal(str(amount)), start_date=effective,
    )
    db.session.add(row)
    db.session.flush()
    return row


def link(member, owner):
    row = models.AccountMemberLink(
        customer_code=owner.customer_code, member=member,
        member_type='insured', is_primary=True,
    )
    db.session.add(row)
    db.session.flush()
    return row


def test_control_new_policy_has_its_own_current_term(application):
    term = make_term(make_account())
    assert term.identity.current_term_id == term.id
    assert term.identity.client_customer_code == term.client_customer_code


def test_account_merge_moves_identity_and_is_atomic(application, caplog):
    target = make_account()
    source = make_account('654321')
    term = make_term(source)
    db.session.commit()
    term_id, identity_id = term.id, term.policy_id
    status = 200
    try:
        account_crm_service.merge_or_preview_accounts(
            db.session,
            actor=_actor(),
            customer_code=target.customer_code,
            other_code=source.customer_code,
            dry_run=False,
            preview_token=None,
            target_version=target.version,
            source_version=source.version,
        )
    except CrmServiceError as err:
        status = err.status_code
    if status >= 500:
        errors = [record.exc_info[1] for record in caplog.records if record.exc_info]
        if not any(
            isinstance(error, IntegrityError) and 'policy.client_customer_code' in str(error)
            for error in errors
        ):
            pytest.fail('Merge failed for an unexpected reason; inspect the captured error log.')
    db.session.expire_all()
    actual = {
        'status': status,
        'term_owner': db.session.get(models.PolicyTerm, term_id).client_customer_code,
        'identity_owner': db.session.get(models.Policy, identity_id).client_customer_code,
        'source_exists': db.session.get(models.Account, '654321') is not None,
    }
    assert actual == {
        'status': 200, 'term_owner': '123456',
        'identity_owner': '123456', 'source_exists': False,
    }


def test_member_edit_syncs_every_linked_account(application):
    first, second = make_account(name='Old Name'), make_account('654321', 'Old Name')
    member = models.AccountMember(first_name='Old', last_name='Name')
    db.session.add(member)
    link(member, first)
    link(member, second)
    db.session.commit()
    member_crm_service.update_account_member(
        db.session,
        actor=_actor(),
        customer_code=first.customer_code,
        member_id=member.id,
        body={'first_name': 'New', 'member_version': member.version},
    )
    assert (first.name, second.name) == ('New Name', 'New Name')


def test_removing_member_address_clears_account_projection(application):
    owner = make_account()
    owner.address1, owner.city = 'Old Street', 'Old City'
    member = models.AccountMember(first_name='Member', addresses=[])
    db.session.add(member)
    link(member, owner)
    member_service.sync_account(owner, clear_missing_address=True)
    assert (owner.address1, owner.city) == (None, None)


def test_relink_preserves_ended_relationship_interval(application):
    owner = make_account()
    member = models.AccountMember(first_name='Member')
    db.session.add(member)
    original = link(member, owner)
    original.end_date = date(2026, 6, 1)
    db.session.commit()
    member_crm_service.create_or_link_account_member(
        db.session,
        actor=_actor(),
        customer_code=owner.customer_code,
        body={'member_id': member.id, 'member_type': 'insured', 'account_version': owner.version},
    )
    db.session.refresh(original)
    assert original.end_date == date(2026, 6, 1)


def test_delete_endorsement_removes_its_ledger_impact(application):
    term = make_term(make_account())
    add_transaction(term, 'NBS', 1000, date(2026, 1, 1))
    endorsement = add_transaction(term, 'PCH', 100, date(2026, 2, 1))
    ledger = models.BillingLedger(
        policy_id=term.id, policy_event_id=endorsement.id,
        entry_type='COMMISSION_EARNED', amount=Decimal('10'),
        entry_date=date(2026, 2, 1), reconciled=False,
    )
    db.session.add(ledger)
    db.session.commit()
    with patch.object(PolicyEventHandler, '_revert_auto_change_if_linked'):
        PolicyEventHandler().delete_event(endorsement)
    db.session.commit()
    remaining = db.session.query(db.func.sum(models.BillingLedger.amount)).scalar() or 0
    assert remaining == 0


def test_backdated_inception_does_not_replace_later_restatement(application):
    term = make_term(make_account())
    add_transaction(term, 'RII', 2000, date(2026, 3, 1))
    term.latest_premium = Decimal('2000')
    with patch('app.services.commissions.commission_calculator.CommissionCalculator.calculate_for_transaction'):
        handler = PolicyEventHandler()
        handler.create_event(term, {
            'transaction_type': 'RII', 'start_date': '2026-02-01',
            'premium': 1500, 'statement_month': '2026-02',
        })
    after_create = term.latest_premium
    handler.rebuild_policy_state(term)
    assert after_create == term.latest_premium


def test_rebuilding_old_cancelled_term_does_not_repoint_current(application):
    old = make_term(make_account())
    old.is_active, old.policy_status = False, 'renewed'
    newer = models.PolicyTerm(
        client_customer_code=old.client_customer_code,
        policy_number=old.policy_number, start_date=date(2027, 1, 1),
        issued_at=datetime(2027, 1, 1), is_active=True, policy_status='active',
    )
    models.Policy.attach_renewal_term(old, newer)
    add_transaction(old, 'NBS', 1000, date(2026, 1, 1))
    add_transaction(old, 'XLC', -100, date(2026, 6, 1))
    with patch('app.services.commissions.commission_calculator.CommissionCalculator.calculate_for_transaction'):
        handler = PolicyEventHandler()
        with pytest.raises(ValueError, match='superseded'):
            handler.create_event(old, {
                'transaction_type': 'XLC', 'start_date': '2026-06-01',
                'premium': -100, 'statement_month': '2026-06',
            })
    handler.rebuild_policy_state(old)
    assert old.identity.current_term_id == newer.id


def test_renewal_carries_forward_policy_addresses(application):
    old = make_term(make_account())
    old.mailing_same_as_account = False
    old.mailing_address1 = 'Policy mailing address'
    old.risk_same_as_mailing = False
    old.risk_address1 = 'Different risk address'
    db.session.commit()
    data = {
        'action': 'renewal', 'start_date': date(2027, 1, 1),
        'expiry_date': date(2028, 1, 1), 'premium': Decimal('1200'),
        'statement_month': '2027-01',
    }
    with patch('app.services.commissions.commission_calculator.CommissionCalculator.calculate_for_transaction'):
        new, _ = PolicyLifecycleService.perform_action(old, data)
    assert (new.mailing_same_as_account, new.mailing_address1,
            new.risk_same_as_mailing, new.risk_address1) == (
        False, 'Policy mailing address', False, 'Different risk address',
    )


def test_issue_credits_writing_agent_not_operator(application, make_user):
    term = make_term(make_account(), issued=False)
    operator = make_user(email='operator-review@example.test')
    company = models.InsuranceCompany(name='Review insurer')
    lob = models.LineOfBusiness(name='Review commission LOB')
    db.session.add_all([company, lob])
    db.session.flush()
    agreement = models.CommissionCompanyAgreement(
        insurance_company_id=company.id, line_of_business_id=lob.id,
        commission_rate=Decimal('0.1'), effective_date=date(2020, 1, 1),
    )
    db.session.add(agreement)
    db.session.flush()
    term.commission_agreement_id = agreement.id
    term.insurance_company_id = company.id
    term.line_of_business_id = lob.id
    writer_id = term.writing_user_id
    add_transaction(term, 'NBS', 1000, date(2026, 1, 1))
    with patch('app.services.policy.policy_lifecycle_service.CommissionCalculator.calculate_for_transaction') as calc, \
            patch('app.services.policy.policy_lifecycle_service.ledger_service.write_transaction_entries'):
        PolicyLifecycleService.issue(term, {'statement_month': '2026-01'}, current_user=operator)
    assert calc.call_args.kwargs['user_id'] == writer_id


def test_same_version_cannot_be_committed_twice(application):
    owner = make_account()
    db.session.commit()
    with Session(db.engine) as first, Session(db.engine) as second:
        left = first.get(models.Account, owner.customer_code)
        right = second.get(models.Account, owner.customer_code)
        check_version(left, 1)
        check_version(right, 1)
        left.notes = 'first user'
        increment_version(left)
        first.commit()
        right.notes = 'second user'
        increment_version(right)
        from sqlalchemy.orm.exc import StaleDataError
        with pytest.raises(StaleDataError):
            second.commit()
        second.rollback()
    db.session.expire_all()
    assert db.session.get(models.Account, owner.customer_code).notes == 'first user'


def test_policy_schema_does_not_load_derived_financial_state(application):
    term = make_term(make_account())
    with pytest.raises(ValidationError):
        PolicySchema().load({'latest_premium': 1, 'is_active': False, 'policy_status': 'cancelled'},
                            instance=term, partial=True)
    assert (term.latest_premium, term.is_active, term.policy_status) == (
        Decimal('1000'), True, 'active',
    )


def test_unknown_premium_is_pending_and_not_allocated(application):
    term = make_term(make_account())
    with patch('app.services.commissions.commission_calculator.CommissionCalculator.calculate_for_transaction') as calc:
        transaction = PolicyEventHandler().create_event(term, {
            'transaction_type': 'PCH', 'start_date': '2026-02-01',
            'premium': None, 'statement_month': '2026-02',
        })
    assert (transaction.status, calc.call_count) == ('pending', 0)


def test_invalid_insured_replacement_preserves_existing_insured(application):
    term = make_term(make_account())
    member = models.AccountMember(first_name='Existing')
    db.session.add(member)
    db.session.flush()
    db.session.add(models.PolicyInsured(policy_id=term.id, member_id=member.id))
    db.session.commit()
    with application.test_request_context(json={'member_ids': [999999], 'version': term.version}):
        inspect.unwrap(policy_api.update_policy_insureds)(term)
    assert models.PolicyInsured.query.filter_by(policy_id=term.id).count() == 1


def test_account_premium_projection_keeps_explicit_zero(application):
    term = make_term(make_account())
    term.latest_premium = Decimal('0')
    db.session.flush()
    owner = db.session.get(models.Account, term.client_customer_code)
    assert AccountSchema().calculate_total_premium(owner) == 0


def test_member_contact_arrays_reject_invalid_shapes(application):
    schema = AccountMemberSchema()
    assert "phones" in schema.validate({"phones": "not-an-array"})
    assert "phones" in schema.validate({"phones": [{"type": "mobile"}]})
    assert schema.validate({"phones": [{"type": "mobile", "number": "555-0100"}]}) == {}


def test_contact_json_columns_reject_non_array_database_values(application):
    member = models.AccountMember(first_name="Contact", phones=[])
    db.session.add(member)
    db.session.commit()

    member.phones = {"type": "mobile", "number": "555-0100"}
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


@pytest.mark.parametrize("invalid_addresses", [{}, "", False, 0])
def test_member_address_column_rejects_non_array_database_values(application, invalid_addresses):
    member = models.AccountMember(first_name="Contact", addresses=[])
    db.session.add(member)
    db.session.commit()

    member.addresses = invalid_addresses
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()
    db.session.expire(member)
    assert member.addresses == []


def test_commission_percentages_have_durable_range_check(application):
    structure = models.CommissionStructure(
        code="DR14-RANGE", name="DR14 Range",
        brokerage_percentage=Decimal("-1"),
        branch_percentage=Decimal("101"),
        user_percentage=Decimal("0"),
    )
    db.session.add(structure)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_account_and_policy_schema_limits_match_model_contract(application):
    assert "name" in AccountSchema().validate({
        "customer_code": "123456", "name": "x" * 129,
    })
    assert PolicySchema().validate({
        "client_customer_code": "123456", "policy_number": "P" * 65,
        "start_date": "2026-01-01",
    })


def test_event_and_financial_schemas_reject_invalid_domain_values(application):
    event_schema = PolicyEventCreateSchema()
    base = {
        "transaction_type": "NBS", "start_date": "2026-01-01",
        "expiry_date": "2027-01-01", "client_customer_code": "123456",
        "policy_number": "DR14-POLICY", "insurance_company_id": 1,
        "line_of_business_id": 1,
    }
    assert "transaction_type" in event_schema.validate({**base, "transaction_type": "BAD"})
    assert "statement_month" in event_schema.validate({**base, "statement_month": "2026-13"})
    assert "statement_month" in event_schema.validate({**base, "statement_month": "2026-02-31"})
    assert "expiry_date" in event_schema.validate({
        **base, "expiry_date": "2026-01-01",
    })
    assert "premium" in TransactionFinancialInputsSchema().validate({"premium": "not-a-number"})
    assert "commission_rate" in TransactionFinancialInputsSchema().validate({
        "commission_rate": "1.01",
    })


def test_commission_structure_validation_matches_database_precision(application):
    schema = CommissionStructureInputSchema()
    valid = {
        "code": "DR14-VALID", "name": "DR14 Valid",
        "brokerage_percentage": "33.33", "branch_percentage": "33.33",
        "user_percentage": "33.34",
    }
    assert schema.validate(valid) == {}
    assert schema.validate({
        **valid, "user_percentage": "33.33",
    })


def test_control_metadata_lists_all_account_ownership_edges(application):
    references = {
        table.name
        for table in db.metadata.tables.values()
        for column in table.columns
        for fk in column.foreign_keys
        if fk.target_fullname == 'account.customer_code'
    }
    assert {'policy', 'policy_term', 'documents', 'client_document',
            'account_member_links', 'google_contact_clients', 'referral'} <= references


@pytest.mark.parametrize("term_count", [1, 25, 100])
def test_policy_coverage_flag_loads_in_one_batch(application, term_count):
    owner = make_account()
    terms = [
        make_term(
            owner,
            start=date(2026, (index % 12) + 1, 1),
            number=f'REVIEW-LIST-{term_count}-{index}',
        )
        for index in range(term_count)
    ]
    db.session.add(models.CommercialPolicyCoverage(policy_id=terms[0].id))
    db.session.flush()
    statements = []

    def capture(conn, cursor, statement, params, context, many):
        statements.append(statement)

    sa_event.listen(db.engine, 'before_cursor_execute', capture)
    try:
        load_commercial_coverage_flags(terms)
        dumped = PolicyListSchema(
            many=True, only=['id', 'has_commercial_coverage'],
        ).dump(terms)
    finally:
        sa_event.remove(db.engine, 'before_cursor_execute', capture)
    assert len(statements) == 1, f'{len(statements)} SQL statements for {len(terms)} terms'
    assert dumped[0]['has_commercial_coverage'] is True
    assert all(not row['has_commercial_coverage'] for row in dumped[1:])


@pytest.mark.parametrize("term_count", [1, 25, 100])
def test_policy_list_is_paginated_and_omits_unrequested_relationships(
    client, auth_headers, db, application, term_count,
):
    owner = make_account()
    terms = [
        make_term(owner, number=f'REVIEW-PAGE-{term_count}-{index:03}')
        for index in range(term_count)
    ]
    db.session.add(models.CommercialPolicyCoverage(policy_id=terms[0].id))
    db.session.commit()

    statements = []

    def capture(conn, cursor, statement, params, context, many):
        statements.append(statement)

    sa_event.listen(db.engine, 'before_cursor_execute', capture)
    try:
        response = client.get('/api/policies?per_page=100&page=1', headers=auth_headers)
    finally:
        sa_event.remove(db.engine, 'before_cursor_execute', capture)
    assert response.status_code == 200
    payload = response.get_json()
    assert payload['pagination'] == {
        'total': term_count, 'page': 1, 'limit': 100, 'pages': 1,
    }
    assert len(payload['data']) == term_count
    assert all('events' not in row and 'client_name' not in row for row in payload['data'])
    assert payload['data'][0]['has_commercial_coverage'] is True
    assert len(statements) <= 10, f'{term_count} terms required {len(statements)} queries'

    if term_count == 100:
        included = client.get(
            '/api/policies?include=events,client&page=1&per_page=1',
            headers=auth_headers,
        )
        assert included.status_code == 200
        included_policy = included.get_json()['data'][0]
        assert included_policy['events'] == []
        assert included_policy['client_name'] == owner.name


def test_account_policy_summaries_gate_transaction_history(application):
    owner = make_account()
    term = make_term(owner)
    db.session.add(models.PolicyTransaction(
        policy_id=term.id, transaction_type='NBS',
    ))
    db.session.commit()

    statements = []

    def capture(conn, cursor, statement, params, context, many):
        statements.append(statement)

    sa_event.listen(db.engine, 'before_cursor_execute', capture)
    try:
        summary = AccountSchema(only=['policies']).dump(owner)
    finally:
        sa_event.remove(db.engine, 'before_cursor_execute', capture)
    assert 'events' not in summary['policies'][0]
    assert not any('FROM policy_transactions' in statement for statement in statements)

    with_events = AccountSchema(
        only=['policies'], include_events=True,
    ).dump(owner)
    assert len(with_events['policies'][0]['events']) == 1


def test_member_audit_filters_contact_json_before_pagination(
    asgi_client, admin_headers, db,
):
    members = []
    for index in range(100):
        member = models.AccountMember(
            first_name=f'Member{index:03}',
            phones=[{'type': 'mobile', 'number': f'555-{index:04}'}] if index % 2 == 0 else [],
            emails=[{'type': 'work', 'email': f'member{index}@example.test'}]
            if index % 3 == 0 else [],
            addresses=[{'type': 'mailing', 'address1': f'{index} Main'}]
            if index % 5 == 0 else [],
        )
        members.append(member)
    db.session.add_all(members)
    db.session.flush()
    contact_owner = models.User.query.first()
    google = models.GoogleContact(
        user_id=contact_owner.id,
        google_resource_name='people/audit-fallback',
        phone_numbers=[{'type': 'mobile', 'value': '555-9999'}],
        emails=[{'type': 'work', 'value': 'fallback@example.test'}],
        google_address1='99 Main',
    )
    db.session.add(google)
    db.session.flush()
    members[1].google_contact_id = google.id
    db.session.commit()

    for flag, expected_total, key in (
        ('missing_phone', 49, 'has_phone'),
        ('missing_email', 65, 'has_email'),
        ('missing_address', 79, 'has_address'),
    ):
        statements = []

        def capture(conn, cursor, statement, params, context, many):
            statements.append(statement)

        sa_event.listen(db.engine, 'before_cursor_execute', capture)
        try:
            response = asgi_client.get(
                f'/api/members/audit?{flag}=true&page=2&per_page=10',
                headers=admin_headers,
            )
        finally:
            sa_event.remove(db.engine, 'before_cursor_execute', capture)

        assert response.status_code == 200, response.json()
        data = response.json()['data']
        assert data['total'] == expected_total
        assert data['page'] == 2 and len(data['members']) == 10
        assert all(not member[key] for member in data['members'])
        assert len(statements) <= 7, f'{flag} required {len(statements)} queries'
        assert any(' LIMIT ' in statement.upper() for statement in statements)


def test_new_account_is_visible_to_its_branch_agent(application):
    brokerage = models.Brokerage(name='Review brokerage')
    db.session.add(brokerage)
    db.session.flush()
    branch = models.Branch(name='Review branch', office_code='REVIEW', brokerage_id=brokerage.id)
    db.session.add(branch)
    db.session.flush()
    user = models.User(
        email='review@example.test', password='synthetic-only', active=True,
        branch_id=branch.id, brokerage_id=brokerage.id, user_level='agent',
    )
    db.session.add(user)
    db.session.commit()
    created_payload = account_crm_service.create_account(
        db.session,
        actor=user,
        raw_payload={
            'customer_code': '123456',
            'name': 'New account',
            'customer_type': 'personal',
        },
    )
    created = db.session.get(models.Account, created_payload['customer_code'])
    assert account_in_scope(user, created)


def test_member_detail_supports_auto_driver_roles(application):
    member = models.AccountMember(first_name='Driver', last_name='Person')
    db.session.add(member)
    db.session.flush()
    auto = models.AutoPolicy(
        policy_number='AUTO-REVIEW', insured_name='Driver Person', start_date=date(2026, 1, 1),
    )
    db.session.add(auto)
    db.session.flush()
    db.session.add(models.AutoDriver(
        auto_policy_id=auto.id, member_id=member.id, first_name='Driver',
        last_name='Person', added_date=date(2026, 1, 1), role='principal',
    ))
    db.session.commit()
    detail = member_crm_service.get_member_detail(db.session, user=_actor(), member_id=member.id)
    assert detail['id'] == member.id


def test_deleting_home_endorsement_restores_coverage(application):
    term = make_term(make_account())
    add_transaction(term, 'NBS', 1000, date(2026, 1, 1))
    endorsement = add_transaction(term, 'PCH', 100, date(2026, 2, 1))
    home = models.HomePolicy(
        policy_number=term.policy_number, insured_name='Review',
        start_date=term.start_date, linked_policy_id=term.id,
    )
    db.session.add(home)
    db.session.flush()
    term.home_policy_id = home.id
    detail = models.HomePolicyDetail(
        home_policy_id=home.id, policy_type='homeowner', dwelling_limit=Decimal('600000'),
    )
    log = models.HomePolicyChangeLog(
        home_policy_id=home.id, effective_date=date(2026, 2, 1),
        before_state={'policy_type': 'homeowner', 'dwelling_limit': 500000},
        after_state={'policy_type': 'homeowner', 'dwelling_limit': 600000},
        linked_policy_event_id=endorsement.id,
    )
    db.session.add_all([detail, log])
    db.session.commit()
    with patch.object(PolicyEventHandler, '_revert_auto_change_if_linked'):
        PolicyEventHandler().delete_event(endorsement)
    db.session.commit()
    db.session.refresh(detail)
    assert detail.dwelling_limit == Decimal('500000')


def test_member_merge_does_not_discard_duplicate_only_contacts(application):
    survivor = models.AccountMember(first_name='Survivor', phones=[], emails=[], addresses=[])
    duplicate = models.AccountMember(
        first_name='Duplicate', phones=[{'type': 'mobile', 'number': '555-0100'}],
        emails=[{'type': 'work', 'email': 'review@example.com'}],
    )
    db.session.add_all([survivor, duplicate])
    db.session.commit()
    member_crm_service.execute_member_merge(
        db.session,
        actor=_actor(),
        survivor_id=survivor.id,
        duplicate_id=duplicate.id,
        survivor_version=survivor.version,
        duplicate_version=duplicate.version,
        overrides={},
        primary_choices={},
        preview_token=None,
    )
    assert survivor.phones == [{'type': 'mobile', 'number': '555-0100'}]


@pytest.mark.parametrize('delete_method', ['ordinary', 'hard_delete'])
def test_deleting_historical_term_keeps_actual_current_term(application, delete_method):
    original = make_term(make_account(), start=date(2024, 1, 1))
    original.is_active, original.policy_status = False, 'renewed'
    middle = models.PolicyTerm(
        client_customer_code=original.client_customer_code, policy_number=original.policy_number,
        start_date=date(2025, 1, 1), is_active=False, policy_status='renewed',
    )
    models.Policy.attach_renewal_term(original, middle)
    current = models.PolicyTerm(
        client_customer_code=original.client_customer_code, policy_number=original.policy_number,
        start_date=date(2026, 1, 1), is_active=True, policy_status='active',
    )
    models.Policy.attach_renewal_term(middle, current)
    db.session.commit()
    identity_id, current_id = original.policy_id, current.id
    with application.test_request_context(json={'version': middle.version}):
        if delete_method == 'ordinary':
            response = inspect.unwrap(policy_api.delete_policy)(middle)
            assert response[1] == 400
        else:
            with pytest.raises(PolicyLifecycleError, match='superseded'):
                PolicyLifecycleService.hard_delete(middle.id)
    identity = db.session.get(models.Policy, identity_id)
    assert identity.current_term_id == current_id
    assert db.session.get(models.PolicyTerm, middle.id) is not None


def test_deleting_last_nbs_does_not_leave_empty_identity(application):
    term = make_term(make_account())
    transaction = add_transaction(term, 'NBS', 1000, term.start_date)
    identity_id = term.policy_id
    with patch.object(PolicyEventHandler, '_revert_auto_change_if_linked'):
        PolicyEventHandler().delete_event(transaction)
    db.session.commit()
    assert db.session.get(models.Policy, identity_id) is None


def test_account_detail_edit_roundtrip_preserves_unedited_ownership_and_notes(application):
    owner = make_account()
    owner.notes = 'Existing account notes'
    writer = models.User.query.order_by(models.User.id).first()
    expected_ownership = writer.brokerage_id, writer.branch_id, writer.id
    owner.brokerage_id, owner.branch_id, owner.writing_user_id = expected_ownership
    db.session.commit()
    detail = account_crm_service.get_account_detail(db.session, user=_actor(), customer_code=owner.customer_code)
    drawer_payload = {
        'version': detail['version'],
        'notes': detail.get('notes') or None,
        'brokerage_id': detail.get('brokerage_id'),
        'branch_id': detail.get('branch_id'),
        'writing_user_id': detail.get('writing_user_id'),
    }
    account_crm_service.update_account(
        db.session,
        actor=_actor(),
        customer_code=owner.customer_code,
        request_data=drawer_payload,
    )
    assert (owner.notes, owner.brokerage_id, owner.branch_id, owner.writing_user_id) == (
        'Existing account notes', *expected_ownership,
    )
