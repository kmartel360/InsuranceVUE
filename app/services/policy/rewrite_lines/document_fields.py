"""Build document-field definitions from a line's request schema."""

from marshmallow import fields


def _label(key, field):
    return (field.metadata or {}).get("label") or key.replace("_", " ").replace("-", " ").title()


def _type(key, field):
    if isinstance(field, fields.Boolean):
        return "boolean"
    if isinstance(field, (fields.Integer, fields.Float)):
        return "number"
    if isinstance(field, fields.Decimal):
        return "currency" if any(
            word in key.lower() for word in ("premium", "limit", "deductible", "amount", "price")
        ) else "number"
    if isinstance(field, (fields.Date, fields.DateTime)):
        return "date"
    return "string"


def schema_fields(schema, prefix="contract"):
    """Return stable paths, including fields in lists with no current rows."""
    definitions = []

    def visit(current_schema, path):
        for key, field in current_schema.fields.items():
            field_path = f"{path}.{key}"
            if isinstance(field, fields.List):
                definitions.append({
                    "path": field_path,
                    "label": _label(key, field),
                    "type": "array",
                })
                inner = field.inner
                if isinstance(inner, fields.Nested):
                    visit(inner.schema, f"{field_path}[]")
            elif isinstance(field, fields.Nested):
                visit(field.schema, field_path)
            elif isinstance(field, fields.Dict):
                continue
            else:
                definitions.append({
                    "path": field_path,
                    "label": _label(key, field),
                    "type": _type(key, field),
                })

    visit(schema, prefix)
    return definitions
