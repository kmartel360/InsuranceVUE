"""Pydantic v2 API contracts for Documents, Document Categories & Business Receipts (Track C, Slice C3)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from app.validation import LenientModel, StrictModel

DocumentCategoryTypeLiteral = Literal["client_document", "tax_document", "general"]


# ---------------------------------------------------------------------------
# Document Categories
# ---------------------------------------------------------------------------


class DocumentCategoryResponse(LenientModel):
    id: int
    name: str
    description: str | None
    category_type: DocumentCategoryTypeLiteral
    requires_policy: bool
    sort_order: int
    is_active: bool
    document_count: int
    created_at: str | None
    updated_at: str | None


class DocumentCategoryListResponse(LenientModel):
    data: list[DocumentCategoryResponse]
    total: int


class DocumentCategoryCreateRequest(StrictModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = ""
    category_type: DocumentCategoryTypeLiteral = "client_document"
    requires_policy: bool = False
    sort_order: int | None = None
    is_active: bool = True


class DocumentCategoryUpdateRequest(StrictModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    category_type: DocumentCategoryTypeLiteral | None = None
    requires_policy: bool | None = None
    sort_order: int | None = None
    is_active: bool | None = None


class DocumentCategoryMutationResponse(LenientModel):
    message: str
    category: DocumentCategoryResponse


class CategoryOrderItem(StrictModel):
    id: int
    sort_order: int


class ReorderCategoriesRequest(StrictModel):
    categories: list[CategoryOrderItem] = Field(min_length=1)


class ReorderCategoriesResponse(LenientModel):
    message: str
    updated_count: int


# ---------------------------------------------------------------------------
# Documents & Client Documents
# ---------------------------------------------------------------------------


class RecentDocumentSummary(LenientModel):
    id: int
    filename: str
    file_type: str | None
    upload_date: str | None
    client_customer_code: str | None
    category_id: int | None


class RecentDocumentListResponse(LenientModel):
    data: list[RecentDocumentSummary]
    total: int
    page: int
    per_page: int
    pages: int


class DocumentResponse(LenientModel):
    id: int
    document_type: str
    filename: str
    stored_filename: str | None = None
    file_path: str | None = None
    file_size: int | None = None
    mime_type: str | None = None
    uploaded_by: str | None = None
    uploaded_at: str | None = None
    notes: str | None = None
    client_customer_code: str | None = None
    policy_id: int | None = None
    policy_number: str | None = None
    policy_rewrite_quote_id: int | None = None
    policy_rewrite_revision_id: int | None = None
    policy_rewrite_cancellation_id: int | None = None
    policy_rewrite_document_template_id: int | None = None
    user_id: int | None = None
    tax_category_id: int | None = None
    expense_date: str | None = None
    expense_amount: float | None = None
    tax_category: dict[str, Any] | None = None
    category: DocumentCategoryResponse | None = None
    category_name: str | None = None
    document_category_id: int | None = None
    has_pdf_version: bool = False
    pdf_version_path: str | None = None
    pdf_version_filename: str | None = None


class ClientDocumentListResponse(LenientModel):
    data: list[DocumentResponse]
    total: int
    client_customer_code: str


class ClientDocumentUploadResponse(LenientModel):
    message: str
    document: DocumentResponse
    download_url: str


class DocumentUpdateRequest(LenientModel):
    document_category_id: int | None = None
    notes: str | None = None
    policy_id: int | None = None


class DocumentReassignRequest(LenientModel):
    policy_id: int | None = None


class DocumentMutationResponse(LenientModel):
    message: str
    document: DocumentResponse


class DocumentReassignResponse(LenientModel):
    message: str
    document: DocumentResponse
    new_path: str


class DocumentMessageResponse(LenientModel):
    message: str


# ---------------------------------------------------------------------------
# Scan, Import & Merge
# ---------------------------------------------------------------------------


class UntrackedFileItem(LenientModel):
    filename: str
    file_path: str
    file_size: int
    mime_type: str
    policy_id: int | None
    suggested_category: int | None = None


class DocumentScanResponse(LenientModel):
    success: bool = True
    count: int
    files: list[UntrackedFileItem]


class ImportFileItemRequest(LenientModel):
    file_path: str = Field(min_length=1)
    filename: str = Field(min_length=1)
    document_category_id: int
    policy_id: int | None = None
    mime_type: str = "application/octet-stream"
    notes: str = "Imported from filesystem"


class DocumentImportRequest(LenientModel):
    files: list[ImportFileItemRequest] = Field(min_length=1)


class DocumentImportResponse(LenientModel):
    success: bool = True
    imported: int
    imported_count: int
    errors: list[str]


class MergeDocumentsRequest(LenientModel):
    document_ids: list[int] = Field(min_length=2)
    client_customer_code: str = Field(min_length=1)
    output_filename: str = "Merged_Document.pdf"
    policy_id: int | None = None
    category_id: int | None = None
    notes: str = ""
    uploaded_by: str | None = None


class MergedDocumentSummary(LenientModel):
    id: int
    filename: str
    file_path: str
    file_size: int
    uploaded_at: str | None


class MergeDocumentsResponse(LenientModel):
    success: bool = True
    document: MergedDocumentSummary
    message: str


# ---------------------------------------------------------------------------
# Business / Tax Receipts
# ---------------------------------------------------------------------------


class BusinessDocumentListResponse(LenientModel):
    data: list[DocumentResponse]
    total: int
    page: int
    per_page: int
    total_pages: int


class TaxSummaryCategoryInfo(LenientModel):
    id: int
    label: str
    value: str
    category_group: str | None


class TaxSummaryCategoryItem(LenientModel):
    tax_category: TaxSummaryCategoryInfo
    receipt_count: int
    total_amount: float


class BusinessTaxSummaryResponse(LenientModel):
    tax_year: int
    categories: list[TaxSummaryCategoryItem]
    grand_total: float
    total_receipts: int


class TaxExportItem(LenientModel):
    type: Literal["budget", "document"]
    tax_category_id: int | None
    tax_category_label: str
    tax_category_value: str
    category_group: str
    date: str
    description: str
    amount: float
    notes: str
    source: str


class TaxExportCategoryTotal(LenientModel):
    label: str
    value: str
    category_group: str
    budget_count: int
    document_count: int
    total_amount: float


class BusinessTaxExportResponse(LenientModel):
    tax_year: int
    items: list[TaxExportItem]
    category_totals: list[TaxExportCategoryTotal]
    grand_total: float
    total_items: int
