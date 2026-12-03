"""Pydantic v2 API contracts for Policy Rewrite Document Templates, Proposals & Generation."""

from __future__ import annotations

import math
import re
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.validation import LenientModel, PositiveStrictInt, StrictModel


class _StrictQueryModel(BaseModel):
    """Query-parameter model: allows HTTP string->int/bool coercion while rejecting unknown keys."""

    model_config = ConfigDict(extra="forbid", from_attributes=True)

_INPUT_KEY_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,63}$")
_SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
_NOTICE_DAYS_RE = re.compile(r"^\d{1,3}$")


def _validate_notice_days(value: str | int | None) -> str | int | None:
    if value is None:
        return None
    raw = str(value).strip()
    if not raw:
        return None
    if not _NOTICE_DAYS_RE.fullmatch(raw) or int(raw) > 180:
        raise ValueError("Cancellation notice days must be a whole number between 0 and 180.")
    return raw


RewriteDocumentPurposeLiteral = Literal[
    "declarations",
    "change_letter",
    "cancellation_letter",
    "renewal_letter",
    "pink_card",
    "certificate",
    "insurer_form",
    "other",
]
RewriteDocumentContractTypeLiteral = Literal["auto", "home", "commercial", "garage_auto", "form"]
RewriteDocumentSelectionTypeLiteral = Literal["policy", "vehicle", "location"]
RewriteDocumentFileTypeLiteral = Literal["docx", "pdf_form"]
RewriteDocumentInputTypeLiteral = Literal["text", "date", "number", "checkbox", "entity", "choice"]
RewriteDocumentInputWidthLiteral = Literal["full", "half", "third"]
RewritePdfMappingFormatLiteral = Literal[
    "raw", "yes_no", "day", "month", "year", "date", "currency", "number", "join"
]
RewriteDocumentFieldScopeLiteral = Literal["policy", "change", "cancellation"]
RewriteDocumentFieldTypeLiteral = Literal[
    "string", "number", "currency", "date", "boolean", "array"
]


# ---------------------------------------------------------------------------
# Template Metadata & Mapping Rules
# ---------------------------------------------------------------------------


class RewritePdfMappingRule(StrictModel):
    source: str = Field(min_length=1, max_length=512)
    format: RewritePdfMappingFormatLiteral | None = None
    contains: str | None = Field(default=None, min_length=1, max_length=256)
    when: str | None = Field(default=None, min_length=1, max_length=512)
    when_value: str | None = Field(default=None, min_length=1, max_length=512)
    blank_if_missing: bool | None = None
    option_map: dict[str, str] | None = None

    @field_validator("option_map")
    @classmethod
    def _validate_option_map_size(cls, value: dict[str, str] | None) -> dict[str, str] | None:
        if value is not None and len(value) > 100:
            raise ValueError("option_map can contain at most 100 entries.")
        return value

    @model_validator(mode="after")
    def _validate_condition_pair(self) -> RewritePdfMappingRule:
        if self.when_value is not None and self.when is None:
            raise ValueError("Choose the condition's source field.")
        return self


RewriteDocumentMappingValue = (
    Annotated[str, Field(min_length=1, max_length=512)] | RewritePdfMappingRule
)


class RewriteDocumentInputOption(StrictModel):
    label: str = Field(min_length=1, max_length=160)
    value: str = Field(min_length=1, max_length=160)


