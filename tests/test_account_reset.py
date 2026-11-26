from datetime import date
from pathlib import Path

import pytest
import sqlalchemy as sa

import models
from app.services import test_account_reset_service as service
from app.utils.documents.file_storage import FileStorageService
from tests.factories import make_account, make_auto_policy, make_member, make_policy, make_policy_event
from tests.test_policy_rewrite_auto_quotes import _rewrite_auto_setup, _quote_payload


@pytest.fixture(autouse=True)
def storage(tmp_path, monkeypatch):
    root = tmp_path / "documents"
    root.mkdir()
    monkeypatch.setattr(FileStorageService, "BASE_UPLOAD_DIR", root)
    return root


def enable(db):
    setting = models.SystemSettings(
        key=service.SETTING, category="system", value_type="bool", value="true",
    )
    db.session.add(setting)
    db.session.commit()
    return setting


def preview(asgi_client, code, headers):
    response = asgi_client.get(f"/api/accounts/{code}/test-reset", headers=headers)
    payload = response.json() if callable(response.json) else response.json
    assert response.status_code == 200, payload
    return payload["data"]["preview"]


def reset(asgi_client, code, headers, loaded):
    return asgi_client.request(
        "DELETE",
        f"/api/accounts/{code}/test-reset",
        headers=headers,
        json={
            "version": loaded["version"], "confirmation_code": code,
            "preview_token": loaded["preview_token"],
        },
    )


def test_reset_is_admin_only_disabled_by_default_and_requires_test_marker(asgi_client, db, admin_headers, auth_headers):
    account = make_account(db)
    code = account.customer_code
    version = account.version
    path = f"/api/accounts/{code}/test-reset"
    assert asgi_client.get(path).status_code == 401
    assert asgi_client.get(path, headers=auth_headers).status_code == 403
    assert asgi_client.request("DELETE", path, headers=auth_headers, json={}).status_code == 403
    initial = asgi_client.get(path, headers=admin_headers)
    assert initial.json()["data"]["enabled"] is False
    mark = {"version": version, "confirmation_code": code, "is_test_data": True}
    assert asgi_client.put(path, headers=admin_headers, json=mark).status_code == 403
    enable(db)
    assert asgi_client.put(path, headers=admin_headers, json={**mark, "confirmation_code": "000000"}).status_code == 422
    assert asgi_client.request("DELETE", path, headers=admin_headers, json={
        "version": version, "confirmation_code": code, "preview_token": "a" * 64,
    }).status_code == 409
    response = asgi_client.put(path, headers=admin_headers, json=mark)
    assert response.status_code == 200, response.json()
    assert response.json()["data"]["is_test_data"] is True
    assert response.json()["data"]["version"] > mark["version"]
    assert models.AuditLog.query.filter_by(entity_type="account", operation="update").count() == 1


def test_account_create_cannot_silently_mark_itself_as_test_data(asgi_client, db, admin_headers, test_user):
    response = asgi_client.post("/api/accounts", headers=admin_headers, json={
        "customer_code": "888888", "name": "Fake", "customer_type": "personal",
        "branch_id": test_user.branch_id, "writing_user_id": test_user.id, "is_test_data": True,
    })
    assert response.status_code == 201, response.json()
    assert db.session.get(models.Account, "888888").is_test_data is False


