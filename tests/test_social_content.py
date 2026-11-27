from io import BytesIO

import pytest
from PIL import Image

from app.services.auth.auth_service import generate_access_token as generate_token
import models


@pytest.fixture
def client(compat_asgi_client):
    return compat_asgi_client


def image_file(image_format='PNG'):
    stream = BytesIO()
    Image.new('RGB', (32, 24), color=(0, 157, 220)).save(stream, format=image_format)
    stream.seek(0)
    return stream


def test_social_content_requires_authentication(client):
    assert client.get('/api/social-content/assets').status_code == 401
    assert client.get('/api/social-content/drafts').status_code == 401
    assert client.post('/api/social-content/assets').status_code == 401


def test_asset_upload_and_content_are_private_to_owner(
    client, auth_headers, db, test_user, make_user, app, monkeypatch, tmp_path,
):
    monkeypatch.setattr(app, 'instance_path', str(tmp_path))
    response = client.post(
        '/api/social-content/assets', headers=auth_headers,
        data={'file': (image_file(), 'roofing-post.png')}, content_type='multipart/form-data',
    )
    assert response.status_code == 201, response.get_json()
    asset = response.get_json()['data']
    assert (asset['original_filename'], asset['mime_type'], asset['width'], asset['height']) == (
        'roofing-post.png', 'image/png', 32, 24,
    )
    content = client.get(asset['content_url'], headers=auth_headers)
    assert content.status_code == 200
    assert content.mimetype == 'image/png'

    other_user = make_user(email='social-other@example.test')
    other_headers = {'Authorization': f'Bearer {generate_token(other_user)}'}
    assert client.get('/api/social-content/assets', headers=other_headers).get_json()['total'] == 0
    assert client.get(asset['content_url'], headers=other_headers).status_code == 404


def test_asset_upload_stores_optional_alt_text(client, auth_headers):
    response = client.post(
        '/api/social-content/assets', headers=auth_headers,
        data={
            'file': (image_file(), 'described.png'),
            'alt_text': 'A roofer installing shingles on a house',
        },
        content_type='multipart/form-data',
    )
    assert response.status_code == 201
    assert response.get_json()['data']['alt_text'] == 'A roofer installing shingles on a house'


def test_asset_upload_rejects_non_image_payload(client, auth_headers):
    response = client.post(
        '/api/social-content/assets', headers=auth_headers,
        data={'file': (BytesIO(b'not an image'), 'fake.png')}, content_type='multipart/form-data',
    )
    assert response.status_code == 415


def test_draft_lifecycle_and_owner_isolation(
    client, auth_headers, db, test_user, make_user, app, monkeypatch, tmp_path,
):
    monkeypatch.setattr(app, 'instance_path', str(tmp_path))
    upload = client.post(
        '/api/social-content/assets', headers=auth_headers,
        data={'file': (image_file(), 'attempt-five.png')}, content_type='multipart/form-data',
    )
    asset_id = upload.get_json()['data']['id']
    response = client.post('/api/social-content/drafts', headers=auth_headers, json={
        'title': 'Roofing coverage questions',
        'caption': 'Review what has changed in your roofing operations.',
        'platforms': ['facebook', 'instagram'],
        'asset_id': asset_id,
    })
    assert response.status_code == 201, response.get_json()
    draft = response.get_json()['data']
    assert draft['status'] == 'draft'
    assert draft['asset']['id'] == asset_id

    other_user = make_user(email='draft-other@example.test')
    other_headers = {'Authorization': f'Bearer {generate_token(other_user)}'}
    assert client.get('/api/social-content/drafts', headers=other_headers).get_json()['total'] == 0
    assert client.get(f"/api/social-content/drafts/{draft['id']}", headers=other_headers).status_code == 404

    updated = client.put(
        f"/api/social-content/drafts/{draft['id']}", headers=auth_headers,
        json={'status': 'ready', 'caption': 'Updated caption'},
    )
    assert updated.status_code == 200
    published = client.post(
        f"/api/social-content/drafts/{draft['id']}/mark-published",
        headers=auth_headers, json={'published_url': 'https://facebook.com/example-post'},
    )
    assert published.status_code == 200
    assert published.get_json()['data']['status'] == 'published'
    assert client.put(
        f"/api/social-content/drafts/{draft['id']}", headers=auth_headers,
        json={'title': 'No edit'},
    ).status_code == 409
    assert client.delete(f"/api/social-content/drafts/{draft['id']}", headers=auth_headers).status_code == 409


