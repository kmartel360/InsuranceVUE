"""Integration tests for FastAPI System Settings & Document Settings endpoints."""

from __future__ import annotations

import models


def _seed_canonical_settings(db) -> dict[str, models.SystemSettings]:
    rows = [
        models.SystemSettings(
            key="system.timezone",
            value="America/Toronto",
            value_type="string",
            category="system",
            description="Display timezone",
            is_editable=True,
        ),
        models.SystemSettings(
            key="testing.account_reset_enabled",
            value="false",
            value_type="bool",
            category="system",
            description="Test reset toggle",
            is_editable=True,
        ),
        models.SystemSettings(
            key="documents.max_upload_size_mb",
            value="10",
            value_type="int",
            category="documents",
            description="Max upload size",
            is_editable=True,
        ),
        models.SystemSettings(
            key="documents.client_storage_path",
            value="docs/clientdocuments",
            value_type="string",
            category="documents",
            description="Client docs path",
            is_editable=True,
        ),
        models.SystemSettings(
            key="liability_slip_category_name",
            value="LIABILITY SLIP",
            value_type="string",
            category="documents",
            description="Liability slip category",
            is_editable=True,
        ),
    ]
    for row in rows:
        db.session.add(row)
    db.session.commit()
    return {row.key: row for row in rows}


def test_system_settings_permissions_and_timezone_access(
    asgi_client, db, auth_headers, admin_headers,
):
    _seed_canonical_settings(db)

    # Unauthenticated blocked everywhere
    assert asgi_client.get("/api/system-settings").status_code == 401
    assert asgi_client.get("/api/system-settings/timezone").status_code == 401
    assert asgi_client.get("/api/system-settings/status").status_code == 401

    # Regular user can read /timezone, but cannot read/modify admin settings or status
    tz_resp = asgi_client.get("/api/system-settings/timezone", headers=auth_headers)
    assert tz_resp.status_code == 200
    assert tz_resp.json() == {"timezone": "America/Toronto"}
    assert asgi_client.get("/api/system-settings", headers=auth_headers).status_code == 403
    assert asgi_client.get("/api/system-settings/status", headers=auth_headers).status_code == 403

    # Admin can read grouped settings, category-filtered settings, and operational status
    grouped = asgi_client.get("/api/system-settings", headers=admin_headers)
    assert grouped.status_code == 200
    assert set(grouped.json()["data"].keys()) == {"system", "documents"}

    docs_only = asgi_client.get("/api/system-settings?category=documents", headers=admin_headers)
    assert docs_only.status_code == 200
    assert docs_only.json()["category"] == "documents"
    assert len(docs_only.json()["data"]) == 3

    status_resp = asgi_client.get("/api/system-settings/status", headers=admin_headers)
    assert status_resp.status_code == 200
    body = status_resp.json()
    assert body["timezone"] == "America/Toronto"
    assert body["token_policy"]["access_token_hours"] >= 1
    assert body["token_policy"]["refresh_token_days"] >= 1


def test_system_settings_validation_update_and_audit(asgi_client, db, admin_headers):
    seeded = _seed_canonical_settings(db)

    # Invalid IANA timezone is rejected
    bad_tz = asgi_client.put(
        f"/api/system-settings/{seeded['system.timezone'].id}",
        headers=admin_headers,
        json={"value": "Mars/Olympus"},
    )
    assert bad_tz.status_code == 422

    # Valid timezone update succeeds and reflects on /timezone immediately
    good_tz = asgi_client.put(
        f"/api/system-settings/{seeded['system.timezone'].id}",
        headers=admin_headers,
        json={"value": "America/Vancouver"},
    )
    assert good_tz.status_code == 200
    assert good_tz.json()["data"]["value"] == "America/Vancouver"
    assert (
        asgi_client.get("/api/system-settings/timezone", headers=admin_headers).json()["timezone"]
        == "America/Vancouver"
    )

    # Upload size out of range (1-100 MB) is rejected
    bad_mb = asgi_client.put(
        f"/api/system-settings/{seeded['documents.max_upload_size_mb'].id}",
        headers=admin_headers,
        json={"value": 500},
    )
    assert bad_mb.status_code == 422

    good_mb = asgi_client.put(
        f"/api/system-settings/{seeded['documents.max_upload_size_mb'].id}",
        headers=admin_headers,
        json={"value": 25},
    )
    assert good_mb.status_code == 200
    assert good_mb.json()["data"]["value"] == 25

    # Path traversal rejected on storage paths
    bad_path = asgi_client.put(
        f"/api/system-settings/{seeded['documents.client_storage_path'].id}",
        headers=admin_headers,
        json={"value": "../etc/passwd"},
    )
    assert bad_path.status_code == 422

    # Cache clear works cleanly and writes valid non-null audit log
    cache_resp = asgi_client.post("/api/system-settings/cache/clear", headers=admin_headers)
    assert cache_resp.status_code == 200

    audit_ops = {
        row.operation
        for row in db.session.query(models.AuditLog)
        .filter_by(entity_type="system_settings")
        .all()
    }
    assert {"update", "clear_cache"}.issubset(audit_ops)


def test_system_settings_json_not_double_encoded_and_protected_paths_blocked(
    asgi_client, db, admin_headers,
):
    from app.utils.core.settings_service import SettingsService

    seeded = _seed_canonical_settings(db)
    json_setting = models.SystemSettings(
        key="system.sample_json",
        value='{"initial": true}',
        value_type="json",
        category="system",
        description="Sample JSON setting",
        is_editable=True,
    )
    db.session.add(json_setting)
    db.session.commit()

    # Updating a json-typed setting with a JSON string must store an object, not double-encode
    resp = asgi_client.put(
        f"/api/system-settings/{json_setting.id}",
        headers=admin_headers,
        json={"value": '{"enabled": true, "limit": 5}'},
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["value"] == {"enabled": True, "limit": 5}

    # Protected OS absolute directories (including /./etc normalization) are blocked
    path_id = seeded["documents.client_storage_path"].id
    for blocked in ("/", "/etc", "/etc/nginx", "/./etc", "/root/docs", "/proc/self"):
        r = asgi_client.put(
            f"/api/system-settings/{path_id}",
            headers=admin_headers,
            json={"value": blocked},
        )
        assert r.status_code == 422, f"Expected 422 for {blocked}, got {r.status_code}"

    # Legitimate mounted absolute paths (e.g. Docker/NAS volume) remain allowed
    allowed = asgi_client.put(
        f"/api/system-settings/{path_id}",
        headers=admin_headers,
        json={"value": "/mnt/nas/client_documents"},
    )
    assert allowed.status_code == 200
    assert allowed.json()["data"]["value"] == "/mnt/nas/client_documents"

    # SettingsService.set() invalidates both un-categorized and category-scoped cache keys
    SettingsService.clear_cache()
    assert SettingsService.get("system.timezone") == "America/Toronto"
    assert SettingsService.get("system.timezone", category="system") == "America/Toronto"
    SettingsService.set("system.timezone", "America/Halifax")
    assert SettingsService.get("system.timezone") == "America/Halifax"
    assert SettingsService.get("system.timezone", category="system") == "America/Halifax"
