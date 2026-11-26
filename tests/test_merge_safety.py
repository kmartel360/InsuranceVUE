"""PostgreSQL HTTP regressions for lossless, atomic merges."""

from datetime import date
from concurrent.futures import ThreadPoolExecutor
import json
from threading import Barrier
from time import monotonic, sleep

import pytest
import sqlalchemy as sa

import models
from tests.auth_support import established_session_headers
from tests.factories import (
    make_account, make_auto_policy, make_home_policy, make_member, make_policy,
    make_policy_event, make_rewrite_quote,
)


def account_url(target, source):
    return f"/api/accounts/{target.customer_code}/merge/{source.customer_code}"


def account_merge_versions(target, source):
    return {"target_version": target.version, "source_version": source.version}


def member_merge_versions(survivor, duplicate):
    return {"survivor_version": survivor.version, "duplicate_version": duplicate.version}


def member_preview(asgi_client, headers, survivor, duplicate):
    response = asgi_client.get(
        f"/api/members/{survivor.id}/merge-preview/{duplicate.id}", headers=headers,
    )
    assert response.status_code == 200
    return response.json()["data"]


def test_account_merge_moves_identity_term_transaction_and_shells(asgi_client, auth_headers, db):
    target, source = make_account(db), make_account(db, notes="Source-only notes")
    term = make_policy(db, account=source)
    event = make_policy_event(db, term)
    auto = make_auto_policy(db, linked_policy_id=term.id, client_customer_code=source.customer_code)
    home = make_home_policy(db, client_customer_code=source.customer_code)
    identity_id, source_code = term.policy_id, source.customer_code
    term_id, event_id, auto_id, home_id = term.id, event.id, auto.id, home.id
    target_code = target.customer_code
    response = asgi_client.post(
        account_url(target, source), headers=auth_headers,
        json=account_merge_versions(target, source),
    )
    assert response.status_code == 200, response.json()
    db.session.expire_all()
    assert db.session.get(models.Account, source_code) is None
    for row in (
        db.session.get(models.Policy, identity_id),
        db.session.get(models.PolicyTerm, term_id),
        db.session.get(models.PolicyTransaction, event_id),
        db.session.get(models.AutoPolicy, auto_id),
        db.session.get(models.HomePolicy, home_id),
    ):
        assert row.client_customer_code == target_code
    audit = models.AuditLog.query.filter_by(operation="merge", entity_type="client").one()
    assert "Source-only notes" in audit.changes


def test_account_merge_moves_policy_rewrite_quotes(asgi_client, auth_headers, db, test_user):
    target, source = make_account(db), make_account(db)
    quote = make_rewrite_quote(db, source, test_user)
    quote_id, source_code, target_code = quote.id, source.customer_code, target.customer_code
    versions = account_merge_versions(target, source)
    response = asgi_client.post(account_url(target, source), headers=auth_headers, json={"dry_run": True})
    preview = response.json()["preview"]
    assert next(item["count"] for item in preview["records"] if item["kind"] == "rewrite_quotes") == 1
    response = asgi_client.post(account_url(target, source), headers=auth_headers, json={
        **versions, "preview_token": preview["preview_token"],
    })
    assert response.status_code == 200, response.json()
    db.session.expire_all()
    assert db.session.get(models.Account, source_code) is None
    assert db.session.get(models.PolicyRewriteQuote, quote_id).client_customer_code == target_code
    audit = models.AuditLog.query.filter_by(operation="merge", entity_type="client").one()
    assert "rewrite_quotes" in audit.changes


def test_account_merge_plan_covers_every_declared_account_fk():
    from app.services.merge_service import ACCOUNT_REFERENCES

    covered = {(model.__tablename__, column) for model, column, _ in ACCOUNT_REFERENCES}
    covered.update({
        ("account_member_links", "customer_code"), ("google_contact_clients", "customer_code"),
    })
    declared = {
        (table.name, column.name)
        for table in models.Account.metadata.tables.values()
        for column in table.columns
        if any(fk.target_fullname == "account.customer_code" for fk in column.foreign_keys)
    }
    assert declared <= covered


