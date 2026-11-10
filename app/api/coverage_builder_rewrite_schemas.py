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


FIELD_TYPES = (
    "text",
    "textarea",
    "number",
    "currency",
    "date",
    "checkbox",
    "select",
    "radio",
    "address",
    "member",
)
# Single-choice field types: they share options, stored values and condition semantics.
CHOICE_FIELD_TYPES = ("select", "radio")
RADIO_LAYOUTS = ("horizontal", "vertical")
PROVINCES = ("AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT")
MEMBER_DEFAULTS = ("primary_insured", "none")
ADDRESS_TYPES = ("primary", "mailing", "home", "billing")
# Locked fields read these attributes; the field type must equal the attribute's type.
SOURCE_ATTRIBUTES = {
    "account": {
        "customer_code": "text",
        "name": "text",
        "phone": "text",
        "email": "text",
        "address": "address",
    },
    "member": {
        "name": "text",
        "first_name": "text",
        "last_name": "text",
        "date_of_birth": "date",
        "relationship": "text",
        "phone": "text",
        "email": "text",
        "address": "address",
    },
}
COLUMN_TYPES = ("text", "number", "currency", "select")
GROUP_TONES = ("neutral", "blue", "green", "amber", "rose", "violet")
GROUP_KINDS = ("fields", "table")
OPERATORS = ("equals", "not_equals", "truthy", "falsy")
MAX_FIELDS = 1000
MAX_OPTIONS = 5000
MAX_TABLE_COLUMNS = 6
MAX_TABLE_ROWS = 100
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


class RewriteFieldSourceSchema(Schema):
    class Meta:
        unknown = RAISE

    entity = fields.String(required=True, validate=validate.OneOf(tuple(SOURCE_ATTRIBUTES)))
    attribute = fields.String(required=True, allow_none=False, validate=validate.Length(max=50))
    picker_field_id = fields.String(
        load_default=None, allow_none=True, validate=validate.Length(equal=36)
    )
    address_type = fields.String(
        load_default=None, allow_none=True, validate=validate.OneOf(ADDRESS_TYPES)
    )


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
    # Defaults keep drafts saved before radio buttons existed loadable.
    radio_layout = fields.String(load_default="horizontal", validate=validate.OneOf(RADIO_LAYOUTS))
    # Defaults keep drafts saved before address and member fields loadable.
    address_line2 = StrictBoolean(load_default=True)
    default_province = fields.String(
        load_default=None, allow_none=True, validate=validate.OneOf(PROVINCES)
    )
    member_default = fields.String(
        load_default="primary_insured", validate=validate.OneOf(MEMBER_DEFAULTS)
    )
    source = fields.Nested(RewriteFieldSourceSchema, load_default=None, allow_none=True)
    options = fields.List(fields.Nested(RewriteOptionSchema), required=True, validate=validate.Length(max=50))
    show_when = fields.Nested(RewriteConditionSchema)


class RewriteOptionOverrideSchema(Schema):
    class Meta:
        unknown = RAISE

    column_id = fields.String(required=True, validate=validate.Length(equal=36))
    options = fields.List(fields.Nested(RewriteOptionSchema), required=True, validate=validate.Length(max=50))


class RewriteTableColumnSchema(Schema):
    class Meta:
        unknown = RAISE

    id = fields.String(required=True, validate=validate.Length(equal=36))
    key = fields.String(required=True, allow_none=False, validate=validate.Length(max=100))
    label = fields.String(required=True, allow_none=False, validate=validate.Length(max=200))
    type = fields.String(required=True, validate=validate.OneOf(COLUMN_TYPES))
    options = fields.List(fields.Nested(RewriteOptionSchema), required=True, validate=validate.Length(max=50))


class RewriteTableRowSchema(Schema):
    class Meta:
        unknown = RAISE

    id = fields.String(required=True, validate=validate.Length(equal=36))
    key = fields.String(required=True, allow_none=False, validate=validate.Length(max=100))
    label = fields.String(required=True, allow_none=False, validate=validate.Length(max=200))
    required = StrictBoolean(required=True)
    na_column_ids = fields.List(
        fields.String(validate=validate.Length(equal=36)),
        required=True,
        validate=validate.Length(max=MAX_TABLE_COLUMNS),
    )
    option_overrides = fields.List(
        fields.Nested(RewriteOptionOverrideSchema),
        required=True,
        validate=validate.Length(max=MAX_TABLE_COLUMNS),
    )
    show_when = fields.Nested(RewriteConditionSchema)


