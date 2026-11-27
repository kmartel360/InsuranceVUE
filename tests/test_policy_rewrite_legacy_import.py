from datetime import date, datetime
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import sqlalchemy as sa
import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations

from app import AppRuntime

import models
from app.services.policy import rewrite_analytics
from app.services.policy.rewrite_auto_quote_service import (
    financial_summary,
    opening_transaction_type,
)
from app.services.policy.rewrite_documents.service import list_generated_documents
from app.services.policy.rewrite_legacy_import import LegacyImportError, drift_report, run_import
from app.services.policy.rewrite_legacy_import import cli as legacy_import_cli
from app.services.policy.rewrite_legacy_import.cli import _report_text
from app.services.policy.rewrite_legacy_import.service import convert_imported_commercial
from migrations.versions import legacy_policy_rewrite_import_001 as import_migration
from tests.factories import make_account, make_member, make_policy


def _legacy_transaction(db, term, kind, *, effective_date, premium, month):
    gross = Decimal(premium) * Decimal("0.10")
    transaction = models.PolicyTransaction(
        policy_id=term.id,
        client_customer_code=term.client_customer_code,
        policy_number=term.policy_number,
        transaction_type=kind,
        transaction_date=effective_date,
        start_date=effective_date,
        expiry_date=term.expiry_date,
        premium=Decimal(premium),
        commission_rate=Decimal("0.10"),
        gross_commission=gross,
        actual_commission=gross * Decimal("0.60"),
        statement_month=month,
        status="confirmed",
        line_of_business_id=term.line_of_business_id,
        insurance_company_id=term.insurance_company_id,
        commission_agreement_id=term.commission_agreement_id,
        branch_id=term.branch_id,
        writing_user_id=term.writing_user_id,
    )
    db.session.add(transaction)
    db.session.flush()
    for recipient, percentage, amount in (
        ("brokerage", "10.00", gross * Decimal("0.10")),
        ("branch", "30.00", gross * Decimal("0.30")),
        ("agent", "60.00", gross * Decimal("0.60")),
    ):
        db.session.add(models.CommissionAllocation(
            transaction_id=transaction.id,
            recipient_type=recipient,
            percentage=Decimal(percentage),
            amount=amount,
        ))
    return transaction


def _issued_legacy_root_renewal(db, test_user):
    account = make_account(
        db,
        brokerage_id=test_user.brokerage_id,
        branch_id=test_user.branch_id,
        writing_user_id=test_user.id,
    )
    company = models.InsuranceCompany(name="Legacy import insurer")
    line = models.LineOfBusiness(
        name="Legacy import Auto",
        business_segment="personal",
        coverage_type="auto",
    )
    db.session.add_all([company, line])
    db.session.flush()
    company_agreement = models.CommissionCompanyAgreement(
        insurance_company_id=company.id,
        line_of_business_id=line.id,
        transaction_types="NBS,RWL",
        commission_rate=Decimal("0.10"),
        effective_date=date(2020, 1, 1),
    )
    brokerage_agreement = models.BrokerageBranchAgreement(
        brokerage_id=account.brokerage_id,
        branch_id=account.branch_id,
        transaction_type="RWL",
        brokerage_percentage=Decimal("10.00"),
        effective_date=date(2020, 1, 1),
        is_active=True,
    )
    user_agreement = models.UserCommissionAgreement(
        branch_id=account.branch_id,
        user_id=test_user.id,
        transaction_type="RWL",
        user_percentage=Decimal("60.00"),
        effective_date=date(2020, 1, 1),
        is_active=True,
    )
    db.session.add_all([company_agreement, brokerage_agreement, user_agreement])
    db.session.flush()

    term = make_policy(
        db,
        account,
        policy_number="LEGACY-RWL-1",
        start_date=date(2026, 1, 1),
        expiry_date=date(2027, 1, 1),
        policy_status="active",
        term_type="RWL",
        premium=Decimal("1000.00"),
        latest_premium=Decimal("1000.00"),
        commission_rate=Decimal("0.10"),
        issued_at=datetime(2026, 1, 1),
        insurance_company_id=company.id,
        line_of_business_id=line.id,
        commission_agreement_id=company_agreement.id,
        branch_id=account.branch_id,
        writing_user_id=test_user.id,
    )
    member = make_member(db, account, member_type="insured", is_primary=True)
    db.session.add(models.PolicyInsured(policy_id=term.id, member_id=member.id))
    _legacy_transaction(
        db, term, "RWL",
        effective_date=term.start_date,
        premium="1000.00",
        month="2026-01",
    )
    _legacy_transaction(
        db, term, "PCH",
        effective_date=date(2026, 3, 1),
        premium="100.00",
        month="2026-03",
    )
    _legacy_transaction(
        db, term, "XLC",
        effective_date=date(2026, 4, 1),
        premium="-1100.00",
        month="2026-04",
    )
    _legacy_transaction(
        db, term, "REI",
        effective_date=date(2026, 4, 15),
        premium="1100.00",
        month="2026-04",
    )
    db.session.commit()
    chain = db.session.get(models.Policy, term.policy_id)
    return account, chain, term


