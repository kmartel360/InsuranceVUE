"""FastAPI router for Social Content Library, Branding & Post Drafts (Track C, Slice C1).

Replaces ``app/api/social_content.py`` with native FastAPI routes, Pydantic v2
validation, IAM ``marketing.manage`` enforcement, owner-isolated storage,
structlog, and AuditLog.
"""

from __future__ import annotations

import base64
import math
import os
import re
import secrets
import warnings
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import Any
from uuid import uuid4

import sqlalchemy as sa
import structlog
from fastapi import Depends, File, Form, Query, Request, UploadFile, status
from fastapi.responses import FileResponse, JSONResponse
from PIL import Image, UnidentifiedImageError
from sqlalchemy.orm import Session

import models
from app.config import get_config, get_instance_path
from app.extensions import db
from app.fastapi_deps import get_db, require_permission
from app.routers.base import create_router
from app.schemas.social_content import (
    GeneratedSocialImageEnvelope,
    SocialBrandProfileEnvelope,
    SocialBrandProfileRequest,
    SocialBufferChannelsEnvelope,
    SocialBufferScheduleEnvelope,
    SocialCampaignCopyEnvelope,
    SocialCampaignCopyRequest,
    SocialContentAssetEnvelope,
    SocialContentAssetPageResponse,
    SocialImageGenerationRequest,
    SocialPostDraftCreateRequest,
    SocialPostDraftEnvelope,
    SocialPostDraftPageResponse,
    SocialPostDraftUpdateRequest,
    SocialPostPublishRequest,
    SocialSendToBufferEnvelope,
    SocialSendToBufferRequest,
    SocialSuccessResponse,
    StarterPackImportEnvelope,
)
from app.services.auth.rate_limit import rate_limit
from app.services.buffer import buffer_service
from app.services.gemini import social_generation_service as gemini_service
from app.utils.core.audit import create_audit_log
from app.utils.uploads import secure_filename

logger = structlog.get_logger(__name__)

router = create_router(prefix="/api/social-content", tags=["social-content"])

_REPO_ROOT = Path(__file__).resolve().parents[2]


def _social_content_root() -> Path:
    """Return the active storage root for social content assets (default: ``docs/social-content``)."""
    configured = str(
        get_config("SOCIAL_CONTENT_DIR", "") or os.environ.get("SOCIAL_CONTENT_DIR", "")
    ).strip()
    if configured:
        path = Path(configured)
        return path if path.is_absolute() else (_REPO_ROOT / path).resolve()
    return (_REPO_ROOT / "docs" / "social-content").resolve()


def _legacy_social_content_root() -> Path:
    return (get_instance_path() / "social-content").resolve()


def _resolve_social_asset_path(user_id: int, storage_key: str) -> Path:
    """Locate an asset in ``docs/social-content`` with read fallback to legacy ``instance/social-content``."""
    primary = _social_content_root() / str(user_id) / storage_key
    if primary.is_file():
        return primary
    legacy = _legacy_social_content_root() / str(user_id) / storage_key
    if legacy.is_file():
        return legacy
    return primary

_MAX_ASSET_BYTES = 10 * 1024 * 1024
_MAX_IMAGE_PIXELS = 40_000_000
_IMAGE_FORMATS: dict[str, tuple[str, str]] = {
    "JPEG": ("image/jpeg", ".jpg"),
    "PNG": ("image/png", ".png"),
    "WEBP": ("image/webp", ".webp"),
}
_STARTER_ASSETS: tuple[tuple[str, str], ...] = (
    ("auto-insurance-post.png", "Auto insurance social post"),
    ("brand-intro-post.png", "All-Risks broker introduction post"),
    ("brand-story.png", "All-Risks brand story"),
    ("commercial-auto-post.png", "Commercial auto insurance social post"),
    ("commercial-story.png", "Commercial insurance story"),
    ("facebook-cover.png", "All-Risks Facebook cover"),
    ("home-auto-post.png", "Home and auto insurance social post"),
    ("home-insurance-post.png", "Home insurance social post"),
    ("roofing-contractor-post.png", "Roofing contractor social post"),
    ("small-business-post.png", "Small business insurance social post"),
    ("square-brand-post.png", "All-Risks square social post"),
    ("tools-equipment-post.png", "Contractor tools and equipment social post"),
)


def _error(message: str, status_code: int) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"success": False, "error": message, "message": message},
    )


def _asset_to_dict(asset: Any) -> dict[str, Any]:
    return {
        "id": asset.id,
        "original_filename": asset.original_filename,
        "mime_type": asset.mime_type,
        "size_bytes": asset.size_bytes,
        "width": asset.width,
        "height": asset.height,
        "alt_text": asset.alt_text,
        "created_at": asset.created_at.isoformat() if asset.created_at else None,
        "content_url": f"/api/social-content/assets/{asset.id}/content",
    }


