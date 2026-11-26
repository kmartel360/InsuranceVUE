import uuid

import pytest

import models


@pytest.fixture
def client(compat_asgi_client):
    return compat_asgi_client


FORMS = "/api/coverage-builder-rewrite/forms"
PAGES = "/api/coverage-builder-rewrite/pages"
COMPONENTS = "/api/coverage-builder-rewrite/components"


def _id():
    return str(uuid.uuid4())


def _component_payload(name, *, field_type="currency", options=None):
    return {
        "name": name,
        "description": "",
        "definition": {
            "schema_version": 1,
            "layout": "compact",
            "sections": [
                {
                    "id": _id(),
                    "title": "Details",
                    "columns": 1,
                    "groups": [
                        {
                            "id": _id(),
                            "title": "Main",
                            "column": 1,
                            "fields": [
                                {
                                    "id": _id(),
                                    "key": "limit",
                                    "label": "Limit",
                                    "type": field_type,
                                    "required": False,
                                    "checkbox_label_position": "left",
                                    "options": options or [],
                                }
                            ],
                        }
                    ],
                }
            ],
        },
    }


def _publish_component(
    client, admin_headers, name, *, field_type="currency", options=None, payload=None
):
    created = client.post(
        COMPONENTS,
        headers=admin_headers,
        json=payload or _component_payload(name, field_type=field_type, options=options),
    )
    assert created.status_code == 201, created.get_json()
    component = created.get_json()["data"]
    published = client.post(
        f"{COMPONENTS}/{component['id']}/publish",
        headers=admin_headers,
        json={"version": component["version"]},
    )
    assert published.status_code == 200, published.get_json()
    return published.get_json()["data"]


def _publish_page(client, admin_headers, components, *, name, kind="standard"):
    placements = [
        {
            "id": _id(),
            "key": f"item_{index}",
            "component_id": component["id"],
            "version": component["published_version"],
        }
        for index, component in enumerate(components)
    ]
    created = client.post(
        PAGES,
        headers=admin_headers,
        json={
            "name": name,
            "description": "",
            "kind": kind,
            "definition": {"schema_version": 1, "components": placements},
        },
    )
    assert created.status_code == 201, created.get_json()
    page = created.get_json()["data"]
    published = client.post(
        f"{PAGES}/{page['id']}/publish", headers=admin_headers, json={"version": page["version"]}
    )
    assert published.status_code == 200, published.get_json()
    return published.get_json()["data"]


def _page(client, admin_headers, name, *, kind="standard", field_type="currency", options=None):
    """A published page with a component of its own."""
    component = _publish_component(
        client, admin_headers, f"{name} details", field_type=field_type, options=options
    )
    return _publish_page(client, admin_headers, [component], name=name, kind=kind)


def _republish_page(client, admin_headers, page, *, name):
    saved = client.put(
        f"{PAGES}/{page['id']}",
        headers=admin_headers,
        json={
            "version": page["version"],
            "name": name,
            "description": page["description"],
            "kind": page["kind"],
            "definition": page["definition"],
        },
    )
    assert saved.status_code == 200, saved.get_json()
    saved = saved.get_json()["data"]
    published = client.post(
        f"{PAGES}/{page['id']}/publish", headers=admin_headers, json={"version": saved["version"]}
    )
    assert published.status_code == 200, published.get_json()
    return published.get_json()["data"]


def _placement(page, key, *, version=None):
    return {
        "id": _id(),
        "key": key,
        "page_id": page["id"],
        "version": version or page["published_version"],
    }


def _rule(source_placement, source_page, *, operator="truthy", value=None):
    field = source_page["components"][0]["definition"]["sections"][0]["groups"][0]["fields"][0]
    rule = {
        "page_placement_id": source_placement["id"],
        "component_placement_id": source_page["definition"]["components"][0]["id"],
        "field_id": field["id"],
        "operator": operator,
    }
    if operator in ("equals", "not_equals"):
        rule["value"] = value
    return rule


def _definition(pages=(), specialty=()):
    return {"schema_version": 1, "pages": list(pages), "specialty_pages": list(specialty)}


