from types import SimpleNamespace

from app.services import coverage_builder_rewrite_forms, coverage_builder_rewrite_source
from app.services.policy import rewrite_lines


def test_form_line_freezes_locked_account_and_member_values(monkeypatch):
    pinned = SimpleNamespace(form_id=31, number=2)
    monkeypatch.setattr(
        coverage_builder_rewrite_forms,
        "get_published_version",
        lambda form_id, number: pinned if (form_id, number) == (31, 2) else None,
    )
    account_address = {
        "address1": "18 Main Street",
        "address2": None,
        "city": "Ottawa",
        "province": "ON",
        "postal_code": "K1A 0A1",
    }
    member = {
        "id": 7,
        "name": "Alex Smith",
        "first_name": "Alex",
        "last_name": "Smith",
        "date_of_birth": "1980-01-02",
        "relationship": "Owner",
        "phone": "613-555-0100",
        "email": "alex@example.test",
        "addresses": {"primary": account_address},
    }
    monkeypatch.setattr(
        coverage_builder_rewrite_source,
        "build_source_context",
        lambda customer_code: {
            "account": {
                "customer_code": customer_code,
                "name": "Example Ltd.",
                "phone": None,
                "email": None,
                "address": account_address,
            },
            "members": [member],
            "primary_insured_id": 7,
        },
    )

    def block(block_id, fields):
        return {
            "id": block_id,
            "definition": {
                "sections": [
                    {"groups": [{"kind": "fields", "fields": fields}]},
                ],
            },
        }

    account_name = {
        "id": "account-name",
        "type": "text",
        "source": {
            "entity": "account",
            "attribute": "name",
            "picker_field_id": None,
        },
    }
    account_address_field = {
        "id": "account-address",
        "type": "address",
        "source": {
            "entity": "account",
            "attribute": "address",
            "picker_field_id": None,
        },
    }
    member_picker = {
        "id": "member-picker",
        "type": "member",
        "member_default": "primary_insured",
    }
    member_name = {
        "id": "member-name",
        "type": "text",
        "source": {
            "entity": "member",
            "attribute": "name",
            "picker_field_id": "member-picker",
        },
    }
    location_page = {
        "id": "location-page",
        "scope": "location",
        "blocks": [block("location-block", [member_picker, member_name])],
    }
    repeat_fields = [
        {
            "id": "vehicle-member-picker",
            "type": "member",
            "member_default": "primary_insured",
        },
        {
            "id": "vehicle-driver-name",
            "type": "text",
            "source": {
                "entity": "member",
                "attribute": "name",
                "picker_field_id": "vehicle-member-picker",
            },
        },
        {
            "id": "vehicle-account-name",
            "type": "text",
            "source": {
                "entity": "account",
                "attribute": "name",
                "picker_field_id": None,
            },
        },
    ]
    location_page["blocks"][0]["definition"]["sections"][0]["groups"].append({
        "id": "vehicle-group",
        "kind": "repeat",
        "fields": repeat_fields,
    })
    policy_page = {
        "id": "policy-page",
        "scope": "policy",
        "blocks": [block("policy-block", [account_name, account_address_field])],
    }
    monkeypatch.setattr(
        coverage_builder_rewrite_forms,
        "serialize_policy_version",
        lambda version: {
            "pages": [policy_page, location_page],
            "specialty_pages": [],
        },
    )
    line = SimpleNamespace(
        name="Commercial Property",
        is_active=True,
        coverage_type="commercial",
        coverage_builder_rewrite_form_id=31,
        coverage_template_id=None,
    )
    contract = {
        "schema_version": 1,
        "form_id": 31,
        "form_version": 2,
        "policy_answers": {"policy-page": {"policy-block": {}}},
        "policy_specialty_pages": [],
        "locations": [
            {
                "location_id": "location-one",
                "address": {},
                "answers": {
                    "location-page": {
                        "location-block": {"vehicle-group:items": ["vehicle-one"]},
                    },
                },
                "specialty_pages": [],
            },
        ],
    }

    frozen = rewrite_lines.freeze_locked_values(
        SimpleNamespace(customer_code="123456"), line, contract
    )

    assert frozen["policy_locked_answers"] == {
        "policy-page": {
            "policy-block": {
                "account-name": "Example Ltd.",
                "account-address": None,
                "account-address:address1": "18 Main Street",
                "account-address:address2": None,
                "account-address:city": "Ottawa",
                "account-address:province": "ON",
                "account-address:postal_code": "K1A 0A1",
            },
        },
    }
    assert frozen["locations"][0]["locked_answers"] == {
        "location-page": {
            "location-block": {
                "member-name": "Alex Smith",
                "vehicle-one:vehicle-driver-name": "Alex Smith",
                "vehicle-one:vehicle-account-name": "Example Ltd.",
            },
        },
    }
    assert "policy_locked_answers" not in contract
    assert "locked_answers" not in contract["locations"][0]