def _set_rewrite_import_switch(db, enabled: bool):
    row = models.SystemSettings.query.filter_by(key="policy_rewrite.enabled").first()
    if row is None:
        db.session.add(models.SystemSettings(
            key="policy_rewrite.enabled",
            value="true" if enabled else "false",
            value_type="bool",
            category="system",
        ))
    else:
        row.value = "true" if enabled else "false"
    db.session.commit()


def _enable_rewrite_import(db):
    _set_rewrite_import_switch(db, True)


def _disable_rewrite_import(db):
    _set_rewrite_import_switch(db, False)


def test_root_imported_renewal_opening_type_and_analytics():
    quote = SimpleNamespace(
        import_source="legacy_import",
        commission_basis={"transaction_type": "RWL"},
        renewal_of_id=None,
        policy_number="LEGACY-RWL-1",
        client_customer_code="123456",
    )
    assert opening_transaction_type(quote) == "RWL"

    earning = rewrite_analytics._earning_row(
        SimpleNamespace(
            id=1,
            transaction_type="PCH",
            effective_date=date(2026, 3, 1),
            statement_month="2026-03",
            premium=Decimal("100.00"),
            agreement_snapshot={"company": {"rate": "0.10"}},
            gross_commission=Decimal("10.00"),
            agent_amount=Decimal("6.00"),
            reconciled=False,
            reconciled_at=None,
            reconciled_by_rel=None,
        ),
        quote,
        SimpleNamespace(name="Test Account", customer_type="personal"),
        SimpleNamespace(name="Test Insurer"),
        SimpleNamespace(name="Auto"),
        "policy",
    )
    assert earning["is_renewal"] is True
    assert financial_summary(
        [SimpleNamespace(transaction_type="RWL", premium=Decimal("0.00"), status="pending")],
        opening_premium_unrecorded=True,
    ) == {
        "premium_complete": False,
        "net_term_premium": None,
        "pending_transactions": 1,
    }


def test_legacy_import_dry_run_commit_reconcile_and_idempotency(app, db, test_user):
    account, chain, term = _issued_legacy_root_renewal(db, test_user)
    legacy_opening = models.PolicyTransaction.query.filter_by(policy_id=term.id, transaction_type="RWL").one()
    legacy_change = models.PolicyTransaction.query.filter_by(policy_id=term.id, transaction_type="PCH").one()
    legacy_opening.transaction_type = "REW"
    legacy_change.transaction_type = "RII"
    db.session.commit()
    _disable_rewrite_import(db)

    dry_run = run_import(operator="Import Operator", chain_id=chain.id)
    assert dry_run["ready"] == 1, dry_run["chains"]
    assert dry_run["chains"][0]["transactions_imported"] == 4
    assert dry_run["global_switch_enabled"] is False
    assert models.PolicyRewriteQuote.query.count() == 0
    assert account.policy_rewrite_enabled is False

    _enable_rewrite_import(db)
    committed = run_import(operator="Import Operator", commit=True, chain_id=chain.id)
    assert committed["imported"] == 1
    assert account.policy_rewrite_enabled is True

    quote = models.PolicyRewriteQuote.query.filter_by(legacy_policy_term_id=term.id).one()
    opening = models.PolicyRewriteTransaction.query.filter_by(
        quote_id=quote.id,
        transaction_type="RWL",
    ).one()
    assert quote.renewal_of_id is None
    assert quote.import_source == "legacy_import"
    assert opening.legacy_transaction_id == legacy_opening.id
    assert models.PolicyRewriteChange.query.filter_by(
        quote_id=quote.id,
        legacy_transaction_id=legacy_change.id,
    ).count() == 1
    assert models.PolicyRewriteLifecycleTransaction.query.filter_by(
        quote_id=quote.id,
        transaction_type="XLC_REV",
    ).count() == 1

    report = drift_report(chain_id=chain.id)
    assert report["imported_terms_checked"] == 1
    assert report["differences"] == [], report["differences"]

    rerun = run_import(operator="Import Operator", commit=True, chain_id=chain.id)
    assert rerun["skipped"] == 1
    assert models.PolicyRewriteQuote.query.count() == 1


