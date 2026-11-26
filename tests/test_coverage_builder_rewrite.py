import copy
import uuid

import pytest

import models


@pytest.fixture
def client(compat_asgi_client):
    return compat_asgi_client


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


def test_row_layout_round_trip_and_published_identity_compatibility(client, admin_headers):
    payload = _draft()
    group = payload["definition"]["sections"][0]["groups"][0]
    group.update(field_layout="rows", field_columns=4, label_placement="above")
    group["fields"][0].update(cell_span=2)
    group["fields"][1].update(cell_span="full", new_line=True)
    created = _create(client, admin_headers, payload)
    saved = created["definition"]["sections"][0]["groups"][0]
    assert saved["field_columns"] == 4
    assert saved["field_layout"] == "rows"
    assert saved["label_placement"] == "above"
    assert saved["fields"][0]["cell_span"] == 2
    assert saved["fields"][1]["cell_span"] == "full"
    assert saved["fields"][1]["new_line"] is True
    published = _admin(client, admin_headers, "post", f"{BASE}/{created['id']}/publish",
                       json={"version": created["version"]})
    assert published.status_code == 200, published.get_json()
    # Layout edits do not redefine a published field's identity, key or type.
    version = published.get_json()["data"]["version"]
    group.update(field_columns=3, label_placement="beside")
    group["fields"][0]["cell_span"] = 1
    response = _admin(client, admin_headers, "put", f"{BASE}/{created['id']}",
                      json={**payload, "version": version})
    assert response.status_code == 200, response.get_json()


def test_row_layout_rejects_bad_capacity_width_and_flags(client, admin_headers):
    invalid_changes = [
        {"field_columns": 5},
        {"label_placement": "floating"},
        {"field_layout": "free"},
        {"field_columns": 3, "field_layout": "columns"},
    ]
    for changes in invalid_changes:
        payload = _draft()
        group = payload["definition"]["sections"][0]["groups"][0]
        group.update({"field_layout": "rows", "field_columns": 2, **changes})
        response = _admin(client, admin_headers, "post", BASE, json=payload)
        assert response.status_code == 422, response.get_json()
    for width in (0, 3, 5, True, 1.5, "2", None):
        payload = _draft()
        group = payload["definition"]["sections"][0]["groups"][0]
        group.update(field_layout="rows", field_columns=2)
        group["fields"][0]["cell_span"] = width
        response = _admin(client, admin_headers, "post", BASE, json=payload)
        assert response.status_code == 422, (width, response.get_json())
    payload = _draft()
    payload["definition"]["sections"][0]["groups"][0]["fields"][0]["new_line"] = "yes"
    assert _admin(client, admin_headers, "post", BASE, json=payload).status_code == 422


def test_routes_require_admin(client, auth_headers):
    assert client.get(BASE, headers={}).status_code == 401
    response = client.get(BASE, headers=auth_headers)
    assert response.status_code == 403
    assert response.get_json()["error"] == "Forbidden"


def test_label_only_components_publish_without_answer_keys(client, admin_headers):
    payload = _draft()
    group = payload["definition"]["sections"][0]["groups"][0]
    label = group["fields"][0]
    label.update(type="label", key="", label="Building information")
    group["fields"] = [label]
    created = _create(client, admin_headers, payload)
    response = _admin(client, admin_headers, "post", f"{BASE}/{created['id']}/publish",
                      json={"version": created["version"]})
    assert response.status_code == 200, response.get_json()
    saved = response.get_json()["data"]["definition"]["sections"][0]["groups"][0]["fields"][0]
    assert saved["type"] == "label"
    assert saved["label"] == "Building information"
    assert saved["key"] == ""

    label["label"] = " "
    empty = _create(client, admin_headers, payload)
    rejected = _admin(client, admin_headers, "post", f"{BASE}/{empty['id']}/publish",
                      json={"version": empty["version"]})
    assert rejected.status_code == 422, rejected.get_json()
    assert "Label text is required" in str(rejected.get_json())


