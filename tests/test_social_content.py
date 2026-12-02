from io import BytesIO

import pytest
from PIL import Image

import models
from app.services.auth.auth_service import generate_access_token as generate_token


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
    monkeypatch.setenv('SOCIAL_CONTENT_DIR', str(tmp_path / 'social-content'))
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
    monkeypatch.setenv('SOCIAL_CONTENT_DIR', str(tmp_path / 'social-content'))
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
    monkeypatch.setenv('SOCIAL_CONTENT_DIR', str(tmp_path / 'social-content'))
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
    monkeypatch.setenv('SOCIAL_CONTENT_DIR', str(tmp_path / 'social-content'))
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
    monkeypatch.setenv('SOCIAL_CONTENT_DIR', str(tmp_path / 'social-content'))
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
    monkeypatch.setenv('SOCIAL_CONTENT_DIR', str(tmp_path / 'social-content'))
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
    client, auth_headers, test_user, app, monkeypatch, db,
):
    from cryptography.fernet import Fernet

    from app.services.gemini import social_generation_service as gemini_service
    from app.services.integrations.crypto import encrypt_secret

    monkeypatch.setitem(app.config, 'INTEGRATION_ENCRYPTION_KEY', Fernet.generate_key().decode())
    test_user.gemini_api_key = encrypt_secret('AIzaSyTestGeminiKey123456')
    db.session.commit()

    client.put('/api/social-content/branding', headers=auth_headers, json={
        'business_name': 'All-Risks', 'broker_name': 'Kevin Martel',
        'tagline': 'Protect what matters most.',
    })
    monkeypatch.setattr(gemini_service, 'generate_image', lambda *args: image_file().getvalue())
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
    client, auth_headers, test_user, app, monkeypatch, db,
):
    from cryptography.fernet import Fernet

    from app.services.gemini import social_generation_service as gemini_service
    from app.services.integrations.crypto import encrypt_secret

    assert client.post('/api/social-content/generate-image', json={}).status_code == 401
    assert client.post('/api/social-content/generate-image', headers=auth_headers, json={}).status_code == 422
    monkeypatch.setitem(app.config, 'INTEGRATION_ENCRYPTION_KEY', Fernet.generate_key().decode())
    test_user.gemini_api_key = encrypt_secret('AIzaSyTestGeminiKey123456')
    db.session.commit()

    monkeypatch.setattr(gemini_service, 'generate_image', lambda *args: b'not an image')
    response = client.post('/api/social-content/generate-image', headers=auth_headers, json={
        'prompt': 'Ontario home on a clear winter morning', 'format': 'square',
    })
    assert response.status_code == 503


def test_gemini_connect_copy_and_image_generation(
    client, auth_headers, test_user, app, monkeypatch, db,
):
    import base64
    from types import SimpleNamespace

    from cryptography.fernet import Fernet

    from app.services.gemini import social_generation_service as gemini_service

    monkeypatch.setitem(app.config, 'INTEGRATION_ENCRYPTION_KEY', Fernet.generate_key().decode())
    monkeypatch.setitem(app.config, 'GEMINI_API_KEY', '')

    def fake_get(url, headers=None, timeout=None):
        assert headers['x-goog-api-key'] == 'AIzaSyPersonalGeminiKey1234'
        return SimpleNamespace(status_code=200, json=lambda: {'name': 'models/gemini-3.8-flash'})

    def fake_post(url, headers=None, json=None, timeout=None):
        assert headers['x-goog-api-key'] == 'AIzaSyPersonalGeminiKey1234'
        if 'gemini-nano-banana-2.1' in url:
            encoded = base64.b64encode(image_file().getvalue()).decode('ascii')
            return SimpleNamespace(
                status_code=200,
                json=lambda: {
                    'candidates': [{
                        'content': {
                            'parts': [{'inlineData': {'mimeType': 'image/png', 'data': encoded}}],
                        },
                    }],
                },
            )
        return SimpleNamespace(
            status_code=200,
            json=lambda: {
                'candidates': [{
                    'content': {
                        'parts': [{
                            'text': '{"title": "Winter Home Check", "caption": "Speak with your broker before winter arrives."}',
                        }],
                    },
                }],
            },
        )

    monkeypatch.setattr(gemini_service.requests, 'get', fake_get)
    monkeypatch.setattr(gemini_service.requests, 'post', fake_post)

    connect = client.post(
        '/api/integrations/gemini/connect',
        headers=auth_headers,
        json={'api_key': 'AIzaSyPersonalGeminiKey1234'},
    )
    assert connect.status_code == 200, connect.get_json()
    assert connect.get_json()['connected'] is True
    assert connect.get_json()['source'] == 'user'
    assert 'AIzaSyPersonalGeminiKey1234' not in str(connect.get_json())

    db.session.expire_all()
    stored_user = db.session.get(models.User, test_user.id)
    assert stored_user.gemini_api_key is not None
    assert stored_user.gemini_api_key != 'AIzaSyPersonalGeminiKey1234'

    copy_resp = client.post(
        '/api/social-content/generate-copy',
        headers=auth_headers,
        json={
            'brief': 'Remind homeowners about winter water damage prevention',
            'audience': 'home',
            'platforms': ['facebook', 'instagram'],
            'tone': 'professional',
        },
    )
    assert copy_resp.status_code == 200, copy_resp.get_json()
    assert copy_resp.get_json()['data'] == {
        'title': 'Winter Home Check',
        'caption': 'Speak with your broker before winter arrives.',
    }

    img_resp = client.post(
        '/api/social-content/generate-image',
        headers=auth_headers,
        json={'prompt': 'Ontario home on a crisp winter morning', 'format': 'square', 'apply_branding': False},
    )
    assert img_resp.status_code == 200, img_resp.get_json()
    assert img_resp.get_json()['data']['width'] == 1080
    assert img_resp.get_json()['data']['height'] == 1080

    disconnect = client.delete('/api/integrations/gemini/disconnect', headers=auth_headers)
    assert disconnect.status_code == 200
    status_after = client.get('/api/integrations/gemini/status', headers=auth_headers)
    assert status_after.get_json()['connected'] is False