@pytest.fixture
def account_graph(db, test_user, tmp_path):
    target, source = make_account(db), make_account(db)
    term = make_policy(
        db, account=source, branch_id=test_user.branch_id, writing_user_id=test_user.id,
    )
    make_policy_event(db, term)
    category = models.DocumentCategory(name="Merge safety documents")
    template = models.DocumentTemplate(name="Merge safety template", template_filename="test.docx", template_path="test.docx")
    contact = models.GoogleContact(
        user_id=test_user.id, google_resource_name="people/merge",
        matched_client_id=source.customer_code, best_candidate_id=source.customer_code,
    )
    db.session.add_all([category, template, contact])
    db.session.flush()
    file = tmp_path / "source-document.pdf"
    file.write_bytes(b"Document content must survive")
    document = models.Document(
        client_customer_code=source.customer_code, policy_id=term.id,
        document_category_id=category.id, filename="Original.pdf", stored_filename="source-document.pdf",
        file_path=str(file), pdf_version_path=str(file),
    )
    rows = [
        document,
        models.ClientDocument(client_customer_code=source.customer_code, filename="legacy.pdf", policy_id=term.id),
        models.ClientActivity(client_customer_code=source.customer_code, activity_type="manual", title="Keep activity"),
        models.Referral(referrer_customer_code=source.customer_code, converted_customer_code=source.customer_code, prospect_name="Keep referral"),
        models.CommercialPolicyCoverage(client_customer_code=source.customer_code, policy_id=term.id),
        models.DocumentGenerationLog(client_customer_code=source.customer_code, template_id=template.id, success=True),
        models.GoogleContactClient(google_contact_id=contact.id, customer_code=target.customer_code, label="Target label"),
        models.GoogleContactClient(google_contact_id=contact.id, customer_code=source.customer_code, label="Source label"),
    ]
    db.session.add_all(rows)
    db.session.commit()
    return target, source, term, document, file


def test_account_merge_transfers_complete_graph_and_preserves_files(asgi_client, auth_headers, db, account_graph):
    from app.services.merge_service import ACCOUNT_REFERENCES

    target, source, term, document, file = account_graph
    source_code, target_code = source.customer_code, target.customer_code
    term_id, doc_id = term.id, document.id
    term_assignment = (term.writing_user_id, term.branch_id)
    versions = account_merge_versions(target, source)
    response = asgi_client.post(account_url(target, source), headers=auth_headers, json={"dry_run": True})
    preview = response.json()["preview"]
    assert next(item["count"] for item in preview["records"] if item["kind"] == "documents") == 1
    assert preview["google_links_coalesced_ids"]
    assert db.session.get(models.Account, source_code) is not None
    response = asgi_client.post(account_url(target, source), headers=auth_headers, json={
        **versions, "preview_token": preview["preview_token"],
    })
    assert response.status_code == 200, response.json()
    db.session.expire_all()
    for model, column, _ in ACCOUNT_REFERENCES:
        assert model.query.filter(getattr(model, column) == source_code).count() == 0
    reloaded_doc = db.session.get(models.Document, doc_id)
    reloaded_term = db.session.get(models.PolicyTerm, term_id)
    assert reloaded_doc.client_customer_code == target_code
    assert (reloaded_term.writing_user_id, reloaded_term.branch_id) == term_assignment
    assert reloaded_doc.file_path == str(file) and reloaded_doc.pdf_version_path == str(file)
    assert file.read_bytes() == b"Document content must survive"
    assert models.GoogleContactClient.query.one().label == "Target label"
    assert "Source label" in models.AuditLog.query.filter_by(operation="merge", entity_type="client").one().changes


def test_account_merge_checks_both_account_scopes(asgi_client, db, make_user):
    from tests.factories import make_branch

    branch, foreign_branch = make_branch(db), make_branch(db)
    user = make_user(branch_id=branch.id, brokerage_id=branch.brokerage_id)
    headers = established_session_headers(user)
    target = make_account(db, branch_id=branch.id)
    source = make_account(db, branch_id=foreign_branch.id)
    source_code = source.customer_code
    assert asgi_client.post(account_url(target, source), headers=headers).status_code == 404
    assert db.session.get(models.Account, source_code) is not None


