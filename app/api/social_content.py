"""DEPRECATED(modernization): Legacy Flask social content library and post drafts blueprint.

Replaced by FastAPI ``app/routers/social_content.py`` + ``app/schemas/social_content.py``
(Track C, Slice C1). Unregistered from ``app/api/__init__.py``; scheduled for removal in Phase 4 cleanup.
"""

from __future__ import annotations

from datetime import datetime
import base64
from io import BytesIO
import logging
from pathlib import Path
import warnings
from uuid import uuid4

from flask import Blueprint, current_app, g, jsonify, request, send_file
from marshmallow import ValidationError
from PIL import Image, UnidentifiedImageError
from werkzeug.utils import secure_filename

from app.extensions import db
from app.utils.audit import create_audit_log
from models import SocialBrandProfile, SocialContentAsset, SocialPostDraft
from .schemas import SocialBrandProfileSchema, SocialImageGenerationSchema, SocialPostDraftInputSchema, SocialPostPublishSchema
from .utils import register_error_handlers


logger = logging.getLogger(__name__)
social_content_bp = Blueprint('social_content', __name__, url_prefix='/social-content')
register_error_handlers(social_content_bp)

_MAX_ASSET_BYTES = 10 * 1024 * 1024
_MAX_IMAGE_PIXELS = 40_000_000
_IMAGE_FORMATS = {
    'JPEG': ('image/jpeg', '.jpg'),
    'PNG': ('image/png', '.png'),
    'WEBP': ('image/webp', '.webp'),
}
_draft_schema = SocialPostDraftInputSchema()
_publish_schema = SocialPostPublishSchema()
_STARTER_ASSETS = (
    ('auto-insurance-post.png', 'Auto insurance social post'),
    ('brand-intro-post.png', 'All-Risks broker introduction post'),
    ('brand-story.png', 'All-Risks brand story'),
    ('commercial-auto-post.png', 'Commercial auto insurance social post'),
    ('commercial-story.png', 'Commercial insurance story'),
    ('facebook-cover.png', 'All-Risks Facebook cover'),
    ('home-auto-post.png', 'Home and auto insurance social post'),
    ('home-insurance-post.png', 'Home insurance social post'),
    ('roofing-contractor-post.png', 'Roofing contractor social post'),
    ('small-business-post.png', 'Small business insurance social post'),
    ('square-brand-post.png', 'All-Risks square social post'),
    ('tools-equipment-post.png', 'Contractor tools and equipment social post'),
)


def _error(message, status):
    return jsonify({'success': False, 'error': message}), status


def _asset_to_dict(asset):
    return {
        'id': asset.id,
        'original_filename': asset.original_filename,
        'mime_type': asset.mime_type,
        'size_bytes': asset.size_bytes,
        'width': asset.width,
        'height': asset.height,
        'alt_text': asset.alt_text,
        'created_at': asset.created_at.isoformat() if asset.created_at else None,
        'content_url': f'/api/social-content/assets/{asset.id}/content',
    }


def _draft_to_dict(draft):
    return {
        'id': draft.id,
        'title': draft.title,
        'caption': draft.caption,
        'platforms': draft.platforms or [],
        'status': draft.status,
        'published_at': draft.published_at.isoformat() if draft.published_at else None,
        'published_url': draft.published_url,
        'created_at': draft.created_at.isoformat() if draft.created_at else None,
        'updated_at': draft.updated_at.isoformat() if draft.updated_at else None,
        'asset': _asset_to_dict(draft.asset) if draft.asset else None,
    }


def _owned_asset(asset_id, user_id):
    return SocialContentAsset.query.filter_by(id=asset_id, user_id=user_id).first()


def _inspect_image(content):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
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
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        return None


def _load_payload(schema, payload, partial=False):
    try:
        return schema.load(payload, partial=partial), None
    except ValidationError as error:
        return None, (jsonify({'success': False, 'error': 'Validation failed', 'details': error.messages}), 422)