def test_labels_cannot_own_answers_or_control_other_fields(client, admin_headers):
    for changes in (
        {"key": "caption"},
        {"required": True},
        {"source": {"entity": "account", "attribute": "name"}},
        {"options": [{"id": _id(), "value": "x", "label": "X"}]},
    ):
        payload = _draft()
        label = payload["definition"]["sections"][0]["groups"][0]["fields"][0]
        label.update({"type": "label", "key": "", **changes})
        del payload["definition"]["sections"][0]["groups"][0]["fields"][1]["show_when"]
        response = _admin(client, admin_headers, "post", BASE, json=payload)
        assert response.status_code == 422, response.get_json()

    payload = _draft()
    label = payload["definition"]["sections"][0]["groups"][0]["fields"][0]
    label.update(type="label", key="", label="Caption")
    response = _admin(client, admin_headers, "post", BASE, json=payload)
    assert response.status_code == 422, response.get_json()
    assert "Labels cannot control visibility." in str(response.get_json())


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


def test_publish_readiness_reports_targets_without_publishing(client, admin_headers, db):
    payload = _draft()
    field = payload["definition"]["sections"][0]["groups"][0]["fields"][0]
    field["key"] = ""
    field["label"] = ""
    component = _create(client, admin_headers, payload)

    response = _admin(
        client,
        admin_headers,
        "post",
        f"{BASE}/{component['id']}/publish-readiness",
        json={"version": component["version"]},
    )
    assert response.status_code == 200
    result = response.get_json()["data"]
    assert result["ready"] is False
    key_issue = next(issue for issue in result["issues"] if issue["path"].endswith(".key"))
    assert key_issue == {
        "path": "sections.0.groups.0.fields.0.key",
        "message": "A data key is required before publishing.",
        "target_id": field["id"],
        "target_label": "Field: Untitled",
    }
    assert db.session.query(models.CoverageBuilderRewriteVersion).count() == 0

    stale = _admin(
        client,
        admin_headers,
        "post",
        f"{BASE}/{component['id']}/publish-readiness",
        json={"version": component["version"] + 1},
    )
    assert stale.status_code == 409
    assert stale.get_json()["details"] == {
        "current_version": component["version"],
        "provided_version": component["version"] + 1,
    }


def test_publish_readiness_accepts_a_valid_unpublished_draft(client, admin_headers):
    component = _create(client, admin_headers)
    response = _admin(
        client,
        admin_headers,
        "post",
        f"{BASE}/{component['id']}/publish-readiness",
        json={"version": component["version"]},
    )
    assert response.status_code == 200
    assert response.get_json()["data"] == {"ready": True, "issues": []}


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


def _table_spacer():
    return {
        "id": _id(), "type": "spacer", "key": "", "label": "", "required": False,
        "included_checkbox": False, "inputs": [], "na_column_ids": [], "option_overrides": [],
    }


def test_table_spacers_and_per_row_checkboxes_roundtrip_and_publish(client, admin_headers):
    payload = _table_draft()
    table = _table(payload)
    table["rows"][0]["included_checkbox"] = False
    table["rows"][1]["included_checkbox"] = True
    table["rows"].insert(1, _table_spacer())
    table["rows"].append(_table_spacer())
    component = _create(client, admin_headers, payload)
    saved = _table(component)
    assert [row["type"] for row in saved["rows"]] == ["coverage", "spacer", "coverage", "spacer"]
    assert [row["included_checkbox"] for row in saved["rows"]] == [False, False, True, False]
    published = _publish(client, admin_headers, component)
    assert published.status_code == 200, published.get_json()
    snapshot = _admin(client, admin_headers, "get", f"{BASE}/{component['id']}/versions/1")
    assert _table(snapshot.get_json()["data"]) == saved


def test_table_spacers_reject_answer_settings_and_row_checkboxes_require_booleans(client, admin_headers):
    invalid_settings = [
        {"key": "gap"}, {"label": "Gap"}, {"required": True}, {"included_checkbox": True},
        {"na_column_ids": [_id()]},
        {"show_when": {"field_id": _id(), "operator": "truthy"}},
    ]
    for settings in invalid_settings:
        payload = _table_draft()
        _table(payload)["rows"].append({**_table_spacer(), **settings})
        response = _admin(client, admin_headers, "post", BASE, json=payload)
        assert response.status_code == 422, (settings, response.get_json())
    for value in ["true", 1, None]:
        payload = _table_draft()
        _table(payload)["rows"][0]["included_checkbox"] = value
        response = _admin(client, admin_headers, "post", BASE, json=payload)
        assert response.status_code == 422, response.get_json()


