import importlib.util
import io
import json
import re
import shutil
import uuid
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
from docx import Document as WordDocument
from pypdf import PdfReader

import models
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.services.policy.rewrite_documents import service
from app.services.policy.rewrite_documents import liability_slips
from app.utils.documents.document_service import DocumentService
from tests.auth_support import established_session_headers
from tests.test_policy_rewrite_auto_quotes import _financial_policy
from app.services.policy.rewrite_documents.mapping import pdf_values, transform_value
from app.utils.documents.pdf_forms import inspect_pdf, normalize_pdf, roundtrip_options


def _word_file(text):
    word = WordDocument()
    word.add_paragraph(text)
    stream = io.BytesIO()
    word.save(stream)
    stream.seek(0)
    return stream


def _choice_pdf():
    from reportlab.pdfgen import canvas
    stream = io.BytesIO()
    pdf = canvas.Canvas(stream)
    for index, option in enumerate(("Yes_4", "No_4")):
        pdf.acroForm.radio(name="question", value=option, x=50 + index * 80, y=700)
    pdf.acroForm.textfield(name="year", x=50, y=650)
    pdf.showPage()
    pdf.save()
    stream.seek(0)
    return stream


def test_normalized_pdf_choices_preserve_layout_and_roundtrip_all_options(tmp_path):
    source, output = tmp_path / "source.pdf", tmp_path / "normalized.pdf"
    source.write_bytes(_choice_pdf().getvalue())
    original = source.read_bytes()
    report = normalize_pdf(source, output)
    assert source.read_bytes() == original
    assert report["changes"][0]["option_renames"] == {"Yes_4": "Yes", "No_4": "No"}
    metadata = inspect_pdf(output)
    assert set(metadata["question"]["options"]) == {"Off", "Yes", "No"}
    assert metadata["question"]["radio"]
    assert pdf_values({"question": False, "year": False}, metadata) == {"question": "No", "year": "No"}
    assert pdf_values({"question": None}, metadata) == {"question": "Off"}
    with pytest.raises(PolicyRewriteQuoteError, match="stored PDF options"):
        pdf_values({"question": "maybe"}, metadata)
    with pytest.raises(PolicyRewriteQuoteError, match="choose one answer"):
        pdf_values({"question": ["Yes", "No"]}, metadata)
    assert PdfReader(source).pages[0].get_contents().get_data() == PdfReader(output).pages[0].get_contents().get_data()
    if shutil.which("pdftk"):
        assert roundtrip_options(output) == 2


@pytest.mark.parametrize(("value", "rule", "expected"), [
    ("1990-04-15", {"format": "day"}, "15"),
    ("2026-03", {"format": "month"}, "03"),
    ("2026-03", {"format": "year"}, "2026"),
    (0, {"format": "currency"}, "0.00"),
    (False, {"format": "yes_no"}, "No"),
    (["claims_made", "occurrence"], {"contains": "occurrence"}, True),
    ([], {"contains": "occurrence"}, False),
    (["no"], {"option_map": {"yes": "Yes", "no": "No"}}, "No"),
])
def test_pdf_mapping_formats_and_membership(value, rule, expected):
    assert transform_value(value, rule, "answer") == expected


def test_unchecked_checkbox_without_an_explicit_off_appearance():
    metadata = {"consent": {"type": "Button", "options": ["On"]}}
    assert pdf_values({"consent": False}, metadata) == {"consent": "Off"}
    assert pdf_values({"consent": True}, metadata) == {"consent": "On"}
    assert pdf_values({"consent": None}, metadata) == {"consent": "Off"}


def test_pdf_mapping_exact_value_condition():
    template = SimpleNamespace(
        file_type="pdf_form", input_fields=[], field_mappings={
            "amount": {"source": "contract.amount", "when": "contract.basis", "when_value": "profits"},
        },
    )
    context = {
        "fields": [{"path": "contract.amount"}, {"path": "contract.basis"}],
        "data": {"contract": {"amount": 0, "basis": "profits"}},
    }
    assert service._pdf_context(template, context) == {"amount": 0}
    context["data"]["contract"]["basis"] = "earnings"
    assert service._pdf_context(template, context) == {"amount": None}


def test_verified_signature_text_repair_preserves_other_field_types(tmp_path):
    from pypdf import PdfWriter
    from pypdf.generic import NameObject

    source, output = tmp_path / "mistyped.pdf", tmp_path / "repaired.pdf"
    writer = PdfWriter(clone_from=_choice_pdf())
    field = writer._root_object["/AcroForm"]["/Fields"][1].get_object()
    field[NameObject("/FT")] = NameObject("/Sig")
    field.pop("/V", None)
    writer.write(source)
    original = source.read_bytes()
    assert inspect_pdf(source)["year"]["type"] == "Signature"
    normalize_pdf(source, output, text_fields=["year"])
    assert source.read_bytes() == original
    assert inspect_pdf(output)["year"]["type"] == "Text"
    assert inspect_pdf(output)["question"]["type"] == "Button"
    if shutil.which("pdftk"):
        from app.utils.documents.template_service import TemplateService
        filled = tmp_path / "filled.pdf"
        TemplateService.fill_pdf_form(str(output), {"year": "75"}, str(filled), flatten=False)
        assert PdfReader(filled).get_fields()["year"]["/V"] == "75"


def test_pdf_mapping_optional_rows_and_conditions_are_not_silent_fallbacks():
    template = SimpleNamespace(
        file_type="pdf_form", input_fields=[], field_mappings={
            "answer": {"source": "contract.rows[1].amount", "blank_if_missing": True},
            "consent": {"source": "contract.name", "when": "contract.consent"},
        },
    )
    context = {
        "fields": [{"path": path} for path in ("contract.rows[].amount", "contract.name", "contract.consent")],
        "data": {"contract": {"rows": [], "name": "Entered name", "consent": False}},
    }
    assert service._pdf_context(template, context) == {"answer": None, "consent": None}
    template.field_mappings["answer"]["blank_if_missing"] = False
    with pytest.raises(PolicyRewriteQuoteError, match="missing list item"):
        service._pdf_context(template, context)
    template.field_mappings["answer"] = {"source": "contract.unknown", "blank_if_missing": True}
    with pytest.raises(PolicyRewriteQuoteError, match="invalid field mapping"):
        service._pdf_context(template, context)


def test_repeater_overflow_confirmation_is_bound_to_source_version_and_asset():
    template = SimpleNamespace(id=12, field_mappings={"answer": "contract.rows[1].name"})
    quote = SimpleNamespace(id=34, version=1)
    context = {"revision_id": None, "cancellation_id": None, "data": {"contract": {"rows": [{}, {}, {}]}}}
    with pytest.raises(service.DocumentRowOverflow) as error:
        service.check_row_overflow(template, context, quote, None, "location-one")
    assert error.value.details["rows"] == [{"source": "contract.rows", "saved_rows": 3, "pdf_slots": 2}]
    token = error.value.details["confirmation_token"]
    service.check_row_overflow(template, context, quote, token, "location-one")
    with pytest.raises(service.DocumentRowOverflow):
        service.check_row_overflow(template, context, quote, token, "location-two")
    quote.version += 1
    with pytest.raises(service.DocumentRowOverflow):
        service.check_row_overflow(template, context, quote, token, "location-one")


def test_pdf_rule_api_exposes_options_and_rejects_unknown_export_values(backend, admin_headers, tmp_path):
    source, output = tmp_path / "original.pdf", tmp_path / "ready.pdf"
    source.write_bytes(_choice_pdf().getvalue())
    normalize_pdf(source, output)
    uploaded = _upload(backend, admin_headers, file=(io.BytesIO(output.read_bytes()), "ready.pdf"), metadata={
        "field_mappings": {"year": {"source": "policy.effective_date", "format": "year"}},
    })
    assert uploaded.status_code == 201, uploaded.json
    endpoint = f"/api/policy-rewrite/document-templates/{uploaded.json['data']['id']}"
    detail = backend.client.get(endpoint, headers=admin_headers)
    assert detail.status_code == 200
    question = next(field for field in detail.json["data"]["pdf_fields"] if field["name"] == "question")
    assert set(question["options"]) == {"Yes", "No", "Off"}
    update = backend.client.put(endpoint, headers=admin_headers, json={
        "field_mappings": {"question": {"source": "policy.policy_number", "option_map": {"example": "NotAnOption"}}},
    })
    assert update.status_code == 422
    assert "output option" in update.json["message"]


def test_snapshot_document_helpers_do_not_read_changed_account_contact_details(backend):
    from app.services.policy.rewrite_auto_quote_service import contract_snapshot
    backend.account.phones = [{"type": "primary", "number": "555-0101"}]
    snapshot = contract_snapshot(backend.quote)
    revision = SimpleNamespace(
        quote_id=backend.quote.id, id=backend.revision.id,
        revision_type="issue", contract_snapshot=snapshot,
    )
    backend.account.phones = [{"type": "primary", "number": "555-0102"}]
    context = service.build_document_context(backend.quote, revision)
    assert context["data"]["policy"]["account_primary_phone"] == "555-0101"
    assert context["data"]["policy"]["account_customer_code"] == backend.account.customer_code
    del snapshot["document_details"]
    context = service.build_document_context(backend.quote, revision)
    assert context["data"]["policy"]["account_primary_phone"] is None


@pytest.mark.parametrize("source", ["new_snapshot", "old_snapshot", "old_without_details", "unassigned"])
def test_document_broker_email_uses_saved_agent_and_preserves_snapshots(
    backend, db, admin_headers, source,
):
    from app.services.policy.rewrite_auto_quote_service import contract_snapshot

    agent = db.session.get(models.User, backend.quote.commission_basis["agent"]["id"])
    agent.email = "assigned-original@example.test"
    snapshot = deepcopy(contract_snapshot(backend.quote))
    assert snapshot["document_details"]["broker_information"]["broker_email"] == agent.email
    agent.email = "assigned-current@example.test"
    if source == "old_without_details":
        del snapshot["document_details"]
    elif source != "new_snapshot":
        del snapshot["document_details"]["broker_information"]["broker_email"]
    if source == "unassigned":
        snapshot["commission_basis"]["agent"].pop("id")
    # The account's current writer is not the selected snapshot's assignment.
    backend.account.writing_user_id = None
    original = deepcopy(snapshot)
    revision = SimpleNamespace(
        id=backend.revision.id, quote_id=backend.quote.id,
        revision_type="issue", contract_snapshot=snapshot,
    )
    context = service.build_document_context(backend.quote, revision)
    expected = (
        None if source == "unassigned"
        else "assigned-original@example.test" if source == "new_snapshot"
        else "assigned-current@example.test"
    )
    template = SimpleNamespace(
        field_mappings={"email": "policy.broker_email"}, input_fields=[], blank_fields=[],
    )
    assert service._pdf_context(template, context) == {"email": expected}
    assert snapshot == original
    catalogue = backend.client.get(
        "/api/policy-rewrite/document-field-catalogue",
        headers=admin_headers, query_string={"contract_type": "commercial"},
    )
    assert catalogue.status_code == 200, catalogue.json
    assert "policy.broker_email" in {field["path"] for field in catalogue.json["data"]["fields"]}


