import copy
import uuid

import pytest

import models


@pytest.fixture
def client(compat_asgi_client):
    return compat_asgi_client


PAGES = "/api/coverage-builder-rewrite/pages"
COMPONENTS = "/api/coverage-builder-rewrite/components"


def _id():
    return str(uuid.uuid4())


def _component_payload(name="Dwelling"):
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
                                    "type": "currency",
                                    "required": False,
                                    "checkbox_label_position": "left",
                                    "options": [],
                                }
                            ],
                        }
                    ],
                }
            ],
        },
    }


def _publish_component(client, admin_headers, name="Dwelling"):
    created = client.post(COMPONENTS, headers=admin_headers, json=_component_payload(name))
    assert created.status_code == 201, created.get_json()
    component = created.get_json()["data"]
    published = client.post(
        f"{COMPONENTS}/{component['id']}/publish",
        headers=admin_headers,
        json={"version": component["version"]},
    )
    assert published.status_code == 200, published.get_json()
    return published.get_json()["data"]


def _republish_component(client, admin_headers, component, section_title):
    definition = copy.deepcopy(component["definition"])
    definition["sections"][0]["title"] = section_title
    saved = client.put(
        f"{COMPONENTS}/{component['id']}",
        headers=admin_headers,
        json={
            "version": component["version"],
            "name": component["name"],
            "description": component["description"],
            "definition": definition,
        },
    )
    assert saved.status_code == 200, saved.get_json()
    saved = saved.get_json()["data"]
    published = client.post(
        f"{COMPONENTS}/{component['id']}/publish",
        headers=admin_headers,
        json={"version": saved["version"]},
    )
    assert published.status_code == 200, published.get_json()
    return published.get_json()["data"]


def _placement(component, key, *, version=None):
    return {
        "id": _id(),
        "key": key,
        "component_id": component["id"],
        "version": version or component["published_version"],
    }


def _definition(placements):
    return {"schema_version": 1, "components": placements}


def _page_payload(placements, *, name="Dwelling page", kind="standard"):
    return {
        "name": name,
        "description": "Rewrite-only page",
        "kind": kind,
        "definition": _definition(placements),
    }


def _create_page(client, admin_headers, placements, **kwargs):
    response = client.post(
        PAGES, headers=admin_headers, json=_page_payload(placements, **kwargs)
    )
    assert response.status_code == 201, response.get_json()
    return response.get_json()["data"]


def _save_page(client, admin_headers, page, **changes):
    body = {
        "version": page["version"],
        "name": page["name"],
        "description": page["description"],
        "kind": page["kind"],
        "definition": page["definition"],
        **changes,
    }
    return client.put(f"{PAGES}/{page['id']}", headers=admin_headers, json=body)


def _publish_page(client, admin_headers, page):
    return client.post(
        f"{PAGES}/{page['id']}/publish",
        headers=admin_headers,
        json={"version": page["version"]},
    )


def test_page_routes_require_admin(client, auth_headers):
    assert client.get(PAGES, headers={}).status_code == 401
    for method, path in (
        ("get", PAGES),
        ("post", PAGES),
        ("get", f"{PAGES}/1"),
        ("put", f"{PAGES}/1"),
        ("post", f"{PAGES}/1/publish"),
        ("get", f"{PAGES}/1/versions/1"),
    ):
        response = getattr(client, method)(path, headers=auth_headers)
        assert response.status_code == 403, (method, path)
        assert response.get_json()["error"] == "Forbidden"


def test_page_draft_create_list_and_read_are_isolated(client, admin_headers, db):
    component = _publish_component(client, admin_headers)
    versions_before = db.session.query(models.CoverageBuilderRewriteVersion).count()
    page = _create_page(client, admin_headers, [_placement(component, "dwelling")])
    assert page["version"] == 1
    assert page["published_version"] == 0
    assert page["kind"] == "standard"
    assert page["has_unpublished_changes"] is True
    assert page["placement_count"] == 1
    assert page["versions"] == []
    resolved = page["components"][0]
    assert resolved["placement_id"] == page["definition"]["components"][0]["id"]
    assert resolved["name"] == "Dwelling"
    assert (resolved["version"], resolved["latest_version"]) == (1, 1)
    assert resolved["update_available"] is False
    assert resolved["definition"] == component["definition"]

    listed = client.get(PAGES, headers=admin_headers).get_json()["data"]
    assert [row["id"] for row in listed] == [page["id"]]
    assert listed[0]["placement_count"] == 1
    assert "definition" not in listed[0] and "components" not in listed[0]
    loaded = client.get(f"{PAGES}/{page['id']}", headers=admin_headers).get_json()["data"]
    assert loaded["definition"] == page["definition"]
    assert db.session.query(models.CoverageBuilderRewritePageVersion).count() == 0
    assert db.session.query(models.CoverageBuilderRewriteVersion).count() == versions_before
    assert db.session.query(models.FormComponent).count() == 0


