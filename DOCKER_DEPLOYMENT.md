# Docker Deployment Guide

The production stack in `docker-compose.yml` runs three services:

- **`backend`**: Gunicorn with Uvicorn ASGI workers serving `app.asgi:app` (FastAPI front door + mounted Flask fallback), LibreOffice/Tesseract/pdftk for document generation and OCR, and automatic Alembic migrations on startup (`scripts/run_migrations.py`).
- **`frontend`**: Nginx serving the built Vue 3 + PrimeVue 4 app (`frontend-primevue/`).
- **`db`**: PostgreSQL 18 (`postgres:18-alpine`) on the `postgres_data_pg18` volume.

## Environment Variables

### Required Variables

- `SECRET_KEY` — Application secret key (`python -c "import secrets; print(secrets.token_hex(32))"`)
- `SECURITY_PASSWORD_SALT` — Password salt (generate a second random key)
- `DB_PASSWORD` — PostgreSQL password for `insurance_user`
- `DOCKERHUB_USERNAME` — Docker Hub username used to pull `insurance_backend` / `insurance_frontend`

### Optional & Integration Variables

- `SKIP_MIGRATIONS` — Set to `true` to skip database migrations on container startup (default: `false`)
- `CORS_ORIGINS` — Comma-separated list of allowed CORS origins
- `FRONTEND_URL` — Public frontend base URL (default: `https://insurance.kmartel.com`)
- `GMAIL_USER` / `GMAIL_APP_PASSWORD` — Gmail SMTP credentials for password reset emails
- `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` / `GOOGLE_REDIRECT_URI` — Google Calendar & Contacts OAuth
- `GITHUB_COPILOT_CLIENT_ID` / `GITHUB_COPILOT_CLIENT_SECRET` / `GITHUB_COPILOT_REDIRECT_URI` / `COPILOT_TOKEN_ENCRYPTION_KEY` — GitHub Copilot OAuth integration (Fernet key)
- `GOOGLE_MAPS_KEY` / `VITE_GOOGLE_MAPS_KEY` — Google Places address autocomplete

### File Permissions (Unraid / Linux)

For host-accessible permissions on mounted volumes (especially on Unraid):

- `PUID` — User ID for file ownership (default: `99` on Unraid)
- `PGID` — Group ID for file ownership (default: `100` on Unraid)
- `UMASK` — File creation mask (default: `000`)

`docker-entrypoint.sh` sets ownership (`PUID:PGID`) and permissions on `/app/instance`, `/app/docs`, `/app/flask_session`, and LibreOffice's home directory before launching the server. It also automatically upgrades legacy container overrides still passing WSGI `run:app` to ASGI `app.asgi:app` with `uvicorn.workers.UvicornWorker`.

## Quick Start with Docker Compose

1. Copy `.env.production` (or `.env.example`) to `.env` and fill in your values:

   ```bash
   cp .env.production .env
   ```

2. Generate secure keys:

   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

3. Set `SECRET_KEY`, `SECURITY_PASSWORD_SALT`, `DB_PASSWORD`, `DOCKERHUB_USERNAME`, and any integration keys in `.env`.

4. Start the services:

   ```bash
   docker compose up -d
   ```

5. Check logs:

   ```bash
   docker compose logs -f backend
   ```

## Building Custom Images

On Windows/PowerShell, `build-and-push.ps1` builds and pushes both images. To build manually:

1. Build backend:

   ```bash
   docker build -t your-username/insurance_backend:latest .
   ```

2. Build frontend (`frontend-primevue/`):

   ```bash
   docker build -t your-username/insurance_frontend:latest \
     --build-arg VITE_API_BASE_URL=https://api.yourdomain.com \
     --build-arg VITE_GOOGLE_MAPS_KEY="$VITE_GOOGLE_MAPS_KEY" \
     ./frontend-primevue
   ```

3. Push to Docker Hub (optional):

   ```bash
   docker push your-username/insurance_backend:latest
   docker push your-username/insurance_frontend:latest
   ```

## Volume Mounts

`docker-compose.yml` mounts:

- `./instance` → `/app/instance` — Document templates, generated documents, sign-offs, social assets, logs
- `./docs` → `/app/docs` — Client documents (`docs/clientdocuments/`) and certificates
- `./instance/fonts` → `/usr/share/fonts/custom` — Custom `.ttf`/`.otf` fonts indexed via `fc-cache` for LibreOffice PDF rendering
- `postgres_data_pg18` — Active PostgreSQL 18 data volume
- `postgres_data` — Previous PostgreSQL 15 volume kept as a rollback point (safe to remove manually once no longer needed)

## Postgres Major-Version Upgrades (15 → 18)

Postgres major versions use incompatible on-disk formats; upgrading requires dump → restore. `docker-compose.yml` is already configured for `postgres:18-alpine` (`postgres_data_pg18`). On a server still running the old PG15 volume:

```bash
./scripts/postgres18_upgrade.sh
```

The script dumps the running database to `backups/postgres_upgrade/`, stops the stack, starts `postgres:18-alpine` on `postgres_data_pg18`, restores the dump, and restarts the stack while leaving the old `postgres_data` volume untouched for rollback. See `docs/archive/design_docs/security/SECURITY_HARDENING_PLAN.md` item #8 for historical validation notes.

## Unraid Specific Notes

1. Keep the defaults `PUID=99`, `PGID=100`, `UMASK=000`.
2. Map host shares:
   - `/mnt/user/appdata/insurance/instance` → `/app/instance`
   - `/mnt/user/appdata/insurance/docs` → `/app/docs`
   - `/mnt/user/appdata/insurance/instance/fonts` → `/usr/share/fonts/custom`

## Troubleshooting

### Permission Errors

1. Verify `PUID`, `PGID`, and `UMASK` match your host user/group.
2. Inspect container ownership:

   ```bash
   docker exec insurance_backend ls -la /app/instance
   ```

### Database Connection Issues

1. Check database health:

   ```bash
   docker compose ps
   ```

2. Verify `DB_PASSWORD` (and `DATABASE_URL` if running standalone) matches the PostgreSQL container.
3. Check database logs:

   ```bash
   docker compose logs db
   ```
