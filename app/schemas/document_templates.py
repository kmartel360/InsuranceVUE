"""Pydantic v2 request and response schemas for General Document Templates."""

from __future__ import annotations

from typing import Any

from pydantic import Field, model_validator

from app.validation import LenientModel, StrictModel


class DocumentTemplateUpdateRequest(LenientModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    category: str | None = None
    is_active: bool | None = None
    requires_policy: bool | None = None
    default_filename_pattern: str | None = None
    show_coverages: bool | None = None
    show_certificate_holder: bool | None = None
    show_named_insured: bool | None = None
    policy_type: str | None = None
    template_purpose: str | None = None
    coverage_template_id: int | None = None


class DocumentTemplateFieldMappingsRequest(LenientModel):
    database_fields: list[dict[str, Any]] = Field(default_factory=list)
    custom_fields: list[dict[str, Any]] = Field(default_factory=list)


class SuggestFieldMappingsRequest(LenientModel):
    variable: str | None = None
    variables: list[str] | None = None
    top_n: int = Field(default=5, ge=1, le=50)
    document_template_id: int | None = None

    @model_validator(mode="after")
    def _require_variable_or_variables(self) -> SuggestFieldMappingsRequest:
        if not self.variables and not self.variable:
            raise ValueError("'variable' or 'variables' is required")
        return self


class ContactRefPayload(LenientModel):
    id: int | None = None


class GenerateTemplateDocumentRequest(LenientModel):
    client_code: str | None = None
    policy_id: int | None = None
    custom_values: dict[str, Any] = Field(default_factory=dict)
    certificate_holder: ContactRefPayload | dict[str, Any] | None = None
    named_insured: ContactRefPayload | dict[str, Any] | None = None
    activity_params: dict[str, Any] | None = None
    selected_vehicle_indices: list[int] = Field(default_factory=list)


class DocumentTemplateSummaryResponse(StrictModel):
    id: int
    name: str
    description: str | None = None
    category: str | None = None
    template_filename: str | None = None
    file_size: int | None = None
    uploaded_at: str | None = None
    uploaded_by: str | None = None
    is_active: bool
    requires_policy: bool
    policy_type: str | None = None
    show_coverages: bool
    show_certificate_holder: bool
    show_named_insured: bool
    template_type: str = "docx"
    template_purpose: str | None = None
    coverage_template_id: int | None = None
    version: int
    field_count: int = 0
    extracted_variables: list[str] = Field(default_factory=list)
    generation_count: int = 0
    last_generated_at: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class DocumentTemplateListResponse(StrictModel):
    data: list[DocumentTemplateSummaryResponse]
    total: int
    page: int
    per_page: int
    pages: int


class DocumentTemplateDetailResponse(StrictModel):
    id: int
    name: str
    description: str | None = None
    category: str | None = None
    template_filename: str | None = None
    template_path: str | None = None
    file_size: int | None = None
    uploaded_at: str | None = None
    uploaded_by: str | None = None
    field_mappings: dict[str, Any]
    is_active: bool
    requires_policy: bool
    policy_type: str | None = None
    default_filename_pattern: str | None = None
    show_coverages: bool
    show_certificate_holder: bool
    show_named_insured: bool
    template_type: str = "docx"
    template_purpose: str | None = None
    coverage_template_id: int | None = None
    version: int
    created_at: str | None = None
    updated_at: str | None = None


class DocumentTemplateUploadResponse(StrictModel):
    message: str
    template: dict[str, Any]


class DocumentTemplateUpdateResponse(StrictModel):
    message: str
    template: dict[str, Any]


class DocumentTemplateDeleteResponse(StrictModel):
    message: str


class TemplateFieldTableInfoResponse(StrictModel):
    name: str
    label: str
    category: str | None = None


class TemplateAvailableTablesResponse(StrictModel):
    tables: list[dict[str, Any]]


class TemplateTableFieldsResponse(StrictModel):
    fields: list[dict[str, Any]]


class TemplateSuggestResponse(StrictModel):
    suggestions: Any


class GeneratedTemplateDocumentResponse(StrictModel):
    id: int
    filename: str
    file_path: str | None = None
    file_size: int | None = None
    download_url: str
    client_customer_code: str | None = None
    policy_id: int | None = None
    uploaded_at: str | None = None


class GenerateTemplateDocumentEnvelope(StrictModel):
    message: str
    document: GeneratedTemplateDocumentResponse


class DocumentGenerationLogItemResponse(StrictModel):
    id: int
    generated_at: str | None = None
    generated_by: str | None = None
    success: bool
    error_message: str | None = None
    client_customer_code: str | None = None
    policy_id: int | None = None
    document_id: int | None = None


class DocumentGenerationHistoryResponse(StrictModel):
    logs: list[DocumentGenerationLogItemResponse]
    total: int
    page: int
    per_page: int
    pages: int