def test_table_publication_uses_actual_row_checkboxes_and_requires_a_coverage_row(client, admin_headers):
    payload = _table_draft()
    table = _table(payload)
    table["included_column"] = False
    table["columns"] = []
    table["rows"] = [{
        **_table_spacer(), "type": "coverage", "key": "optional", "label": "Optional",
        "included_checkbox": True,
    }]
    component = _create(client, admin_headers, payload)
    assert _publish(client, admin_headers, component).status_code == 200

    table["included_label"] = ""
    component = _create(client, admin_headers, payload)
    assert _publish(client, admin_headers, component).status_code == 422

    table["included_column"] = True
    table["included_label"] = "Included"
    table["rows"][0]["included_checkbox"] = False
    component = _create(client, admin_headers, payload)
    assert _publish(client, admin_headers, component).status_code == 422

    payload = _table_draft()
    _table(payload)["rows"] = [_table_spacer()]
    component = _create(client, admin_headers, payload)
    assert _publish(client, admin_headers, component).status_code == 422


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


def _groups(payload):
    return payload["definition"]["sections"][0]["groups"]


def _spacer():
    return _field("", "", "spacer")


def _controls_draft():
    """A draft using checkbox groups, blank rows, units, row inputs, spans, field columns and repeats."""
    payload = _table_draft()
    building, coverages = _groups(payload)
    features = _field(
        "features",
        "Features",
        "checkbox_group",
        options=[_option("alarm"), _option("sprinkler")],
        radio_layout="vertical",
        column=2,
    )
    building["field_columns"] = 2
    building["fields"] += [
        features,
        _spacer(),
        _field("finished_area", "Finished area", "number", unit="sq ft", label_display="hidden_full_width"),
        _field(
            "alarm_company",
            "Alarm company",
            "text",
            show_when={"field_id": features["id"], "operator": "contains", "value": "alarm"},
        ),
    ]
    coverages["table"]["included_position"] = "left"
    coverages["table"]["rows"][0]["inputs"] = [
        {"id": _id(), "key": "area", "label": "Area", "type": "number", "unit": "sq ft"}
    ]
    year, make, driver = _field("year", "Year", "number"), _field("make", "Make", "text"), _field(
        "driver", "Driver", "member"
    )
    _groups(payload).append({
        "id": _id(),
        "title": "Vehicles",
        "column": 1,
        "span": True,
        "kind": "repeat",
        "repeat": {
            "key": "vehicles",
            "item_label": "Vehicle",
            "min_items": 1,
            "max_items": 4,
            "layout": "stacked",
            "title_field_ids": [year["id"], make["id"]],
        },
        "fields": [
            year,
            make,
            driver,
            _field(
                "driver_birth_date",
                "Driver date of birth",
                "date",
                source={"entity": "member", "attribute": "date_of_birth", "picker_field_id": driver["id"]},
            ),
            _field("winter_tires", "Winter tires", "checkbox", show_when={"field_id": year["id"], "operator": "truthy"}),
            # Repeating item keys are scoped to the item, so a top-level key may be reused.
            _field(
                "building_included",
                "Garaged at the building",
                "checkbox",
                show_when={"field_id": building["fields"][0]["id"], "operator": "truthy"},
            ),
        ],
    })
    return payload