def test_legacy_import_pins_form_contract_with_unrecorded_assets(app, db, test_user):
    _account, chain, term = _issued_legacy_root_renewal(db, test_user)
    line = db.session.get(models.LineOfBusiness, term.line_of_business_id)
    form = models.CoverageBuilderRewriteForm(
        name="Commercial import form",
        definition={"schema_version": 1, "pages": [], "specialty_pages": []},
        published_version=2,
        created_by="Test",
        updated_by="Test",
    )
    db.session.add(form)
    db.session.flush()
    db.session.add(models.CoverageBuilderRewriteFormVersion(
        form_id=form.id,
        number=2,
        name=form.name,
        definition=form.definition,
        published_by="Test",
    ))
    line.coverage_builder_rewrite_form_id = form.id
    db.session.commit()
    _enable_rewrite_import(db)

    dry_run = run_import(operator="Import Operator", chain_id=chain.id)
    assert dry_run["ready"] == 1, dry_run["chains"]
    assert models.PolicyRewriteQuote.query.count() == 0

    result = run_import(operator="Import Operator", commit=True, chain_id=chain.id)
    assert result["imported"] == 1, result["chains"]
    quote = models.PolicyRewriteQuote.query.filter_by(legacy_policy_term_id=term.id).one()
    assert quote.assets_unrecorded is True
    assert quote.contract_data == {
        "schema_version": 1,
        "form_id": form.id,
        "form_version": 2,
        "policy_answers": {},
        "policy_locked_answers": {},
        "policy_specialty_pages": [],
        "locations": [],
    }
    revision = models.PolicyRewriteRevision.query.filter_by(
        quote_id=quote.id, revision_type="issue",
    ).one()
    assert revision.contract_snapshot["contract_data"] == quote.contract_data
    assert drift_report(chain_id=chain.id)["differences"] == []


def test_legacy_import_blocks_unpublished_form_without_saving(db, test_user):
    account, chain, term = _issued_legacy_root_renewal(db, test_user)
    form = models.CoverageBuilderRewriteForm(
        name="Unpublished import form",
        definition={"schema_version": 1, "pages": [], "specialty_pages": []},
        published_version=0,
        created_by="Test",
        updated_by="Test",
    )
    db.session.add(form)
    db.session.flush()
    line = db.session.get(models.LineOfBusiness, term.line_of_business_id)
    line.coverage_builder_rewrite_form_id = form.id
    db.session.commit()
    _enable_rewrite_import(db)

    result = run_import(operator="Import Operator", commit=True, chain_id=chain.id)

    assert result["blocked"] == 1
    assert any("Assign a published" in error for error in result["chains"][0]["errors"])
    assert models.PolicyRewriteQuote.query.count() == 0
    assert account.policy_rewrite_enabled is False


@pytest.mark.parametrize("coverage_type", ["home", "auto", "commercial"])
def test_imported_assets_can_be_corrected_without_financial_changes(
    compat_asgi_client, db, test_user, admin_headers, coverage_type,
):
    _account, chain, term = _issued_legacy_root_renewal(db, test_user)
    line = db.session.get(models.LineOfBusiness, term.line_of_business_id)
    line.coverage_type = coverage_type
    if coverage_type == "commercial":
        line.business_segment = "commercial"
    db.session.commit()
    _enable_rewrite_import(db)
    result = run_import(operator="Import Operator", commit=True, chain_id=chain.id)
    assert result["imported"] == 1, result["chains"]
    quote = models.PolicyRewriteQuote.query.filter_by(legacy_policy_term_id=term.id).one()
    if coverage_type == "home":
        assert quote.contract_data == {"schema_version": 2, "locations": []}
    original_revisions = {
        row.id: deepcopy(row.contract_snapshot)
        for row in models.PolicyRewriteRevision.query.filter_by(quote_id=quote.id)
    }
    financial_queries = [
        sa.select(model.__table__).where(model.quote_id == quote.id).order_by(model.id)
        for model in (models.PolicyRewriteTransaction, models.PolicyRewriteLifecycleTransaction)
    ]
    original_financials = [
        deepcopy(db.session.execute(query).mappings().all()) for query in financial_queries
    ]
    changes_before = models.PolicyRewriteChange.query.count()
    correction = (
        {"schema_version": 2, "locations": [{
            "location_id": "recorded-location",
            "policy_type": "tenant",
            "property": {"risk_address": "10 Main Street"},
            "coverages": [],
        }]}
        if coverage_type == "home"
        else {"commercial_schema_version": 1, "operations": {"description": "Manually recorded business"}}
        if coverage_type == "commercial"
        else {"vehicles": [{
            "vehicle_key": "recorded-vehicle", "year": 2024, "make": "Honda", "model": "Civic",
        }], "drivers": []}
    )
    version = quote.version
    response = compat_asgi_client.put(
        f"/api/accounts/{quote.client_customer_code}/policy-rewrite/quotes/{quote.id}/assets",
        headers=admin_headers,
        json={"version": version, "contract_data": correction},
    )
    assert response.status_code == 200, response.json
    assert response.json["data"]["quote"]["assets_unrecorded"] is False
    assert models.PolicyRewriteChange.query.count() == changes_before
    assert [
        db.session.execute(query).mappings().all() for query in financial_queries
    ] == original_financials
    from app.services.policy.rewrite_change_service import active_tip, issued_snapshot

    assert issued_snapshot(quote, active_tip(quote))["contract_data"] == response.json["data"]["quote"]["contract_data"]
    for identifier, snapshot in original_revisions.items():
        assert db.session.get(models.PolicyRewriteRevision, identifier).contract_snapshot == snapshot
    stale = compat_asgi_client.put(
        f"/api/accounts/{quote.client_customer_code}/policy-rewrite/quotes/{quote.id}/assets",
        headers=admin_headers,
        json={"version": version, "contract_data": correction},
    )
    assert stale.status_code == 409