def test_account_merge_preserves_overlapping_link_history_and_primary_selection(asgi_client, auth_headers, db):
    target, source = make_account(db), make_account(db)
    primary = make_member(db, target, is_primary=True)
    incoming = make_member(db, source, is_primary=True)
    overlap = models.AccountMemberLink(
        member_id=primary.id, customer_code=source.customer_code,
        member_type="contact", relationship="spouse", is_primary=False,
    )
    db.session.add(overlap)
    db.session.commit()
    overlap_id, target_code, primary_id, incoming_id = overlap.id, target.customer_code, primary.id, incoming.id
    versions = account_merge_versions(target, source)
    preview = asgi_client.post(account_url(target, source), headers=auth_headers, json={"dry_run": True})
    assert preview.status_code == 200
    assert preview.json()["preview"]["member_links_duplicate_count"] == 1
    response = asgi_client.post(
        account_url(target, source), headers=auth_headers,
        json=versions,
    )
    assert response.status_code == 200
    db.session.expire_all()
    historical = db.session.get(models.AccountMemberLink, overlap_id)
    assert historical is not None
    assert historical.customer_code == target_code
    assert historical.end_date == date.today()
    assert historical.relationship == "spouse"
    moved = models.AccountMemberLink.query.filter_by(member_id=incoming_id).one()
    assert moved.is_primary is False
    assert models.AccountMemberLink.query.filter_by(member_id=primary_id, end_date=None).one().is_primary


def test_account_merge_audit_failure_rolls_back_everything(asgi_client, auth_headers, db, monkeypatch, account_graph):
    from app.services import merge_service

    target, source, term, document, file = account_graph
    source_code, term_id, identity_id, doc_id = source.customer_code, term.id, term.policy_id, document.id

    def fail(*args, **kwargs):
        raise RuntimeError("Injected merge audit failure")

    monkeypatch.setattr(merge_service, "log_merge", fail)
    response = asgi_client.post(
        account_url(target, source), headers=auth_headers,
        json=account_merge_versions(target, source),
    )
    assert response.status_code == 500
    db.session.expire_all()
    reloaded_doc = db.session.get(models.Document, doc_id)
    assert db.session.get(models.Account, source_code) is not None
    assert db.session.get(models.PolicyTerm, term_id).client_customer_code == source_code
    assert db.session.get(models.Policy, identity_id).client_customer_code == source_code
    assert reloaded_doc.client_customer_code == source_code
    assert reloaded_doc.file_path == str(file)
    assert file.read_bytes() == b"Document content must survive"
    assert models.GoogleContactClient.query.count() == 2
    assert models.Referral.query.one().referrer_customer_code == source_code
    assert models.Referral.query.one().converted_customer_code == source_code


@pytest.mark.parametrize("stage", ["delete", "commit"])
def test_account_merge_late_failure_preserves_graph_and_removes_merge_audit(asgi_client, auth_headers, db, account_graph, stage):
    target, source, term, document, _ = account_graph
    source_code, term_id, doc_id = source.customer_code, term.id, document.id
    fired = False

    def fail(*args):
        nonlocal fired
        if not fired:
            fired = True
            raise RuntimeError(f"Injected {stage} failure")

    subject = models.Account if stage == "delete" else sa.orm.Session
    event = "before_delete" if stage == "delete" else "before_commit"
    sa.event.listen(subject, event, fail)
    try:
        response = asgi_client.post(
            account_url(target, source), headers=auth_headers,
            json=account_merge_versions(target, source),
        )
    finally:
        sa.event.remove(subject, event, fail)
    assert fired and response.status_code == 500
    db.session.expire_all()
    assert db.session.get(models.Account, source_code) is not None
    assert db.session.get(models.PolicyTerm, term_id).client_customer_code == source_code
    assert db.session.get(models.Document, doc_id).client_customer_code == source_code
    assert models.AuditLog.query.filter_by(operation="merge").count() == 0


