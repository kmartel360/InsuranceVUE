"""FastAPI router for Social Content Library, Branding & Post Drafts (Track C, Slice C1).

Replaces ``app/api/social_content.py`` with native FastAPI routes, Pydantic v2
validation, IAM ``marketing.manage`` enforcement, owner-isolated storage,
structlog, and AuditLog.
"""

from __future__ import annotations

import base64
import math
import warnings
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import Any
from uuid import uuid4

import sqlalchemy as sa
import structlog
from fastapi import Depends, File, Form, Query, UploadFile, status
from fastapi.responses import FileResponse, JSONResponse
from PIL import Image, UnidentifiedImageError
from sqlalchemy.orm import Session
from werkzeug.utils import secure_filename

import models
from app.config import get_instance_path
from app.extensions import db
from app.fastapi_deps import get_db, require_permission
from app.routers.base import create_router
from app.schemas.social_content import (
    GeneratedSocialImageEnvelope,
    SocialBrandProfileEnvelope,
    SocialBrandProfileRequest,
    SocialContentAssetEnvelope,
    SocialContentAssetPageResponse,
    SocialImageGenerationRequest,
    SocialPostDraftCreateRequest,
    SocialPostDraftEnvelope,
    SocialPostDraftPageResponse,
    SocialPostDraftUpdateRequest,
    SocialPostPublishRequest,
    SocialSuccessResponse,
    StarterPackImportEnvelope,
)
from app.utils.core.audit import create_audit_log

logger = structlog.get_logger(__name__)

router = create_router(prefix="/api/social-content", tags=["social-content"])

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
    return JSONResponse(status_code=status_code, content={"success": False, "error": message})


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
    }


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


@router.post("/generate-image", response_model=GeneratedSocialImageEnvelope)
def generate_social_image_route(
    payload: SocialImageGenerationRequest,
    actor: models.User = Depends(require_permission("marketing.manage")),
    session: Session = Depends(get_db),
) -> Any:
    from app.services.copilot import image_generation_service
    from app.services.copilot.github_oauth_service import CopilotIntegrationError

    if not actor.github_copilot_access_token:
        return _error("Connect your GitHub Copilot account in Account Settings first.", 400)

    profile = session.get(models.SocialBrandProfile, actor.id)
    settings = profile.settings if profile and payload.apply_branding else None
    logo_content = None
    if profile and settings is not None and profile.logo_asset_id:
        logo = _owned_asset(session, profile.logo_asset_id, actor.id)
        if logo is not None:
            logo_path = (
                get_instance_path() / "social-content" / str(logo.user_id) / logo.storage_key
            )
            if logo_path.is_file():
                logo_content = logo_path.read_bytes()

    try:
        content = image_generation_service.generate_image(
            actor.id,
            payload.prompt,
            payload.format,
            profile.settings.get("guidelines", "") if profile else "",
        )
        if len(content) > _MAX_ASSET_BYTES or _inspect_image(content) is None:
            return _error("The image service returned an invalid or oversized image.", 502)
        composed = image_generation_service.compose_branding(
            content, payload.format, settings, logo_content
        )
    except CopilotIntegrationError as exc:
        return _error(str(exc), 503)

    create_audit_log(
        db,
        operation="generate",
        entity_type="social_content_image",
        entity_id=actor.id,
        note="Generated an image preview; not saved to the asset library.",
    )
    session.commit()
    logger.info("social_content.image_generated", actor_id=actor.id, format=payload.format)
    return {
        "success": True,
        "data": {
            "image_base64": base64.b64encode(composed).decode("ascii"),
            "mime_type": "image/png",
            "width": image_generation_service.FORMATS[payload.format][0],
            "height": image_generation_service.FORMATS[payload.format][1],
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
    upload_dir = get_instance_path() / "social-content" / str(actor.id)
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
    asset_dir = get_instance_path() / "social-content" / str(actor.id)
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
    path = get_instance_path() / "social-content" / str(asset.user_id) / asset.storage_key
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
    path = get_instance_path() / "social-content" / str(asset.user_id) / asset.storage_key
    create_audit_log(
        db,
        operation="delete",
        entity_type="social_content_asset",
        entity_id=asset.id,
        changes={"filename": asset.original_filename},
    )
    session.delete(asset)
    session.commit()
    path.unlink(missing_ok=True)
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
    if status_filter in ("draft", "ready", "published"):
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
    if draft.status != "ready":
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