@social_content_bp.get('/assets')
def list_assets():
    user_id = g.current_user.id
    page = max(request.args.get('page', 1, type=int), 1)
    per_page = min(max(request.args.get('per_page', 50, type=int), 1), 200)
    query = SocialContentAsset.query.filter_by(user_id=user_id).order_by(
        SocialContentAsset.created_at.desc(), SocialContentAsset.id.desc(),
    )
    result = query.paginate(page=page, per_page=per_page, error_out=False)
    return jsonify({
        'success': True,
        'data': [_asset_to_dict(asset) for asset in result.items],
        'total': result.total,
        'page': result.page,
        'pages': result.pages,
    })


@social_content_bp.get('/branding')
def get_branding():
    profile = db.session.get(SocialBrandProfile, g.current_user.id)
    settings = SocialBrandProfileSchema().load({})
    if profile:
        settings.update(profile.settings)
        settings['logo_asset_id'] = profile.logo_asset_id
    return jsonify({'success': True, 'data': settings})


@social_content_bp.put('/branding')
def save_branding():
    settings, error = _load_payload(SocialBrandProfileSchema(), request.get_json(silent=True) or {})
    if error:
        return error
    logo_id = settings.pop('logo_asset_id')
    if logo_id is not None and _owned_asset(logo_id, g.current_user.id) is None:
        return _error('Choose a logo from your own asset library.', 422)
    profile = db.session.get(SocialBrandProfile, g.current_user.id)
    if profile is None:
        profile = SocialBrandProfile(user_id=g.current_user.id)
        db.session.add(profile)
    profile.settings = settings
    profile.logo_asset_id = logo_id
    create_audit_log(db, operation='update', entity_type='social_brand_profile', entity_id=g.current_user.id)
    db.session.commit()
    return jsonify({'success': True, 'data': {**settings, 'logo_asset_id': logo_id}})


@social_content_bp.post('/generate-image')
def generate_social_image():
    from app.services.copilot import image_generation_service
    from app.services.copilot.github_oauth_service import CopilotIntegrationError

    payload, error = _load_payload(SocialImageGenerationSchema(), request.get_json(silent=True) or {})
    if error:
        return error
    if not g.current_user.github_copilot_access_token:
        return _error('Connect your GitHub Copilot account in Account Settings first.', 400)
    profile = db.session.get(SocialBrandProfile, g.current_user.id)
    settings = profile.settings if profile and payload['apply_branding'] else None
    logo_content = None
    if profile and settings is not None and profile.logo_asset_id:
        logo = _owned_asset(profile.logo_asset_id, g.current_user.id)
        if logo:
            logo_path = Path(current_app.instance_path) / 'social-content' / str(logo.user_id) / logo.storage_key
            if logo_path.is_file():
                logo_content = logo_path.read_bytes()
    try:
        content = image_generation_service.generate_image(
            g.current_user.id, payload['prompt'], payload['format'],
            profile.settings.get('guidelines', '') if profile else '',
        )
        if len(content) > _MAX_ASSET_BYTES or _inspect_image(content) is None:
            return _error('The image service returned an invalid or oversized image.', 502)
        composed = image_generation_service.compose_branding(content, payload['format'], settings, logo_content)
    except CopilotIntegrationError as exc:
        return _error(str(exc), 503)
    create_audit_log(
        db, operation='generate', entity_type='social_content_image', entity_id=g.current_user.id,
        note='Generated an image preview; not saved to the asset library.',
    )
    db.session.commit()
    return jsonify({'success': True, 'data': {
        'image_base64': base64.b64encode(composed).decode('ascii'),
        'mime_type': 'image/png',
        'width': image_generation_service.FORMATS[payload['format']][0],
        'height': image_generation_service.FORMATS[payload['format']][1],
    }})