def test_reset_deletes_legacy_issued_chain_assets_members_files_and_preserves_audit_and_config(
    asgi_client, db, admin_headers, storage,
):
    setting = enable(db)
    setting_id = setting.id
    account = make_account(db, is_test_data=True)
    code = account.customer_code
    member = make_member(db, account)
    member_id = member.id
    auto = make_auto_policy(db, client_customer_code=code)
    policy = make_policy(db, account, auto_policy_id=auto.id)
    auto.linked_policy_id = policy.id
    event = make_policy_event(db, policy)
    db.session.add(models.CommissionAllocation(
        transaction_id=event.id, recipient_type="brokerage", percentage=100, amount=10,
    ))
    db.session.add(models.BillingLedger(
        policy_id=policy.id, policy_event_id=event.id, entry_type="COMMISSION_EARNED",
        amount=10, entry_date=date(2026, 1, 1),
    ))
    driver = models.AutoDriver(
        auto_policy_id=auto.id, member_id=member.id, first_name="Fake", last_name="Driver",
        added_date=date(2026, 1, 1),
    )
    vehicle = models.AutoVehicle(
        auto_policy_id=auto.id, year=2020, make="Honda", model="Civic", added_date=date(2026, 1, 1),
    )
    db.session.add_all([driver, vehicle])
    db.session.flush()
    driver.principal_vehicle_id = vehicle.id
    db.session.add(models.AutoVehicleCoverage(auto_vehicle_id=vehicle.id, coverage_code="tpl"))
    db.session.add(models.PolicyInsured(policy_id=policy.id, member_id=member.id, role="named_insured"))
    db.session.commit()
    directory = storage / f"Old_Name_{code}" / "policy"
    directory.mkdir(parents=True)
    (directory / "quote.pdf").write_bytes(b"synthetic quote")
    (directory / "generated.pdf").write_bytes(b"synthetic output")
    other = make_account(db)
    other_dir = storage / other.customer_code
    other_dir.mkdir()
    (other_dir / "keep.pdf").write_bytes(b"keep")
    loaded = preview(asgi_client, code, admin_headers)
    assert loaded["counts"]["auto_driver"] == loaded["counts"]["auto_vehicle_coverage"] == 1
    assert loaded["file_count"] == 2
    assert models.Account.query.count() == 2
    response = reset(asgi_client, code, admin_headers, loaded)
    assert response.status_code == 200, response.json()
    assert response.json()["data"]["cleanup_pending"] is False
    db.session.expire_all()
    assert db.session.get(models.Account, code) is None
    assert db.session.get(models.AccountMember, member_id) is None
    for model in (models.Policy, models.PolicyTerm, models.PolicyTransaction, models.AutoPolicy,
                  models.AutoDriver, models.AutoVehicle, models.AutoVehicleCoverage, models.PolicyInsured):
        assert model.query.count() == 0
    assert models.BillingLedger.query.count() == models.CommissionAllocation.query.count() == 0
    assert not directory.parent.exists()
    assert (other_dir / "keep.pdf").read_bytes() == b"keep"
    assert db.session.get(models.SystemSettings, setting_id)
    assert models.AuditLog.query.filter_by(operation="test_reset", entity_id=code).count() == 1


def test_reset_deletes_rewrite_issued_revisions_and_financials_without_legacy_writes(
    asgi_client, db, make_user, admin_headers,
):
    enable(db)
    account, member, company, lob, agreement = _rewrite_auto_setup(db, make_user)
    account.is_test_data = True
    db.session.commit()
    code = account.customer_code
    path = f"/api/accounts/{code}/policy-rewrite/quotes"
    quote = asgi_client.post(path, headers=admin_headers, json=_quote_payload(
        member, company, lob, agreement, statement_month="2026-12",
    )).json()["data"]
    assert asgi_client.post(f"{path}/{quote['id']}/review", headers=admin_headers, json={"version": quote["version"]}).status_code == 200
    assert asgi_client.post(f"{path}/{quote['id']}/issue", headers=admin_headers, json={"version": quote["version"]}).status_code == 200
    response = reset(asgi_client, code, admin_headers, preview(asgi_client, code, admin_headers))
    assert response.status_code == 200, response.json()
    assert models.PolicyRewriteQuote.query.count() == 0
    assert models.PolicyRewriteRevision.query.count() == models.PolicyRewriteTransaction.query.count() == 0
    assert models.InsuranceCompany.query.count() == 1
    assert models.CommissionCompanyAgreement.query.count() == 1
    assert models.AuditLog.query.filter_by(operation="test_reset").count() == 1


