"""Persistence and publication rules for Coverage Builder Rewrite forms.

A form is an ordered list of regular page placements plus the specialty pages it
offers. Each placement pins one published page version, so publishing a newer page
never changes a form.
"""

from copy import deepcopy
from datetime import UTC, datetime

from sqlalchemy import select, tuple_
from sqlalchemy.exc import SQLAlchemyError

import models
from app.extensions import db
from app.schemas.coverage_builder_rewrite_compositions import validate_published_form_definition
from app.schemas.coverage_builder_rewrite_definitions import (
    DISPLAY_FIELD_TYPES,
    validate_condition_value,
)
from app.services.coverage_builder_rewrite import (
    CoverageBuilderRewriteError,
    fingerprint,
    serialize_version_summary,
)
from app.services.coverage_builder_rewrite_pages import published_component_versions
from app.validation import DomainValidationError as ValidationError


def _placements(definition):
    """Every placement: the regular pages in order, then the offered specialty pages."""
    return [*definition["pages"], *definition["specialty_pages"]]


def _published_page_versions(pins):
    """Map (page_id, number) to the published page version row for each pin."""
    if not pins:
        return {}
    version = models.CoverageBuilderRewritePageVersion
    rows = db.session.execute(
        select(version).where(tuple_(version.page_id, version.number).in_(sorted(pins)))
    ).scalars().all()
    return {(row.page_id, row.number): row for row in rows}


def _pinned_pages(definition):
    """The pinned page version rows and the component version rows those pages pin."""
    versions = _published_page_versions(
        {(placement["page_id"], placement["version"]) for placement in _placements(definition)}
    )
    components = published_component_versions(
        {
            (item["component_id"], item["version"])
            for version in versions.values()
            for item in version.definition["components"]
        }
    )
    return versions, components


def validate_pins(definition):
    """Every placement must pin a published page version of the kind its list expects."""
    placements = [
        (placement, "standard") for placement in definition["pages"]
    ] + [(placement, "specialty") for placement in definition["specialty_pages"]]
    found = _published_page_versions(
        {(placement["page_id"], placement["version"]) for placement, _kind in placements}
    )
    errors = {}
    for placement, kind in placements:
        version = found.get((placement["page_id"], placement["version"]))
        if version is None:
            errors[placement["id"]] = (
                f"Page {placement['page_id']} version {placement['version']} is not published."
            )
        elif version.kind != kind:
            errors[placement["id"]] = (
                "This is a specialty page. Offer it under Specialty pages instead."
                if version.kind == "specialty"
                else "This is a regular page. Place it under Pages instead."
            )
    if errors:
        raise CoverageBuilderRewriteError(
            "Every page must pin a published version of the right kind.", 422, details=errors
        )


def _component_fields(component_definition):
    """Fields a page rule may reference: top-level answers, not repeating or display-only fields."""
    return [
        field
        for section in component_definition.get("sections", [])
        for group in section.get("groups", [])
        if group.get("kind", "fields") != "repeat"
        for field in group.get("fields", [])
        if field["type"] not in DISPLAY_FIELD_TYPES
    ]


