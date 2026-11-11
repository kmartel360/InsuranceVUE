"""Strict request schemas for Coverage Builder Rewrite forms."""

from marshmallow import (
    RAISE,
    Schema,
    ValidationError,
    fields,
    pre_load,
    validate,
    validates_schema,
)

from app.api.coverage_builder_rewrite_page_schemas import check_placement_identity
from app.api.coverage_builder_rewrite_schemas import (
    OPERATORS,
    StrictInteger,
)


MAX_PAGES = 50
MAX_SPECIALTY_PAGES = 50
_LIMITS = {
    "pages": (MAX_PAGES, "A form may contain at most {limit} pages."),
    "specialty_pages": (MAX_SPECIALTY_PAGES, "A form may offer at most {limit} specialty pages."),
}


class RewriteFormVisibilityRuleSchema(Schema):
    class Meta:
        unknown = RAISE

    page_placement_id = fields.String(required=True, validate=validate.Length(equal=36))
    component_placement_id = fields.String(required=True, validate=validate.Length(equal=36))
    field_id = fields.String(required=True, validate=validate.Length(equal=36))
    operator = fields.String(required=True, validate=validate.OneOf(OPERATORS))
    value = fields.Raw(allow_none=False)


class RewriteFormPlacementSchema(Schema):
    class Meta:
        unknown = RAISE

    id = fields.String(required=True, validate=validate.Length(equal=36))
    key = fields.String(required=True, allow_none=False, validate=validate.Length(max=100))
    page_id = StrictInteger(required=True, validate=validate.Range(min=1))
    version = StrictInteger(required=True, validate=validate.Range(min=1))
    scope = fields.String(
        load_default="policy",
        validate=validate.OneOf(["policy", "location"]),
    )
    show_when = fields.Nested(RewriteFormVisibilityRuleSchema)


class RewriteFormDefinitionSchema(Schema):
    class Meta:
        unknown = RAISE

    schema_version = StrictInteger(required=True, validate=validate.Equal(1))
    pages = fields.List(fields.Nested(RewriteFormPlacementSchema), required=True)
    specialty_pages = fields.List(fields.Nested(RewriteFormPlacementSchema), required=True)

    @pre_load
    def check_resource_limits(self, data, **kwargs):
        """Bound each list before Marshmallow deserializes every placement."""
        if isinstance(data, dict):
            for name, (limit, message) in _LIMITS.items():
                placements = data.get(name)
                if isinstance(placements, list) and len(placements) > limit:
                    raise ValidationError({name: [message.format(limit=limit)]})
        return data

    @validates_schema
    def validate_definition(self, data, **kwargs):
        issues = validate_form_definition(data, publishing=False)
        if issues:
            raise ValidationError(issues)


class RewriteFormDraftSchema(Schema):
    class Meta:
        unknown = RAISE

    name = fields.String(required=True, allow_none=False, validate=validate.Length(min=1, max=200))
    description = fields.String(required=True, allow_none=False, validate=validate.Length(max=2000))
    definition = fields.Nested(RewriteFormDefinitionSchema, required=True)

    @validates_schema
    def validate_name(self, data, **kwargs):
        if not data.get("name", "").strip():
            raise ValidationError({"name": ["Name must contain a non-whitespace character."]})


class RewriteFormSaveSchema(RewriteFormDraftSchema):
    version = StrictInteger(required=True, validate=validate.Range(min=1))


def validate_form_definition(definition, *, publishing):
    """Return semantic validation errors, keyed by path, for an already shaped definition.

    Regular and specialty placements share one id/key namespace, because a policy
    stores its answers per placement key. A page can appear only once in a form.
    """
    errors = {}
    ids = set()
    keys = {}
    pages = {}
    for list_name in ("pages", "specialty_pages"):
        for index, placement in enumerate(definition[list_name]):
            path = f"{list_name}.{index}"
            check_placement_identity(placement, path, ids, keys, errors, scope="form")
            page_id = placement["page_id"]
            if page_id in pages:
                errors[f"{path}.page_id"] = [
                    f"This page is already in the form at {pages[page_id]}."
                ]
            else:
                pages[page_id] = f"{path}.page_id"
    if publishing and not definition["pages"]:
        errors["pages"] = ["Add at least one page before publishing."]
    return errors


def validate_published_form_definition(definition):
    errors = validate_form_definition(definition, publishing=True)
    if errors:
        raise ValidationError({"definition": errors})
