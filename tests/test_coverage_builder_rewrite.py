import copy
import uuid

import models


BASE = "/api/coverage-builder-rewrite/components"


def _id():
    return str(uuid.uuid4())


def _draft(*, name="Property form"):
    controller_id, limit_id = _id(), _id()
    group_id, section_id = _id(), _id()
    return {
        "name": name,
        "description": "Rewrite-only form",
        "definition": {
            "schema_version": 1,
            "layout": "compact",
            "sections": [
                {
                    "id": section_id,
                    "title": "Property",
                    "columns": 2,
                    "groups": [
                        {
                            "id": group_id,
                            "title": "Building",
                            "column": 1,
                            "fields": [
                                {
                                    "id": controller_id,
                                    "key": "building_included",
                                    "label": "Include building",
                                    "type": "checkbox",
                                    "required": False,
                                    "checkbox_label_position": "left",
                                    "options": [],
                                },
                                {
                                    "id": limit_id,
                                    "key": "building_limit",
                                    "label": "Building limit",
                                    "type": "currency",
                                    "required": True,
                                    "checkbox_label_position": "left",
                                    "options": [],
                                    "show_when": {
                                        "field_id": controller_id,
                                        "operator": "equals",
                                        "value": True,
                                    },
                                },
                            ],
                        }
                    ],
                }
            ],
        },
    }


def _admin(client, admin_headers, method, path, **kwargs):
    return getattr(client, method)(path, headers=admin_headers, **kwargs)


def _create(client, admin_headers, payload=None):
    response = _admin(client, admin_headers, "post", BASE, json=payload or _draft())
    assert response.status_code == 201, response.get_json()
    return response.get_json()["data"]


def test_routes_require_admin(client, auth_headers):
    assert client.get(BASE, headers={}).status_code == 401
    response = client.get(BASE, headers=auth_headers)
    assert response.status_code == 403
    assert response.get_json()["error"] == "Admin access required"


def test_draft_create_list_and_read_are_isolated(client, admin_headers, db):
    draft = _create(client, admin_headers)
    assert draft["version"] == 1
    assert draft["published_version"] == 0
    assert draft["has_unpublished_changes"] is True
    assert draft["definition"]["schema_version"] == 1
    assert draft["versions"] == []

    listed = _admin(client, admin_headers, "get", BASE).get_json()["data"]
    assert [row["id"] for row in listed] == [draft["id"]]
    assert "definition" not in listed[0]
    loaded = _admin(client, admin_headers, "get", f"{BASE}/{draft['id']}")
    assert loaded.get_json()["data"]["definition"] == draft["definition"]
    assert db.session.query(models.CoverageBuilderRewriteVersion).count() == 0
    assert db.session.query(models.FormComponent).count() == 0


def test_draft_schema_rejects_unknown_bad_and_duplicate_data(client, admin_headers):
    invalid = _draft()
    invalid["definition"]["unexpected"] = True
    assert _admin(client, admin_headers, "post", BASE, json=invalid).status_code == 422

    invalid = _draft()
    fields = invalid["definition"]["sections"][0]["groups"][0]["fields"]
    fields[1]["key"] = fields[0]["key"]
    assert _admin(client, admin_headers, "post", BASE, json=invalid).status_code == 422

    invalid = _draft()
    invalid["definition"]["sections"][0]["groups"][0]["column"] = 2
    invalid["definition"]["sections"][0]["columns"] = 1
    assert _admin(client, admin_headers, "post", BASE, json=invalid).status_code == 422

    invalid = _draft()
    fields = invalid["definition"]["sections"][0]["groups"][0]["fields"]
    fields[1]["show_when"]["field_id"] = "missing"
    assert _admin(client, admin_headers, "post", BASE, json=invalid).status_code == 422

    invalid = _draft()
    fields = invalid["definition"]["sections"][0]["groups"][0]["fields"]
    fields[0]["required"] = "false"
    assert _admin(client, admin_headers, "post", BASE, json=invalid).status_code == 422

    invalid = _draft()
    fields = invalid["definition"]["sections"][0]["groups"][0]["fields"]
    fields[0]["show_when"] = {
        "field_id": fields[1]["id"],
        "operator": "truthy",
    }
    assert _admin(client, admin_headers, "post", BASE, json=invalid).status_code == 422

    invalid = _draft()
    fields = invalid["definition"]["sections"][0]["groups"][0]["fields"]
    fields[1]["show_when"]["value"] = "yes"
    assert _admin(client, admin_headers, "post", BASE, json=invalid).status_code == 422


