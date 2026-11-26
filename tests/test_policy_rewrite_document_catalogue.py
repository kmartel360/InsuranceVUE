import copy
import io
import shutil
import uuid
from types import SimpleNamespace

import pytest
from pypdf import PdfReader
from docx import Document as WordDocument
from sqlalchemy.exc import IntegrityError

import models
from tests.auth_support import established_session_headers
from tests.test_policy_rewrite_auto_quotes import _rewrite_auto_setup
from tests.test_policy_rewrite_documents import backend  # noqa: F401  (issued Auto policy fixture)
from tests.test_policy_rewrite_documents import _upload
from tests.test_coverage_builder_rewrite_forms import (
    _component_payload, _create_form, _placement, _publish_component, _publish_form, _publish_page,
)
from app.services.policy.rewrite_documents import service
from app.services.policy.rewrite_documents.context import build_document_context
from app.services.policy.rewrite_lines.commercial import _load as load_commercial
from tests.test_policy_rewrite_commercial import _coverage_information, _customer_information, _locations, _operations
from tests.test_policy_rewrite_template_lines import _component, template_fixture

URL = "/api/policy-rewrite/document-field-catalogue"


def test_home_binder_helpers_use_selected_frozen_location_and_recorded_water_coverages(
    backend, db, admin_headers,
):
    line = db.session.get(models.LineOfBusiness, backend.quote.line_of_business_id)
    line.coverage_type = "home"
    location = {
        "location_id": "second", "policy_type": "homeowner",
        "property": {
            "risk_address": " 123 Example Street ", "risk_city": "Milton",
            "risk_province": "ON", "risk_postal_code": "A1A 1A1",
            "replacement_cost_guaranteed": True, "base_deductible": 1000,
            "dwelling_limit": 1, "contents_limit": 300000, "liability_limit": 2000000,
        },
        "coverages": [
            {"code": "dwelling", "status": "included", "limit_amount": 750000},
            {"code": "above_ground_water", "status": "included", "limit_amount": 50000, "deductible": 0},
            {"code": "ground_water", "status": "unknown", "limit_amount": 100000},
            {"code": "overland_water", "status": "unavailable", "limit_amount": 100000},
            {"code": "sewer_backup", "status": "included", "limit_amount": 50000, "deductible": None},
        ],
        "mortgages": [{
            "name": "Example Mortgage Company", "address": "456 Example Road",
            "city": "Toronto", "province": "ON", "postal_code": "B2B 2B2",
        }],
    }
    snapshot = copy.deepcopy(backend.revision.contract_snapshot)
    snapshot["contract_data"] = {"locations": [
        {"location_id": "first", "property": {"replacement_cost_guaranteed": False}},
        location,
    ]}
    backend.revision.contract_snapshot = snapshot
    backend.quote.contract_data = {"locations": [{
        "location_id": "second", "property": {"risk_city": "Changed", "replacement_cost_guaranteed": False},
    }]}
    db.session.commit()
    fields = _fields(_get(backend.client, admin_headers, contract_type="home", selection_type="location"))
    assert "selected_location.endorsements_display" in fields
    assert "selected_location.guaranteed_replacement_cost_status" in fields
    assert "selected_location.mortgages[].display" in fields
    context = build_document_context(
        backend.quote, backend.revision, selection_type="location", selection_key="second",
    )
    selected = context["data"]["selected_location"]
    assert selected["risk_address_display"] == "123 Example Street, Milton, ON, A1A 1A1"
    assert selected["dwelling_limit"] == 750000
    assert selected["contents_limit"] == 300000
    assert selected["liability_limit"] == 2000000
    assert selected["guaranteed_replacement_cost_status"] == "Yes"
    assert selected["endorsements_display"] == (
        "Sewer Backup - Limit: $50,000.00 - Deductible: $1,000.00\n"
        "Above Ground Water Damage - Limit: $50,000.00 - Deductible: $0.00"
    )
    assert selected["mortgages"][0]["display"] == "Example Mortgage Company\n456 Example Road, Toronto, ON, B2B 2B2"
    assert backend.revision.contract_snapshot == snapshot


@pytest.mark.parametrize(("guaranteed", "expected"), [(True, "Yes"), (False, "No"), (None, "Not recorded")])
def test_home_binder_does_not_invent_guarantees_endorsement_limits_or_unselected_coverages(guaranteed, expected):
    from app.services.policy.rewrite_lines.home import _document_context
    contract = {"locations": [{
        "property": {"replacement_cost_guaranteed": guaranteed, "contents_limit": 999},
        "coverages": [
            {"code": "contents", "status": "unknown", "limit_amount": 123},
            {"code": "sewer_backup", "status": "included"},
        ],
    }]}
    original = copy.deepcopy(contract)
    location = _document_context(contract)["locations"][0]
    assert location["guaranteed_replacement_cost_status"] == expected
    assert location["contents_limit"] is None
    assert location["dwelling_limit"] is None
    assert location["endorsements_display"] == "Sewer Backup"
    assert contract == original


@pytest.mark.parametrize(("property_data", "expected"), [
    ({"all_peril_deductible": 0}, 0),
    ({"contents_deductible": 500}, 500),
    ({"base_deductible": 1000, "all_peril_deductible": 500}, 1000),
])
def test_home_binder_keeps_recorded_legacy_base_deductibles_and_optional_mortgages(property_data, expected):
    from app.services.policy.rewrite_lines.home import _document_context
    location = _document_context({"locations": [{"property": property_data}]})["locations"][0]
    assert location["base_deductible"] == expected
    assert location["water_damage_deductible"] is None
    assert location["mortgages"] == []