def _form_payload(pages=(), specialty=(), *, name="Home form"):
    return {
        "name": name,
        "description": "Rewrite-only form",
        "definition": _definition(pages, specialty),
    }


def _create_form(client, admin_headers, pages=(), specialty=(), **kwargs):
    response = client.post(
        FORMS, headers=admin_headers, json=_form_payload(pages, specialty, **kwargs)
    )
    assert response.status_code == 201, response.get_json()
    return response.get_json()["data"]


def _save_form(client, admin_headers, form, **changes):
    body = {
        "version": form["version"],
        "name": form["name"],
        "description": form["description"],
        "definition": form["definition"],
        **changes,
    }
    return client.put(f"{FORMS}/{form['id']}", headers=admin_headers, json=body)


def _publish_form(client, admin_headers, form):
    return client.post(
        f"{FORMS}/{form['id']}/publish", headers=admin_headers, json={"version": form["version"]}
    )


def test_form_routes_require_admin(client, auth_headers):
    assert client.get(FORMS, headers={}).status_code == 401
    for method, path in (
        ("get", FORMS),
        ("post", FORMS),
        ("get", f"{FORMS}/1"),
        ("put", f"{FORMS}/1"),
        ("post", f"{FORMS}/1/publish"),
        ("get", f"{FORMS}/1/versions/1"),
    ):
        response = getattr(client, method)(path, headers=auth_headers)
        assert response.status_code == 403, (method, path)
        assert response.get_json()["error"] == "Forbidden"


def test_form_draft_create_list_and_read_are_isolated(client, admin_headers, db):
    dwelling = _page(client, admin_headers, "Dwelling")
    water = _page(client, admin_headers, "Water damage", kind="specialty")
    page_versions_before = db.session.query(models.CoverageBuilderRewritePageVersion).count()
    regular = _placement(dwelling, "dwelling")
    offered = _placement(water, "water")

    form = _create_form(client, admin_headers, [regular], [offered], name="  Home form  ")
    assert form["name"] == "Home form"
    assert form["version"] == 1
    assert form["published_version"] == 0
    assert form["has_unpublished_changes"] is True
    assert (form["page_count"], form["specialty_count"]) == (1, 1)
    assert form["versions"] == []
    assert form["published_placements"] == []
    assert [page["placement_id"] for page in form["pages"]] == [regular["id"], offered["id"]]
    resolved = form["pages"][0]
    assert (resolved["page_id"], resolved["name"], resolved["kind"]) == (
        dwelling["id"],
        "Dwelling",
        "standard",
    )
    assert (resolved["version"], resolved["latest_version"]) == (1, 1)
    assert resolved["update_available"] is False
    assert [(c["name"], c["version"]) for c in resolved["components"]] == [("Dwelling details", 1)]
    assert "definition" not in resolved
    assert all("definition" not in component for component in resolved["components"])
    assert form["pages"][1]["kind"] == "specialty"

    second = _create_form(client, admin_headers, [], [], name="Second form")
    listed = client.get(FORMS, headers=admin_headers).get_json()["data"]
    assert [row["id"] for row in listed] == [second["id"], form["id"]]
    assert (listed[1]["page_count"], listed[1]["specialty_count"]) == (1, 1)
    for key in ("definition", "pages", "published_placements"):
        assert key not in listed[1]

    loaded = client.get(f"{FORMS}/{form['id']}", headers=admin_headers).get_json()["data"]
    assert loaded["definition"] == form["definition"]
    assert db.session.query(models.CoverageBuilderRewriteFormVersion).count() == 0
    assert (
        db.session.query(models.CoverageBuilderRewritePageVersion).count() == page_versions_before
    )
    assert db.session.query(models.FormComponent).count() == 0


def test_form_may_be_empty_but_needs_a_regular_page_to_publish(client, admin_headers, db):
    empty = _create_form(client, admin_headers)
    assert empty["page_count"] == 0 and empty["pages"] == []
    water = _page(client, admin_headers, "Water damage", kind="specialty")
    specialty_only = _create_form(
        client, admin_headers, [], [_placement(water, "water")], name="Specialty only"
    )
    for form in (empty, specialty_only):
        response = _publish_form(client, admin_headers, form)
        assert response.status_code == 422
        assert response.get_json()["details"] == {
            "definition": {"pages": ["Add at least one page before publishing."]}
        }
    assert db.session.query(models.CoverageBuilderRewriteFormVersion).count() == 0


