"""Strict request schemas for the isolated Coverage Builder Rewrite."""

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


FIELD_TYPES = ("text", "textarea", "number", "currency", "date", "checkbox", "select")
OPERATORS = ("equals", "not_equals", "truthy", "falsy")
_KEY = re.compile(r"^[a-z][a-z0-9_]*$")


class StrictBoolean(fields.Field):
    def _deserialize(self, value, attr, data, **kwargs):
        if not isinstance(value, bool):
            raise ValidationError("Not a valid boolean.")
        return value


class StrictInteger(fields.Field):
    def _deserialize(self, value, attr, data, **kwargs):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValidationError("Not a valid integer.")
        return value


class RewriteOptionSchema(Schema):
    class Meta:
        unknown = RAISE

    id = fields.String(required=True, validate=validate.Length(equal=36))
    label = fields.String(required=True, allow_none=False, validate=validate.Length(max=200))
    value = fields.String(required=True, allow_none=False, validate=validate.Length(max=200))


class RewriteConditionSchema(Schema):
    class Meta:
        unknown = RAISE

    field_id = fields.String(required=True, validate=validate.Length(equal=36))
    operator = fields.String(required=True, validate=validate.OneOf(OPERATORS))
    value = fields.Raw(allow_none=False)


class RewriteFieldSchema(Schema):
    class Meta:
        unknown = RAISE

    id = fields.String(required=True, validate=validate.Length(equal=36))
    key = fields.String(required=True, allow_none=False, validate=validate.Length(max=100))
    label = fields.String(required=True, allow_none=False, validate=validate.Length(max=200))
    type = fields.String(required=True, validate=validate.OneOf(FIELD_TYPES))
    required = StrictBoolean(required=True)
    checkbox_label_position = fields.String(
        required=True, validate=validate.OneOf(("left", "right"))
    )
    options = fields.List(fields.Nested(RewriteOptionSchema), required=True, validate=validate.Length(max=50))
    show_when = fields.Nested(RewriteConditionSchema)


class RewriteGroupSchema(Schema):
    class Meta:
        unknown = RAISE

    id = fields.String(required=True, validate=validate.Length(equal=36))
    title = fields.String(required=True, allow_none=False, validate=validate.Length(max=200))
    column = StrictInteger(required=True, validate=validate.OneOf((1, 2)))
    fields = fields.List(fields.Nested(RewriteFieldSchema), required=True, validate=validate.Length(max=50))


class RewriteSectionSchema(Schema):
    class Meta:
        unknown = RAISE

    id = fields.String(required=True, validate=validate.Length(equal=36))
    title = fields.String(required=True, allow_none=False, validate=validate.Length(max=200))
    columns = StrictInteger(required=True, validate=validate.OneOf((1, 2)))
    groups = fields.List(fields.Nested(RewriteGroupSchema), required=True, validate=validate.Length(max=25))


class RewriteDefinitionSchema(Schema):
    class Meta:
        unknown = RAISE

    schema_version = StrictInteger(required=True, validate=validate.Equal(1))
    layout = fields.String(required=True, validate=validate.OneOf(("compact", "standard")))
    sections = fields.List(fields.Nested(RewriteSectionSchema), required=True, validate=validate.Length(max=50))

    @pre_load
    def check_resource_limits(self, data, **kwargs):
        if not isinstance(data, dict):
            return data
        sections = data.get("sections")
        if not isinstance(sections, list):
            return data
        if len(sections) > 50:
            raise ValidationError({"sections": ["A definition may contain at most 50 sections."]})
        field_count = 0
        option_count = 0
        for section in sections:
            if not isinstance(section, dict):
                continue
            groups = section.get("groups")
            if not isinstance(groups, list):
                continue
            if len(groups) > 25:
                raise ValidationError({"sections": ["A section may contain at most 25 groups."]})
            for group in groups:
                if not isinstance(group, dict):
                    continue
                field_list = group.get("fields")
                if not isinstance(field_list, list):
                    continue
                if len(field_list) > 50:
                    raise ValidationError({"sections": ["A group may contain at most 50 fields."]})
                field_count += len(field_list)
                if field_count > 1000:
                    raise ValidationError(
                        {"sections": ["A component may contain at most 1,000 fields."]}
                    )
                for field in field_list:
                    if not isinstance(field, dict):
                        continue
                    options = field.get("options")
                    if isinstance(options, list):
                        if len(options) > 50:
                            raise ValidationError(
                                {"sections": ["A field may contain at most 50 options."]}
                            )
                        option_count += len(options)
                        if option_count > 5000:
                            raise ValidationError(
                                {"sections": ["A component may contain at most 5,000 select options."]}
                            )
        return data

    @validates_schema
    def validate_definition(self, data, **kwargs):
        issues = validate_definition(data, publishing=False)
        if issues:
            raise ValidationError(issues)


class RewriteDraftSchema(Schema):
    class Meta:
        unknown = RAISE

    name = fields.String(required=True, allow_none=False, validate=validate.Length(min=1, max=200))
    description = fields.String(required=True, allow_none=False, validate=validate.Length(max=2000))
    definition = fields.Nested(RewriteDefinitionSchema, required=True)

    @validates_schema
    def validate_name(self, data, **kwargs):
        if not data.get("name", "").strip():
            raise ValidationError({"name": ["Name must contain a non-whitespace character."]})


