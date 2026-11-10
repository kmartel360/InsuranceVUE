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
