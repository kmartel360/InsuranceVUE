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
from app.validation import DomainValidationError as ValidationError
from sqlalchemy import event as sa_event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import models
from app.extensions import db
from app.schemas.crm_internal import (
    calculate_account_total_premium,
    dump_account,
    dump_policy_term_summaries,
    validate_account_create,
    validate_member_profile,
    validate_policy_term_input,
)
from app.services.auth.rbac import account_in_scope
from app.services import member_service
from app.services.crm import account_crm_service, member_crm_service
from app.services.crm.additional_interest_service import CrmServiceError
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
        validate_policy_term_input({
            'client_customer_code': term.client_customer_code,
            'policy_number': term.policy_number,
            'start_date': '2026-01-01',
            'latest_premium': 1,
            'is_active': False,
            'policy_status': 'cancelled',
        })
    assert (term.latest_premium, term.is_active, term.policy_status) == (
        Decimal('1000'), True, 'active',
    )


def test_account_premium_projection_keeps_explicit_zero(application):
    term = make_term(make_account())
    term.latest_premium = Decimal('0')
    db.session.flush()
    owner = db.session.get(models.Account, term.client_customer_code)
    assert calculate_account_total_premium(owner) == 0


def test_member_contact_arrays_reject_invalid_shapes(application):
    with pytest.raises(ValidationError) as err1:
        validate_member_profile({"phones": "not-an-array"})
    assert "phones" in err1.value.messages
    with pytest.raises(ValidationError) as err2:
        validate_member_profile({"phones": [{"type": "mobile"}]})
    assert "phones" in err2.value.messages
    assert validate_member_profile({"phones": [{"type": "mobile", "number": "555-0100"}]}) == {
        "phones": [{"type": "mobile", "number": "555-0100"}]
    }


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
    with pytest.raises(ValidationError) as account_err:
        validate_account_create({
            "customer_code": "123456", "name": "x" * 129,
        })
    assert "name" in account_err.value.messages
    with pytest.raises(ValidationError) as policy_err:
        validate_policy_term_input({
            "client_customer_code": "123456", "policy_number": "P" * 65,
            "start_date": "2026-01-01",
        })
    assert "policy_number" in policy_err.value.messages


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
        dumped = dump_policy_term_summaries(
            terms, only=['id', 'has_commercial_coverage'],
        )
    finally:
        sa_event.remove(db.engine, 'before_cursor_execute', capture)
    assert len(statements) == 1, f'{len(statements)} SQL statements for {len(terms)} terms'
    assert dumped[0]['has_commercial_coverage'] is True
    assert all(not row['has_commercial_coverage'] for row in dumped[1:])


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
        summary = dump_account(owner, only=['policies'])
    finally:
        sa_event.remove(db.engine, 'before_cursor_execute', capture)
    assert 'events' not in summary['policies'][0]
    assert not any('FROM policy_transactions' in statement for statement in statements)

    with_events = dump_account(
        owner, only=['policies'], include_events=True,
    )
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