def test_certificate_office_mappings_use_saved_assignment_and_freeze_new_snapshots(backend, db, admin_headers):
    from app.services.policy.rewrite_auto_quote_service import contract_snapshot

    brokerage = db.session.get(models.Brokerage, backend.quote.brokerage_id)
    branch = db.session.get(models.Branch, backend.quote.branch_id)
    brokerage.name = "Example Brokerage"
    brokerage.address_line1 = "Head office (not the branch)"
    branch.address1, branch.address2 = "12 Branch Street", "Suite 2"
    branch.city, branch.province, branch.postal_code = "Ottawa", "ON", "K1A 0B1"
    snapshot = contract_snapshot(backend.quote)
    legacy = deepcopy(snapshot)
    legacy["document_details"].pop("assigned_office")
    branch.address1, branch.address2 = "27 Moved Street", None
    brokerage.name = "Renamed Brokerage"
    unrelated = models.Brokerage(name="Unrelated Brokerage")
    db.session.add(unrelated)
    db.session.flush()
    unrelated_branch = models.Branch(
        name="Unrelated Branch", brokerage_id=unrelated.id, office_code="unrelated", address1="99 Wrong Street",
    )
    db.session.add(unrelated_branch)
    db.session.flush()
    backend.quote.brokerage_id, backend.quote.branch_id = unrelated.id, unrelated_branch.id

    metadata = json.loads((Path(__file__).resolve().parent / "fixtures" / "Certificate_of_Liability_template.json").read_text())
    targets = ("brokerage_name", "brokerage_address1", "brokerage_city_province", "brokerage_postal_code")
    mappings = {key: metadata["field_mappings"][key] for key in targets}
    catalogue = backend.client.get(
        "/api/policy-rewrite/document-field-catalogue",
        headers=admin_headers, query_string={"contract_type": "commercial"},
    )
    assert catalogue.status_code == 200, catalogue.json
    assert set(mappings.values()) <= {field["path"] for field in catalogue.json["data"]["fields"]}

    for saved, expected in (
        (snapshot, ("Example Brokerage", "12 Branch Street, Suite 2", "Ottawa, ON", "K1A 0B1")),
        (legacy, ("Renamed Brokerage", "27 Moved Street", "Ottawa, ON", "K1A 0B1")),
    ):
        original = deepcopy(saved)
        revision = SimpleNamespace(
            id=backend.revision.id, quote_id=backend.quote.id,
            revision_type="issue", contract_snapshot=saved,
        )
        context = service.build_document_context(backend.quote, revision)
        template = SimpleNamespace(field_mappings=mappings, input_fields=[], blank_fields=[])
        assert service._pdf_context(template, context) == dict(zip(targets, expected))
        assert saved == original


def test_pdf_generation_requires_explicit_overflow_confirmation_before_creating_document(
    backend, db, admin_headers,
):
    if not shutil.which("pdftk"):
        pytest.skip("pdftk is required for the PDF generation integration test.")
    snapshot = deepcopy(backend.revision.contract_snapshot)
    snapshot["named_insureds"] = [{"company_name": "First Company"}, {"company_name": "Second Company"}]
    backend.revision.contract_snapshot = snapshot
    db.session.commit()
    uploaded = _upload(backend, admin_headers, file=(_choice_pdf(), "rows.pdf"), metadata={
        "field_mappings": {"year": {"source": "insureds[0].company_name", "blank_if_missing": True}},
    })
    assert uploaded.status_code == 201, uploaded.json
    template_id = uploaded.json["data"]["id"]
    payload = {"template_id": template_id, "inputs": {}}
    response = backend.client.post(backend.path + "/documents", headers=admin_headers, json=payload)
    assert response.status_code == 409, response.json
    assert response.json["error"] == "DOCUMENT_ROW_OVERFLOW"
    assert models.Document.query.filter_by(policy_rewrite_document_template_id=template_id).count() == 0
    payload["overflow_confirmation"] = response.json["details"]["confirmation_token"]
    response = backend.client.post(backend.path + "/documents", headers=admin_headers, json=payload)
    assert response.status_code == 201, response.json


@pytest.fixture
def backend(app, compat_asgi_client, db, make_user, admin_headers, tmp_path, monkeypatch):
    _flask_client, path, quote, account, _agreement = _financial_policy(
        app, db, make_user, admin_headers,
    )
    revision = models.PolicyRewriteRevision.query.filter_by(
        quote_id=quote["id"], revision_type="issue",
    ).one()
    category = models.DocumentCategory(
        name="Rewrite documents", category_type="client_document", is_active=True,
    )
    db.session.add(category)
    db.session.commit()
    monkeypatch.setattr(service, "_template_directory", lambda: tmp_path / "templates")
    monkeypatch.setattr(DocumentService, "_get_upload_dir", classmethod(lambda cls: tmp_path / "documents"))
    return SimpleNamespace(
        client=compat_asgi_client, path=path, quote=db.session.get(models.PolicyRewriteQuote, quote["id"]),
        account=account, revision=revision, category=category, root=tmp_path,
    )


def _upload(backend, headers, *, text="{{ policy.policy_number }}", metadata=None, file=None):
    config = {
        "name": "Rewrite form",
        "purpose": "insurer_form",
        "contract_type": "auto",
        "document_category_id": backend.category.id,
        **(metadata or {}),
    }
    return backend.client.post(
        "/api/policy-rewrite/document-templates",
        data={"metadata": json.dumps(config), "file": file or (_word_file(text), "form.docx")},
        headers=headers,
    )


def test_auto_remarks_print_saved_corrections_and_exact_revisions_without_writes(backend, db, admin_headers):
    original = deepcopy(backend.revision.contract_snapshot)
    correction = deepcopy(original["contract_data"])
    for driver in correction.get("drivers", []):
        driver.pop("member_snapshot", None)
    correction["application_remarks"] = {
        "underwriter_name": "CURRENT_REMARKS_MARKER",
        "autoplus_other_operators": "applicable",
        "autoplus_operators": [{"name": "Example Operator", "licence_number": "0012345"}],
        "vehicle_records": [{
            "vehicle_key": correction["vehicles"][0]["vehicle_key"],
            "coverage_discussions": {"collision": "declined"},
        }],
    }
    saved = backend.client.put(backend.path + "/assets", headers=admin_headers, json={
        "version": backend.quote.version, "contract_data": correction,
    })
    assert saved.status_code == 200, saved.json
    current_version = saved.json["data"]["quote"]["version"]
    counts = [model.query.count() for model in (
        models.Document, models.PolicyRewriteTransaction, models.PolicyRewriteLifecycleTransaction,
        models.PolicyRewriteRevision, models.PolicyRewriteChange,
    )]
    endpoint = backend.path + "/auto-remarks"
    current = backend.client.get(endpoint, headers=admin_headers, query_string={
        "saved_quote": "true", "version": current_version,
    })
    assert current.status_code == 200
    assert current.mimetype == "application/pdf"
    current_text = "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(current.data)).pages)
    for marker in ("CURRENT_REMARKS_MARKER", "0012345"):
        assert marker in current_text
    marks = []
    PdfReader(io.BytesIO(current.data)).pages[1].extract_text(
        visitor_text=lambda value, _cm, tm, _font, _size: marks.append((value.strip(), tm[4], tm[5])),
    )
    assert any(value == "X" and 216 < x < 221 and 615 < y < 620 for value, x, y in marks)
    historical = backend.client.get(endpoint, headers=admin_headers, query_string={
        "revision_id": backend.revision.id,
    })
    assert historical.status_code == 200
    assert "CURRENT_REMARKS_MARKER" not in "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(historical.data)).pages)
    asset_revision = models.PolicyRewriteRevision.query.filter_by(
        quote_id=backend.quote.id, revision_type="asset_baseline",
    ).one()
    assert backend.client.get(endpoint, headers=admin_headers, query_string={
        "revision_id": asset_revision.id,
    }).status_code == 200
    assert backend.client.get(endpoint, headers=admin_headers, query_string={
        "saved_quote": "true", "version": current_version - 1,
    }).status_code == 409
    assert backend.client.get(endpoint, headers=admin_headers, query_string={
        "revision_id": asset_revision.id + 10000,
    }).status_code == 404
    assert backend.client.get(endpoint, headers=admin_headers).status_code == 422
    assert [model.query.count() for model in (
        models.Document, models.PolicyRewriteTransaction, models.PolicyRewriteLifecycleTransaction,
        models.PolicyRewriteRevision, models.PolicyRewriteChange,
    )] == counts
    db.session.refresh(backend.quote)
    assert backend.quote.version == current_version
    assert backend.revision.contract_snapshot == original


def test_auto_remarks_prints_saved_unissued_quote_without_creating_a_revision(backend, db, admin_headers):
    backend.quote.status = "quote"
    contract = deepcopy(backend.quote.contract_data)
    contract["application_remarks"] = {"underwriter_name": "SAVED_UNISSUED_REMARKS"}
    backend.quote.contract_data = contract
    db.session.commit()
    version = backend.quote.version
    revision_count = models.PolicyRewriteRevision.query.count()
    response = backend.client.get(backend.path + "/auto-remarks", headers=admin_headers, query_string={
        "saved_quote": "true", "version": version,
    })
    assert response.status_code == 200, response.json
    assert response.cache_control.no_store
    assert "SAVED_UNISSUED_REMARKS" in "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(response.data)).pages)
    assert models.PolicyRewriteRevision.query.count() == revision_count
    assert backend.quote.version == version
    assert backend.quote.status == "quote"


