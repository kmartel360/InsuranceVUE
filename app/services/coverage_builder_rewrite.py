"""Persistence and publication rules for the isolated coverage-builder rewrite."""

from copy import deepcopy
from datetime import UTC, datetime
import hashlib
import json

from marshmallow import ValidationError
from sqlalchemy.exc import SQLAlchemyError

import models
from app.extensions import db
from app.api.coverage_builder_rewrite_schemas import (
    CHOICE_FIELD_TYPES,
    validate_published_definition,
)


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


def _identity_type(field_type):
    """Select and radio store identical option values, so swapping them keeps the identity."""
    return "choice" if field_type in CHOICE_FIELD_TYPES else field_type


def _field_bindings(definition):
    """Return immutable identity bindings for every answer-bearing item in a definition.

    Fields and table rows share the output-key namespace; table columns are keyed per
    table (group). Option owners are a field ID, a column ID, or ``row_id:column_id``
    for a row-level option override.
    """
    identities = {}
    options = {}
    column_keys = {}
    for section in definition.get("sections", []):
        for group in section.get("groups", []):
            for field in group.get("fields", []):
                identities[field["id"]] = (field["key"], _identity_type(field["type"]))
                for option in field["options"]:
                    options[option["id"]] = (field["id"], option["value"])
            table = group.get("table")
            if not table:
                continue
            for column in table["columns"]:
                identities[column["id"]] = (column["key"], f"column:{column['type']}")
                if column["key"]:
                    column_keys[(group["id"], column["key"])] = column["id"]
                for option in column["options"]:
                    options[option["id"]] = (column["id"], option["value"])
            for row in table["rows"]:
                identities[row["id"]] = (row["key"], "row")
                for override in row["option_overrides"]:
                    owner = f"{row['id']}:{override['column_id']}"
                    for option in override["options"]:
                        options[option["id"]] = (owner, option["value"])
    return identities, options, column_keys


def _all_published_bindings(component_id):
    identity_bindings = {}
    historical_keys = {}
    historical_column_keys = {}
    option_bindings = {}
    versions = (
        models.CoverageBuilderRewriteVersion.query.filter_by(component_id=component_id)
        .order_by(models.CoverageBuilderRewriteVersion.number)
        .all()
    )
    for version in versions:
        identities, options, column_keys = _field_bindings(version.definition)
        for item_id, (key, item_type) in identities.items():
            identity_bindings.setdefault(item_id, (key, item_type))
            if key and not item_type.startswith("column:"):
                historical_keys.setdefault(key, item_id)
        for table_key, column_id in column_keys.items():
            historical_column_keys.setdefault(table_key, column_id)
        for option_id, binding in options.items():
            option_bindings.setdefault(option_id, binding)
    return identity_bindings, historical_keys, historical_column_keys, option_bindings


def validate_identity_history(component_id, definition):
    (
        historical_identities,
        historical_keys,
        historical_column_keys,
        historical_options,
    ) = _all_published_bindings(component_id)
    current_identities, current_options, current_column_keys = _field_bindings(definition)
    errors = {}
    for item_id, old_binding in historical_identities.items():
        if item_id in current_identities and current_identities[item_id] != old_binding:
            errors[item_id] = (
                "A published field, row or column's data key and type are immutable. "
                "Add a new one instead."
            )
    for item_id, (key, item_type) in current_identities.items():
        if item_type.startswith("column:"):
            continue
        old_id = historical_keys.get(key) if key else None
        if old_id is not None and old_id != item_id:
            errors[item_id] = "A data key used by a published field or row cannot be assigned to another identity."
    for table_key, column_id in current_column_keys.items():
        old_id = historical_column_keys.get(table_key)
        if old_id is not None and old_id != column_id:
            errors[column_id] = "A column key used in this published table cannot be assigned to another column."
    for option_id, old_binding in historical_options.items():
        if option_id in current_options and current_options[option_id] != old_binding:
            errors[option_id] = (
                "A published option's owner and stored value are immutable. "
                "Add a new option instead."
            )
    if errors:
        raise CoverageBuilderRewriteError(
            "Published field, row, column and option identities cannot be reassigned.",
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
