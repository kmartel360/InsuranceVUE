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
    "checkbox_group",
    "label",
    "spacer",
)
DISPLAY_FIELD_TYPES = ("spacer", "label")
# Single-choice field types: they share options, stored values and condition semantics.
CHOICE_FIELD_TYPES = ("select", "radio")
# Field types that own options; checkbox groups store a list of the ticked option values.
OPTION_FIELD_TYPES = (*CHOICE_FIELD_TYPES, "checkbox_group")
# Repeating items listed one per line render their fields side by side, so only compact types fit.
LINE_FIELD_TYPES = ("text", "number", "currency", "date", "select", "checkbox", "member")
# Answers that can label a repeating item, e.g. "Vehicle 1 · 2019 Honda Civic".
TITLE_FIELD_TYPES = ("text", "number", "currency", "date", "select", "radio")
RADIO_LAYOUTS = ("horizontal", "vertical")
LABEL_DISPLAYS = ("visible", "hidden", "hidden_full_width")
ROW_INPUT_TYPES = ("text", "number", "currency")
REPEAT_LAYOUTS = ("stacked", "line")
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
GROUP_KINDS = ("fields", "table", "repeat")
OPERATORS = ("equals", "not_equals", "truthy", "falsy", "contains", "not_contains")
MAX_FIELDS = 1000
MAX_OPTIONS = 5000
MAX_TABLE_COLUMNS = 6
MAX_TABLE_ROWS = 100
MAX_ROW_INPUTS = 3
MAX_REPEAT_ITEMS = 25
MAX_LINE_FIELDS = 6
MAX_TITLE_FIELDS = 3
MAX_UNIT_LENGTH = 20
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


class CellSpan(fields.Field):
    def _deserialize(self, value, attr, data, **kwargs):
        if value == "full" or (type(value) is int and 1 <= value <= 4):
            return value
        raise ValidationError("Use 1 to 4 cells or 'full'.")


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
    # Defaults keep drafts saved before label display, field columns and units loadable.
    label_display = fields.String(load_default="visible", validate=validate.OneOf(LABEL_DISPLAYS))
    column = StrictInteger(load_default=1, validate=validate.OneOf((1, 2)))
    cell_span = CellSpan(load_default=1)
    new_line = StrictBoolean(load_default=False)
    unit = fields.String(
        load_default="", allow_none=False, validate=validate.Length(max=MAX_UNIT_LENGTH)
    )
    use_grouping = StrictBoolean(load_default=False)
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
    use_grouping = StrictBoolean(load_default=False)
    options = fields.List(fields.Nested(RewriteOptionSchema), required=True, validate=validate.Length(max=50))


class RewriteRowInputSchema(Schema):
    """An extra input owned by one coverage line, e.g. the square footage of an outbuilding."""

    class Meta:
        unknown = RAISE

    id = fields.String(required=True, validate=validate.Length(equal=36))
    key = fields.String(required=True, allow_none=False, validate=validate.Length(max=100))
    label = fields.String(required=True, allow_none=False, validate=validate.Length(max=200))
    type = fields.String(required=True, validate=validate.OneOf(ROW_INPUT_TYPES))
    unit = fields.String(
        load_default="", allow_none=False, validate=validate.Length(max=MAX_UNIT_LENGTH)
    )
    use_grouping = StrictBoolean(load_default=False)


class RewriteTableRowSchema(Schema):
    class Meta:
        unknown = RAISE

    id = fields.String(required=True, validate=validate.Length(equal=36))
    type = fields.String(load_default="coverage", validate=validate.OneOf(("coverage", "spacer")))
    # Omitted on older definitions: inherit the table's included_column setting.
    included_checkbox = StrictBoolean()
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
    # Defaults keep drafts saved before row inputs loadable.
    inputs = fields.List(
        fields.Nested(RewriteRowInputSchema),
        load_default=list,
        validate=validate.Length(max=MAX_ROW_INPUTS),
    )
    show_when = fields.Nested(RewriteConditionSchema)