def test_convert_imported_commercial_replaces_assets_without_changing_policy_history(
    compat_asgi_client, db, test_user, admin_headers,
):
    account, chain, term = _issued_legacy_root_renewal(db, test_user)
    line = db.session.get(models.LineOfBusiness, term.line_of_business_id)
    line.business_segment = "commercial"
    line.coverage_type = "commercial"
    form = models.CoverageBuilderRewriteForm(
        name="Old commercial form",
        definition={"schema_version": 1, "pages": [], "specialty_pages": []},
        published_version=1, created_by="Test", updated_by="Test",
    )
    db.session.add(form)
    db.session.flush()
    db.session.add(models.CoverageBuilderRewriteFormVersion(
        form_id=form.id, number=1, name=form.name,
        definition=form.definition, published_by="Test",
    ))
    line.coverage_builder_rewrite_form_id = form.id
    db.session.commit()
    _enable_rewrite_import(db)
    assert run_import(operator="Import Operator", commit=True, chain_id=chain.id)["imported"] == 1
    quote = models.PolicyRewriteQuote.query.filter_by(legacy_policy_term_id=term.id).one()
    assert quote.contract_data["form_id"] == form.id

    with pytest.raises(LegacyImportError, match="configured for the coded Commercial"):
        convert_imported_commercial(line_id=line.id, operator="Conversion Operator", commit=True)
    line.coverage_builder_rewrite_form_id = None
    db.session.commit()
    snapshot_models = (
        models.PolicyRewriteRevision, models.PolicyRewriteChange, models.PolicyRewriteCancellation,
    )
    before_snapshots = {
        model: {row.id: deepcopy(row.contract_snapshot) for row in model.query.filter_by(quote_id=quote.id)}
        for model in snapshot_models
    }
    queries = [
        sa.select(model.__table__).order_by(model.id)
        for model in (
            models.PolicyRewriteTransaction, models.PolicyRewriteLifecycleTransaction,
            models.PolicyTransaction, models.CommissionAllocation,
        )
    ]
    before_financials = [deepcopy(db.session.execute(query).mappings().all()) for query in queries]
    original_contract = deepcopy(quote.contract_data)
    original_version = quote.version
    dry_run = convert_imported_commercial(line_id=line.id, operator="Conversion Operator")
    assert dry_run["converted"] == 1
    assert quote.contract_data == original_contract
    assert quote.version == original_version
    assert models.AuditLog.query.filter_by(operator="Conversion Operator").count() == 0

    quote.assets_unrecorded = False
    db.session.commit()
    with pytest.raises(LegacyImportError, match="unrecorded builder assets"):
        convert_imported_commercial(line_id=line.id, operator="Conversion Operator", commit=True)
    assert quote.contract_data == original_contract
    quote.assets_unrecorded = True
    db.session.commit()
    committed = convert_imported_commercial(line_id=line.id, operator="Conversion Operator", commit=True)
    assert committed["converted"] == 1
    assert quote.assets_unrecorded is True
    assert quote.contract_data["commercial_schema_version"] == 1
    assert "form_id" not in quote.contract_data
    for model, snapshots in before_snapshots.items():
        for identifier, original in snapshots.items():
            saved = db.session.get(model, identifier).contract_snapshot
            assert saved["contract_data"] == quote.contract_data
            assert {key: value for key, value in saved.items() if key != "contract_data"} == {
                key: value for key, value in original.items() if key != "contract_data"
            }
    assert models.AuditLog.query.filter_by(operator="Conversion Operator").count() == 1
    path = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes/{quote.id}"
    assert compat_asgi_client.get(path, headers=admin_headers).json["data"]["contract_type"] == "commercial"
    corrected = deepcopy(quote.contract_data)
    corrected["operations"]["description"] = "Manually recorded after conversion"
    response = compat_asgi_client.put(
        path + "/assets", headers=admin_headers,
        json={"version": quote.version, "contract_data": corrected},
    )
    assert response.status_code == 200, response.json
    assert response.json["data"]["quote"]["assets_unrecorded"] is False
    current = compat_asgi_client.get(path + "/changes", headers=admin_headers).json["data"]["latest_contract"]
    assert current["contract_data"]["operations"]["description"] == "Manually recorded after conversion"
    assert [db.session.execute(query).mappings().all() for query in queries] == before_financials
    repeat = convert_imported_commercial(line_id=line.id, operator="Conversion Operator", commit=True)
    assert repeat["converted"] == 0
    assert repeat["already_coded"] == 1
    assert quote.contract_data["operations"]["description"] == "Manually recorded after conversion"