def test_form_schema_rejects_unknown_malformed_and_duplicate_data(client, admin_headers):
    first = _page(client, admin_headers, "First")
    second = _page(client, admin_headers, "Second")
    offered = _page(client, admin_headers, "Offered", kind="specialty")

    def rejected(mutate):
        payload = _form_payload(
            [_placement(first, "first"), _placement(second, "second")],
            [_placement(offered, "offered")],
        )
        mutate(payload)
        response = client.post(FORMS, headers=admin_headers, json=payload)
        assert response.status_code == 422, response.get_json()

    def regular(index):
        return lambda payload: payload["definition"]["pages"][index]

    def specialty(payload):
        return payload["definition"]["specialty_pages"][0]

    rejected(lambda payload: payload.update(unexpected=True))
    rejected(lambda payload: payload["definition"].update(unexpected=True))
    rejected(lambda payload: regular(0)(payload).update(unexpected=True))
    rejected(lambda payload: specialty(payload).update(unexpected=True))
    rejected(lambda payload: payload.update(name="   "))
    rejected(lambda payload: payload.update(name="x" * 201))
    rejected(lambda payload: payload.update(description="x" * 2001))
    rejected(lambda payload: payload["definition"].update(schema_version=2))
    rejected(lambda payload: payload["definition"].update(pages="not a list"))
    rejected(lambda payload: payload["definition"].pop("specialty_pages"))
    rejected(lambda payload: regular(0)(payload).update(id="not-a-uuid"))
    rejected(lambda payload: regular(0)(payload).update(id=_id().upper()))
    rejected(lambda payload: regular(1)(payload).update(id=regular(0)(payload)["id"]))
    rejected(lambda payload: specialty(payload).update(id=regular(0)(payload)["id"]))
    rejected(lambda payload: regular(0)(payload).update(key=""))
    rejected(lambda payload: regular(0)(payload).update(key="Dwelling"))
    rejected(lambda payload: regular(0)(payload).update(key="1st"))
    rejected(lambda payload: regular(0)(payload).update(key=" first"))
    rejected(lambda payload: regular(1)(payload).update(key=regular(0)(payload)["key"]))
    rejected(lambda payload: specialty(payload).update(key=regular(0)(payload)["key"]))
    rejected(lambda payload: regular(1)(payload).update(page_id=regular(0)(payload)["page_id"]))
    rejected(lambda payload: specialty(payload).update(page_id=regular(0)(payload)["page_id"]))
    rejected(lambda payload: regular(1)(payload).update(show_when={"unexpected": "field"}))
    rejected(
        lambda payload: regular(1)(payload).update(
            show_when={
                "page_placement_id": regular(0)(payload)["id"],
                "component_placement_id": _id(),
                "field_id": _id(),
                "operator": "contains",
            }
        )
    )
    rejected(lambda payload: regular(0)(payload).update(page_id="1"))
    rejected(lambda payload: regular(0)(payload).update(page_id=True))
    rejected(lambda payload: regular(0)(payload).update(page_id=0))
    rejected(lambda payload: regular(0)(payload).update(version=0))
    rejected(lambda payload: regular(0)(payload).update(version=1.5))
    assert client.post(FORMS, headers=admin_headers, json=[]).status_code == 422


def test_form_schema_limits_the_number_of_placements(client, admin_headers):
    def placements(prefix):
        return [
            {"id": _id(), "key": f"{prefix}_{index}", "page_id": index + 1, "version": 1}
            for index in range(51)
        ]

    response = client.post(FORMS, headers=admin_headers, json=_form_payload(placements("page")))
    assert response.status_code == 422
    assert response.get_json()["details"] == {
        "definition": {"pages": ["A form may contain at most 50 pages."]}
    }
    response = client.post(
        FORMS, headers=admin_headers, json=_form_payload([], placements("specialty"))
    )
    assert response.status_code == 422
    assert response.get_json()["details"] == {
        "definition": {"specialty_pages": ["A form may offer at most 50 specialty pages."]}
    }