def test_buffer_connect_send_public_media_and_sync_workflow(
    client, auth_headers, test_user, make_user, app, monkeypatch, db, tmp_path,
):
    from types import SimpleNamespace

    from cryptography.fernet import Fernet

    from app.services.buffer import buffer_service

    monkeypatch.setenv('SOCIAL_CONTENT_DIR', str(tmp_path / 'social-content'))
    monkeypatch.setitem(app.config, 'INTEGRATION_ENCRYPTION_KEY', Fernet.generate_key().decode())
    monkeypatch.setitem(app.config, 'PUBLIC_API_URL', 'https://insurance.kmartel.com')
    monkeypatch.setitem(app.config, 'BUFFER_ALLOW_PUBLISH_NOW', False)

    captured_mutations = []

    def fake_buffer_post(url, headers=None, json=None, timeout=None):
        assert url == buffer_service.BUFFER_GRAPHQL_URL
        assert headers['Authorization'] == 'Bearer buf_test_secret_key_999'
        query = json.get('query', '')
        if 'GetOrganizations' in query:
            return SimpleNamespace(
                status_code=200,
                json=lambda: {
                    'data': {
                        'account': {
                            'organizations': [{
                                'id': 'org_1',
                                'name': 'Martel Insurance',
                            }],
                        },
                    },
                },
            )
        if 'GetChannels' in query:
            assert 'org_1' in query
            return SimpleNamespace(
                status_code=200,
                json=lambda: {
                    'data': {
                        'channels': [
                            {'id': 'ch_fb_1', 'name': 'All-Risks FB', 'service': 'facebook'},
                            {'id': 'ch_ig_1', 'name': 'All-Risks IG', 'service': 'instagram'},
                            {'id': 'ch_li_1', 'name': 'LinkedIn Ignored', 'service': 'linkedin'},
                        ],
                    },
                },
            )
        if 'CreatePost' in query:
            post_input = json['variables']['input']
            captured_mutations.append(post_input)
            ch_id = post_input['channelId']
            status_val = 'draft' if post_input.get('saveToDraft') else 'buffer'
            return SimpleNamespace(
                status_code=200,
                json=lambda: {
                    'data': {
                        'createPost': {
                            '__typename': 'PostActionSuccess',
                            'post': {
                                'id': f'buf_post_{ch_id}',
                                'status': status_val,
                                'dueAt': post_input.get('dueAt'),
                            },
                        },
                    },
                },
            )
        if 'GetScheduledPosts' in query:
            return SimpleNamespace(
                status_code=200,
                json=lambda: {
                    'data': {
                        'posts': {
                            'edges': [
                                {
                                    'node': {
                                        'id': 'buf_post_ch_fb_1',
                                        'text': 'Review your home insurance before snow season.',
                                        'status': 'scheduled',
                                        'dueAt': '2026-12-01T15:00:00.000Z',
                                        'sentAt': None,
                                        'createdAt': '2026-11-28T10:00:00.000Z',
                                        'channelId': 'ch_fb_1',
                                        'externalLink': None,
                                        'assets': [{
                                            'thumbnail': 'https://cdn.example.com/thumb.png',
                                            'source': 'https://cdn.example.com/full.png',
                                            'mimeType': 'image/png',
                                            'image': {
                                                'altText': 'Winter home',
                                                'width': 1080,
                                                'height': 1350,
                                            },
                                        }],
                                    },
                                },
                                {
                                    'node': {
                                        'id': 'buf_ext_draft_2',
                                        'text': 'Draft created directly in Buffer.',
                                        'status': 'draft',
                                        'dueAt': None,
                                        'sentAt': None,
                                        'createdAt': '2026-11-28T11:00:00.000Z',
                                        'channelId': 'ch_ig_1',
                                        'externalLink': None,
                                        'assets': [],
                                    },
                                },
                            ],
                        },
                    },
                },
            )
        if 'GetPostStatus' in query:
            return SimpleNamespace(
                status_code=200,
                json=lambda: {
                    'data': {
                        'post': {
                            'id': 'buf_post_ch_fb_1',
                            'status': 'sent',
                            'dueAt': '2026-12-01T15:00:00.000Z',
                            'sentAt': '2026-12-01T15:01:00.000Z',
                            'externalLink': 'https://facebook.com/allrisks/posts/123',
                        },
                    },
                },
            )
        raise AssertionError(f'Unexpected Buffer query: {query}')

    monkeypatch.setattr(buffer_service.requests, 'post', fake_buffer_post)

    # Connect per-user Buffer API key
    connect = client.post(
        '/api/integrations/buffer/connect',
        headers=auth_headers,
        json={'api_key': 'buf_test_secret_key_999'},
    )
    assert connect.status_code == 200, connect.get_json()
    conn_data = connect.get_json()
    assert conn_data['connected'] is True
    assert conn_data['publish_now_enabled'] is False
    assert [ch['service'] for ch in conn_data['channels']] == ['facebook', 'instagram']
    assert 'buf_test_secret_key_999' not in str(conn_data)

    # Other user does not share Buffer connection
    other_user = make_user(email='buffer-other@example.test')
    other_headers = {'Authorization': f'Bearer {generate_token(other_user)}'}
    assert client.get('/api/social-content/buffer/channels', headers=other_headers).get_json()['data']['connected'] is False

    # Create a text-only draft first; Instagram should require an image
    text_draft = client.post(
        '/api/social-content/drafts',
        headers=auth_headers,
        json={'title': 'Text only', 'caption': 'Hello Ontario!', 'platforms': ['instagram']},
    ).get_json()['data']
    ig_no_img = client.post(
        f"/api/social-content/drafts/{text_draft['id']}/send-to-buffer",
        headers=auth_headers,
        json={'channel_ids': ['ch_ig_1'], 'mode': 'draft'},
    )
    assert ig_no_img.status_code == 422

    # Immediate publish mode (share_now) is rejected both at API schema and service level
    share_now_attempt = client.post(
        f"/api/social-content/drafts/{text_draft['id']}/send-to-buffer",
        headers=auth_headers,
        json={'channel_ids': ['ch_fb_1'], 'mode': 'share_now'},
    )
    assert share_now_attempt.status_code == 422
    with pytest.raises(buffer_service.BufferIntegrationError) as exc_info:
        buffer_service.create_post(
            'buf_test_secret_key_999',
            channel_id='ch_fb_1',
            text='Hello',
            service='facebook',
            mode='share_now',
        )
    assert exc_info.value.status_code == 403

    # Upload an image and create a draft targeting Facebook & Instagram
    uploaded = client.post(
        '/api/social-content/assets',
        headers=auth_headers,
        data={'file': (image_file(), 'winter-home.png')},
        content_type='multipart/form-data',
    ).get_json()['data']
    draft = client.post(
        '/api/social-content/drafts',
        headers=auth_headers,
        json={
            'title': 'Winter coverage tips',
            'caption': 'Review your home insurance before snow season.',
            'platforms': ['facebook', 'instagram'],
            'asset_id': uploaded['id'],
            'status': 'ready',
        },
    ).get_json()['data']

    # Send to Buffer as Draft first
    sent_draft = client.post(
        f"/api/social-content/drafts/{draft['id']}/send-to-buffer",
        headers=auth_headers,
        json={'channel_ids': ['ch_fb_1', 'ch_ig_1'], 'mode': 'draft'},
    )
    assert sent_draft.status_code == 200, sent_draft.get_json()
    sent_data = sent_draft.get_json()['data']
    assert len(sent_data['deliveries']) == 2
    assert sent_data['draft']['status'] == 'ready'
    assert len(captured_mutations) == 2
    assert captured_mutations[0]['saveToDraft'] is True
    media_url = captured_mutations[0]['assets'][0]['image']['url']
    assert media_url.startswith('https://insurance.kmartel.com/api/social-content/public-media/')

    # Tokenized public media endpoint serves image without auth; unknown tokens 404
    token = media_url.rsplit('/', 1)[-1]
    public_resp = client.get(f'/api/social-content/public-media/{token}')
    assert public_resp.status_code == 200
    assert public_resp.mimetype == 'image/png'
    assert client.get('/api/social-content/public-media/invalid_token_value_1234567890').status_code == 404

    # Pull live Buffer schedule and verify linked local draft + full-size image metadata
    sched_resp = client.get('/api/social-content/buffer/schedule', headers=auth_headers)
    assert sched_resp.status_code == 200, sched_resp.get_json()
    sched_data = sched_resp.get_json()['data']
    assert sched_data['connected'] is True
    assert len(sched_data['posts']) == 2
    first_sched = sched_data['posts'][0]
    assert first_sched['id'] == 'buf_post_ch_fb_1'
    assert first_sched['local_draft_id'] == draft['id']
    assert first_sched['local_draft_title'] == 'Winter coverage tips'
    assert first_sched['assets'][0]['full_url'] == 'https://cdn.example.com/full.png'
    assert first_sched['assets'][0]['width'] == 1080

    # Filtering schedule by status=draft returns only Buffer drafts
    drafts_only = client.get('/api/social-content/buffer/schedule?status=draft', headers=auth_headers)
    assert drafts_only.status_code == 200
    assert [p['id'] for p in drafts_only.get_json()['data']['posts']] == ['buf_ext_draft_2']

    # Other user sees disconnected schedule
    assert client.get('/api/social-content/buffer/schedule', headers=other_headers).get_json()['data']['connected'] is False

    # Sync Buffer status marks draft published once all deliveries are sent
    synced = client.post(
        f"/api/social-content/drafts/{draft['id']}/sync-buffer-status",
        headers=auth_headers,
    )
    assert synced.status_code == 200, synced.get_json()
    synced_draft = synced.get_json()['data']
    assert synced_draft['status'] == 'published'
    assert synced_draft['published_url'] == 'https://facebook.com/allrisks/posts/123'

    # Disconnect Buffer
    disc = client.delete('/api/integrations/buffer/disconnect', headers=auth_headers)
    assert disc.status_code == 200
    assert client.get('/api/social-content/buffer/channels', headers=auth_headers).get_json()['data']['connected'] is False


