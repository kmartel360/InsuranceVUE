"""Persistence and publication rules for the isolated coverage-builder rewrite."""

import hashlib
import json
from copy import deepcopy
from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy.exc import SQLAlchemyError

import models
from app.extensions import db
from app.schemas.coverage_builder_rewrite_definitions import (
    CHOICE_FIELD_TYPES,
    DISPLAY_FIELD_TYPES,
    validate_definition,
    validate_published_definition,
)
from app.validation import DomainValidationError as ValidationError


class CoverageBuilderRewriteError(Exception):
    def __init__(self, message, status_code=422, *, details=None):
        super().__init__(message)
        self.status_code = status_code
        self.details = details


def fingerprint(name, description, definition):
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


SHARED_SCOPE = ("shared",)


def _field_bindings(definition):
    """Return immutable identity bindings for every answer-bearing item in a definition.

    Returns ``identities`` ``{id: (key, identity type)}``, ``options`` ``{option_id: (owner,
    value)}`` and ``keyed`` ``[(id, scope, key)]``. Fields, table rows and repeating groups share
    the output-key scope; columns are keyed per table, row inputs per row and repeating item
    fields per group. Option owners are a field ID, a column ID, or ``row_id:column_id`` for a
    row-level option override. Blank rows and static labels have no answer identity.
    """
    identities = {}
    options = {}
    keyed = []

    def bind(item_id, key, item_type, scope):
        identities[item_id] = (key, item_type)
        if key:
            keyed.append((item_id, scope, key))

    for section in definition.get("sections", []):
        for group in section.get("groups", []):
            repeat = group.get("repeat") if group.get("kind") == "repeat" else None
            if repeat:
                bind(group["id"], repeat["key"], "repeat", SHARED_SCOPE)
            for field in group.get("fields", []):
                if field["type"] in DISPLAY_FIELD_TYPES:
                    continue
                if repeat:
                    # Moving a field into or out of a repeating group changes where its answers live.
                    item_type = f"repeat:{group['id']}:{_identity_type(field['type'])}"
                    bind(field["id"], field["key"], item_type, ("repeat", group["id"]))
                else:
                    bind(field["id"], field["key"], _identity_type(field["type"]), SHARED_SCOPE)
                for option in field["options"]:
                    options[option["id"]] = (field["id"], option["value"])
            table = group.get("table")
            if not table:
                continue
            for column in table["columns"]:
                bind(column["id"], column["key"], f"column:{column['type']}", ("table", group["id"]))
                for option in column["options"]:
                    options[option["id"]] = (column["id"], option["value"])
            for row in table["rows"]:
                if row.get("type") == "spacer":
                    continue
                bind(row["id"], row["key"], "row", SHARED_SCOPE)
                for row_input in row.get("inputs", []):
                    bind(
                        row_input["id"],
                        row_input["key"],
                        f"row_input:{row_input['type']}",
                        ("row", group["id"], row["id"]),
                    )
                for override in row["option_overrides"]:
                    owner = f"{row['id']}:{override['column_id']}"
                    for option in override["options"]:
                        options[option["id"]] = (owner, option["value"])
    return identities, options, keyed


def _scopes_overlap(first, second):
    """Row outputs merge the table's column keys with that row's input keys."""
    if first == second:
        return True
    if {first[0], second[0]} == {"table", "row"}:
        return first[1] == second[1]
    return False


_KEY_REUSE_MESSAGES = {
    "shared": (
        "A data key used by a published field, row or repeating group cannot be assigned to "
        "another identity."
    ),
    "table": "A key used in this published table cannot be assigned to another column or input.",
    "row": "A key used in this published table cannot be assigned to another column or input.",
    "repeat": "A key used in this published repeating group cannot be assigned to another field.",
}


def _all_published_bindings(component_id):
    identity_bindings = {}
    historical_keys = {}
    option_bindings = {}
    versions = db.session.execute(
        sa.select(models.CoverageBuilderRewriteVersion)
        .where(models.CoverageBuilderRewriteVersion.component_id == component_id)
        .order_by(models.CoverageBuilderRewriteVersion.number)
    ).scalars().all()
    for version in versions:
        identities, options, keyed = _field_bindings(version.definition)
        for item_id, binding in identities.items():
            identity_bindings.setdefault(item_id, binding)
        for item_id, scope, key in keyed:
            owners = historical_keys.setdefault(key, [])
            if (item_id, scope) not in owners:
                owners.append((item_id, scope))
        for option_id, binding in options.items():
            option_bindings.setdefault(option_id, binding)
    return identity_bindings, historical_keys, option_bindings


