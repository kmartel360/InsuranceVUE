# Docker Deployment Guide

The production stack runs four services:

- **`backend`**: Gunicorn with Uvicorn ASGI workers serving `app.asgi:app` (FastAPI front door + mounted Flask fallback), LibreOffice/Tesseract/pdftk for document generation and OCR, and automatic Alembic migrations on startup (`scripts/run_migrations.py`).
- **`frontend`**: Nginx serving the built Vue 3 + PrimeVue 4 app (`frontend-primevue/`).
- **`db`**: PostgreSQL 18 (`postgres:18` on Unraid bind mounts, or `postgres:18-alpine` on fresh Compose deployments).
- **`redis`**: Redis (`redis:8` on Unraid or `redis:7-alpine` on fresh Compose deployments) for shared auth rate limiting and JWT revocation cache.

## Environment Variables

### Required Variables

- `SECRET_KEY` — Application secret key (`python -c "import secrets; print(secrets.token_hex(32))"`)
- `SECURITY_PASSWORD_SALT` — Password salt (generate a second random key)
- `DB_PASSWORD` — PostgreSQL password for `insurance_user`
- `REDIS_PASSWORD` — Redis `requirepass` password
- `DOCKERHUB_USERNAME` — Docker Hub username used to pull `insurance_backend` / `insurance_frontend_primevue`

### Optional & Integration Variables

- `SKIP_MIGRATIONS` — Set to `true` to skip database migrations on container startup (default: `false`)
- `CORS_ORIGINS` — Comma-separated list of allowed CORS origins
- `FRONTEND_URL` — Public frontend base URL (e.g. `https://insure.kmartel.com`)
- `BACKEND_UPSTREAM` — Internal backend URL proxied by the frontend nginx container for `/api/` and `/auth/google/callback` (default: `http://backend:5000`; set e.g. `http://insurance_backend:5000` or `http://192.168.0.19:5000` on standalone Unraid setups)
- `COOKIE_SAMESITE` — Auth cookie `SameSite` policy (default: `lax` for same-origin; set `none` only for cross-subdomain API setups)
- `TRUST_CLOUDFLARE_HEADER` — Set to `true` when behind Cloudflare Tunnel/Proxy so rate limiting uses `CF-Connecting-IP`
- `GMAIL_USER` / `GMAIL_APP_PASSWORD` — Gmail SMTP credentials for password reset emails
- `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` / `GOOGLE_REDIRECT_URI` — Google Sign-In, Calendar & Contacts OAuth
- `GITHUB_COPILOT_CLIENT_ID` / `GITHUB_COPILOT_CLIENT_SECRET` / `GITHUB_COPILOT_REDIRECT_URI` / `COPILOT_TOKEN_ENCRYPTION_KEY` — GitHub Copilot OAuth integration (Fernet key; also acts as fallback encryption key if `INTEGRATION_ENCRYPTION_KEY` is unset)
- `INTEGRATION_ENCRYPTION_KEY` — Dedicated Fernet key for encrypted integration tokens
- `GOOGLE_MAPS_KEY` / `VITE_GOOGLE_MAPS_KEY` — Google Places address autocomplete
- `GEMINI_API_KEY` / `GEMINI_TEXT_MODEL` / `GEMINI_IMAGE_MODEL` — Server-side Gemini integration
- `TZ` — Container timezone (e.g. `America/Toronto`)

### File Permissions (Unraid / Linux)

For host-accessible permissions on mounted volumes (especially on Unraid):

- `PUID` — User ID for file ownership (default: `99` / `nobody` on Unraid)
- `PGID` — Group ID for file ownership (default: `100` / `users` on Unraid)
- `UMASK` — File creation mask (default: `007`, group-writable for `nobody:users`, no world access to PII files)

`docker-entrypoint.sh` sets ownership (`PUID:PGID`) and permissions on `/app/instance`, `/app/docs`, and LibreOffice's home directory before dropping privileges via `gosu` and launching the server. It also automatically upgrades legacy container overrides still passing WSGI `run:app` to ASGI `app.asgi:app` with `uvicorn.workers.UvicornWorker`.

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

