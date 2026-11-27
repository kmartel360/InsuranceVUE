"""Persistence and publication rules for Coverage Builder Rewrite pages.

A page is an ordered list of placements. Each placement pins one published
component version, so publishing a newer component never changes a page.
"""

import hashlib
import json
from copy import deepcopy
from datetime import UTC, datetime

from sqlalchemy import select, tuple_
from sqlalchemy.exc import SQLAlchemyError

import models
from app.extensions import db
from app.schemas.coverage_builder_rewrite_compositions import validate_published_page_definition
from app.services.coverage_builder_rewrite import (
    CoverageBuilderRewriteError,
    serialize_version_summary,
)
from app.validation import DomainValidationError as ValidationError


def _fingerprint(name, description, kind, definition):
    serialized = json.dumps(
        {"name": name, "description": description, "kind": kind, "definition": definition},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def published_component_versions(pins):
    """Map (component_id, number) to the published component version row for each pin."""
    if not pins:
        return {}
    version = models.CoverageBuilderRewriteVersion
    rows = db.session.execute(
        select(version).where(tuple_(version.component_id, version.number).in_(sorted(pins)))
    ).scalars().all()
    return {(row.component_id, row.number): row for row in rows}


def validate_pins(definition):
    placements = definition["components"]
    found = published_component_versions(
        {(placement["component_id"], placement["version"]) for placement in placements}
    )
    errors = {
        placement["id"]: (
            f"Component {placement['component_id']} version {placement['version']} "
            "is not published."
        )
        for placement in placements
        if (placement["component_id"], placement["version"]) not in found
    }
    if errors:
        raise CoverageBuilderRewriteError(
            "Every component must pin a published version.", 422, details=errors
        )


def _placement_bindings(definition):
    """Identity of each placement: answers are stored under its key for its component."""
    return {
        placement["id"]: (placement["key"], placement["component_id"])
        for placement in definition["components"]
    }


def _identity_history(page_id):
    """The first published (key, component_id) of every placement id, oldest version first."""
    versions = db.session.execute(
        select(models.CoverageBuilderRewritePageVersion)
        .where(models.CoverageBuilderRewritePageVersion.page_id == page_id)
        .order_by(models.CoverageBuilderRewritePageVersion.number)
    ).scalars().all()
    history = {}
    for version in versions:
        for placement_id, binding in _placement_bindings(version.definition).items():
            history.setdefault(placement_id, binding)
    return history


def published_placements(page_id):
    """Identities that are frozen for good, so editors can lock them and avoid their keys."""
    return [
        {"id": placement_id, "key": key, "component_id": component_id}
        for placement_id, (key, component_id) in _identity_history(page_id).items()
    ]


def validate_identity_history(page_id, definition):
    historical = _identity_history(page_id)
    historical_keys = {}
    for placement_id, (key, _component_id) in historical.items():
        historical_keys.setdefault(key, placement_id)
    errors = {}
    for placement_id, binding in _placement_bindings(definition).items():
        old_binding = historical.get(placement_id)
        if old_binding is not None and old_binding != binding:
            errors[placement_id] = (
                "A published placement's key and component are immutable. "
                "Add a new placement instead."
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


def has_unpublished_changes(page):
    latest = (
        db.session.execute(
            select(models.CoverageBuilderRewritePageVersion).where(
                models.CoverageBuilderRewritePageVersion.page_id == page.id,
                models.CoverageBuilderRewritePageVersion.number == page.published_version,
            )
        ).scalar_one_or_none()
        if page.published_version
        else None
    )
    if latest is None:
        return True
    return _fingerprint(page.name, page.description, page.kind, page.definition) != _fingerprint(
        latest.name, latest.description, latest.kind, latest.definition
    )


def resolve_components(definition):
    """Return each placement's pinned component version and whether a newer one exists."""
    placements = definition.get("components", [])
    versions = published_component_versions(
        {(placement["component_id"], placement["version"]) for placement in placements}
    )
    component = models.CoverageBuilderRewriteComponent
    latest = {}
    if placements:
        rows = db.session.execute(
            select(component.id, component.published_version).where(
                component.id.in_(sorted({placement["component_id"] for placement in placements}))
            )
        ).all()
        latest = {component_id: published for component_id, published in rows}
    resolved = []
    for placement in placements:
        version = versions.get((placement["component_id"], placement["version"]))
        if version is None:
            continue
        latest_version = max(latest.get(version.component_id, version.number), version.number)
        resolved.append(
            {
                "placement_id": placement["id"],
                "component_id": version.component_id,
                "name": version.name,
                "version": version.number,
                "latest_version": latest_version,
                "update_available": latest_version > version.number,
                "definition": deepcopy(version.definition),
            }
        )
    return resolved


def serialize_snapshot(version):
    return {
        **serialize_version_summary(version),
        "description": version.description,
        "kind": version.kind,
        "definition": deepcopy(version.definition),
        "components": resolve_components(version.definition),
    }


def serialize_page(page, *, include_definition=True):
    versions = db.session.execute(
        select(models.CoverageBuilderRewritePageVersion)
        .where(models.CoverageBuilderRewritePageVersion.page_id == page.id)
        .order_by(models.CoverageBuilderRewritePageVersion.number.desc())
    ).scalars().all()
    result = {
        "id": page.id,
        "name": page.name,
        "description": page.description,
        "kind": page.kind,
        "version": page.version,
        "published_version": page.published_version,
        "has_unpublished_changes": has_unpublished_changes(page),
        "placement_count": len(page.definition["components"]),
        "updated_at": page.updated_at.isoformat(),
        "updated_by": page.updated_by,
        "versions": [serialize_version_summary(version) for version in versions],
    }
    if include_definition:
        result["definition"] = deepcopy(page.definition)
        result["components"] = resolve_components(page.definition)
        result["published_placements"] = published_placements(page.id)
    return result


def list_pages():
    rows = db.session.execute(
        select(models.CoverageBuilderRewritePage).order_by(
            models.CoverageBuilderRewritePage.updated_at.desc(),
            models.CoverageBuilderRewritePage.id.desc(),
        )
    ).scalars().all()
    return [serialize_page(row, include_definition=False) for row in rows]


def get_page(page_id):
    return db.session.get(models.CoverageBuilderRewritePage, page_id)


def get_published_version(page_id, number):
    return db.session.execute(
        select(models.CoverageBuilderRewritePageVersion).where(
            models.CoverageBuilderRewritePageVersion.page_id == page_id,
            models.CoverageBuilderRewritePageVersion.number == number,
        )
    ).scalar_one_or_none()


def create_page(data, operator):
    try:
        validate_pins(data["definition"])
        page = models.CoverageBuilderRewritePage(
            name=data["name"].strip(),
            description=data["description"],
            kind=data["kind"],
            definition=deepcopy(data["definition"]),
            published_version=0,
            created_by=operator,
            updated_by=operator,
        )
        db.session.add(page)
        db.session.commit()
        return page
    except (CoverageBuilderRewriteError, SQLAlchemyError):
        db.session.rollback()
        raise


def _locked_page(page_id):
    page = db.session.execute(
        select(models.CoverageBuilderRewritePage)
        .where(models.CoverageBuilderRewritePage.id == page_id)
        .with_for_update()
    ).scalar_one_or_none()
    if page is None:
        raise CoverageBuilderRewriteError("Page not found.", 404)
    return page


def _check_version(page, provided_version):
    if page.version != provided_version:
        raise CoverageBuilderRewriteError(
            "This page changed in another session. Reload the saved draft before continuing.",
            409,
            details={"current_version": page.version, "provided_version": provided_version},
        )


def _check_kind(page, kind):
    if page.published_version and kind != page.kind:
        raise CoverageBuilderRewriteError(
            "A published page's kind cannot change.", 409, details={"kind": page.kind}
        )


def save_page(page_id, data, operator):
    page = _locked_page(page_id)
    try:
        _check_version(page, data["version"])
        _check_kind(page, data["kind"])
        validate_pins(data["definition"])
        validate_identity_history(page.id, data["definition"])
        page.name = data["name"].strip()
        page.description = data["description"]
        page.kind = data["kind"]
        page.definition = deepcopy(data["definition"])
        page.updated_by = operator
        db.session.commit()
        return page
    except (CoverageBuilderRewriteError, SQLAlchemyError):
        db.session.rollback()
        raise


def publish_page(page_id, provided_version, operator):
    page = _locked_page(page_id)
    try:
        _check_version(page, provided_version)
        validate_published_page_definition(page.definition)
        validate_pins(page.definition)
        validate_identity_history(page.id, page.definition)
        if not has_unpublished_changes(page):
            raise CoverageBuilderRewriteError("The saved draft has no unpublished changes.", 409)
        number = page.published_version + 1
        version = models.CoverageBuilderRewritePageVersion(
            page_id=page.id,
            number=number,
            name=page.name,
            description=page.description,
            kind=page.kind,
            definition=deepcopy(page.definition),
            published_by=operator,
            published_at=datetime.now(UTC).replace(tzinfo=None),
        )
        page.published_version = number
        page.updated_by = operator
        db.session.add(version)
        db.session.commit()
        return page
    except (CoverageBuilderRewriteError, ValidationError, SQLAlchemyError):
        db.session.rollback()
        raise
