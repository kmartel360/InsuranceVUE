"""Automatic change-letter generation when a policy change is issued."""

import io
import json
import logging
import shutil

import pytest
import sqlalchemy as sa
from pypdf import PdfReader

import models
from app.services.policy.rewrite_documents import auto_generation, service
from tests.test_policy_rewrite_changes import edit, fixed_clock, start  # noqa: F401
from tests.test_policy_rewrite_documents import _upload, backend  # noqa: F401

GENERIC_FAILURE = "The document could not be generated."


@pytest.fixture
def rendered(monkeypatch):
    calls = []

    def render(template, context, path):
        calls.append({
            "template_id": template.id,
            "revision_type": context["revision_type"],
            "has_change": "change" in context["data"],
        })
        path.write_bytes(b"%PDF-1.7\nsample")

    monkeypatch.setattr(service, "_render_pdf", render)
    return calls


def _letter(backend, headers, name, **metadata):
    response = _upload(backend, headers, metadata={"name": name, "purpose": "change_letter", **metadata})
    assert response.status_code == 201, response.json
    return response.json["data"]["id"]


def _scope(backend, db, name):
    line_id = backend.quote.line_of_business_id
    if name == "other_line":
        other = models.LineOfBusiness(name="Another auto line", coverage_type="auto", business_segment="personal")
        db.session.add(other)
        db.session.commit()
        return {"contract_type": None, "line_of_business_id": other.id}
    return {
        "shared": {"contract_type": None},
        "contract_type": {"contract_type": "auto"},
        "other_contract_type": {"contract_type": "home"},
        "line": {"contract_type": None, "line_of_business_id": line_id},
        "line_and_type": {"contract_type": "auto", "line_of_business_id": line_id},
    }[name]


def _draft(backend, headers):
    return edit(backend.client, backend.path, headers, start(backend.client, backend.path, headers))


def _issue(backend, headers, result, **extra):
    endpoint = f"{backend.path}/changes/{result['change']['id']}"
    reviewed = backend.client.post(endpoint + "/review", headers=headers, json={"version": result["version"]})
    assert reviewed.status_code == 200, reviewed.json
    return backend.client.post(
        endpoint + "/issue", headers=headers,
        json={"version": result["version"], "financials": None, **extra},
    )


def _documents(backend):
    return models.Document.query.filter_by(policy_rewrite_quote_id=backend.quote.id).all()


def test_issue_without_an_applicable_template_generates_nothing(backend, db, admin_headers, rendered):
    response = _issue(backend, admin_headers, _draft(backend, admin_headers))
    assert response.status_code == 200, response.json
    assert response.json["data"]["change"]["status"] == "issued"
    assert response.json["data"]["documents"] == {"generated": [], "skipped": [], "failed": []}
    assert rendered == []
    assert _documents(backend) == []


def test_automatic_letters_requiring_asset_selection_are_skipped(
    backend, db, admin_headers, rendered,
):
    template_id = _letter(backend, admin_headers, "Vehicle change letter", selection_type="vehicle")
    response = _issue(backend, admin_headers, _draft(backend, admin_headers))
    assert response.status_code == 200, response.json
    result = response.json["data"]["documents"]
    assert result["generated"] == result["failed"] == []
    assert result["skipped"] == [{
        "template_id": template_id, "name": "Vehicle change letter", "reason": "requires_inputs",
    }]
    assert rendered == []


def test_issue_generates_the_letter_from_the_new_change_revision(backend, db, admin_headers, rendered):
    template_id = _letter(backend, admin_headers, "Change letter")
    ignored = _letter(backend, admin_headers, "Retired change letter")
    assert backend.client.put(
        f"/api/policy-rewrite/document-templates/{ignored}", json={"is_active": False}, headers=admin_headers,
    ).status_code == 200
    assert _upload(
        backend, admin_headers, metadata={"name": "Insurer form", "purpose": "insurer_form"},
    ).status_code == 201

    response = _issue(backend, admin_headers, _draft(backend, admin_headers))

    assert response.status_code == 200, response.json
    revision = models.PolicyRewriteRevision.query.filter_by(revision_type="change_issue").one()
    (document,) = _documents(backend)
    assert response.json["data"]["documents"] == {
        "generated": [{"template_id": template_id, "name": "Change letter", "document_id": document.id}],
        "skipped": [],
        "failed": [],
    }
    assert document.policy_rewrite_revision_id == revision.id
    assert document.policy_rewrite_cancellation_id is None
    assert document.policy_rewrite_document_template_id == template_id
    assert rendered == [{"template_id": template_id, "revision_type": "change_issue", "has_change": True}]
    audit = models.AuditLog.query.filter_by(entity_type="policy_rewrite_document", entity_id=str(document.id)).one()
    assert json.loads(audit.changes)["automatic"] is True