def test_layout_controls_save_defaults_and_publish(client, admin_headers):
    legacy = _create(client, admin_headers, _table_draft())
    building, coverages = _groups(legacy)
    assert building["span"] is False and building["field_columns"] == 1 and "repeat" not in building
    assert building["fields"][0]["label_display"] == "visible"
    assert building["fields"][0]["column"] == 1 and building["fields"][0]["unit"] == ""
    assert building["fields"][0]["use_grouping"] is False
    assert coverages["table"]["columns"][0]["use_grouping"] is False
    assert coverages["table"]["included_position"] == "right"
    assert coverages["table"]["rows"][0]["inputs"] == []

    defaults_payload = _controls_draft()
    _groups(defaults_payload)[1]["table"]["columns"][0]["type"] = "number"
    defaults = _create(client, admin_headers, defaults_payload)
    default_building, default_coverages, _ = _groups(defaults)
    assert default_building["fields"][4]["use_grouping"] is False
    assert default_coverages["table"]["columns"][0]["use_grouping"] is False
    assert default_coverages["table"]["rows"][0]["inputs"][0]["use_grouping"] is False

    controls = _controls_draft()
    controls_groups = _groups(controls)
    controls_groups[0]["fields"][4]["use_grouping"] = True
    controls_groups[1]["table"]["columns"][0]["type"] = "number"
    controls_groups[1]["table"]["columns"][0]["use_grouping"] = True
    controls_groups[1]["table"]["rows"][0]["inputs"][0]["use_grouping"] = True
    component = _create(client, admin_headers, controls)
    building, coverages, vehicles = _groups(component)
    assert building["fields"][2]["type"] == "checkbox_group" and building["fields"][2]["column"] == 2
    assert building["fields"][4]["unit"] == "sq ft"
    assert building["fields"][4]["use_grouping"] is True
    assert building["fields"][4]["label_display"] == "hidden_full_width"
    assert coverages["table"]["columns"][0]["use_grouping"] is True
    assert coverages["table"]["rows"][0]["inputs"][0]["unit"] == "sq ft"
    assert coverages["table"]["rows"][0]["inputs"][0]["use_grouping"] is True
    assert vehicles["span"] is True and vehicles["repeat"]["key"] == "vehicles"
    response = _publish(client, admin_headers, component)
    assert response.status_code == 200, response.get_json()