@social_content_bp.post('/assets')
def upload_asset():
    uploaded = request.files.get('file')
    if uploaded is None or not uploaded.filename:
        return _error('Choose an image to upload.', 422)
    original_name = secure_filename(uploaded.filename)
    if not original_name:
        return _error('The image filename is invalid.', 422)

    content = uploaded.stream.read(_MAX_ASSET_BYTES + 1)
    if len(content) > _MAX_ASSET_BYTES:
        return _error('Images must be 10 MB or smaller.', 413)
    metadata = _inspect_image(content)
    if metadata is None:
        return _error('The uploaded file is not a valid supported image.', 415)
    mime_type, extension, width, height = metadata
    storage_key = f'{uuid4().hex}{extension}'
    upload_dir = Path(current_app.instance_path) / 'social-content' / str(g.current_user.id)
    destination = upload_dir / storage_key
    try:
        upload_dir.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
        asset = SocialContentAsset(
            user_id=g.current_user.id,
            original_filename=original_name[:255],
            storage_key=storage_key,
            mime_type=mime_type,
            size_bytes=len(content),
            width=width,
            height=height,
            alt_text=(request.form.get('alt_text') or '').strip()[:500] or None,
        )
        db.session.add(asset)
        db.session.flush()
        create_audit_log(
            db, operation='create', entity_type='social_content_asset',
            entity_id=asset.id, changes={'filename': asset.original_filename},
        )
        db.session.commit()
    except Exception:
        db.session.rollback()
        destination.unlink(missing_ok=True)
        logger.exception('Could not save uploaded social content asset')
        return _error('The image could not be saved.', 500)
    return jsonify({'success': True, 'data': _asset_to_dict(asset)}), 201


@social_content_bp.post('/assets/import-starter-pack')
def import_starter_pack():
    user_id = g.current_user.id
    source_dir = Path(current_app.root_path).resolve().parent / 'marketing' / 'kevin-martel' / 'Attempt 5'
    if not source_dir.is_dir():
        return _error('The starter asset pack is unavailable in this deployment.', 503)

    existing = {
        asset.original_filename
        for asset in SocialContentAsset.query.filter_by(user_id=user_id).all()
    }
    created = []
    destinations = []
    asset_dir = Path(current_app.instance_path) / 'social-content' / str(user_id)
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
            storage_key = f'{uuid4().hex}{extension}'
            destination = asset_dir / storage_key
            destination.write_bytes(content)
            destinations.append(destination)
            asset = SocialContentAsset(
                user_id=user_id, original_filename=filename, storage_key=storage_key,
                mime_type=mime_type, size_bytes=len(content), width=width, height=height,
                alt_text=alt_text,
            )
            db.session.add(asset)
            created.append(asset)
        db.session.flush()
        for asset in created:
            create_audit_log(
                db, operation='create', entity_type='social_content_asset',
                entity_id=asset.id, changes={'filename': asset.original_filename, 'source': 'starter_pack'},
            )
        db.session.commit()
    except Exception:
        db.session.rollback()
        for destination in destinations:
            destination.unlink(missing_ok=True)
        logger.exception('Could not import social content starter assets for user %s', user_id)
        return _error('The starter assets could not be imported.', 500)

    return jsonify({
        'success': True,
        'data': {'imported': len(created), 'skipped': len(_STARTER_ASSETS) - len(created)},
    })


@social_content_bp.get('/assets/<int:asset_id>/content')
def get_asset_content(asset_id):
    asset = _owned_asset(asset_id, g.current_user.id)
    if asset is None:
        return _error('Image not found.', 404)
    path = Path(current_app.instance_path) / 'social-content' / str(asset.user_id) / asset.storage_key
    if not path.is_file():
        return _error('Image file is missing.', 404)
    response = send_file(path, mimetype=asset.mime_type, as_attachment=False, max_age=0)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Cache-Control'] = 'private, no-store'
    return response


@social_content_bp.delete('/assets/<int:asset_id>')
def delete_asset(asset_id):
    asset = _owned_asset(asset_id, g.current_user.id)
    if asset is None:
        return _error('Image not found.', 404)
    path = Path(current_app.instance_path) / 'social-content' / str(asset.user_id) / asset.storage_key
    create_audit_log(
        db, operation='delete', entity_type='social_content_asset',
        entity_id=asset.id, changes={'filename': asset.original_filename},
    )
    db.session.delete(asset)
    db.session.commit()
    path.unlink(missing_ok=True)
    return jsonify({'success': True})