def test_account_merge_rejects_self_and_stale_preview(asgi_client, auth_headers, db):
    target, source = make_account(db), make_account(db)
    target_code, source_code = target.customer_code, source.customer_code
    assert asgi_client.post(
        account_url(target, target), headers=auth_headers,
        json=account_merge_versions(target, target),
    ).status_code == 400
    preview = asgi_client.post(f"/api/accounts/{target_code}/merge/{source_code}", headers=auth_headers, json={"dry_run": True})
    preview_data = preview.json()["preview"]
    token = preview_data["preview_token"]
    reloaded_source = db.session.get(models.Account, source_code)
    reloaded_source.notes = "Changed after preview"
    db.session.commit()
    response = asgi_client.post(f"/api/accounts/{target_code}/merge/{source_code}", headers=auth_headers, json={
        "target_version": preview_data["target_version"], "source_version": preview_data["source_version"],
        "preview_token": token,
    })
    assert response.status_code == 409
    assert response.json()["error"] == "Version conflict"
    assert db.session.get(models.Account, source_code) is not None


def test_member_merge_unions_all_contact_entries_and_audits(asgi_client, auth_headers, db):
    account = make_account(db)
    shared = {"type": "mobile", "number": "555-0101"}
    extra = {"type": "work", "number": "555-0102"}
    different_label = {**shared, "type": "home"}
    survivor = make_member(db, account, phones=[shared], emails=[], addresses=[])
    duplicate = make_member(
        db, account, phones=[shared, extra, different_label],
        emails=[{"type": "work", "email": "unique@example.com"}],
        addresses=[{"type": "home", "is_primary": True, "address1": "42 Main St"}],
    )
    survivor_id, duplicate_id = survivor.id, duplicate.id
    response = asgi_client.post(
        f"/api/members/{survivor_id}/merge", headers=auth_headers,
        json={"duplicate_id": duplicate_id, **member_merge_versions(survivor, duplicate)},
    )
    assert response.status_code == 200, response.json()
    db.session.expire_all()
    reloaded_survivor = db.session.get(models.AccountMember, survivor_id)
    assert reloaded_survivor.phones == [shared, extra, different_label]
    assert reloaded_survivor.emails == [{"type": "work", "email": "unique@example.com"}]
    assert reloaded_survivor.addresses[0]["address1"] == "42 Main St"
    assert db.session.get(models.AccountMember, duplicate_id) is None
    audit = models.AuditLog.query.filter_by(operation="merge", entity_type="member").one()
    assert json.loads(audit.changes)["duplicate"]["id"] == duplicate_id


def test_member_merge_requires_explicit_primary_choice_and_rejects_stale_preview(asgi_client, auth_headers, db):
    account = make_account(db)
    survivor = make_member(db, account, addresses=[{
        "type": "home", "is_primary": True, "address1": "1 First St",
    }])
    duplicate = make_member(db, account, addresses=[{
        "type": "mailing", "is_primary": True, "address1": "2 Second St",
    }])
    survivor_id, duplicate_id = survivor.id, duplicate.id
    url = f"/api/members/{survivor_id}/merge"
    preview = member_preview(asgi_client, auth_headers, survivor, duplicate)
    survivor = db.session.get(models.AccountMember, survivor_id)
    duplicate = db.session.get(models.AccountMember, duplicate_id)
    response = asgi_client.post(url, headers=auth_headers, json={
        "duplicate_id": duplicate_id, **member_merge_versions(survivor, duplicate),
    })
    assert response.status_code == 422
    assert db.session.get(models.AccountMember, duplicate_id) is not None
    duplicate = db.session.get(models.AccountMember, duplicate_id)
    duplicate.notes = "Changed since preview"
    db.session.commit()
    survivor = db.session.get(models.AccountMember, survivor_id)
    duplicate = db.session.get(models.AccountMember, duplicate_id)
    response = asgi_client.post(url, headers=auth_headers, json={
        "duplicate_id": duplicate_id, "primary_choices": {"addresses": 1},
        "preview_token": preview["preview_token"],
        **member_merge_versions(survivor, duplicate),
    })
    assert response.status_code == 400
    assert response.json()["error"] == "Merge preview changed"
    survivor = db.session.get(models.AccountMember, survivor_id)
    duplicate = db.session.get(models.AccountMember, duplicate_id)
    preview = member_preview(asgi_client, auth_headers, survivor, duplicate)
    survivor = db.session.get(models.AccountMember, survivor_id)
    duplicate = db.session.get(models.AccountMember, duplicate_id)
    response = asgi_client.post(url, headers=auth_headers, json={
        "duplicate_id": duplicate_id, "primary_choices": {"addresses": 1},
        "preview_token": preview["preview_token"],
        **member_merge_versions(survivor, duplicate),
    })
    assert response.status_code == 200, response.json()
    db.session.expire_all()
    reloaded_survivor = db.session.get(models.AccountMember, survivor_id)
    assert len(reloaded_survivor.addresses) == 2
    assert [entry["is_primary"] for entry in reloaded_survivor.addresses] == [False, True]