def test_manual_generation_is_not_marked_automatic(backend, db, admin_headers, rendered):
    template_id = _letter(backend, admin_headers, "Change letter")
    response = _issue(backend, admin_headers, _draft(backend, admin_headers), generate_change_letter=False)
    assert response.status_code == 200, response.json
    revision = models.PolicyRewriteRevision.query.filter_by(revision_type="change_issue").one()
    manual = backend.client.post(
        f"{backend.path}/revisions/{revision.id}/documents", json={"template_id": template_id}, headers=admin_headers,
    )
    assert manual.status_code == 201, manual.json
    audit = models.AuditLog.query.filter_by(entity_type="policy_rewrite_document").one()
    assert "automatic" not in json.loads(audit.changes)


@pytest.mark.parametrize(("templates", "expected"), [
    ([("All policies", "shared"), ("Contract type", "contract_type")], ["Contract type"]),
    ([("All policies", "shared"), ("Contract type", "contract_type"), ("Line", "line")], ["Line"]),
    ([("Line", "line"), ("Line and type", "line_and_type")], ["Line", "Line and type"]),
    ([("B tie", "contract_type"), ("A tie", "contract_type"), ("All policies", "shared")], ["A tie", "B tie"]),
    ([("All policies", "shared"), ("Home only", "other_contract_type")], ["All policies"]),
    ([("All policies", "shared"), ("Other line", "other_line")], ["All policies"]),
    ([("Home only", "other_contract_type"), ("Other line", "other_line")], []),
])
def test_the_most_specific_applicable_scope_wins_and_ties_all_generate(
    backend, db, admin_headers, rendered, templates, expected,
):
    for name, scope in templates:
        _letter(backend, admin_headers, name, **_scope(backend, db, scope))

    response = _issue(backend, admin_headers, _draft(backend, admin_headers))

    assert response.status_code == 200, response.json
    documents = response.json["data"]["documents"]
    assert [row["name"] for row in documents["generated"]] == expected
    assert documents["skipped"] == documents["failed"] == []
    assert len(_documents(backend)) == len(expected)


def test_templates_that_need_one_off_inputs_are_skipped_and_stay_available_manually(
    backend, db, admin_headers, rendered,
):
    needs_input = _letter(backend, admin_headers, "Needs a reason", input_fields=[
        {"key": "reason", "label": "Reason", "type": "text", "required": True},
    ])
    optional = _letter(backend, admin_headers, "Optional note", input_fields=[
        {"key": "note", "label": "Note", "type": "text"},
    ])

    response = _issue(backend, admin_headers, _draft(backend, admin_headers))

    assert response.status_code == 200, response.json
    documents = response.json["data"]["documents"]
    assert [row["template_id"] for row in documents["generated"]] == [optional]
    assert documents["skipped"] == [{"template_id": needs_input, "name": "Needs a reason", "reason": "requires_inputs"}]
    assert documents["failed"] == []
    assert [call["template_id"] for call in rendered] == [optional]
    revision = models.PolicyRewriteRevision.query.filter_by(revision_type="change_issue").one()
    manual = backend.client.post(
        f"{backend.path}/revisions/{revision.id}/documents",
        json={"template_id": needs_input, "inputs": {"reason": "Client request"}}, headers=admin_headers,
    )
    assert manual.status_code == 201, manual.json