_PUBLIC_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{24,96}$")


def _delivery_to_dict(delivery: Any) -> dict[str, Any]:
    return {
        "id": delivery.id,
        "channel_id": delivery.channel_id,
        "channel_name": delivery.channel_name,
        "service": delivery.service,
        "buffer_post_id": delivery.buffer_post_id,
        "mode": delivery.mode,
        "status": delivery.status,
        "due_at": delivery.due_at.isoformat() if delivery.due_at else None,
        "sent_at": delivery.sent_at.isoformat() if delivery.sent_at else None,
        "external_link": delivery.external_link,
        "error_message": delivery.error_message,
        "created_at": delivery.created_at.isoformat() if delivery.created_at else None,
        "updated_at": delivery.updated_at.isoformat() if delivery.updated_at else None,
    }


def _draft_to_dict(draft: Any) -> dict[str, Any]:
    return {
        "id": draft.id,
        "title": draft.title,
        "caption": draft.caption,
        "platforms": draft.platforms or [],
        "status": draft.status,
        "published_at": draft.published_at.isoformat() if draft.published_at else None,
        "published_url": draft.published_url,
        "created_at": draft.created_at.isoformat() if draft.created_at else None,
        "updated_at": draft.updated_at.isoformat() if draft.updated_at else None,
        "asset": _asset_to_dict(draft.asset) if draft.asset else None,
        "buffer_deliveries": [
            _delivery_to_dict(delivery) for delivery in (draft.buffer_deliveries or [])
        ],
    }


def _resolve_public_api_base(request: Request) -> str:
    configured = str(get_config("PUBLIC_API_URL", "") or "").strip().rstrip("/")
    if configured:
        return configured
    from urllib.parse import urlparse

    from app.routers.base import allowed_cors_origins
    from app.services.auth.rate_limit import _is_trusted_proxy, _trusted_proxy_networks

    peer_host = request.client.host if (request.client and request.client.host) else ""
    if peer_host and _is_trusted_proxy(peer_host, _trusted_proxy_networks()):
        forwarded_host = (request.headers.get("x-forwarded-host") or "").split(",")[0].strip()
        forwarded_proto = (request.headers.get("x-forwarded-proto") or "").split(",")[0].strip()
        if forwarded_host:
            allowed_hosts = {
                urlparse(origin).netloc.lower()
                for origin in allowed_cors_origins()
                if urlparse(origin).netloc
            }
            for cfg_key in ("FRONTEND_URL", "GOOGLE_REDIRECT_URI", "GITHUB_COPILOT_REDIRECT_URI"):
                cfg_val = str(get_config(cfg_key, "") or "").strip()
                netloc = urlparse(cfg_val).netloc.lower()
                if netloc:
                    allowed_hosts.add(netloc)
            if request.base_url.netloc:
                allowed_hosts.add(request.base_url.netloc.lower())
            if forwarded_host.lower() in allowed_hosts:
                scheme = forwarded_proto if forwarded_proto in ("http", "https") else "https"
                return f"{scheme}://{forwarded_host}".rstrip("/")
    return str(request.base_url).rstrip("/")


def _owned_asset(session: Session, asset_id: int, user_id: int) -> Any | None:
    return session.execute(
        sa.select(models.SocialContentAsset).where(
            models.SocialContentAsset.id == asset_id,
            models.SocialContentAsset.user_id == user_id,
        )
    ).scalar_one_or_none()


def _inspect_image(content: bytes) -> tuple[str, str, int, int] | None:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(content)) as image:
                image_format = image.format
                image.verify()
            if image_format not in _IMAGE_FORMATS:
                return None
            with Image.open(BytesIO(content)) as image:
                width, height = image.size
                if width < 1 or height < 1 or width * height > _MAX_IMAGE_PIXELS:
                    return None
        mime_type, extension = _IMAGE_FORMATS[image_format]
        return mime_type, extension, width, height
    except (
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ):
        return None


@router.get("/assets", response_model=SocialContentAssetPageResponse)
def list_assets_route(
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=50, ge=1, le=200),
    actor: models.User = Depends(require_permission("marketing.manage")),
    session: Session = Depends(get_db),
) -> Any:
    base = sa.select(models.SocialContentAsset).where(
        models.SocialContentAsset.user_id == actor.id
    )
    total = int(
        session.execute(
            sa.select(sa.func.count())
            .select_from(models.SocialContentAsset)
            .where(models.SocialContentAsset.user_id == actor.id)
        ).scalar_one()
    )
    items = list(
        session.execute(
            base.order_by(
                models.SocialContentAsset.created_at.desc(),
                models.SocialContentAsset.id.desc(),
            )
            .limit(per_page)
            .offset((page - 1) * per_page)
        )
        .scalars()
        .all()
    )
    pages = math.ceil(total / per_page) if total else 0
    return {
        "success": True,
        "data": [_asset_to_dict(asset) for asset in items],
        "total": total,
        "page": page,
        "pages": pages,
    }