def test_member_merge_audit_failure_rolls_back_contacts_and_links(asgi_client, auth_headers, db, monkeypatch):
    from app.services import merge_service

    account = make_account(db)
    survivor = make_member(db, account, phones=[])
    duplicate = make_member(db, account, phones=[{"type": "mobile", "number": "555-0100"}])
    survivor_id, duplicate_id = survivor.id, duplicate.id

    def fail(*args, **kwargs):
        raise RuntimeError("Injected merge audit failure")

    monkeypatch.setattr(merge_service, "create_audit_log", fail)
    response = asgi_client.post(f"/api/members/{survivor_id}/merge", headers=auth_headers, json={
        "duplicate_id": duplicate_id, **member_merge_versions(survivor, duplicate),
    })
    assert response.status_code == 500
    db.session.expire_all()
    assert db.session.get(models.AccountMember, survivor_id).phones == []
    assert db.session.get(models.AccountMember, duplicate_id) is not None
    assert models.AccountMemberLink.query.filter_by(member_id=duplicate_id, end_date=None).count() == 1


def test_member_merge_preserves_driver_snapshots_google_matches_and_link_history(asgi_client, auth_headers, db, test_user):
    account = make_account(db)
    survivor, duplicate = make_member(db, account), make_member(db, account)
    term = make_policy(db, account=account)
    auto = make_auto_policy(db)
    driver = models.AutoDriver(
        auto_policy_id=auto.id, member=duplicate, first_name="Bound", last_name="Snapshot",
        added_date=date(2026, 1, 1), removed_date=date(2026, 2, 1),
    )
    insured = models.PolicyInsured(policy=term, member=duplicate, role="secondary_insured")
    survivor_insured = models.PolicyInsured(policy=term, member=survivor, role="named_insured")
    google = models.GoogleContact(
        user_id=test_user.id, google_resource_name="people/duplicate", matched_member=duplicate,
    )
    preferred = models.GoogleContact(user_id=test_user.id, google_resource_name="people/survivor", matched_member=survivor)
    db.session.add_all([driver, insured, survivor_insured, google, preferred])
    db.session.flush()
    survivor.google_contact_id, duplicate.google_contact_id = preferred.id, google.id
    link_id = models.AccountMemberLink.query.filter_by(member_id=duplicate.id).one().id
    survivor_id, duplicate_id = survivor.id, duplicate.id
    driver_id, google_id, preferred_id = driver.id, google.id, preferred.id
    db.session.commit()
    response = asgi_client.post(f"/api/members/{survivor_id}/merge", headers=auth_headers, json={
        "duplicate_id": duplicate_id, "overrides": {"last_name": "Chosen"},
        **member_merge_versions(survivor, duplicate),
    })
    assert response.status_code == 200, response.json()
    db.session.expire_all()
    reloaded_survivor = db.session.get(models.AccountMember, survivor_id)
    reloaded_google = db.session.get(models.GoogleContact, google_id)
    reloaded_driver = db.session.get(models.AutoDriver, driver_id)
    assert reloaded_survivor.last_name == "Chosen"
    assert reloaded_survivor.google_contact_id == preferred_id
    assert reloaded_google.matched_member_id == survivor_id
    assert reloaded_driver.member_id == survivor_id
    assert reloaded_driver.first_name == "Bound" and reloaded_driver.last_name == "Snapshot"
    assert reloaded_driver.removed_date == date(2026, 2, 1)
    link = db.session.get(models.AccountMemberLink, link_id)
    assert link.member_id == survivor_id and link.end_date == date.today()
    assert models.PolicyInsured.query.one().role == "named_insured"
    assert "secondary_insured" in models.AuditLog.query.filter_by(operation="merge", entity_type="member").one().changes