class RewriteDocumentInputField(StrictModel):
    key: str
    label: str = Field(min_length=1, max_length=160)
    type: RewriteDocumentInputTypeLiteral
    required: bool = False
    sensitive: bool = False
    entity_type: Literal["additional_interest"] | None = None
    multiple: bool = False
    section: str | None = Field(default=None, max_length=100)
    width: RewriteDocumentInputWidthLiteral | None = None
    help_text: str | None = Field(default=None, max_length=500)
    options: list[RewriteDocumentInputOption] | None = None
    min: float | None = None
    max: float | None = None
    integer: bool | None = None

    @field_validator("key")
    @classmethod
    def _validate_key(cls, value: str) -> str:
        if not _INPUT_KEY_RE.fullmatch(value):
            raise ValueError("Input key must start with a letter and contain only letters, digits, or underscores.")
        return value

    @field_validator("min", "max")
    @classmethod
    def _validate_finite(cls, value: float | None) -> float | None:
        if value is not None and not math.isfinite(value):
            raise ValueError("Numeric bounds must be finite numbers.")
        return value

    @model_validator(mode="after")
    def _validate_type_specific_config(self) -> RewriteDocumentInputField:
        fields_set = self.model_fields_set
        if self.type == "choice":
            if (
                not self.options
                or len(self.options) > 100
                or len({opt.value for opt in self.options}) != len(self.options)
            ):
                raise ValueError("Add distinct choices with labels and PDF values.")
        elif "options" in fields_set:
            raise ValueError("Only choice inputs can configure options.")

        if any(k in fields_set for k in ("min", "max", "integer")):
            if self.type != "number":
                raise ValueError("Only number inputs can configure numeric limits.")
            lo = self.min if self.min is not None else float("-inf")
            hi = self.max if self.max is not None else float("inf")
            if lo > hi:
                raise ValueError("The maximum must be at least the minimum.")

        if self.type == "entity":
            if self.entity_type != "additional_interest":
                raise ValueError("Entity inputs must use an allowed contact source.")
            if self.multiple:
                raise ValueError("Document contact pickers allow one contact.")
        elif self.entity_type is not None or self.multiple:
            raise ValueError("Only entity inputs can configure a contact source.")
        return self


