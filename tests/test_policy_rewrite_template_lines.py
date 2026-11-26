from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

import models
from app.services.policy import rewrite_lines
from app.services.policy.rewrite_template import structure as templates

from tests.test_policy_rewrite_auto_quotes import _quote_payload, _rewrite_auto_setup


def _component(db, code, section_type, field_schema):
    component = models.FormComponent(
        code=code, name=code.replace("_", " ").title(), section_type=section_type,
        field_schema=field_schema, is_active=True,
    )
    db.session.add(component)
    db.session.flush()
    return component


def _step(db, code, components, *, specialty=False, required=()):
    step = models.TemplateSection(code=code, name=code.replace("_", " ").title(), is_specialty=specialty)
    db.session.add(step)
    db.session.flush()
    for position, component in enumerate(components):
        db.session.add(models.TemplateSectionComponents(
            wizard_step_id=step.id, form_component_id=component.id,
            order_position=position, is_required=component.code in required,
        ))
    db.session.flush()
    return step


def template_fixture(db, line):
    business = _component(db, "business_info", "form", {"fields": [
        {"key": "heading", "type": "heading", "label": "Business"},
        {"key": "legal_name", "type": "text", "label": "Legal name", "required": True},
        {"key": "has_pool", "type": "select", "label": "Pool", "options": ["Yes", "No"]},
        {"key": "pool_depth", "type": "number", "label": "Pool depth", "required": True,
         "conditional": {"field": "has_pool", "value": "Yes"}},
    ]})
    locations = _component(db, "locations", "repeater", {"columns": [
        {"key": "address", "type": "text", "label": "Address", "required": True},
        {"key": "building_limit", "type": "currency", "label": "Building limit"},
    ]})
    unlisted = _component(db, "unlisted", "form", {"fields": [{"key": "x", "type": "text"}]})
    roof = _component(db, "roof_info", "form", {"fields": [
        {"key": "roof_type", "type": "text", "label": "Roof type", "required": True},
    ]})
    standard = _step(db, "general", [business, locations, unlisted], required=("locations",))
    specialty = _step(db, "roofing_supplement", [roof], specialty=True)
    template = models.CoverageTemplate(
        code="commercial_test", name="Commercial Test", enabled_components=[],
        section_config={"steps": [{
            "step_id": standard.id, "name": "General", "components": [business.id, locations.id],
        }]},
        is_active=True,
    )
    db.session.add(template)
    db.session.flush()
    line.coverage_type = None
    line.coverage_template_id = template.id
    line.name = "Rewrite Commercial"
    line.business_segment = "commercial"
    db.session.commit()
    return SimpleNamespace(template=template, business=business, specialty=specialty)


def template_contract(**overrides):
    values = {
        "business_info": {"legal_name": "Acme Ltd", "has_pool": "No", "stray": "dropped"},
        "locations": [{"address": "1 Main", "building_limit": 500000, "junk": 1}],
        "unlisted": {"x": "dropped"},
    }
    values.update(overrides)
    return {"values": values}


def _template_line_setup(db, make_user):
    account, member, company, line, agreement = _rewrite_auto_setup(db, make_user)
    agreement.commission_rate = Decimal("0.15")
    models.UserCommissionAgreement.query.one().user_percentage = Decimal("65")
    fixture = template_fixture(db, line)
    return account, member, company, line, agreement, fixture


def test_template_lines_dispatch_by_assigned_template_and_contract():
    line = SimpleNamespace(name="Garage", coverage_type=None, coverage_template_id=19, is_active=True)
    assert rewrite_lines.is_supported(line)
    assert rewrite_lines.adapter_for(line).key == "template"
    labelled = SimpleNamespace(name="Commercial Auto", coverage_type="auto", coverage_template_id=7, is_active=True)
    assert rewrite_lines.adapter_for(labelled).key == "template"
    unassigned = SimpleNamespace(name="Fleet", coverage_type=None, coverage_template_id=None, is_active=True)
    assert not rewrite_lines.is_supported(unassigned)
    # A stored template contract keeps its adapter even if the line's template is removed later.
    assert rewrite_lines.adapter_for(
        unassigned, contract={"template_version_id": 3, "values": {}},
    ).key == "template"
    assert rewrite_lines.contract_type(unassigned, {"template_version_id": 3}) == "template"