def test_draft_cannot_reference_another_users_asset(client, auth_headers, make_user, app, monkeypatch, tmp_path):
    monkeypatch.setattr(app, 'instance_path', str(tmp_path))
    upload = client.post(
        '/api/social-content/assets', headers=auth_headers,
        data={'file': (image_file(), 'private.png')}, content_type='multipart/form-data',
    ).get_json()['data']
    other_user = make_user(email='asset-other@example.test')
    other_headers = {'Authorization': f'Bearer {generate_token(other_user)}'}
    response = client.post('/api/social-content/drafts', headers=other_headers, json={
        'title': 'Cannot attach another user asset', 'platforms': ['facebook'], 'asset_id': upload['id'],
    })
    assert response.status_code == 422


def test_duplicate_or_unknown_platforms_are_rejected(client, auth_headers):
    duplicate = client.post('/api/social-content/drafts', headers=auth_headers, json={
        'title': 'Duplicate platforms', 'platforms': ['facebook', 'facebook'],
    })
    unknown = client.post('/api/social-content/drafts', headers=auth_headers, json={
        'title': 'Unsupported platform', 'platforms': ['tiktok'],
    })
    assert duplicate.status_code == 422
    assert unknown.status_code == 422


def test_deleting_asset_unlinks_draft_and_removes_file(client, auth_headers, app, monkeypatch, tmp_path):
    monkeypatch.setattr(app, 'instance_path', str(tmp_path))
    uploaded = client.post(
        '/api/social-content/assets', headers=auth_headers,
        data={'file': (image_file(), 'delete-me.png')}, content_type='multipart/form-data',
    ).get_json()['data']
    draft = client.post('/api/social-content/drafts', headers=auth_headers, json={
        'title': 'Image may be removed', 'platforms': ['instagram'], 'asset_id': uploaded['id'],
    }).get_json()['data']
    response = client.delete(f"/api/social-content/assets/{uploaded['id']}", headers=auth_headers)
    assert response.status_code == 200
    assert client.get(uploaded['content_url'], headers=auth_headers).status_code == 404
    assert client.get(f"/api/social-content/drafts/{draft['id']}", headers=auth_headers).get_json()['data']['asset'] is None
    assert list((tmp_path / 'social-content').rglob('*.png')) == []


def test_attempt_five_starter_pack_import_is_idempotent(client, auth_headers, db, test_user, app, monkeypatch, tmp_path):
    monkeypatch.setattr(app, 'instance_path', str(tmp_path))
    first = client.post('/api/social-content/assets/import-starter-pack', headers=auth_headers)
    assert first.status_code == 200, first.get_json()
    assert first.get_json()['data'] == {'imported': 12, 'skipped': 0}

    second = client.post('/api/social-content/assets/import-starter-pack', headers=auth_headers)
    assert second.status_code == 200
    assert second.get_json()['data'] == {'imported': 0, 'skipped': 12}
    assert client.get('/api/social-content/assets', headers=auth_headers).get_json()['total'] == 12
    assert all(asset.user_id == test_user.id for asset in db.session.query(models.SocialContentAsset).all())


def test_branding_is_private_and_validates_logo_and_colors(client, auth_headers, make_user):
    response = client.put('/api/social-content/branding', headers=auth_headers, json={
        'business_name': 'All-Risks', 'broker_name': 'Kevin Martel',
        'tagline': 'Protect what matters most.', 'primary_color': '#123456',
    })
    assert response.status_code == 200
    assert client.get('/api/social-content/branding', headers=auth_headers).get_json()['data']['business_name'] == 'All-Risks'
    other_user = make_user(email='brand-other@example.test')
    other_headers = {'Authorization': f'Bearer {generate_token(other_user)}'}
    assert client.get('/api/social-content/branding', headers=other_headers).get_json()['data']['business_name'] == ''
    assert client.put('/api/social-content/branding', headers=auth_headers, json={'primary_color': 'red'}).status_code == 422
    assert client.put('/api/social-content/branding', headers=other_headers, json={'logo_asset_id': 999999}).status_code == 422