@router.get("/branding", response_model=SocialBrandProfileEnvelope)
def get_branding_route(
    actor: models.User = Depends(require_permission("marketing.manage")),
    session: Session = Depends(get_db),
) -> Any:
    profile = session.get(models.SocialBrandProfile, actor.id)
    settings = SocialBrandProfileRequest().model_dump()
    if profile is not None:
        settings.update(profile.settings or {})
        settings["logo_asset_id"] = profile.logo_asset_id
    return {"success": True, "data": settings}


@router.put("/branding", response_model=SocialBrandProfileEnvelope)
def save_branding_route(
    payload: SocialBrandProfileRequest,
    actor: models.User = Depends(require_permission("marketing.manage")),
    session: Session = Depends(get_db),
) -> Any:
    settings = payload.model_dump()
    logo_id = settings.pop("logo_asset_id")
    if logo_id is not None and _owned_asset(session, logo_id, actor.id) is None:
        return _error("Choose a logo from your own asset library.", 422)

    profile: Any = session.get(models.SocialBrandProfile, actor.id)
    if profile is None:
        profile = models.SocialBrandProfile()
        profile.user_id = actor.id
        session.add(profile)
    profile.settings = settings
    profile.logo_asset_id = logo_id
    create_audit_log(
        db, operation="update", entity_type="social_brand_profile", entity_id=actor.id
    )
    session.commit()
    logger.info("social_content.branding_saved", actor_id=actor.id)
    return {"success": True, "data": {**settings, "logo_asset_id": logo_id}}