class RewriteTableSchema(Schema):
    class Meta:
        unknown = RAISE

    row_header = fields.String(required=True, allow_none=False, validate=validate.Length(max=100))
    included_column = StrictBoolean(required=True)
    included_label = fields.String(required=True, allow_none=False, validate=validate.Length(max=100))
    # "left" puts the checkbox before the coverage name; older drafts keep it on the right.
    included_position = fields.String(load_default="right", validate=validate.OneOf(("left", "right")))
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


class RewriteRepeatSchema(Schema):
    """Settings for a group whose fields repeat once per item, e.g. one block per vehicle."""

    class Meta:
        unknown = RAISE

    key = fields.String(required=True, allow_none=False, validate=validate.Length(max=100))
    item_label = fields.String(required=True, allow_none=False, validate=validate.Length(max=100))
    min_items = StrictInteger(required=True, validate=validate.Range(min=0, max=MAX_REPEAT_ITEMS))
    max_items = StrictInteger(required=True, validate=validate.Range(min=1, max=MAX_REPEAT_ITEMS))
    layout = fields.String(required=True, validate=validate.OneOf(REPEAT_LAYOUTS))
    title_field_ids = fields.List(
        fields.String(validate=validate.Length(equal=36)),
        required=True,
        validate=validate.Length(max=MAX_TITLE_FIELDS),
    )


class RewriteGroupSchema(Schema):
    class Meta:
        unknown = RAISE

    id = fields.String(required=True, validate=validate.Length(equal=36))
    title = fields.String(required=True, allow_none=False, validate=validate.Length(max=200))
    column = StrictInteger(required=True, validate=validate.OneOf((1, 2)))
    # Defaults keep drafts saved before tones, coverage tables, spans and field columns loadable.
    tone = fields.String(load_default="neutral", validate=validate.OneOf(GROUP_TONES))
    kind = fields.String(load_default="fields", validate=validate.OneOf(GROUP_KINDS))
    span = StrictBoolean(load_default=False)
    field_columns = StrictInteger(load_default=1, validate=validate.OneOf((1, 2, 3, 4)))
    field_layout = fields.String(load_default="columns", validate=validate.OneOf(("columns", "rows")))
    label_placement = fields.String(validate=validate.OneOf(("beside", "above")))
    table = fields.Nested(RewriteTableSchema)
    repeat = fields.Nested(RewriteRepeatSchema)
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
                    add_fields(
                        len(items(row, "inputs", MAX_ROW_INPUTS, "A row may have at most 3 extra inputs."))
                    )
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


def row_has_included(table, row):
    return row.get("type", "coverage") != "spacer" and row.get(
        "included_checkbox", table["included_column"]
    )


def validate_definition(definition, *, publishing):
    """Return nested semantic validation errors for an already shaped definition."""
    try:
        return _validate_definition(definition, publishing)
    except _LimitExceeded as limit:
        return {"sections": [str(limit)]}