def test_regular_page_visibility_rules_reference_typed_fields_on_earlier_pages(
    client, admin_headers
):
    source_page = _page(client, admin_headers, "Location", field_type="checkbox")
    target_page = _page(client, admin_headers, "Flood")
    source = _placement(source_page, "location")
    target = _placement(target_page, "flood")
    target["show_when"] = _rule(source, source_page)

    form = _create_form(client, admin_headers, [source, target])
    assert form["definition"]["pages"][1]["show_when"] == target["show_when"]

    published = _publish_form(client, admin_headers, form)
    assert published.status_code == 200, published.get_json()
    snapshot = client.get(
        f"{FORMS}/{form['id']}/versions/1", headers=admin_headers
    ).get_json()["data"]
    assert snapshot["definition"]["pages"][1]["show_when"] == target["show_when"]


def test_page_visibility_rules_reject_forward_missing_and_mistyped_controllers(
    client, admin_headers
):
    source_page = _page(
        client,
        admin_headers,
        "Location",
        field_type="select",
        options=[{"id": _id(), "label": "Yes", "value": "yes"}],
    )
    target_page = _page(client, admin_headers, "Flood")
    source = _placement(source_page, "location")
    target = _placement(target_page, "flood")

    def rejected(rule, pages=None):
        body = _form_payload(pages or [source, {**target, "show_when": rule}])
        response = client.post(FORMS, headers=admin_headers, json=body)
        assert response.status_code == 422, response.get_json()
        return response.get_json()["details"]

    rule = _rule(source, source_page, operator="equals", value="yes")
    assert rejected({**rule, "page_placement_id": target["id"]})[target["id"]].startswith(
        "A page may only depend"
    )
    assert rejected({**rule, "page_placement_id": _id()})[target["id"]].startswith(
        "A page may only depend"
    )
    assert rejected({**rule, "field_id": _id()})[target["id"]].startswith(
        "The visibility condition references a field"
    )
    assert rejected({**rule, "component_placement_id": _id()})[target["id"]].startswith(
        "The visibility condition references a component"
    )
    assert rejected({**rule, "value": "not-an-option"})[target["id"]] == (
        "Comparison value must match an option value."
    )
    assert rejected({**rule, "value": True})[target["id"]] == (
        "Comparison value must match the controller's select type."
    )


def test_page_rules_use_top_level_answers_and_checkbox_group_includes(client, admin_headers):
    """Repeating and display-only fields never control pages; checkbox groups use includes."""
    payload = _component_payload(
        "Vehicles details",
        field_type="checkbox_group",
        options=[{"id": _id(), "label": "Garage", "value": "garage"}],
    )
    blank = {
        "id": _id(), "key": "", "label": "", "type": "spacer", "required": False,
        "checkbox_label_position": "left", "options": [],
    }
    caption = {**blank, "id": _id(), "type": "label", "label": "Vehicle details"}
    year = {**blank, "id": _id(), "key": "year", "label": "Year", "type": "number"}
    groups = payload["definition"]["sections"][0]["groups"]
    groups[0]["fields"].extend([blank, caption])
    groups.append({
        "id": _id(),
        "title": "Vehicles",
        "column": 1,
        "kind": "repeat",
        "repeat": {
            "key": "vehicles", "item_label": "Vehicle", "min_items": 1, "max_items": 5,
            "layout": "stacked", "title_field_ids": [],
        },
        "fields": [year],
    })
    component = _publish_component(client, admin_headers, "Vehicles details", payload=payload)
    source_page = _publish_page(client, admin_headers, [component], name="Vehicles")
    target_page = _page(client, admin_headers, "Flood")
    source = _placement(source_page, "vehicles")
    target = _placement(target_page, "flood")

    def status(rule):
        body = _form_payload([source, {**target, "show_when": rule}])
        response = client.post(FORMS, headers=admin_headers, json=body)
        return response.status_code, response.get_json()

    rule = {**_rule(source, source_page), "operator": "contains", "value": "garage"}
    assert status(rule)[0] == 201
    assert status({**rule, "operator": "not_contains"})[0] == 201
    code, body = status({**rule, "operator": "truthy"})
    assert code == 422 and "do not use a comparison value" in str(body)
    truthy = {key: value for key, value in rule.items() if key != "value"} | {"operator": "truthy"}
    assert status(truthy)[0] == 201
    code, body = status({**rule, "operator": "equals"})
    assert code == 422 and "check whether an option is included" in str(body)
    for field_id in (blank["id"], caption["id"], year["id"]):
        code, body = status({**truthy, "field_id": field_id})
        assert code == 422 and "references a field" in str(body), body


