"""Pydantic v2 contracts for OAuth integrations (Google callback & GitHub Copilot)."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field, field_validator

from app.validation import LenientModel

CampaignAudienceLiteral = Literal["home", "auto", "commercial", "general"]
CampaignPlatformLiteral = Literal["facebook", "instagram"]
CampaignToneLiteral = Literal["professional", "friendly", "educational"]


class GitHubCopilotStatusResponse(LenientModel):
    configured: bool
    connected: bool
    username: str | None
    connected_at: str | None


class GitHubCopilotConnectUrlResponse(LenientModel):
    auth_url: str


class CopilotCampaignBriefRequest(LenientModel):
    brief: Annotated[str, Field(min_length=4, max_length=500)]
    audience: CampaignAudienceLiteral
    platforms: Annotated[list[CampaignPlatformLiteral], Field(min_length=1, max_length=2)]
    tone: CampaignToneLiteral = "professional"

    @field_validator("brief", mode="before")
    @classmethod
    def strip_brief(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("platforms")
    @classmethod
    def validate_unique_platforms(cls, value: list[CampaignPlatformLiteral]) -> list[CampaignPlatformLiteral]:
        if len(value) != len(set(value)):
            raise ValueError("Platforms must not contain duplicates.")
        return value


class CopilotCampaignCopyResponse(LenientModel):
    success: bool = True
    data: dict[str, Any]


class BufferChannelResponse(LenientModel):
    id: str
    name: str
    service: str
    organization_id: str | None = None
    organization_name: str | None = None


class BufferIntegrationStatusResponse(LenientModel):
    configured: bool
    connected: bool
    organization_name: str | None = None
    connected_at: str | None = None
    publish_now_enabled: bool = False
    channels: list[BufferChannelResponse] = Field(default_factory=list)
    channel_error: str | None = None


class BufferConnectRequest(LenientModel):
    api_key: Annotated[str, Field(min_length=8, max_length=512)]

    @field_validator("api_key", mode="before")
    @classmethod
    def strip_api_key(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value


class GeminiIntegrationStatusResponse(LenientModel):
    configured: bool
    connected: bool
    source: Literal["user", "server", "none"] = "none"
    connected_at: str | None = None
    text_model: str
    image_model: str


class GeminiConnectRequest(LenientModel):
    api_key: Annotated[str, Field(min_length=10, max_length=512)]

    @field_validator("api_key", mode="before")
    @classmethod
    def strip_api_key(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value