def test_draft_schema_rejects_total_field_limit(client, admin_headers):
    payload = _draft()
    section = payload["definition"]["sections"][0]
    section["groups"] = [
        {
            "id": _id(),
            "title": f"Group {group_index}",
            "column": 1,
            "fields": [
                {
                    "id": _id(),
                    "key": f"field_{group_index}_{field_index}",
                    "label": "Field",
                    "type": "text",
                    "required": False,
                    "checkbox_label_position": "right",
                    "options": [],
                }
                for field_index in range(50)
            ],
        }
        for group_index in range(21)
    ]
    assert _admin(client, admin_headers, "post", BASE, json=payload).status_code == 422


def test_draft_schema_rejects_total_option_limit(client, admin_headers):
    payload = _draft()
    section = payload["definition"]["sections"][0]
    fields = [
        {
            "id": _id(),
            "key": f"selection_{field_index}",
            "label": "Selection",
            "type": "select",
            "required": False,
            "checkbox_label_position": "right",
            "options": [
                {"id": _id(), "label": f"Option {option_index}", "value": f"option_{option_index}"}
                for option_index in range(50)
            ],
        }
        for field_index in range(101)
    ]
    section["groups"] = [
        {
            "id": _id(),
            "title": f"Group {group_index}",
            "column": 1,
            "fields": fields[group_index * 50 : (group_index + 1) * 50],
        }
        for group_index in range(3)
        if fields[group_index * 50 : (group_index + 1) * 50]
    ]
    assert _admin(client, admin_headers, "post", BASE, json=payload).status_code == 422


def test_draft_allows_incomplete_fields_but_publish_requires_complete_definition(
    client, admin_headers, db
):
    payload = _draft()
    payload["definition"]["sections"][0]["groups"][0]["fields"][0]["key"] = ""
    payload["definition"]["sections"][0]["groups"][0]["fields"][0]["label"] = ""
    component = _create(client, admin_headers, payload)

    response = _admin(
        client,
        admin_headers,
        "post",
        f"{BASE}/{component['id']}/publish",
        json={"version": component["version"]},
    )
    assert response.status_code == 422
    assert db.session.query(models.CoverageBuilderRewriteVersion).count() == 0


def test_publish_freezes_snapshot_and_new_saves_do_not_change_it(client, admin_headers):
    component = _create(client, admin_headers)
    published = _admin(
        client,
        admin_headers,
        "post",
        f"{BASE}/{component['id']}/publish",
        json={"version": component["version"]},
    )
    assert published.status_code == 200, published.get_json()
    first = published.get_json()["data"]
    assert first["published_version"] == 1
    assert first["has_unpublished_changes"] is False

    payload = {
        "version": first["version"],
        "name": "Property form v2",
        "description": first["description"],
        "definition": copy.deepcopy(first["definition"]),
    }
    payload["definition"]["sections"][0]["title"] = "Updated property"
    saved = _admin(client, admin_headers, "put", f"{BASE}/{component['id']}", json=payload)
    assert saved.status_code == 200, saved.get_json()
    assert saved.get_json()["data"]["has_unpublished_changes"] is True

    snapshot = _admin(
        client, admin_headers, "get", f"{BASE}/{component['id']}/versions/1"
    )
    assert snapshot.status_code == 200
    assert snapshot.get_json()["data"]["name"] == "Property form"
    assert snapshot.get_json()["data"]["definition"]["sections"][0]["title"] == "Property"