class RewriteTableSchema(Schema):
    class Meta:
        unknown = RAISE

    row_header = fields.String(required=True, allow_none=False, validate=validate.Length(max=100))
    included_column = StrictBoolean(required=True)
    included_label = fields.String(required=True, allow_none=False, validate=validate.Length(max=100))
    columns = fields.List(
        fields.Nested(RewriteTableColumnSchema),
        required=True,
        validate=validate.Length(max=MAX_TABLE_COLUMNS),
    )
    rows = fields.List(
        fields.Nested(RewriteTableRowSchema),
        required=True,
        validate=validate.Length(max=MAX_TABLE_ROWS),
    )


class RewriteGroupSchema(Schema):
    class Meta:
        unknown = RAISE

    id = fields.String(required=True, validate=validate.Length(equal=36))
    title = fields.String(required=True, allow_none=False, validate=validate.Length(max=200))
    column = StrictInteger(required=True, validate=validate.OneOf((1, 2)))
    # Defaults keep drafts saved before tones and coverage tables loadable.
    tone = fields.String(load_default="neutral", validate=validate.OneOf(GROUP_TONES))
    kind = fields.String(load_default="fields", validate=validate.OneOf(GROUP_KINDS))
    table = fields.Nested(RewriteTableSchema)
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
        """Bound nested work before Marshmallow deserializes every item."""
        if not isinstance(data, dict):
            return data
        sections = data.get("sections")
        if not isinstance(sections, list):
            return data
        if len(sections) > 50:
            raise ValidationError({"sections": ["A definition may contain at most 50 sections."]})
        totals = {"fields": 0, "options": 0}

        def limit(message):
            raise ValidationError({"sections": [message]})

        def items(container, name, maximum, message):
            value = container.get(name) if isinstance(container, dict) else None
            if not isinstance(value, list):
                return []
            if len(value) > maximum:
                limit(message)
            return value

        def add_fields(count):
            totals["fields"] += count
            if totals["fields"] > MAX_FIELDS:
                limit("A component may contain at most 1,000 fields and table rows.")

        def add_options(owner):
            options = items(owner, "options", 50, "A field or column may contain at most 50 options.")
            totals["options"] += len(options)
            if totals["options"] > MAX_OPTIONS:
                limit("A component may contain at most 5,000 options.")

        for section in sections:
            for group in items(section, "groups", 25, "A section may contain at most 25 groups."):
                field_list = items(group, "fields", 50, "A group may contain at most 50 fields.")
                add_fields(len(field_list))
                for field in field_list:
                    add_options(field)
                table = group.get("table") if isinstance(group, dict) else None
                columns = items(
                    table, "columns", MAX_TABLE_COLUMNS, "A coverage table may contain at most 6 columns."
                )
                for column in columns:
                    add_options(column)
                rows = items(table, "rows", MAX_TABLE_ROWS, "A coverage table may contain at most 100 rows.")
                add_fields(len(rows))
                for row in rows:
                    items(row, "na_column_ids", MAX_TABLE_COLUMNS, "A row may mark at most 6 columns N/A.")
                    for override in items(
                        row, "option_overrides", MAX_TABLE_COLUMNS, "A row may override at most 6 columns."
                    ):
                        add_options(override)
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


class _LimitExceeded(Exception):
    pass


def validate_definition(definition, *, publishing):
    """Return nested semantic validation errors for an already shaped definition."""
    try:
        return _validate_definition(definition, publishing)
    except _LimitExceeded as limit:
        return {"sections": [str(limit)]}