def test_page_draft_may_be_empty_but_cannot_be_published_empty(client, admin_headers, db):
    page = _create_page(client, admin_headers, [])
    assert page["placement_count"] == 0 and page["components"] == []
    response = _publish_page(client, admin_headers, page)
    assert response.status_code == 422
    assert response.get_json()["details"] == {
        "definition": {"components": ["Add at least one component before publishing."]}
    }
    assert db.session.query(models.CoverageBuilderRewritePageVersion).count() == 0


def test_page_schema_rejects_unknown_malformed_and_duplicate_data(client, admin_headers):
    first = _publish_component(client, admin_headers, "First")
    second = _publish_component(client, admin_headers, "Second")

    def rejected(mutate):
        payload = _page_payload([_placement(first, "first"), _placement(second, "second")])
        mutate(payload)
        response = client.post(PAGES, headers=admin_headers, json=payload)
        assert response.status_code == 422, response.get_json()

    rejected(lambda payload: payload.update(unexpected=True))
    rejected(lambda payload: payload["definition"].update(unexpected=True))
    rejected(lambda payload: payload["definition"]["components"][0].update(unexpected=True))
    rejected(lambda payload: payload.update(kind="optional"))
    rejected(lambda payload: payload.update(name="   "))
    rejected(lambda payload: payload.update(name="x" * 201))
    rejected(lambda payload: payload["definition"].update(schema_version=2))
    rejected(lambda payload: payload["definition"]["components"][0].update(id="not-a-uuid"))
    rejected(lambda payload: payload["definition"]["components"][0].update(id=_id().upper()))
    rejected(
        lambda payload: payload["definition"]["components"][1].update(
            id=payload["definition"]["components"][0]["id"]
        )
    )
    rejected(lambda payload: payload["definition"]["components"][0].update(key=""))
    rejected(lambda payload: payload["definition"]["components"][0].update(key="Dwelling"))
    rejected(lambda payload: payload["definition"]["components"][0].update(key="1st"))
    rejected(lambda payload: payload["definition"]["components"][0].update(key=" first"))
    rejected(
        lambda payload: payload["definition"]["components"][1].update(
            key=payload["definition"]["components"][0]["key"]
        )
    )
    rejected(
        lambda payload: payload["definition"]["components"][1].update(
            component_id=payload["definition"]["components"][0]["component_id"]
        )
    )
    rejected(lambda payload: payload["definition"]["components"][0].update(component_id="1"))
    rejected(lambda payload: payload["definition"]["components"][0].update(component_id=True))
    rejected(lambda payload: payload["definition"]["components"][0].update(version=0))
    rejected(lambda payload: payload["definition"]["components"][0].update(version=1.5))
    assert client.post(PAGES, headers=admin_headers, json=[]).status_code == 422


def test_page_schema_limits_the_number_of_placements(client, admin_headers):
    placements = [
        {"id": _id(), "key": f"item_{index}", "component_id": index + 1, "version": 1}
        for index in range(51)
    ]
    response = client.post(PAGES, headers=admin_headers, json=_page_payload(placements))
    assert response.status_code == 422
    assert response.get_json()["details"] == {
        "definition": {"components": ["A page may contain at most 50 components."]}
    }


def test_pins_must_reference_published_component_versions(client, admin_headers, db):
    published = _publish_component(client, admin_headers)
    draft_only = client.post(
        COMPONENTS, headers=admin_headers, json=_component_payload("Never published")
    ).get_json()["data"]

    def attempt(placement):
        response = client.post(PAGES, headers=admin_headers, json=_page_payload([placement]))
        assert response.status_code == 422, response.get_json()
        assert list(response.get_json()["details"]) == [placement["id"]]
        return response.get_json()["details"][placement["id"]]

    assert "version 1 is not published" in attempt(
        {"id": _id(), "key": "draft", "component_id": draft_only["id"], "version": 1}
    )
    assert "version 2 is not published" in attempt(_placement(published, "future", version=2))
    assert "is not published" in attempt(
        {"id": _id(), "key": "missing", "component_id": 999999, "version": 1}
    )
    assert db.session.query(models.CoverageBuilderRewritePage).count() == 0

    page = _create_page(client, admin_headers, [_placement(published, "dwelling")])
    response = _save_page(
        client,
        admin_headers,
        page,
        definition=_definition([_placement(published, "dwelling", version=7)]),
    )
    assert response.status_code == 422


