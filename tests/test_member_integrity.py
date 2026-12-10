"""DR-02/03 Member projection and relationship interval contracts."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from time import monotonic, sleep

import pytest
import sqlalchemy as sa

import models
from app.services import member_service
from tests.factories import make_account, make_member


@pytest.fixture
def member_context(db, commissioned):
    _, _, _, headers = commissioned
    accounts = [make_account(db, name="Old Name") for _ in range(2)]
    member = make_member(
        db, accounts[0], first_name="Old", last_name="Name", is_primary=True,
        addresses=[{
            "type": "mailing", "is_primary": True, "address1": "Old Street",
            "address2": "Unit 2", "city": "Ottawa", "province": "ON", "postal_code": "K1A 0B1",
        }],
    )
    db.session.add(models.AccountMemberLink(
        customer_code=accounts[1].customer_code, member_id=member.id,
        member_type="insured", is_primary=True,
    ))
    for account in accounts:
        account.address1, account.city = "Old Street", "Ottawa"
    db.session.commit()
    return accounts, member, headers


@pytest.mark.parametrize("entry", ["global", "scoped", "google"])
def test_profile_updates_every_linked_account(
    asgi_client, db, member_context, commissioned, entry, tmp_path, monkeypatch,
):
    from app.utils.documents.file_storage import FileStorageService

    monkeypatch.setattr(FileStorageService, "BASE_UPLOAD_DIR", tmp_path)
    accounts, member, headers = member_context
    account_codes = [account.customer_code for account in accounts]
    for code in account_codes:
        folder = tmp_path / f"Old_Name_{code}" / "general"
        folder.mkdir(parents=True)
        (folder / "test.txt").write_text(code)
    payload = {"first_name": "New", "addresses": []}
    if entry == "google":
        operator = commissioned[2]
        contact = models.GoogleContact(
            user_id=operator.id, google_resource_name="people/test", display_name="Old Name",
            match_status="approved", matched_client_id=accounts[0].customer_code, matched_member_id=member.id,
        )
        db.session.add(contact)
        db.session.commit()
        path = f"/api/google-contacts/{contact.id}/sync-update"
        payload = {
            "update_app": True, "update_google": False,
            "app": {**payload, "member_version": member.version},
        }
    else:
        path = (f"/api/members/{member.id}" if entry == "global"
                else f"/api/accounts/{accounts[0].customer_code}/members/{member.id}")
        payload["version" if entry == "global" else "member_version"] = member.version
    before_versions = [account.version for account in accounts]
    response = asgi_client.put(path, headers=headers, json=payload)
    assert response.status_code == 200, response.json()
    db.session.expire_all()
    reloaded = [db.session.get(models.Account, code) for code in account_codes]
    assert [account.name for account in reloaded] == ["New Name", "New Name"]
    for code in account_codes:
        assert (tmp_path / f"New_Name_{code}" / "general" / "test.txt").read_text() == code
        assert not (tmp_path / f"Old_Name_{code}").exists()
    assert all(account.address1 is None and account.city is None for account in reloaded)
    assert [account.version for account in reloaded] == [version + 1 for version in before_versions]


def test_member_rejects_malformed_contact_entry_without_mutating_profile(
    asgi_client, db, member_context,
):
    _, member, headers = member_context
    member_id = member.id
    response = asgi_client.put(
        f"/api/members/{member_id}",
        headers=headers,
        json={"phones": [{"type": "mobile"}], "version": member.version},
    )
    assert response.status_code == 422
    db.session.expire_all()
    reloaded = db.session.get(models.AccountMember, member_id)
    assert reloaded.phones == []
    assert reloaded.version == 1


@pytest.mark.parametrize("field", ["address1", "address2", "city", "province", "postal_code"])
def test_individual_address_clear(asgi_client, db, member_context, field):
    accounts, member, headers = member_context
    account_codes = [account.customer_code for account in accounts]
    address = dict(member.addresses[0])
    address[field] = ""
    response = asgi_client.put(f"/api/members/{member.id}", headers=headers, json={
        "addresses": [address], "version": member.version,
    })
    assert response.status_code == 200, response.json()
    db.session.expire_all()
    assert all(getattr(db.session.get(models.Account, code), field) is None for code in account_codes)


def test_unlink_and_relink_preserve_intervals_and_clear_source(asgi_client, db, member_context):
    accounts, member, headers = member_context
    account = accounts[0]
    code, member_id = account.customer_code, member.id
    original = models.AccountMemberLink.query.filter_by(
        customer_code=code, member_id=member_id, end_date=None,
    ).one()
    original_id, created_at = original.id, original.created_at
    response = asgi_client.request(
        "DELETE",
        f"/api/accounts/{code}/members/{member_id}",
        headers=headers,
        json={"account_version": account.version},
    )
    assert response.status_code == 204
    db.session.expire_all()
    reloaded_account = db.session.get(models.Account, code)
    reloaded_original = db.session.get(models.AccountMemberLink, original_id)
    assert reloaded_account.address1 is None and reloaded_account.city is None and reloaded_account.name == "Old Name"
    end_date = reloaded_original.end_date
    response = asgi_client.post(f"/api/accounts/{code}/members", headers=headers, json={
        "member_id": member_id, "member_type": "insured", "is_primary": True,
        "account_version": reloaded_account.version,
    })
    assert response.status_code == 201, response.json()
    db.session.expire_all()
    links = models.AccountMemberLink.query.filter_by(
        customer_code=code, member_id=member_id,
    ).order_by(models.AccountMemberLink.id).all()
    assert len(links) == 2
    assert links[0].id == original_id and links[0].created_at == created_at and links[0].end_date == end_date
    assert links[1].end_date is None and links[1].id != original_id
    assert db.session.get(models.Account, code).address1 == "Old Street"


@pytest.mark.parametrize("field,value", [("name", "Override"), ("address1", "Override"), ("city", "Override")])
def test_conflicting_account_edit_is_rejected_atomically(asgi_client, db, member_context, field, value):
    accounts, member, headers = member_context
    account = accounts[0]
    code = account.customer_code
    before = account.name, account.address1, account.city, account.version, account.notes
    response = asgi_client.put(f"/api/accounts/{code}", headers=headers, json={
        field: value, "notes": "Must roll back", "version": account.version,
    })
    assert response.status_code == 422, response.json()
    db.session.expire_all()
    reloaded = db.session.get(models.Account, code)
    assert (reloaded.name, reloaded.address1, reloaded.city, reloaded.version, reloaded.notes) == before


def test_invalid_scoped_link_does_not_commit_profile(asgi_client, db, member_context):
    accounts, member, headers = member_context
    account_codes = [account.customer_code for account in accounts]
    member_id = member.id
    response = asgi_client.put(
        f"/api/accounts/{account_codes[0]}/members/{member_id}", headers=headers,
        json={
            "first_name": "Must not persist", "member_type": "bad",
            "member_version": member.version, "account_version": accounts[0].version,
        },
    )
    assert response.status_code == 422
    db.session.expire_all()
    assert db.session.get(models.AccountMember, member_id).first_name == "Old"
    assert all(db.session.get(models.Account, code).name == "Old Name" for code in account_codes)


def test_blank_last_defining_name_rejects(asgi_client, db, member_context):
    accounts, member, headers = member_context
    member_id, code0 = member.id, accounts[0].customer_code
    response = asgi_client.put(f"/api/members/{member_id}", headers=headers, json={
        "first_name": None, "last_name": None, "addresses": [], "version": member.version,
    })
    assert response.status_code == 422, response.json()
    db.session.expire_all()
    assert db.session.get(models.AccountMember, member_id).first_name == "Old"
    assert db.session.get(models.Account, code0).address1 == "Old Street"


def test_unchanged_account_derived_fields_and_independent_contacts_remain_editable(asgi_client, db, member_context):
    accounts, _, headers = member_context
    account = accounts[0]
    code = account.customer_code
    response = asgi_client.put(f"/api/accounts/{code}", headers=headers, json={
        "name": account.name, "address1": account.address1, "city": account.city,
        "phones": [{"number": "555", "type": "work"}], "notes": "Independent",
        "version": account.version,
    })
    assert response.status_code == 200, response.json()
    db.session.expire_all()
    reloaded = db.session.get(models.Account, code)
    assert reloaded.notes == "Independent" and reloaded.phones == [{"number": "555", "type": "work"}]


def test_account_without_sources_keeps_direct_edit_and_unrelated_contact_changes(asgi_client, db, commissioned):
    headers = commissioned[3]
    account = make_account(db, address1="Independent", name="Independent name")
    member = make_member(db, account, member_type="contact", first_name="Contact")
    code, member_id, member_ver = account.customer_code, member.id, member.version
    response = asgi_client.put(f"/api/accounts/{code}", headers=headers, json={
        "name": "Edited Account", "address1": "Edited address", "version": account.version,
    })
    assert response.status_code == 200
    response = asgi_client.put(f"/api/members/{member_id}", headers=headers, json={
        "first_name": "Changed", "version": member_ver,
    })
    assert response.status_code == 200
    db.session.expire_all()
    reloaded = db.session.get(models.Account, code)
    assert reloaded.name == "Edited Account" and reloaded.address1 == "Edited address"


@pytest.mark.parametrize("primary", [True, False])
def test_primary_change_uses_one_source_and_orders_personal_name(asgi_client, db, member_context, primary):
    accounts, old_member, headers = member_context
    account = accounts[0]
    code, old_member_id = account.customer_code, old_member.id
    new_member = make_member(
        db, account, first_name="Second", last_name="Insured", member_type="insured",
        addresses=[{"address1": "Second address", "city": "Toronto"}],
    )
    new_member_id = new_member.id
    response = asgi_client.put(
        f"/api/accounts/{code}/members/{new_member_id}", headers=headers,
        json={"is_primary": primary, "account_version": account.version},
    )
    assert response.status_code == 200, response.json()
    db.session.expire_all()
    reloaded = db.session.get(models.Account, code)
    assert reloaded.name == ("Second Insured & Old Name" if primary else "Old Name & Second Insured")
    assert reloaded.address1 == ("Second address" if primary else "Old Street")
    primaries = models.AccountMemberLink.query.filter_by(
        customer_code=code, member_type="insured", is_primary=True, end_date=None,
    ).all()
    assert len(primaries) == 1
    assert primaries[0].member_id == (new_member_id if primary else old_member_id)


def test_removing_primary_does_not_promote_another_insured(asgi_client, db, member_context):
    accounts, member, headers = member_context
    account = accounts[0]
    code, member_id = account.customer_code, member.id
    secondary = make_member(db, account, first_name="Second", last_name="Name")
    secondary_id = secondary.id
    response = asgi_client.request(
        "DELETE",
        f"/api/accounts/{code}/members/{member_id}",
        headers=headers,
        json={"account_version": account.version},
    )
    assert response.status_code == 204
    db.session.expire_all()
    reloaded = db.session.get(models.Account, code)
    assert reloaded.name == "Second Name" and reloaded.address1 is None
    assert not models.AccountMemberLink.query.filter_by(
        customer_code=code, member_id=secondary_id, end_date=None,
    ).one().is_primary


def test_role_change_away_from_source_clears_address(asgi_client, db, member_context):
    accounts, member, headers = member_context
    code0, code1 = accounts[0].customer_code, accounts[1].customer_code
    response = asgi_client.put(
        f"/api/accounts/{code0}/members/{member.id}", headers=headers,
        json={"member_type": "contact", "account_version": accounts[0].version},
    )
    assert response.status_code == 200
    db.session.expire_all()
    reloaded0 = db.session.get(models.Account, code0)
    reloaded1 = db.session.get(models.Account, code1)
    assert reloaded0.address1 is None and reloaded0.name == "Old Name"
    assert reloaded1.address1 == "Old Street"


def test_commercial_name_and_address_choose_same_entity(asgi_client, db, commissioned):
    headers = commissioned[3]
    account = make_account(db, name="Original", customer_type="commercial")
    code = account.customer_code
    first = make_member(
        db, account, member_type="entity", company_name="First Inc",
        addresses=[{"address1": "First address"}],
    )
    second = make_member(
        db, account, member_type="entity", company_name="Primary Inc", is_primary=True,
        addresses=[{"address1": "Fallback"}, {"is_primary": True, "address1": "Primary address"}],
    )
    first_id, second_id = first.id, second.id
    response = asgi_client.put(f"/api/members/{second_id}", headers=headers, json={
        "notes": "Refresh", "version": second.version,
    })
    assert response.status_code == 200
    db.session.expire_all()
    reloaded = db.session.get(models.Account, code)
    assert reloaded.name == "Primary Inc" and reloaded.address1 == "Primary address"
    response = asgi_client.put(
        f"/api/accounts/{code}/members/{second_id}", headers=headers,
        json={"is_primary": False, "account_version": reloaded.version},
    )
    assert response.status_code == 200
    db.session.expire_all()
    reloaded = db.session.get(models.Account, code)
    assert reloaded.name == "First Inc" and reloaded.address1 == "First address"
    assert db.session.get(models.AccountMember, first_id).company_name == "First Inc"


@pytest.mark.parametrize("entry", ["global", "scoped", "google"])
def test_invalid_profile_is_atomic_across_entry_points(asgi_client, db, member_context, commissioned, entry):
    accounts, member, headers = member_context
    account_codes = [account.customer_code for account in accounts]
    member_id = member.id
    payload = {"first_name": "Changed", "dob": "not-a-date"}
    if entry == "google":
        contact = models.GoogleContact(
            user_id=commissioned[2].id, google_resource_name="people/invalid",
            matched_member_id=member_id, matched_client_id=account_codes[0],
            match_status="approved",
        )
        db.session.add(contact)
        db.session.commit()
        path, payload = f"/api/google-contacts/{contact.id}/sync-update", {
            "app": {**payload, "member_version": member.version},
        }
    else:
        path = (f"/api/members/{member_id}" if entry == "global"
                else f"/api/accounts/{account_codes[0]}/members/{member_id}")
        payload["version" if entry == "global" else "member_version"] = member.version
    response = asgi_client.put(path, headers=headers, json=payload)
    assert response.status_code == 422, response.json()
    db.session.expire_all()
    assert db.session.get(models.AccountMember, member_id).first_name == "Old"
    assert all(db.session.get(models.Account, code).name == "Old Name" for code in account_codes)


@pytest.mark.parametrize("operation", ["profile", "link", "unlink"])
def test_audit_failure_rolls_back_entire_command(asgi_client, db, member_context, monkeypatch, operation):
    accounts, member, headers = member_context
    account = accounts[0]
    code, member_id = account.customer_code, member.id
    before = account.name, account.address1, account.version, member.first_name
    link_count = models.AccountMemberLink.query.count()

    def fail(*args, **kwargs):
        raise RuntimeError("Injected Member audit failure")

    monkeypatch.setattr(member_service, "create_audit_log", fail)
    if operation == "profile":
        response = asgi_client.put(f"/api/members/{member_id}", headers=headers, json={
            "first_name": "Changed", "version": member.version,
        })
    elif operation == "unlink":
        response = asgi_client.request(
            "DELETE",
            f"/api/accounts/{code}/members/{member_id}",
            headers=headers,
            json={"account_version": account.version},
        )
    else:
        new_account = make_account(db)
        response = asgi_client.post(f"/api/accounts/{new_account.customer_code}/members", headers=headers, json={
            "member_id": member_id, "member_type": "insured", "is_primary": True,
            "account_version": new_account.version,
        })
    assert response.status_code == 500, response.json()
    db.session.expire_all()
    reloaded_acct = db.session.get(models.Account, code)
    reloaded_member = db.session.get(models.AccountMember, member_id)
    assert (reloaded_acct.name, reloaded_acct.address1, reloaded_acct.version, reloaded_member.first_name) == before
    assert models.AccountMemberLink.query.count() == link_count
    assert all(link.end_date is None for link in reloaded_member.account_links)


def test_ended_accounts_are_not_resynced(asgi_client, db, member_context):
    accounts, member, headers = member_context
    code0, code1, member_id = accounts[0].customer_code, accounts[1].customer_code, member.id
    member_ver = member.version
    asgi_client.request(
        "DELETE",
        f"/api/accounts/{code1}/members/{member_id}",
        headers=headers,
        json={"account_version": accounts[1].version},
    )
    response = asgi_client.put(f"/api/members/{member_id}", headers=headers, json={
        "first_name": "Changed", "version": member_ver,
    })
    assert response.status_code == 200
    db.session.expire_all()
    assert db.session.get(models.Account, code0).name == "Changed Name"
    assert db.session.get(models.Account, code1).name == "Old Name"


def test_concurrent_relinks_keep_original_interval_and_single_active_pair(asgi_app, asgi_client, db, member_context):
    from fastapi.testclient import TestClient

    accounts, member, headers = member_context
    code, member_id = accounts[0].customer_code, member.id
    assert asgi_client.request(
        "DELETE",
        f"/api/accounts/{code}/members/{member_id}",
        headers=headers,
        json={"account_version": accounts[0].version},
    ).status_code == 204
    db.session.expire_all()
    account_version = db.session.get(models.Account, code).version
    db.session.remove()

    def execute():
        with TestClient(asgi_app) as worker:
            return worker.post(f"/api/accounts/{code}/members", headers=headers, json={
                "member_id": member_id, "member_type": "insured", "is_primary": True,
                "account_version": account_version,
            }).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(execute) for _ in range(2)]
        assert sorted(future.result(timeout=15) for future in futures) == [201, 409]
    db.session.expire_all()
    rows = models.AccountMemberLink.query.filter_by(customer_code=code, member_id=member_id).all()
    assert len(rows) == 2 and sum(row.end_date is None for row in rows) == 1


def test_profile_update_waits_for_account_lock_and_uses_committed_source(asgi_app, db, member_context):
    from fastapi.testclient import TestClient

    accounts, member, headers = member_context
    account_codes = [account.customer_code for account in accounts]
    member_id, engine = member.id, db.engine
    schema = db.session.execute(sa.text("SELECT current_schema()")).scalar_one()
    blocker = db.session.execute(sa.text("SELECT pg_backend_pid()")).scalar_one()
    member_service.lock_context([member_id])
    member.last_name = "Committed"
    db.session.flush()
    member_ver = member.version

    def execute():
        with TestClient(asgi_app) as worker:
            response = worker.put(f"/api/members/{member_id}", headers=headers, json={
                "first_name": "Changed", "version": member_ver,
            })
            return response.status_code, response.json()

    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(execute)
        try:
            deadline, blocked = monotonic() + 4, False
            while monotonic() < deadline:
                with engine.connect() as observer:
                    blocked = observer.execute(sa.text(
                        "SELECT EXISTS (SELECT 1 FROM pg_stat_activity WHERE application_name = :schema "
                        "AND wait_event_type = 'Lock' AND :blocker = ANY(pg_blocking_pids(pid)))"
                    ), {"schema": schema, "blocker": blocker}).scalar_one()
                if blocked:
                    break
                sleep(0.02)
            assert blocked, "Profile command did not wait for the Account/Member lock."
            db.session.commit()
        finally:
            db.session.rollback()
        status, body = future.result(timeout=10)
        assert status == 200, body
    db.session.expire_all()
    assert all(db.session.get(models.Account, code).name == "Changed Committed" for code in account_codes)


def test_member_merge_refreshes_both_profiles_without_touching_ended_account(asgi_client, db, member_context):
    accounts, member, headers = member_context
    account_codes = [account.customer_code for account in accounts]
    duplicate = make_member(db, accounts[0], first_name="Duplicate", last_name="Name")
    historical = make_account(db, name="History must stay")
    historical_code = historical.customer_code
    db.session.add(models.AccountMemberLink(
        customer_code=historical_code, member_id=duplicate.id,
        member_type="insured", end_date=date(2025, 1, 1),
    ))
    db.session.commit()
    preview = asgi_client.get(
        f"/api/members/{member.id}/merge-preview/{duplicate.id}", headers=headers,
    )
    assert preview.status_code == 200
    response = asgi_client.post(f"/api/members/{member.id}/merge", headers=headers, json={
        "duplicate_id": duplicate.id, "overrides": {"first_name": "Merged"},
        "survivor_version": member.version, "duplicate_version": duplicate.version,
        "preview_token": preview.json()["data"]["preview_token"],
    })
    assert response.status_code == 200, response.json()
    db.session.expire_all()
    assert all(db.session.get(models.Account, code).name == "Merged Name" for code in account_codes)
    assert db.session.get(models.Account, historical_code).name == "History must stay"


def test_account_merge_refreshes_derived_name_and_preserves_independent_fields(asgi_client, db, member_context):
    accounts, _, headers = member_context
    target = make_account(db, name="Original target", notes="Keep target metadata")
    target_code = target.customer_code
    preview = asgi_client.post(
        f"/api/accounts/{target_code}/merge/{accounts[0].customer_code}", headers=headers,
        json={"dry_run": True},
    )
    assert preview.status_code == 200
    response = asgi_client.post(
        f"/api/accounts/{target_code}/merge/{accounts[0].customer_code}", headers=headers,
        json={
            "target_version": target.version,
            "source_version": accounts[0].version,
            "preview_token": preview.json()["preview"]["preview_token"],
        },
    )
    assert response.status_code == 200, response.json()
    db.session.expire_all()
    reloaded = db.session.get(models.Account, target_code)
    assert reloaded.name == "Old Name" and reloaded.address1 == "Old Street"
    assert reloaded.notes == "Keep target metadata"


def test_empty_source_fields_clear_but_contact_arrays_stay_independent(asgi_client, db, member_context):
    accounts, member, headers = member_context
    account_codes = [account.customer_code for account in accounts]
    for account in accounts:
        account.phones = [{"number": "Account phone"}]
        account.emails = [{"email": "account@example.test"}]
    db.session.commit()
    response = asgi_client.put(f"/api/members/{member.id}", headers=headers, json={
        "phones": [], "emails": [], "addresses": [{
            "type": "mailing", "is_primary": True, "address1": "",
            "address2": None, "city": "", "province": "", "postal_code": "",
        }], "version": member.version,
    })
    assert response.status_code == 200
    db.session.expire_all()
    reloaded = [db.session.get(models.Account, code) for code in account_codes]
    assert all(account.address1 is None and account.city is None for account in reloaded)
    assert all(account.phones == [{"number": "Account phone"}] for account in reloaded)
    assert all(account.emails == [{"email": "account@example.test"}] for account in reloaded)


def test_account_creation_has_explicit_session_independent_of_previous_update(asgi_client, db, commissioned):
    response = asgi_client.post("/api/accounts", headers=commissioned[3], json={
        "customer_code": "990099", "name": "Initialization independent",
        "branch_id": commissioned[0].branch_id,
    })
    assert response.status_code == 201, response.json()


def test_projection_version_only_changes_when_derived_values_change(asgi_client, db, member_context):
    accounts, member, headers = member_context
    account_codes = [account.customer_code for account in accounts]
    member_id = member.id
    first_resp = asgi_client.put(f"/api/members/{member_id}", headers=headers, json={
        "notes": "First", "version": member.version,
    })
    assert first_resp.status_code == 200
    db.session.expire_all()
    versions = [db.session.get(models.Account, code).version for code in account_codes]
    next_member_ver = first_resp.json()["data"]["version"]
    assert asgi_client.put(f"/api/members/{member_id}", headers=headers, json={
        "notes": "Second", "version": next_member_ver,
    }).status_code == 200
    db.session.expire_all()
    assert [db.session.get(models.Account, code).version for code in account_codes] == versions


def test_primary_cardinality_is_per_type_and_role_changes_demote_destination(asgi_client, db, member_context):
    accounts, member, headers = member_context
    account = accounts[0]
    code, member_id = account.customer_code, member.id
    contact = make_member(db, account, member_type="contact", first_name="Contact", is_primary=True)
    contact_id = contact.id
    response = asgi_client.put(
        f"/api/accounts/{code}/members/{member_id}", headers=headers,
        json={"member_type": "contact", "account_version": account.version},
    )
    assert response.status_code == 200
    links = models.AccountMemberLink.query.filter_by(customer_code=code, end_date=None).all()
    assert next(link for link in links if link.member_id == member_id).is_primary
    assert not next(link for link in links if link.member_id == contact_id).is_primary
    assert models.AuditLog.query.filter_by(entity_type="account_member_link").count() >= 2


def test_google_commercial_fallback_updates_selected_entity_not_a_ghost_account_field(compat_asgi_client, db, commissioned):
    client = compat_asgi_client
    headers = commissioned[3]
    account = make_account(db, name="Old Inc", customer_type="commercial")
    member = make_member(db, account, member_type="entity", company_name="Old Inc", is_primary=True)
    contact = models.GoogleContact(
        user_id=commissioned[2].id, google_resource_name="people/entity",
        matched_client_id=account.customer_code, match_status="approved",
    )
    db.session.add(contact)
    db.session.commit()
    response = client.put(f"/api/google-contacts/{contact.id}/sync-update", headers=headers, json={
        "app": {
            "company_name": "New Inc", "address1": "New address", "address2": "Unit 2",
            "member_version": member.version,
        },
    })
    assert response.status_code == 200, response.get_json()
    db.session.expire_all()
    assert member.company_name == account.name == "New Inc"
    assert account.address1 == "New address" and account.address2 == "Unit 2"
    assert member.addresses[0]["address2"] == "Unit 2"


@pytest.mark.parametrize("stored", [[None]])
def test_google_rejects_malformed_stored_addresses_without_silent_conversion(
    compat_asgi_client, db, member_context, commissioned, stored
):
    client = compat_asgi_client
    accounts, member, headers = member_context
    member.addresses = stored
    db.session.commit()
    google = models.GoogleContact(
        user_id=commissioned[2].id, google_resource_name="people/address",
        match_status="approved", matched_client_id=accounts[0].customer_code, matched_member_id=member.id,
    )
    db.session.add(google)
    db.session.commit()
    response = client.put(f"/api/google-contacts/{google.id}/sync-update", headers=headers, json={
        "app": {
            "first_name": "Must roll back", "address1": "New street",
            "member_version": member.version,
        },
    })
    assert response.status_code == 422
    db.session.expire_all()
    assert member.first_name == "Old" and member.addresses == stored
    assert all(account.name == "Old Name" for account in accounts)


@pytest.mark.parametrize("invalid", [0, False, [], {}])
def test_google_rejects_invalid_address_fields_without_treating_them_as_clears(compat_asgi_client, db, member_context, commissioned, invalid):
    client = compat_asgi_client
    accounts, member, headers = member_context
    google = models.GoogleContact(
        user_id=commissioned[2].id, google_resource_name="people/address",
        match_status="approved", matched_client_id=accounts[0].customer_code, matched_member_id=member.id,
    )
    db.session.add(google)
    db.session.commit()
    response = client.put(f"/api/google-contacts/{google.id}/sync-update", headers=headers, json={
        "app": {"address1": invalid, "member_version": member.version},
    })
    assert response.status_code == 422
    db.session.expire_all()
    assert member.addresses[0]["address1"] == "Old Street"


@pytest.mark.parametrize("has_entity", [False, True])
def test_account_type_change_updates_projection_once_and_clears_removed_source(asgi_client, db, member_context, has_entity):
    accounts, _, headers = member_context
    account = accounts[0]
    code = account.customer_code
    if has_entity:
        make_member(db, account, member_type="entity", company_name="Business Inc", is_primary=True,
                    addresses=[{"address1": "Company street"}])
    version = account.version
    response = asgi_client.put(f"/api/accounts/{code}", headers=headers, json={
        "customer_type": "commercial", "version": version,
    })
    assert response.status_code == 200, response.json()
    db.session.expire_all()
    reloaded = db.session.get(models.Account, code)
    assert reloaded.version == version + 1
    assert reloaded.name == ("Business Inc" if has_entity else "Old Name")
    assert reloaded.address1 == ("Company street" if has_entity else None)
    assert reloaded.address2 is None
