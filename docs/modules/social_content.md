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