def test_specialty_pages_cannot_have_visibility_rules(client, admin_headers):
    regular = _page(client, admin_headers, "Location")
    specialty = _page(client, admin_headers, "Water damage", kind="specialty")
    source = _placement(regular, "location")
    offered = _placement(specialty, "water")
    offered["show_when"] = _rule(source, regular)

    response = client.post(
        FORMS, headers=admin_headers, json=_form_payload([source], [offered])
    )
    assert response.status_code == 422
    assert response.get_json()["details"][offered["id"]] == (
        "Specialty pages are offered manually and cannot have a visibility rule."
    )


def test_reordering_a_rule_controller_after_its_dependent_page_is_rejected(
    client, admin_headers
):
    source_page = _page(client, admin_headers, "Location", field_type="checkbox")
    target_page = _page(client, admin_headers, "Flood")
    source = _placement(source_page, "location")
    target = _placement(target_page, "flood")
    target["show_when"] = _rule(source, source_page)
    form = _create_form(client, admin_headers, [source, target])

    reversed_target = dict(form["definition"]["pages"][1])
    reversed_source = dict(form["definition"]["pages"][0])
    response = _save_form(
        client,
        admin_headers,
        form,
        definition=_definition([reversed_target, reversed_source]),
    )
    assert response.status_code == 422
    assert response.get_json()["details"][target["id"]].startswith(
        "A page may only depend"
    )


def test_pins_must_reference_published_page_versions_of_the_right_kind(
    client, admin_headers, db
):
    regular = _page(client, admin_headers, "Regular")
    offered = _page(client, admin_headers, "Offered", kind="specialty")
    component = _publish_component(client, admin_headers, "Unpublished page details")
    draft_only = client.post(
        PAGES,
        headers=admin_headers,
        json={
            "name": "Never published",
            "description": "",
            "kind": "standard",
            "definition": {
                "schema_version": 1,
                "components": [
                    {
                        "id": _id(),
                        "key": "item",
                        "component_id": component["id"],
                        "version": component["published_version"],
                    }
                ],
            },
        },
    ).get_json()["data"]

    def attempt(pages=(), specialty=()):
        response = client.post(FORMS, headers=admin_headers, json=_form_payload(pages, specialty))
        assert response.status_code == 422, response.get_json()
        return response.get_json()["details"]

    draft = {"id": _id(), "key": "draft", "page_id": draft_only["id"], "version": 1}
    details = attempt([draft])
    assert list(details) == [draft["id"]]
    assert "version 1 is not published" in details[draft["id"]]

    future = _placement(regular, "future", version=2)
    assert "version 2 is not published" in attempt([future])[future["id"]]

    missing = {"id": _id(), "key": "missing", "page_id": 999999, "version": 1}
    assert "is not published" in attempt([missing])[missing["id"]]

    in_pages = _placement(offered, "offered")
    assert "specialty page" in attempt([in_pages])[in_pages["id"]]

    in_specialty = _placement(regular, "regular")
    assert "regular page" in attempt([], [in_specialty])[in_specialty["id"]]

    other_regular = _page(client, admin_headers, "Other regular")
    both = _placement(other_regular, "both")
    details = attempt([future], [both])
    assert set(details) == {future["id"], both["id"]}
    assert db.session.query(models.CoverageBuilderRewriteForm).count() == 0

    form = _create_form(client, admin_headers, [_placement(regular, "regular")])
    response = _save_form(
        client,
        admin_headers,
        form,
        definition=_definition([_placement(regular, "regular", version=7)]),
    )
    assert response.status_code == 422