def test_endorsements_helper_uses_selected_snapshot_and_prints_each_included_option_on_its_own_line(
    backend, db, admin_headers, tmp_path,
):
    snapshot = copy.deepcopy(backend.revision.contract_snapshot)
    snapshot["contract_data"]["vehicles"] = [
        {"vehicle_key": "first", "coverages": []},
        {"vehicle_key": "second", "coverages": [
            {"coverage_code": "loss_of_use", "state": "included", "limit_amount": "1500.00"},
            {"coverage_code": "opcf_43", "state": "included", "notes": "36"},
            {"coverage_code": "opcf_23a", "state": "included"},
            {"coverage_code": "opcf_5a", "state": "included"},
            {"coverage_code": "opcf27", "state": "included", "limit_amount": 50000},
        ]},
    ]
    backend.revision.contract_snapshot = snapshot
    backend.quote.contract_data = {"vehicles": [{"vehicle_key": "second", "coverages": []}]}
    db.session.commit()
    fields = _fields(_get(backend.client, admin_headers, contract_type="auto", selection_type="vehicle"))
    assert "selected_vehicle.endorsements_display" in fields
    context = build_document_context(
        backend.quote, backend.revision, selection_type="vehicle", selection_key="second",
    )
    expected = (
        "OPCF 5A - Permission to Rent or Lease\n"
        "OPCF 23A - Lienholder Protection\n"
        "Waiver of Depreciation - 36 months\n"
        "OPCF 20 - $1,500.00"
    )
    assert context["data"]["selected_vehicle"]["endorsements_display"] == expected
    assert backend.revision.contract_snapshot == snapshot
    if shutil.which("pdftk"):
        from reportlab.pdfgen import canvas
        from app.utils.documents.template_service import TemplateService
        source, output = tmp_path / "binder.pdf", tmp_path / "filled.pdf"
        pdf = canvas.Canvas(str(source))
        pdf.acroForm.textfield(
            name="endorsements", x=50, y=500, width=450, height=150,
            fieldFlags="multiline", maxlen=2000,
        )
        pdf.showPage()
        pdf.save()
        TemplateService.fill_pdf_form(str(source), {"endorsements": expected}, str(output), flatten=False)
        assert PdfReader(output).get_fields()["endorsements"]["/V"] == expected


@pytest.mark.parametrize(("coverages", "expected"), [
    ([], ""),
    ([{"coverage_code": "opcf_5a", "state": "excluded"},
      {"coverage_code": "opcf_23a", "state": "unknown"}], ""),
    ([{"coverage_code": "opcf_43", "state": "included"},
      {"coverage_code": "loss_of_use", "state": "included", "limit_amount": None}],
     "Waiver of Depreciation\nOPCF 20"),
    ([{"coverage_code": "loss_of_use", "state": "included", "limit_amount": 0}], "OPCF 20 - $0.00"),
])
def test_endorsements_helper_omits_unselected_options_and_does_not_invent_limits(coverages, expected):
    from app.services.policy.rewrite_lines.auto import _document_context
    contract = {"vehicles": [{"coverages": coverages}]}
    original = copy.deepcopy(contract)
    assert _document_context(contract)["vehicles"][0]["endorsements_display"] == expected
    assert contract == original


@pytest.mark.parametrize("file_type", ["docx", "pdf_form"])
def test_vehicle_mapping_uses_the_selected_frozen_asset_not_an_index(
    backend, db, admin_headers, monkeypatch, file_type,
):
    snapshot = copy.deepcopy(backend.revision.contract_snapshot)
    snapshot["contract_data"]["vehicles"] = [
        {"vehicle_key": f"vehicle-{number}", "year": 2020 + number, "make": "Toyota",
         "model": "Corolla", "vin": f"VIN-{number}",
         "coverages": [{"coverage_code": "tpl", "state": "included", "limit_amount": number * 1000000}]}
        for number in range(1, 9)
    ]
    backend.revision.contract_snapshot = snapshot
    backend.quote.contract_data = {"vehicles": [{"vehicle_key": "current", "vin": "Not the frozen VIN"}]}
    db.session.commit()
    fields = _fields(_get(backend.client, admin_headers, contract_type="auto", selection_type="vehicle"))
    assert "selected_vehicle.liability_limit" in fields
    assert not any(path.startswith("contract.vehicles") for path in fields)
    mappings = {"vin": "selected_vehicle.vin", "limit": "selected_vehicle.liability_limit"}
    file = None
    if file_type == "pdf_form":
        if shutil.which("pdftk") is None:
            pytest.skip("pdftk is required for the fillable PDF integration test.")
        from reportlab.pdfgen import canvas
        stream = io.BytesIO()
        pdf = canvas.Canvas(stream)
        for field in mappings:
            pdf.acroForm.textfield(name=field, x=50, y=700, width=400)
            pdf.showPage()
        pdf.save()
        stream.seek(0)
        file = (stream, "two-page-binder.pdf")
    uploaded = _upload(backend, admin_headers, file=file, text="{{ vin }} {{ limit }}", metadata={
        "selection_type": "vehicle", "field_mappings": mappings,
    })
    assert uploaded.status_code == 201, uploaded.json
    template = uploaded.json["data"]
    assert template["selection_type"] == "vehicle"
    assets = backend.client.get(
        backend.path + "/document-fields", query_string={"revision_id": backend.revision.id},
        headers=admin_headers,
    )
    assert assets.status_code == 200
    assert assets.json["data"]["assets"]["vehicles"][7]["key"] == "vehicle-8"
    rendered = []
    original_render = service._render_pdf
    def render(template, context, path):
        rendered.append(service._pdf_context(template, context))
        if file_type == "pdf_form":
            original_render(template, context, path)
        else:
            path.write_bytes(b"%PDF-1.7\nsample")
    monkeypatch.setattr(service, "_render_pdf", render)
    endpoint = f"{backend.path}/revisions/{backend.revision.id}/documents"
    for selection in ({}, {"selection_key": "current"}, {"selection_key": "vehicle-99"}):
        response = backend.client.post(
            endpoint, json={"template_id": template["id"], **selection}, headers=admin_headers,
        )
        assert response.status_code == 422, response.json
    for key in ("vehicle-8", "vehicle-2"):
        response = backend.client.post(
            endpoint, json={"template_id": template["id"], "selection_key": key}, headers=admin_headers,
        )
        assert response.status_code == 201, response.json
        if file_type == "pdf_form":
            downloaded = backend.client.get(response.json["data"]["download_url"], headers=admin_headers)
            reader = PdfReader(io.BytesIO(downloaded.data))
            assert len(reader.pages) == 2
            assert f"VIN-{key.rsplit('-', 1)[1]}" in reader.pages[0].extract_text()
    assert rendered == [{"vin": "VIN-8", "limit": 8000000}, {"vin": "VIN-2", "limit": 2000000}]
    assert db.session.get(models.PolicyRewriteDocumentTemplate, template["id"]).field_mappings == mappings
    assert backend.revision.contract_snapshot == snapshot