def test_layout_controls_reject_invalid_definitions(client, admin_headers):
    def rejected(mutate, message=None):
        payload = _controls_draft()
        groups = _groups(payload)
        mutate(payload, groups, groups[0]["fields"], groups[1]["table"], groups[2])
        response = _admin(client, admin_headers, "post", BASE, json=payload)
        assert response.status_code == 422, response.get_json()
        if message:
            assert message in str(response.get_json()), response.get_json()

    rejected(lambda p, g, f, t, r: f[3].update(key="gap"), "Blank rows have no data key or label.")
    rejected(lambda p, g, f, t, r: f[3].update(required=True), "Blank rows cannot be required.")
    rejected(lambda p, g, f, t, r: f[0].update(unit="ea"), "Only number inputs show a unit.")
    rejected(lambda p, g, f, t, r: f[4].update(unit="x" * 21))
    rejected(lambda p, g, f, t, r: f[4].update(use_grouping="true"))
    rejected(
        lambda p, g, f, t, r: f[0].update(use_grouping=True),
        "Thousands separators can only be configured for number inputs.",
    )
    rejected(lambda p, g, f, t, r: f[0].update(label_display="collapsed"))
    rejected(lambda p, g, f, t, r: g[0].update(field_columns=1), "Field column exceeds")
    rejected(lambda p, g, f, t, r: g[1].update(field_columns=2), "Coverage tables lay out")
    rejected(lambda p, g, f, t, r: r.update(column=2), "starts in column 1")
    rejected(
        lambda p, g, f, t, r: p["definition"]["sections"][0].update(columns=1)
        or g[1].update(column=1),
        "Only groups in two-column sections can span",
    )
    rejected(lambda p, g, f, t, r: t.update(included_position="middle"))
    rejected(lambda p, g, f, t, r: f[1].update(options=[_option("x")]), "can have options")
    inputs = lambda t: t["rows"][0]["inputs"]  # noqa: E731
    rejected(lambda p, g, f, t, r: inputs(t)[0].update(key="included"), "reserved")
    rejected(lambda p, g, f, t, r: inputs(t)[0].update(key="deductible"), "already used by a column")
    rejected(lambda p, g, f, t, r: inputs(t).append({**inputs(t)[0], "id": _id(), "unit": ""}))
    rejected(lambda p, g, f, t, r: inputs(t)[0].update(type="date"))
    rejected(lambda p, g, f, t, r: inputs(t)[0].update(type="text"), "Only number inputs show a unit.")
    rejected(lambda p, g, f, t, r: inputs(t).extend(
        {"id": _id(), "key": f"extra_{i}", "label": "Extra", "type": "text"} for i in range(3)
    ), "at most 3 extra inputs")
    rejected(lambda p, g, f, t, r: r.pop("repeat"), "needs repeat settings")
    rejected(lambda p, g, f, t, r: g[0].update(repeat=copy.deepcopy(r["repeat"])), "Only repeating groups")
    rejected(lambda p, g, f, t, r: r["repeat"].update(min_items=5), "cannot exceed the maximum")
    rejected(lambda p, g, f, t, r: r["repeat"].update(max_items=26))
    rejected(lambda p, g, f, t, r: r["repeat"].update(layout="grid"))
    rejected(lambda p, g, f, t, r: r["repeat"].update(key="features"), "already used by")
    rejected(lambda p, g, f, t, r: r["fields"][1].update(key="year"), "another field in this repeating group")
    rejected(lambda p, g, f, t, r: r["repeat"].update(title_field_ids=[f[0]["id"]]), "Title fields")
    rejected(lambda p, g, f, t, r: r["repeat"].update(title_field_ids=[r["fields"][2]["id"]]), "Title fields")
    rejected(
        lambda p, g, f, t, r: r["repeat"].update(title_field_ids=[r["fields"][0]["id"]] * 2),
        "each title field once",
    )
    rejected(
        lambda p, g, f, t, r: f[5].update(show_when={"field_id": r["fields"][0]["id"], "operator": "truthy"}),
        "same group",
    )
    rejected(
        lambda p, g, f, t, r: t["rows"][0].update(show_when={"field_id": r["fields"][0]["id"], "operator": "truthy"}),
        "same group",
    )
    rejected(
        lambda p, g, f, t, r: f[5].update(show_when={"field_id": f[3]["id"], "operator": "truthy"}),
        "Blank rows cannot control visibility.",
    )
    rejected(
        lambda p, g, f, t, r: f.append(_field(
            "outside_birth_date",
            "Outside",
            "date",
            source={"entity": "member", "attribute": "date_of_birth", "picker_field_id": r["fields"][2]["id"]},
        )),
        "only fill fields in the same group",
    )
    rejected(
        lambda p, g, f, t, r: f[5]["show_when"].update(operator="equals"),
        "Checkbox group conditions check whether an option is included.",
    )
    rejected(
        lambda p, g, f, t, r: f[1].update(show_when={"field_id": f[0]["id"], "operator": "contains", "value": "x"}),
        "Only checkbox group conditions",
    )
    rejected(lambda p, g, f, t, r: f[5]["show_when"].update(value="pool"), "must match an option value")
    rejected(lambda p, g, f, t, r: f[5]["show_when"].update(value=""), "Choose the option")
    rejected(lambda p, g, f, t, r: f[5]["show_when"].pop("value"), "comparison value is required")