def test_legacy_import_preserves_rounded_allocations_and_rebuilds_commission_basis(
    app, db, test_user,
):
    _account, chain, term = _issued_legacy_root_renewal(db, test_user)
    opening = models.PolicyTransaction.query.filter_by(
        policy_id=term.id, transaction_type="RWL",
    ).one()
    opening_branch = models.CommissionAllocation.query.filter_by(
        transaction_id=opening.id, recipient_type="branch",
    ).one()
    opening_branch.percentage = Decimal("30.01")
    opening_branch.amount += Decimal("0.01")

    change = models.PolicyTransaction.query.filter_by(
        policy_id=term.id, transaction_type="PCH",
    ).one()
    change_branch = models.CommissionAllocation.query.filter_by(
        transaction_id=change.id, recipient_type="branch",
    ).one()
    change_branch.percentage = Decimal("32.00")
    change_branch.amount += Decimal("0.01")
    db.session.commit()
    _enable_rewrite_import(db)

    result = run_import(operator="Import Operator", commit=True, chain_id=chain.id)

    assert result["imported"] == 1, result["chains"]
    quote = models.PolicyRewriteQuote.query.filter_by(legacy_policy_term_id=term.id).one()
    assert quote.commission_basis["brokerage"]["percentage"] == "10.00"
    assert quote.commission_basis["branch"]["percentage"] == "30.00"
    assert quote.commission_basis["agent"]["percentage"] == "60.00"

    imported_opening = models.PolicyRewriteTransaction.query.filter_by(
        legacy_transaction_id=opening.id,
    ).one()
    imported_change = models.PolicyRewriteTransaction.query.filter_by(
        legacy_transaction_id=change.id,
    ).one()
    assert imported_opening.branch_amount == opening_branch.amount
    assert imported_opening.agreement_snapshot["branch"]["percentage"] == "30.01"
    assert imported_change.branch_amount == change_branch.amount
    assert imported_change.agreement_snapshot["branch"]["percentage"] == "32.00"
    assert drift_report(chain_id=chain.id)["differences"] == []


def test_legacy_import_blocks_allocation_amount_difference_over_one_cent(db, test_user):
    _account, chain, term = _issued_legacy_root_renewal(db, test_user)
    opening = models.PolicyTransaction.query.filter_by(
        policy_id=term.id, transaction_type="RWL",
    ).one()
    branch = models.CommissionAllocation.query.filter_by(
        transaction_id=opening.id, recipient_type="branch",
    ).one()
    branch.amount += Decimal("0.02")
    db.session.commit()

    result = run_import(operator="Import Operator", chain_id=chain.id)

    assert result["blocked"] == 1
    assert any(
        "allocation amounts do not total gross commission within $0.01" in error
        for error in result["chains"][0]["errors"]
    )


def test_legacy_import_blocks_rounded_opening_split_without_active_agreements(db, test_user):
    account, chain, term = _issued_legacy_root_renewal(db, test_user)
    opening = models.PolicyTransaction.query.filter_by(
        policy_id=term.id, transaction_type="RWL",
    ).one()
    branch = models.CommissionAllocation.query.filter_by(
        transaction_id=opening.id, recipient_type="branch",
    ).one()
    branch.percentage = Decimal("30.01")
    models.BrokerageBranchAgreement.query.filter_by(
        brokerage_id=account.brokerage_id,
        branch_id=account.branch_id,
        transaction_type="RWL",
    ).one().end_date = date(2025, 12, 31)
    models.UserCommissionAgreement.query.filter_by(
        branch_id=account.branch_id,
        user_id=account.writing_user_id,
        transaction_type="RWL",
    ).one().end_date = date(2025, 12, 31)
    db.session.commit()

    result = run_import(operator="Import Operator", chain_id=chain.id)

    assert result["blocked"] == 1
    assert any(
        "rounded allocation percentages and no active agreements" in error
        for error in result["chains"][0]["errors"]
    )