@pytest.mark.parametrize("contract_type", ["home", "commercial"])
def test_location_mappings_select_the_frozen_location_and_its_coverages(
    backend, db, admin_headers, monkeypatch, contract_type,
):
    line = db.session.get(models.LineOfBusiness, backend.quote.line_of_business_id)
    if contract_type == "home":
        line.coverage_type = "home"
        contract = {"locations": [
            {"location_id": "first", "property": {"risk_city": "Ottawa", "dwelling_limit": 100000}},
            {"location_id": "second", "property": {"risk_city": "Kingston", "dwelling_limit": 800000}},
        ]}
        mapping, expected = "selected_location.property.dwelling_limit", 800000
    else:
        line.business_segment, line.coverage_type = "commercial", None
        contract = load_commercial({"commercial_schema_version": 1, "locations": _locations()})
        second = copy.deepcopy(contract["locations"][0])
        second["location_id"] = "second"
        second["address"]["city"] = "Kingston"
        contract["locations"].append(second)
        mapping, expected = "selected_location.address.city", "Kingston"
    snapshot = copy.deepcopy(backend.revision.contract_snapshot)
    snapshot["contract_data"] = contract
    backend.revision.contract_snapshot = snapshot
    db.session.commit()
    catalogue = _fields(_get(backend.client, admin_headers, contract_type=contract_type, selection_type="location"))
    assert mapping in catalogue
    upload = _upload(backend, admin_headers, text="{{ value }}", metadata={
        "contract_type": contract_type, "selection_type": "location", "field_mappings": {"value": mapping},
    })
    assert upload.status_code == 201, upload.json
    captured = []
    def render(template, context, path):
        captured.append(service._pdf_context(template, context))
        assert "location_id" not in context["data"]["selected_location"]
        path.write_bytes(b"%PDF-1.7\nsample")
    monkeypatch.setattr(service, "_render_pdf", render)
    response = backend.client.post(
        f"{backend.path}/revisions/{backend.revision.id}/documents",
        json={"template_id": upload.json["data"]["id"], "selection_key": "second"}, headers=admin_headers,
    )
    assert response.status_code == 201, response.json
    assert captured == [{"value": expected}]


@pytest.mark.parametrize("purpose", ["insurer_form", "change_letter", "cancellation_letter"])
def test_saved_unissued_quote_can_generate_without_changing_lifecycle(
    backend, db, admin_headers, monkeypatch, purpose,
):
    backend.quote.status = "quote"
    backend.quote.contract_data = {"vehicles": [{"vehicle_key": "saved", "vin": "SAVED-QUOTE-VIN"}]}
    backend.quote.issued_at = None
    db.session.commit()
    before = (backend.quote.version, models.PolicyRewriteRevision.query.count(), models.PolicyRewriteTransaction.query.count())
    uploaded = _upload(backend, admin_headers, text="{{ value }}", metadata={
        "purpose": purpose, "selection_type": "vehicle", "field_mappings": {"value": "selected_vehicle.vin"},
    })
    assert uploaded.status_code == 201, uploaded.json
    def render(template, context, path):
        assert service._pdf_context(template, context) == {"value": "SAVED-QUOTE-VIN"}
        path.write_bytes(b"%PDF-1.7\nsample")
    monkeypatch.setattr(service, "_render_pdf", render)
    fields = backend.client.get(
        backend.path + "/document-fields", query_string={"saved_quote": "true"}, headers=admin_headers,
    )
    assert fields.status_code == 200, fields.json
    assert fields.json["data"]["assets"]["vehicles"][0]["key"] == "saved"
    response = backend.client.post(backend.path + "/documents", json={
        "template_id": uploaded.json["data"]["id"], "selection_key": "saved",
    }, headers=admin_headers)
    assert response.status_code == 201, response.json
    document = db.session.get(models.Document, response.json["data"]["document"]["id"])
    assert document.policy_rewrite_revision_id is None
    assert document.policy_rewrite_quote_id == backend.quote.id
    assert backend.client.get(response.json["data"]["download_url"], headers=admin_headers).status_code == 200
    assert backend.quote.status == "quote" and backend.quote.issued_at is None
    assert before == (backend.quote.version, models.PolicyRewriteRevision.query.count(), models.PolicyRewriteTransaction.query.count())