def test_social_asset_reads_and_deletes_legacy_instance_fallback(
    client, auth_headers, db, test_user, app, monkeypatch, tmp_path,
):
    """Assets still sitting in legacy instance/social-content/ remain readable and deletable."""
    docs_social = tmp_path / 'docs' / 'social-content'
    legacy_instance = tmp_path / 'legacy_instance'
    monkeypatch.setenv('SOCIAL_CONTENT_DIR', str(docs_social))
    monkeypatch.setitem(app.config, 'INSTANCE_PATH', str(legacy_instance))

    legacy_dir = legacy_instance / 'social-content' / str(test_user.id)
    legacy_dir.mkdir(parents=True, exist_ok=True)
    legacy_file = legacy_dir / 'legacy123.png'
    legacy_file.write_bytes(image_file().getvalue())

    asset = models.SocialContentAsset()
    asset.user_id = test_user.id
    asset.original_filename = 'legacy.png'
    asset.storage_key = 'legacy123.png'
    asset.mime_type = 'image/png'
    asset.size_bytes = legacy_file.stat().st_size
    asset.width = 32
    asset.height = 24
    db.session.add(asset)
    db.session.commit()

    # Readable via legacy fallback even though docs/social-content/ does not have the file yet
    content = client.get(f'/api/social-content/assets/{asset.id}/content', headers=auth_headers)
    assert content.status_code == 200
    assert content.mimetype == 'image/png'

    # Deleting removes the legacy file too
    deleted = client.delete(f'/api/social-content/assets/{asset.id}', headers=auth_headers)
    assert deleted.status_code == 200
    assert not legacy_file.exists()