def test_repeat_and_row_input_publish_rules(client, admin_headers):
    def publish_status(mutate):
        payload = _controls_draft()
        groups = _groups(payload)
        mutate(groups[0]["fields"], groups[1]["table"], groups[2])
        response = _admin(client, admin_headers, "post", BASE, json=payload)
        assert response.status_code == 201, response.get_json()
        return _publish(client, admin_headers, response.get_json()["data"])

    def line(repeat, fields=None):
        repeat["repeat"]["layout"] = "line"
        if fields is not None:
            repeat["fields"][:] = fields
            repeat["repeat"]["title_field_ids"] = []

    response = publish_status(lambda f, t, r: line(r, [_field("vin", "VIN", "text"), _field("km", "Km", "number", unit="km")]))
    assert response.status_code == 200, response.get_json()
    response = publish_status(lambda f, t, r: line(r))
    assert response.status_code == 200, response.get_json()
    response = publish_status(lambda f, t, r: line(r, [_field("garage", "Garage", "address")]))
    assert response.status_code == 422 and "Items listed one per line only fit" in str(response.get_json())
    response = publish_status(lambda f, t, r: line(r, [_field(f"f_{i}", "F", "text") for i in range(7)]))
    assert response.status_code == 422 and "at most 6 fields" in str(response.get_json())
    response = publish_status(lambda f, t, r: line(r, [_spacer(), _field("vin", "VIN", "text")]))
    assert response.status_code == 422
    response = publish_status(lambda f, t, r: (r["fields"].__setitem__(slice(None), [_spacer()]),
                                               r["repeat"].update(title_field_ids=[])))
    assert response.status_code == 422 and "Add at least one field to the repeating group" in str(response.get_json())
    response = publish_status(lambda f, t, r: r["repeat"].update(key="", item_label=""))
    assert response.status_code == 422
    response = publish_status(lambda f, t, r: t["rows"][0]["inputs"][0].update(label=""))
    assert response.status_code == 422
    # A row may consist of its extra inputs alone.
    response = publish_status(lambda f, t, r: (
        t.update(included_column=False),
        t["rows"][0].update(na_column_ids=[column["id"] for column in t["columns"]], option_overrides=[]),
        t["rows"][1].update(na_column_ids=[]),
    ))
    assert response.status_code == 200, response.get_json()


def test_published_repeat_and_row_input_identities_cannot_be_reassigned(client, admin_headers):
    component = _create(client, admin_headers, _controls_draft())
    published = _publish(client, admin_headers, component).get_json()["data"]

    current = {"component": published}

    def save_status(mutate):
        definition = copy.deepcopy(published["definition"])
        groups = definition["sections"][0]["groups"]
        mutate(groups[0]["fields"], groups[1]["table"], groups[2])
        response = _save(client, admin_headers, current["component"], definition)
        assert response.status_code in (200, 409), response.get_json()
        if response.status_code == 200:
            current["component"] = response.get_json()["data"]
        return response.status_code

    row_inputs = lambda t: t["rows"][0]["inputs"]  # noqa: E731
    assert save_status(lambda f, t, r: r["repeat"].update(key="cars")) == 409
    assert save_status(lambda f, t, r: r["fields"][1].update(key="model")) == 409
    assert save_status(lambda f, t, r: row_inputs(t)[0].update(key="square_feet")) == 409
    assert save_status(lambda f, t, r: row_inputs(t)[0].update(type="currency", unit="")) == 409
    assert save_status(lambda f, t, r: (f[5].pop("show_when"), f[2].update(type="select"))) == 409
    # Moving a field between a repeating item and the top level changes where its answers live.
    assert save_status(lambda f, t, r: f.append(r["fields"].pop(2))) == 409
    assert save_status(lambda f, t, r: (
        r["fields"][1].update(key="make_old"),
        r["fields"].append(_field("make", "Make", "text")),
    )) == 409
    assert save_status(lambda f, t, r: (
        t["columns"][0].update(key="deductible_old"),
        row_inputs(t).append({"id": _id(), "key": "deductible", "label": "Deductible", "type": "text"}),
    )) == 409
    assert save_status(lambda f, t, r: (
        row_inputs(t)[0].update(key="area_old"),
        t["columns"].append({"id": _id(), "key": "area", "label": "Area", "type": "number", "options": []}),
    )) == 409
    # Another row's inputs and a top-level field may reuse the key.
    assert save_status(lambda f, t, r: (
        t["rows"][1]["inputs"].append({"id": _id(), "key": "area", "label": "Area", "type": "number"}),
        f.append(_field("make", "Make", "text")),
    )) == 200
    # Blank rows hold no answers, so a published blank row may become a field.
    assert save_status(lambda f, t, r: f[3].update(key="gap_filler", label="Now a field", type="text")) == 200
    assert save_status(lambda f, t, r: (
        r["repeat"].update(item_label="Car", min_items=0, layout="line", title_field_ids=[]),
        r["fields"][3].update(label="Birth date"),
    )) == 200