def validate_page_rules(definition):
    """Validate page rules against fields in earlier regular pinned pages."""
    pages = definition["pages"]
    page_positions = {placement["id"]: index for index, placement in enumerate(pages)}
    page_scopes = {
        placement["id"]: placement.get("scope", "policy")
        for placement in [*pages, *definition["specialty_pages"]]
    }
    versions, components = _pinned_pages(definition)
    errors = {}
    for index, placement in enumerate(pages):
        rule = placement.get("show_when")
        if not rule:
            continue
        source_index = page_positions.get(rule["page_placement_id"])
        if source_index is None or source_index >= index:
            errors[placement["id"]] = "A page may only depend on an earlier regular page."
            continue
        if page_scopes.get(rule["page_placement_id"], "policy") != placement.get("scope", "policy"):
            errors[placement["id"]] = (
                "A page visibility rule must use an earlier page in the same answer scope."
            )
            continue
        source_page = pages[source_index]
        source_version = versions.get((source_page["page_id"], source_page["version"]))
        source_block = next(
            (
                item
                for item in (source_version.definition["components"] if source_version else [])
                if item["id"] == rule["component_placement_id"]
            ),
            None,
        )
        if source_block is None:
            errors[placement["id"]] = (
                "The visibility condition references a component that is not on the earlier page."
            )
            continue
        component = components.get((source_block["component_id"], source_block["version"]))
        source_field = (
            next(
                (
                    field
                    for field in _component_fields(component.definition)
                    if field["id"] == rule["field_id"]
                ),
                None,
            )
            if component
            else None
        )
        if source_field is None:
            errors[placement["id"]] = (
                "The visibility condition references a field that is not on the earlier page."
            )
            continue
        condition_errors = {}
        validate_condition_value(rule, source_field, "show_when", condition_errors)
        if condition_errors:
            errors[placement["id"]] = " ".join(
                message for messages in condition_errors.values() for message in messages
            )
    for placement in definition["specialty_pages"]:
        if placement.get("show_when"):
            errors[placement["id"]] = (
                "Specialty pages are offered manually and cannot have a visibility rule."
            )
    if errors:
        raise CoverageBuilderRewriteError(
            "One or more page visibility rules are invalid.", 422, details=errors
        )


def _join_names(names):
    quoted = [f'"{name}"' for name in names]
    if len(quoted) < 2:
        return "".join(quoted)
    return f"{', '.join(quoted[:-1])} and {quoted[-1]}"


def validate_unique_components(definition):
    """A form may place each component only once, across its regular and specialty pages."""
    versions, components = _pinned_pages(definition)
    holders = {}
    for placement in _placements(definition):
        version = versions.get((placement["page_id"], placement["version"]))
        if version is None:
            continue
        for item in version.definition["components"]:
            holders.setdefault(item["component_id"], []).append((placement["id"], version, item))
    errors = {}
    for component_id, entries in holders.items():
        if len(entries) < 2:
            continue
        for placement_id, _version, item in entries:
            pinned = components.get((component_id, item["version"]))
            name = pinned.name if pinned else f"Component {component_id}"
            others = [
                other_version.name
                for other_id, other_version, _item in entries
                if other_id != placement_id
            ]
            message = f'"{name}" is also on {_join_names(others)}.'
            errors[placement_id] = f"{errors[placement_id]} {message}" if placement_id in errors else message
    if errors:
        raise CoverageBuilderRewriteError(
            "A form can place each component only once.", 422, details=errors
        )


def _placement_bindings(definition):
    """Identity of each placement, including the scope where its answers are stored."""
    return {
        placement["id"]: (
            placement["key"],
            placement["page_id"],
            placement.get("scope", "policy"),
        )
        for placement in _placements(definition)
    }


def _identity_history(form_id):
    """The first published (key, page_id) of every placement id, oldest version first."""
    versions = db.session.execute(
        select(models.CoverageBuilderRewriteFormVersion)
        .where(models.CoverageBuilderRewriteFormVersion.form_id == form_id)
        .order_by(models.CoverageBuilderRewriteFormVersion.number)
    ).scalars().all()
    history = {}
    for version in versions:
        for placement_id, binding in _placement_bindings(version.definition).items():
            history.setdefault(placement_id, binding)
    return history


def published_placements(form_id):
    """Identities that are frozen for good, so editors can lock them and avoid their keys."""
    return [
        {
            "id": placement_id,
            "key": key,
            "page_id": page_id,
            "scope": scope,
        }
        for placement_id, (key, page_id, scope) in _identity_history(form_id).items()
    ]


def validate_identity_history(form_id, definition):
    historical = _identity_history(form_id)
    historical_keys = {}
    for placement_id, (key, _page_id, _scope) in historical.items():
        historical_keys.setdefault(key, placement_id)
    errors = {}
    for placement_id, binding in _placement_bindings(definition).items():
        old_binding = historical.get(placement_id)
        if old_binding is not None and old_binding != binding:
            errors[placement_id] = (
                "A published placement's key, page and scope are immutable. Add a new placement instead."
            )
            continue
        old_id = historical_keys.get(binding[0])
        if old_id is not None and old_id != placement_id:
            errors[placement_id] = (
                "A key used by a published placement cannot be assigned to another placement."
            )
    if errors:
        raise CoverageBuilderRewriteError(
            "Published placement identities cannot be reassigned.", 409, details=errors
        )


