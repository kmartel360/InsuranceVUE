# Social Content

The Social Content workspace is in `frontend-primevue/src/pages/social-content/SocialContentPage.vue`.
It stores user-owned image assets and Facebook/Instagram post drafts. Uploads are
validated and stored under `instance/social-content/<user_id>/`; asset and draft
queries are scoped to the authenticated user. See `app/routers/social_content.py`.

## Per-user Buffer integration (Facebook & Instagram)

Users connect their personal Buffer API key under **Account Settings → Integrations**
(generated at `https://publish.buffer.com/settings/api`). Keys are Fernet-encrypted at
rest using `INTEGRATION_ENCRYPTION_KEY` (falling back to `COPILOT_TOKEN_ENCRYPTION_KEY`)
and are never returned by API responses.

- **GraphQL API**: Calls `https://api.buffer.com` with `Authorization: Bearer <api_key>`.
- **Supported platforms**: Currently filtered to `facebook` and `instagram` channels.
- **Safety guardrail**: Immediate publishing (`shareNow`) is disabled by default
  (`BUFFER_ALLOW_PUBLISH_NOW=false`). Drafts can only be sent as **Buffer Drafts**
  (`saveToDraft: true`), **Add to Queue** (`addToQueue`), or **Custom Scheduled**
  (`customScheduled` + ISO-8601 UTC `dueAt`).
- **Public image delivery**: Buffer's GraphQL API fetches images from an HTTPS URL rather
  than accepting direct binary uploads. When a draft with an attached image is sent to
  Buffer, the asset is assigned a one-time random `public_share_token` and served at
  `GET /api/social-content/public-media/{token}` using `PUBLIC_API_URL` (or the incoming
  `X-Forwarded-Proto` / `X-Forwarded-Host` from your Cloudflare Tunnel).
- **Status syncing**: Buffer does not provide native publish webhooks; use **Sync Buffer
  status** (`POST /api/social-content/drafts/{draft_id}/sync-buffer-status`) to pull
  updated statuses and live post links from Buffer.

Routes:

- `GET /api/integrations/buffer/status`, `POST /api/integrations/buffer/connect`,
  `DELETE /api/integrations/buffer/disconnect`
- `GET /api/social-content/buffer/channels`
- `GET /api/social-content/buffer/schedule` (pulls live Buffer upcoming, draft, and sent posts with media & local draft linkage)
- `POST /api/social-content/drafts/{draft_id}/send-to-buffer`
- `POST /api/social-content/drafts/{draft_id}/sync-buffer-status`
- `GET /api/social-content/public-media/{token}` (unauthenticated, token-scoped media fetch)

## Google Gemini content & image generation

Social Content caption drafting (`POST /api/social-content/generate-copy`) and campaign
image generation (`POST /api/social-content/generate-image`) use the **Google Gemini API**.

- **Per-user or server API key**: Each user can save their personal Google AI Studio API
  key under **Account Settings → Integrations** (`/api/integrations/gemini/*`), encrypted
  at rest with Fernet. If a user has not connected a personal key, the backend optionally
  falls back to the `GEMINI_API_KEY` environment variable.
- **Models**: Configured via `GEMINI_TEXT_MODEL` (default `gemini-3.8-flash`) and
  `GEMINI_IMAGE_MODEL` (default `gemini-nano-banana-2.1`).
- **Draft copy**: Returns one structured JSON title and caption for review; nothing is
  saved or published automatically.
- **Branding & image previews**: Generated artwork (`1:1` square or `4:5` portrait) is
  validated (PNG/JPEG/WebP, up to 10 MB and 40 million pixels) and composed above a
  deterministic Pillow branding footer (business/broker names, contact details, colors,
  and approved logo from the user's Asset Library). Previews are not saved until the user
  clicks **Save to Library**.

## Encryption key configuration

Generate a Fernet key once with:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Store it in `INTEGRATION_ENCRYPTION_KEY` (or reuse `COPILOT_TOKEN_ENCRYPTION_KEY`) in the
deployment secret manager. Do not rotate or replace it without first decrypting and
re-encrypting existing user credentials.