def test_saved_quote_does_not_invent_unavailable_event_fields(backend, admin_headers):
    uploaded = _upload(backend, admin_headers, text="{{ change.notes }}", metadata={"purpose": "change_letter"})
    assert uploaded.status_code == 201
    response = backend.client.post(backend.path + "/documents", json={
        "template_id": uploaded.json["data"]["id"],
    }, headers=admin_headers)
    assert response.status_code == 422
    assert "corresponding saved change or cancellation source" in response.json["message"]


def test_form_location_selection_uses_the_published_projection(backend, db, form_source):
    snapshot = copy.deepcopy(backend.revision.contract_snapshot)
    snapshot["contract_data"] = form_source.contract
    backend.revision.contract_snapshot = snapshot
    db.session.commit()
    context = build_document_context(
        backend.quote, backend.revision, selection_type="location",
        selection_key=form_source.contract["locations"][0]["location_id"],
    )
    assert context["data"]["selected_location"] == context["data"]["contract"]["locations"][0]
    assert "location_id" not in context["data"]["selected_location"]
    assert any(field["path"].startswith("selected_location.answers.") for field in context["fields"])


def _get(client, headers, **query):
    return client.get(URL, query_string=query, headers=headers)


def _fields(response):
    assert response.status_code == 200, response.json
    return {row["path"]: row for row in response.json["data"]["fields"]}


def test_auto_catalogue_lists_policy_risk_vehicle_and_driver_paths(backend, admin_headers):
    response = _get(backend.client, admin_headers, contract_type="auto")
    fields = _fields(response)
    assert response.json["data"]["contract_type"] == "auto"
    assert fields["policy.policy_number"] == {
        "path": "policy.policy_number", "label": "Policy Number", "type": "string", "scope": "policy",
    }
    assert fields["policy.premium"]["type"] == "currency"
    assert fields["insureds[].first_name"]["scope"] == "policy"
    assert {"addresses.mailing.city", "addresses.risk.city", "company.name", "line.name"} <= set(fields)
    assert fields["contract.vehicles[].make"]["type"] == "string"
    assert fields["policy.named_insureds_display"]["type"] == "string"
    assert fields["contract.vehicles[].year_make_model"]["type"] == "string"
    for name in ("liability_limit", "all_perils_deductible", "collision_deductible", "comprehensive_deductible"):
        assert fields[f"contract.vehicles[].{name}"]["type"] == "currency"
    assert "contract.drivers[].member_snapshot.first_name" in fields
    assert fields["change.effective_at"]["scope"] == "change"
    assert fields["cancellation.reason"]["scope"] == "cancellation"


def test_catalogue_never_offers_internal_ids_commissions_or_banking(backend, admin_headers):
    paths = _fields(_get(backend.client, admin_headers, contract_type="auto"))
    assert not [path for path in paths if path.startswith("commission_basis")]
    assert not [
        path for path in paths
        if path.endswith(("member_id", "vehicle_key", "location_id")) or path.rsplit(".", 1)[-1].endswith("_id")
    ]
    assert not [path for path in paths if "bank" in path or "transit" in path]


def test_auto_binder_helpers_render_frozen_names_and_named_coverages_not_coverage_row_positions(
    backend, db, admin_headers, monkeypatch,
):
    snapshot = copy.deepcopy(backend.revision.contract_snapshot)
    snapshot["named_insureds"] = [
        {"first_name": " Kevin ", "last_name": "Martel"},
        {"first_name": "Stephanie", "last_name": " Martel "},
    ]
    snapshot["contract_data"]["vehicles"] = [
        {
            "year": 2024, "make": " Toyota ", "model": "Corolla",
            "coverages": [
                {"coverage_code": "comprehensive", "state": "excluded", "deductible": 500},
                {"coverage_code": "tpl", "state": "included", "limit_amount": 2000000},
                {"coverage_code": "all_perils", "state": "unknown", "deductible": 1000},
                {"coverage_code": "collision", "state": "included", "deductible": 0},
            ],
        },
        {
            "year": 2020, "make": "Ford", "model": "Transit",
            "coverages": [{"coverage_code": "all_perils", "state": "included", "deductible": 1500}],
        },
    ]
    backend.revision.contract_snapshot = snapshot
    backend.quote.named_insureds = [{"first_name": "Current", "last_name": "Person"}]
    backend.quote.contract_data = {"vehicles": [{"year": 2026, "make": "Current", "model": "Vehicle"}]}
    db.session.commit()
    context = build_document_context(backend.quote, backend.revision)
    assert context["data"]["policy"]["named_insureds_display"] == "Kevin Martel & Stephanie Martel"
    first, second = context["data"]["contract"]["vehicles"]
    assert first["year_make_model"] == "2024 Toyota Corolla"
    assert (first["liability_limit"], first["liability_status"]) == (2000000, "Included")
    assert (first["collision_deductible"], first["collision_status"]) == (0, "Included")
    assert (first["comprehensive_deductible"], first["comprehensive_status"]) == (None, "Excluded")
    assert (first["all_perils_deductible"], first["all_perils_status"]) == (None, "Unknown")
    assert (second["all_perils_deductible"], second["all_perils_status"]) == (1500, "Included")
    assert (second["liability_limit"], second["liability_status"]) == (None, "Not specified")
    assert backend.revision.contract_snapshot == snapshot
    rendered = []

    def convert(source, output):
        rendered.append("\n".join(paragraph.text for paragraph in WordDocument(str(source)).paragraphs))
        output.write_bytes(b"%PDF-1.7\nsample")
        return True

    monkeypatch.setattr(service, "convert_docx_to_pdf", convert)
    uploaded = _upload(backend, admin_headers, metadata={"field_mappings": {
        "insured_names": "policy.named_insureds_display",
        "vehicle": "contract.vehicles[0].year_make_model",
        "liability": "contract.vehicles[0].liability_limit",
        "collision": "contract.vehicles[0].collision_deductible",
        "comprehensive": "contract.vehicles[0].comprehensive_deductible",
        "all_perils": "contract.vehicles[1].all_perils_deductible",
    }}, text="{{ insured_names }} / {{ vehicle }} / {{ liability }} / {{ collision }} / {{ comprehensive }} / {{ all_perils }}")
    assert uploaded.status_code == 201, uploaded.json
    generated = backend.client.post(
        f"{backend.path}/revisions/{backend.revision.id}/documents",
        json={"template_id": uploaded.json["data"]["id"]}, headers=admin_headers,
    )
    assert generated.status_code == 201, generated.json
    assert rendered == ["Kevin Martel & Stephanie Martel / 2024 Toyota Corolla / 2000000 / 0 /  / 1500"]