def test_stale_saves_and_publishes_return_conflicts_without_overwriting(client, admin_headers):
    component = _create(client, admin_headers)
    payload = {
        "version": component["version"],
        "name": "First saved name",
        "description": component["description"],
        "definition": component["definition"],
    }
    first = _admin(client, admin_headers, "put", f"{BASE}/{component['id']}", json=payload)
    assert first.status_code == 200
    stale_payload = {**payload, "name": "Stale name"}
    stale = _admin(client, admin_headers, "put", f"{BASE}/{component['id']}", json=stale_payload)
    assert stale.status_code == 409
    assert stale.get_json()["error"] == "Version conflict"
    assert stale.get_json()["details"] == {"current_version": 2, "provided_version": 1}
    stale_publish = _admin(
        client,
        admin_headers,
        "post",
        f"{BASE}/{component['id']}/publish",
        json={"version": 1},
    )
    assert stale_publish.status_code == 409
    assert _admin(client, admin_headers, "get", f"{BASE}/{component['id']}").get_json()["data"]["name"] == "First saved name"


def test_published_field_and_option_bindings_cannot_be_reassigned(client, admin_headers):
    payload = _draft()
    fields = payload["definition"]["sections"][0]["groups"][0]["fields"]
    select = {
        "id": _id(),
        "key": "occupancy",
        "label": "Occupancy",
        "type": "select",
        "required": False,
        "checkbox_label_position": "right",
        "options": [{"id": _id(), "label": "Owner occupied", "value": "owner"}],
    }
    fields.append(select)
    component = _create(client, admin_headers, payload)
    published = _admin(
        client,
        admin_headers,
        "post",
        f"{BASE}/{component['id']}/publish",
        json={"version": component["version"]},
    ).get_json()["data"]

    changed = copy.deepcopy(published["definition"])
    changed["sections"][0]["groups"][0]["fields"][0]["key"] = "new_building_key"
    body = {
        "version": published["version"],
        "name": published["name"],
        "description": published["description"],
        "definition": changed,
    }
    response = _admin(client, admin_headers, "put", f"{BASE}/{component['id']}", json=body)
    assert response.status_code == 409

    changed = copy.deepcopy(published["definition"])
    select_field = changed["sections"][0]["groups"][0]["fields"][2]
    select_field["options"][0]["value"] = "tenant"
    body = {**body, "version": published["version"], "definition": changed}
    response = _admin(client, admin_headers, "put", f"{BASE}/{component['id']}", json=body)
    assert response.status_code == 409

    changed = copy.deepcopy(published["definition"])
    old_key = changed["sections"][0]["groups"][0]["fields"][0]["key"]
    changed["sections"][0]["groups"][0]["fields"][0]["key"] = ""
    changed["sections"][0]["groups"][0]["fields"].append({
        **copy.deepcopy(changed["sections"][0]["groups"][0]["fields"][1]),
        "id": _id(),
        "key": old_key,
        "label": "Replacement",
        "show_when": None,
    })
    changed["sections"][0]["groups"][0]["fields"][-1].pop("show_when", None)
    body = {**body, "version": published["version"], "definition": changed}
    response = _admin(client, admin_headers, "put", f"{BASE}/{component['id']}", json=body)
    assert response.status_code == 409


def test_published_versions_have_no_mutation_endpoint_and_missing_version_is_404(
    client, admin_headers
):
    component = _create(client, admin_headers)
    path = f"{BASE}/{component['id']}/versions/1"
    assert _admin(client, admin_headers, "get", path).status_code == 404
    assert _admin(client, admin_headers, "put", path, json={}).status_code == 405
    assert _admin(client, admin_headers, "delete", path).status_code == 405


def _option(value):
    return {"id": _id(), "label": value.title(), "value": value}