def test_same_fake_account_and_issued_number_can_be_retested_after_reset(
    asgi_client, db, make_user, admin_headers,
):
    enable(db)
    account, member, company, lob, agreement = _rewrite_auto_setup(db, make_user)
    code = account.customer_code
    assignments = {key: getattr(account, key) for key in ("brokerage_id", "branch_id", "writing_user_id")}
    company_id, lob_id, agreement_id = company.id, lob.id, agreement.id
    for cycle in range(2):
        if cycle:
            account = make_account(db, customer_code=code, policy_rewrite_enabled=True, **assignments)
            member = make_member(db, account)
        else:
            account = db.session.get(models.Account, code)
        account.is_test_data = True
        db.session.commit()
        path = f"/api/accounts/{code}/policy-rewrite/quotes"
        response = asgi_client.post(path, headers=admin_headers, json=_quote_payload(
            member,
            db.session.get(models.InsuranceCompany, company_id),
            db.session.get(models.LineOfBusiness, lob_id),
            db.session.get(models.CommissionCompanyAgreement, agreement_id),
            policy_number="FAKE-REPEAT",
            statement_month="2026-12",
        ))
        assert response.status_code == 201, response.json()
        quote = response.json()["data"]
        command = {"version": quote["version"]}
        assert asgi_client.post(f"{path}/{quote['id']}/review", headers=admin_headers, json=command).status_code == 200
        assert asgi_client.post(f"{path}/{quote['id']}/issue", headers=admin_headers, json=command).status_code == 200
        assert reset(asgi_client, code, admin_headers, preview(asgi_client, code, admin_headers)).status_code == 200
    assert models.PolicyRewriteQuote.query.count() == 0
    assert models.AccountMember.query.count() == 0
    assert models.AuditLog.query.filter_by(operation="test_reset").count() == 2


def test_shared_member_is_preserved_including_historical_links(asgi_client, db, admin_headers):
    enable(db)
    account = make_account(db, is_test_data=True)
    member = make_member(db, account)
    other = make_account(db)
    db.session.add(models.AccountMemberLink(
        customer_code=other.customer_code, member_id=member.id, member_type="contact", end_date=date(2026, 1, 1),
    ))
    db.session.commit()
    code, member_id = account.customer_code, member.id
    loaded = preview(asgi_client, code, admin_headers)
    assert loaded["preserved_member_ids"] == [member_id]
    assert reset(asgi_client, code, admin_headers, loaded).status_code == 200
    assert models.AccountMember.query.count() == models.AccountMemberLink.query.count() == 1


@pytest.mark.parametrize("change", ["account", "child", "file"])
def test_changed_preview_or_version_never_deletes_records(asgi_client, db, admin_headers, storage, change):
    enable(db)
    account = make_account(db, is_test_data=True)
    code = account.customer_code
    directory = storage / code
    directory.mkdir()
    file = directory / "quote.pdf"
    file.write_bytes(b"original")
    loaded = preview(asgi_client, code, admin_headers)
    if change == "account":
        reloaded = db.session.get(models.Account, code)
        reloaded.notes = "changed"
        db.session.commit()
    elif change == "child":
        make_auto_policy(db, client_customer_code=code)
    else:
        file.write_bytes(b"changed")
    response = reset(asgi_client, code, admin_headers, loaded)
    assert response.status_code == 409, response.json()
    assert models.Account.query.count() == 1
    assert file.exists()
    assert models.TestAccountReset.query.count() == 0


def test_reset_refuses_cross_account_policy_links_and_referrals(asgi_client, db, admin_headers):
    enable(db)
    account = make_account(db, is_test_data=True)
    other = make_account(db)
    code = account.customer_code
    auto = make_auto_policy(db, client_customer_code=code)
    policy = make_policy(db, other, auto_policy_id=auto.id)
    policy_id = policy.id
    response = asgi_client.get(f"/api/accounts/{code}/test-reset", headers=admin_headers)
    assert response.status_code == 409
    assert "policy_term.auto_policy_id" in response.json()["message"]
    reloaded_policy = db.session.get(models.PolicyTerm, policy_id)
    reloaded_policy.auto_policy_id = None
    db.session.add(models.Referral(referrer_customer_code=code, prospect_name="Fake"))
    db.session.commit()
    response = asgi_client.get(f"/api/accounts/{code}/test-reset", headers=admin_headers)
    assert response.status_code == 409
    assert "referral" in response.json()["message"]