@pytest.mark.parametrize(("insureds", "expected"), [
    ([], ""),
    ([{"company_name": "  Martel & Co  ", "first_name": "Contact", "last_name": "Name"},
      {"first_name": " Alex ", "last_name": None}, {"first_name": " ", "last_name": ""}],
     "Martel & Co & Alex"),
])
def test_combined_insured_helper_handles_company_partial_and_missing_names(backend, insureds, expected):
    snapshot = copy.deepcopy(backend.revision.contract_snapshot)
    snapshot["named_insureds"] = insureds
    backend.revision.contract_snapshot = snapshot
    assert build_document_context(backend.quote, backend.revision)["data"]["policy"]["named_insureds_display"] == expected


def test_home_catalogue_has_location_paths_and_no_risk_address(backend, admin_headers):
    fields = _fields(_get(backend.client, admin_headers, contract_type="home"))
    assert fields["contract.locations[].property.risk_city"]["label"] == "Risk City"
    assert fields["contract.locations[].property.year_built"]["type"] == "number"
    assert "addresses.risk.city" not in fields
    assert "contract.vehicles[].make" not in fields


def test_catalogue_without_a_scope_offers_only_the_shared_paths(backend, admin_headers):
    fields = _fields(_get(backend.client, admin_headers))
    assert "policy.policy_number" in fields and "addresses.mailing.city" in fields
    assert not [path for path in fields if path.startswith("contract.")]
    assert "addresses.risk.city" not in fields


def test_catalogue_paths_match_what_a_real_issued_revision_accepts(backend, admin_headers):
    catalogue = _get(
        backend.client, admin_headers, line_of_business_id=backend.quote.line_of_business_id,
    )
    mappable = {path for path, row in _fields(catalogue).items() if row["scope"] == "policy"}
    actual = backend.client.get(
        backend.path + "/document-fields",
        query_string={"revision_id": backend.revision.id},
        headers=admin_headers,
    )
    assert actual.status_code == 200, actual.json
    accepted = {row["path"] for row in actual.json["data"]["fields"]}
    assert mappable <= accepted, sorted(mappable - accepted)
    shared = ("policy.", "insureds", "addresses.", "company.", "line.")
    assert {path for path in accepted if path.startswith(shared)} <= mappable


def test_declared_shared_paths_stay_valid_when_a_snapshot_omits_optional_keys(
    backend, db, admin_headers,
):
    snapshot = copy.deepcopy(backend.revision.contract_snapshot)
    snapshot["resolved_addresses"]["mailing"].pop("address2", None)
    backend.revision.contract_snapshot = snapshot
    db.session.commit()
    actual = backend.client.get(
        backend.path + "/document-fields",
        query_string={"revision_id": backend.revision.id},
        headers=admin_headers,
    )
    assert "addresses.mailing.address2" in {row["path"] for row in actual.json["data"]["fields"]}


def test_template_line_catalogue_uses_the_live_template_and_every_specialty_step(
    compat_asgi_client, db, make_user, admin_headers,
):
    _account, _member, _company, line, _agreement = _rewrite_auto_setup(db, make_user)
    template_fixture(db, line)
    line_id = line.id
    response = _get(compat_asgi_client, admin_headers, line_of_business_id=line_id)
    fields = _fields(response)
    assert response.json["data"]["contract_type"] == "template"
    assert response.json["data"]["line_of_business_id"] == line_id
    assert fields["contract.values.business_info.legal_name"]["label"] == "Legal name"
    assert fields["contract.values.locations[].building_limit"]["type"] == "currency"
    assert fields["contract.values.roof_info.roof_type"]["label"] == "Roof type"
    assert fields["contract.coverage_template.name"]["type"] == "string"
    assert "contract.values.unlisted.x" not in fields
    assert "contract.values.business_info.heading" not in fields
    assert "addresses.risk.city" not in fields