def _table_draft():
    payload = _draft()
    section = payload["definition"]["sections"][0]
    deductible = {"id": _id(), "key": "deductible", "label": "Deductible", "type": "currency", "options": []}
    limit = {"id": _id(), "key": "limit", "label": "Limit", "type": "select", "options": [_option("standard")]}
    section["groups"].append({
        "id": _id(),
        "title": "Optional coverages",
        "column": 2,
        "tone": "blue",
        "kind": "table",
        "fields": [],
        "table": {
            "row_header": "Coverage",
            "included_column": True,
            "included_label": "Included",
            "columns": [deductible, limit],
            "rows": [
                {
                    "id": _id(),
                    "key": "sewer_backup",
                    "label": "Sewer backup",
                    "required": True,
                    "na_column_ids": [],
                    "option_overrides": [
                        {"column_id": limit["id"], "options": [_option("ten_thousand")]}
                    ],
                },
                {
                    "id": _id(),
                    "key": "identity_theft",
                    "label": "Identity theft",
                    "required": False,
                    "na_column_ids": [deductible["id"]],
                    "option_overrides": [],
                    "show_when": {
                        "field_id": section["groups"][0]["fields"][0]["id"],
                        "operator": "truthy",
                    },
                },
            ],
        },
    })
    return payload


def _table(payload):
    return payload["definition"]["sections"][0]["groups"][1]["table"]


def _publish(client, admin_headers, component):
    return _admin(
        client,
        admin_headers,
        "post",
        f"{BASE}/{component['id']}/publish",
        json={"version": component["version"]},
    )


def test_coverage_table_saves_defaults_tones_and_publishes(client, admin_headers):
    component = _create(client, admin_headers, _table_draft())
    groups = component["definition"]["sections"][0]["groups"]
    assert groups[0]["tone"] == "neutral" and groups[0]["kind"] == "fields"
    assert groups[1]["tone"] == "blue" and groups[1]["kind"] == "table"
    response = _publish(client, admin_headers, component)
    assert response.status_code == 200, response.get_json()
    assert response.get_json()["data"]["published_version"] == 1


def test_coverage_table_rejects_invalid_structure(client, admin_headers):
    def rejected(mutate):
        payload = _table_draft()
        mutate(payload, payload["definition"]["sections"][0]["groups"], _table(payload))
        response = _admin(client, admin_headers, "post", BASE, json=payload)
        assert response.status_code == 422, mutate
        return response.get_json()

    rejected(lambda p, groups, table: groups[1].update(tone="teal"))
    rejected(lambda p, groups, table: groups[1].pop("table"))
    rejected(lambda p, groups, table: groups[0].update(table=copy.deepcopy(table)))
    body = rejected(lambda p, groups, table: groups[1].update(fields=[
        {**copy.deepcopy(field), "id": _id(), "key": f"{field['key']}_copy"}
        for field in groups[0]["fields"]
    ]))
    assert "Coverage table groups cannot contain fields." in str(body)
    body = rejected(lambda p, groups, table: table["columns"][0].update(key="included"))
    assert "reserved" in str(body)
    rejected(lambda p, groups, table: table["columns"][1].update(key="deductible"))
    rejected(lambda p, groups, table: table["rows"][0].update(key="building_limit"))
    rejected(lambda p, groups, table: table["rows"][0].update(na_column_ids=[_id()]))
    rejected(lambda p, groups, table: table["rows"][0]["option_overrides"][0].update(
        column_id=table["columns"][0]["id"]
    ))
    body = rejected(lambda p, groups, table: table["rows"][0].update(
        na_column_ids=[table["columns"][1]["id"]]
    ))
    assert "An N/A column cannot have row options." in str(body)
    rejected(lambda p, groups, table: table["rows"][1]["show_when"].update(
        field_id=table["rows"][0]["id"]
    ))
    rejected(lambda p, groups, table: table["columns"][0].update(options=[_option("x")]))
    rejected(lambda p, groups, table: table["columns"].extend(
        {"id": _id(), "key": f"extra_{i}", "label": "Extra", "type": "text", "options": []}
        for i in range(5)
    ))
    body = rejected(lambda p, groups, table: groups.extend(
        {
            **copy.deepcopy(groups[1]),
            "id": _id(),
            "table": {
                **copy.deepcopy(table),
                "columns": [],
                "rows": [
                    {"id": _id(), "key": f"row_{g}_{r}", "label": "Row", "required": False,
                     "na_column_ids": [], "option_overrides": []}
                    for r in range(100)
                ],
            },
        }
        for g in range(10)
    ))
    assert "1,000 fields and table rows" in str(body)


