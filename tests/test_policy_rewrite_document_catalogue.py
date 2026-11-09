import copy

import pytest

import models
from tests.auth_support import established_session_headers
from tests.test_policy_rewrite_auto_quotes import _rewrite_auto_setup
from tests.test_policy_rewrite_documents import backend  # noqa: F401  (issued Auto policy fixture)
from tests.test_policy_rewrite_template_lines import _component, template_fixture

URL = "/api/policy-rewrite/document-field-catalogue"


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
    app, db, make_user, admin_headers,
):
    _account, _member, _company, line, _agreement = _rewrite_auto_setup(db, make_user)
    template_fixture(db, line)
    response = _get(app.test_client(), admin_headers, line_of_business_id=line.id)
    fields = _fields(response)
    assert response.json["data"]["contract_type"] == "template"
    assert response.json["data"]["line_of_business_id"] == line.id
    assert fields["contract.values.business_info.legal_name"]["label"] == "Legal name"
    assert fields["contract.values.locations[].building_limit"]["type"] == "currency"
    assert fields["contract.values.roof_info.roof_type"]["label"] == "Roof type"
    assert fields["contract.coverage_template.name"]["type"] == "string"
    assert "contract.values.unlisted.x" not in fields
    assert "contract.values.business_info.heading" not in fields
    assert "addresses.risk.city" not in fields


def test_template_catalogue_hides_sensitive_component_fields(app, db, make_user, admin_headers):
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
    fields = _fields(_get(app.test_client(), admin_headers, line_of_business_id=line.id))
    assert "contract.values.contact_details.contact_name" in fields
    assert "contract.values.contact_details.bank_account_number" not in fields


def test_template_contract_type_without_a_line_has_no_coverage_fields(
    app, db, make_user, admin_headers,
):
    _account, _member, _company, line, _agreement = _rewrite_auto_setup(db, make_user)
    template_fixture(db, line)
    fields = _fields(_get(app.test_client(), admin_headers, contract_type="template"))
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