def test_template_catalogue_hides_sensitive_component_fields(compat_asgi_client, db, make_user, admin_headers):
    _account, _member, _company, line, _agreement = _rewrite_auto_setup(db, make_user)
    fixture = template_fixture(db, line)
    banking = _component(db, "contact_details", "form", {"fields": [
        {"key": "bank_account_number", "type": "text", "label": "Account"},
        {"key": "contact_name", "type": "text", "label": "Contact"},
    ]})
    config = copy.deepcopy(fixture.template.section_config)
    config["steps"][0]["components"].append(banking.id)
    fixture.template.section_config = config
    db.session.commit()
    fields = _fields(_get(compat_asgi_client, admin_headers, line_of_business_id=line.id))
    assert "contract.values.contact_details.contact_name" in fields
    assert "contract.values.contact_details.bank_account_number" not in fields


def test_template_contract_type_without_a_line_has_no_coverage_fields(
    compat_asgi_client, db, make_user, admin_headers,
):
    _account, _member, _company, line, _agreement = _rewrite_auto_setup(db, make_user)
    template_fixture(db, line)
    fields = _fields(_get(compat_asgi_client, admin_headers, contract_type="template"))
    assert "contract.coverage_template.name" in fields
    assert not [path for path in fields if path.startswith("contract.values")]


@pytest.mark.parametrize(("query", "status"), [
    ({"contract_type": "fleet"}, 422),
    ({"line_of_business_id": "x"}, 422),
    ({"line_of_business_id": 0}, 422),
    ({"line_of_business_id": 999999}, 404),
])
def test_catalogue_rejects_bad_queries(backend, admin_headers, query, status):
    assert _get(backend.client, admin_headers, **query).status_code == status


def test_catalogue_rejects_a_contract_type_that_does_not_match_the_line(backend, admin_headers):
    response = _get(
        backend.client, admin_headers,
        line_of_business_id=backend.quote.line_of_business_id, contract_type="home",
    )
    assert response.status_code == 422
    assert "does not match" in response.json["message"]


def test_catalogue_rejects_a_line_the_rewrite_does_not_support(backend, db, admin_headers):
    line = models.LineOfBusiness(name="Unsupported life", coverage_type="life", business_segment="personal")
    db.session.add(line)
    db.session.commit()
    response = _get(backend.client, admin_headers, line_of_business_id=line.id)
    assert response.status_code == 422
    assert "not supported" in response.json["message"]


def test_catalogue_is_admin_only(backend, make_user):
    operator = established_session_headers(make_user(email="catalogue-operator@example.test"))
    assert _get(backend.client, operator, contract_type="auto").status_code == 403
    assert backend.client.get(URL).status_code == 401


@pytest.fixture
def form_source(backend, db, admin_headers):
    payload = _component_payload("Document source")
    group = payload["definition"]["sections"][0]["groups"][0]
    original = group["fields"][0]
    frozen_field = {
        **original, "id": str(uuid.uuid4()), "key": "insured_name", "type": "text",
        "label": "Insured name",
        "source": {"entity": "account", "attribute": "name", "picker_field_id": None, "address_type": None},
    }
    group["fields"].append(frozen_field)
    address_field = {
        **frozen_field, "id": str(uuid.uuid4()), "key": "postal_address", "type": "address",
        "label": "Postal address", "source": {**frozen_field["source"], "attribute": "address"},
    }
    group["fields"].append(address_field)
    repeat_id, repeat_field_id = str(uuid.uuid4()), str(uuid.uuid4())
    payload["definition"]["sections"][0]["groups"].append({
        "id": repeat_id, "title": "Items", "column": 1, "kind": "repeat",
        "repeat": {"key": "items", "item_label": "Item", "min_items": 0, "max_items": 10,
                   "layout": "stacked", "title_field_ids": []},
        "fields": [{**original, "id": repeat_field_id, "key": "amount"}],
    })
    row_id, column_id, input_id = (str(uuid.uuid4()) for _ in range(3))
    payload["definition"]["sections"][0]["groups"].append({
        "id": str(uuid.uuid4()), "title": "Coverage", "column": 1, "kind": "table", "fields": [],
        "table": {
            "row_header": "Coverage", "included_column": True, "included_label": "Included",
            "columns": [{"id": column_id, "key": "insured_limit", "label": "Limit", "type": "currency", "options": []}],
            "rows": [{
                "id": row_id, "key": "equipment", "label": "Equipment", "required": False,
                "na_column_ids": [], "option_overrides": [],
                "inputs": [{"id": input_id, "key": "notes", "label": "Notes", "type": "text"}],
            }],
        },
    })
    component = _publish_component(backend.client, admin_headers, "Document source", payload=payload)
    location_component = _publish_component(
        backend.client, admin_headers, "Building source", payload={**payload, "name": "Building source"},
    )
    specialty_component = _publish_component(
        backend.client, admin_headers, "Optional source", payload={**payload, "name": "Optional source"},
    )
    page = _publish_page(backend.client, admin_headers, [component], name="Details")
    location_page = _publish_page(backend.client, admin_headers, [location_component], name="Building details")
    specialty_page = _publish_page(backend.client, admin_headers, [specialty_component], name="Optional", kind="specialty")
    placement = _placement(page, "details")
    location = {**_placement(location_page, "building"), "scope": "location"}
    specialty = _placement(specialty_page, "optional")
    form = _create_form(backend.client, admin_headers, [placement, location], [specialty], name="Commercial application")
    published = _publish_form(backend.client, admin_headers, form)
    assert published.status_code == 200, published.json
    version = models.CoverageBuilderRewriteFormVersion.query.filter_by(form_id=form["id"], number=1).one()
    db.session.add(models.CoverageBuilderRewriteFormVersion(
        form_id=form["id"], number=2, name="Later application",
        description="", definition=copy.deepcopy(version.definition), published_by="admin",
    ))
    db.session.commit()
    block_id = page["definition"]["components"][0]["id"]
    location_block_id = location_page["definition"]["components"][0]["id"]
    item_id = str(uuid.uuid4())
    answers = {original["id"]: 0, frozen_field["id"]: "Mutable submitted name",
               f"{repeat_id}:items": [item_id], f"{item_id}:{repeat_field_id}": 75000,
               f"{row_id}:included": False, f"{row_id}:{column_id}": 25000, input_id: "Stored notes",
               f"{address_field['id']}:city": "Mutable city"}
    locked = {frozen_field["id"]: "Frozen insured", f"{address_field['id']}:city": "Frozen city"}
    contract = {
        "schema_version": 1, "form_id": form["id"], "form_version": 1,
        "policy_answers": {placement["id"]: {block_id: answers}},
        "policy_locked_answers": {placement["id"]: {block_id: locked}},
        "policy_specialty_pages": [],
        "locations": [{
            "location_id": str(uuid.uuid4()), "address": {"city": "Ottawa"},
            "answers": {location["id"]: {location_block_id: answers}},
            "locked_answers": {location["id"]: {location_block_id: {frozen_field["id"]: "Frozen building insured"}}},
            "specialty_pages": [],
        }],
    }
    return SimpleNamespace(id=form["id"], contract=contract, version=version)