def test_coverage_table_publish_requires_complete_rows_and_options(client, admin_headers):
    def publish_status(mutate):
        payload = _table_draft()
        mutate(_table(payload))
        component = _create(client, admin_headers, payload)
        return _publish(client, admin_headers, component).status_code

    assert publish_status(lambda table: table.update(rows=[])) == 422
    assert publish_status(lambda table: table["rows"][1].update(key="")) == 422
    assert publish_status(lambda table: table["columns"][1].update(options=[])) == 422
    assert publish_status(lambda table: (
        table.update(included_column=False),
        table["rows"][1].update(na_column_ids=[c["id"] for c in table["columns"]]),
    )) == 422
    # Every applicable select cell has options: row 0 overrides, row 1 marks the column N/A.
    assert publish_status(lambda table: (
        table["columns"][1].update(options=[]),
        table["rows"][1].update(na_column_ids=[table["columns"][1]["id"]]),
    )) == 200


def test_published_table_identities_cannot_be_reassigned(client, admin_headers):
    component = _create(client, admin_headers, _table_draft())
    published = _publish(client, admin_headers, component).get_json()["data"]

    def save_status(mutate):
        definition = copy.deepcopy(published["definition"])
        mutate(definition["sections"][0]["groups"][1]["table"])
        body = {
            "version": published["version"],
            "name": published["name"],
            "description": published["description"],
            "definition": definition,
        }
        return _admin(client, admin_headers, "put", f"{BASE}/{component['id']}", json=body).status_code

    assert save_status(lambda table: table["rows"][0].update(key="sewer_backup_new")) == 409
    assert save_status(lambda table: table["columns"][0].update(type="number")) == 409
    assert save_status(lambda table: table["columns"][1]["options"][0].update(value="premium")) == 409
    assert save_status(
        lambda table: table["rows"][0]["option_overrides"][0]["options"][0].update(value="other")
    ) == 409
    assert save_status(lambda table: (
        table["columns"][0].update(key="old_deductible"),
        table["columns"].append(
            {"id": _id(), "key": "deductible", "label": "Deductible", "type": "currency", "options": []}
        ),
    )) == 409
    assert save_status(lambda table: (
        table["rows"][1].update(key="identity_theft_old"),
        table["rows"].append({
            "id": _id(), "key": "identity_theft", "label": "Identity theft", "required": False,
            "na_column_ids": [], "option_overrides": [],
        }),
    )) == 409
    assert save_status(lambda table: table["rows"][0].update(label="Sewer backup & overland")) == 200


def _radio_draft(*, layout="vertical"):
    payload = _draft()
    radio = {
        "id": _id(),
        "key": "construction",
        "label": "Construction",
        "type": "radio",
        "required": True,
        "checkbox_label_position": "left",
        "options": [_option("frame"), _option("masonry")],
    }
    if layout is not None:
        radio["radio_layout"] = layout
    fields = payload["definition"]["sections"][0]["groups"][0]["fields"]
    fields.append(radio)
    fields.append({
        "id": _id(),
        "key": "masonry_details",
        "label": "Masonry details",
        "type": "text",
        "required": False,
        "checkbox_label_position": "left",
        "options": [],
        "show_when": {"field_id": radio["id"], "operator": "equals", "value": "masonry"},
    })
    return payload


def _fields(payload):
    return payload["definition"]["sections"][0]["groups"][0]["fields"]


def _save(client, admin_headers, component, definition):
    return _admin(
        client,
        admin_headers,
        "put",
        f"{BASE}/{component['id']}",
        json={
            "version": component["version"],
            "name": component["name"],
            "description": component["description"],
            "definition": definition,
        },
    )


def test_radio_field_saves_layout_controls_conditions_and_publishes(client, admin_headers):
    component = _create(client, admin_headers, _radio_draft())
    radio = _fields(component)[2]
    assert radio["type"] == "radio" and radio["radio_layout"] == "vertical"
    response = _publish(client, admin_headers, component)
    assert response.status_code == 200, response.get_json()

    legacy = _create(client, admin_headers, _radio_draft(layout=None))
    assert _fields(legacy)[2]["radio_layout"] == "horizontal"
    assert _fields(legacy)[0]["radio_layout"] == "horizontal"

    bad_layout = _radio_draft(layout="grid")
    response = _admin(client, admin_headers, "post", BASE, json=bad_layout)
    assert response.status_code == 422