def has_unpublished_changes(form):
    latest = (
        db.session.execute(
            select(models.CoverageBuilderRewriteFormVersion).where(
                models.CoverageBuilderRewriteFormVersion.form_id == form.id,
                models.CoverageBuilderRewriteFormVersion.number == form.published_version,
            )
        ).scalar_one_or_none()
        if form.published_version
        else None
    )
    if latest is None:
        return True
    return fingerprint(form.name, form.description, form.definition) != fingerprint(
        latest.name, latest.description, latest.definition
    )


def resolve_pages(definition):
    """Return each placement's pinned page version, its components and any newer version.

    Component definitions are left out on purpose: a form can hold many pages, so the
    editor reads a page's definitions from the page version endpoint when it needs them.
    """
    placements = _placements(definition)
    versions, components = _pinned_pages(definition)
    page = models.CoverageBuilderRewritePage
    latest = {}
    if placements:
        rows = db.session.execute(
            select(page.id, page.published_version).where(
                page.id.in_(sorted({placement["page_id"] for placement in placements}))
            )
        ).all()
        latest = {page_id: published for page_id, published in rows}
    resolved = []
    for placement in placements:
        version = versions.get((placement["page_id"], placement["version"]))
        if version is None:
            continue
        latest_version = max(latest.get(version.page_id, version.number), version.number)
        resolved.append(
            {
                "placement_id": placement["id"],
                "scope": placement.get("scope", "policy"),
                "page_id": version.page_id,
                "name": version.name,
                "kind": version.kind,
                "version": version.number,
                "latest_version": latest_version,
                "update_available": latest_version > version.number,
                "components": [
                    {
                        "component_id": item["component_id"],
                        "name": (
                            components[(item["component_id"], item["version"])].name
                            if (item["component_id"], item["version"]) in components
                            else f"Component {item['component_id']}"
                        ),
                        "version": item["version"],
                    }
                    for item in version.definition["components"]
                ],
            }
        )
    return resolved


def serialize_snapshot(version):
    return {
        **serialize_version_summary(version),
        "description": version.description,
        "definition": deepcopy(version.definition),
        "pages": resolve_pages(version.definition),
    }


def serialize_form(form, *, include_definition=True):
    versions = db.session.execute(
        select(models.CoverageBuilderRewriteFormVersion)
        .where(models.CoverageBuilderRewriteFormVersion.form_id == form.id)
        .order_by(models.CoverageBuilderRewriteFormVersion.number.desc())
    ).scalars().all()
    result = {
        "id": form.id,
        "name": form.name,
        "description": form.description,
        "version": form.version,
        "published_version": form.published_version,
        "has_unpublished_changes": has_unpublished_changes(form),
        "page_count": len(form.definition["pages"]),
        "specialty_count": len(form.definition["specialty_pages"]),
        "updated_at": form.updated_at.isoformat(),
        "updated_by": form.updated_by,
        "versions": [serialize_version_summary(version) for version in versions],
    }
    if include_definition:
        result["definition"] = deepcopy(form.definition)
        result["pages"] = resolve_pages(form.definition)
        result["published_placements"] = published_placements(form.id)
    return result


def list_forms():
    rows = db.session.execute(
        select(models.CoverageBuilderRewriteForm).order_by(
            models.CoverageBuilderRewriteForm.updated_at.desc(),
            models.CoverageBuilderRewriteForm.id.desc(),
        )
    ).scalars().all()
    return [serialize_form(row, include_definition=False) for row in rows]


def get_form(form_id):
    return db.session.get(models.CoverageBuilderRewriteForm, form_id)


def get_published_version(form_id, number):
    return db.session.execute(
        select(models.CoverageBuilderRewriteFormVersion).where(
            models.CoverageBuilderRewriteFormVersion.form_id == form_id,
            models.CoverageBuilderRewriteFormVersion.number == number,
        )
    ).scalar_one_or_none()