def test_legacy_import_keeps_named_insured_with_ended_link_on_same_account(app, db, test_user):
    account, chain, term = _issued_legacy_root_renewal(db, test_user)
    insured = models.PolicyInsured.query.filter_by(policy_id=term.id).one()
    link = models.AccountMemberLink.query.filter_by(
        customer_code=account.customer_code, member_id=insured.member_id,
    ).one()
    link.end_date = date(2026, 8, 5)
    replacement = make_member(db, account, first_name="Same", last_name="Name", is_primary=True)
    db.session.commit()
    _enable_rewrite_import(db)

    result = run_import(operator="Import Operator", commit=True, chain_id=chain.id)

    assert result["imported"] == 1, result["chains"]
    quote = models.PolicyRewriteQuote.query.filter_by(legacy_policy_term_id=term.id).one()
    assert [row["member_id"] for row in quote.named_insureds] == [insured.member_id]
    assert replacement.id not in [row["member_id"] for row in quote.named_insureds]


def test_legacy_import_blocks_named_insured_never_linked_to_account(db, test_user):
    _account, chain, term = _issued_legacy_root_renewal(db, test_user)
    other_account = make_account(db)
    stranger = make_member(db, other_account, first_name="Other", last_name="Account")
    db.session.add(models.PolicyInsured(policy_id=term.id, member_id=stranger.id))
    db.session.commit()

    result = run_import(operator="Import Operator", chain_id=chain.id)

    assert result["blocked"] == 1
    assert any(
        "Every named insured must be an insured or entity linked to this account" in error
        for error in result["chains"][0]["errors"]
    )


def test_legacy_import_dry_run_preserves_skipped_status(db):
    account = make_account(db)
    chain = models.Policy(
        client_customer_code=account.customer_code,
        policy_status="pending",
    )
    db.session.add(chain)
    db.session.commit()

    report = run_import(operator="Import Operator", chain_id=chain.id)

    assert report["candidate_chains"] == 1
    assert report["skipped"] == 1
    assert report["ready"] == 0
    assert report["chains"][0]["status"] == "skipped"


def test_legacy_import_cli_report_formats():
    report = {
        "mode": "dry_run",
        "chains": [{"chain_id": 42, "status": "blocked", "errors": ["missing allocation"]}],
    }
    assert '"chain_id": 42' in _report_text(report, "json")
    csv_report = _report_text(report, "csv")
    assert "chain_id" in csv_report
    assert "missing allocation" in csv_report


def test_legacy_import_cli_is_registered(app):
    result = app.test_cli_runner().invoke(
        args=["policy-rewrite", "import-legacy", "--help"],
    )
    assert result.exit_code == 0
    assert "--operator" in result.output
    assert "--commit" in result.output
    assert "--drift-report" in result.output


def test_legacy_import_cli_option_bindings(monkeypatch):
    app = AppRuntime({}, Path("."))
    legacy_import_cli.register_cli(app)
    runner = app.test_cli_runner()
    import_calls = []
    drift_calls = []

    def fake_import(**kwargs):
        import_calls.append(kwargs)
        return {"mode": "dry_run", "blocked": 0, "chains": []}

    def fake_drift_report(**kwargs):
        drift_calls.append(kwargs)
        return {"mode": "drift_report", "differences": []}

    monkeypatch.setattr(legacy_import_cli, "run_import", fake_import)
    monkeypatch.setattr(legacy_import_cli, "drift_report", fake_drift_report)

    dry_run = runner.invoke(
        args=["policy-rewrite", "import-legacy", "--operator", "Test Operator", "--dry-run"],
    )
    assert dry_run.exit_code == 0, dry_run.output
    assert import_calls == [{
        "operator": "Test Operator",
        "commit": False,
        "account_code": None,
        "chain_id": None,
    }]

    drift = runner.invoke(
        args=[
            "policy-rewrite",
            "import-legacy",
            "--operator",
            "Test Operator",
            "--drift-report",
        ],
    )
    assert drift.exit_code == 0, drift.output
    assert drift_calls == [{"account_code": None, "chain_id": None}]


def test_legacy_import_migration_round_trip_matches_models(db):
    connection = db.session.connection()
    with Operations.context(MigrationContext.configure(connection)):
        import_migration.downgrade()
        inspector = sa.inspect(connection)
        assert "legacy_policy_term_id" not in {
            column["name"] for column in inspector.get_columns("policy_rewrite_quotes")
        }
        import_migration.upgrade()

    inspector = sa.inspect(connection)
    for model in (
        models.PolicyRewriteQuote,
        models.PolicyRewriteTransaction,
        models.PolicyRewriteLifecycleTransaction,
        models.PolicyRewriteChange,
        models.PolicyRewriteCancellation,
    ):
        assert {column["name"] for column in inspector.get_columns(model.__tablename__)} == {
            column.name for column in model.__table__.columns
        }
    quote_columns = {
        column["name"]: column for column in inspector.get_columns("policy_rewrite_quotes")
    }
    assert quote_columns["brokerage_branch_agreement_id"]["nullable"]
    assert quote_columns["user_commission_agreement_id"]["nullable"]


