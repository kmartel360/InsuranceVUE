"""Integration tests for FastAPI General Document Templates router."""

from __future__ import annotations

import models
from tests.auth_support import established_session_headers
from tests.factories import make_account, make_branch, make_brokerage


def test_all_api_routes_served_natively_by_fastapi(asgi_app):
    paths = set(asgi_app.openapi()["paths"].keys())
    assert "/api/document-templates" in paths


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