def test_auto_remarks_paginate_long_notes_operators_and_more_than_three_vehicles():
    from app.services.policy.rewrite_documents.auto_remarks import render_auto_remarks
    from app.services.policy.rewrite_lines import auto
    contract = auto._load({
        "vehicles": [
            {"vehicle_key": f"vehicle-{index}", "year": 2026, "make": "Example", "model": f"MODEL-{index}",
             "use_code": "business", "business_pct": 25.12 if index in (1, 4) else None}
            for index in range(1, 7)
        ],
        "application_remarks": {
            "referral_reason": "Long referral explanation. " * 180 + "REFERRAL_END_MARKER",
            "autoplus_other_operators": "applicable",
            "autoplus_operators": [
                {"name": f"OPERATOR-{index}", "licence_number": "0012345", "relationship": "Other household operator"}
                for index in range(24)
            ] + [{"name": "FINAL_OPERATOR_MARKER"}],
            "vehicle_records": [
                {"vehicle_key": "vehicle-1", "business_percentage": 25.123456789, "business_use": "applicable"},
                {"vehicle_key": "vehicle-4", "business_use_type": "FINAL_VEHICLE_DETAILS",
                 "business_percentage": 25.123456789, "business_use": "applicable"},
                {"vehicle_key": "vehicle-5", "business_use_type": "FIFTH_VEHICLE_DETAILS", "business_use": "applicable"},
                {"vehicle_key": "vehicle-6", "business_use_type": "SIXTH_VEHICLE_DETAILS", "business_use": "applicable"},
            ],
        },
    })
    data = {"policy": {"named_insureds_display": "Sample Insured"}, "company": {"name": "Sample Insurer"},
            "contract": auto._document_context(contract)}
    reader = PdfReader(render_auto_remarks(data))
    text = "\n".join(page.extract_text() for page in reader.pages)
    assert len(reader.pages) > 3
    for marker in ("REFERRAL_END_MARKER", "FINAL_OPERATOR_MARKER", "Vehicle 4", "FINAL_VEHICLE_DETAILS", "0012345", "25.12%"):
        assert marker in text
    assert "FIFTH_VEHICLE_DETAILS" in text
    assert "SIXTH_VEHICLE_DETAILS" in text
    assert text.count("Additional vehicles: see continuation") == 1
    assert "25.123456789" not in text
    assert "Percentage: %" not in text
    assert not reader.get_fields()


def test_auto_remarks_preserves_original_question_and_signature_positions():
    from app.services.policy.rewrite_documents.auto_remarks import render_auto_remarks
    from app.services.policy.rewrite_lines import auto
    contract = auto._load({
        "vehicles": [{"vehicle_key": "one", "year": 2026, "make": "Example", "model": "One"}],
    })
    reader = PdfReader(render_auto_remarks({
        "policy": {}, "company": {}, "contract": auto._document_context(contract),
    }))
    original = PdfReader(Path(__file__).resolve().parent / "fixtures" / "autoremarks.pdf")

    def positioned_text(page, remove_choices=False):
        parts = set()

        def collect(value, _cm, tm, _font, _size):
            words = value.split()
            if remove_choices:
                words = [word for word in words if word not in {
                    "Applicable", "Not", "Full", "Pay", "Monthly", "Yes", "No",
                }]
            if words:
                parts.add((" ".join(words), round(tm[4], 2), round(tm[5], 2)))

        page.extract_text(visitor_text=collect)
        return parts

    assert len(reader.pages) == 2
    for index, (original_page, filled_page) in enumerate(zip(original.pages, reader.pages)):
        assert positioned_text(original_page, index == 0) <= positioned_text(filled_page, index == 0)


def test_auto_remarks_prints_only_selected_answers_and_omits_inapplicable_details():
    from app.services.policy.rewrite_documents.auto_remarks import render_auto_remarks
    from app.services.policy.rewrite_lines import auto
    remarks = {
        key: "not_applicable" for key in (
            "home_cross_file", "company_approval", "opcf28a", "non_payment_history",
            "autoplus_other_operators", "household_other_operators", "spouse_unlicensed",
            "commercial_ridesharing",
        )
    }
    remarks.update({
        key: "HIDDEN_SAVED_DETAIL" for key in (
            "home_policy_number", "company_approval_explanation", "opcf28a_details",
            "non_payment_details", "spouse_unlicensed_reason", "commercial_ridesharing_details",
        )
    })
    remarks.update({
        "payment_method": "monthly", "ownership_reviewed": False,
        "autoplus_operators": [{"name": "HIDDEN_SAVED_DETAIL"}],
        "household_operators": [{"name": "HIDDEN_SAVED_DETAIL"}],
        "vehicle_records": [{
            "vehicle_key": "one", "pleasure_use": "not_applicable", "business_use": "not_applicable",
            "pleasure_reason": "HIDDEN_SAVED_DETAIL", "business_use_type": "HIDDEN_SAVED_DETAIL",
        }],
    })
    contract = auto._load({
        "vehicles": [{"vehicle_key": "one", "year": 2026, "make": "Example", "model": "One",
                      "use_code": "business", "business_pct": 37.25}],
        "application_remarks": remarks,
    })
    data = {"policy": {}, "company": {}, "contract": auto._document_context(contract)}
    before = deepcopy(data)
    reader = PdfReader(render_auto_remarks(data))
    text = reader.pages[0].extract_text()
    assert "Monthly" in text and "Full Pay" not in text
    assert "Not Applicable" in text
    assert "HIDDEN_SAVED_DETAIL" not in text
    assert "37.25" not in text
    assert data == before
    assert len(reader.pages) == 2


@pytest.mark.parametrize("executive", ["Override Executive", None])
def test_auto_remarks_respects_explicit_executive_answers_and_blank_questions(executive):
    from app.services.policy.rewrite_documents.auto_remarks import render_auto_remarks
    from app.services.policy.rewrite_lines import auto
    contract = auto._load({
        "vehicles": [{"vehicle_key": "one", "year": 2026, "make": "Example", "model": "One",
                      "use_code": "business", "business_pct": 37.25}],
        "application_remarks": {"account_executive": executive},
    })
    data = {"policy": {"broker_name": "Writing Agent"}, "company": {}, "contract": auto._document_context(contract)}
    text = PdfReader(render_auto_remarks(data)).pages[0].extract_text()
    assert "Writing Agent" not in text
    assert ("Override Executive" in text) == (executive is not None)
    assert "Applicable" not in text and "Monthly" not in text and "Full Pay" not in text
    assert "37.25" not in text
    data["contract"]["application_remarks"].pop("account_executive")
    assert "Writing Agent" in PdfReader(render_auto_remarks(data)).pages[0].extract_text()
    data["contract"]["application_remarks"].update({
        "opcf28a": "applicable", "opcf28a_details": "CONFIRMED_MANUAL_EXCLUSION",
    })
    text = PdfReader(render_auto_remarks(data)).pages[0].extract_text()
    assert "CONFIRMED_MANUAL_EXCLUSION" in text
    assert "Applicable" in text and "Not Applicable" not in text


@pytest.mark.parametrize("vehicle_count", [2, 5])
def test_auto_remarks_expands_native_choices_for_each_vehicle_and_batch(vehicle_count):
    from app.services.policy.rewrite_documents.auto_remarks import render_auto_remarks
    from app.services.policy.rewrite_lines import auto
    contract = auto._load({
        "vehicles": [
            {"vehicle_key": f"vehicle-{index}", "year": 2026, "make": "Example", "model": f"Model {index}"}
            for index in range(1, vehicle_count + 1)
        ],
        "application_remarks": {"vehicle_records": [
            {"vehicle_key": "vehicle-1", "coverage_discussions": {"collision": "applicable"}},
            {"vehicle_key": "vehicle-2", "coverage_discussions": {"collision": "declined"}},
        ]},
    })
    reader = PdfReader(render_auto_remarks({
        "policy": {}, "company": {}, "contract": auto._document_context(contract),
    }))
    text = "\n".join(page.extract_text() for page in reader.pages)
    for index in range(1, vehicle_count + 1):
        assert text.count(f"Vehicle {index} -") == 9
    marks = []
    reader.pages[1].extract_text(
        visitor_text=lambda value, _cm, tm, _font, _size: marks.append((value.strip(), tm[4], tm[5])),
    )
    assert any(value == "X" and 118 < x < 122 and 615 < y < 620 for value, x, y in marks)
    assert any(value == "X" and 216 < x < 221 and 602 < y < 607 for value, x, y in marks)


def test_template_api_round_trip_and_permissions(backend, db, admin_headers, make_user):
    user_headers = established_session_headers(make_user(email="document-operator@example.test"))
    assert _upload(backend, user_headers).status_code == 403
    response = _upload(backend, admin_headers)
    assert response.status_code == 201, response.json
    template = response.json["data"]
    endpoint = f"/api/policy-rewrite/document-templates/{template['id']}"
    listed = backend.client.get("/api/policy-rewrite/document-templates", headers=admin_headers)
    assert listed.status_code == 200
    assert listed.json["data"][0]["id"] == template["id"]
    detail = backend.client.get(endpoint, headers=admin_headers)
    assert detail.status_code == 200, detail.json
    assert detail.json["data"]["template_fields"] == ["policy"]
    assert backend.client.get(endpoint + "/file", headers=admin_headers).data.startswith(b"PK")
    assert backend.client.get(endpoint + "/file", headers=user_headers).status_code == 403
    changed = backend.client.put(endpoint, json={"is_active": False}, headers=admin_headers)
    assert changed.status_code == 200, changed.json
    assert backend.client.get(endpoint, headers=user_headers).status_code == 404
    assert backend.client.get("/api/policy-rewrite/document-templates", headers=user_headers).json["data"] == []
    assert backend.client.get(
        "/api/policy-rewrite/document-templates?include_inactive=true", headers=user_headers,
    ).status_code == 403
    assert models.AuditLog.query.filter_by(entity_type="policy_rewrite_document_template").count() == 2


@pytest.mark.parametrize("metadata", [
    {"input_fields": [{"key": "x", "label": "X", "type": "text"}, {"key": "x", "label": "X", "type": "date"}]},
    {"field_mappings": {"x": "policy..premium"}},
    {"field_mappings": {"policy": "policy.premium"}},
    {"input_fields": [{"key": "holder", "label": "Holder", "type": "entity", "multiple": True, "entity_type": "additional_interest"}]},
])
def test_upload_rejects_invalid_definitions_without_files(backend, admin_headers, metadata):
    response = _upload(backend, admin_headers, metadata=metadata)
    assert response.status_code == 422, response.json
    assert not list(backend.root.rglob("*.docx"))


