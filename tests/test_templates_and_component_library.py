"""Integration tests for FastAPI General Document Templates & Shared Component Library routers."""

from __future__ import annotations

import models
from tests.auth_support import established_session_headers
from tests.factories import make_account, make_branch, make_brokerage


def test_zero_api_routes_remain_on_flask(app):
    flask_api_rules = [
        rule.rule for rule in app.url_map.iter_rules() if rule.rule.startswith("/api/")
    ]
    assert flask_api_rules == [], f"Expected zero Flask /api/* routes, found: {flask_api_rules}"


def test_document_templates_rbac_crud_mappings_scope_and_audit(
    asgi_client, db, admin_headers, make_user,
):
    brokerage = make_brokerage(db)
    branch_a = make_branch(db, brokerage=brokerage)
    branch_b = make_branch(db, brokerage=brokerage)
    broker = make_user(
        email="tpl-broker@example.test",
        user_level="agent",
        brokerage_id=brokerage.id,
        branch_id=branch_a.id,
    )
    broker_headers = established_session_headers(broker)
    out_of_scope_account = make_account(
        db,
        brokerage_id=brokerage.id,
        branch_id=branch_b.id,
    )

    tpl = models.DocumentTemplate(
        name="General Welcome Letter",
        description="Account welcome letter",
        category="general",
        template_filename="welcome.docx",
        template_path="/tmp/nonexistent-welcome.docx",
        file_size=1234,
        is_active=True,
        requires_policy=False,
        field_mappings={
            "database_fields": [],
            "custom_fields": [],
            "extracted_variables": ["client_name"],
        },
        version=1,
    )
    db.session.add(tpl)
    db.session.commit()

    # Unauthenticated rejected
    assert asgi_client.get("/api/document-templates").status_code == 401
    assert asgi_client.get("/api/template-fields/available-tables").status_code == 401

    # Regular broker can list/get active templates, but cannot mutate or access admin mapping endpoints
    listed = asgi_client.get("/api/document-templates?is_active=true", headers=broker_headers)
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["data"][0]["name"] == "General Welcome Letter"

    detail = asgi_client.get(f"/api/document-templates/{tpl.id}", headers=broker_headers)
    assert detail.status_code == 200
    assert detail.json()["id"] == tpl.id

    assert (
        asgi_client.put(
            f"/api/document-templates/{tpl.id}",
            headers=broker_headers,
            json={"name": "Hijacked"},
        ).status_code
        == 403
    )
    assert (
        asgi_client.delete(
            f"/api/document-templates/{tpl.id}",
            headers=broker_headers,
        ).status_code
        == 403
    )
    assert (
        asgi_client.get("/api/template-fields/available-tables", headers=broker_headers).status_code
        == 403
    )

    # Generating for an out-of-scope account is rejected with 404
    out_of_scope_gen = asgi_client.post(
        f"/api/document-templates/{tpl.id}/generate",
        headers=broker_headers,
        json={"client_code": out_of_scope_account.customer_code},
    )
    assert out_of_scope_gen.status_code == 404

    # Admin can inspect available tables, table fields, suggest mappings, update mappings, update & delete
    tables_resp = asgi_client.get("/api/template-fields/available-tables", headers=admin_headers)
    assert tables_resp.status_code == 200
    assert isinstance(tables_resp.json()["tables"], list)

    fields_resp = asgi_client.get("/api/template-fields/table/client/fields", headers=admin_headers)
    assert fields_resp.status_code == 200
    assert len(fields_resp.json()["fields"]) > 0

    suggest_resp = asgi_client.post(
        "/api/template-fields/suggest",
        headers=admin_headers,
        json={"variable": "client_name", "top_n": 3},
    )
    assert suggest_resp.status_code == 200
    assert "suggestions" in suggest_resp.json()

    # Suggest requires variable or variables
    bad_suggest = asgi_client.post(
        "/api/template-fields/suggest",
        headers=admin_headers,
        json={"top_n": 3},
    )
    assert bad_suggest.status_code == 422

    # Save field mappings increments version and preserves extracted_variables
    mappings_resp = asgi_client.post(
        f"/api/document-templates/{tpl.id}/field-mappings",
        headers=admin_headers,
        json={
            "database_fields": [
                {"variable_name": "client_name", "source_table": "client", "source_field": "name"}
            ],
            "custom_fields": [],
        },
    )
    assert mappings_resp.status_code == 200, mappings_resp.text
    assert mappings_resp.json()["version"] == 2
    assert mappings_resp.json()["field_mappings"]["extracted_variables"] == ["client_name"]

    # Update metadata & duplicate-name 409 check
    other = models.DocumentTemplate(
        name="Existing Template",
        template_filename="existing.docx",
        template_path="/tmp/nonexistent-existing.docx",
        is_active=True,
        version=1,
    )
    db.session.add(other)
    db.session.commit()

    dup_resp = asgi_client.put(
        f"/api/document-templates/{tpl.id}",
        headers=admin_headers,
        json={"name": "Existing Template"},
    )
    assert dup_resp.status_code == 409

    upd_resp = asgi_client.put(
        f"/api/document-templates/{tpl.id}",
        headers=admin_headers,
        json={"description": "Updated description"},
    )
    assert upd_resp.status_code == 200
    assert upd_resp.json()["template"]["version"] == 3

    # Generation history
    hist_resp = asgi_client.get(
        f"/api/document-templates/{tpl.id}/generations",
        headers=admin_headers,
    )
    assert hist_resp.status_code == 200
    assert hist_resp.json()["logs"] == []

    # Delete + AuditLog verification
    tpl_id = tpl.id
    del_resp = asgi_client.delete(f"/api/document-templates/{tpl_id}", headers=admin_headers)
    assert del_resp.status_code == 200
    db.session.expire_all()
    assert db.session.get(models.DocumentTemplate, tpl_id) is None
    assert (
        models.AuditLog.query.filter_by(
            entity_type="document_template", entity_id=str(tpl_id)
        ).count()
        >= 3
    )