def test_legacy_import_creates_prior_term_stub_for_pre_term_change(app, db, test_user):
    account, chain, term = _issued_legacy_root_renewal(db, test_user)
    prior_change = _legacy_transaction(
        db, term, "PCH",
        effective_date=date(2025, 12, 1),
        premium="50.00",
        month="2025-12",
    )
    db.session.commit()
    _enable_rewrite_import(db)

    result = run_import(operator="Import Operator", commit=True, chain_id=chain.id)

    assert result["imported"] == 1, result["chains"]
    row = result["chains"][0]
    assert row["historical_stubs"] == 1
    assert row["transactions_imported"] == 6
    stub = models.PolicyRewriteQuote.query.filter_by(
        import_source="legacy_import", is_historical_stub=True,
    ).one()
    imported_term = models.PolicyRewriteQuote.query.filter_by(legacy_policy_term_id=term.id).one()
    assert (stub.start_date, stub.expiry_date) == (date(2025, 12, 1), term.start_date)
    assert stub.opening_premium_unrecorded is True
    assert stub.renewal_status == "renewed"
    assert imported_term.renewal_of_id == stub.id
    assert models.PolicyRewriteTransaction.query.filter_by(
        quote_id=stub.id,
        legacy_transaction_id=prior_change.id,
        transaction_type="PCH",
    ).count() == 1
    assert drift_report(chain_id=chain.id)["differences"] == []


def test_legacy_import_marks_missing_opening_premium_unrecorded(app, db, test_user):
    account, chain, term = _issued_legacy_root_renewal(db, test_user)
    opening = models.PolicyTransaction.query.filter_by(
        policy_id=term.id, transaction_type="RWL",
    ).one()
    db.session.delete(opening)
    term.premium = Decimal("0.00")
    term.latest_premium = Decimal("0.00")
    db.session.commit()
    _enable_rewrite_import(db)

    result = run_import(operator="Import Operator", commit=True, chain_id=chain.id)

    assert result["imported"] == 1, result["chains"]
    quote = models.PolicyRewriteQuote.query.filter_by(legacy_policy_term_id=term.id).one()
    imported_opening = models.PolicyRewriteTransaction.query.filter_by(
        quote_id=quote.id, transaction_type="RWL",
    ).one()
    assert quote.opening_premium_unrecorded is True
    assert quote.premium == Decimal("0.00")
    assert imported_opening.status == "pending"
    assert imported_opening.legacy_transaction_id is None
    assert financial_summary(
        [imported_opening],
        opening_premium_unrecorded=quote.opening_premium_unrecorded,
    )["premium_complete"] is False
    assert drift_report(chain_id=chain.id)["differences"] == []


def test_legacy_import_rolls_back_chain_and_enrollment_after_mapping_failure(
    app, db, test_user, monkeypatch,
):
    account, chain, _term = _issued_legacy_root_renewal(db, test_user)
    _enable_rewrite_import(db)

    def fail_link_documents(_term, _quote):
        raise LegacyImportError("Simulated document-link failure.")

    monkeypatch.setattr(
        "app.services.policy.rewrite_legacy_import.service._link_documents",
        fail_link_documents,
    )
    result = run_import(operator="Import Operator", commit=True, chain_id=chain.id)

    assert result["blocked"] == 1
    assert result["chains"][0]["errors"] == ["Simulated document-link failure."]
    assert models.PolicyRewriteQuote.query.count() == 0
    assert models.PolicyRewriteTransaction.query.count() == 0
    assert models.PolicyRewriteLifecycleTransaction.query.count() == 0
    assert account.policy_rewrite_enabled is False
    assert models.AuditLog.query.count() == 0


def test_legacy_import_commit_refuses_disabled_global_switch(app, db, test_user):
    account, chain, _term = _issued_legacy_root_renewal(db, test_user)
    _disable_rewrite_import(db)

    result = run_import(operator="Import Operator", commit=True, chain_id=chain.id)

    assert result["blocked"] == 1
    assert result["chains"][0]["errors"] == [
        "The global policy_rewrite.enabled switch is off; no chain was imported."
    ]
    assert models.PolicyRewriteQuote.query.count() == 0
    assert account.policy_rewrite_enabled is False
    assert models.AuditLog.query.count() == 0


def test_drift_report_detects_changed_financials(app, db, test_user):
    _account, chain, term = _issued_legacy_root_renewal(db, test_user)
    _enable_rewrite_import(db)
    assert run_import(operator="Import Operator", commit=True, chain_id=chain.id)["imported"] == 1
    opening = models.PolicyTransaction.query.filter_by(policy_id=term.id, transaction_type="RWL").one()
    opening.premium = Decimal("1100.00")
    db.session.commit()

    report = drift_report(chain_id=chain.id)

    assert {
        (row["legacy_transaction_id"], row["field"])
        for row in report["differences"]
    } >= {(opening.id, "premium")}