@pytest.mark.parametrize(("purpose", "path"), [
    ("insurer_form", "change.notes"),
    ("declarations", "change.effective_at"),
    ("insurer_form", "cancellation.reason"),
    ("change_letter", "cancellation.reason"),
    ("cancellation_letter", "change.premium"),
])
def test_upload_rejects_fields_only_another_letter_can_supply(backend, admin_headers, purpose, path):
    response = _upload(
        backend, admin_headers, metadata={"purpose": purpose, "field_mappings": {"value": path}},
    )
    assert response.status_code == 422, response.json
    assert "can only be mapped" in response.json["message"]
    assert not list(backend.root.rglob("*.docx"))


@pytest.mark.parametrize(("purpose", "path"), [
    ("change_letter", "change.notes"),
    ("cancellation_letter", "cancellation.reason"),
    ("insurer_form", "policy.policy_number"),
])
def test_upload_accepts_fields_its_own_letter_supplies(backend, admin_headers, purpose, path):
    response = _upload(
        backend, admin_headers, metadata={"purpose": purpose, "field_mappings": {"value": path}},
    )
    assert response.status_code == 201, response.json


def test_update_keeps_the_purpose_and_its_mappings_consistent(backend, admin_headers):
    created = _upload(
        backend, admin_headers,
        metadata={"purpose": "change_letter", "field_mappings": {"value": "change.notes"}},
    )
    assert created.status_code == 201, created.json
    endpoint = f"/api/policy-rewrite/document-templates/{created.json['data']['id']}"

    def update(body):
        return backend.client.put(endpoint, json=body, headers=admin_headers)

    assert update({"purpose": "insurer_form"}).status_code == 422
    assert update({"field_mappings": {"value": "cancellation.reason"}}).status_code == 422
    stored = backend.client.get(endpoint, headers=admin_headers).json["data"]
    assert (stored["purpose"], stored["field_mappings"]) == ("change_letter", {"value": "change.notes"})

    changed = update({"purpose": "cancellation_letter", "field_mappings": {"value": "cancellation.reason"}})
    assert changed.status_code == 200, changed.json
    assert changed.json["data"]["purpose"] == "cancellation_letter"


def test_generation_rejects_a_stored_template_mapped_to_another_letters_fields(backend, db, admin_headers):
    template_id = _upload(backend, admin_headers).json["data"]["id"]
    models.PolicyRewriteDocumentTemplate.query.filter_by(id=template_id).update(
        {"field_mappings": {"value": "change.notes"}},
    )
    db.session.commit()
    response = backend.client.post(
        f"{backend.path}/revisions/{backend.revision.id}/documents",
        json={"template_id": template_id, "inputs": {}},
        headers=admin_headers,
    )
    assert response.status_code == 422, response.json
    assert "can only be mapped" in response.json["message"]


_BANK_INPUT = {"key": "bank", "label": "Bank", "type": "text"}
_HOLDER_INPUT = {"key": "holder", "label": "Holder", "type": "entity", "entity_type": "additional_interest"}


@pytest.mark.parametrize(("inputs", "path"), [
    ([], "input.bank"),
    ([_BANK_INPUT], "input.other"),
    ([_BANK_INPUT], "input.bank.name"),
    ([_BANK_INPUT], "input.bank[0]"),
    ([_HOLDER_INPUT], "input.holder"),
    ([_HOLDER_INPUT], "input.holder.phone"),
])
def test_upload_rejects_mappings_to_inputs_the_template_does_not_declare(backend, admin_headers, inputs, path):
    response = _upload(
        backend, admin_headers, metadata={"input_fields": inputs, "field_mappings": {"value": path}},
    )
    assert response.status_code == 422, response.json
    assert "declared" in response.json["message"]
    assert not list(backend.root.rglob("*.docx"))


def test_upload_accepts_mappings_to_declared_inputs(backend, admin_headers):
    response = _upload(backend, admin_headers, metadata={
        "input_fields": [_BANK_INPUT, _HOLDER_INPUT],
        "field_mappings": {
            "bank_alias": "input.bank",
            "holder_name": "input.holder.name",
            "holder_postal": "input.holder.postal_code",
        },
    })
    assert response.status_code == 201, response.json


def test_update_keeps_input_mappings_and_declared_inputs_consistent(backend, admin_headers):
    created = _upload(backend, admin_headers, metadata={
        "input_fields": [_BANK_INPUT], "field_mappings": {"value": "input.bank"},
    })
    assert created.status_code == 201, created.json
    endpoint = f"/api/policy-rewrite/document-templates/{created.json['data']['id']}"

    def update(body):
        return backend.client.put(endpoint, json=body, headers=admin_headers)

    assert update({"input_fields": []}).status_code == 422
    assert update({"field_mappings": {"value": "input.other"}}).status_code == 422
    stored = backend.client.get(endpoint, headers=admin_headers).json["data"]
    assert ([field["key"] for field in stored["input_fields"]], stored["field_mappings"]) == (
        ["bank"], {"value": "input.bank"},
    )

    renamed = update({
        "input_fields": [{**_BANK_INPUT, "key": "account"}], "field_mappings": {"value": "input.account"},
    })
    assert renamed.status_code == 200, renamed.json
    assert update({"field_mappings": {}, "input_fields": []}).status_code == 200


def test_unrelated_updates_do_not_revalidate_stored_input_mappings(backend, db, admin_headers):
    template_id = _upload(backend, admin_headers).json["data"]["id"]
    models.PolicyRewriteDocumentTemplate.query.filter_by(id=template_id).update(
        {"field_mappings": {"value": "input.missing"}},
    )
    db.session.commit()
    endpoint = f"/api/policy-rewrite/document-templates/{template_id}"
    assert backend.client.put(endpoint, json={"is_active": False}, headers=admin_headers).status_code == 200


def test_a_second_branded_replacement_cannot_be_reactivated(backend, db, admin_headers):
    built_in_id = _upload(backend, admin_headers, metadata={"name": "Standard form"}).json["data"]["id"]
    models.PolicyRewriteDocumentTemplate.query.filter_by(id=built_in_id).update({"is_builtin": True})
    db.session.commit()

    def branded(name):
        response = _upload(
            backend, admin_headers, metadata={"name": name, "replaces_template_id": built_in_id},
        )
        assert response.status_code == 201, response.json
        return f"/api/policy-rewrite/document-templates/{response.json['data']['id']}"

    def set_active(endpoint, active):
        return backend.client.put(endpoint, json={"is_active": active}, headers=admin_headers)

    first = branded("Branded one")
    assert set_active(first, False).status_code == 200
    second = branded("Branded two")

    blocked = set_active(first, True)
    assert blocked.status_code == 409, blocked.json
    assert "active branded replacement" in blocked.json["message"]
    assert backend.client.get(first, headers=admin_headers).json["data"]["is_active"] is False

    assert set_active(second, False).status_code == 200
    assert set_active(first, True).status_code == 200


_SUFFIX = r"_[0-9a-f]{8}"


def _saved_template(db, response):
    assert response.status_code in (200, 201), response.json
    return db.session.get(models.PolicyRewriteDocumentTemplate, response.json["data"]["id"])


def _category(db, name):
    category = models.DocumentCategory(name=name, category_type="client_document", is_active=True)
    db.session.add(category)
    db.session.commit()
    return category


def test_uploads_keep_their_name_in_a_category_folder_and_never_overwrite(backend, db, admin_headers):
    folder = backend.root / "templates" / "rewrite_documents"
    name = "Certificate of Insurance (CGL).docx"
    first = _saved_template(db, _upload(backend, admin_headers, file=(_word_file("first"), name)))
    assert first.original_filename == "Certificate_of_Insurance_CGL.docx"
    assert re.fullmatch(rf"Certificate_of_Insurance_CGL{_SUFFIX}\.docx", first.stored_filename)
    assert service._template_path(first) == (folder / first.stored_filename).resolve()
    first_bytes = (folder / first.stored_filename).read_bytes()

    second = _saved_template(db, _upload(backend, admin_headers, file=(_word_file("second"), name)))
    assert re.fullmatch(rf"Certificate_of_Insurance_CGL{_SUFFIX}\.docx", second.stored_filename)
    assert sorted(path.name for path in folder.iterdir()) == sorted(
        [first.stored_filename, second.stored_filename],
    )
    assert (folder / first.stored_filename).read_bytes() == first_bytes
    download = backend.client.get(
        f"/api/policy-rewrite/document-templates/{first.id}/file", headers=admin_headers,
    )
    assert download.data == first_bytes
    assert "filename=Certificate_of_Insurance_CGL.docx" in download.headers["Content-Disposition"]


@pytest.mark.parametrize(("upload_name", "original", "stored"), [
    ("../../etc/evil.docx", "etc_evil.docx", rf"etc_evil{_SUFFIX}\.docx"),
    ("-.docx", "-.docx", rf"template{_SUFFIX}\.docx"),
    ("x" * 200 + ".DOCX", "x" * 200 + ".DOCX", "x" * 120 + rf"{_SUFFIX}\.docx"),
])
def test_stored_template_names_are_safe_and_bounded(backend, db, admin_headers, upload_name, original, stored):
    template = _saved_template(db, _upload(backend, admin_headers, file=(_word_file("x"), upload_name)))
    assert template.original_filename == original
    assert re.fullmatch(stored, template.stored_filename)
    assert service._template_path(template).parent == (backend.root / "templates" / "rewrite_documents").resolve()


def test_pdf_uploads_keep_their_name_in_the_category_folder(backend, db, admin_headers, monkeypatch):
    monkeypatch.setattr(service, "_validate_pdf_targets", lambda path, mappings: [])
    template = _saved_template(
        db, _upload(backend, admin_headers, file=(io.BytesIO(b"%PDF-1.7\nform"), "certificate.pdf")),
    )
    assert template.file_type == "pdf_form"
    assert template.original_filename == "certificate.pdf"
    assert re.fullmatch(rf"certificate{_SUFFIX}\.pdf", template.stored_filename)
    assert service._template_path(template).read_bytes() == b"%PDF-1.7\nform"
    assert service._template_path(template).parent == (backend.root / "templates" / "rewrite_documents").resolve()