@pytest.mark.parametrize("field,key", [("phones", "number"), ("emails", "email")])
def test_member_merge_primary_phone_email_selection_preserves_both_values(asgi_client, auth_headers, db, field, key):
    account = make_account(db)
    first = "first@example.com" if field == "emails" else "first"
    second = "second@example.com" if field == "emails" else "second"
    survivor = make_member(db, account, **{field: [{"type": "primary", key: first}]})
    duplicate = make_member(db, account, **{field: [{"type": "primary", key: second}]})
    survivor_id, duplicate_id = survivor.id, duplicate.id
    versions = member_merge_versions(survivor, duplicate)
    preview = member_preview(asgi_client, auth_headers, survivor, duplicate)
    assert next(group for group in preview["contact_merge"] if group["field"] == field)["requires_primary_choice"]
    response = asgi_client.post(f"/api/members/{survivor_id}/merge", headers=auth_headers, json={
        "duplicate_id": duplicate_id, "primary_choices": {field: 1}, "preview_token": preview["preview_token"],
        **versions,
    })
    assert response.status_code == 200
    entries = response.json()["data"][field]
    assert [entry[key] for entry in entries] == [second, first]
    assert [entry["type"] for entry in entries] == ["primary", "other"]
    assert [entry["is_primary"] for entry in entries] == [True, False]


def test_member_primary_selection_keeps_contact_labels_and_first_entry_contract(asgi_client, auth_headers, db):
    account = make_account(db)
    survivor = make_member(db, account, phones=[{"type": "primary", "number": "first"}])
    duplicate = make_member(db, account, phones=[{"type": "work", "number": "second", "is_primary": True}])
    survivor_id, duplicate_id = survivor.id, duplicate.id
    versions = member_merge_versions(survivor, duplicate)
    preview = member_preview(asgi_client, auth_headers, survivor, duplicate)
    response = asgi_client.post(f"/api/members/{survivor_id}/merge", headers=auth_headers, json={
        "duplicate_id": duplicate_id, "primary_choices": {"phones": 1},
        "preview_token": preview["preview_token"],
        **versions,
    })
    assert response.status_code == 200
    entries = response.json()["data"]["phones"]
    assert entries[0] == {"type": "work", "number": "second", "is_primary": True}
    assert entries[1] == {"type": "other", "number": "first", "is_primary": False}


def test_member_merge_rejects_malformed_primary_marker(asgi_client, auth_headers, db):
    account = make_account(db)
    survivor = make_member(db, account)
    duplicate = make_member(db, account, addresses=[{"address1": "Keep", "is_primary": "true"}])
    duplicate_id = duplicate.id
    response = asgi_client.post(f"/api/members/{survivor.id}/merge", headers=auth_headers, json={
        "duplicate_id": duplicate_id, **member_merge_versions(survivor, duplicate),
    })
    assert response.status_code == 422
    assert db.session.get(models.AccountMember, duplicate_id) is not None


