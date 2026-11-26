import models
from tests.factories import make_account


def _set_global_rewrite_switch(db, enabled):
    setting = models.SystemSettings(
        key="policy_rewrite.enabled",
        value=str(enabled).lower(),
        value_type="bool",
        category="system",
        description="Global policy rewrite pilot switch.",
        is_editable=True,
    )
    db.session.add(setting)
    db.session.commit()
    return setting


def test_account_detail_reports_rewrite_enrollment_and_global_availability(
    app, db, admin_headers
):
    account = make_account(db, policy_rewrite_enabled=False)
    client = app.test_client()

    response = client.get(f"/api/accounts/{account.customer_code}", headers=admin_headers)

    assert response.status_code == 200
    assert response.json["policy_rewrite_enabled"] is False
    assert response.json["policy_rewrite_available"] is True

    _set_global_rewrite_switch(db, False)
    response = client.get(f"/api/accounts/{account.customer_code}", headers=admin_headers)

    assert response.status_code == 200
    assert response.json["policy_rewrite_available"] is False


def test_only_admin_can_change_account_rewrite_enrollment(
    app, db, auth_headers
):
    account = make_account(db)
    client = app.test_client()

    response = client.put(
        f"/api/accounts/{account.customer_code}/policy-rewrite",
        json={"enabled": True, "version": account.version},
        headers=auth_headers,
    )

    assert response.status_code == 403
    db.session.refresh(account)
    assert account.policy_rewrite_enabled is False


def test_generic_account_update_cannot_change_rewrite_enrollment(
    app, db, auth_headers
):
    account = make_account(db)
    client = app.test_client()

    response = client.put(
        f"/api/accounts/{account.customer_code}",
        json={"policy_rewrite_enabled": True, "version": account.version},
        headers=auth_headers,
    )

    assert response.status_code == 200
    db.session.refresh(account)
    assert account.policy_rewrite_enabled is False


def test_admin_enrollment_is_audited_and_versioned(
    app, db, admin_headers
):
    account = make_account(db)
    _set_global_rewrite_switch(db, True)
    client = app.test_client()
    initial_version = account.version

    response = client.put(
        f"/api/accounts/{account.customer_code}/policy-rewrite",
        json={"enabled": True, "version": initial_version},
        headers=admin_headers,
    )

    assert response.status_code == 200
    assert response.json["data"]["policy_rewrite_enabled"] is True
    assert response.json["data"]["policy_rewrite_available"] is True
    assert response.json["data"]["version"] > initial_version
    audit = models.AuditLog.query.filter_by(
        entity_type="account",
        entity_id=account.customer_code,
        operation="update",
    ).one()
    assert "policy_rewrite_enabled" in audit.changes


def test_global_switch_blocks_new_enrollment_without_audit(
    app, db, admin_headers
):
    account = make_account(db)
    _set_global_rewrite_switch(db, False)
    client = app.test_client()

    response = client.put(
        f"/api/accounts/{account.customer_code}/policy-rewrite",
        json={"enabled": True, "version": account.version},
        headers=admin_headers,
    )

    assert response.status_code == 409
    assert response.json["error"] == "Policy rewrite pilot is disabled"
    db.session.refresh(account)
    assert account.policy_rewrite_enabled is False
    assert models.AuditLog.query.filter_by(
        entity_type="account",
        entity_id=account.customer_code,
        operation="update",
    ).count() == 0


def test_global_kill_switch_disables_availability_without_changing_enrollment(
    app, db, admin_headers
):
    account = make_account(db, policy_rewrite_enabled=True)
    _set_global_rewrite_switch(db, True)
    client = app.test_client()

    enabled_response = client.get(
        f"/api/accounts/{account.customer_code}", headers=admin_headers
    )
    assert enabled_response.json["policy_rewrite_available"] is True

    setting = models.SystemSettings.query.filter_by(key="policy_rewrite.enabled").one()
    setting.set_typed_value(False)
    db.session.commit()

    disabled_response = client.get(
        f"/api/accounts/{account.customer_code}", headers=admin_headers
    )
    assert disabled_response.status_code == 200
    assert disabled_response.json["policy_rewrite_enabled"] is True
    assert disabled_response.json["policy_rewrite_available"] is False
    db.session.refresh(account)
    assert account.policy_rewrite_enabled is True


def test_stale_account_version_cannot_change_rewrite_enrollment(
    app, db, admin_headers
):
    account = make_account(db)
    _set_global_rewrite_switch(db, True)
    client = app.test_client()
    initial_version = account.version

    first_response = client.put(
        f"/api/accounts/{account.customer_code}/policy-rewrite",
        json={"enabled": True, "version": initial_version},
        headers=admin_headers,
    )
    assert first_response.status_code == 200

    stale_response = client.put(
        f"/api/accounts/{account.customer_code}/policy-rewrite",
        json={"enabled": False, "version": initial_version},
        headers=admin_headers,
    )

    assert stale_response.status_code == 409
    db.session.refresh(account)
    assert account.policy_rewrite_enabled is True