@pytest.mark.parametrize(("name", "folder"), [
    ("Rewrite documents", "rewrite_documents"),
    ("  Auto & Home -- Certificates  ", "auto_home_certificates"),
    ("Pièces jointes", "pieces_jointes"),
    ("证书", "category_7"),
    ("㎉" * 100, "kcal" * 25),
])
def test_category_folders_are_short_ascii_names(name, folder):
    assert service._category_folder(SimpleNamespace(id=7, name=name)) == folder


def test_reserved_names_skip_names_used_on_disk_or_by_another_template(backend, db, admin_headers, monkeypatch):
    elsewhere = _saved_template(db, _upload(backend, admin_headers))
    elsewhere.stored_filename = "form_bbbbbbbb.docx"
    db.session.commit()
    folder = backend.root / "templates" / "rewrite_documents"
    (folder / "form_aaaaaaaa.docx").write_bytes(b"existing")
    suffixes = iter(["aaaaaaaa", "bbbbbbbb", "cccccccc"])
    monkeypatch.setattr(service.uuid, "uuid4", lambda: uuid.UUID(next(suffixes) + "0" * 24))

    reserved = service._reserve_template_path(backend.category, "form.docx")

    assert reserved == folder / "form_cccccccc.docx"
    assert reserved.read_bytes() == b""
    assert (folder / "form_aaaaaaaa.docx").read_bytes() == b"existing"


def test_name_reservation_gives_up_without_touching_existing_files(backend, db, monkeypatch):
    folder = backend.root / "templates" / "rewrite_documents"
    folder.mkdir(parents=True)
    (folder / "form_aaaaaaaa.docx").write_bytes(b"existing")
    monkeypatch.setattr(service.uuid, "uuid4", lambda: uuid.UUID("aaaaaaaa" + "0" * 24))

    with pytest.raises(RuntimeError):
        service._reserve_template_path(backend.category, "form.docx")

    assert [path.name for path in folder.iterdir()] == ["form_aaaaaaaa.docx"]
    assert (folder / "form_aaaaaaaa.docx").read_bytes() == b"existing"


def test_changing_the_category_moves_the_file_into_the_new_category_folder(backend, db, admin_headers):
    template = _saved_template(db, _upload(backend, admin_headers))
    endpoint = f"/api/policy-rewrite/document-templates/{template.id}"
    old_path = service._template_path(template)
    content = old_path.read_bytes()
    unchanged = backend.client.put(
        endpoint, json={"name": "Renamed", "document_category_id": backend.category.id}, headers=admin_headers,
    )
    assert unchanged.status_code == 200, unchanged.json
    assert service._template_path(template) == old_path
    certificates = _category(db, "Certificates")

    moved = backend.client.put(endpoint, json={"document_category_id": certificates.id}, headers=admin_headers)

    assert moved.status_code == 200, moved.json
    new_path = service._template_path(template)
    assert new_path.parent == (backend.root / "templates" / "certificates").resolve()
    assert re.fullmatch(rf"form{_SUFFIX}\.docx", template.stored_filename)
    assert new_path.name == template.stored_filename
    assert template.original_filename == "form.docx"
    assert new_path.read_bytes() == content
    assert not old_path.exists()
    assert backend.client.get(endpoint + "/file", headers=admin_headers).data == content


def test_a_failed_category_change_keeps_the_original_file(backend, db, admin_headers, monkeypatch):
    template = _saved_template(db, _upload(backend, admin_headers))
    old_path = service._template_path(template)
    content = old_path.read_bytes()
    certificates = _category(db, "Certificates")

    def fail(*args, **kwargs):
        raise RuntimeError("audit unavailable")

    monkeypatch.setattr(service, "create_audit_log", fail)
    response = backend.client.put(
        f"/api/policy-rewrite/document-templates/{template.id}",
        json={"document_category_id": certificates.id}, headers=admin_headers,
    )

    assert response.status_code == 500, response.json
    assert template.document_category_id == backend.category.id
    assert service._template_path(template) == old_path
    assert old_path.read_bytes() == content
    assert not list((backend.root / "templates" / "certificates").glob("*"))


def test_a_category_change_needs_the_template_file(backend, db, admin_headers):
    template = _saved_template(db, _upload(backend, admin_headers))
    service._template_path(template).unlink()
    certificates = _category(db, "Certificates")

    response = backend.client.put(
        f"/api/policy-rewrite/document-templates/{template.id}",
        json={"document_category_id": certificates.id}, headers=admin_headers,
    )

    assert response.status_code == 404, response.json
    assert response.json["message"] == "The template file is missing."
    assert template.document_category_id == backend.category.id
    assert not list((backend.root / "templates" / "certificates").glob("*"))


def test_a_category_change_never_deletes_files_outside_template_storage(backend, db, admin_headers, monkeypatch):
    monkeypatch.setattr(DocumentService, "PROJECT_ROOT", backend.root)
    template = _saved_template(db, _upload(backend, admin_headers))
    outside = backend.root / "shipped" / "form.docx"
    outside.parent.mkdir()
    shutil.copyfile(service._template_path(template), outside)
    template.file_path = "shipped/form.docx"
    db.session.commit()
    certificates = _category(db, "Certificates")

    response = backend.client.put(
        f"/api/policy-rewrite/document-templates/{template.id}",
        json={"document_category_id": certificates.id}, headers=admin_headers,
    )

    assert response.status_code == 200, response.json
    assert outside.is_file()
    db.session.expire_all()
    reloaded = db.session.get(models.PolicyRewriteDocumentTemplate, template.id)
    assert service._template_path(reloaded).parent == (backend.root / "templates" / "certificates").resolve()


def test_bad_word_upload_and_bad_queries_fail_explicitly(backend, admin_headers):
    response = _upload(backend, admin_headers, file=(io.BytesIO(b"not word"), "form.docx"))
    assert response.status_code == 422
    assert backend.client.get(
        "/api/policy-rewrite/document-templates?line_of_business_id=invalid", headers=admin_headers,
    ).status_code == 422
    assert backend.client.get(
        backend.path + "/document-fields?revision_id=invalid", headers=admin_headers,
    ).status_code == 422
    assert backend.client.get(
        backend.path + "/document-fields",
        query_string={"revision_id": backend.revision.id},
        headers=admin_headers,
    ).status_code == 200


def test_shared_templates_are_available_for_every_contract_type(backend, db, admin_headers):
    uploaded = _upload(backend, admin_headers, metadata={"contract_type": None})
    assert uploaded.status_code == 201
    for kind in ("auto", "home", "template"):
        listed = backend.client.get(
            "/api/policy-rewrite/document-templates",
            query_string={"contract_type": kind},
            headers=admin_headers,
        )
        assert [row["id"] for row in listed.json["data"]] == [uploaded.json["data"]["id"]]


def test_listing_offers_a_branded_replacement_instead_of_its_built_in(backend, db, admin_headers, make_user):
    built_in = _upload(backend, admin_headers, metadata={"name": "Standard form"})
    assert built_in.status_code == 201, built_in.json
    built_in_id = built_in.json["data"]["id"]
    models.PolicyRewriteDocumentTemplate.query.filter_by(id=built_in_id).update({"is_builtin": True})
    db.session.commit()
    branded = _upload(
        backend, admin_headers,
        metadata={"name": "Branded form", "replaces_template_id": built_in_id},
    )
    assert branded.status_code == 201, branded.json
    branded_id = branded.json["data"]["id"]
    reader = established_session_headers(make_user(email="document-reader@example.test"))

    def listed(headers, **query):
        response = backend.client.get(
            "/api/policy-rewrite/document-templates", query_string=query, headers=headers,
        )
        assert response.status_code == 200, response.json
        return sorted(row["id"] for row in response.json["data"])

    assert listed(reader) == [branded_id]
    assert listed(reader, contract_type="auto") == [branded_id]
    assert listed(admin_headers, include_inactive="true") == sorted([built_in_id, branded_id])

    retired = backend.client.put(
        f"/api/policy-rewrite/document-templates/{branded_id}",
        json={"is_active": False}, headers=admin_headers,
    )
    assert retired.status_code == 200, retired.json
    assert listed(reader) == [built_in_id]


@pytest.mark.parametrize(("kind", "value"), [
    ("text", "   "), ("text", 123), ("date", "2026-02-30"),
    ("checkbox", "true"), ("checkbox", 1), ("number", True),
    ("number", "NaN"), ("number", "1e100000000"), ("number", []),
    ("entity", True), ("entity", "1"),
])
def test_runtime_inputs_are_strict_and_errors_do_not_echo_values(kind, value):
    definition = {"key": "entry", "label": "Entry", "type": kind, "required": True}
    if kind == "entity":
        definition["entity_type"] = "additional_interest"
    with pytest.raises(PolicyRewriteQuoteError, match="Invalid or missing document inputs"):
        service._validate_inputs(SimpleNamespace(input_fields=[definition]), {"entry": value})


def test_typed_runtime_input_values_and_optional_contacts():
    template = SimpleNamespace(input_fields=[
        {"key": "date", "label": "Date", "type": "date", "required": True},
        {"key": "amount", "label": "Amount", "type": "number"},
        {"key": "checked", "label": "Checked", "type": "checkbox"},
        {"key": "holder", "label": "Holder", "type": "entity", "entity_type": "additional_interest"},
    ])
    loaded = service._validate_inputs(template, {"date": "2026-11-08", "amount": "12.34", "checked": False})
    assert loaded["date"] == "2026-11-08"
    assert str(loaded["amount"]) == "12.34"
    assert loaded["checked"] is False
    assert loaded["holder"]["name"] is None
    assert loaded["holder"]["city_province"] is None


@pytest.mark.parametrize(("city", "province", "expected"), [
    ("Ottawa", "ON", "Ottawa, ON"),
    (" Ottawa ", " ON ", "Ottawa, ON"),
    ("Ottawa", None, "Ottawa"),
    (None, "ON", "ON"),
    (" ", None, None),
])
def test_contact_city_province_helper_maps_combined_or_partial_addresses(db, city, province, expected):
    contact = models.AdditionalInterest(name="Example Holder", city=city, province=province)
    db.session.add(contact)
    db.session.flush()
    template = SimpleNamespace(
        input_fields=[_HOLDER_INPUT],
        field_mappings={"holder_city": "input.holder.city_province"},
        blank_fields=[],
    )
    service._validate_mappings(template.field_mappings, "pdf_form", "certificate", template.input_fields)
    loaded = service._validate_inputs(template, {"holder": contact.id})
    context = {"fields": [], "data": {"input": loaded}}
    assert service._pdf_context(template, context) == {"holder_city": expected}
    assert loaded["holder"]["city"] == city
    assert loaded["holder"]["province"] == province