@pytest.mark.parametrize("payload", [
    {"primary_choices": {"addresses": 999}}, {"primary_choices": {"addresses": -1}},
    {"primary_choices": {"addresses": True}}, {"primary_choices": {"wrong": 0}},
    {"overrides": {"dob": "bad-date"}}, {"overrides": None},
])
def test_member_invalid_choices_and_overrides_leave_profiles_unchanged(asgi_client, auth_headers, db, payload):
    account = make_account(db)
    survivor = make_member(db, account, notes="Original")
    duplicate = make_member(db, account)
    survivor_id, duplicate_id = survivor.id, duplicate.id
    versions = member_merge_versions(survivor, duplicate)
    preview = member_preview(asgi_client, auth_headers, survivor, duplicate)
    response = asgi_client.post(f"/api/members/{survivor_id}/merge", headers=auth_headers, json={
        "duplicate_id": duplicate_id, "preview_token": preview["preview_token"], **payload,
        **versions,
    })
    assert response.status_code == 422
    db.session.expire_all()
    assert db.session.get(models.AccountMember, survivor_id).notes == "Original"
    assert db.session.get(models.AccountMember, duplicate_id) is not None


def test_member_merge_rejects_malformed_stored_contacts(asgi_client, auth_headers, db):
    account = make_account(db)
    survivor = make_member(db, account, phones=[])
    duplicate = make_member(db, account, phones=[{"number": "not-an-array"}])
    duplicate_id = duplicate.id
    response = asgi_client.post(f"/api/members/{survivor.id}/merge", headers=auth_headers, json={
        "duplicate_id": duplicate_id, **member_merge_versions(survivor, duplicate),
    })
    assert response.status_code == 422
    assert db.session.get(models.AccountMember, duplicate_id) is not None


def test_member_merge_moves_one_way_google_contact_link(asgi_client, auth_headers, db, test_user):
    account = make_account(db)
    survivor, duplicate = make_member(db, account), make_member(db, account)
    contact = models.GoogleContact(user_id=test_user.id, google_resource_name="people/oneway")
    db.session.add(contact)
    db.session.flush()
    duplicate.google_contact_id = contact.id
    survivor_id, contact_id = survivor.id, contact.id
    db.session.commit()
    response = asgi_client.post(f"/api/members/{survivor_id}/merge", headers=auth_headers, json={
        "duplicate_id": duplicate.id, **member_merge_versions(survivor, duplicate),
    })
    assert response.status_code == 200
    db.session.expire_all()
    assert db.session.get(models.AccountMember, survivor_id).google_contact_id == contact_id
    assert db.session.get(models.GoogleContact, contact_id).matched_member_id == survivor_id


@pytest.mark.parametrize("kind", ["account", "member"])
def test_competing_merges_delete_source_once_and_preserve_ownership(asgi_app, auth_headers, db, kind):
    from fastapi.testclient import TestClient

    if kind == "account":
        first, second, source = make_account(db), make_account(db), make_account(db)
        term = make_policy(db, account=source)
        urls = [account_url(first, source), account_url(second, source)]
        versions = account_merge_versions(first, source)
        bodies = [
            {**versions, "target_version": first.version},
            {**versions, "target_version": second.version},
        ]
        target_ids = [first.customer_code, second.customer_code]
        term_id = term.id
    else:
        account = make_account(db)
        first, second, source = [make_member(db, account, phones=[]) for _ in range(3)]
        source.phones = [{"type": "mobile", "number": "555-0199"}]
        db.session.commit()
        urls = [f"/api/members/{first.id}/merge", f"/api/members/{second.id}/merge"]
        bodies = [
            {"duplicate_id": source.id, **member_merge_versions(first, source)},
            {"duplicate_id": source.id, **member_merge_versions(second, source)},
        ]
        target_ids = [first.id, second.id]
    gate = Barrier(2)

    def execute(index):
        gate.wait(timeout=5)
        with TestClient(asgi_app) as worker:
            return worker.post(urls[index], json=bodies[index], headers=auth_headers).status_code

    db.session.remove()
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(execute, index) for index in range(2)]
        statuses = [future.result(timeout=15) for future in futures]
    assert sorted(statuses) == [200, 404]
    winner = target_ids[statuses.index(200)]
    if kind == "account":
        assert db.session.get(models.PolicyTerm, term_id).client_customer_code == winner
    else:
        assert db.session.get(models.AccountMember, winner).phones == [{"type": "mobile", "number": "555-0199"}]