2. Build frontend (`frontend-primevue/` — uses same-origin relative `/api` by default):

   ```bash
   docker build -t your-username/insurance_frontend:latest \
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

- `./docs` → `/app/docs` — All business files: client documents (`clientdocuments/`), policy document templates (`document_templates/`), social content assets (`social-content/`), and underwriting manuals (`uw/`)
- `./instance` → `/app/instance` — Runtime/cache state only: logs (`logs/`), LibreOffice profile (`.libreoffice_home/`), custom fonts (`fonts/`), and rebuildable UW search index (`uw_manual_index.json`)
- `./instance/fonts` → `/usr/share/fonts/custom` — Custom `.ttf`/`.otf` fonts indexed via `fc-cache` for LibreOffice PDF rendering
- `postgres_data_pg18` — Active PostgreSQL 18 data volume
- `postgres_data` — Previous PostgreSQL 15 volume kept as a rollback point (safe to remove manually once no longer needed)

## Postgres Major-Version Upgrades (15 → 18)

Postgres major versions use incompatible on-disk formats; upgrading requires dump → restore. `docker-compose.yml` is already configured for `postgres:18-alpine` (`postgres_data_pg18`). On a server still running the old PG15 volume:

```bash
./scripts/postgres18_upgrade.sh
```

The script dumps the running database to `backups/postgres_upgrade/`, stops the stack, starts `postgres:18-alpine` on `postgres_data_pg18`, restores the dump, and restarts the stack while leaving the old `postgres_data` volume untouched for rollback. See `docs/archive/design_docs/security/SECURITY_HARDENING_PLAN.md` item #8 for historical validation notes.

## Unraid Deployment (Compose Manager Plus)

On Unraid, run the stack with **Docker Compose Manager Plus** rather than four separate XML templates so startup ordering (`depends_on: service_healthy`), internal DNS (`db:5432`, `redis:6379`), resource limits, log rotation, and `.env` secrets stay unified.

### Recommended Unraid Layout

Store the stack files on your cache pool (avoiding Docker named volumes that bloat `docker.img`):

- Stack directory: `/mnt/appcache/appdata/insurance/compose/` (`docker-compose.yml` + `chmod 600 .env`)
- In Compose Manager Plus, pin top-level `name: insurance` in `docker-compose.yml` and set **Stack Directory** (`indirect`) to `/mnt/appcache/appdata/insurance/compose` so both the GUI and CLI always manage the same project.

### Unraid Bind Mounts & Gotchas

| Service | Host Path | Container Path | Notes |
| --- | --- | --- | --- |
| `db` (`postgres:18`) | `/mnt/appcache/appdata/insurance/insurance_db18` | `/var/lib/postgresql` | **Keep Debian `postgres:18`** — never swap an existing PG data dir between Debian (`glibc`) and Alpine (`musl`) or collations/indexes break. PG 18 stores data under `/var/lib/postgresql/18/docker`. |
| `redis` (`redis:8`) | `/mnt/appcache/appdata/insurance/insurance_redis` | `/config` and `/data` | Run with `user: "${PUID:-99}:${PGID:-100}"` and `command: ["redis-server", "/config/redis.conf"]`. Keep Redis internal-only (no host port needed once `backend` uses `redis:6379`). |
| `backend` | `/mnt/appcache/appdata/insurance/insurance_backend` | `/app/instance` | Runtime state only: logs, LibreOffice profile, UW index cache, custom fonts (`PUID=99`, `PGID=100`, `UMASK=007`). |
| `backend` | `/mnt/user/data/insurancedocs` | `/app/docs` | All business documents: `clientdocuments/`, `document_templates/`, `social-content/`, and `uw/`. |
| `backend` | `/mnt/appcache/appdata/insurance/insurance_backend/fonts` | `/usr/share/fonts/custom` | Custom `.ttf`/`.otf` fonts for LibreOffice rendering. |

### Ports (Cloudflare Tunnel + External SQL)

- `frontend`: `5175:80` (avoids colliding with Unraid WebGUI on port 80; Cloudflare Tunnel targets `<unraid-ip>:5175`)
- `backend`: `5000:5000` (Cloudflare Tunnel targets `<unraid-ip>:5000`)
- `db`: `5532:5432` (for LAN SQL maintenance tools; internal app traffic uses `db:5432` over the Compose bridge network)
- `redis`: no host port exposed (internal `redis:6379` only)

### Updating the Stack on Unraid

Use **Update Stack** in Compose Manager Plus, or via SSH:

```bash
cd /mnt/appcache/appdata/insurance/compose
docker compose pull && docker compose up -d
```

## Automated Backups on Unraid

Unraid's **Appdata Backup** plugin alone is **not sufficient** for this stack:

1. Copying live PostgreSQL files without `pg_dump` (or stopping the container cleanly) risks a corrupt, unrecoverable database — and stopping containers causes downtime.
2. Client documents in `/mnt/user/data/insurancedocs` live outside `/mnt/appcache/appdata/` and are skipped by Appdata Backup.

Use [scripts/backup_production.sh](scripts/backup_production.sh) via Unraid **User Scripts** (scheduled daily, e.g. `30 2 * * *`) for zero-downtime hot `pg_dump` + `pg_restore --list` verification + file archiving + SHA-256 checksums + optional encrypted offsite sync (`rclone`):

```bash
#!/usr/bin/env bash
set -euo pipefail

export BACKUP_ROOT="/mnt/user/data/backups/insurance"
export RETENTION_DAYS="30"
export DB_CONTAINER="insurance_db18"
export PGUSER="insurance_user"
export PGDATABASE="insurance_db"
export DOCS_DIR="/mnt/user/data/insurancedocs"
export INSTANCE_DIR="/mnt/appcache/appdata/insurance/insurance_backend"
export COMPOSE_DIR="/mnt/appcache/appdata/insurance/compose"
# Optional encrypted offsite sync (configure an rclone crypt remote first):
# export RCLONE_REMOTE="b2-crypt:insurance-backups"

/mnt/appcache/appdata/insurance/compose/backup_production.sh
```

In Unraid's **Appdata Backup** plugin, exclude `insurance_db18` (or set it to skip) so it never copies live Postgres data files or races with the Compose stack.

### Restore Drill (PostgreSQL)

```bash
docker exec -i insurance_db18 pg_restore \
  -U insurance_user -d insurance_db \
  --clean --if-exists --no-owner \
  < /mnt/user/data/backups/insurance/<timestamp>/postgres.dump
```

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