def test_structure_prunes_values_and_warns_on_visible_required_fields(app, db):
    business = _component(db, "biz", "form", {"fields": [
        {"key": "legal_name", "label": "Legal name", "required": True},
        {"key": "has_pool", "label": "Pool"},
        {"name": "pool_depth", "label": "Pool depth", "required": True,
         "visible_if": {"field": "has_pool", "value": "Yes"}},
        {"key": "covered", "label": "Covered", "type": "checkbox"},
        {"key": "covered_limit", "label": "Covered limit", "required_if": {"field": "covered", "operator": "truthy"}},
    ]})
    rows = _component(db, "rows", "repeater", {"columns": [{"key": "address", "label": "Address", "required": True}]})
    step = _step(db, "step_one", [business, rows], required=("rows",))
    template = models.CoverageTemplate(
        code="t", name="T", enabled_components=[], is_active=True,
        section_config={"steps": [{"step_id": step.id, "components": []}]},
    )
    db.session.add(template)
    db.session.flush()
    structure = templates.live_structure(SimpleNamespace(name="X", coverage_template_id=template.id))
    assert [component["code"] for component in templates.components(structure)] == ["biz", "rows"]

    pruned = templates.prune_values(structure, {
        "biz": {"legal_name": "", "has_pool": "Yes", "extra": 1}, "rows": [{"address": "", "x": 2}], "other": {},
    })
    assert pruned == {"biz": {"legal_name": "", "has_pool": "Yes"}, "rows": [{"address": ""}]}
    assert templates.missing_required(structure, pruned) == [
        "Step One › Biz: Legal name, Pool depth.",
        "Step One › Rows: Address.",
    ]
    assert templates.missing_required(structure, {"biz": {"legal_name": "A", "has_pool": "No", "covered": True}}) == [
        "Step One › Biz: Covered limit.",
        "Step One › Rows: add at least one row.",
    ]

    first = templates.freeze(structure)
    assert templates.freeze(structure).id == first.id
    assert models.PolicyRewriteTemplateVersion.query.count() == 1


def test_template_endpoints_expose_live_and_frozen_structures(asgi_client, db, make_user, admin_headers):
    _account, _member, _company, line, _agreement, fixture = _template_line_setup(db, make_user)
    line_id, specialty_id = line.id, fixture.specialty.id
    live = asgi_client.get(
        f"/api/policy-rewrite/lines/{line_id}/template",
        params={"specialty_step_ids": str(specialty_id)},
        headers=admin_headers,
    )
    assert live.status_code == 200, live.json()
    steps = live.json()["data"]["structure"]["steps"]
    assert [step["specialty"] for step in steps] == [False, True]
    assert [row["step_id"] for row in live.json()["data"]["specialty_catalogue"]] == [specialty_id]
    assert asgi_client.get(f"/api/policy-rewrite/lines/{line_id}/template").status_code == 401
    assert asgi_client.get("/api/policy-rewrite/template-versions/999", headers=admin_headers).status_code == 404