def test_account_merge_waits_for_existing_account_lock(asgi_app, auth_headers, db):
    from fastapi.testclient import TestClient

    target, source = make_account(db), make_account(db)
    url = account_url(target, source)
    code = source.customer_code
    versions = account_merge_versions(target, source)
    engine = db.engine
    schema = db.session.execute(sa.text("SELECT current_schema()")).scalar_one()
    blocker_pid = db.session.execute(sa.text("SELECT pg_backend_pid()")).scalar_one()
    db.session.execute(sa.select(models.Account).where(
        models.Account.customer_code == code,
    ).with_for_update())

    def execute():
        with TestClient(asgi_app) as worker:
            return worker.post(
                url, headers=auth_headers, json=versions,
            ).status_code

    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(execute)
        try:
            deadline = monotonic() + 3
            blocked = False
            while monotonic() < deadline:
                with engine.connect() as observer:
                    blocked = observer.execute(sa.text(
                        "SELECT EXISTS (SELECT 1 FROM pg_stat_activity "
                        "WHERE application_name = :schema AND wait_event_type = 'Lock' "
                        "AND :blocker = ANY(pg_blocking_pids(pid)))"
                    ), {"schema": schema, "blocker": blocker_pid}).scalar_one()
                if blocked:
                    break
                sleep(0.02)
            assert blocked, "The merge did not wait for the existing Account row lock."
            assert not future.done()
        finally:
            db.session.rollback()
        assert future.result(timeout=10) == 200


def test_account_and_member_merges_use_compatible_lock_order(asgi_app, auth_headers, db):
    from fastapi.testclient import TestClient

    target, source = make_account(db), make_account(db)
    survivor, duplicate = make_member(db, target), make_member(db, source)
    duplicate_id, survivor_id, target_code, source_code = (
        duplicate.id, survivor.id, target.customer_code, source.customer_code,
    )
    urls = [account_url(target, source), f"/api/members/{survivor_id}/merge"]
    bodies = [
        account_merge_versions(target, source),
        {"duplicate_id": duplicate_id, **member_merge_versions(survivor, duplicate)},
    ]
    gate = Barrier(2)

    def execute(index):
        gate.wait(timeout=5)
        with TestClient(asgi_app) as worker:
            return worker.post(urls[index], json=bodies[index], headers=auth_headers).status_code

    db.session.remove()
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(execute, index) for index in range(2)]
        account_status, member_status = [future.result(timeout=15) for future in futures]
    assert account_status in (200, 409)
    assert member_status in (200, 400, 409)
    if member_status in (400, 409):
        current_survivor = db.session.get(models.AccountMember, survivor_id)
        current_duplicate = db.session.get(models.AccountMember, duplicate_id)
        with TestClient(asgi_app) as worker:
            response = worker.post(urls[1], json={
                "duplicate_id": duplicate_id,
                **member_merge_versions(current_survivor, current_duplicate),
            }, headers=auth_headers)
            assert response.status_code == 200, response.json()
    if account_status == 409:
        current_target = db.session.get(models.Account, target_code)
        current_source = db.session.get(models.Account, source_code)
        with TestClient(asgi_app) as worker:
            response = worker.post(
                urls[0], json=account_merge_versions(current_target, current_source), headers=auth_headers,
            )
            assert response.status_code == 200, response.json()
    assert db.session.get(models.AccountMember, duplicate_id) is None
    assert {row.customer_code for row in models.AccountMemberLink.query.all()} == {target_code}


@pytest.mark.parametrize("body", [
    {}, {"duplicate_id": True}, {"duplicate_id": "no"}, {"duplicate_id": 0},
    {"duplicate_id": 1, "overrides": {"phones": []}},
])
def test_member_merge_rejects_invalid_payload_without_mutation(asgi_client, auth_headers, db, body):
    survivor = make_member(db, make_account(db))
    survivor_id = survivor.id
    body = {
        "survivor_version": survivor.version, "duplicate_version": 1, **body,
    }
    response = asgi_client.post(f"/api/members/{survivor_id}/merge", headers=auth_headers, json=body)
    assert response.status_code == 422
    assert db.session.get(models.AccountMember, survivor_id) is not None