def validate_identity_history(component_id, definition):
    historical_identities, historical_keys, historical_options = _all_published_bindings(component_id)
    current_identities, current_options, current_keyed = _field_bindings(definition)
    errors = {}
    for item_id, old_binding in historical_identities.items():
        if item_id in current_identities and current_identities[item_id] != old_binding:
            errors[item_id] = (
                "A published field, row, column or input's data key and type are immutable. "
                "Add a new one instead."
            )
    for item_id, scope, key in current_keyed:
        if item_id in errors:
            continue
        if any(
            old_id != item_id and _scopes_overlap(scope, old_scope)
            for old_id, old_scope in historical_keys.get(key, [])
        ):
            errors[item_id] = _KEY_REUSE_MESSAGES[scope[0]]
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
        db.session.execute(
            sa.select(models.CoverageBuilderRewriteVersion).where(
                models.CoverageBuilderRewriteVersion.component_id == component.id,
                models.CoverageBuilderRewriteVersion.number == component.published_version,
            )
        ).scalar_one_or_none()
        if component.published_version
        else None
    )
    if latest is None:
        return True
    return fingerprint(component.name, component.description, component.definition) != fingerprint(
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
    versions = db.session.execute(
        sa.select(models.CoverageBuilderRewriteVersion)
        .where(models.CoverageBuilderRewriteVersion.component_id == component.id)
        .order_by(models.CoverageBuilderRewriteVersion.number.desc())
    ).scalars().all()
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
    rows = db.session.execute(
        sa.select(models.CoverageBuilderRewriteComponent).order_by(
            models.CoverageBuilderRewriteComponent.updated_at.desc(),
            models.CoverageBuilderRewriteComponent.id.desc(),
        )
    ).scalars().all()
    return [serialize_component(row, include_definition=False) for row in rows]


def get_component(component_id):
    return db.session.get(models.CoverageBuilderRewriteComponent, component_id)


def get_published_version(component_id, number):
    return db.session.execute(
        sa.select(models.CoverageBuilderRewriteVersion).where(
            models.CoverageBuilderRewriteVersion.component_id == component_id,
            models.CoverageBuilderRewriteVersion.number == number,
        )
    ).scalar_one_or_none()


def _is_outline_item(item):
    if not isinstance(item, dict) or not isinstance(item.get("id"), str):
        return False
    return (
        ("groups" in item and "columns" in item)
        or ("kind" in item and "fields" in item)
        or ("required" in item and "checkbox_label_position" in item)
        or ("na_column_ids" in item and "option_overrides" in item)
        or ("options" in item and "type" in item and "key" in item)
    )


def _outline_targets(definition):
    targets = {}

    def visit(value, nearest=None):
        if isinstance(value, dict):
            if _is_outline_item(value):
                nearest = value
            item_id = value.get("id")
            if isinstance(item_id, str) and nearest is not None:
                targets[item_id] = nearest
            for child in value.values():
                visit(child, nearest)
        elif isinstance(value, list):
            for child in value:
                visit(child, nearest)

    visit(definition)
    return targets


def _outline_label(item):
    if "groups" in item:
        kind = "Section"
    elif "kind" in item:
        kind = "Group"
    elif "na_column_ids" in item:
        kind = "Coverage row"
    elif "required" in item:
        kind = "Field"
    else:
        kind = "Column"
    name = item.get("label") or item.get("title") or item.get("key") or "Untitled"
    return f"{kind}: {name}"


def _readiness_issue(definition, path, message, targets):
    target = None
    current = definition
    for part in path.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        elif isinstance(current, list) and part.isdigit() and int(part) < len(current):
            current = current[int(part)]
        else:
            return {
                "path": path,
                "message": message,
                "target_id": target.get("id") if target else None,
                "target_label": _outline_label(target) if target else None,
            }
        if isinstance(current, dict) and isinstance(current.get("id"), str):
            target = targets.get(current["id"], target)
    return {
        "path": path,
        "message": message,
        "target_id": target.get("id") if target else None,
        "target_label": _outline_label(target) if target else None,
    }


def publish_readiness(component_id, provided_version):
    component = get_component(component_id)
    if component is None:
        raise CoverageBuilderRewriteError("Component not found.", 404)
    _check_version(component, provided_version)

    targets = _outline_targets(component.definition)
    issues = []
    for path, messages in validate_definition(component.definition, publishing=True).items():
        for message in messages:
            issues.append(_readiness_issue(component.definition, path, message, targets))

    try:
        validate_identity_history(component.id, component.definition)
    except CoverageBuilderRewriteError as cause:
        for item_id, message in (cause.details or {}).items():
            target = targets.get(item_id)
            issues.append(
                {
                    "path": f"identity.{item_id}",
                    "message": message,
                    "target_id": target.get("id") if target else None,
                    "target_label": _outline_label(target) if target else None,
                }
            )

    if not has_unpublished_changes(component):
        issues.append(
            {
                "path": "component",
                "message": "The saved draft has no unpublished changes.",
                "target_id": None,
                "target_label": None,
            }
        )
    return {"ready": not issues, "issues": issues}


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
    component = db.session.execute(
        sa.select(models.CoverageBuilderRewriteComponent)
        .where(models.CoverageBuilderRewriteComponent.id == component_id)
        .with_for_update()
    ).scalar_one_or_none()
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