class RewriteSaveSchema(RewriteDraftSchema):
    version = StrictInteger(required=True, validate=validate.Range(min=1))


class RewritePublishSchema(Schema):
    class Meta:
        unknown = RAISE

    version = StrictInteger(required=True, validate=validate.Range(min=1))


def _is_uuid(value):
    try:
        return str(uuid.UUID(value)) == value.lower()
    except (ValueError, AttributeError, TypeError):
        return False


def validate_definition(definition, *, publishing):
    """Return nested semantic validation errors for an already shaped definition."""
    errors = {}
    seen_ids = set()
    fields_by_id = {}
    keys = {}
    field_count = 0
    option_count = 0

    def register_id(value, path):
        if not _is_uuid(value):
            errors[path] = ["Must be a UUID."]
        elif value in seen_ids:
            errors[path] = ["ID must be unique within the definition."]
        else:
            seen_ids.add(value)

    for section_index, section in enumerate(definition.get("sections", [])):
        section_path = f"sections.{section_index}"
        register_id(section.get("id"), f"{section_path}.id")
        for group_index, group in enumerate(section.get("groups", [])):
            group_path = f"{section_path}.groups.{group_index}"
            register_id(group.get("id"), f"{group_path}.id")
            if group.get("column", 1) > section.get("columns", 1):
                errors[f"{group_path}.column"] = ["Group column exceeds its section column count."]
            for field_index, field in enumerate(group.get("fields", [])):
                field_count += 1
                if field_count > 1000:
                    return {"sections": ["A component may contain at most 1,000 fields."]}
                path = f"{group_path}.fields.{field_index}"
                register_id(field.get("id"), f"{path}.id")
                fields_by_id[field.get("id")] = (field, path)
                key = field.get("key", "").strip()
                if key:
                    if key in keys:
                        errors[f"{path}.key"] = [f"Data key is already used by field at {keys[key]}."]
                    else:
                        keys[key] = f"{path}.key"
                if publishing:
                    if not key:
                        errors[f"{path}.key"] = ["A data key is required before publishing."]
                    elif not _KEY.fullmatch(key):
                        errors[f"{path}.key"] = ["Use lowercase letters, digits and underscores; start with a letter."]
                    if not field.get("label", "").strip():
                        errors[f"{path}.label"] = ["A label is required before publishing."]
                option_values = {}
                for option_index, option in enumerate(field.get("options", [])):
                    option_count += 1
                    if option_count > 5000:
                        return {"sections": ["A component may contain at most 5,000 select options."]}
                    option_path = f"{path}.options.{option_index}"
                    register_id(option.get("id"), f"{option_path}.id")
                    value = option.get("value", "").strip()
                    if value:
                        if value in option_values:
                            errors[f"{option_path}.value"] = ["Option values must be unique."]
                        option_values[value] = True
                    if publishing and field.get("type") == "select" and (
                        not option.get("label", "").strip() or not value
                    ):
                        errors[option_path] = ["Select option labels and values are required before publishing."]
                if field.get("type") != "select" and field.get("options"):
                    errors[f"{path}.options"] = ["Only select fields can have options."]
                if publishing and field.get("type") == "select" and not field.get("options"):
                    errors[f"{path}.options"] = ["Add at least one option before publishing."]

    if publishing and not fields_by_id:
        errors["sections"] = ["Add at least one field before publishing."]

    graph = {}
    for field_id, (field, path) in fields_by_id.items():
        rule = field.get("show_when")
        if not rule:
            continue
        controller_id = rule.get("field_id")
        source_entry = fields_by_id.get(controller_id)
        if source_entry is None:
            errors[f"{path}.show_when.field_id"] = ["Condition references a missing field."]
            continue
        if controller_id == field_id:
            errors[f"{path}.show_when.field_id"] = ["A field cannot control its own visibility."]
            continue
        graph[field_id] = controller_id
        source = source_entry[0]
        operator = rule.get("operator")
        if operator in ("truthy", "falsy"):
            if "value" in rule:
                errors[f"{path}.show_when.value"] = ["Truthy and falsy conditions do not use a comparison value."]
            continue
        if "value" not in rule:
            errors[f"{path}.show_when.value"] = ["A comparison value is required."]
            continue
        value = rule["value"]
        source_type = source["type"]
        valid = (
            isinstance(value, bool) if source_type == "checkbox"
            else isinstance(value, (int, float)) and not isinstance(value, bool) if source_type in ("number", "currency")
            else isinstance(value, str) and len(value) <= 200
        )
        if not valid:
            errors[f"{path}.show_when.value"] = [f"Comparison value must match the controller's {source_type} type."]
        elif source_type == "select" and value and value not in {
            option["value"] for option in source.get("options", [])
        }:
            errors[f"{path}.show_when.value"] = ["Comparison value must match a select option value."]

    visited = set()

    for field_id, (_, path) in fields_by_id.items():
        chain = []
        chain_positions = {}
        current = field_id
        while current in graph and current not in visited:
            if current in chain_positions:
                for cyclic_id in chain[chain_positions[current] :]:
                    errors[f"{fields_by_id[cyclic_id][1]}.show_when"] = [
                        "Visibility conditions cannot form a cycle."
                    ]
                break
            chain_positions[current] = len(chain)
            chain.append(current)
            current = graph[current]
        visited.update(chain)
    return errors


def validate_published_definition(definition):
    errors = validate_definition(definition, publishing=True)
    if errors:
        raise ValidationError({"definition": errors})