def _validate_definition(definition, publishing):
    errors = {}
    seen_ids = set()
    # Field ID -> (field, path, scope); scope is None at the top level or the repeating group's ID.
    fields_by_id = {}
    rows = []
    keys = {}
    totals = {"fields": 0, "options": 0}
    shared_owner = "a field, row or repeating group"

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

    def check_data_key(item, path, *, namespace, owner, label="label"):
        """Validate a key in `namespace`: shared output keys, a table row's keys or a repeating item's keys."""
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
            if not item.get(label, "").strip():
                errors[f"{path}.{label}"] = ["A label is required before publishing."]
        return key

    def check_options(options, path, *, has_options):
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
            if publishing and has_options and (not option.get("label", "").strip() or not value):
                errors[option_path] = ["Option labels and values are required before publishing."]
        if not has_options and options:
            errors[path] = [
                "Only select, radio and checkbox group fields, and select columns, can have options."
            ]

    def check_unit(item, path):
        if item.get("unit") and item.get("type") != "number":
            errors[f"{path}.unit"] = ["Only number inputs show a unit."]

    def check_grouping(item, path):
        if item.get("use_grouping") and item.get("type") != "number":
            errors[f"{path}.use_grouping"] = [
                "Thousands separators can only be configured for number inputs."
            ]

    def check_field(field, path, *, namespace, owner, field_columns, field_layout):
        field_type = field.get("type")
        if field_type == "spacer":
            if field.get("key") or field.get("label"):
                errors[path] = ["Blank rows have no data key or label."]
            if field.get("required"):
                errors[f"{path}.required"] = ["Blank rows cannot be required."]
            if field.get("source"):
                errors[f"{path}.source"] = ["Blank rows cannot read account or member data."]
        elif field_type == "label":
            if field.get("key"):
                errors[f"{path}.key"] = ["Labels have no data key."]
            if field.get("required"):
                errors[f"{path}.required"] = ["Labels cannot be required."]
            if field.get("source"):
                errors[f"{path}.source"] = ["Labels cannot read account or member data."]
            if publishing and not field.get("label", "").strip():
                errors[f"{path}.label"] = ["Label text is required before publishing."]
        else:
            check_data_key(field, path, namespace=namespace, owner=owner)
        has_options = field_type in OPTION_FIELD_TYPES
        check_options(field.get("options", []), f"{path}.options", has_options=has_options)
        if publishing and has_options and not field.get("options"):
            errors[f"{path}.options"] = ["Add at least one option before publishing."]
        check_unit(field, path)
        check_grouping(field, path)
        if field_layout == "rows":
            span = field.get("cell_span", 1)
            if isinstance(span, int) and span > field_columns:
                errors[f"{path}.cell_span"] = ["Cell width exceeds the number of fields per line."]
        elif field.get("column", 1) > field_columns:
            errors[f"{path}.column"] = ["Field column exceeds its group's field column count."]

    def check_row_inputs(row, path, column_keys):
        # Row outputs merge column cells, the included flag and the row's own inputs.
        namespace = dict(column_keys)
        for input_index, row_input in enumerate(row["inputs"]):
            count_field()
            input_path = f"{path}.inputs.{input_index}"
            register_id(row_input["id"], f"{input_path}.id")
            if row_input["key"].strip() == "included":
                errors[f"{input_path}.key"] = ["'included' is reserved for the included checkbox."]
            else:
                check_data_key(
                    row_input, input_path, namespace=namespace, owner="a column or another input"
                )
            check_unit(row_input, input_path)
            check_grouping(row_input, input_path)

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
            check_options(column["options"], f"{path}.options", has_options=column["type"] == "select")
            check_grouping(column, path)
        coverage_rows = [row for row in table["rows"] if row.get("type") != "spacer"]
        has_included = any(row_has_included(table, row) for row in coverage_rows)
        if publishing:
            if not coverage_rows:
                errors[f"{table_path}.rows"] = ["Add at least one coverage row before publishing."]
            if not table["columns"] and not has_included:
                errors[f"{table_path}.columns"] = [
                    "Add a column or the included checkbox before publishing."
                ]
            if has_included and not table["included_label"].strip():
                errors[f"{table_path}.included_label"] = ["Label the included column before publishing."]
        for row_index, row in enumerate(table["rows"]):
            count_field()
            path = f"{table_path}.rows.{row_index}"
            register_id(row["id"], f"{path}.id")
            if row.get("type") == "spacer":
                if row["key"] or row["label"]:
                    errors[path] = ["Blank rows have no data key or label."]
                if row["required"] or row.get("included_checkbox"):
                    errors[path] = ["Blank rows cannot be required or have an Included checkbox."]
                if (
                    row["inputs"] or row["na_column_ids"] or row["option_overrides"]
                    or row.get("show_when")
                ):
                    errors[path] = ["Blank rows cannot have inputs, cell settings or conditions."]
                continue
            check_data_key(row, path, namespace=keys, owner=shared_owner)
            rows.append((row, path))
            check_row_inputs(row, path, column_keys)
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
                check_options(override["options"], f"{override_path}.options", has_options=True)
            if not publishing:
                continue
            applicable = [column for column in table["columns"] if column["id"] not in not_applicable]
            if not applicable and not row_has_included(table, row) and not row["inputs"]:
                errors[f"{path}.na_column_ids"] = [
                    "A row needs an applicable column, an extra input or the included checkbox."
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

    def check_repeat(group, group_path):
        repeat = group["repeat"]
        repeat_path = f"{group_path}.repeat"
        check_data_key(
            repeat, repeat_path, namespace=keys, owner=shared_owner, label="item_label"
        )
        if repeat["min_items"] > repeat["max_items"]:
            errors[f"{repeat_path}.min_items"] = ["The minimum cannot exceed the maximum."]
        if repeat["layout"] == "line" and group.get("field_columns", 1) != 1:
            errors[f"{group_path}.field_columns"] = [
                "Items listed one per line already place their fields side by side."
            ]
        group_fields = {field["id"]: field for field in group["fields"]}
        title_ids = repeat["title_field_ids"]
        if len(set(title_ids)) != len(title_ids):
            errors[f"{repeat_path}.title_field_ids"] = ["List each title field once."]
        elif any(
            group_fields.get(field_id, {}).get("type") not in TITLE_FIELD_TYPES
            for field_id in title_ids
        ):
            errors[f"{repeat_path}.title_field_ids"] = [
                "Title fields must be text, number, currency, date, select or radio fields "
                "in this group."
            ]
        if not publishing:
            return
        if not any(field["type"] != "spacer" for field in group["fields"]):
            errors[f"{group_path}.fields"] = [
                "Add at least one field to the repeating group before publishing."
            ]
        elif repeat["layout"] == "line":
            if len(group["fields"]) > MAX_LINE_FIELDS:
                errors[f"{group_path}.fields"] = ["Items listed one per line fit at most 6 fields."]
            elif any(field["type"] not in LINE_FIELD_TYPES for field in group["fields"]):
                errors[f"{group_path}.fields"] = [
                    "Items listed one per line only fit text, number, currency, date, select, "
                    "checkbox and member fields."
                ]

    for section_index, section in enumerate(definition.get("sections", [])):
        section_path = f"sections.{section_index}"
        register_id(section.get("id"), f"{section_path}.id")
        section_columns = section.get("columns", 1)
        for group_index, group in enumerate(section.get("groups", [])):
            group_path = f"{section_path}.groups.{group_index}"
            register_id(group.get("id"), f"{group_path}.id")
            if group.get("column", 1) > section_columns:
                errors[f"{group_path}.column"] = ["Group column exceeds its section column count."]
            if group.get("span"):
                if section_columns != 2:
                    errors[f"{group_path}.span"] = [
                        "Only groups in two-column sections can span both columns."
                    ]
                elif group.get("column", 1) != 1:
                    errors[f"{group_path}.column"] = ["A group spanning both columns starts in column 1."]
            kind = group.get("kind", "fields")
            field_columns = group.get("field_columns", 1)
            field_layout = group.get("field_layout", "columns")
            if field_layout == "columns" and field_columns > 2:
                errors[f"{group_path}.field_columns"] = [
                    "Use row layout for more than two fields per line."
                ]
            if kind == "table" and field_columns != 1:
                errors[f"{group_path}.field_columns"] = ["Coverage tables lay out their own columns."]
            repeat = group.get("repeat")
            scope = None
            if kind == "repeat":
                if repeat is None:
                    errors[f"{group_path}.repeat"] = ["A repeating group needs repeat settings."]
                else:
                    scope = group.get("id")
            elif repeat is not None:
                errors[f"{group_path}.repeat"] = ["Only repeating groups can have repeat settings."]
            # Each repeating item outputs its own record, so its field keys form a separate namespace.
            namespace, owner = (
                (keys, shared_owner)
                if scope is None
                else ({}, "another field in this repeating group")
            )
            for field_index, field in enumerate(group.get("fields", [])):
                count_field()
                path = f"{group_path}.fields.{field_index}"
                register_id(field.get("id"), f"{path}.id")
                fields_by_id[field.get("id")] = (field, path, scope)
                check_field(
                    field, path, namespace=namespace, owner=owner, field_columns=field_columns,
                    field_layout=field_layout,
                )
            check_table(group, group_path)
            if scope is not None:
                check_repeat(group, group_path)

    has_answer_fields = any(field.get("type") != "spacer" for field, _, _ in fields_by_id.values())
    if publishing and not has_answer_fields and not rows:
        errors["sections"] = ["Add at least one field or table row before publishing."]

    def check_source(field, path, scope):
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
        picker = fields_by_id.get(picker_id)
        if entity == "account":
            if picker_id is not None:
                errors[f"{source_path}.picker_field_id"] = ["Account sources do not use a member picker."]
        elif picker_id is None:
            if publishing:
                errors[f"{source_path}.picker_field_id"] = [
                    "Choose the member picker this field reads from before publishing."
                ]
        elif picker is None or picker[0].get("type") != "member":
            errors[f"{source_path}.picker_field_id"] = ["Data source must reference a member picker field."]
        elif picker[2] not in (None, scope):
            errors[f"{source_path}.picker_field_id"] = [
                "A member picker in a repeating group can only fill fields in the same group."
            ]

    for field, path, scope in fields_by_id.values():
        check_source(field, path, scope)

    def check_condition(rule, path, owner_id, scope):
        """Validate a show_when rule; return the controller ID when the reference is usable."""
        controller_id = rule.get("field_id")
        source_entry = fields_by_id.get(controller_id)
        if source_entry is None:
            errors[f"{path}.show_when.field_id"] = ["Condition references a missing field."]
            return None
        if controller_id == owner_id:
            errors[f"{path}.show_when.field_id"] = ["A field cannot control its own visibility."]
            return None
        source, _, controller_scope = source_entry
        if source.get("type") in DISPLAY_FIELD_TYPES:
            errors[f"{path}.show_when.field_id"] = [
                "Labels cannot control visibility." if source["type"] == "label"
                else "Blank rows cannot control visibility."
            ]
            return None
        if controller_scope not in (None, scope):
            errors[f"{path}.show_when.field_id"] = [
                "Fields in a repeating group can only control fields in the same group."
            ]
            return None
        validate_condition_value(rule, source, f"{path}.show_when", errors)
        return controller_id

    graph = {}
    for field_id, (field, path, scope) in fields_by_id.items():
        if field.get("show_when"):
            controller_id = check_condition(field["show_when"], path, field_id, scope)
            if controller_id is not None:
                graph[field_id] = controller_id
    # Rows may only be controlled by top-level fields, which cannot depend on rows, so no cycles.
    for row, path in rows:
        if row.get("show_when"):
            check_condition(row["show_when"], path, row["id"], None)

    visited = set()

    for field_id, (_, path, _) in fields_by_id.items():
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


def validate_condition_value(rule, source, path, errors):
    """Validate a typed visibility condition against its controller field."""
    source_type = source["type"]
    operator = rule.get("operator")
    if source_type in DISPLAY_FIELD_TYPES:
        errors[f"{path}.field_id"] = [
            "Labels cannot control visibility." if source_type == "label"
            else "Blank rows cannot control visibility."
        ]
        return
    if source_type == "member" and operator not in ("truthy", "falsy"):
        errors[f"{path}.operator"] = [
            "Member picker conditions can only check whether a member is chosen."
        ]
        return
    if source_type == "checkbox_group" and operator in ("equals", "not_equals"):
        errors[f"{path}.operator"] = [
            "Checkbox group conditions check whether an option is included."
        ]
        return
    if operator in ("contains", "not_contains") and source_type != "checkbox_group":
        errors[f"{path}.operator"] = ["Only checkbox group conditions check included options."]
        return
    if operator in ("truthy", "falsy"):
        if "value" in rule:
            errors[f"{path}.value"] = [
                "Truthy and falsy conditions do not use a comparison value."
            ]
        return
    if "value" not in rule:
        errors[f"{path}.value"] = ["A comparison value is required."]
        return
    value = rule["value"]
    if source_type == "address":
        if value not in PROVINCES:
            errors[f"{path}.value"] = ["Address conditions compare a province code."]
        return
    valid = (
        isinstance(value, bool)
        if source_type == "checkbox"
        else isinstance(value, (int, float)) and not isinstance(value, bool)
        if source_type in ("number", "currency")
        else isinstance(value, str) and len(value) <= 200
    )
    if not valid:
        errors[f"{path}.value"] = [
            f"Comparison value must match the controller's {source_type} type."
        ]
    elif source_type == "checkbox_group" and not value:
        errors[f"{path}.value"] = ["Choose the option to check for."]
    elif source_type in OPTION_FIELD_TYPES and value and value not in {
        option["value"] for option in source.get("options", [])
    }:
        errors[f"{path}.value"] = ["Comparison value must match an option value."]