def test_publish_freezes_the_snapshot_and_new_saves_do_not_change_it(client, admin_headers):
    dwelling = _page(client, admin_headers, "Dwelling")
    created = _create_form(client, admin_headers, [_placement(dwelling, "dwelling")])
    published = _publish_form(client, admin_headers, created)
    assert published.status_code == 200, published.get_json()
    first = published.get_json()["data"]
    assert first["published_version"] == 1
    assert first["has_unpublished_changes"] is False
    assert [version["number"] for version in first["versions"]] == [1]

    again = _publish_form(client, admin_headers, first)
    assert again.status_code == 409
    assert "no unpublished changes" in again.get_json()["message"]

    saved = _save_form(client, admin_headers, first, name="Home form v2")
    assert saved.status_code == 200, saved.get_json()
    assert saved.get_json()["data"]["has_unpublished_changes"] is True

    snapshot = client.get(f"{FORMS}/{created['id']}/versions/1", headers=admin_headers)
    assert snapshot.status_code == 200
    data = snapshot.get_json()["data"]
    assert data["name"] == "Home form"
    assert data["definition"] == created["definition"]
    assert [page["name"] for page in data["pages"]] == ["Dwelling"]


def test_page_order_is_saved_and_published_as_given(client, admin_headers):
    names = ("Applicant", "Dwelling", "Liability")
    placements = [
        _placement(_page(client, admin_headers, name), name.lower()) for name in names
    ]
    form = _create_form(client, admin_headers, placements)
    assert [page["name"] for page in form["pages"]] == list(names)

    form = _publish_form(client, admin_headers, form).get_json()["data"]
    reordered = [placements[2], placements[0], placements[1]]
    saved = _save_form(client, admin_headers, form, definition=_definition(reordered))
    assert saved.status_code == 200, saved.get_json()
    data = saved.get_json()["data"]
    assert [page["name"] for page in data["pages"]] == ["Liability", "Applicant", "Dwelling"]
    assert data["has_unpublished_changes"] is True

    data = _publish_form(client, admin_headers, data).get_json()["data"]
    snapshot = client.get(f"{FORMS}/{form['id']}/versions/2", headers=admin_headers)
    assert [page["name"] for page in snapshot.get_json()["data"]["pages"]] == [
        "Liability",
        "Applicant",
        "Dwelling",
    ]
    old = client.get(f"{FORMS}/{form['id']}/versions/1", headers=admin_headers)
    assert [page["name"] for page in old.get_json()["data"]["pages"]] == list(names)


def test_publishing_a_newer_page_never_changes_a_form(client, admin_headers):
    dwelling = _page(client, admin_headers, "Dwelling")
    form = _create_form(client, admin_headers, [_placement(dwelling, "dwelling")])
    form = _publish_form(client, admin_headers, form).get_json()["data"]
    assert form["pages"][0]["update_available"] is False

    dwelling = _republish_page(client, admin_headers, dwelling, name="Dwelling (2026)")
    assert dwelling["published_version"] == 2

    loaded = client.get(f"{FORMS}/{form['id']}", headers=admin_headers).get_json()["data"]
    resolved = loaded["pages"][0]
    assert resolved["name"] == "Dwelling"
    assert (resolved["version"], resolved["latest_version"], resolved["update_available"]) == (
        1,
        2,
        True,
    )
    assert loaded["has_unpublished_changes"] is False
    snapshot = client.get(f"{FORMS}/{form['id']}/versions/1", headers=admin_headers)
    assert snapshot.get_json()["data"]["definition"]["pages"][0]["version"] == 1
    assert snapshot.get_json()["data"]["pages"][0]["update_available"] is True

    moved = [{**loaded["definition"]["pages"][0], "version": 2}]
    saved = _save_form(client, admin_headers, loaded, definition=_definition(moved))
    assert saved.status_code == 200, saved.get_json()
    data = saved.get_json()["data"]
    assert (data["pages"][0]["version"], data["pages"][0]["update_available"]) == (2, False)
    assert data["pages"][0]["name"] == "Dwelling (2026)"
    assert data["has_unpublished_changes"] is True