@social_content_bp.get('/drafts')
def list_drafts():
    query = SocialPostDraft.query.filter_by(user_id=g.current_user.id)
    status = request.args.get('status')
    if status in ('draft', 'ready', 'published'):
        query = query.filter_by(status=status)
    page = max(request.args.get('page', 1, type=int), 1)
    per_page = min(max(request.args.get('per_page', 50, type=int), 1), 200)
    result = query.order_by(SocialPostDraft.updated_at.desc(), SocialPostDraft.id.desc()).paginate(
        page=page, per_page=per_page, error_out=False,
    )
    return jsonify({
        'success': True,
        'data': [_draft_to_dict(draft) for draft in result.items],
        'total': result.total,
        'page': result.page,
        'pages': result.pages,
    })


@social_content_bp.post('/drafts')
def create_draft():
    data, error = _load_payload(_draft_schema, request.get_json(silent=True) or {})
    if error:
        return error
    asset_id = data.get('asset_id')
    if asset_id is not None and _owned_asset(asset_id, g.current_user.id) is None:
        return _error('Select an image from your asset library.', 422)
    draft = SocialPostDraft(user_id=g.current_user.id, **data)
    db.session.add(draft)
    db.session.flush()
    create_audit_log(
        db, operation='create', entity_type='social_post_draft', entity_id=draft.id,
        changes={'title': draft.title, 'platforms': draft.platforms, 'status': draft.status},
    )
    db.session.commit()
    return jsonify({'success': True, 'data': _draft_to_dict(draft)}), 201


@social_content_bp.get('/drafts/<int:draft_id>')
def get_draft(draft_id):
    draft = SocialPostDraft.query.filter_by(id=draft_id, user_id=g.current_user.id).first()
    if draft is None:
        return _error('Post draft not found.', 404)
    return jsonify({'success': True, 'data': _draft_to_dict(draft)})


@social_content_bp.put('/drafts/<int:draft_id>')
def update_draft(draft_id):
    draft = SocialPostDraft.query.filter_by(id=draft_id, user_id=g.current_user.id).first()
    if draft is None:
        return _error('Post draft not found.', 404)
    if draft.status == 'published':
        return _error('Published posts cannot be edited here.', 409)
    data, error = _load_payload(_draft_schema, request.get_json(silent=True) or {}, partial=True)
    if error:
        return error
    if 'asset_id' in data and data['asset_id'] is not None:
        if _owned_asset(data['asset_id'], g.current_user.id) is None:
            return _error('Select an image from your asset library.', 422)
    for key, value in data.items():
        setattr(draft, key, value)
    draft.updated_at = datetime.utcnow()
    create_audit_log(
        db, operation='update', entity_type='social_post_draft', entity_id=draft.id,
        changes={key: data[key] for key in ('title', 'platforms', 'status') if key in data},
    )
    db.session.commit()
    return jsonify({'success': True, 'data': _draft_to_dict(draft)})


@social_content_bp.post('/drafts/<int:draft_id>/mark-published')
def mark_draft_published(draft_id):
    draft = SocialPostDraft.query.filter_by(id=draft_id, user_id=g.current_user.id).first()
    if draft is None:
        return _error('Post draft not found.', 404)
    if draft.status != 'ready':
        return _error('Mark the post ready before recording it as published.', 409)
    try:
        data = SocialPostPublishSchema().load(request.get_json(silent=True) or {})
    except ValidationError as error:
        return jsonify({'success': False, 'error': 'Validation failed', 'details': error.messages}), 422
    draft.status = 'published'
    draft.published_at = datetime.utcnow()
    draft.published_url = data.get('published_url')
    draft.updated_at = datetime.utcnow()
    create_audit_log(
        db, operation='update', entity_type='social_post_draft', entity_id=draft.id,
        changes={'status': 'published', 'published_url': draft.published_url},
    )
    db.session.commit()
    return jsonify({'success': True, 'data': _draft_to_dict(draft)})


@social_content_bp.delete('/drafts/<int:draft_id>')
def delete_draft(draft_id):
    draft = SocialPostDraft.query.filter_by(id=draft_id, user_id=g.current_user.id).first()
    if draft is None:
        return _error('Post draft not found.', 404)
    if draft.status == 'published':
        return _error('Published records cannot be deleted here.', 409)
    create_audit_log(
        db, operation='delete', entity_type='social_post_draft', entity_id=draft.id,
        changes={'title': draft.title},
    )
    db.session.delete(draft)
    db.session.commit()
    return jsonify({'success': True})