def test_renderer_failure_never_logs_input_values(backend, db, admin_headers, monkeypatch, caplog):
    uploaded = _upload(backend, admin_headers, metadata={
        "input_fields": [{"key": "secret", "label": "Secret", "type": "text", "sensitive": True}],
    })
    template_id = uploaded.json["data"]["id"]
    secret = "PRIVATE-ONE-OFF-SECRET"

    def fail(_template, _context, output):
        output.write_bytes(b"partial")
        raise RuntimeError(secret)

    monkeypatch.setattr(service, "_render_pdf", fail)
    response = backend.client.post(
        f"{backend.path}/revisions/{backend.revision.id}/documents",
        json={"template_id": template_id, "inputs": {"secret": secret}},
        headers=admin_headers,
    )
    assert response.status_code == 500
    assert secret not in caplog.text
    assert secret not in json.dumps(response.json)
    assert not list(backend.root.rglob("*.pdf"))
    assert models.Document.query.filter_by(policy_rewrite_quote_id=backend.quote.id).count() == 0


def test_word_renders_corrected_number_and_preserves_existing_pdf_and_snapshot(backend, db, admin_headers):
    if shutil.which("soffice") is None:
        pytest.skip("LibreOffice is required for the Word integration test.")
    secret = "oneoff-bank-12345"
    upload = _upload(
        backend, admin_headers,
        text=(
            "{{ policy.policy_number }} / {{ input.bank }} / {{ premium_alias }}\n"
            "{% for insured in insureds %}{{ insured.first_name }} {{ insured.last_name }}{% endfor %}"
        ),
        metadata={
            "field_mappings": {"premium_alias": "policy.premium"},
            "input_fields": [{"key": "bank", "label": "Bank", "type": "text", "required": True, "sensitive": True}],
        },
    )
    assert upload.status_code == 201, upload.json
    frozen_number = backend.revision.contract_snapshot["policy_number"]
    endpoint = f"{backend.path}/revisions/{backend.revision.id}/documents"
    payload = {"template_id": upload.json["data"]["id"], "inputs": {"bank": secret}}
    original = backend.client.post(endpoint, json=payload, headers=admin_headers)
    assert original.status_code == 201, original.json
    original_url = original.json["data"]["download_url"]
    original_pdf = backend.client.get(original_url, headers=admin_headers).data
    assert frozen_number in "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(original_pdf)).pages)
    corrected = backend.client.patch(backend.path + "/policy-number", headers=admin_headers, json={
        "version": backend.quote.version, "policy_number": "FINAL-INSURER-NUMBER",
        "reason": "Replace binder number", "draft_renewals": [],
    })
    assert corrected.status_code == 200, corrected.json
    log_count = models.DocumentGenerationLog.query.count()
    response = backend.client.post(
        endpoint, json=payload,
        headers=admin_headers,
    )
    assert response.status_code == 201, response.json
    content = backend.client.get(response.json["data"]["download_url"], headers=admin_headers)
    assert content.status_code == 200
    text = "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(content.data)).pages)
    assert "FINAL-INSURER-NUMBER" in text
    assert secret in text
    assert frozen_number not in text
    assert backend.revision.contract_snapshot["policy_number"] == frozen_number
    assert backend.client.get(original_url, headers=admin_headers).data == original_pdf
    document = db.session.get(models.Document, response.json["data"]["document"]["id"])
    assert document.metadata_json is None
    assert models.DocumentGenerationLog.query.count() == log_count
    assert not list(backend.root.rglob("*.source.docx"))
    assert len(list(backend.root.rglob("*.pdf"))) == 2


@pytest.mark.parametrize("optional_inputs", [{}, {"note": None}])
def test_word_templates_render_missing_optional_values_as_blank(
    backend, db, admin_headers, monkeypatch, optional_inputs,
):
    rendered = []

    def capture(source, output):
        rendered.append("\n".join(paragraph.text for paragraph in WordDocument(str(source)).paragraphs))
        output.write_bytes(b"%PDF-1.7\nsample")
        return True

    monkeypatch.setattr(service, "convert_docx_to_pdf", capture)
    upload = _upload(
        backend, admin_headers,
        text="Note=[{{ input.note }}] Alias=[{{ note_alias }}] Zero=[{{ input.count }}]",
        metadata={
            "field_mappings": {"note_alias": "input.note"},
            "input_fields": [
                {"key": "note", "label": "Note", "type": "text"},
                {"key": "count", "label": "Count", "type": "number", "required": True},
            ],
        },
    )
    assert upload.status_code == 201, upload.json
    endpoint = backend.path + "/documents"
    response = backend.client.post(
        endpoint,
        json={"template_id": upload.json["data"]["id"], "inputs": {**optional_inputs, "count": 0}},
        headers=admin_headers,
    )
    assert response.status_code == 201, response.json
    assert rendered == ["Note=[] Alias=[] Zero=[0]"]
    response = backend.client.post(
        endpoint,
        json={"template_id": upload.json["data"]["id"], "inputs": {**optional_inputs, "count": None}},
        headers=admin_headers,
    )
    assert response.status_code == 422, response.json
    assert response.json["message"] == "Invalid or missing document inputs: Count."
    assert rendered == ["Note=[] Alias=[] Zero=[0]"]


def test_pdf_form_renders_separate_inline_created_contact_roles(backend, asgi_client, db, admin_headers):
    if shutil.which("pdftk") is None:
        pytest.skip("pdftk is required for the fillable PDF integration test.")
    from reportlab.pdfgen import canvas

    holders = []
    for name in ("Certificate Holder Limited", "Additional Insured Limited"):
        contact = asgi_client.post(
            "/api/additional-interests", json={"name": name, "city": "Toronto"}, headers=admin_headers,
        )
        assert contact.status_code == 201, contact.text
        holders.append(contact.json()["id"])
    stream = io.BytesIO()
    pdf = canvas.Canvas(stream)
    for offset, key in enumerate(("bank", "holder", "additional", "policy", "certificate_description_line2")):
        pdf.acroForm.textfield(name=key, x=50, y=700 - offset * 40, width=400)
    pdf.showPage()
    pdf.save()
    stream.seek(0)
    inputs = [
        {"key": "bank", "label": "Bank", "type": "text", "sensitive": True, "required": True},
        {"key": "certificate_description_line2", "label": "Certificate description line 2", "type": "text"},
        *[
            {"key": key, "label": key, "type": "entity", "entity_type": "additional_interest", "required": True}
            for key in ("holder", "additional")
        ],
    ]
    upload = _upload(backend, admin_headers, file=(stream, "form.pdf"), metadata={
        "purpose": "certificate",
        "input_fields": inputs,
        "field_mappings": {
            "bank": "input.bank", "holder": "input.holder.name",
            "additional": "input.additional.name", "policy": "policy.policy_number",
            "certificate_description_line2": "input.certificate_description_line2",
        },
    })
    assert upload.status_code == 201, upload.json
    detail = backend.client.get(
        f"/api/policy-rewrite/document-templates/{upload.json['data']['id']}", headers=admin_headers,
    )
    assert set(detail.json["data"]["template_fields"]) == {
        "bank", "holder", "additional", "policy", "certificate_description_line2",
    }
    response = backend.client.post(
        f"{backend.path}/revisions/{backend.revision.id}/documents",
        json={"template_id": upload.json["data"]["id"], "inputs": {
            "bank": "not-persisted-1234", "holder": holders[0], "additional": holders[1],
            "certificate_description_line2": None,
        }},
        headers=admin_headers,
    )
    assert response.status_code == 201, response.json
    content = backend.client.get(response.json["data"]["download_url"], headers=admin_headers)
    reader = PdfReader(io.BytesIO(content.data))
    text = "\n".join(page.extract_text() for page in reader.pages)
    assert "not-persisted-1234" in text
    assert "Certificate Holder Limited" in text
    assert "Additional Insured Limited" in text
    assert not reader.get_fields()
    assert not list(backend.root.rglob("*.fdf"))
    audit = models.AuditLog.query.filter_by(entity_type="policy_rewrite_document").one()
    assert "not-persisted-1234" not in audit.changes
    assert json.loads(audit.changes)["contact_ids"] == {"holder": holders[0], "additional": holders[1]}