def test_commercial_catalogue_and_generation_cover_every_coded_section_from_the_snapshot(
    backend, db, admin_headers, monkeypatch,
):
    contract = load_commercial({
        "commercial_schema_version": 1, **_coverage_information(),
        "customer_information": _customer_information(), "operations": _operations(), "locations": _locations(),
    })
    snapshot = copy.deepcopy(backend.revision.contract_snapshot)
    snapshot["contract_data"] = contract
    backend.revision.contract_snapshot = snapshot
    backend.quote.contract_data = {"commercial_schema_version": 1}
    line = db.session.get(models.LineOfBusiness, backend.quote.line_of_business_id)
    line.business_segment, line.coverage_type = "commercial", None
    db.session.commit()
    catalogue = _fields(_get(backend.client, admin_headers, contract_type="commercial", line_of_business_id=line.id))
    expected = {
        "contract.broker_declaration.new_business_to_office",
        "contract.credit_consent.home_address.city",
        "contract.customer_information.current_policies.rows[].expiring_premium",
        "contract.customer_information.loss_payees.rows[].name_address",
        "contract.customer_information.loss_payees.rows[].interest",
        "contract.operations.revenue_rows[].description",
        "contract.locations[].information.broker_visited",
        "contract.non_location_coverages.multi_peril.transit.limit",
        "contract.non_location_coverages.business_interruption.specified_limit.limit",
        "contract.non_location_coverages.equipment_breakdown.backup_power",
        "contract.liability.coverages.general_aggregate.limit",
    }
    assert expected <= catalogue.keys()
    assert catalogue["contract.non_location_coverages.equipment_breakdown.backup_power"]["type"] == "boolean"
    assert catalogue["contract.customer_information.current_policies.rows[].expiring_premium"]["type"] == "currency"
    assert not any(path.endswith(("_id", ".id", "commercial_schema_version")) for path in catalogue)
    context = build_document_context(backend.quote, backend.revision)
    assert {path for path, field in catalogue.items() if field["scope"] == "policy"} <= {
        field["path"] for field in context["fields"]
    }
    assert context["data"]["contract"]["customer_information"]["website"] == contract["customer_information"]["website"]
    assert "id" not in context["data"]["contract"]["customer_information"]["claims"]["rows"][0]
    captured = []
    def render(template, context, path):
        captured.append(service._pdf_context(template, context))
        path.write_bytes(b"%PDF-1.7\nsample")
    monkeypatch.setattr(service, "_render_pdf", render)
    upload = _upload(backend, admin_headers, metadata={
        "contract_type": "commercial",
        "field_mappings": {
            "equipment": "contract.non_location_coverages.equipment_breakdown.backup_power",
            "loss_payee_name_address_2": "contract.customer_information.loss_payees.rows[1].name_address",
            "loss_payee_interest_1": "contract.customer_information.loss_payees.rows[0].interest",
        },
    })
    assert upload.status_code == 201, upload.json
    generated = backend.client.post(
        f"{backend.path}/revisions/{backend.revision.id}/documents",
        json={"template_id": upload.json["data"]["id"]}, headers=admin_headers,
    )
    assert generated.status_code == 201, generated.json
    payees = contract["customer_information"]["loss_payees"]["rows"]
    assert captured == [{
        "equipment": contract["non_location_coverages"]["equipment_breakdown"]["backup_power"],
        "loss_payee_name_address_2": payees[1]["name_address"],
        "loss_payee_interest_1": payees[0]["interest"],
    }]


def test_shared_template_cannot_retain_a_form_pin_in_the_database(backend, db, admin_headers, form_source):
    uploaded = _upload(backend, admin_headers, metadata={
        "contract_type": "form", "form_id": form_source.id, "form_version": 1,
    })
    assert uploaded.status_code == 201, uploaded.json
    template = db.session.get(models.PolicyRewriteDocumentTemplate, uploaded.json["data"]["id"])
    with pytest.raises(IntegrityError, match="ck_rewrite_document_template_form_scope"):
        with db.session.begin_nested():
            template.contract_type = None
            db.session.flush()
    assert template.contract_type == "form"