def test_radio_field_option_and_condition_rules(client, admin_headers):
    def publish_status(mutate):
        payload = _radio_draft()
        mutate(_fields(payload))
        response = _admin(client, admin_headers, "post", BASE, json=payload)
        if response.status_code != 201:
            return response.status_code
        return _publish(client, admin_headers, response.get_json()["data"]).status_code

    assert publish_status(lambda fields: fields[2].update(options=[])) == 422
    assert publish_status(lambda fields: fields[2]["options"][0].update(label="")) == 422
    assert publish_status(lambda fields: fields[3]["show_when"].update(value="steel")) == 422
    assert publish_status(lambda fields: fields[3]["show_when"].update(value=True)) == 422
    assert publish_status(lambda fields: fields[3].update(options=[_option("x")])) == 422


def test_published_choice_fields_switch_between_select_and_radio_only(client, admin_headers):
    component = _create(client, admin_headers, _radio_draft())
    published = _publish(client, admin_headers, component).get_json()["data"]

    as_select = copy.deepcopy(published["definition"])
    as_select["sections"][0]["groups"][0]["fields"][2]["type"] = "select"
    response = _save(client, admin_headers, published, as_select)
    assert response.status_code == 200, response.get_json()
    saved = response.get_json()["data"]
    assert _fields(saved)[2]["options"] == _fields(published)[2]["options"]
    republished = _publish(client, admin_headers, saved)
    assert republished.status_code == 200, republished.get_json()
    current = republished.get_json()["data"]

    back = copy.deepcopy(current["definition"])
    back["sections"][0]["groups"][0]["fields"][2]["type"] = "radio"
    response = _save(client, admin_headers, current, back)
    assert response.status_code == 200, response.get_json()
    current = response.get_json()["data"]

    as_text = copy.deepcopy(current["definition"])
    as_text["sections"][0]["groups"][0]["fields"][2].update(type="text", options=[])
    as_text["sections"][0]["groups"][0]["fields"][3].pop("show_when")
    assert _save(client, admin_headers, current, as_text).status_code == 409

    checkbox_to_radio = copy.deepcopy(current["definition"])
    checkbox_to_radio["sections"][0]["groups"][0]["fields"][0].update(
        type="radio", options=[_option("yes")]
    )
    checkbox_to_radio["sections"][0]["groups"][0]["fields"][1].pop("show_when")
    assert _save(client, admin_headers, current, checkbox_to_radio).status_code == 409


def test_coverage_table_columns_reject_radio(client, admin_headers):
    payload = _table_draft()
    _table(payload)["columns"][1]["type"] = "radio"
    assert _admin(client, admin_headers, "post", BASE, json=payload).status_code == 422


def _field(key, label, field_type, **extra):
    return {
        "id": _id(),
        "key": key,
        "label": label,
        "type": field_type,
        "required": False,
        "checkbox_label_position": "left",
        "options": [],
        **extra,
    }


def _source_draft():
    picker = _field("insured_member", "Insured", "member")
    payload = _draft()
    _fields(payload)[:] = [
        picker,
        _field(
            "mailing_address",
            "Mailing address",
            "address",
            source={"entity": "account", "attribute": "address"},
        ),
        _field(
            "insured_name",
            "Insured name",
            "text",
            source={"entity": "member", "attribute": "name", "picker_field_id": picker["id"]},
        ),
        _field(
            "insured_home",
            "Insured home",
            "address",
            source={
                "entity": "member",
                "attribute": "address",
                "picker_field_id": picker["id"],
                "address_type": "home",
            },
        ),
        _field("risk_address", "Risk address", "address", default_province="ON", address_line2=False),
    ]
    return payload