def test_legacy_client_documents_do_not_block_full_chain_import(app, db, test_user):
    account, chain, term = _issued_legacy_root_renewal(db, test_user)
    term.is_active = False
    term.policy_status = "renewed"
    db.session.flush()
    renewal = models.PolicyTerm(
        client_customer_code=account.customer_code,
        policy_number=term.policy_number,
        start_date=date(2027, 1, 1),
        expiry_date=date(2028, 1, 1),
        policy_status="active",
        term_type="RWL",
        premium=Decimal("1200.00"),
        latest_premium=Decimal("1200.00"),
        commission_rate=Decimal("0.10"),
        issued_at=datetime(2027, 1, 1),
        insurance_company_id=term.insurance_company_id,
        line_of_business_id=term.line_of_business_id,
        commission_agreement_id=term.commission_agreement_id,
        branch_id=term.branch_id,
        writing_user_id=term.writing_user_id,
    )
    models.Policy.attach_renewal_term(term, renewal)
    insured = models.PolicyInsured.query.filter_by(policy_id=term.id).one()
    db.session.add(models.PolicyInsured(policy_id=renewal.id, member_id=insured.member_id))
    _legacy_transaction(
        db, renewal, "RWL",
        effective_date=renewal.start_date,
        premium="1200.00",
        month="2027-01",
    )
    legacy_documents = [
        models.ClientDocument(
            client_customer_code=account.customer_code,
            policy_id=policy_term.id,
            filename=f"legacy-term-{policy_term.id}.pdf",
        )
        for policy_term in (term, renewal)
    ]
    category = models.DocumentCategory(name="Policy documents", category_type="client_document")
    db.session.add(category)
    db.session.flush()
    current_document = models.Document(
        client_customer_code=account.customer_code,
        policy_id=term.id,
        document_category_id=category.id,
        document_type="client",
        filename="policy.pdf",
        stored_filename="policy.pdf",
        file_path="fixtures/policy.pdf",
    )
    db.session.add_all([*legacy_documents, current_document])
    db.session.commit()

    dry_run = run_import(operator="Import Operator", chain_id=chain.id)
    assert dry_run["ready"] == 1, dry_run["chains"]
    assert dry_run["chains"][0]["terms_imported"] == 2
    assert dry_run["chains"][0]["transactions_imported"] == 5
    assert models.PolicyRewriteQuote.query.count() == 0
    assert account.policy_rewrite_enabled is False
    assert current_document.policy_id == term.id
    assert current_document.policy_rewrite_quote_id is None

    _enable_rewrite_import(db)
    result = run_import(operator="Import Operator", commit=True, chain_id=chain.id)
    assert result["imported"] == 1, result["chains"]
    assert result["chains"][0]["terms_imported"] == 2
    assert result["chains"][0]["transactions_imported"] == 5
    assert account.policy_rewrite_enabled is True

    imported_term = models.PolicyRewriteQuote.query.filter_by(legacy_policy_term_id=term.id).one()
    imported_renewal = models.PolicyRewriteQuote.query.filter_by(legacy_policy_term_id=renewal.id).one()
    assert imported_term.renewal_of_id is None
    assert imported_term.renewal_source_snapshot is None
    assert imported_renewal.renewal_of_id == imported_term.id
    assert imported_renewal.renewal_source_snapshot is not None
    assert (imported_term.start_date, imported_term.expiry_date) == (term.start_date, term.expiry_date)
    assert (imported_renewal.start_date, imported_renewal.expiry_date) == (renewal.start_date, renewal.expiry_date)

    source_ids = {
        row.id for row in models.PolicyTransaction.query.filter(
            models.PolicyTransaction.policy_id.in_([term.id, renewal.id]),
        ).all()
    }
    quote_ids = [imported_term.id, imported_renewal.id]
    mapped_ids = {
        row.legacy_transaction_id for row in models.PolicyRewriteTransaction.query.filter(
            models.PolicyRewriteTransaction.quote_id.in_(quote_ids),
        ).all()
    } | {
        row.legacy_transaction_id for row in models.PolicyRewriteLifecycleTransaction.query.filter(
            models.PolicyRewriteLifecycleTransaction.quote_id.in_(quote_ids),
        ).all()
    }
    assert mapped_ids == source_ids
    for document, policy_term in zip(legacy_documents, (term, renewal)):
        assert document.policy_id == policy_term.id
        assert document.filename == f"legacy-term-{policy_term.id}.pdf"
    assert current_document.policy_id is None
    assert current_document.policy_rewrite_quote_id == imported_term.id
    assert current_document.file_path == "fixtures/policy.pdf"
    assert [document.id for document in list_generated_documents(imported_term)] == [current_document.id]