def test_publish_freezes_the_snapshot_and_new_saves_do_not_change_it(client, admin_headers):
    component = _publish_component(client, admin_headers)
    created = _create_page(client, admin_headers, [_placement(component, "dwelling")])
    published = _publish_page(client, admin_headers, created)
    assert published.status_code == 200, published.get_json()
    first = published.get_json()["data"]
    assert first["published_version"] == 1
    assert first["has_unpublished_changes"] is False
    assert [version["number"] for version in first["versions"]] == [1]

    again = _publish_page(client, admin_headers, first)
    assert again.status_code == 409
    assert "no unpublished changes" in again.get_json()["message"]

    saved = _save_page(client, admin_headers, first, name="Dwelling page v2")
    assert saved.status_code == 200, saved.get_json()
    assert saved.get_json()["data"]["has_unpublished_changes"] is True

    snapshot = client.get(f"{PAGES}/{created['id']}/versions/1", headers=admin_headers)
    assert snapshot.status_code == 200
    data = snapshot.get_json()["data"]
    assert data["name"] == "Dwelling page"
    assert data["kind"] == "standard"
    assert data["definition"] == created["definition"]
    assert data["components"][0]["definition"] == component["definition"]


def test_publishing_a_newer_component_never_changes_a_page(client, admin_headers):
    component = _publish_component(client, admin_headers)
    page = _create_page(client, admin_headers, [_placement(component, "dwelling")])
    page = _publish_page(client, admin_headers, page).get_json()["data"]
    assert page["components"][0]["update_available"] is False

    component = _republish_component(client, admin_headers, component, "Updated details")
    assert component["published_version"] == 2

    loaded = client.get(f"{PAGES}/{page['id']}", headers=admin_headers).get_json()["data"]
    resolved = loaded["components"][0]
    assert (resolved["version"], resolved["latest_version"], resolved["update_available"]) == (
        1,
        2,
        True,
    )
    assert resolved["definition"]["sections"][0]["title"] == "Details"
    assert loaded["has_unpublished_changes"] is False
    snapshot = client.get(f"{PAGES}/{page['id']}/versions/1", headers=admin_headers)
    assert snapshot.get_json()["data"]["definition"]["components"][0]["version"] == 1
    assert snapshot.get_json()["data"]["components"][0]["update_available"] is True

    moved = [{**loaded["definition"]["components"][0], "version": 2}]
    saved = _save_page(client, admin_headers, loaded, definition=_definition(moved))
    assert saved.status_code == 200, saved.get_json()
    data = saved.get_json()["data"]
    assert (data["components"][0]["version"], data["components"][0]["update_available"]) == (
        2,
        False,
    )
    assert data["components"][0]["definition"]["sections"][0]["title"] == "Updated details"
    assert data["has_unpublished_changes"] is True