def test_address_and_member_fields_save_defaults_and_publish(client, admin_headers):
    component = _create(client, admin_headers, _source_draft())
    picker, account_address, member_name, _, risk = _fields(component)
    assert picker["member_default"] == "primary_insured" and picker["source"] is None
    assert account_address["source"] == {
        "entity": "account",
        "attribute": "address",
        "picker_field_id": None,
        "address_type": None,
    }
    assert account_address["address_line2"] is True and account_address["default_province"] is None
    assert member_name["source"]["picker_field_id"] == picker["id"]
    assert risk["address_line2"] is False and risk["default_province"] == "ON"
    response = _publish(client, admin_headers, component)
    assert response.status_code == 200, response.get_json()


def test_source_and_address_rules_reject_invalid_definitions(client, admin_headers):
    def status(mutate):
        payload = _source_draft()
        mutate(_fields(payload))
        response = _admin(client, admin_headers, "post", BASE, json=payload)
        if response.status_code != 201:
            return response.status_code
        return _publish(client, admin_headers, response.get_json()["data"]).status_code

    assert status(lambda f: None) == 200
    # Draft-level shape and reference errors.
    assert status(lambda f: f[1]["source"].update(attribute="date_of_birth")) == 422
    assert status(lambda f: f[2].update(type="date")) == 422
    assert status(lambda f: f[1]["source"].update(picker_field_id=f[0]["id"])) == 422
    assert status(lambda f: f[2]["source"].update(picker_field_id=f[4]["id"])) == 422
    assert status(lambda f: f[2]["source"].update(picker_field_id=_id())) == 422
    assert status(lambda f: f[1]["source"].update(address_type="home")) == 422
    assert status(lambda f: f[1]["source"].update(unexpected=True)) == 422
    assert status(lambda f: f[0].update(source={"entity": "account", "attribute": "name"})) == 422
    assert status(lambda f: f[0].update(options=[_option("x")])) == 422
    assert status(lambda f: f[4].update(options=[_option("x")])) == 422
    assert status(lambda f: f[4].update(default_province="XX")) == 422
    assert status(lambda f: f[0].update(member_default="anyone")) == 422
    # Publish-only completeness.
    assert status(lambda f: f[2]["source"].update(picker_field_id=None)) == 422
    assert status(lambda f: f[3]["source"].update(address_type=None)) == 422
    # Address conditions compare province codes; member conditions only check "chosen".
    on = {"field_id": None, "operator": "equals", "value": "ON"}

    def condition(index, controller, **rule):
        return lambda f: f[index].update(show_when={**on, "field_id": f[controller]["id"], **rule})

    assert status(condition(2, 4)) == 200
    assert status(condition(2, 4, value="Ontario")) == 422
    assert status(condition(2, 4, value=5)) == 422
    chosen = {"operator": "truthy"}
    assert status(lambda f: f[4].update(show_when={"field_id": f[0]["id"], **chosen})) == 200
    assert status(condition(4, 0, value="1")) == 422


def test_address_and_member_types_keep_identity_but_sources_may_change(client, admin_headers):
    component = _create(client, admin_headers, _source_draft())
    published = _publish(client, admin_headers, component).get_json()["data"]

    unlocked = copy.deepcopy(published["definition"])
    unlocked["sections"][0]["groups"][0]["fields"][1]["source"] = None
    response = _save(client, admin_headers, published, unlocked)
    assert response.status_code == 200, response.get_json()
    current = response.get_json()["data"]

    for index, new_type in ((4, "text"), (0, "select"), (2, "address")):
        changed = copy.deepcopy(current["definition"])
        field = changed["sections"][0]["groups"][0]["fields"][index]
        field.update(type=new_type, source=None)
        if new_type == "select":
            field["options"] = [_option("x")]
            for other in changed["sections"][0]["groups"][0]["fields"]:
                if (other.get("source") or {}).get("picker_field_id") == field["id"]:
                    other["source"] = None
        assert _save(client, admin_headers, current, changed).status_code == 409


def test_coverage_table_columns_reject_address_and_member(client, admin_headers):
    for column_type in ("address", "member"):
        payload = _table_draft()
        _table(payload)["columns"][1]["type"] = column_type
        assert _admin(client, admin_headers, "post", BASE, json=payload).status_code == 422


SOURCE_BASE = "/api/coverage-builder-rewrite/source-context"


