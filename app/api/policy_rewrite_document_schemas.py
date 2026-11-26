"""DEPRECATED(modernization): Superseded by Pydantic v2 schemas in ``app/schemas/policy_rewrite_documents.py`` (Track B Slice B1)."""

import re

from marshmallow import RAISE, Schema, ValidationError, fields, validate, validates_schema
from app.services.policy.rewrite_documents.mapping import MappingValue


_INPUT_KEY = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,63}$")
_CONTRACT_TYPES = ["auto", "home", "commercial", "form", "template"]
_SELECTION_TYPES = ["policy", "vehicle", "location"]
_PURPOSES = (
    "declarations",
    "change_letter",
    "cancellation_letter",
    "renewal_letter",
    "pink_card",
    "certificate",
    "insurer_form",
    "other",
)


class RewriteDocumentInputOptionSchema(Schema):
    class Meta:
        unknown = RAISE

    label = fields.String(required=True, validate=validate.Length(min=1, max=160))
    value = fields.String(required=True, validate=validate.Length(min=1, max=160))


class RewriteDocumentInputFieldSchema(Schema):
    class Meta:
        unknown = RAISE

    key = fields.String(required=True, validate=validate.Regexp(_INPUT_KEY))
    label = fields.String(required=True, validate=validate.Length(min=1, max=160))
    type = fields.String(
        required=True,
        validate=validate.OneOf(["text", "date", "number", "checkbox", "entity", "choice"]),
    )
    required = fields.Boolean(load_default=False)
    sensitive = fields.Boolean(load_default=False)
    entity_type = fields.String(
        allow_none=True,
        load_default=None,
        validate=validate.OneOf(["additional_interest"]),
    )
    multiple = fields.Boolean(load_default=False)
    section = fields.String(validate=validate.Length(max=100))
    width = fields.String(validate=validate.OneOf(["full", "half", "third"]))
    help_text = fields.String(validate=validate.Length(max=500))
    options = fields.List(
        fields.Nested(RewriteDocumentInputOptionSchema), validate=validate.Length(min=1, max=100),
    )
    min = fields.Float(allow_nan=False)
    max = fields.Float(allow_nan=False)
    integer = fields.Boolean()

    @validates_schema
    def validate_entity_kind(self, data, **kwargs):
        if data["type"] == "choice":
            options = data.get("options", [])
            if not options or len({option["value"] for option in options}) != len(options):
                raise ValidationError({"options": ["Add distinct choices with labels and PDF values."]})
        elif "options" in data:
            raise ValidationError({"options": ["Only choice inputs can configure options."]})
        if any(key in data for key in ("min", "max", "integer")):
            if data["type"] != "number":
                raise ValidationError({"type": ["Only number inputs can configure numeric limits."]})
            if data.get("min", float("-inf")) > data.get("max", float("inf")):
                raise ValidationError({"max": ["The maximum must be at least the minimum."]})
        if data["type"] == "entity":
            if data.get("entity_type") != "additional_interest":
                raise ValidationError({"entity_type": ["Entity inputs must use an allowed contact source."]})
            if data["multiple"]:
                raise ValidationError({"multiple": ["Document contact pickers allow one contact."]})
        elif data.get("entity_type") is not None or data["multiple"]:
            raise ValidationError({"entity_type": ["Only entity inputs can configure a contact source."]})


class RewriteDocumentTemplateCreateSchema(Schema):
    class Meta:
        unknown = RAISE

    name = fields.String(required=True, validate=validate.Length(min=1, max=200))
    description = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=2000))
    purpose = fields.String(required=True, validate=validate.OneOf(_PURPOSES))
    selection_type = fields.String(load_default="policy", validate=validate.OneOf(_SELECTION_TYPES))
    contract_type = fields.String(
        allow_none=True,
        load_default=None,
        validate=validate.OneOf(_CONTRACT_TYPES),
    )
    form_id = fields.Integer(allow_none=True, load_default=None, strict=True, validate=validate.Range(min=1))
    form_version = fields.Integer(allow_none=True, load_default=None, strict=True, validate=validate.Range(min=1))
    line_of_business_id = fields.Integer(
        allow_none=True, load_default=None, strict=True, validate=validate.Range(min=1),
    )
    document_category_id = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))
    replaces_template_id = fields.Integer(
        allow_none=True, load_default=None, strict=True, validate=validate.Range(min=1),
    )
    field_mappings = fields.Dict(
        keys=fields.String(validate=validate.Length(min=1, max=256)),
        values=MappingValue(),
        load_default=dict,
    )
    input_fields = fields.List(
        fields.Nested(RewriteDocumentInputFieldSchema),
        load_default=list,
        validate=validate.Length(max=100),
    )
    blank_fields = fields.List(
        fields.String(validate=validate.Length(min=1, max=256)), load_default=list,
    )

    @validates_schema
    def unique_input_keys(self, data, **kwargs):
        keys = [field["key"] for field in data.get("input_fields", [])]
        if len(keys) != len(set(keys)):
            raise ValidationError({"input_fields": ["Input field keys must be unique."]})