def test_template_quote_options_include_assigned_templates_only(compat_asgi_client, db, make_user, admin_headers):
    _account, _member, company, assigned_line, _agreement, _fixture = _template_line_setup(db, make_user)
    assigned_line.coverage_type = "home"
    unassigned_line = models.LineOfBusiness(
        name="Unassigned Commercial",
        coverage_type=None,
        business_segment="commercial",
    )
    db.session.add(unassigned_line)
    db.session.flush()
    db.session.add(models.CommissionCompanyAgreement(
        insurance_company_id=company.id,
        line_of_business_id=unassigned_line.id,
        transaction_types="NBS",
        commission_rate=Decimal("0.12"),
        effective_date=date(2020, 1, 1),
    ))
    db.session.commit()

    response = compat_asgi_client.get(
        f"/api/accounts/{_account.customer_code}/policy-rewrite/quote-options",
        query_string={"coverage_type": "template", "start_date": "2026-12-01"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.json
    assert response.json["data"]["lines_of_business"] == [
        {"id": assigned_line.id, "name": assigned_line.name},
    ]
    assert {row["line_of_business_id"] for row in response.json["data"]["agreements"]} == {
        assigned_line.id,
    }
    home_response = compat_asgi_client.get(
        f"/api/accounts/{_account.customer_code}/policy-rewrite/quote-options",
        query_string={"coverage_type": "home", "start_date": "2026-12-01"},
        headers=admin_headers,
    )
    assert home_response.status_code == 200, home_response.json
    assert home_response.json["data"]["lines_of_business"] == []


def test_template_quote_lifecycle_freezes_structure_and_renews_on_current_template(
    compat_asgi_client, db, make_user, admin_headers,
):
    account, member, company, line, agreement, fixture = _template_line_setup(db, make_user)
    line.coverage_type = "auto"
    db.session.commit()
    payload = _quote_payload(member, company, line, agreement)
    start_date = date.today() - timedelta(days=30)
    expiry_date = start_date + timedelta(days=200)
    payload["start_date"] = start_date.isoformat()
    payload["expiry_date"] = expiry_date.isoformat()
    payload["contract_data"] = template_contract(
        business_info={"legal_name": "Acme Ltd", "has_pool": "Yes"},
    )
    client = compat_asgi_client
    base = f"/api/accounts/{account.customer_code}/policy-rewrite/quotes"

    created = client.post(base, json=payload, headers=admin_headers)
    assert created.status_code == 201, created.json
    quote = created.json["data"]
    contract = quote["contract_data"]
    assert quote["contract_type"] == "template"
    assert contract["coverage_template_id"] == fixture.template.id
    assert contract["values"]["business_info"] == {"legal_name": "Acme Ltd", "has_pool": "Yes"}
    assert "unlisted" not in contract["values"]
    assert quote["contract_warnings"] == ["General › Business Info: Pool depth."]
    template_list = client.get(
        base, query_string={"coverage_type": "template"}, headers=admin_headers,
    )
    assert template_list.status_code == 200, template_list.json
    assert [row["id"] for row in template_list.json["data"]] == [quote["id"]]
    assert template_list.json["data"][0]["contract_type"] == "template"
    auto_list = client.get(
        base, query_string={"coverage_type": "auto"}, headers=admin_headers,
    )
    assert auto_list.status_code == 200, auto_list.json
    assert auto_list.json["data"] == []
    first_version = contract["template_version_id"]

    payload["version"] = quote["version"]
    payload["contract_data"] = template_contract()
    updated = client.put(f"{base}/{quote['id']}", json=payload, headers=admin_headers)
    assert updated.status_code == 200, updated.json
    quote = updated.json["data"]
    assert quote["contract_data"]["template_version_id"] == first_version
    assert quote["contract_data"]["values"]["locations"] == [{"address": "1 Main", "building_limit": 500000}]
    assert quote["contract_warnings"] == []

    reviewed = client.post(f"{base}/{quote['id']}/review", json={"version": quote["version"]}, headers=admin_headers)
    assert reviewed.status_code == 200, reviewed.json
    revision = models.PolicyRewriteRevision.query.one()
    assert revision.contract_snapshot["contract_data"]["template_version_id"] == first_version
    issued = client.post(
        f"{base}/{quote['id']}/issue",
        json={"version": quote["version"], "financials": None},
        headers=admin_headers,
    )
    assert issued.status_code == 200, issued.json
    assert issued.json["data"]["status"] == "issued"

    # The admin edits the live template after issue; the issued term keeps its questions.
    schema = dict(fixture.business.field_schema)
    schema["fields"] = schema["fields"] + [{"key": "employees", "type": "number", "label": "Employees"}]
    fixture.business.field_schema = schema
    db.session.commit()

    path = f"{base}/{quote['id']}"
    started = client.post(
        f"{path}/changes",
        json={"version": issued.json["data"]["version"], "effective_at": f"{(start_date + timedelta(days=10)).isoformat()}T12:00"},
        headers=admin_headers,
    )
    assert started.status_code == 201, started.json
    change = started.json["data"]["change"]
    change_contract = template_contract(
        business_info={"legal_name": "Acme Ltd", "has_pool": "No", "employees": 12},
        roof_info={"roof_type": "Flat"},
    )
    change_contract["specialty_step_ids"] = [fixture.specialty.id]
    changed = client.put(
        f"{path}/changes/{change['id']}",
        json={
            "version": started.json["data"]["version"],
            "effective_at": change["effective_at"],
            "named_insured_ids": [member.id],
            "contract_data": change_contract,
            "policy_information": change["contract_snapshot"]["policy_information"],
            "premium": None,
        },
        headers=admin_headers,
    )
    assert changed.status_code == 200, changed.json
    changed_data = changed.json["data"]["change"]["contract_snapshot"]["contract_data"]
    assert changed_data["specialty_step_ids"] == [fixture.specialty.id]
    assert changed_data["values"]["roof_info"] == {"roof_type": "Flat"}
    assert "employees" not in changed_data["values"]["business_info"]
    change_structure = templates.version_structure(changed_data["template_version_id"])
    business_keys = [field["key"] for field in change_structure["steps"][0]["components"][0]["field_schema"]["fields"]]
    assert "employees" not in business_keys

    reviewed_change = client.post(
        f"{path}/changes/{change['id']}/review", json={"version": changed.json["data"]["version"]}, headers=admin_headers,
    )
    assert reviewed_change.status_code == 200, reviewed_change.json
    issued_change = client.post(
        f"{path}/changes/{change['id']}/issue",
        json={"version": changed.json["data"]["version"], "financials": None},
        headers=admin_headers,
    )
    assert issued_change.status_code == 200, issued_change.json

    renewal_agreement = models.CommissionCompanyAgreement(
        insurance_company_id=company.id, line_of_business_id=line.id, transaction_types="RWL",
        commission_rate=Decimal("0.15"), effective_date=expiry_date,
    )
    db.session.add_all([
        renewal_agreement,
        models.BrokerageBranchAgreement(
            brokerage_id=account.brokerage_id, branch_id=account.branch_id,
            transaction_type="RWL", brokerage_percentage=Decimal("10"),
        ),
        models.UserCommissionAgreement(
            branch_id=account.branch_id, user_id=account.writing_user_id,
            transaction_type="RWL", user_percentage=Decimal("65"),
        ),
    ])
    db.session.commit()
    renewal = client.post(
        f"{path}/renewals",
        json={
            "version": issued_change.json["data"]["version"],
            "commission_agreement_id": renewal_agreement.id,
            "expiry_date": (expiry_date + timedelta(days=365)).isoformat(),
            "premium": "1300.00",
        },
        headers=admin_headers,
    )
    assert renewal.status_code == 201, renewal.json
    renewed = renewal.json["data"]["renewal"]["contract_data"]
    assert renewed["template_version_id"] not in (first_version, changed_data["template_version_id"])
    assert renewed["specialty_step_ids"] == [fixture.specialty.id]
    assert renewed["values"]["roof_info"] == {"roof_type": "Flat"}
    assert renewed["values"]["business_info"]["legal_name"] == "Acme Ltd"
    renewal_structure = templates.version_structure(renewed["template_version_id"])
    assert "employees" in [
        field["key"] for field in renewal_structure["steps"][0]["components"][0]["field_schema"]["fields"]
    ]