def test_reset_rejects_symlink_storage_without_deleting_target(asgi_client, db, admin_headers, storage, tmp_path):
    enable(db)
    account = make_account(db, is_test_data=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "keep").write_text("keep")
    (storage / account.customer_code).symlink_to(outside, target_is_directory=True)
    response = asgi_client.get(f"/api/accounts/{account.customer_code}/test-reset", headers=admin_headers)
    assert response.status_code == 409
    assert (outside / "keep").exists()


def test_cleanup_failure_is_persisted_and_can_be_retried_after_account_deletion(
    asgi_client, db, admin_headers, storage, monkeypatch,
):
    enable(db)
    account = make_account(db, is_test_data=True)
    code = account.customer_code
    directory = storage / code
    directory.mkdir()
    file = directory / "quote.pdf"
    file.write_bytes(b"quote")
    loaded = preview(asgi_client, code, admin_headers)
    original = Path.unlink
    def fail(path, *args, **kwargs):
        if path == file:
            raise PermissionError("test cleanup failure")
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, "unlink", fail)
    response = reset(asgi_client, code, admin_headers, loaded)
    assert response.status_code == 202, response.json()
    identity = response.json()["data"]["reset_id"]
    assert response.json()["data"]["cleanup_pending"] is True
    assert models.Account.query.count() == 0
    assert file.exists()
    assert asgi_client.get("/api/test-account-resets/pending", headers=admin_headers).json()["data"][0]["reset_id"] == identity
    monkeypatch.setattr(Path, "unlink", original)
    retry = asgi_client.post(f"/api/test-account-resets/{identity}/cleanup", headers=admin_headers)
    assert retry.status_code == 200
    assert not directory.exists()
    assert asgi_client.post(f"/api/test-account-resets/{identity}/cleanup", headers=admin_headers).status_code == 200
    assert asgi_client.get("/api/test-account-resets/pending", headers=admin_headers).json()["data"] == []


def test_database_failure_rolls_back_reset_and_never_touches_files(
    asgi_client, db, admin_headers, storage, monkeypatch,
):
    enable(db)
    account = make_account(db, is_test_data=True)
    code = account.customer_code
    directory = storage / code
    directory.mkdir()
    file = directory / "quote.pdf"
    file.write_bytes(b"quote")
    loaded = preview(asgi_client, code, admin_headers)
    def fail(*args, **kwargs):
        raise sa.exc.IntegrityError("test", {}, Exception("injected audit failure"))
    monkeypatch.setattr(service, "create_audit_log", fail)
    response = reset(asgi_client, code, admin_headers, loaded)
    assert response.status_code == 409
    assert models.Account.query.count() == 1
    assert models.TestAccountReset.query.count() == 0
    assert file.read_bytes() == b"quote"


def test_reset_deletes_document_metadata_and_both_file_versions(asgi_client, db, admin_headers, storage):
    enable(db)
    account = make_account(db, is_test_data=True)
    code = account.customer_code
    directory = storage / code / "general"
    directory.mkdir(parents=True)
    original, pdf = directory / "source.docx", directory / "source.pdf"
    original.write_bytes(b"synthetic docx")
    pdf.write_bytes(b"synthetic pdf")
    category = models.DocumentCategory(name="Fake test documents")
    db.session.add(category)
    db.session.flush()
    db.session.add(models.Document(
        client_customer_code=code, document_category_id=category.id,
        filename="source.docx", stored_filename="source.docx", file_path=str(original),
        pdf_version_path=str(pdf),
    ))
    db.session.add(models.ClientDocument(client_customer_code=code, filename="general/source.pdf"))
    db.session.commit()
    loaded = preview(asgi_client, code, admin_headers)
    assert loaded["counts"]["documents"] == loaded["counts"]["client_document"] == 1
    assert loaded["file_count"] == 2
    assert reset(asgi_client, code, admin_headers, loaded).status_code == 200
    assert models.Document.query.count() == models.ClientDocument.query.count() == 0
    assert models.DocumentCategory.query.count() == 1
    assert not directory.exists()