class RewriteDocumentTemplateUpdateSchema(Schema):
    class Meta:
        unknown = RAISE

    name = fields.String(validate=validate.Length(min=1, max=200))
    description = fields.String(allow_none=True, validate=validate.Length(max=2000))
    purpose = fields.String(validate=validate.OneOf(_PURPOSES))
    selection_type = fields.String(validate=validate.OneOf(_SELECTION_TYPES))
    contract_type = fields.String(
        allow_none=True, validate=validate.OneOf(_CONTRACT_TYPES),
    )
    form_id = fields.Integer(allow_none=True, strict=True, validate=validate.Range(min=1))
    form_version = fields.Integer(allow_none=True, strict=True, validate=validate.Range(min=1))
    line_of_business_id = fields.Integer(
        allow_none=True, strict=True, validate=validate.Range(min=1),
    )
    document_category_id = fields.Integer(strict=True, validate=validate.Range(min=1))
    field_mappings = fields.Dict(
        keys=fields.String(validate=validate.Length(min=1, max=256)),
        values=MappingValue(),
    )
    input_fields = fields.List(
        fields.Nested(RewriteDocumentInputFieldSchema),
        validate=validate.Length(max=100),
    )
    blank_fields = fields.List(fields.String(validate=validate.Length(min=1, max=256)))
    is_active = fields.Boolean()

    @validates_schema
    def unique_input_keys(self, data, **kwargs):
        keys = [field["key"] for field in data.get("input_fields", [])]
        if len(keys) != len(set(keys)):
            raise ValidationError({"input_fields": ["Input field keys must be unique."]})


class RewriteDocumentGenerateSchema(Schema):
    class Meta:
        unknown = RAISE

    template_id = fields.Integer(required=True, strict=True, validate=validate.Range(min=1))
    inputs = fields.Dict(keys=fields.String(), values=fields.Raw(allow_none=True), load_default=dict)
    selection_key = fields.String(validate=validate.Length(min=1, max=128))
    overflow_confirmation = fields.String(validate=validate.Regexp(r"^[a-f0-9]{64}$"))


class RewriteAutoRemarksPrintSchema(Schema):
    class Meta:
        unknown = RAISE

    saved_quote = fields.Boolean(load_default=False)
    revision_id = fields.Integer(validate=validate.Range(min=1))
    version = fields.Integer(validate=validate.Range(min=1))

    @validates_schema
    def validate_source(self, data, **kwargs):
        if int(data["saved_quote"]) + int("revision_id" in data) != 1:
            raise ValidationError("Select exactly one saved source or recorded revision.")
        if data["saved_quote"] and "version" not in data:
            raise ValidationError({"version": ["Reload the saved quote or policy before printing."]})


class RewriteAutoQuoteProposalQuerySchema(Schema):
    class Meta:
        unknown = RAISE

    saved_quote = fields.Boolean(load_default=None)
    revision_id = fields.Integer(validate=validate.Range(min=1))
    version = fields.Integer(validate=validate.Range(min=1))
    inline = fields.Boolean(load_default=False)

    @validates_schema
    def validate_source(self, data, **kwargs):
        has_revision = "revision_id" in data
        saved_flag = data.get("saved_quote")
        if saved_flag is True and has_revision:
            raise ValidationError("Select either the saved quote or a recorded revision, not both.")
        if saved_flag is False and not has_revision:
            raise ValidationError("Select either the saved quote or a recorded revision.")
        if has_revision and "version" in data:
            raise ValidationError({"version": ["Version is only used when printing the current saved quote."]})


class RewriteLiabilitySlipsGenerateSchema(Schema):
    class Meta:
        unknown = RAISE

    vehicle_keys = fields.List(
        fields.String(validate=validate.Length(min=1, max=128)),
        required=True, validate=validate.Length(min=1),
    )
    saved_quote = fields.Boolean(load_default=False)
    revision_id = fields.Integer(strict=True, validate=validate.Range(min=1))
    version = fields.Integer(strict=True, validate=validate.Range(min=1))

    @validates_schema
    def validate_source_and_selection(self, data, **kwargs):
        if int(data["saved_quote"]) + int("revision_id" in data) != 1:
            raise ValidationError("Select exactly one saved quote or issued revision.")
        if data["saved_quote"] and "version" not in data:
            raise ValidationError({"version": ["Reload the saved source before generating slips."]})
        if len(data["vehicle_keys"]) != len(set(data["vehicle_keys"])):
            raise ValidationError({"vehicle_keys": ["Select each vehicle only once."]})


class RewriteDocumentTemplateQuerySchema(Schema):
    class Meta:
        unknown = RAISE

    purpose = fields.String(validate=validate.OneOf(_PURPOSES))
    contract_type = fields.String(validate=validate.OneOf(_CONTRACT_TYPES))
    form_id = fields.Integer(validate=validate.Range(min=1))
    form_version = fields.Integer(validate=validate.Range(min=1))
    line_of_business_id = fields.Integer(validate=validate.Range(min=1))
    include_inactive = fields.Boolean(load_default=False)


class RewriteDocumentFieldCatalogueQuerySchema(Schema):
    class Meta:
        unknown = RAISE

    contract_type = fields.String(validate=validate.OneOf(_CONTRACT_TYPES))
    form_id = fields.Integer(validate=validate.Range(min=1))
    form_version = fields.Integer(validate=validate.Range(min=1))
    line_of_business_id = fields.Integer(validate=validate.Range(min=1))
    selection_type = fields.String(load_default="policy", validate=validate.OneOf(_SELECTION_TYPES))


class RewriteDocumentFieldQuerySchema(Schema):
    class Meta:
        unknown = RAISE

    revision_id = fields.Integer(validate=validate.Range(min=1))
    cancellation_id = fields.Integer(validate=validate.Range(min=1))
    saved_quote = fields.Boolean(load_default=False)

    @validates_schema
    def one_source(self, data, **kwargs):
        if sum((("revision_id" in data), ("cancellation_id" in data), data.get("saved_quote", False))) != 1:
            raise ValidationError("Select exactly one saved quote, revision or cancellation.")