def test_component_library_rbac_crud_validation_and_audit(
    asgi_client, db, admin_headers, make_user,
):
    broker = make_user(email="comp-broker@example.test", user_level="agent")
    broker_headers = established_session_headers(broker)

    # Unauthenticated rejected
    assert asgi_client.get("/api/template-management/section-library").status_code == 401

    # Non-admin broker cannot create/update/delete components
    payload = {
        "code": "building_info",
        "name": "Building Information",
        "category": "Property",
        "section_type": "form",
        "field_schema": {
            "version": "1.0",
            "fields": [
                {"_uid": "u1", "key": "year_built", "name": "year_built", "label": "Year Built", "type": "number"},
            ],
        },
    }
    assert (
        asgi_client.post(
            "/api/template-management/section-library",
            headers=broker_headers,
            json=payload,
        ).status_code
        == 403
    )

    # Duplicate field keys rejected with 422
    bad_payload = {
        **payload,
        "field_schema": {
            "fields": [
                {"key": "dup_key", "type": "text"},
                {"key": "dup_key", "type": "number"},
            ],
        },
    }
    assert (
        asgi_client.post(
            "/api/template-management/section-library",
            headers=admin_headers,
            json=bad_payload,
        ).status_code
        == 422
    )

    # Admin creates component; second create with same code auto-suffixes _2
    first = asgi_client.post(
        "/api/template-management/section-library",
        headers=admin_headers,
        json=payload,
    )
    assert first.status_code == 201, first.text
    first_id = first.json()["id"]
    assert first.json()["code"] == "building_info"
    assert first.json()["reusability_info"]["usage_count"] == 0

    second = asgi_client.post(
        "/api/template-management/section-library",
        headers=admin_headers,
        json=payload,
    )
    assert second.status_code == 201
    second_id = second.json()["id"]
    assert second.json()["code"] == "building_info_2"

    # List & get & usage
    listed = asgi_client.get(
        "/api/template-management/section-library?category=Property&per_page=10",
        headers=broker_headers,
    )
    assert listed.status_code == 200
    assert listed.json()["total"] == 2
    assert "Property" in listed.json()["categories"]

    fetched = asgi_client.get(
        f"/api/template-management/section-library/{first_id}",
        headers=broker_headers,
    )
    assert fetched.status_code == 200
    assert fetched.json()["name"] == "Building Information"

    usage = asgi_client.get(
        f"/api/template-management/section-library/{first_id}/usage",
        headers=broker_headers,
    )
    assert usage.status_code == 200
    assert usage.json()["usage_count"] == 0

    # Update rejects colliding code with 400
    dup_upd = asgi_client.put(
        f"/api/template-management/section-library/{second_id}",
        headers=admin_headers,
        json={"code": "building_info"},
    )
    assert dup_upd.status_code == 400

    # Update succeeds
    upd = asgi_client.put(
        f"/api/template-management/section-library/{first_id}",
        headers=admin_headers,
        json={"name": "Updated Building Info"},
    )
    assert upd.status_code == 200
    assert upd.json()["name"] == "Updated Building Info"

    # Soft delete & permanent delete
    soft_del = asgi_client.delete(
        f"/api/template-management/section-library/{first_id}",
        headers=admin_headers,
    )
    assert soft_del.status_code == 200
    db.session.expire_all()
    assert db.session.get(models.FormComponent, first_id).is_active is False

    hard_del = asgi_client.delete(
        f"/api/template-management/section-library/{second_id}/permanent",
        headers=admin_headers,
    )
    assert hard_del.status_code == 200
    db.session.expire_all()
    assert db.session.get(models.FormComponent, second_id) is None

    assert (
        models.AuditLog.query.filter_by(
            entity_type="form_component", entity_id=str(first_id)
        ).count()
        >= 3
    )