def test_published_placement_identity_is_immutable(client, admin_headers):
    dwelling = _publish_component(client, admin_headers, "Dwelling")
    liability = _publish_component(client, admin_headers, "Liability")
    placement = _placement(dwelling, "dwelling")
    page = _create_page(client, admin_headers, [placement])
    assert page["published_placements"] == []
    page = _publish_page(client, admin_headers, page).get_json()["data"]
    assert page["published_placements"] == [
        {"id": placement["id"], "key": "dwelling", "component_id": dwelling["id"]}
    ]

    response = _save_page(
        client, admin_headers, page, definition=_definition([{**placement, "key": "building"}])
    )
    assert response.status_code == 409
    assert list(response.get_json()["details"]) == [placement["id"]]

    repointed = {**placement, "component_id": liability["id"], "version": 1}
    response = _save_page(client, admin_headers, page, definition=_definition([repointed]))
    assert response.status_code == 409
    assert list(response.get_json()["details"]) == [placement["id"]]

    reused = _placement(liability, "dwelling")
    response = _save_page(client, admin_headers, page, definition=_definition([reused]))
    assert response.status_code == 409
    assert list(response.get_json()["details"]) == [reused["id"]]

    added = _placement(liability, "liability")
    saved = _save_page(client, admin_headers, page, definition=_definition([placement, added]))
    assert saved.status_code == 200, saved.get_json()

    page = saved.get_json()["data"]
    removed = _save_page(client, admin_headers, page, definition=_definition([added]))
    assert removed.status_code == 200, removed.get_json()
    page = _publish_page(client, admin_headers, removed.get_json()["data"]).get_json()["data"]
    assert page["published_version"] == 2
    assert page["published_placements"] == [
        {"id": placement["id"], "key": "dwelling", "component_id": dwelling["id"]},
        {"id": added["id"], "key": "liability", "component_id": liability["id"]},
    ]
    loaded = client.get(f"{PAGES}/{page['id']}", headers=admin_headers).get_json()["data"]
    assert loaded["published_placements"] == page["published_placements"]
    listed = client.get(PAGES, headers=admin_headers).get_json()["data"]
    assert "published_placements" not in listed[0]

    # The key stays reserved for the placement that held it in an earlier published version.
    response = _save_page(
        client,
        admin_headers,
        page,
        definition=_definition([added, _placement(dwelling, "dwelling")]),
    )
    assert response.status_code == 409


def test_kind_is_editable_until_first_publish_then_immutable(client, admin_headers):
    component = _publish_component(client, admin_headers)
    page = _create_page(client, admin_headers, [_placement(component, "dwelling")])
    assert page["kind"] == "standard"

    changed = _save_page(client, admin_headers, page, kind="specialty")
    assert changed.status_code == 200, changed.get_json()
    page = changed.get_json()["data"]
    assert page["kind"] == "specialty"

    page = _publish_page(client, admin_headers, page).get_json()["data"]
    response = _save_page(client, admin_headers, page, kind="standard")
    assert response.status_code == 409
    assert response.get_json()["details"] == {"kind": "specialty"}
    snapshot = client.get(f"{PAGES}/{page['id']}/versions/1", headers=admin_headers)
    assert snapshot.get_json()["data"]["kind"] == "specialty"


def test_stale_page_saves_and_publishes_return_conflicts_without_overwriting(
    client, admin_headers
):
    component = _publish_component(client, admin_headers)
    page = _create_page(client, admin_headers, [_placement(component, "dwelling")])
    first = _save_page(client, admin_headers, page, name="First saved name")
    assert first.status_code == 200
    stale = _save_page(client, admin_headers, page, name="Stale name")
    assert stale.status_code == 409
    assert stale.get_json()["error"] == "Version conflict"
    assert stale.get_json()["details"] == {"current_version": 2, "provided_version": 1}
    stale_publish = _publish_page(client, admin_headers, page)
    assert stale_publish.status_code == 409
    loaded = client.get(f"{PAGES}/{page['id']}", headers=admin_headers).get_json()["data"]
    assert loaded["name"] == "First saved name"


def test_missing_pages_and_versions_are_not_found_and_versions_are_immutable(
    client, admin_headers
):
    component = _publish_component(client, admin_headers)
    page = _create_page(client, admin_headers, [_placement(component, "dwelling")])
    assert client.get(f"{PAGES}/999999", headers=admin_headers).status_code == 404
    assert _save_page(client, admin_headers, {**page, "id": 999999}).status_code == 404
    assert _publish_page(client, admin_headers, {**page, "id": 999999}).status_code == 404
    path = f"{PAGES}/{page['id']}/versions/1"
    assert client.get(path, headers=admin_headers).status_code == 404
    assert client.put(path, headers=admin_headers, json={}).status_code == 405
    assert client.delete(path, headers=admin_headers).status_code == 405


def test_resolution_skips_pins_whose_component_no_longer_exists(client, admin_headers, db):
    component = _publish_component(client, admin_headers)
    page = _create_page(client, admin_headers, [_placement(component, "dwelling")])
    db.session.query(models.CoverageBuilderRewriteComponent).filter_by(
        id=component["id"]
    ).delete()
    db.session.commit()

    loaded = client.get(f"{PAGES}/{page['id']}", headers=admin_headers)
    assert loaded.status_code == 200
    assert loaded.get_json()["data"]["components"] == []
    assert _publish_page(client, admin_headers, page).status_code == 422