class RewriteDocumentTemplateCreateRequest(StrictModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    purpose: RewriteDocumentPurposeLiteral
    selection_type: RewriteDocumentSelectionTypeLiteral = "policy"
    contract_type: RewriteDocumentContractTypeLiteral | None = None
    form_id: PositiveStrictInt | None = None
    form_version: PositiveStrictInt | None = None
    line_of_business_id: PositiveStrictInt | None = None
    document_category_id: PositiveStrictInt
    replaces_template_id: PositiveStrictInt | None = None
    field_mappings: dict[
        Annotated[str, Field(min_length=1, max_length=256)], RewriteDocumentMappingValue
    ] = Field(default_factory=dict)
    input_fields: list[RewriteDocumentInputField] = Field(default_factory=list, max_length=100)
    blank_fields: list[Annotated[str, Field(min_length=1, max_length=256)]] = Field(
        default_factory=list, max_length=500
    )

    @field_validator("field_mappings")
    @classmethod
    def _validate_mapping_count(cls, value: dict[str, Any]) -> dict[str, Any]:
        if len(value) > 500:
            raise ValueError("A template can map at most 500 fields.")
        return value

    @model_validator(mode="after")
    def _validate_unique_keys(self) -> RewriteDocumentTemplateCreateRequest:
        keys = [item.key for item in self.input_fields]
        if len(keys) != len(set(keys)):
            raise ValueError("Input field keys must be unique.")
        return self


class RewriteDocumentTemplateUpdateRequest(StrictModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    purpose: RewriteDocumentPurposeLiteral | None = None
    selection_type: RewriteDocumentSelectionTypeLiteral | None = None
    contract_type: RewriteDocumentContractTypeLiteral | None = None
    form_id: PositiveStrictInt | None = None
    form_version: PositiveStrictInt | None = None
    line_of_business_id: PositiveStrictInt | None = None
    document_category_id: PositiveStrictInt | None = None
    field_mappings: (
        dict[Annotated[str, Field(min_length=1, max_length=256)], RewriteDocumentMappingValue]
        | None
    ) = None
    input_fields: list[RewriteDocumentInputField] | None = Field(default=None, max_length=100)
    blank_fields: list[Annotated[str, Field(min_length=1, max_length=256)]] | None = Field(
        default=None, max_length=500
    )
    is_active: bool | None = None

    @field_validator("field_mappings")
    @classmethod
    def _validate_mapping_count(cls, value: dict[str, Any] | None) -> dict[str, Any] | None:
        if value is not None and len(value) > 500:
            raise ValueError("A template can map at most 500 fields.")
        return value

    @model_validator(mode="after")
    def _validate_unique_keys(self) -> RewriteDocumentTemplateUpdateRequest:
        if self.input_fields is not None:
            keys = [item.key for item in self.input_fields]
            if len(keys) != len(set(keys)):
                raise ValueError("Input field keys must be unique.")
        return self


# ---------------------------------------------------------------------------
# Generation & Query Request Contracts
# ---------------------------------------------------------------------------


class RewriteDocumentGenerateRequest(StrictModel):
    template_id: PositiveStrictInt
    inputs: dict[str, Any] = Field(default_factory=dict)
    selection_key: str | None = Field(default=None, min_length=1, max_length=128)
    overflow_confirmation: str | None = None
    version: PositiveStrictInt | None = None

    @field_validator("inputs")
    @classmethod
    def _validate_inputs_size(cls, value: dict[str, Any]) -> dict[str, Any]:
        if len(value) > 200:
            raise ValueError("At most 200 document inputs are allowed.")
        return value

    @field_validator("overflow_confirmation")
    @classmethod
    def _validate_overflow_token(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not _SHA256_RE.fullmatch(value):
            raise ValueError("overflow_confirmation must be a 64-character lowercase hex digest.")
        return value


class RewriteLiabilitySlipsGenerateRequest(StrictModel):
    vehicle_keys: list[Annotated[str, Field(min_length=1, max_length=128)]] = Field(
        min_length=1, max_length=200
    )
    saved_quote: bool = False
    revision_id: PositiveStrictInt | None = None
    version: PositiveStrictInt | None = None

    @model_validator(mode="after")
    def _validate_source_and_selection(self) -> RewriteLiabilitySlipsGenerateRequest:
        has_revision = self.revision_id is not None
        if int(self.saved_quote) + int(has_revision) != 1:
            raise ValueError("Select exactly one saved quote or issued revision.")
        if self.saved_quote and self.version is None:
            raise ValueError("Reload the saved source before generating slips.")
        if len(self.vehicle_keys) != len(set(self.vehicle_keys)):
            raise ValueError("Select each vehicle only once.")
        return self


class RewriteAutoBinderGenerateRequest(StrictModel):
    vehicle_keys: list[Annotated[str, Field(min_length=1, max_length=128)]] = Field(
        min_length=1, max_length=200
    )
    saved_quote: bool = False
    revision_id: PositiveStrictInt | None = None
    version: PositiveStrictInt | None = None

    @model_validator(mode="after")
    def _validate_source_and_selection(self) -> RewriteAutoBinderGenerateRequest:
        has_revision = self.revision_id is not None
        if int(self.saved_quote) + int(has_revision) != 1:
            raise ValueError("Select exactly one saved quote or issued revision.")
        if self.saved_quote and self.version is None:
            raise ValueError("Reload the saved source before generating an auto binder.")
        if len(self.vehicle_keys) != len(set(self.vehicle_keys)):
            raise ValueError("Select each vehicle only once.")
        return self


class RewriteHomeBinderGenerateRequest(StrictModel):
    location_keys: list[Annotated[str, Field(min_length=1, max_length=128)]] = Field(
        min_length=1, max_length=200
    )
    saved_quote: bool = False
    revision_id: PositiveStrictInt | None = None
    version: PositiveStrictInt | None = None

    @model_validator(mode="after")
    def _validate_source_and_selection(self) -> RewriteHomeBinderGenerateRequest:
        has_revision = self.revision_id is not None
        if int(self.saved_quote) + int(has_revision) != 1:
            raise ValueError("Select exactly one saved quote or issued revision.")
        if self.saved_quote and self.version is None:
            raise ValueError("Reload the saved source before generating a home binder.")
        if len(self.location_keys) != len(set(self.location_keys)):
            raise ValueError("Select each location only once.")
        return self


class RewriteCommercialLiabilityCustomCoverage(StrictModel):
    description: str | None = Field(default=None, max_length=160)
    deductible: str | int | float | None = None
    limit: str | int | float | None = None


class RewriteCommercialLiabilityCertGenerateRequest(StrictModel):
    certificate_holder_id: PositiveStrictInt | None = None
    additional_insured_id: PositiveStrictInt | None = None
    additional_insured_same_as_holder: bool = False
    description_line1: str | None = Field(default=None, max_length=500)
    description_line2: str | None = Field(default=None, max_length=500)
    cancellation_notice_days: str | int | None = None
    custom_coverages: list[RewriteCommercialLiabilityCustomCoverage] = Field(
        default_factory=list, max_length=2
    )
    broker_fax: str | None = Field(default=None, max_length=64)
    reissued_from_id: PositiveStrictInt | None = None
    supersede_previous: bool = True
    delivery_email: str | None = Field(default=None, max_length=255)
    notes: str | None = Field(default=None, max_length=2000)
    saved_quote: bool = False
    revision_id: PositiveStrictInt | None = None
    version: PositiveStrictInt | None = None

    @model_validator(mode="after")
    def _validate_source(self) -> RewriteCommercialLiabilityCertGenerateRequest:
        has_revision = self.revision_id is not None
        if int(self.saved_quote) + int(has_revision) != 1:
            raise ValueError("Select exactly one saved quote or issued revision.")
        if self.saved_quote and self.version is None:
            raise ValueError("Reload the saved source before generating a certificate of liability.")
        self.cancellation_notice_days = _validate_notice_days(self.cancellation_notice_days)
        return self


class RewriteCommercialVehicleSupplementGenerateRequest(StrictModel):
    saved_quote: bool = False
    revision_id: PositiveStrictInt | None = None
    version: PositiveStrictInt | None = None

    @model_validator(mode="after")
    def _validate_source(self) -> RewriteCommercialVehicleSupplementGenerateRequest:
        has_revision = self.revision_id is not None
        if int(self.saved_quote) + int(has_revision) != 1:
            raise ValueError("Select exactly one saved quote or issued revision.")
        if self.saved_quote and self.version is None:
            raise ValueError("Reload the saved source before generating the Commercial Vehicle Supplement.")
        return self


class RewritePolicyChangeLetterGenerateRequest(StrictModel):
    note: str | None = Field(default=None, max_length=1000)
    driver_removal_reason: str | None = Field(default=None, max_length=250)
    opcf_28a_required: bool | None = None


class RewriteAutoRemarksPrintQuery(_StrictQueryModel):
    saved_quote: bool = False
    revision_id: int | None = Field(default=None, ge=1)
    version: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def _validate_source(self) -> RewriteAutoRemarksPrintQuery:
        has_revision = self.revision_id is not None
        if int(self.saved_quote) + int(has_revision) != 1:
            raise ValueError("Select exactly one saved source or recorded revision.")
        if self.saved_quote and self.version is None:
            raise ValueError("Reload the saved quote or policy before printing.")
        return self


class RewriteQuoteProposalQuery(_StrictQueryModel):
    saved_quote: bool | None = None
    revision_id: int | None = Field(default=None, ge=1)
    version: int | None = Field(default=None, ge=1)
    inline: bool = False

    @model_validator(mode="after")
    def _validate_source(self) -> RewriteQuoteProposalQuery:
        has_revision = self.revision_id is not None
        if self.saved_quote is True and has_revision:
            raise ValueError("Select either the saved quote or a recorded revision, not both.")
        if self.saved_quote is False and not has_revision:
            raise ValueError("Select either the saved quote or a recorded revision.")
        if has_revision and self.version is not None:
            raise ValueError("Version is only used when printing the current saved quote.")
        return self


class RewriteDocumentTemplateQuery(_StrictQueryModel):
    purpose: RewriteDocumentPurposeLiteral | None = None
    contract_type: RewriteDocumentContractTypeLiteral | None = None
    form_id: int | None = Field(default=None, ge=1)
    form_version: int | None = Field(default=None, ge=1)
    line_of_business_id: int | None = Field(default=None, ge=1)
    include_inactive: bool = False


class RewriteDocumentFieldCatalogueQuery(_StrictQueryModel):
    contract_type: RewriteDocumentContractTypeLiteral | None = None
    form_id: int | None = Field(default=None, ge=1)
    form_version: int | None = Field(default=None, ge=1)
    line_of_business_id: int | None = Field(default=None, ge=1)
    selection_type: RewriteDocumentSelectionTypeLiteral = "policy"


class RewriteDocumentFieldQuery(_StrictQueryModel):
    revision_id: int | None = Field(default=None, ge=1)
    cancellation_id: int | None = Field(default=None, ge=1)
    saved_quote: bool = False

    @model_validator(mode="after")
    def _validate_one_source(self) -> RewriteDocumentFieldQuery:
        if sum((self.revision_id is not None, self.cancellation_id is not None, self.saved_quote)) != 1:
            raise ValueError("Select exactly one saved quote, revision or cancellation.")
        return self


# ---------------------------------------------------------------------------
# Response Contracts
# ---------------------------------------------------------------------------


class RewritePdfFieldResponse(LenientModel):
    name: str
    type: Literal["Text", "Button", "Choice", "Signature"]
    options: list[str]
    radio: bool
    pages: list[int]
    warnings: list[str]


class RewriteDocumentTemplateResponse(LenientModel):
    id: int
    name: str
    description: str | None
    purpose: RewriteDocumentPurposeLiteral
    contract_type: RewriteDocumentContractTypeLiteral | None
    selection_type: RewriteDocumentSelectionTypeLiteral
    form_id: int | None
    form_version: int | None
    form_name: str | None
    line_of_business_id: int | None
    line_of_business_name: str | None
    document_category_id: int
    document_category_name: str | None
    original_filename: str
    file_type: RewriteDocumentFileTypeLiteral
    field_mappings: dict[str, Any]
    input_fields: list[dict[str, Any]]
    blank_fields: list[str]
    is_builtin: bool
    replaces_template_id: int | None
    is_active: bool
    uploaded_by: str | None
    created_at: str | None
    updated_at: str | None


class RewriteDocumentTemplateDetailResponse(RewriteDocumentTemplateResponse):
    template_fields: list[str]
    pdf_fields: list[RewritePdfFieldResponse]


class RewriteDocumentTemplatesListEnvelope(LenientModel):
    success: bool = True
    data: list[RewriteDocumentTemplateResponse]


class RewriteDocumentTemplateEnvelope(LenientModel):
    success: bool = True
    data: RewriteDocumentTemplateResponse


class RewriteDocumentTemplateDetailEnvelope(LenientModel):
    success: bool = True
    data: RewriteDocumentTemplateDetailResponse


class RewriteDocumentCatalogueFieldResponse(LenientModel):
    path: str
    label: str
    type: RewriteDocumentFieldTypeLiteral
    scope: RewriteDocumentFieldScopeLiteral


class RewriteDocumentFieldCatalogueResponse(LenientModel):
    contract_type: RewriteDocumentContractTypeLiteral | None
    line_of_business_id: int | None
    form_id: int | None = None
    form_version: int | None = None
    fields: list[RewriteDocumentCatalogueFieldResponse]


class RewriteDocumentFieldCatalogueEnvelope(LenientModel):
    success: bool = True
    data: RewriteDocumentFieldCatalogueResponse


class RewriteQuoteDocumentFieldsData(LenientModel):
    quote_version: int
    revision_id: int | None
    cancellation_id: int | None
    revision_type: str | None
    contract_type: str | None
    fields: list[dict[str, Any]]
    assets: dict[str, Any]


class RewriteQuoteDocumentFieldsEnvelope(LenientModel):
    success: bool = True
    data: RewriteQuoteDocumentFieldsData


class RewriteGeneratedDocumentEnvelope(LenientModel):
    success: bool = True
    data: dict[str, Any]


class RewriteQuoteDocumentsListEnvelope(LenientModel):
    success: bool = True
    data: list[dict[str, Any]]
    total: int


class RewriteQuoteEmailDraftEnvelope(LenientModel):
    success: bool = True
    data: dict[str, Any]


class RewriteTemplateTestSourcesQuery(_StrictQueryModel):
    q: str | None = Field(default=None, max_length=120)
    contract_type: RewriteDocumentContractTypeLiteral | None = None
    line_of_business_id: int | None = Field(default=None, ge=1)
    form_id: int | None = Field(default=None, ge=1)
    form_version: int | None = Field(default=None, ge=1)
    use_draft_scope: bool = False
    limit: int = Field(default=25, ge=1, le=50)


class RewriteTemplateTestSourceResponse(LenientModel):
    quote_id: int
    customer_code: str
    account_name: str
    policy_number: str | None
    status: str
    line_of_business_name: str
    contract_type: str
    start_date: str
    expiry_date: str
    latest_change_revision_id: int | None = None
    active_cancellation_id: int | None = None


class RewriteTemplateTestSourcesEnvelope(LenientModel):
    success: bool = True
    data: list[RewriteTemplateTestSourceResponse]


class RewriteTemplateTestPreviewRequest(StrictModel):
    customer_code: str = Field(min_length=1, max_length=32)
    quote_id: PositiveStrictInt
    revision_id: PositiveStrictInt | None = None
    cancellation_id: PositiveStrictInt | None = None
    saved_quote: bool = True
    selection_key: str | None = Field(default=None, min_length=1, max_length=128)
    inputs: dict[str, Any] = Field(default_factory=dict)
    # Optional unsaved draft overrides so admins can test edits before saving.
    purpose: RewriteDocumentPurposeLiteral | None = None
    selection_type: RewriteDocumentSelectionTypeLiteral | None = None
    contract_type: RewriteDocumentContractTypeLiteral | None = None
    form_id: PositiveStrictInt | None = None
    form_version: PositiveStrictInt | None = None
    line_of_business_id: PositiveStrictInt | None = None
    field_mappings: (
        dict[Annotated[str, Field(min_length=1, max_length=256)], RewriteDocumentMappingValue]
        | None
    ) = None
    input_fields: list[RewriteDocumentInputField] | None = Field(default=None, max_length=100)
    blank_fields: list[Annotated[str, Field(min_length=1, max_length=256)]] | None = None

    @model_validator(mode="after")
    def _validate_source_and_keys(self) -> RewriteTemplateTestPreviewRequest:
        if sum((self.revision_id is not None, self.cancellation_id is not None, self.saved_quote)) != 1:
            raise ValueError("Select exactly one saved quote, revision or cancellation.")
        if self.input_fields is not None:
            keys = [item.key for item in self.input_fields]
            if len(keys) != len(set(keys)):
                raise ValueError("Input field keys must be unique.")
        return self


class RewritePolicyUntrackedFileResponse(LenientModel):
    filename: str
    file_path: str
    file_size: int
    mime_type: str


class RewritePolicyDocumentScanData(LenientModel):
    directory: str
    count: int
    files: list[RewritePolicyUntrackedFileResponse]


class RewritePolicyDocumentScanEnvelope(LenientModel):
    success: bool = True
    data: RewritePolicyDocumentScanData


class RewritePolicyImportFileItemRequest(LenientModel):
    file_path: str = Field(min_length=1)
    filename: str = Field(min_length=1)
    document_category_id: PositiveStrictInt
    mime_type: str = "application/octet-stream"
    notes: str = "Imported from policy folder"


class RewritePolicyDocumentImportRequest(LenientModel):
    files: list[RewritePolicyImportFileItemRequest] = Field(min_length=1, max_length=100)


class RewritePolicyDocumentImportData(LenientModel):
    imported: int
    imported_count: int
    documents: list[dict[str, Any]]
    errors: list[str]


class RewritePolicyDocumentImportEnvelope(LenientModel):
    success: bool = True
    data: RewritePolicyDocumentImportData


class RewritePolicyMergeDocumentsRequest(LenientModel):
    document_ids: list[PositiveStrictInt] = Field(min_length=2, max_length=50)
    output_filename: str = Field(default="Merged_Document.pdf", min_length=1, max_length=255)
    category_id: PositiveStrictInt | None = None
    notes: str = Field(default="", max_length=2000)

    @field_validator("document_ids")
    @classmethod
    def _validate_unique_document_ids(cls, value: list[int]) -> list[int]:
        if len(value) != len(set(value)):
            raise ValueError("Each document can only be included once in a merge.")
        return value


# ---------------------------------------------------------------------------
# Certificate of Insurance (COI) Tracking, Batch Reissue & Delivery
# ---------------------------------------------------------------------------


RewriteCertificateStatusLiteral = Literal["active", "superseded", "cancelled", "inactive"]
RewriteCertificateDeliveryMethodLiteral = Literal["smtp", "outlook_eml", "external"]


class RewriteCertificateContactSnapshot(LenientModel):
    name: str | None = None
    address1: str | None = None
    address2: str | None = None
    city: str | None = None
    province: str | None = None
    postal_code: str | None = None


class RewriteCertificateResponse(LenientModel):
    id: int
    client_customer_code: str
    quote_id: int
    document_id: int | None = None
    document_filename: str | None = None
    download_url: str | None = None
    certificate_kind: str
    status: RewriteCertificateStatusLiteral
    certificate_holder_id: int | None = None
    certificate_holder: RewriteCertificateContactSnapshot | None = None
    additional_insured_id: int | None = None
    additional_insured_same_as_holder: bool = False
    additional_insured: RewriteCertificateContactSnapshot | None = None
    description_line1: str | None = None
    description_line2: str | None = None
    cancellation_notice_days: str | None = None
    custom_coverages: list[dict[str, Any]] = Field(default_factory=list)
    broker_fax: str | None = None
    reissued_from_id: int | None = None
    superseded_by_id: int | None = None
    delivery_email: str | None = None
    delivery_method: str | None = None
    sent_at: str | None = None
    sent_by_email: str | None = None
    issued_at: str | None = None
    issued_by_email: str | None = None
    notes: str | None = None
    policy_number: str | None = None
    policy_start_date: str | None = None
    policy_expiry_date: str | None = None
    insurer_name: str | None = None


class RewriteQuoteCertificatesData(LenientModel):
    quote_id: int
    renewal_of_id: int | None = None
    smtp_configured: bool = False
    certificates: list[RewriteCertificateResponse]
    prior_term_certificates: list[RewriteCertificateResponse]


class RewriteQuoteCertificatesListEnvelope(LenientModel):
    success: bool = True
    data: RewriteQuoteCertificatesData


class RewriteAccountCertificatesListEnvelope(LenientModel):
    success: bool = True
    data: list[RewriteCertificateResponse]


class RewriteCertificateEnvelope(LenientModel):
    success: bool = True
    data: RewriteCertificateResponse


class RewriteCertificateUpdateRequest(StrictModel):
    status: Literal["active", "inactive"] | None = None
    delivery_email: str | None = Field(default=None, max_length=255)
    notes: str | None = Field(default=None, max_length=2000)


class RewriteCertificateBatchReissueItem(StrictModel):
    source_certificate_id: PositiveStrictInt
    description_line1: str | None = Field(default=None, max_length=500)
    description_line2: str | None = Field(default=None, max_length=500)
    cancellation_notice_days: str | int | None = None
    delivery_email: str | None = Field(default=None, max_length=255)
    notes: str | None = Field(default=None, max_length=2000)
    supersede_previous: bool = True

    @model_validator(mode="after")
    def _validate_item(self) -> RewriteCertificateBatchReissueItem:
        self.cancellation_notice_days = _validate_notice_days(self.cancellation_notice_days)
        return self


class RewriteCertificateBatchReissueRequest(StrictModel):
    items: list[RewriteCertificateBatchReissueItem] = Field(min_length=1, max_length=50)
    saved_quote: bool = True
    revision_id: PositiveStrictInt | None = None
    version: PositiveStrictInt | None = None

    @model_validator(mode="after")
    def _validate_source(self) -> RewriteCertificateBatchReissueRequest:
        has_revision = self.revision_id is not None
        if int(self.saved_quote) + int(has_revision) != 1:
            raise ValueError("Select exactly one saved quote or issued revision.")
        source_ids = [item.source_certificate_id for item in self.items]
        if len(source_ids) != len(set(source_ids)):
            raise ValueError("Each source certificate can only be reissued once per batch.")
        return self


class RewriteCertificateBatchReissueCreatedItem(LenientModel):
    certificate: RewriteCertificateResponse
    document: dict[str, Any]
    download_url: str


class RewriteCertificateBatchReissueData(LenientModel):
    created: list[RewriteCertificateBatchReissueCreatedItem]
    count: int


class RewriteCertificateBatchReissueEnvelope(LenientModel):
    success: bool = True
    data: RewriteCertificateBatchReissueData


class RewriteCertificateDeliverRequest(StrictModel):
    method: RewriteCertificateDeliveryMethodLiteral = "smtp"
    to_email: str = Field(min_length=3, max_length=255)
    cc_emails: list[str] = Field(default_factory=list, max_length=10)
    subject: str | None = Field(default=None, max_length=250)
    body: str | None = Field(default=None, max_length=10000)
    use_branded_html: bool = True

    @field_validator("to_email", "subject")
    @classmethod
    def _forbid_header_newlines(cls, value: str | None) -> str | None:
        if value is not None and ("\r" in value or "\n" in value):
            raise ValueError("Header values cannot contain line breaks.")
        return value

    @field_validator("to_email")
    @classmethod
    def _validate_to_email(cls, value: str) -> str:
        addr = value.strip()
        if not re.fullmatch(r"[^@\s,;]+@[^@\s,;]+\.[^@\s,;]+", addr):
            raise ValueError("Enter a valid recipient email address.")
        return addr

    @field_validator("cc_emails")
    @classmethod
    def _validate_cc_entries(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for entry in value:
            if not isinstance(entry, str):
                raise ValueError("CC entries must be email addresses.")
            if any(ch in entry for ch in ("\r", "\n", ",", ";")):
                raise ValueError("Provide each CC email as a separate list item without commas, semicolons, or line breaks.")
            addr = entry.strip()
            if addr:
                if not re.fullmatch(r"[^@\s,;]+@[^@\s,;]+\.[^@\s,;]+", addr):
                    raise ValueError(f"Invalid CC email address: {addr}")
                cleaned.append(addr)
        if len(cleaned) > 10:
            raise ValueError("At most 10 CC recipients are allowed.")
        return cleaned


class RewriteCertificateDeliverData(LenientModel):
    certificate: RewriteCertificateResponse
    email_log_id: int | None = None
    activity_id: int | None = None


class RewriteCertificateDeliverEnvelope(LenientModel):
    success: bool = True
    data: RewriteCertificateDeliverData