def test_google_contacts_and_their_member_are_preserved(asgi_client, db, admin_headers, test_user):
    enable(db)
    account = make_account(db, is_test_data=True)
    member = make_member(db, account)
    contact = models.GoogleContact(user_id=test_user.id, google_resource_name="people/fake-reset", matched_member_id=member.id)
    db.session.add(contact)
    db.session.flush()
    member.google_contact_id = contact.id
    db.session.add(models.GoogleContactClient(google_contact_id=contact.id, customer_code=account.customer_code))
    db.session.commit()
    code, member_id, contact_id = account.customer_code, member.id, contact.id
    loaded = preview(asgi_client, code, admin_headers)
    assert loaded["preserved_member_ids"] == [member_id]
    assert reset(asgi_client, code, admin_headers, loaded).status_code == 200
    assert db.session.get(models.GoogleContact, contact_id).matched_member_id == member_id
    assert db.session.get(models.AccountMember, member_id).google_contact_id == contact_id
    assert models.GoogleContactClient.query.count() == 0


@pytest.mark.parametrize("historical", [False, True])
def test_members_referenced_only_by_another_rewrite_snapshot_are_preserved(
    asgi_client, db, make_user, admin_headers, historical,
):
    enable(db)
    other, member, company, lob, agreement = _rewrite_auto_setup(db, make_user)
    member_id = member.id
    other_code = other.customer_code
    path = f"/api/accounts/{other_code}/policy-rewrite/quotes"
    quote = asgi_client.post(path, headers=admin_headers, json=_quote_payload(member, company, lob, agreement)).json()["data"]
    if historical:
        assert asgi_client.post(f"{path}/{quote['id']}/review", headers=admin_headers, json={"version": quote["version"]}).status_code == 200
        row = db.session.get(models.PolicyRewriteQuote, quote["id"])
        row.named_insureds, row.contract_data = [], {}
    models.AccountMemberLink.query.filter_by(customer_code=other_code, member_id=member_id).delete()
    account = make_account(db, is_test_data=True)
    code = account.customer_code
    db.session.add(models.AccountMemberLink(customer_code=code, member_id=member_id, member_type="insured"))
    db.session.commit()
    loaded = preview(asgi_client, code, admin_headers)
    assert loaded["preserved_member_ids"] == [member_id]
    assert reset(asgi_client, code, admin_headers, loaded).status_code == 200
    assert models.PolicyRewriteQuote.query.count() == 1
    assert models.AccountMember.query.count() == 1


def test_statement_references_block_reset_instead_of_mutating_shared_statement(asgi_client, db, admin_headers):
    enable(db)
    account = make_account(db, is_test_data=True)
    code = account.customer_code
    policy = make_policy(db, account)
    event = make_policy_event(db, policy)
    company = models.InsuranceCompany(name="Fake statement insurer")
    db.session.add(company)
    db.session.flush()
    statement = models.InsurerStatement(insurance_company_id=company.id, statement_month="2026-12")
    db.session.add(statement)
    db.session.flush()
    db.session.add(models.StatementItem(
        statement_id=statement.id, raw_policy_number="FAKE", raw_commission=10,
        policy_id=policy.id, policy_event_id=event.id,
    ))
    db.session.commit()
    response = asgi_client.get(f"/api/accounts/{code}/test-reset", headers=admin_headers)
    assert response.status_code == 409
    assert "statement_items" in response.json()["message"]
    assert models.StatementItem.query.count() == models.PolicyTransaction.query.count() == 1


