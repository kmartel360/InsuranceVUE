# Social Content

The Social Content workspace is in `frontend-primevue/src/pages/social-content/SocialContentPage.vue`.
It stores user-owned image assets and Facebook/Instagram post drafts. Uploads are
validated and stored under `instance/social-content/<user_id>/`; asset and draft
queries are scoped to the authenticated user. See `app/api/social_content.py`.

## GitHub Copilot account connection

Account Settings → Integrations can link a user's GitHub account. The Social
Content draft editor can use that account to generate one title and caption from
a campaign brief; generated text is returned to the editor and is not saved until
the user reviews and saves it. Nothing is published automatically. Each user must
have Copilot access on their GitHub account, and usage is attributed to that account.

Create a GitHub OAuth App and set its authorization callback URL to the exact
value configured in `GITHUB_COPILOT_REDIRECT_URI`. Configure these backend
environment variables:

- `GITHUB_COPILOT_CLIENT_ID`
- `GITHUB_COPILOT_CLIENT_SECRET`
- `GITHUB_COPILOT_REDIRECT_URI` (for example, `https://api.example.com/api/copilot/github/callback`)
- `COPILOT_TOKEN_ENCRYPTION_KEY` (a persistent Fernet key)

Generate a Fernet key once with:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Store the key in the deployment secret manager. Do not rotate or replace it
without first decrypting and re-encrypting existing user credentials. OAuth
tokens are encrypted before persistence and are never returned by API responses.
The callback state is signed, user-bound, and expires after ten minutes.

## Branding and image generation

The **Branding & Images** tab stores a per-user brand profile: business and broker
names, tagline, phone, email, website, primary and accent colors, visual guidelines,
and an optional approved logo selected from that user's Asset Library. Upload a
logo through the existing Asset Library first. Profiles are stored in
`social_brand_profiles` by migration `social_brand_profiles_001`.

Routes under `/api/social-content`:

- `GET /branding`: read the current user's brand profile and defaults.
- `PUT /branding`: validate and replace that user's profile; logo ownership is checked.
- `POST /generate-image`: generate an image preview, optionally composed with saved branding.

Image generation uses the installed Copilot SDK's **experimental** image-generation
option. The connected GitHub account must be authorized for an image model; a
successful text request does not establish image access. No alternative provider
is silently used. Usage may consume the connected account's allowance. Requests
are bounded and failures retain the user's brief.

Only the built-in `image_generation` tool is allowed. Each request uses a temporary
isolated runtime directory and the user's context-bound credential provider.
Only validated PNG/JPEG/WebP files up to 10 MB and 40 million pixels are accepted.
The full generated artwork is preserved above a separate branding footer; names,
contact details, colors, and logos are rendered locally with Pillow, not generated
as lettering by the model. The backend image includes the DejaVu font package.

The preview is not an Asset record. **Save to Library** explicitly uploads the
approved image through the existing private asset endpoint. Nothing is published
automatically. Live image-model access must be verified with the deployed GitHub
account; automated tests mock the external generation call.