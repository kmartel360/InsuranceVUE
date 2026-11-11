"""Strict request schemas for Coverage Builder Rewrite pages."""

import re
import uuid

from marshmallow import (
    RAISE,
    Schema,
    ValidationError,
    fields,
    pre_load,
    validate,
    validates_schema,
)

from app.api.coverage_builder_rewrite_schemas import StrictInteger


PAGE_KINDS = ("standard", "specialty")
MAX_PLACEMENTS = 50
_KEY = re.compile(r"^[a-z][a-z0-9_]*$")


def _is_uuid(value):
    try:
        return str(uuid.UUID(value)) == value
    except (ValueError, AttributeError, TypeError):
        return False


class RewritePlacementSchema(Schema):
    class Meta:
        unknown = RAISE

    id = fields.String(required=True, validate=validate.Length(equal=36))
    key = fields.String(required=True, allow_none=False, validate=validate.Length(max=100))
    component_id = StrictInteger(required=True, validate=validate.Range(min=1))
    version = StrictInteger(required=True, validate=validate.Range(min=1))


class RewritePageDefinitionSchema(Schema):
    class Meta:
        unknown = RAISE

    schema_version = StrictInteger(required=True, validate=validate.Equal(1))
    components = fields.List(fields.Nested(RewritePlacementSchema), required=True)

    @pre_load
    def check_resource_limits(self, data, **kwargs):
        """Bound the list before Marshmallow deserializes every placement."""
        placements = data.get("components") if isinstance(data, dict) else None
        if isinstance(placements, list) and len(placements) > MAX_PLACEMENTS:
            raise ValidationError(
                {"components": [f"A page may contain at most {MAX_PLACEMENTS} components."]}
            )
        return data

    @validates_schema
    def validate_definition(self, data, **kwargs):
        issues = validate_page_definition(data, publishing=False)
        if issues:
            raise ValidationError(issues)


class RewritePageDraftSchema(Schema):
    class Meta:
        unknown = RAISE

    name = fields.String(required=True, allow_none=False, validate=validate.Length(min=1, max=200))
    description = fields.String(required=True, allow_none=False, validate=validate.Length(max=2000))
    kind = fields.String(required=True, validate=validate.OneOf(PAGE_KINDS))
    definition = fields.Nested(RewritePageDefinitionSchema, required=True)

    @validates_schema
    def validate_name(self, data, **kwargs):
        if not data.get("name", "").strip():
            raise ValidationError({"name": ["Name must contain a non-whitespace character."]})


class RewritePageSaveSchema(RewritePageDraftSchema):
    version = StrictInteger(required=True, validate=validate.Range(min=1))


def check_placement_identity(placement, path, ids, keys, errors, *, scope):
    """Check a placement's id and key against those already seen in the same page or form."""
    if not _is_uuid(placement["id"]):
        errors[f"{path}.id"] = ["Must be a lowercase UUID."]
    elif placement["id"] in ids:
        errors[f"{path}.id"] = [f"ID must be unique within the {scope}."]
    else:
        ids.add(placement["id"])
    key = placement["key"]
    if not key:
        errors[f"{path}.key"] = ["A key is required."]
    elif not _KEY.fullmatch(key):
        errors[f"{path}.key"] = [
            "Use lowercase letters, digits and underscores; start with a letter."
        ]
    elif key in keys:
        errors[f"{path}.key"] = [f"Key is already used at {keys[key]}."]
    else:
        keys[key] = f"{path}.key"


def validate_page_definition(definition, *, publishing):
    """Return semantic validation errors, keyed by path, for an already shaped definition."""
    errors = {}
    ids = set()
    keys = {}
    components = {}
    placements = definition["components"]
    for index, placement in enumerate(placements):
        path = f"components.{index}"
        check_placement_identity(placement, path, ids, keys, errors, scope="page")
        component_id = placement["component_id"]
        if component_id in components:
            errors[f"{path}.component_id"] = [
                f"This component is already on the page at {components[component_id]}."
            ]
        else:
            components[component_id] = f"{path}.component_id"
    if publishing and not placements:
        errors["components"] = ["Add at least one component before publishing."]
    return errors


def validate_published_page_definition(definition):
    errors = validate_page_definition(definition, publishing=True)
    if errors:
        raise ValidationError({"definition": errors})