def test_disabling_switch_after_preview_blocks_reset(asgi_client, db, admin_headers):
    setting = enable(db)
    setting_id = setting.id
    account = make_account(db, is_test_data=True)
    code = account.customer_code
    loaded = preview(asgi_client, code, admin_headers)
    reloaded_setting = db.session.get(models.SystemSettings, setting_id)
    reloaded_setting.value = "false"
    db.session.commit()
    assert reset(asgi_client, code, admin_headers, loaded).status_code == 403
    assert models.Account.query.count() == 1


@pytest.mark.parametrize("command", [
    {"version": "1"}, {"version": 0}, {"confirmation_code": "12345"},
    {"preview_token": "INVALID"}, {"unexpected": True},
])
def test_malformed_reset_commands_do_not_delete(asgi_client, db, admin_headers, command):
    enable(db)
    account = make_account(db, is_test_data=True)
    code = account.customer_code
    loaded = preview(asgi_client, code, admin_headers)
    response = asgi_client.request(
        "DELETE",
        f"/api/accounts/{code}/test-reset",
        headers=admin_headers,
        json={
            "version": loaded["version"], "confirmation_code": code, "preview_token": loaded["preview_token"], **command,
        },
    )
    assert response.status_code == 422, response.json()
    assert models.Account.query.count() == 1


def test_retry_cleanup_never_deletes_changed_or_new_files(asgi_client, db, admin_headers, storage, monkeypatch):
    enable(db)
    account = make_account(db, is_test_data=True)
    code = account.customer_code
    directory = storage / code
    directory.mkdir()
    file = directory / "quote.pdf"
    file.write_bytes(b"original")
    loaded = preview(asgi_client, code, admin_headers)
    original = service.cleanup_files
    def fail(receipt):
        raise PermissionError("test cleanup failure")
    monkeypatch.setattr(service, "cleanup_files", fail)
    response = reset(asgi_client, code, admin_headers, loaded)
    assert response.status_code == 202
    identity = response.json()["data"]["reset_id"]
    file.write_bytes(b"replacement must survive")
    (directory / "new.pdf").write_bytes(b"new")
    monkeypatch.setattr(service, "cleanup_files", original)
    retry = asgi_client.post(f"/api/test-account-resets/{identity}/cleanup", headers=admin_headers)
    assert retry.status_code == 202
    assert file.read_bytes() == b"replacement must survive"
    assert (directory / "new.pdf").read_bytes() == b"new"
    assert models.TestAccountReset.query.one().completed_at is None


@pytest.mark.parametrize("relative", [False, True])
def test_storage_shared_by_another_document_blocks_reset(asgi_client, db, admin_headers, storage, relative):
    enable(db)
    account = make_account(db, is_test_data=True)
    other = make_account(db)
    code = account.customer_code
    directory = storage / code
    directory.mkdir()
    file = directory / "shared.pdf"
    file.write_bytes(b"shared")
    filename = str(file.relative_to(storage)) if relative else str(file)
    db.session.add(models.ClientDocument(client_customer_code=other.customer_code, filename=filename))
    db.session.commit()
    response = asgi_client.get(f"/api/accounts/{code}/test-reset", headers=admin_headers)
    assert response.status_code == 409
    assert file.read_bytes() == b"shared"


@pytest.mark.parametrize("value,value_type", [("", "string"), (None, "string"), ("3", "int")])
def test_invalid_storage_configuration_never_falls_back_to_another_directory(
    asgi_client, db, admin_headers, storage, value, value_type,
):
    enable(db)
    account = make_account(db, is_test_data=True)
    code = account.customer_code
    directory = storage / code
    directory.mkdir()
    file = directory / "keep.pdf"
    file.write_bytes(b"keep")
    db.session.add(models.SystemSettings(
        key="documents.client_storage_path", category="documents", value=value, value_type=value_type,
    ))
    db.session.commit()
    response = asgi_client.get(f"/api/accounts/{code}/test-reset", headers=admin_headers)
    assert response.status_code == 409
    assert "storage path is invalid" in response.json()["message"]
    assert file.read_bytes() == b"keep"
