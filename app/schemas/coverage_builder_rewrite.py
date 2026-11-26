"""Pydantic v2 API contracts for Coverage Builder Rewrite (Track B, Slice B4)."""

from __future__ import annotations

from typing import Any

from app.validation import LenientModel, PositiveStrictInt, StrictModel


class CoverageBuilderPublishRequest(StrictModel):
    """Optimistic-lock version payload for publishing or checking publish readiness."""

    version: PositiveStrictInt


class CoverageBuilderSummaryResponse(LenientModel):
    id: int
    name: str
    description: str
    version: int
    published_version: int
    has_unpublished_changes: bool
    updated_at: str
    updated_by: str


class CoverageBuilderPublishedSummaryResponse(LenientModel):
    number: int
    name: str
    published_at: str
    published_by: str


class CoverageBuilderDetailResponse(CoverageBuilderSummaryResponse):
    definition: dict[str, Any]
    versions: list[CoverageBuilderPublishedSummaryResponse]


class CoverageBuilderDetailEnvelope(LenientModel):
    success: bool = True
    data: CoverageBuilderDetailResponse


class CoverageBuilderPublishReadinessIssue(LenientModel):
    path: str
    message: str
    target_id: str | None
    target_label: str | None


class CoverageBuilderPublishReadinessData(LenientModel):
    ready: bool
    issues: list[CoverageBuilderPublishReadinessIssue]


class CoverageBuilderPublishReadinessEnvelope(LenientModel):
    success: bool = True
    data: CoverageBuilderPublishReadinessData


class CoverageBuilderSummaryListEnvelope(LenientModel):
    success: bool = True
    data: list[CoverageBuilderSummaryResponse]


class CoverageBuilderEnvelope(LenientModel):
    success: bool = True
    data: Any