@router.post(
    "/generate-copy",
    response_model=SocialCampaignCopyEnvelope,
    dependencies=[Depends(rate_limit("social.generate_copy", limits=((15, 60), (100, 3600))))],
)
def generate_social_copy_route(
    payload: SocialCampaignCopyRequest,
    actor: models.User = Depends(require_permission("marketing.manage")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        api_key = gemini_service.require_gemini_api_key(actor)
        generated = gemini_service.generate_campaign_copy(api_key, payload.model_dump())
    except gemini_service.GeminiIntegrationError as exc:
        return _error(str(exc), exc.status_code)

    create_audit_log(
        db,
        operation="generate",
        entity_type="social_content_copy",
        entity_id=actor.id,
        note=(
            f"Generated Gemini campaign copy for {payload.audience} audience "
            f"on {', '.join(payload.platforms)}."
        ),
    )
    session.commit()
    logger.info(
        "social_content.copy_generated",
        actor_id=actor.id,
        provider="gemini",
        platforms=payload.platforms,
    )
    return {"success": True, "data": generated}


@router.post(
    "/generate-image",
    response_model=GeneratedSocialImageEnvelope,
    dependencies=[Depends(rate_limit("social.generate_image", limits=((10, 60), (60, 3600))))],
)
def generate_social_image_route(
    payload: SocialImageGenerationRequest,
    actor: models.User = Depends(require_permission("marketing.manage")),
    session: Session = Depends(get_db),
) -> Any:
    try:
        api_key = gemini_service.require_gemini_api_key(actor)
    except gemini_service.GeminiIntegrationError as exc:
        return _error(str(exc), exc.status_code)

    profile = session.get(models.SocialBrandProfile, actor.id)
    settings = profile.settings if profile and payload.apply_branding else None
    logo_content = None
    if profile and settings is not None and profile.logo_asset_id:
        logo = _owned_asset(session, profile.logo_asset_id, actor.id)
        if logo is not None:
            logo_path = _resolve_social_asset_path(logo.user_id, logo.storage_key)
            if logo_path.is_file():
                logo_content = logo_path.read_bytes()

    try:
        content = gemini_service.generate_image(
            api_key,
            payload.prompt,
            payload.format,
            profile.settings.get("guidelines", "") if profile else "",
        )
        if len(content) > _MAX_ASSET_BYTES or _inspect_image(content) is None:
            return _error("The image service returned an invalid or oversized image.", 503)
        composed = gemini_service.compose_branding(
            content, payload.format, settings, logo_content
        )
    except gemini_service.GeminiIntegrationError as exc:
        return _error(str(exc), exc.status_code)

    create_audit_log(
        db,
        operation="generate",
        entity_type="social_content_image",
        entity_id=actor.id,
        note="Generated a Gemini image preview; not saved to the asset library.",
    )
    session.commit()
    logger.info(
        "social_content.image_generated",
        actor_id=actor.id,
        provider="gemini",
        format=payload.format,
    )
    return {
        "success": True,
        "data": {
            "image_base64": base64.b64encode(composed).decode("ascii"),
            "mime_type": "image/png",
            "width": gemini_service.FORMATS[payload.format][0],
            "height": gemini_service.FORMATS[payload.format][1],
        },
    }


@router.post(
    "/assets",
    response_model=SocialContentAssetEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def upload_asset_route(
    file: UploadFile | None = File(default=None),
    alt_text: str | None = Form(default=None),
    actor: models.User = Depends(require_permission("marketing.manage")),
    session: Session = Depends(get_db),
) -> Any:
    if file is None or not file.filename:
        return _error("Choose an image to upload.", 422)
    original_name = secure_filename(file.filename)
    if not original_name:
        return _error("The image filename is invalid.", 422)

    file.file.seek(0)
    content = file.file.read(_MAX_ASSET_BYTES + 1)
    if len(content) > _MAX_ASSET_BYTES:
        return _error("Images must be 10 MB or smaller.", 413)
    metadata = _inspect_image(content)
    if metadata is None:
        return _error("The uploaded file is not a valid supported image.", 415)

    mime_type, extension, width, height = metadata
    storage_key = f"{uuid4().hex}{extension}"
    upload_dir = _social_content_root() / str(actor.id)
    destination = upload_dir / storage_key
    try:
        upload_dir.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
        asset: Any = models.SocialContentAsset()
        asset.user_id = actor.id
        asset.original_filename = original_name[:255]
        asset.storage_key = storage_key
        asset.mime_type = mime_type
        asset.size_bytes = len(content)
        asset.width = width
        asset.height = height
        asset.alt_text = (alt_text or "").strip()[:500] or None
        session.add(asset)
        session.flush()
        create_audit_log(
            db,
            operation="create",
            entity_type="social_content_asset",
            entity_id=asset.id,
            changes={"filename": asset.original_filename},
        )
        session.commit()
    except Exception:
        session.rollback()
        destination.unlink(missing_ok=True)
        logger.exception("social_content.asset_upload_failed", actor_id=actor.id)
        return _error("The image could not be saved.", 500)

    logger.info("social_content.asset_uploaded", actor_id=actor.id, asset_id=asset.id)
    return {"success": True, "data": _asset_to_dict(asset)}


@router.post("/assets/import-starter-pack", response_model=StarterPackImportEnvelope)
def import_starter_pack_route(
    actor: models.User = Depends(require_permission("marketing.manage")),
    session: Session = Depends(get_db),
) -> Any:
    source_dir = Path(__file__).resolve().parents[2] / "marketing" / "kevin-martel" / "Attempt 5"
    if not source_dir.is_dir():
        return _error("The starter asset pack is unavailable in this deployment.", 503)

    existing = set(
        session.execute(
            sa.select(models.SocialContentAsset.original_filename).where(
                models.SocialContentAsset.user_id == actor.id
            )
        )
        .scalars()
        .all()
    )
    created: list[Any] = []
    destinations: list[Path] = []
    asset_dir = _social_content_root() / str(actor.id)
    try:
        asset_dir.mkdir(parents=True, exist_ok=True)
        for filename, alt_text in _STARTER_ASSETS:
            if filename in existing:
                continue
            source = source_dir / filename
            if not source.is_file():
                raise FileNotFoundError(filename)
            content = source.read_bytes()
            if len(content) > _MAX_ASSET_BYTES:
                raise ValueError(filename)
            metadata = _inspect_image(content)
            if metadata is None:
                raise ValueError(filename)
            mime_type, extension, width, height = metadata
            storage_key = f"{uuid4().hex}{extension}"
            destination = asset_dir / storage_key
            destination.write_bytes(content)
            destinations.append(destination)
            asset: Any = models.SocialContentAsset()
            asset.user_id = actor.id
            asset.original_filename = filename
            asset.storage_key = storage_key
            asset.mime_type = mime_type
            asset.size_bytes = len(content)
            asset.width = width
            asset.height = height
            asset.alt_text = alt_text
            session.add(asset)
            created.append(asset)
        session.flush()
        for asset in created:
            create_audit_log(
                db,
                operation="create",
                entity_type="social_content_asset",
                entity_id=asset.id,
                changes={"filename": asset.original_filename, "source": "starter_pack"},
            )
        session.commit()
    except Exception:
        session.rollback()
        for destination in destinations:
            destination.unlink(missing_ok=True)
        logger.exception("social_content.starter_pack_failed", actor_id=actor.id)
        return _error("The starter assets could not be imported.", 500)

    logger.info(
        "social_content.starter_pack_imported",
        actor_id=actor.id,
        imported=len(created),
    )
    return {
        "success": True,
        "data": {"imported": len(created), "skipped": len(_STARTER_ASSETS) - len(created)},
    }


@router.get("/assets/{asset_id}/content")
def get_asset_content_route(
    asset_id: int,
    actor: models.User = Depends(require_permission("marketing.manage")),
    session: Session = Depends(get_db),
) -> Any:
    asset = _owned_asset(session, asset_id, actor.id)
    if asset is None:
        return _error("Image not found.", 404)
    path = _resolve_social_asset_path(asset.user_id, asset.storage_key)
    if not path.is_file():
        return _error("Image file is missing.", 404)
    return FileResponse(
        path=str(path),
        media_type=asset.mime_type,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.delete("/assets/{asset_id}", response_model=SocialSuccessResponse)
def delete_asset_route(
    asset_id: int,
    actor: models.User = Depends(require_permission("marketing.manage")),
    session: Session = Depends(get_db),
) -> Any:
    asset = _owned_asset(session, asset_id, actor.id)
    if asset is None:
        return _error("Image not found.", 404)
    primary_path = _social_content_root() / str(asset.user_id) / asset.storage_key
    legacy_path = _legacy_social_content_root() / str(asset.user_id) / asset.storage_key
    create_audit_log(
        db,
        operation="delete",
        entity_type="social_content_asset",
        entity_id=asset.id,
        changes={"filename": asset.original_filename},
    )
    session.delete(asset)
    session.commit()
    primary_path.unlink(missing_ok=True)
    if legacy_path != primary_path:
        legacy_path.unlink(missing_ok=True)
    logger.info("social_content.asset_deleted", actor_id=actor.id, asset_id=asset_id)
    return {"success": True}


@router.get("/drafts", response_model=SocialPostDraftPageResponse)
def list_drafts_route(
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=50, ge=1, le=200),
    actor: models.User = Depends(require_permission("marketing.manage")),
    session: Session = Depends(get_db),
) -> Any:
    filters = [models.SocialPostDraft.user_id == actor.id]
    if status_filter in ("draft", "ready", "scheduled", "published"):
        filters.append(models.SocialPostDraft.status == status_filter)

    total = int(
        session.execute(
            sa.select(sa.func.count()).select_from(models.SocialPostDraft).where(*filters)
        ).scalar_one()
    )
    items = list(
        session.execute(
            sa.select(models.SocialPostDraft)
            .where(*filters)
            .order_by(
                models.SocialPostDraft.updated_at.desc(),
                models.SocialPostDraft.id.desc(),
            )
            .limit(per_page)
            .offset((page - 1) * per_page)
        )
        .scalars()
        .all()
    )
    pages = math.ceil(total / per_page) if total else 0
    return {
        "success": True,
        "data": [_draft_to_dict(draft) for draft in items],
        "total": total,
        "page": page,
        "pages": pages,
    }


@router.post(
    "/drafts",
    response_model=SocialPostDraftEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def create_draft_route(
    payload: SocialPostDraftCreateRequest,
    actor: models.User = Depends(require_permission("marketing.manage")),
    session: Session = Depends(get_db),
) -> Any:
    if payload.asset_id is not None and _owned_asset(session, payload.asset_id, actor.id) is None:
        return _error("Select an image from your asset library.", 422)

    draft: Any = models.SocialPostDraft()
    draft.user_id = actor.id
    draft.title = payload.title
    draft.caption = payload.caption
    draft.platforms = list(payload.platforms)
    draft.asset_id = payload.asset_id
    draft.status = payload.status
    session.add(draft)
    session.flush()
    create_audit_log(
        db,
        operation="create",
        entity_type="social_post_draft",
        entity_id=draft.id,
        changes={"title": draft.title, "platforms": draft.platforms, "status": draft.status},
    )
    session.commit()
    logger.info("social_content.draft_created", actor_id=actor.id, draft_id=draft.id)
    return {"success": True, "data": _draft_to_dict(draft)}


@router.get("/drafts/{draft_id}", response_model=SocialPostDraftEnvelope)
def get_draft_route(
    draft_id: int,
    actor: models.User = Depends(require_permission("marketing.manage")),
    session: Session = Depends(get_db),
) -> Any:
    draft = session.execute(
        sa.select(models.SocialPostDraft).where(
            models.SocialPostDraft.id == draft_id,
            models.SocialPostDraft.user_id == actor.id,
        )
    ).scalar_one_or_none()
    if draft is None:
        return _error("Post draft not found.", 404)
    return {"success": True, "data": _draft_to_dict(draft)}


@router.put("/drafts/{draft_id}", response_model=SocialPostDraftEnvelope)
def update_draft_route(
    draft_id: int,
    payload: SocialPostDraftUpdateRequest,
    actor: models.User = Depends(require_permission("marketing.manage")),
    session: Session = Depends(get_db),
) -> Any:
    draft = session.execute(
        sa.select(models.SocialPostDraft).where(
            models.SocialPostDraft.id == draft_id,
            models.SocialPostDraft.user_id == actor.id,
        )
    ).scalar_one_or_none()
    if draft is None:
        return _error("Post draft not found.", 404)
    if draft.status == "published":
        return _error("Published posts cannot be edited here.", 409)

    data = payload.model_dump(exclude_unset=True)
    if (
        "asset_id" in data
        and data["asset_id"] is not None
        and _owned_asset(session, data["asset_id"], actor.id) is None
    ):
        return _error("Select an image from your asset library.", 422)

    for key, value in data.items():
        setattr(draft, key, value)
    draft.updated_at = datetime.now(UTC).replace(tzinfo=None)
    create_audit_log(
        db,
        operation="update",
        entity_type="social_post_draft",
        entity_id=draft.id,
        changes={key: data[key] for key in ("title", "platforms", "status") if key in data},
    )
    session.commit()
    logger.info("social_content.draft_updated", actor_id=actor.id, draft_id=draft.id)
    return {"success": True, "data": _draft_to_dict(draft)}


@router.post("/drafts/{draft_id}/mark-published", response_model=SocialPostDraftEnvelope)
def mark_draft_published_route(
    draft_id: int,
    payload: SocialPostPublishRequest | None = None,
    actor: models.User = Depends(require_permission("marketing.manage")),
    session: Session = Depends(get_db),
) -> Any:
    draft = session.execute(
        sa.select(models.SocialPostDraft).where(
            models.SocialPostDraft.id == draft_id,
            models.SocialPostDraft.user_id == actor.id,
        )
    ).scalar_one_or_none()
    if draft is None:
        return _error("Post draft not found.", 404)
    if draft.status not in ("ready", "scheduled"):
        return _error("Mark the post ready before recording it as published.", 409)

    now = datetime.now(UTC).replace(tzinfo=None)
    draft.status = "published"
    draft.published_at = now
    draft.published_url = payload.published_url if payload else None
    draft.updated_at = now
    create_audit_log(
        db,
        operation="update",
        entity_type="social_post_draft",
        entity_id=draft.id,
        changes={"status": "published", "published_url": draft.published_url},
    )
    session.commit()
    logger.info("social_content.draft_published", actor_id=actor.id, draft_id=draft.id)
    return {"success": True, "data": _draft_to_dict(draft)}


@router.delete("/drafts/{draft_id}", response_model=SocialSuccessResponse)
def delete_draft_route(
    draft_id: int,
    actor: models.User = Depends(require_permission("marketing.manage")),
    session: Session = Depends(get_db),
) -> Any:
    draft = session.execute(
        sa.select(models.SocialPostDraft).where(
            models.SocialPostDraft.id == draft_id,
            models.SocialPostDraft.user_id == actor.id,
        )
    ).scalar_one_or_none()
    if draft is None:
        return _error("Post draft not found.", 404)
    if draft.status == "published":
        return _error("Published records cannot be deleted here.", 409)

    create_audit_log(
        db,
        operation="delete",
        entity_type="social_post_draft",
        entity_id=draft.id,
        changes={"title": draft.title},
    )
    session.delete(draft)
    session.commit()
    logger.info("social_content.draft_deleted", actor_id=actor.id, draft_id=draft_id)
    return {"success": True}


# ===========================================================================
# Buffer Publishing & Public Media Delivery
# ===========================================================================


@router.get(
    "/public-media/{token}",
    include_in_schema=False,
    dependencies=[Depends(rate_limit("social.public_media", limits=((120, 60),)))],
)
def get_public_media_route(
    token: str,
    session: Session = Depends(get_db),
) -> Any:
    """Serve tokenized campaign artwork for Buffer media fetching over HTTPS."""
    if not _PUBLIC_TOKEN_RE.fullmatch(token):
        return _error("Image not found.", 404)
    asset = session.execute(
        sa.select(models.SocialContentAsset).where(
            models.SocialContentAsset.public_share_token == token
        )
    ).scalar_one_or_none()
    if asset is None:
        return _error("Image not found.", 404)
    path = _resolve_social_asset_path(asset.user_id, asset.storage_key)
    if not path.is_file():
        return _error("Image file is missing.", 404)
    return FileResponse(
        path=str(path),
        media_type=asset.mime_type,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "public, max-age=3600",
        },
    )


@router.get("/buffer/channels", response_model=SocialBufferChannelsEnvelope)
def list_buffer_channels_route(
    actor: models.User = Depends(require_permission("marketing.manage")),
) -> Any:
    if not actor.buffer_api_key:
        return {
            "success": True,
            "data": {
                "connected": False,
                "organization_name": None,
                "publish_now_enabled": bool(get_config("BUFFER_ALLOW_PUBLISH_NOW", False)),
                "channels": [],
            },
        }
    try:
        api_key = buffer_service.get_user_buffer_api_key(actor)
        info = buffer_service.validate_and_list_channels(api_key, supported_only=True)
    except buffer_service.BufferIntegrationError as exc:
        return _error(str(exc), exc.status_code)

    return {
        "success": True,
        "data": {
            "connected": True,
            "organization_name": info["organization_name"] or actor.buffer_organization_name,
            "publish_now_enabled": bool(get_config("BUFFER_ALLOW_PUBLISH_NOW", False)),
            "channels": info["channels"],
        },
    }


@router.get("/buffer/schedule", response_model=SocialBufferScheduleEnvelope)
def list_buffer_schedule_route(
    status_scope: str = Query(default="all", alias="status"),
    channel_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    actor: models.User = Depends(require_permission("marketing.manage")),
    session: Session = Depends(get_db),
) -> Any:
    """Pull the authenticated user's live Buffer post schedule (upcoming, drafts, sent)."""
    if status_scope not in ("all", "upcoming", "draft", "sent"):
        status_scope = "all"

    if not actor.buffer_api_key:
        return {
            "success": True,
            "data": {
                "connected": False,
                "organization_name": None,
                "publish_now_enabled": bool(get_config("BUFFER_ALLOW_PUBLISH_NOW", False)),
                "channels": [],
                "posts": [],
                "fetched_at": None,
            },
        }

    try:
        api_key = buffer_service.get_user_buffer_api_key(actor)
        result = buffer_service.list_schedule_posts(
            api_key,
            channel_id=(channel_id or "").strip() or None,
            status_scope=status_scope,
            limit=limit,
        )
    except buffer_service.BufferIntegrationError as exc:
        return _error(str(exc), exc.status_code)

    posts = result["posts"]
    post_ids = [post["id"] for post in posts]
    draft_lookup: dict[str, tuple[int, str]] = {}
    if post_ids:
        deliveries = (
            session.execute(
                sa.select(
                    models.SocialPostBufferDelivery.buffer_post_id,
                    models.SocialPostDraft.id,
                    models.SocialPostDraft.title,
                )
                .join(
                    models.SocialPostDraft,
                    models.SocialPostDraft.id == models.SocialPostBufferDelivery.draft_id,
                )
                .where(
                    models.SocialPostBufferDelivery.user_id == actor.id,
                    models.SocialPostBufferDelivery.buffer_post_id.in_(post_ids),
                )
            )
            .all()
        )
        for buf_id, d_id, d_title in deliveries:
            if buf_id:
                draft_lookup[str(buf_id)] = (int(d_id), str(d_title))

    enriched_posts: list[dict[str, Any]] = []
    for post in posts:
        linked = draft_lookup.get(post["id"])
        enriched_posts.append(
            {
                **post,
                "local_draft_id": linked[0] if linked else None,
                "local_draft_title": linked[1] if linked else None,
            }
        )

    return {
        "success": True,
        "data": {
            "connected": True,
            "organization_name": result["organization_name"] or actor.buffer_organization_name,
            "publish_now_enabled": bool(get_config("BUFFER_ALLOW_PUBLISH_NOW", False)),
            "channels": result["channels"],
            "posts": enriched_posts,
            "fetched_at": datetime.now(UTC).isoformat(),
        },
    }


@router.post("/drafts/{draft_id}/send-to-buffer", response_model=SocialSendToBufferEnvelope)
def send_draft_to_buffer_route(
    draft_id: int,
    payload: SocialSendToBufferRequest,
    request: Request,
    actor: models.User = Depends(require_permission("marketing.manage")),
    session: Session = Depends(get_db),
) -> Any:
    draft = session.execute(
        sa.select(models.SocialPostDraft).where(
            models.SocialPostDraft.id == draft_id,
            models.SocialPostDraft.user_id == actor.id,
        )
    ).scalar_one_or_none()
    if draft is None:
        return _error("Post draft not found.", 404)
    if draft.status == "published":
        return _error("Published posts cannot be sent to Buffer again.", 409)
    if not (draft.caption or "").strip() and draft.asset is None:
        return _error("Add a caption or image before sending to Buffer.", 422)

    due_at_dt: datetime | None = None
    if payload.mode == "custom_scheduled":
        due_at_dt = buffer_service.parse_buffer_datetime(payload.due_at)
        if due_at_dt is None:
            return _error("Provide a valid ISO-8601 scheduled date and time.", 422)

    try:
        api_key = buffer_service.get_user_buffer_api_key(actor)
        channel_info = buffer_service.validate_and_list_channels(api_key, supported_only=True)
    except buffer_service.BufferIntegrationError as exc:
        return _error(str(exc), exc.status_code)

    available_by_id = {ch["id"]: ch for ch in channel_info["channels"]}
    selected_channels: list[dict[str, Any]] = []
    for ch_id in payload.channel_ids:
        channel = available_by_id.get(ch_id)
        if channel is None:
            return _error(
                "One or more selected channels are unavailable or not supported (Facebook/Instagram only).",
                422,
            )
        selected_channels.append(channel)

    if any(ch["service"] == "instagram" for ch in selected_channels) and draft.asset is None:
        return _error(
            "Instagram posts require an image from your Asset Library before sending to Buffer.",
            422,
        )

    image_url: str | None = None
    if draft.asset is not None:
        asset_path = _resolve_social_asset_path(draft.asset.user_id, draft.asset.storage_key)
        if not asset_path.is_file():
            return _error("The attached image file is missing from storage.", 404)
        if not draft.asset.public_share_token:
            draft.asset.public_share_token = secrets.token_urlsafe(32)
            session.flush()
        public_base = _resolve_public_api_base(request)
        image_url = f"{public_base}/api/social-content/public-media/{draft.asset.public_share_token}"

    now = datetime.now(UTC).replace(tzinfo=None)
    deliveries: list[Any] = []
    errors: list[str] = []
    succeeded = 0

    for channel in selected_channels:
        delivery: Any = models.SocialPostBufferDelivery()
        delivery.draft_id = draft.id
        delivery.user_id = actor.id
        delivery.channel_id = channel["id"]
        delivery.channel_name = channel["name"]
        delivery.service = channel["service"]
        delivery.mode = payload.mode
        delivery.due_at = due_at_dt
        try:
            created = buffer_service.create_post(
                api_key,
                channel_id=channel["id"],
                text=(draft.caption or "").strip(),
                service=channel["service"],
                mode=payload.mode,
                due_at=due_at_dt,
                image_url=image_url,
            )
            delivery.buffer_post_id = created["buffer_post_id"]
            delivery.status = created["status"]
            delivery.due_at = created["due_at"] or due_at_dt
            succeeded += 1
        except buffer_service.BufferIntegrationError as exc:
            delivery.status = "error"
            delivery.error_message = str(exc)[:1000]
            errors.append(f"{channel['name']}: {exc}")
        session.add(delivery)
        deliveries.append(delivery)

    if succeeded > 0 and payload.mode in ("add_to_queue", "custom_scheduled"):
        draft.status = "scheduled"
        draft.updated_at = now
    elif succeeded > 0:
        draft.updated_at = now

    session.flush()
    create_audit_log(
        db,
        operation="send_to_buffer",
        entity_type="social_post_draft",
        entity_id=draft.id,
        changes={
            "mode": payload.mode,
            "channels": [ch["service"] for ch in selected_channels],
            "succeeded": succeeded,
            "failed": len(errors),
        },
    )
    session.commit()
    session.refresh(draft)

    if succeeded == 0:
        return _error(errors[0] if errors else "Could not send this post to Buffer.", 400)

    logger.info(
        "social_content.sent_to_buffer",
        actor_id=actor.id,
        draft_id=draft.id,
        mode=payload.mode,
        succeeded=succeeded,
        failed=len(errors),
    )
    return {
        "success": True,
        "data": {
            "draft": _draft_to_dict(draft),
            "deliveries": [_delivery_to_dict(item) for item in deliveries],
            "errors": errors,
        },
    }


@router.post("/drafts/{draft_id}/sync-buffer-status", response_model=SocialPostDraftEnvelope)
def sync_buffer_status_route(
    draft_id: int,
    actor: models.User = Depends(require_permission("marketing.manage")),
    session: Session = Depends(get_db),
) -> Any:
    draft = session.execute(
        sa.select(models.SocialPostDraft).where(
            models.SocialPostDraft.id == draft_id,
            models.SocialPostDraft.user_id == actor.id,
        )
    ).scalar_one_or_none()
    if draft is None:
        return _error("Post draft not found.", 404)

    tracked = [d for d in (draft.buffer_deliveries or []) if d.buffer_post_id]
    if not tracked:
        return _error("This draft has not been sent to Buffer yet.", 409)

    try:
        api_key = buffer_service.get_user_buffer_api_key(actor)
    except buffer_service.BufferIntegrationError as exc:
        return _error(str(exc), exc.status_code)

    now = datetime.now(UTC).replace(tzinfo=None)
    for delivery in tracked:
        try:
            latest = buffer_service.get_post_status(api_key, delivery.buffer_post_id)
            delivery.status = latest["status"]
            delivery.due_at = latest["due_at"] or delivery.due_at
            delivery.sent_at = latest["sent_at"] or delivery.sent_at
            delivery.external_link = latest["external_link"] or delivery.external_link
            delivery.error_message = None
            delivery.updated_at = now
        except buffer_service.BufferIntegrationError as exc:
            delivery.error_message = str(exc)[:1000]
            delivery.updated_at = now

    if all(delivery.status == "sent" for delivery in tracked):
        draft.status = "published"
        sent_times = [d.sent_at for d in tracked if d.sent_at]
        draft.published_at = draft.published_at or (max(sent_times) if sent_times else now)
        first_link = next((d.external_link for d in tracked if d.external_link), None)
        if first_link and not draft.published_url:
            draft.published_url = first_link
        draft.updated_at = now

    session.commit()
    session.refresh(draft)
    logger.info("social_content.buffer_synced", actor_id=actor.id, draft_id=draft.id)
    return {"success": True, "data": _draft_to_dict(draft)}