def test_a_component_can_be_placed_only_once_per_form(client, admin_headers, db):
    shared = _publish_component(client, admin_headers, "Dwelling")
    other = _publish_component(client, admin_headers, "Liability")
    building = _publish_page(client, admin_headers, [shared, other], name="Building")
    roof = _publish_page(client, admin_headers, [shared], name="Roof")
    water = _publish_page(client, admin_headers, [shared], name="Water damage", kind="specialty")
    building_placement = _placement(building, "building")
    roof_placement = _placement(roof, "roof")
    water_placement = _placement(water, "water")

    form = _create_form(
        client,
        admin_headers,
        [building_placement, roof_placement],
        [water_placement],
    )
    assert form["has_unpublished_changes"] is True

    response = _publish_form(client, admin_headers, form)
    assert response.status_code == 422
    assert response.get_json()["details"] == {
        building_placement["id"]: '"Dwelling" is also on "Roof" and "Water damage".',
        roof_placement["id"]: '"Dwelling" is also on "Building" and "Water damage".',
        water_placement["id"]: '"Dwelling" is also on "Building" and "Roof".',
    }
    assert db.session.query(models.CoverageBuilderRewriteFormVersion).count() == 0
    still_draft = client.get(f"{FORMS}/{form['id']}", headers=admin_headers).get_json()["data"]
    assert still_draft["published_version"] == 0

    saved = _save_form(
        client, admin_headers, form, definition=_definition([building_placement])
    )
    assert saved.status_code == 200, saved.get_json()
    published = _publish_form(client, admin_headers, saved.get_json()["data"])
    assert published.status_code == 200, published.get_json()

    # Another form may use the same pages and components.
    other_form = _create_form(
        client, admin_headers, [_placement(building, "building")], name="Another form"
    )
    assert _publish_form(client, admin_headers, other_form).status_code == 200


def test_distinct_components_across_regular_and_specialty_pages_publish(client, admin_headers):
    dwelling = _page(client, admin_headers, "Dwelling")
    water = _page(client, admin_headers, "Water damage", kind="specialty")
    form = _create_form(
        client,
        admin_headers,
        [_placement(dwelling, "dwelling")],
        [_placement(water, "water")],
    )
    published = _publish_form(client, admin_headers, form)
    assert published.status_code == 200, published.get_json()
    assert published.get_json()["data"]["specialty_count"] == 1


def test_published_placement_identity_is_immutable(client, admin_headers):
    dwelling = _page(client, admin_headers, "Dwelling")
    liability = _page(client, admin_headers, "Liability")
    placement = _placement(dwelling, "dwelling")
    form = _create_form(client, admin_headers, [placement])
    assert form["published_placements"] == []
    form = _publish_form(client, admin_headers, form).get_json()["data"]
    assert form["published_placements"] == [
        {"id": placement["id"], "key": "dwelling", "page_id": dwelling["id"], "scope": "policy"}
    ]

    response = _save_form(
        client, admin_headers, form, definition=_definition([{**placement, "key": "building"}])
    )
    assert response.status_code == 409
    assert response.get_json()["error"] == "Version conflict"
    assert list(response.get_json()["details"]) == [placement["id"]]

    repointed = {**placement, "page_id": liability["id"], "version": 1}
    response = _save_form(client, admin_headers, form, definition=_definition([repointed]))
    assert response.status_code == 409
    assert list(response.get_json()["details"]) == [placement["id"]]

    reused = _placement(liability, "dwelling")
    response = _save_form(client, admin_headers, form, definition=_definition([reused]))
    assert response.status_code == 409
    assert list(response.get_json()["details"]) == [reused["id"]]

    added = _placement(liability, "liability")
    saved = _save_form(client, admin_headers, form, definition=_definition([placement, added]))
    assert saved.status_code == 200, saved.get_json()

    form = saved.get_json()["data"]
    removed = _save_form(client, admin_headers, form, definition=_definition([added]))
    assert removed.status_code == 200, removed.get_json()
    form = _publish_form(client, admin_headers, removed.get_json()["data"]).get_json()["data"]
    assert form["published_version"] == 2
    assert form["published_placements"] == [
        {"id": placement["id"], "key": "dwelling", "page_id": dwelling["id"], "scope": "policy"},
        {"id": added["id"], "key": "liability", "page_id": liability["id"], "scope": "policy"},
    ]
    loaded = client.get(f"{FORMS}/{form['id']}", headers=admin_headers).get_json()["data"]
    assert loaded["published_placements"] == form["published_placements"]

    # The key stays reserved for the placement that held it in an earlier published version.
    response = _save_form(
        client,
        admin_headers,
        form,
        definition=_definition([added, _placement(dwelling, "dwelling")]),
    )
    assert response.status_code == 409


