"""Pydantic v2 API contracts for Social Content Library, Branding & Post Drafts (Track C, Slice C1)."""

from __future__ import annotations

import re
from typing import Annotated, Literal
from urllib.parse import urlparse

from pydantic import BeforeValidator, Field, field_validator, model_validator

from app.validation import LenientModel, PositiveStrictInt, StrictModel

SocialPlatformLiteral = Literal["facebook", "instagram"]
SocialDraftEditableStatusLiteral = Literal["draft", "ready"]
SocialDraftStatusLiteral = Literal["draft", "ready", "scheduled", "published"]
SocialImageFormatLiteral = Literal["square", "portrait"]
SocialCampaignAudienceLiteral = Literal["home", "auto", "commercial", "general"]
SocialCampaignToneLiteral = Literal["professional", "friendly", "educational"]
BufferDeliveryModeLiteral = Literal["draft", "add_to_queue", "custom_scheduled"]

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


class SocialCampaignCopyRequest(StrictModel):
    brief: Annotated[str, BeforeValidator(_strip_str), Field(min_length=4, max_length=500)]
    audience: SocialCampaignAudienceLiteral
    platforms: list[SocialPlatformLiteral] = Field(min_length=1, max_length=2)
    tone: SocialCampaignToneLiteral = "professional"

    @model_validator(mode="after")
    def _validate_platforms_unique(self) -> SocialCampaignCopyRequest:
        if len(self.platforms) != len(set(self.platforms)):
            raise ValueError("Platforms must not contain duplicates.")
        return self


class SocialSendToBufferRequest(StrictModel):
    channel_ids: list[str] = Field(min_length=1, max_length=10)
    mode: BufferDeliveryModeLiteral = "draft"
    due_at: str | None = None

    @field_validator("channel_ids")
    @classmethod
    def _validate_channel_ids(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value if isinstance(item, str) and item.strip()]
        if not cleaned:
            raise ValueError("Choose at least one Buffer channel.")
        if len(cleaned) != len(set(cleaned)):
            raise ValueError("Buffer channels must not contain duplicates.")
        return cleaned

    @model_validator(mode="after")
    def _validate_schedule_time(self) -> SocialSendToBufferRequest:
        if self.mode == "custom_scheduled" and not (self.due_at and self.due_at.strip()):
            raise ValueError("Choose a scheduled date and time for custom scheduling.")
        return self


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


class SocialBufferDeliveryResponse(LenientModel):
    id: int
    channel_id: str
    channel_name: str
    service: str
    buffer_post_id: str | None
    mode: str
    status: str
    due_at: str | None
    sent_at: str | None
    external_link: str | None
    error_message: str | None
    created_at: str | None
    updated_at: str | None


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
    buffer_deliveries: list[SocialBufferDeliveryResponse] = Field(default_factory=list)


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


class SocialCampaignCopyData(LenientModel):
    title: str
    caption: str


class SocialCampaignCopyEnvelope(LenientModel):
    success: bool = True
    data: SocialCampaignCopyData


class SocialBufferChannelItem(LenientModel):
    id: str
    name: str
    service: str
    organization_id: str | None = None
    organization_name: str | None = None


class SocialBufferChannelsData(LenientModel):
    connected: bool
    organization_name: str | None = None
    publish_now_enabled: bool = False
    channels: list[SocialBufferChannelItem] = Field(default_factory=list)


class SocialBufferChannelsEnvelope(LenientModel):
    success: bool = True
    data: SocialBufferChannelsData


class SocialBufferPostAsset(LenientModel):
    thumbnail_url: str
    full_url: str
    mime_type: str | None = None
    alt_text: str | None = None
    width: int | None = None
    height: int | None = None


class SocialBufferSchedulePost(LenientModel):
    id: str
    channel_id: str
    channel_name: str
    service: str
    status: str
    text: str
    due_at: str | None = None
    sent_at: str | None = None
    created_at: str | None = None
    external_link: str | None = None
    assets: list[SocialBufferPostAsset] = Field(default_factory=list)
    local_draft_id: int | None = None
    local_draft_title: str | None = None


class SocialBufferScheduleData(LenientModel):
    connected: bool
    organization_name: str | None = None
    publish_now_enabled: bool = False
    channels: list[SocialBufferChannelItem] = Field(default_factory=list)
    posts: list[SocialBufferSchedulePost] = Field(default_factory=list)
    fetched_at: str | None = None


class SocialBufferScheduleEnvelope(LenientModel):
    success: bool = True
    data: SocialBufferScheduleData


class SocialSendToBufferData(LenientModel):
    draft: SocialPostDraftResponse
    deliveries: list[SocialBufferDeliveryResponse] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class SocialSendToBufferEnvelope(LenientModel):
    success: bool = True
    data: SocialSendToBufferData


class StarterPackImportResult(LenientModel):
    imported: int
    skipped: int


class StarterPackImportEnvelope(LenientModel):
    success: bool = True
    data: StarterPackImportResult


class SocialSuccessResponse(LenientModel):
    success: bool = True