def test_branding_logo_must_belong_to_current_user(client, auth_headers, make_user, app, monkeypatch, tmp_path):
    monkeypatch.setattr(app, 'instance_path', str(tmp_path))
    asset = client.post('/api/social-content/assets', headers=auth_headers, data={
        'file': (image_file(), 'logo.png'),
    }).get_json()['data']
    other_user = make_user(email='logo-other@example.test')
    other_headers = {'Authorization': f'Bearer {generate_token(other_user)}'}
    assert client.put('/api/social-content/branding', headers=other_headers, json={'logo_asset_id': asset['id']}).status_code == 422
    assert client.put('/api/social-content/branding', headers=auth_headers, json={'logo_asset_id': asset['id']}).status_code == 200
    assert client.delete(f"/api/social-content/assets/{asset['id']}", headers=auth_headers).status_code == 200
    assert client.get('/api/social-content/branding', headers=auth_headers).get_json()['data']['logo_asset_id'] is None


def test_image_generation_returns_branded_preview_without_saving(
    client, asgi_client, auth_headers, test_user, app, monkeypatch, db,
):
    from tests.test_copilot_integration import connect_test_account
    from app.services.copilot import image_generation_service
    connect_test_account(app, asgi_client, test_user, monkeypatch)
    client.put('/api/social-content/branding', headers=auth_headers, json={
        'business_name': 'All-Risks', 'broker_name': 'Kevin Martel',
        'tagline': 'Protect what matters most.',
    })
    monkeypatch.setattr(image_generation_service, 'generate_image', lambda *args: image_file().getvalue())
    response = client.post('/api/social-content/generate-image', headers=auth_headers, json={
        'prompt': 'Ontario home on a clear winter morning', 'format': 'portrait',
    })
    assert response.status_code == 200, response.get_json()
    import base64
    content = base64.b64decode(response.get_json()['data']['image_base64'])
    with Image.open(BytesIO(content)) as image:
        assert image.size == (1080, 1350)
        assert image.getpixel((0, 1349)) == (21, 38, 56)
    assert db.session.query(models.SocialContentAsset).count() == 0


def test_image_generation_validates_request_and_rejects_bad_provider_bytes(
    client, asgi_client, auth_headers, test_user, app, monkeypatch,
):
    from tests.test_copilot_integration import connect_test_account
    from app.services.copilot import image_generation_service
    assert client.post('/api/social-content/generate-image', json={}).status_code == 401
    assert client.post('/api/social-content/generate-image', headers=auth_headers, json={}).status_code == 422
    connect_test_account(app, asgi_client, test_user, monkeypatch)
    monkeypatch.setattr(image_generation_service, 'generate_image', lambda *args: b'not an image')
    response = client.post('/api/social-content/generate-image', headers=auth_headers, json={
        'prompt': 'Ontario home on a clear winter morning', 'format': 'square',
    })
    assert response.status_code == 502


def test_image_generation_sdk_is_restricted_and_extracts_local_image(app, monkeypatch):
    from pathlib import Path
    from types import SimpleNamespace
    from app.services.copilot import image_generation_service
    captured = {}

    class FakeSession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def send_and_wait(self, prompt, **kwargs):
            destination = Path(captured['client']['base_directory']) / 'session-state' / 'test' / 'images'
            destination.mkdir(parents=True)
            (destination / 'art.png').write_bytes(image_file().getvalue())

    class FakeClient:
        def __init__(self, **kwargs):
            captured['client'] = kwargs

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def create_session(self, **kwargs):
            captured['session'] = kwargs
            return FakeSession()

    monkeypatch.setattr(image_generation_service, 'CopilotClient', FakeClient)
    with app.app_context():
        result = image_generation_service.generate_image(42, 'Ontario home in winter', 'square')
    assert result == image_file().getvalue()
    assert captured['client']['mode'] == 'empty'
    assert captured['session']['available_tools'] == ['image_generation']
    assert captured['session']['image_generation']['enabled'] is True
    assert not Path(captured['client']['base_directory']).exists()
    assert image_generation_service.image_permission(SimpleNamespace(tool_name='bash'), {}).kind == 'reject'
    assert image_generation_service.image_permission(SimpleNamespace(tool_name='image_generation'), {}).kind == 'approve-once'