def test_specialty_placements_share_the_key_namespace_and_identity_rules(client, admin_headers):
    dwelling = _page(client, admin_headers, "Dwelling")
    water = _page(client, admin_headers, "Water damage", kind="specialty")

    clash = client.post(
        FORMS,
        headers=admin_headers,
        json=_form_payload([_placement(dwelling, "shared")], [_placement(water, "shared")]),
    )
    assert clash.status_code == 422

    offered = _placement(water, "water")
    form = _create_form(client, admin_headers, [_placement(dwelling, "dwelling")], [offered])
    form = _publish_form(client, admin_headers, form).get_json()["data"]
    assert [item["key"] for item in form["published_placements"]] == ["dwelling", "water"]

    changed = _save_form(
        client,
        admin_headers,
        form,
        definition=_definition(form["definition"]["pages"], [{**offered, "key": "flood"}]),
    )
    assert changed.status_code == 409
    assert list(changed.get_json()["details"]) == [offered["id"]]


def test_stale_form_saves_and_publishes_return_conflicts_without_overwriting(
    client, admin_headers
):
    dwelling = _page(client, admin_headers, "Dwelling")
    form = _create_form(client, admin_headers, [_placement(dwelling, "dwelling")])
    first = _save_form(client, admin_headers, form, name="First saved name")
    assert first.status_code == 200
    stale = _save_form(client, admin_headers, form, name="Stale name")
    assert stale.status_code == 409
    assert stale.get_json()["error"] == "Version conflict"
    assert stale.get_json()["details"] == {"current_version": 2, "provided_version": 1}
    stale_publish = _publish_form(client, admin_headers, form)
    assert stale_publish.status_code == 409
    assert stale_publish.get_json()["details"] == {"current_version": 2, "provided_version": 1}
    loaded = client.get(f"{FORMS}/{form['id']}", headers=admin_headers).get_json()["data"]
    assert loaded["name"] == "First saved name"
    assert loaded["published_version"] == 0
    assert (
        client.post(f"{FORMS}/{form['id']}/publish", headers=admin_headers, json={}).status_code
        == 422
    )


def test_missing_forms_and_versions_are_not_found_and_versions_are_immutable(
    client, admin_headers
):
    dwelling = _page(client, admin_headers, "Dwelling")
    form = _create_form(client, admin_headers, [_placement(dwelling, "dwelling")])
    assert client.get(f"{FORMS}/999999", headers=admin_headers).status_code == 404
    assert _save_form(client, admin_headers, {**form, "id": 999999}).status_code == 404
    assert _publish_form(client, admin_headers, {**form, "id": 999999}).status_code == 404
    path = f"{FORMS}/{form['id']}/versions/1"
    assert client.get(path, headers=admin_headers).status_code == 404
    assert client.put(path, headers=admin_headers, json={}).status_code == 405
    assert client.delete(path, headers=admin_headers).status_code == 405


def test_resolution_skips_pins_whose_page_no_longer_exists(client, admin_headers, db):
    dwelling = _page(client, admin_headers, "Dwelling")
    form = _create_form(client, admin_headers, [_placement(dwelling, "dwelling")])
    db.session.query(models.CoverageBuilderRewritePage).filter_by(id=dwelling["id"]).delete()
    db.session.commit()

    loaded = client.get(f"{FORMS}/{form['id']}", headers=admin_headers)
    assert loaded.status_code == 200
    assert loaded.get_json()["data"]["pages"] == []
    assert _publish_form(client, admin_headers, form).status_code == 422
