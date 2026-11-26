"""Pydantic v2 API contracts for Social Content Library, Branding & Post Drafts (Track C, Slice C1)."""

from __future__ import annotations

import re
from typing import Annotated, Literal
from urllib.parse import urlparse

from pydantic import BeforeValidator, Field, field_validator, model_validator

from app.validation import LenientModel, PositiveStrictInt, StrictModel

SocialPlatformLiteral = Literal["facebook", "instagram"]
SocialDraftEditableStatusLiteral = Literal["draft", "ready"]
SocialDraftStatusLiteral = Literal["draft", "ready", "published"]
SocialImageFormatLiteral = Literal["square", "portrait"]

_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _strip_str(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


class SocialBrandProfileRequest(StrictModel):
    business_name: str = Field(default="", max_length=120)
    broker_name: str = Field(default="", max_length=120)
    tagline: str = Field(default="", max_length=180)
    email: str = Field(default="", max_length=254)
    phone: str = Field(default="", max_length=50)
    website: str = Field(default="", max_length=255)
    primary_color: str = Field(default="#152638")
    secondary_color: str = Field(default="#009ddc")
    guidelines: str = Field(default="", max_length=1500)
    logo_asset_id: PositiveStrictInt | None = None

    @field_validator("primary_color", "secondary_color")
    @classmethod
    def _validate_hex_color(cls, value: str) -> str:
        if not _HEX_COLOR_RE.fullmatch(value):
            raise ValueError("Use a 6-digit hex color such as #152638.")
        return value


class SocialImageGenerationRequest(StrictModel):
    prompt: str = Field(min_length=10, max_length=1500)
    format: SocialImageFormatLiteral
    apply_branding: bool = True


class SocialPostDraftCreateRequest(StrictModel):
    title: Annotated[str, BeforeValidator(_strip_str), Field(min_length=1, max_length=180)]
    caption: str = Field(default="", max_length=5000)
    platforms: list[SocialPlatformLiteral] = Field(min_length=1, max_length=2)
    asset_id: int | None = None
    status: SocialDraftEditableStatusLiteral = "draft"

    @model_validator(mode="after")
    def _validate_platforms_unique(self) -> SocialPostDraftCreateRequest:
        if len(self.platforms) != len(set(self.platforms)):
            raise ValueError("Platforms must not contain duplicates.")
        return self


class SocialPostDraftUpdateRequest(StrictModel):
    title: Annotated[str, BeforeValidator(_strip_str), Field(min_length=1, max_length=180)] | None = None
    caption: str | None = Field(default=None, max_length=5000)
    platforms: list[SocialPlatformLiteral] | None = Field(default=None, min_length=1, max_length=2)
    asset_id: int | None = None
    status: SocialDraftEditableStatusLiteral | None = None

    @model_validator(mode="after")
    def _validate_platforms_unique(self) -> SocialPostDraftUpdateRequest:
        if self.platforms is not None and len(self.platforms) != len(set(self.platforms)):
            raise ValueError("Platforms must not contain duplicates.")
        return self


class SocialPostPublishRequest(StrictModel):
    published_url: str | None = None

    @field_validator("published_url")
    @classmethod
    def _validate_http_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        parsed = urlparse(value)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("Not a valid URL.")
        return value


# ---------------------------------------------------------------------------
# Response Models
# ---------------------------------------------------------------------------


class SocialContentAssetResponse(LenientModel):
    id: int
    original_filename: str
    mime_type: str
    size_bytes: int
    width: int
    height: int
    alt_text: str | None
    created_at: str | None
    content_url: str


class SocialContentAssetEnvelope(LenientModel):
    success: bool = True
    data: SocialContentAssetResponse


class SocialContentAssetPageResponse(LenientModel):
    success: bool = True
    data: list[SocialContentAssetResponse]
    total: int
    page: int
    pages: int


class SocialPostDraftResponse(LenientModel):
    id: int
    title: str
    caption: str
    platforms: list[str]
    status: str
    published_at: str | None
    published_url: str | None
    created_at: str | None
    updated_at: str | None
    asset: SocialContentAssetResponse | None


class SocialPostDraftEnvelope(LenientModel):
    success: bool = True
    data: SocialPostDraftResponse


class SocialPostDraftPageResponse(LenientModel):
    success: bool = True
    data: list[SocialPostDraftResponse]
    total: int
    page: int
    pages: int


class SocialBrandProfileResponse(LenientModel):
    business_name: str
    broker_name: str
    tagline: str
    email: str
    phone: str
    website: str
    primary_color: str
    secondary_color: str
    guidelines: str
    logo_asset_id: int | None


class SocialBrandProfileEnvelope(LenientModel):
    success: bool = True
    data: SocialBrandProfileResponse


class GeneratedSocialImageResponse(LenientModel):
    image_base64: str
    mime_type: str
    width: int
    height: int


class GeneratedSocialImageEnvelope(LenientModel):
    success: bool = True
    data: GeneratedSocialImageResponse


class StarterPackImportResult(LenientModel):
    imported: int
    skipped: int


class StarterPackImportEnvelope(LenientModel):
    success: bool = True
    data: StarterPackImportResult


class SocialSuccessResponse(LenientModel):
    success: bool = True