def _validate_definition(definition, publishing):
    errors = {}
    seen_ids = set()
    fields_by_id = {}
    rows = []
    keys = {}
    totals = {"fields": 0, "options": 0}

    def register_id(value, path):
        if not _is_uuid(value):
            errors[path] = ["Must be a UUID."]
        elif value in seen_ids:
            errors[path] = ["ID must be unique within the definition."]
        else:
            seen_ids.add(value)

    def count_field():
        totals["fields"] += 1
        if totals["fields"] > MAX_FIELDS:
            raise _LimitExceeded("A component may contain at most 1,000 fields and table rows.")

    def check_data_key(item, path, *, namespace, owner):
        """Validate a key in `namespace` (the shared output keys or one table's column keys)."""
        key = item.get("key", "").strip()
        if key:
            if key in namespace:
                errors[f"{path}.key"] = [f"Data key is already used by {owner} at {namespace[key]}."]
            else:
                namespace[key] = f"{path}.key"
        if publishing:
            if not key:
                errors[f"{path}.key"] = ["A data key is required before publishing."]
            elif not _KEY.fullmatch(key):
                errors[f"{path}.key"] = ["Use lowercase letters, digits and underscores; start with a letter."]
            if not item.get("label", "").strip():
                errors[f"{path}.label"] = ["A label is required before publishing."]
        return key

    def check_options(options, path, *, is_select):
        option_values = set()
        for option_index, option in enumerate(options):
            totals["options"] += 1
            if totals["options"] > MAX_OPTIONS:
                raise _LimitExceeded("A component may contain at most 5,000 options.")
            option_path = f"{path}.{option_index}"
            register_id(option.get("id"), f"{option_path}.id")
            value = option.get("value", "").strip()
            if value:
                if value in option_values:
                    errors[f"{option_path}.value"] = ["Option values must be unique."]
                option_values.add(value)
            if publishing and is_select and (not option.get("label", "").strip() or not value):
                errors[option_path] = ["Option labels and values are required before publishing."]
        if not is_select and options:
            errors[path] = ["Only select and radio fields, and select columns, can have options."]

    def check_table(group, group_path):
        table = group.get("table")
        if group.get("kind", "fields") == "table":
            if table is None:
                errors[f"{group_path}.table"] = ["A coverage table group needs table settings."]
                return
            if group.get("fields"):
                errors[f"{group_path}.fields"] = ["Coverage table groups cannot contain fields."]
        elif table is not None:
            errors[f"{group_path}.table"] = ["Only coverage table groups can have table settings."]
        if table is None:
            return
        table_path = f"{group_path}.table"
        columns_by_id = {}
        column_keys = {}
        for column_index, column in enumerate(table["columns"]):
            path = f"{table_path}.columns.{column_index}"
            register_id(column["id"], f"{path}.id")
            columns_by_id[column["id"]] = column
            if column["key"].strip() == "included":
                errors[f"{path}.key"] = ["'included' is reserved for the included checkbox column."]
            else:
                check_data_key(column, path, namespace=column_keys, owner="column")
            check_options(column["options"], f"{path}.options", is_select=column["type"] == "select")
        if publishing:
            if not table["rows"]:
                errors[f"{table_path}.rows"] = ["Add at least one row before publishing."]
            if not table["columns"] and not table["included_column"]:
                errors[f"{table_path}.columns"] = [
                    "Add a column or the included checkbox before publishing."
                ]
            if table["included_column"] and not table["included_label"].strip():
                errors[f"{table_path}.included_label"] = ["Label the included column before publishing."]
        for row_index, row in enumerate(table["rows"]):
            count_field()
            path = f"{table_path}.rows.{row_index}"
            register_id(row["id"], f"{path}.id")
            check_data_key(row, path, namespace=keys, owner="a field or row")
            rows.append((row, path))
            not_applicable = row["na_column_ids"]
            if len(set(not_applicable)) != len(not_applicable):
                errors[f"{path}.na_column_ids"] = ["List each N/A column once."]
            elif any(column_id not in columns_by_id for column_id in not_applicable):
                errors[f"{path}.na_column_ids"] = ["N/A columns must belong to this table."]
            overridden = set()
            for override_index, override in enumerate(row["option_overrides"]):
                override_path = f"{path}.option_overrides.{override_index}"
                column_id = override["column_id"]
                column = columns_by_id.get(column_id)
                if column is None or column["type"] != "select":
                    errors[f"{override_path}.column_id"] = [
                        "Option overrides must reference a select column in this table."
                    ]
                elif column_id in not_applicable:
                    errors[f"{override_path}.column_id"] = ["An N/A column cannot have row options."]
                elif column_id in overridden:
                    errors[f"{override_path}.column_id"] = ["Override each column at most once."]
                overridden.add(column_id)
                check_options(override["options"], f"{override_path}.options", is_select=True)
            if not publishing:
                continue
            applicable = [column for column in table["columns"] if column["id"] not in not_applicable]
            if not applicable and not table["included_column"]:
                errors[f"{path}.na_column_ids"] = [
                    "A row needs an applicable column or the included checkbox."
                ]
            for column in applicable:
                if column["type"] != "select":
                    continue
                override = next(
                    (item for item in row["option_overrides"] if item["column_id"] == column["id"]),
                    None,
                )
                if not (override["options"] if override else column["options"]):
                    errors[f"{path}.option_overrides"] = [
                        f"Add options for {column['label'] or column['key'] or 'the select column'} "
                        "before publishing."
                    ]

    for section_index, section in enumerate(definition.get("sections", [])):
        section_path = f"sections.{section_index}"
        register_id(section.get("id"), f"{section_path}.id")
        for group_index, group in enumerate(section.get("groups", [])):
            group_path = f"{section_path}.groups.{group_index}"
            register_id(group.get("id"), f"{group_path}.id")
            if group.get("column", 1) > section.get("columns", 1):
                errors[f"{group_path}.column"] = ["Group column exceeds its section column count."]
            for field_index, field in enumerate(group.get("fields", [])):
                count_field()
                path = f"{group_path}.fields.{field_index}"
                register_id(field.get("id"), f"{path}.id")
                fields_by_id[field.get("id")] = (field, path)
                check_data_key(field, path, namespace=keys, owner="a field or row")
                is_select = field.get("type") in CHOICE_FIELD_TYPES
                check_options(field.get("options", []), f"{path}.options", is_select=is_select)
                if publishing and is_select and not field.get("options"):
                    errors[f"{path}.options"] = ["Add at least one option before publishing."]
            check_table(group, group_path)

    if publishing and not fields_by_id and not rows:
        errors["sections"] = ["Add at least one field or table row before publishing."]

    def check_source(field, path):
        """Validate a locked field's account/member data source."""
        source = field.get("source")
        if not source:
            return
        source_path = f"{path}.source"
        entity, attribute = source["entity"], source["attribute"]
        attribute_type = SOURCE_ATTRIBUTES[entity].get(attribute)
        if attribute_type is None:
            errors[f"{source_path}.attribute"] = [f"Choose a valid {entity} attribute."]
        elif attribute_type != field.get("type"):
            errors[f"{source_path}.attribute"] = [
                f"The {attribute.replace('_', ' ')} attribute needs a {attribute_type} field."
            ]
        member_address = entity == "member" and attribute == "address"
        if source.get("address_type") is not None and not member_address:
            errors[f"{source_path}.address_type"] = ["Only member addresses choose an address type."]
        elif member_address and publishing and source.get("address_type") is None:
            errors[f"{source_path}.address_type"] = [
                "Choose which member address to use before publishing."
            ]
        picker_id = source.get("picker_field_id")
        if entity == "account":
            if picker_id is not None:
                errors[f"{source_path}.picker_field_id"] = ["Account sources do not use a member picker."]
        elif picker_id is None:
            if publishing:
                errors[f"{source_path}.picker_field_id"] = [
                    "Choose the member picker this field reads from before publishing."
                ]
        elif fields_by_id.get(picker_id, ({},))[0].get("type") != "member":
            errors[f"{source_path}.picker_field_id"] = ["Data source must reference a member picker field."]

    for field_id, (field, path) in fields_by_id.items():
        check_source(field, path)

    def check_condition(rule, path, owner_id):
        """Validate a show_when rule; return the controller ID when the reference is usable."""
        controller_id = rule.get("field_id")
        source_entry = fields_by_id.get(controller_id)
        if source_entry is None:
            errors[f"{path}.show_when.field_id"] = ["Condition references a missing field."]
            return None
        if controller_id == owner_id:
            errors[f"{path}.show_when.field_id"] = ["A field cannot control its own visibility."]
            return None
        source = source_entry[0]
        source_type = source["type"]
        operator = rule.get("operator")
        if source_type == "member" and operator not in ("truthy", "falsy"):
            errors[f"{path}.show_when.operator"] = [
                "Member picker conditions can only check whether a member is chosen."
            ]
            return controller_id
        if operator in ("truthy", "falsy"):
            if "value" in rule:
                errors[f"{path}.show_when.value"] = ["Truthy and falsy conditions do not use a comparison value."]
            return controller_id
        if "value" not in rule:
            errors[f"{path}.show_when.value"] = ["A comparison value is required."]
            return controller_id
        value = rule["value"]
        if source_type == "address":
            if value not in PROVINCES:
                errors[f"{path}.show_when.value"] = ["Address conditions compare a province code."]
            return controller_id
        valid = (
            isinstance(value, bool) if source_type == "checkbox"
            else isinstance(value, (int, float)) and not isinstance(value, bool) if source_type in ("number", "currency")
            else isinstance(value, str) and len(value) <= 200
        )
        if not valid:
            errors[f"{path}.show_when.value"] = [f"Comparison value must match the controller's {source_type} type."]
        elif source_type in CHOICE_FIELD_TYPES and value and value not in {
            option["value"] for option in source.get("options", [])
        }:
            errors[f"{path}.show_when.value"] = ["Comparison value must match an option value."]
        return controller_id

    graph = {}
    for field_id, (field, path) in fields_by_id.items():
        if field.get("show_when"):
            controller_id = check_condition(field["show_when"], path, field_id)
            if controller_id is not None:
                graph[field_id] = controller_id
    # Rows may only be controlled by regular fields, which cannot depend on rows, so no cycles.
    for row, path in rows:
        if row.get("show_when"):
            check_condition(row["show_when"], path, row["id"])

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