def test_source_context_requires_admin_and_existing_account(client, auth_headers, admin_headers, db):
    from tests.factories import make_account

    account = make_account(db)
    assert client.get(f"{SOURCE_BASE}/{account.customer_code}").status_code == 401
    assert client.get(f"{SOURCE_BASE}/{account.customer_code}", headers=auth_headers).status_code == 403
    assert _admin(client, admin_headers, "get", f"{SOURCE_BASE}/999999").status_code == 404
    assert _admin(client, admin_headers, "get", f"{SOURCE_BASE}/12ab").status_code == 404


def test_source_context_normalizes_account_and_member_values(client, admin_headers, db):
    from datetime import date

    from tests.factories import make_account, make_member

    db.session.add(models.MemberRelationshipType(code="spouse", label="Spouse", member_type="both"))
    account = make_account(
        db,
        address1=" 1 Main St ",
        city="Ottawa",
        province="Ontario",
        postal_code="k1a0b1",
        phones=[{"type": "home", "number": "111"}, {"type": "mobile", "number": "222", "is_primary": True}],
        emails=[{"type": "work", "email": "acct@example.com"}],
    )
    jane = make_member(db, account, first_name="Jane", last_name="Doe", relationship="spouse")
    john = make_member(
        db,
        account,
        first_name="John",
        last_name="Doe",
        is_primary=True,
        dob=date(1980, 2, 3),
        emails=[{"type": "primary", "email": "john@example.com"}],
        addresses=[
            {"type": "mailing", "address1": "PO Box 1", "city": "Ottawa", "province": "on", "postal_code": "k2p1l4"},
            {"type": "home", "is_primary": True, "address1": "1 Main", "city": "Ottawa",
             "province": "Prince Edward Island", "postal_code": "C1A 1A1"},
        ],
    )
    contact = make_member(db, account, first_name="Cal", last_name="Contact", member_type="contact")
    make_member(db, account, first_name="Gone", last_name="Away", end_date=date(2020, 1, 1))

    response = _admin(client, admin_headers, "get", f"{SOURCE_BASE}/{account.customer_code}")
    assert response.status_code == 200, response.get_json()
    data = response.get_json()["data"]
    assert data["account"] == {
        "customer_code": account.customer_code,
        "name": account.name,
        "phone": "222",
        "email": "acct@example.com",
        "address": {
            "address1": "1 Main St",
            "address2": None,
            "city": "Ottawa",
            "province": "ON",
            "postal_code": "K1A 0B1",
        },
    }
    assert [member["id"] for member in data["members"]] == [john.id, jane.id, contact.id]
    assert data["primary_insured_id"] == john.id
    first, second, third = data["members"]
    assert first["name"] == "John Doe" and first["date_of_birth"] == "1980-02-03"
    assert first["email"] == "john@example.com" and first["phone"] is None
    assert first["addresses"]["primary"]["province"] == "PE"
    assert first["addresses"]["home"] == first["addresses"]["primary"]
    assert first["addresses"]["mailing"]["postal_code"] == "K2P 1L4"
    assert first["addresses"]["mailing"]["province"] == "ON"
    assert first["addresses"]["billing"] is None
    assert second["relationship"] == "Spouse" and second["addresses"]["primary"] is None
    assert third["member_type"] == "contact"


def test_source_context_falls_back_to_first_defining_member(client, admin_headers, db):
    from tests.factories import make_account, make_member

    account = make_account(db)
    first = make_member(db, account, first_name="Ann")
    make_member(db, account, first_name="Bea")
    make_member(db, account, first_name="Cy", member_type="contact", is_primary=True)
    data = _admin(client, admin_headers, "get", f"{SOURCE_BASE}/{account.customer_code}").get_json()["data"]
    assert data["primary_insured_id"] == first.id

    commercial = make_account(db, customer_type="commercial")
    entity = make_member(
        db, commercial, first_name=None, last_name=None, company_name="Acme Ltd", member_type="entity"
    )
    data = _admin(client, admin_headers, "get", f"{SOURCE_BASE}/{commercial.customer_code}").get_json()["data"]
    assert data["primary_insured_id"] == entity.id
    assert data["members"][0]["name"] == "Acme Ltd"