def test_skipping_the_specific_template_does_not_fall_back_to_a_broader_one(backend, db, admin_headers, rendered):
    _letter(backend, admin_headers, "All policies", **_scope(backend, db, "shared"))
    specific = _letter(backend, admin_headers, "Line letter", **_scope(backend, db, "line"), input_fields=[
        {"key": "reason", "label": "Reason", "type": "text", "required": True},
    ])

    response = _issue(backend, admin_headers, _draft(backend, admin_headers))

    documents = response.json["data"]["documents"]
    assert documents["generated"] == []
    assert documents["skipped"] == [{"template_id": specific, "name": "Line letter", "reason": "requires_inputs"}]
    assert rendered == []


def test_a_failed_letter_never_affects_the_issued_change_or_leaks_details(
    backend, db, admin_headers, monkeypatch, caplog,
):
    failing = _letter(backend, admin_headers, "A failing letter")
    working = _letter(backend, admin_headers, "B working letter")
    secret = "PRIVATE-RENDER-DETAIL"

    def render(template, _context, path):
        if template.id == failing:
            path.write_bytes(b"partial")
            raise RuntimeError(secret)
        path.write_bytes(b"%PDF-1.7\nsample")

    monkeypatch.setattr(service, "_render_pdf", render)
    with caplog.at_level(logging.INFO):
        response = _issue(backend, admin_headers, _draft(backend, admin_headers))

    assert response.status_code == 200, response.json
    data = response.json["data"]
    assert data["change"]["status"] == "issued"
    assert data["documents"]["failed"] == [{"template_id": failing, "name": "A failing letter", "message": GENERIC_FAILURE}]
    assert [row["template_id"] for row in data["documents"]["generated"]] == [working]
    assert secret not in json.dumps(response.json)
    assert secret not in caplog.text
    assert f"template_id={failing}" in caplog.text
    assert "RuntimeError" in caplog.text
    assert len(list(backend.root.rglob("*.pdf"))) == 1
    assert [row.policy_rewrite_document_template_id for row in _documents(backend)] == [working]
    assert models.PolicyRewriteChange.query.one().status == "issued"
    assert models.PolicyRewriteTransaction.query.filter_by(transaction_type="PCH").count() == 1


def test_a_letter_that_cannot_be_generated_explains_why(backend, db, admin_headers, rendered):
    template_id = _letter(backend, admin_headers, "Change letter")
    template = db.session.get(models.PolicyRewriteDocumentTemplate, template_id)
    template.document_category_id = _inactive_category(db).id
    db.session.commit()

    response = _issue(backend, admin_headers, _draft(backend, admin_headers))

    assert response.status_code == 200, response.json
    assert response.json["data"]["change"]["status"] == "issued"
    assert response.json["data"]["documents"]["failed"] == [{
        "template_id": template_id,
        "name": "Change letter",
        "message": "The template's document category is not available.",
    }]
    assert rendered == []


def _inactive_category(db):
    category = models.DocumentCategory(name="Retired category", category_type="client_document", is_active=False)
    db.session.add(category)
    db.session.commit()
    return category


def test_a_database_error_in_one_letter_does_not_stop_the_next(backend, db, admin_headers, rendered, monkeypatch):
    failing = _letter(backend, admin_headers, "A failing letter")
    working = _letter(backend, admin_headers, "B working letter")
    original = service._document_category

    def broken(template):
        if template.id == failing:
            db.session.execute(sa.text("SELECT * FROM a_table_that_does_not_exist"))
        return original(template)

    monkeypatch.setattr(service, "_document_category", broken)

    response = _issue(backend, admin_headers, _draft(backend, admin_headers))

    assert response.status_code == 200, response.json
    documents = response.json["data"]["documents"]
    assert documents["failed"] == [{"template_id": failing, "name": "A failing letter", "message": GENERIC_FAILURE}]
    assert [row["template_id"] for row in documents["generated"]] == [working]
    assert response.json["data"]["change"]["status"] == "issued"