def test_rewrite_document_migration_round_trip_matches_models(db):
    path = Path(__file__).resolve().parents[1] / "migrations/versions/rewrite_document_templates_001.py"
    spec = importlib.util.spec_from_file_location("rewrite_document_migration", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    source_path = path.with_name("rewrite_document_sources_001.py")
    source_spec = importlib.util.spec_from_file_location("rewrite_document_sources_migration", source_path)
    source_module = importlib.util.module_from_spec(source_spec)
    source_spec.loader.exec_module(source_module)
    selection_spec = importlib.util.spec_from_file_location(
        "rewrite_document_selection_migration", path.with_name("rewrite_document_selection_001.py"),
    )
    selection_module = importlib.util.module_from_spec(selection_spec)
    selection_spec.loader.exec_module(selection_module)
    input_spec = importlib.util.spec_from_file_location(
        "rewrite_document_inputs_migration", path.with_name("rewrite_document_inputs_001.py"),
    )
    input_module = importlib.util.module_from_spec(input_spec)
    input_spec.loader.exec_module(input_module)
    connection = db.session.connection()
    with Operations.context(MigrationContext.configure(connection)):
        input_module.downgrade()
        selection_module.downgrade()
        source_module.downgrade()
        module.downgrade()
        module.upgrade()
        source_module.upgrade()
        selection_module.upgrade()
        input_module.upgrade()
    inspector = sa.inspect(connection)
    for name in (
        "policy_rewrite_quote_id", "policy_rewrite_revision_id",
        "policy_rewrite_cancellation_id", "policy_rewrite_document_template_id",
    ):
        assert name in {column["name"] for column in inspector.get_columns("documents")}
        fk = next(fk for fk in inspector.get_foreign_keys("documents") if fk["constrained_columns"] == [name])
        assert fk["options"]["ondelete"] == "SET NULL"
    assert {column["name"] for column in inspector.get_columns("policy_rewrite_document_templates")} == {
        column.name for column in models.PolicyRewriteDocumentTemplate.__table__.columns
    }
    form_fk = next(
        fk for fk in inspector.get_foreign_keys("policy_rewrite_document_templates")
        if fk["constrained_columns"] == ["form_id", "form_version"]
    )
    assert form_fk["options"]["ondelete"] == "RESTRICT"
    assert form_fk["referred_columns"] == ["form_id", "number"]


def test_document_field_assignments_and_grouped_questions_roundtrip(backend, admin_headers):
    definitions = [{
        "key": "product", "label": "Product", "type": "choice", "section": "Policy details",
        "options": [{"label": "Personal auto", "value": "Yes_4"}, {"label": "IRCA", "value": "No_4"}],
    }]
    uploaded = _upload(backend, admin_headers, file=(_choice_pdf(), "questions.pdf"), metadata={
        "field_mappings": {"question": "input.product"}, "input_fields": definitions, "blank_fields": ["year"],
    })
    assert uploaded.status_code == 201, uploaded.json
    template = uploaded.json["data"]
    assert template["blank_fields"] == ["year"]
    assert template["input_fields"][0]["section"] == "Policy details"
    assert template["input_fields"][0]["options"] == definitions[0]["options"]
    endpoint = f"/api/policy-rewrite/document-templates/{template['id']}"
    assert backend.client.put(endpoint, headers=admin_headers, json={
        "field_mappings": {"question": "input.product", "year": "policy.policy_number"},
    }).status_code == 422
    changed = backend.client.put(endpoint, headers=admin_headers, json={
        "field_mappings": {"question": "input.product", "year": "policy.policy_number"}, "blank_fields": [],
    })
    assert changed.status_code == 200, changed.json
    invalid = backend.client.put(endpoint, headers=admin_headers, json={"blank_fields": ["not_in_pdf"]})
    assert invalid.status_code == 422, invalid.json
    invalid_choice = backend.client.put(endpoint, headers=admin_headers, json={
        "input_fields": [{**definitions[0], "options": [{"label": "Personal auto", "value": "NotInPDF"}]}],
    })
    assert invalid_choice.status_code == 422, invalid_choice.json


@pytest.mark.parametrize("definition", [
    {"type": "choice", "options": []},
    {"type": "choice", "options": [{"label": "Auto", "value": "A"}, {"label": "Other", "value": "A"}]},
    {"type": "number", "min": 31, "max": 1},
    {"type": "text", "integer": True},
])
def test_invalid_question_configuration_is_rejected(backend, admin_headers, definition):
    response = _upload(backend, admin_headers, metadata={
        "input_fields": [{"key": "answer", "label": "Answer", **definition}],
    })
    assert response.status_code == 422, response.json


def test_explicit_blank_fields_clear_pdf_values():
    template = SimpleNamespace(input_fields=[], field_mappings={}, blank_fields=["year", "question"])
    assert service._pdf_context(template, {"fields": [], "data": {}}) == {"year": None, "question": None}


@pytest.mark.parametrize("value", [0, 32, 1.5, True])
def test_document_day_constraints_reject_invalid_values_without_echoing_answers(value):
    definition = {"key": "day", "label": "Withdrawal day", "type": "number", "min": 1, "max": 31, "integer": True}
    with pytest.raises(PolicyRewriteQuoteError, match="Invalid or missing document inputs: Withdrawal day"):
        service._validate_inputs(SimpleNamespace(input_fields=[definition]), {"day": value})


def test_choice_inputs_use_pdf_values_and_banking_text_preserves_leading_zeroes():
    template = SimpleNamespace(input_fields=[
        {"key": "product", "label": "Product", "type": "choice", "options": [{"label": "Personal auto", "value": "Auto"}]},
        {"key": "transit", "label": "Transit", "type": "text"},
        {"key": "day", "label": "Day", "type": "number", "min": 1, "max": 31, "integer": True},
    ])
    loaded = service._validate_inputs(template, {"product": "Auto", "transit": "00123", "day": 31})
    assert loaded["product"] == "Auto"
    assert loaded["transit"] == "00123"
    with pytest.raises(PolicyRewriteQuoteError, match="Invalid or missing document inputs: Product"):
        service._validate_inputs(template, {"product": "Personal auto", "transit": "00123", "day": 1})


def test_generated_documents_cannot_escape_scope_or_revision_links(
    backend, db, admin_headers, make_user, monkeypatch,
):
    uploaded = _upload(backend, admin_headers)
    monkeypatch.setattr(service, "_render_pdf", lambda template, context, path: path.write_bytes(b"%PDF-1.7\nsample"))
    response = backend.client.post(
        f"{backend.path}/revisions/{backend.revision.id}/documents",
        json={"template_id": uploaded.json["data"]["id"]}, headers=admin_headers,
    )
    assert response.status_code == 201
    document_id = response.json["data"]["document"]["id"]
    outsider = established_session_headers(make_user(email="document-outsider@example.test"))
    for suffix in ("", "/view", "/download"):
        assert backend.client.get(f"/api/documents/{document_id}{suffix}", headers=outsider).status_code == 404
    assert backend.client.get(backend.path + "/documents", headers=outsider).status_code == 404
    assert backend.client.post(
        f"/api/documents/{document_id}/reassign", json={"policy_id": None}, headers=admin_headers,
    ).status_code == 409
    assert backend.client.put(
        f"/api/documents/{document_id}", json={"policy_id": 999}, headers=admin_headers,
    ).status_code == 409
    assert backend.client.delete(f"/api/documents/{document_id}", headers=outsider).status_code == 404
    assert db.session.get(models.Document, document_id).policy_rewrite_revision_id == backend.revision.id


def test_audit_failure_removes_output_and_document_row(backend, db, admin_headers, monkeypatch):
    uploaded = _upload(backend, admin_headers)
    monkeypatch.setattr(service, "_render_pdf", lambda template, context, path: path.write_bytes(b"%PDF-1.7\nsample"))

    def fail(*args, **kwargs):
        raise RuntimeError("audit unavailable")

    monkeypatch.setattr(service, "create_audit_log", fail)
    response = backend.client.post(
        f"{backend.path}/revisions/{backend.revision.id}/documents",
        json={"template_id": uploaded.json["data"]["id"]}, headers=admin_headers,
    )
    assert response.status_code == 500
    assert not list(backend.root.rglob("*.pdf"))
    assert models.Document.query.filter_by(policy_rewrite_quote_id=backend.quote.id).count() == 0


def test_review_and_foreign_revisions_are_rejected(backend, db, admin_headers):
    uploaded = _upload(backend, admin_headers)
    review = models.PolicyRewriteRevision.query.filter_by(
        quote_id=backend.quote.id, revision_type="review",
    ).one()
    for revision_id, status in ((review.id, 409), (999999, 404)):
        response = backend.client.post(
            f"{backend.path}/revisions/{revision_id}/documents",
            json={"template_id": uploaded.json["data"]["id"]}, headers=admin_headers,
        )
        assert response.status_code == status, response.json


def _add_cancellation(backend, db, **overrides):
    cancellation = models.PolicyRewriteCancellation(
        quote_id=backend.quote.id, cancellation_type="ordinary",
        effective_at=datetime(2026, 12, 15, tzinfo=timezone.utc),
        bound_at=datetime(2026, 12, 14, tzinfo=timezone.utc),
        reason="Insured request",
        contract_snapshot=backend.revision.contract_snapshot,
        affected_change_ids=[], invalidated_draft_ids=[],
        **overrides,
    )
    db.session.add(cancellation)
    db.session.commit()
    return cancellation


def test_cancellation_documents_use_the_cancellation_snapshot(backend, db, admin_headers, monkeypatch):
    upload = _upload(
        backend, admin_headers,
        metadata={"purpose": "cancellation_letter"},
        text="{{ cancellation.reason }}",
    )
    cancellation = _add_cancellation(backend, db)
    seen = {}

    def render(template, context, path):
        seen.update(context["data"])
        path.write_bytes(b"%PDF-1.7\nsample")

    monkeypatch.setattr(service, "_render_pdf", render)
    response = backend.client.post(
        f"{backend.path}/cancellations/{cancellation.id}/documents",
        json={"template_id": upload.json["data"]["id"]}, headers=admin_headers,
    )
    assert response.status_code == 201, response.json
    assert seen["cancellation"]["reason"] == "Insured request"
    assert response.json["data"]["document"]["policy_rewrite_cancellation_id"] == cancellation.id
    assert response.json["data"]["document"]["policy_rewrite_revision_id"] is None


def test_reversed_cancellations_cannot_produce_cancellation_letters(backend, db, admin_headers, monkeypatch):
    upload = _upload(
        backend, admin_headers,
        metadata={"purpose": "cancellation_letter"},
        text="{{ cancellation.reason }}",
    )
    cancellation = _add_cancellation(
        backend, db, restored_at=datetime(2026, 12, 14, 12, tzinfo=timezone.utc), restoration_type="rescind",
    )

    def render(*args):
        pytest.fail("A reversed cancellation must not be rendered.")

    monkeypatch.setattr(service, "_render_pdf", render)
    response = backend.client.post(
        f"{backend.path}/cancellations/{cancellation.id}/documents",
        json={"template_id": upload.json["data"]["id"]}, headers=admin_headers,
    )
    assert response.status_code == 409, response.json
    assert "reversed" in response.json["message"]
    assert models.Document.query.filter_by(policy_rewrite_quote_id=backend.quote.id).count() == 0
    assert not list(backend.root.rglob("*.pdf"))


def test_long_template_names_and_policy_numbers_keep_stored_filenames_valid(
    backend, db, admin_headers, monkeypatch,
):
    upload = _upload(backend, admin_headers, metadata={"name": "T" * 200})
    assert upload.status_code == 201, upload.json
    backend.quote.policy_number = "P" * 64
    db.session.commit()
    monkeypatch.setattr(service, "_render_pdf", lambda template, context, path: path.write_bytes(b"%PDF-1.7\nsample"))
    response = backend.client.post(
        f"{backend.path}/revisions/{backend.revision.id}/documents",
        json={"template_id": upload.json["data"]["id"]}, headers=admin_headers,
    )
    assert response.status_code == 201, response.json
    document = db.session.get(models.Document, response.json["data"]["document"]["id"])
    assert document.stored_filename.endswith(".pdf")
    assert len(document.stored_filename) <= 255
    assert document.filename == document.stored_filename
    assert [path.name for path in backend.root.rglob("*.pdf")] == [document.stored_filename]


@pytest.mark.parametrize("count", [1, 4, 5, 12])
@pytest.mark.skipif(shutil.which("pdftk") is None, reason="Requires production pdftk renderer")
def test_liability_slips_flatten_and_paginate_every_selected_vehicle(tmp_path, count):
    values = [{
        "insurance_company": "EXAMPLE NORTHERN GENERAL INSURANCE COMPANY OF CANADA",
        "named_insured": "EXAMPLE AUTOMOTIVE SERVICES AND COMMERCIAL OPERATIONS INC. & Alexandra Example & Morgan Example",
        "insured_address": "1234 Example Boulevard West, Suite 567",
        "insured_city_province_postal": "Mississauga, ON A1A 1A1",
        "policy_number": "AUTO-SAMPLE-1234567",
        "effective_date": "2026-11-15", "expiry_date": "2027-11-15",
        "vehicle_insured": "2026 Toyota Grand Highlander Hybrid Limited AWD",
        "vin": f"1HGCM82633A{123450 + index:06d}",
    } for index in range(count)]
    output = tmp_path / "slips.pdf"
    liability_slips._render_slips(values, output)
    pdf = PdfReader(output)
    assert len(pdf.pages) == (count + 3) // 4
    assert not pdf.get_fields()
    for index, page in enumerate(pdf.pages):
        assert tuple(page.mediabox) == (0, 0, 612, 792)
        printed = " ".join(page.extract_text().split())
        expected = values[index * 4:(index + 1) * 4]
        assert printed.count(values[0]["policy_number"]) == len(expected)
        for record in expected:
            for value in record.values():
                assert " ".join(value.split()) in printed


@pytest.fixture
def liability_backend(backend, db):
    category = models.DocumentCategory(name="LIABILITY SLIP", category_type="client_document", is_active=True)
    db.session.add(category)
    contract = deepcopy(backend.revision.contract_snapshot["contract_data"])
    vehicle = deepcopy(contract["vehicles"][0])
    contract["vehicles"] = [
        {**vehicle, "vehicle_key": f"car-{index}", "vin": f"1HGCM82633A{123450 + index:06d}"}
        for index in range(5)
    ]
    backend.quote.contract_data = contract
    saved_snapshot = deepcopy(backend.revision.contract_snapshot)
    saved_snapshot["contract_data"] = deepcopy(contract)
    saved_snapshot["contract_data"]["vehicles"][0]["vin"] = "1HGCM82633A999999"
    saved_snapshot["policy_number"] = "IMMUTABLE-POLICY"
    saved_snapshot["start_date"], saved_snapshot["expiry_date"] = "2024-01-01", "2025-01-01"
    saved_snapshot["resolved_addresses"] = {
        "mailing": {"address1": "1 Saved Street", "address2": "Unit 5", "city": "Ottawa", "province": "ON", "postal_code": "A1A 1A1"},
    }
    backend.revision.contract_snapshot = saved_snapshot
    db.session.commit()
    return backend


@pytest.mark.parametrize("saved_quote", [True, False])
def test_liability_slips_use_only_the_chosen_saved_source_and_store_one_document(
    liability_backend, db, admin_headers, monkeypatch, saved_quote,
):
    backend = liability_backend
    backend.quote.status = "quote" if saved_quote else "issued"
    db.session.commit()
    version = backend.quote.version
    seen = []

    def render(values, path):
        seen.extend(values)
        path.write_bytes(b"%PDF-1.7\nsample")

    monkeypatch.setattr(liability_slips, "_render_slips", render)
    response = backend.client.post(backend.path + "/liability-slips", headers=admin_headers, json={
        "vehicle_keys": ["car-4", "car-0"],
        **({"saved_quote": True, "version": version} if saved_quote else {"revision_id": backend.revision.id}),
    })
    assert response.status_code == 201, response.json
    assert [row["vin"] for row in seen] == [
        "1HGCM82633A123454", "1HGCM82633A123450" if saved_quote else "1HGCM82633A999999",
    ]
    if not saved_quote:
        assert seen[0]["policy_number"] == backend.quote.policy_number
        assert backend.revision.contract_snapshot["policy_number"] == "IMMUTABLE-POLICY"
        assert seen[0]["effective_date"] == "2024-01-01"
        assert seen[0]["expiry_date"] == "2025-01-01"
        assert seen[0]["insured_address"] == "1 Saved Street, Unit 5"
        assert seen[0]["insured_city_province_postal"] == "Ottawa, ON A1A 1A1"
    document = db.session.get(models.Document, response.json["data"]["document"]["id"])
    assert document.policy_id is None and document.template_id is None
    assert document.policy_rewrite_document_template_id is None
    assert document.policy_rewrite_quote_id == backend.quote.id
    assert document.policy_rewrite_revision_id == (None if saved_quote else backend.revision.id)
    assert backend.client.get(backend.path + "/documents", headers=admin_headers).json["data"][0]["id"] == document.id
    assert db.session.get(models.PolicyRewriteQuote, backend.quote.id).version == version
    assert models.PolicyRewriteRevision.query.filter_by(quote_id=backend.quote.id).count() == 2
    assert models.Document.query.filter_by(policy_rewrite_quote_id=backend.quote.id).count() == 1
    assert models.AuditLog.query.filter_by(entity_type="policy_rewrite_document").count() == 1


@pytest.mark.parametrize(("overrides", "status"), [
    ({"vehicle_keys": []}, 422),
    ({"vehicle_keys": ["car-0", "car-0"]}, 422),
    ({"vehicle_keys": ["another-source"]}, 422),
    ({"version": 999999}, 409),
    ({"saved_quote": False}, 422),
    ({"cancellation_id": 1}, 422),
    ({"effective_date": "2026-01-01"}, 422),
])
def test_liability_slips_reject_invalid_selection_source_and_stale_version(
    liability_backend, admin_headers, monkeypatch, overrides, status,
):
    backend = liability_backend
    monkeypatch.setattr(liability_slips, "_render_slips", lambda *_args: pytest.fail("Must not render invalid requests"))
    response = backend.client.post(backend.path + "/liability-slips", headers=admin_headers, json={
        "vehicle_keys": ["car-0"], "saved_quote": True, "version": backend.quote.version, **overrides,
    })
    assert response.status_code == status, response.json
    assert models.Document.query.filter_by(policy_rewrite_quote_id=backend.quote.id).count() == 0
    assert not list(backend.root.rglob("*.pdf"))


def test_liability_slips_reject_other_policy_revisions_and_review_sources(liability_backend, admin_headers):
    backend = liability_backend
    for revision_id, expected in ((backend.revision.id + 9999, 404), (
        models.PolicyRewriteRevision.query.filter_by(quote_id=backend.quote.id, revision_type="review").one().id, 409,
    )):
        response = backend.client.post(backend.path + "/liability-slips", headers=admin_headers, json={
            "vehicle_keys": ["car-0"], "revision_id": revision_id,
        })
        assert response.status_code == expected, response.json
    assert models.Document.query.filter_by(policy_rewrite_quote_id=backend.quote.id).count() == 0


def test_liability_slip_render_failure_removes_partial_output(liability_backend, admin_headers, monkeypatch):
    backend = liability_backend

    def fail(_values, path):
        path.write_bytes(b"%PDF-1.7\npartial")
        raise RuntimeError("Renderer failed")

    monkeypatch.setattr(liability_slips, "_render_slips", fail)
    response = backend.client.post(backend.path + "/liability-slips", headers=admin_headers, json={
        "vehicle_keys": ["car-0"], "saved_quote": True, "version": backend.quote.version,
    })
    assert response.status_code == 500, response.json
    assert models.Document.query.filter_by(policy_rewrite_quote_id=backend.quote.id).count() == 0
    assert not list(backend.root.rglob("*.pdf"))


@pytest.mark.parametrize("corrected", [False, True])
def test_current_liability_source_uses_latest_issued_change_and_asset_corrections(
    liability_backend, db, admin_headers, monkeypatch, corrected,
):
    backend = liability_backend
    snapshot = deepcopy(backend.revision.contract_snapshot)
    vehicle = deepcopy(snapshot["contract_data"]["vehicles"][0])
    snapshot["contract_data"]["vehicles"] = [{**vehicle, "vehicle_key": "added-by-change", "vin": "ISSUED-CHANGE-VIN"}]
    change = models.PolicyRewriteChange(
        quote_id=backend.quote.id, status="issued", contract_snapshot=snapshot,
        effective_at=datetime(2027, 1, 1, tzinfo=timezone.utc),
    )
    db.session.add(change)
    db.session.flush()
    db.session.add(models.PolicyRewriteRevision(
        quote_id=backend.quote.id, quote_version=backend.quote.version,
        change_id=change.id, revision_type="change_issue", contract_snapshot=snapshot,
    ))
    if corrected:
        corrected_snapshot = deepcopy(snapshot)
        corrected_snapshot["contract_data"]["vehicles"][0]["vin"] = "CORRECTED-VIN"
        db.session.add(models.PolicyRewriteRevision(
            quote_id=backend.quote.id, quote_version=backend.quote.version,
            change_id=change.id, revision_type="asset_edit", contract_snapshot=corrected_snapshot,
        ))
    db.session.commit()
    seen = []

    def render(values, path):
        seen.extend(values)
        path.write_bytes(b"%PDF-1.7\nsample")

    monkeypatch.setattr(liability_slips, "_render_slips", render)
    fields = backend.client.get(
        backend.path + "/document-fields", headers=admin_headers, query_string={"saved_quote": "true"},
    )
    assert fields.status_code == 200, fields.json
    assert fields.json["data"]["assets"]["vehicles"][0]["key"] == "added-by-change"
    response = backend.client.post(backend.path + "/liability-slips", headers=admin_headers, json={
        "vehicle_keys": ["added-by-change"], "saved_quote": True, "version": fields.json["data"]["quote_version"],
    })
    assert response.status_code == 201, response.json
    assert seen[0]["vin"] == ("CORRECTED-VIN" if corrected else "ISSUED-CHANGE-VIN")