def serialize_policy_version(version):
    """Resolve a published form and all pinned page/component definitions for policy use."""
    from app.services import coverage_builder_rewrite_pages as pages_service

    def resolve(placement, kind):
        page_version = pages_service.get_published_version(
            placement["page_id"], placement["version"]
        )
        if page_version is None:
            raise CoverageBuilderRewriteError(
                "A pinned page version in this form is missing.", 409
            )
        components = {
            row["placement_id"]: row
            for row in pages_service.resolve_components(page_version.definition)
        }
        blocks = []
        for component_placement in page_version.definition["components"]:
            component = components.get(component_placement["id"])
            if component is None:
                raise CoverageBuilderRewriteError(
                    "A pinned component version in this form is missing.", 409
                )
            blocks.append({
                "id": component_placement["id"],
                "key": component_placement["key"],
                "title": component["name"],
                "definition": component["definition"],
            })
        return {
            "id": placement["id"],
            "key": placement["key"],
            "scope": placement.get("scope", "policy"),
            "name": page_version.name,
            "kind": kind,
            "show_when": deepcopy(placement.get("show_when")),
            "blocks": blocks,
        }

    return {
        "id": version.form_id,
        "version": version.number,
        "name": version.name,
        "description": version.description,
        "pages": [
            resolve(placement, "standard")
            for placement in version.definition["pages"]
        ],
        "specialty_pages": [
            resolve(placement, "specialty")
            for placement in version.definition["specialty_pages"]
        ],
    }


def create_form(data, operator):
    try:
        validate_pins(data["definition"])
        validate_page_rules(data["definition"])
        form = models.CoverageBuilderRewriteForm(
            name=data["name"].strip(),
            description=data["description"],
            definition=deepcopy(data["definition"]),
            published_version=0,
            created_by=operator,
            updated_by=operator,
        )
        db.session.add(form)
        db.session.commit()
        return form
    except (CoverageBuilderRewriteError, SQLAlchemyError):
        db.session.rollback()
        raise


def _locked_form(form_id):
    form = db.session.execute(
        select(models.CoverageBuilderRewriteForm)
        .where(models.CoverageBuilderRewriteForm.id == form_id)
        .with_for_update()
    ).scalar_one_or_none()
    if form is None:
        raise CoverageBuilderRewriteError("Form not found.", 404)
    return form


def _check_version(form, provided_version):
    if form.version != provided_version:
        raise CoverageBuilderRewriteError(
            "This form changed in another session. Reload the saved draft before continuing.",
            409,
            details={"current_version": form.version, "provided_version": provided_version},
        )


def save_form(form_id, data, operator):
    form = _locked_form(form_id)
    try:
        _check_version(form, data["version"])
        validate_pins(data["definition"])
        validate_page_rules(data["definition"])
        validate_identity_history(form.id, data["definition"])
        form.name = data["name"].strip()
        form.description = data["description"]
        form.definition = deepcopy(data["definition"])
        form.updated_by = operator
        db.session.commit()
        return form
    except (CoverageBuilderRewriteError, SQLAlchemyError):
        db.session.rollback()
        raise


def publish_form(form_id, provided_version, operator):
    form = _locked_form(form_id)
    try:
        _check_version(form, provided_version)
        validate_published_form_definition(form.definition)
        validate_pins(form.definition)
        validate_page_rules(form.definition)
        validate_unique_components(form.definition)
        validate_identity_history(form.id, form.definition)
        if not has_unpublished_changes(form):
            raise CoverageBuilderRewriteError("The saved draft has no unpublished changes.", 409)
        number = form.published_version + 1
        version = models.CoverageBuilderRewriteFormVersion(
            form_id=form.id,
            number=number,
            name=form.name,
            description=form.description,
            definition=deepcopy(form.definition),
            published_by=operator,
            published_at=datetime.now(UTC).replace(tzinfo=None),
        )
        form.published_version = number
        form.updated_by = operator
        db.session.add(version)
        db.session.commit()
        return form
    except (CoverageBuilderRewriteError, ValidationError, SQLAlchemyError):
        db.session.rollback()
        raise