def test_form_sources_pin_catalogue_matching_and_generation_without_reading_live_answers(
    backend, db, admin_headers, form_source, monkeypatch,
):
    snapshot = copy.deepcopy(backend.revision.contract_snapshot)
    snapshot["contract_data"] = form_source.contract
    backend.revision.contract_snapshot = snapshot
    backend.quote.contract_data = {**form_source.contract, "form_version": 2, "policy_answers": {}}
    line = db.session.get(models.LineOfBusiness, backend.quote.line_of_business_id)
    line.coverage_builder_rewrite_form_id = form_source.id
    line.business_segment, line.coverage_type = "commercial", None
    db.session.commit()
    fields = _fields(_get(
        backend.client, admin_headers, contract_type="form", form_id=form_source.id, form_version=1,
    ))
    path = "contract.policy_answers.details.item_0"
    assert fields[f"{path}.limit"]["type"] == "currency"
    assert fields[f"{path}.items[].amount"]["type"] == "currency"
    assert fields[f"{path}.equipment.included"]["type"] == "boolean"
    assert "contract.policy_answers.optional.item_0.equipment.insured_limit" in fields
    assert "contract.locations[].answers.building.item_0.insured_name" in fields
    assert {"policy.policy_number", "addresses.mailing.city"} <= fields.keys()
    assert not any("-" in field or "locked_answers" in field for field in fields)
    assert _get(
        backend.client, admin_headers, contract_type="commercial", line_of_business_id=line.id,
    ).status_code == 200
    template = _upload(backend, admin_headers, metadata={
        "contract_type": "form", "form_id": form_source.id, "form_version": 1,
        "field_mappings": {
            "insured": f"{path}.insured_name", "limit": f"{path}.limit",
            "item": f"{path}.items[0].amount",
            "building": "contract.locations[0].answers.building.item_0.insured_name",
            "included": f"{path}.equipment.included", "notes": f"{path}.equipment.notes",
            "city": f"{path}.postal_address.city",
        },
    }, text="{{ insured }} / {{ limit }} / {{ item }} / {{ building }} / {{ included }} / {{ city }}")
    assert template.status_code == 201, template.json
    wrong_version = _upload(backend, admin_headers, metadata={
        "contract_type": "form", "form_id": form_source.id, "form_version": 2,
    })
    assert wrong_version.status_code == 201, wrong_version.json
    shared = _upload(backend, admin_headers, metadata={"contract_type": None})
    assert shared.status_code == 201, shared.json
    listed = backend.client.get("/api/policy-rewrite/document-templates", query_string={
        "contract_type": "form", "form_id": form_source.id, "form_version": 1,
        "line_of_business_id": line.id,
    }, headers=admin_headers)
    assert {row["id"] for row in listed.json["data"]} == {template.json["data"]["id"], shared.json["data"]["id"]}
    captured = []
    rendered = []
    render_pdf = service._render_pdf
    def convert(source, output):
        rendered.append("\n".join(paragraph.text for paragraph in WordDocument(str(source)).paragraphs))
        output.write_bytes(b"%PDF-1.7\nsample")
        return True
    def render(template, context, path):
        captured.append(service._pdf_context(template, context))
        render_pdf(template, context, path)
    monkeypatch.setattr(service, "convert_docx_to_pdf", convert)
    monkeypatch.setattr(service, "_render_pdf", render)
    def generate(template_id):
        return backend.client.post(
            f"{backend.path}/revisions/{backend.revision.id}/documents",
            json={"template_id": template_id}, headers=admin_headers,
        )
    assert generate(wrong_version.json["data"]["id"]).status_code == 422
    generated = generate(template.json["data"]["id"])
    assert generated.status_code == 201, generated.json
    assert captured == [{
        "insured": "Frozen insured", "limit": 0, "item": 75000, "building": "Frozen building insured",
        "included": False, "notes": "Stored notes", "city": "Frozen city",
    }]
    assert rendered == ["Frozen insured / 0 / 75000 / Frozen building insured / False / Frozen city"]
    assert generate(shared.json["data"]["id"]).status_code == 201
    changed = backend.client.put(
        f"/api/policy-rewrite/document-templates/{template.json['data']['id']}",
        json={"contract_type": None, "form_id": None, "form_version": None, "field_mappings": {}},
        headers=admin_headers,
    )
    assert changed.status_code == 200, changed.json
    assert changed.json["data"]["form_id"] is None


@pytest.mark.parametrize("query", [
    {"contract_type": "form"},
    {"contract_type": "form", "form_id": 1},
    {"contract_type": "commercial", "form_id": 1, "form_version": 1},
])
def test_catalogue_requires_an_explicit_form_version_only_for_forms(backend, admin_headers, query):
    assert _get(backend.client, admin_headers, **query).status_code == 422


@pytest.mark.parametrize(("metadata", "status"), [
    ({"contract_type": "form"}, 422),
    ({"contract_type": "commercial", "form_id": 1, "form_version": 1}, 422),
    ({"contract_type": "form", "form_id": 999999, "form_version": 1}, 404),
])
def test_upload_rejects_invalid_source_pins_before_storing_a_file(backend, admin_headers, metadata, status):
    response = _upload(backend, admin_headers, metadata=metadata)
    assert response.status_code == status, response.json
    assert not list(backend.root.rglob("*.docx"))
