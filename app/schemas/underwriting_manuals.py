"""Pydantic v2 schemas for Admin Underwriting Manuals management."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

UnderwritingLineCategoryLiteral = Literal[
    "personal_auto",
    "property",
    "commercial_auto",
    "commercial_property",
    "other",
]


class UnderwritingManualResponse(BaseModel):
    id: int
    insurance_company_id: int | None = None
    insurance_company_name: str | None = None
    carrier_name: str
    line_category: UnderwritingLineCategoryLiteral
    line_category_label: str
    title: str
    edition: str | None = None
    effective_date: str | None = None
    original_filename: str
    stored_filename: str
    file_size: int | None = None
    file_exists: bool
    page_count: int
    chunk_count: int
    is_active: bool
    notes: str | None = None
    uploaded_by: str | None = None
    last_indexed_at: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    view_url: str
    admin_file_url: str


class UnderwritingUntrackedFileResponse(BaseModel):
    filename: str
    file_size: int
    inferred_carrier: str
    inferred_line_category: UnderwritingLineCategoryLiteral
    inferred_title: str


class UnderwritingManualSummaryResponse(BaseModel):
    total_manuals: int
    active_manuals: int
    total_pages: int
    total_chunks: int
    untracked_count: int
    manuals_dir: str


class UnderwritingManualListData(BaseModel):
    manuals: list[UnderwritingManualResponse]
    untracked_files: list[UnderwritingUntrackedFileResponse]
    summary: UnderwritingManualSummaryResponse


class UnderwritingManualListEnvelope(BaseModel):
    success: bool = True
    data: UnderwritingManualListData


class UnderwritingManualEnvelope(BaseModel):
    success: bool = True
    data: UnderwritingManualResponse


class UnderwritingManualUploadMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    insurance_company_id: int | None = Field(default=None, ge=1)
    carrier_name: str | None = Field(default=None, max_length=128)
    line_category: UnderwritingLineCategoryLiteral = "personal_auto"
    title: str | None = Field(default=None, max_length=200)
    edition: str | None = Field(default=None, max_length=64)
    effective_date: date | None = None
    is_active: bool = True
    notes: str | None = Field(default=None, max_length=2000)


class UnderwritingManualUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    insurance_company_id: int | None = Field(default=None, ge=1)
    carrier_name: str | None = Field(default=None, min_length=1, max_length=128)
    line_category: UnderwritingLineCategoryLiteral | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    edition: str | None = Field(default=None, max_length=64)
    effective_date: date | None = None
    is_active: bool | None = None
    notes: str | None = Field(default=None, max_length=2000)


class UnderwritingManualScanData(BaseModel):
    imported_count: int
    manuals: list[UnderwritingManualResponse]
    errors: list[str]
    index_stats: dict[str, int]


class UnderwritingManualScanEnvelope(BaseModel):
    success: bool = True
    data: UnderwritingManualScanData


class UnderwritingManualReindexEnvelope(BaseModel):
    success: bool = True
    data: dict[str, int]


class UnderwritingManualDeleteEnvelope(BaseModel):
    success: bool = True
    message: str = "Underwriting manual deleted."