def test_a_failure_choosing_templates_is_reported_without_failing_the_issue(backend, db, admin_headers, monkeypatch):
    def unavailable(**_kwargs):
        raise RuntimeError("template lookup unavailable")

    monkeypatch.setattr(service, "list_templates", unavailable)

    response = _issue(backend, admin_headers, _draft(backend, admin_headers))

    assert response.status_code == 200, response.json
    assert response.json["data"]["change"]["status"] == "issued"
    assert response.json["data"]["documents"] == {
        "generated": [],
        "skipped": [],
        "failed": [{"template_id": None, "name": None, "message": GENERIC_FAILURE}],
    }
    assert models.PolicyRewriteChange.query.one().status == "issued"


def test_letters_not_started_within_the_time_budget_are_skipped(backend, db, admin_headers, monkeypatch):
    first = _letter(backend, admin_headers, "A first")
    second = _letter(backend, admin_headers, "B second")
    clock = {"now": 1000.0}
    monkeypatch.setattr(auto_generation, "monotonic", lambda: clock["now"])

    def slow_render(_template, _context, path):
        clock["now"] += auto_generation.TIME_BUDGET_SECONDS + 1
        path.write_bytes(b"%PDF-1.7\nsample")

    monkeypatch.setattr(service, "_render_pdf", slow_render)

    response = _issue(backend, admin_headers, _draft(backend, admin_headers))

    documents = response.json["data"]["documents"]
    assert [row["template_id"] for row in documents["generated"]] == [first]
    assert documents["skipped"] == [{"template_id": second, "name": "B second", "reason": "time_limit"}]
    assert documents["failed"] == []


def test_issue_can_opt_out_of_the_change_letter(backend, db, admin_headers, rendered):
    _letter(backend, admin_headers, "Change letter")

    response = _issue(backend, admin_headers, _draft(backend, admin_headers), generate_change_letter=False)

    assert response.status_code == 200, response.json
    assert response.json["data"]["change"]["status"] == "issued"
    assert "documents" not in response.json["data"]
    assert rendered == []
    assert _documents(backend) == []


@pytest.mark.parametrize("value", [None, "maybe", 2])
def test_the_change_letter_choice_must_be_a_boolean(backend, db, admin_headers, rendered, value):
    _letter(backend, admin_headers, "Change letter")

    response = _issue(backend, admin_headers, _draft(backend, admin_headers), generate_change_letter=value)

    assert response.status_code == 422, response.json
    assert models.PolicyRewriteChange.query.one().status == "draft"
    assert rendered == []


def test_only_issuing_a_change_generates_letters(backend, db, admin_headers, rendered):
    _letter(backend, admin_headers, "Change letter")
    issued = _issue(backend, admin_headers, _draft(backend, admin_headers), generate_change_letter=False)
    endpoint = f"{backend.path}/changes/{issued.json['data']['change']['id']}/reverse"
    version = issued.json["data"]["version"]

    refused = backend.client.post(
        endpoint, headers=admin_headers, json={"version": version, "financials": None, "generate_change_letter": True},
    )
    assert refused.status_code == 422, refused.json
    reversed_change = backend.client.post(endpoint, headers=admin_headers, json={"version": version, "financials": None})

    assert reversed_change.status_code == 200, reversed_change.json
    assert "documents" not in reversed_change.json["data"]
    assert rendered == []
    assert _documents(backend) == []


def test_the_automatic_letter_renders_the_issued_change_to_a_real_pdf(backend, db, admin_headers):
    if shutil.which("soffice") is None:
        pytest.skip("LibreOffice is required for the Word integration test.")
    response = _upload(
        backend, admin_headers,
        text="Policy {{ policy.policy_number }} changed effective {{ change.effective_at }}",
        metadata={"name": "Change letter", "purpose": "change_letter"},
    )
    assert response.status_code == 201, response.json
    issued_number = backend.revision.contract_snapshot["policy_number"]

    result = _issue(backend, admin_headers, _draft(backend, admin_headers))

    assert result.status_code == 200, result.json
    (generated,) = result.json["data"]["documents"]["generated"]
    content = backend.client.get(f"/api/documents/{generated['document_id']}/download", headers=admin_headers)
    assert content.status_code == 200
    text = "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(content.data)).pages)
    assert f"Policy {issued_number} changed effective 2027-01-01" in text
