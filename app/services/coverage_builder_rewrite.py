"""Persistence and publication rules for the isolated coverage-builder rewrite."""

from copy import deepcopy
from datetime import UTC, datetime
import hashlib
import json

from marshmallow import ValidationError
from sqlalchemy.exc import SQLAlchemyError

import models
from app.extensions import db
from app.api.coverage_builder_rewrite_schemas import validate_published_definition


class CoverageBuilderRewriteError(Exception):
    def __init__(self, message, status_code=422, *, details=None):
        super().__init__(message)
        self.status_code = status_code
        self.details = details


def _fingerprint(name, description, definition):
    serialized = json.dumps(
        {"name": name, "description": description, "definition": definition},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _field_bindings(definition):
    fields = {}
    options = {}
    for section in definition.get("sections", []):
        for group in section.get("groups", []):
            for field in group.get("fields", []):
                fields[field["id"]] = (field["key"], field["type"])
                for option in field["options"]:
                    options[option["id"]] = (field["id"], option["value"])
    return fields, options


def _all_published_bindings(component_id):
    field_bindings = {}
    historical_keys = {}
    option_bindings = {}
    versions = (
        models.CoverageBuilderRewriteVersion.query.filter_by(component_id=component_id)
        .order_by(models.CoverageBuilderRewriteVersion.number)
        .all()
    )
    for version in versions:
        fields, options = _field_bindings(version.definition)
        for field_id, (key, field_type) in fields.items():
            field_bindings.setdefault(field_id, (key, field_type))
            if key:
                historical_keys.setdefault(key, field_id)
        for option_id, binding in options.items():
            option_bindings.setdefault(option_id, binding)
    return field_bindings, historical_keys, option_bindings


def validate_identity_history(component_id, definition):
    historical_fields, historical_keys, historical_options = _all_published_bindings(component_id)
    current_fields, current_options = _field_bindings(definition)
    errors = {}
    for field_id, old_binding in historical_fields.items():
        if field_id in current_fields and current_fields[field_id] != old_binding:
            errors[field_id] = (
                "A published field's data key and type are immutable. "
                "Add a new field instead."
            )
    for field_id, (key, _field_type) in current_fields.items():
        old_id = historical_keys.get(key) if key else None
        if old_id is not None and old_id != field_id:
            errors[field_id] = "A data key used by a published field cannot be assigned to another identity."
    for option_id, old_binding in historical_options.items():
        if option_id in current_options and current_options[option_id] != old_binding:
            errors[option_id] = (
                "A published option's field and stored value are immutable. "
                "Add a new option instead."
            )
    if errors:
        raise CoverageBuilderRewriteError(
            "Published field and option identities cannot be reassigned.",
            409,
            details=errors,
        )


def has_unpublished_changes(component):
    latest = (
        models.CoverageBuilderRewriteVersion.query.filter_by(
            component_id=component.id,
            number=component.published_version,
        ).one_or_none()
        if component.published_version
        else None
    )
    if latest is None:
        return True
    return _fingerprint(component.name, component.description, component.definition) != _fingerprint(
        latest.name, latest.description, latest.definition
    )


def serialize_version_summary(version):
    return {
        "number": version.number,
        "name": version.name,
        "published_at": version.published_at.isoformat(),
        "published_by": version.published_by,
    }


def serialize_snapshot(version):
    return {
        **serialize_version_summary(version),
        "description": version.description,
        "definition": deepcopy(version.definition),
    }


def serialize_component(component, *, include_definition=True):
    versions = (
        models.CoverageBuilderRewriteVersion.query.filter_by(component_id=component.id)
        .order_by(models.CoverageBuilderRewriteVersion.number.desc())
        .all()
    )
    result = {
        "id": component.id,
        "name": component.name,
        "description": component.description,
        "version": component.version,
        "published_version": component.published_version,
        "has_unpublished_changes": has_unpublished_changes(component),
        "updated_at": component.updated_at.isoformat(),
        "updated_by": component.updated_by,
        "versions": [serialize_version_summary(version) for version in versions],
    }
    if include_definition:
        result["definition"] = deepcopy(component.definition)
    return result


def list_components():
    rows = models.CoverageBuilderRewriteComponent.query.order_by(
        models.CoverageBuilderRewriteComponent.updated_at.desc(),
        models.CoverageBuilderRewriteComponent.id.desc(),
    ).all()
    return [serialize_component(row, include_definition=False) for row in rows]


def get_component(component_id):
    return models.CoverageBuilderRewriteComponent.query.filter_by(id=component_id).one_or_none()


def get_published_version(component_id, number):
    return models.CoverageBuilderRewriteVersion.query.filter_by(
        component_id=component_id,
        number=number,
    ).one_or_none()


def create_component(data, operator):
    component = models.CoverageBuilderRewriteComponent(
        name=data["name"].strip(),
        description=data["description"],
        definition=deepcopy(data["definition"]),
        published_version=0,
        created_by=operator,
        updated_by=operator,
    )
    db.session.add(component)
    db.session.commit()
    return component


def _locked_component(component_id):
    component = (
        models.CoverageBuilderRewriteComponent.query.filter_by(id=component_id)
        .with_for_update()
        .one_or_none()
    )
    if component is None:
        raise CoverageBuilderRewriteError("Component not found.", 404)
    return component


def _check_version(component, provided_version):
    if component.version != provided_version:
        raise CoverageBuilderRewriteError(
            "This component changed in another session. Reload the saved draft before continuing.",
            409,
            details={
                "current_version": component.version,
                "provided_version": provided_version,
            },
        )


def save_component(component_id, data, operator):
    component = _locked_component(component_id)
    try:
        _check_version(component, data["version"])
        validate_identity_history(component.id, data["definition"])
        component.name = data["name"].strip()
        component.description = data["description"]
        component.definition = deepcopy(data["definition"])
        component.updated_by = operator
        db.session.commit()
        return component
    except (CoverageBuilderRewriteError, SQLAlchemyError):
        db.session.rollback()
        raise


def publish_component(component_id, provided_version, operator):
    component = _locked_component(component_id)
    try:
        _check_version(component, provided_version)
        validate_published_definition(component.definition)
        validate_identity_history(component.id, component.definition)
        if not has_unpublished_changes(component):
            raise CoverageBuilderRewriteError("The saved draft has no unpublished changes.", 409)
        number = component.published_version + 1
        version = models.CoverageBuilderRewriteVersion(
            component_id=component.id,
            number=number,
            name=component.name,
            description=component.description,
            definition=deepcopy(component.definition),
            published_by=operator,
            published_at=datetime.now(UTC).replace(tzinfo=None),
        )
        component.published_version = number
        component.updated_by = operator
        db.session.add(version)
        db.session.commit()
        return component
    except (CoverageBuilderRewriteError, ValidationError, SQLAlchemyError):
        db.session.rollback()
        raise
