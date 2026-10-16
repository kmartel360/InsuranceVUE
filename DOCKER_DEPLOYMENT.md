# Docker Deployment Guide

## Environment Variables

The application supports the following environment variables for Docker/Unraid compatibility:

### Required Variables

- `SECRET_KEY` - Flask secret key (generate with `python -c "import secrets; print(secrets.token_hex(32))"`)
- `SECURITY_PASSWORD_SALT` - Password salt for Flask-Security
- `DB_PASSWORD` - PostgreSQL database password
- `DOCKERHUB_USERNAME` - Your Docker Hub username (for pulling images)

### Optional Variables

- `SKIP_MIGRATIONS` - Set to `true` to skip database migrations on startup (default: `false`)
- `CORS_ORIGINS` - Comma-separated list of allowed CORS origins

### File Permissions (Unraid/Linux)

For proper file permissions in Docker containers, especially on Unraid:

- `PUID` - User ID for file ownership (default: `99` for Unraid)
- `PGID` - Group ID for file ownership (default: `100` for Unraid)
- `UMASK` - File creation mask (default: `000` for full permissions)

**Unraid Defaults:**

```env
PUID=99
PGID=100
UMASK=000
```

**How it works:**

- The container runs as root for compatibility
- All files and directories are created with 777/666 permissions (based on umask)
- Ownership is set to PUID:PGID (99:100 on Unraid = nobody:users)
- This ensures files are accessible to other Unraid applications and network shares

**Note:** The application runs as root inside the container, but all created files are owned by UID:GID specified in the environment variables, making them accessible from the host system (Unraid) as the nobody:users user.

## Quick Start with Docker Compose

1. Copy `.env.production` to `.env` and fill in your values:

   ```bash
   cp .env.production .env
   ```

2. Generate secure keys:

   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

3. Update `.env` with:
   - `SECRET_KEY` (from step 2)
   - `SECURITY_PASSWORD_SALT` (generate again with step 2)
   - `DB_PASSWORD` (choose a secure password)
   - `DOCKERHUB_USERNAME` (your Docker Hub username)

4. Start the services:

   ```bash
   docker-compose up -d
   ```

5. Check logs:
   ```bash
   docker-compose logs -f backend
   ```

## Building Custom Images

If you need to build your own images instead of using pre-built ones:

1. Build backend:

   ```bash
   docker build -t your-username/insurance_backend:latest .
   ```

2. Build frontend:

   ```bash
   cd frontend-new
   docker build -t your-username/insurance_frontend:latest .
   ```

3. Push to Docker Hub (optional):
   ```bash
   docker push your-username/insurance_backend:latest
   docker push your-username/insurance_frontend:latest
   ```

## Volume Mounts

The application creates and uses the following volumes:

- `./instance` - Application data (templates, generated documents, database backups)
- `./docs` - Client documents and certificates
- `postgres_data_pg18` - PostgreSQL database data (Postgres 18, current)
- `postgres_data` - previous Postgres 15 volume, kept as a rollback point until PG18 is confirmed stable (safe to remove manually afterwards)

All files in these directories will be created with permissions based on PUID/PGID/UMASK settings.

## Postgres Major-Version Upgrades (e.g. 15 -> 18)

Postgres major versions use incompatible on-disk data formats, so bumping the `db` service's image
tag alone will **not** work — a `postgres:18-alpine` container cannot start against a volume that was
initialized by `postgres:15-alpine`. The supported path is dump (old version) → restore (new version).

`docker-compose.yml` is already configured for Postgres 18 (`postgres:18-alpine` image,
`postgres_data_pg18` volume). To perform the cutover on a server still running the old PG15 volume:

```bash
./scripts/postgres18_upgrade.sh
```

This script:
1. Dumps the running database (plain SQL, non-destructive) to `backups/postgres_upgrade/`.
2. Stops the stack.
3. Starts a new `postgres:18-alpine` container against the new, empty `postgres_data_pg18` volume.
4. Restores the dump into it.
5. Brings the full stack back up.

The old `postgres_data` volume (PG15) is never deleted automatically — it's the rollback point.
To roll back if anything goes wrong:

```bash
git checkout docker-compose.yml   # restores the postgres:15-alpine image/volume config
docker compose up -d              # old volume still has all the original data
```

This procedure was validated in the dev sandbox before being written here: a full PG16 dump
(dev's current native Postgres) restored cleanly into a disposable `postgres:18-alpine` container
with zero errors — 76/76 tables and an identical `alembic_version` before and after. See
`design_docs/security/SECURITY_HARDENING_PLAN.md` item #8 for details.

## Unraid Specific Notes

When deploying on Unraid:

1. Use the default PUID=99 and PGID=100
2. Set UMASK=000 for proper file sharing
3. Map volumes to your Unraid shares:
   - `/mnt/user/appdata/insurance/instance` → `/app/instance`
   - `/mnt/user/appdata/insurance/docs` → `/app/docs`

## Troubleshooting

### Permission Errors

If you encounter permission errors:

1. Check that PUID and PGID match your system user
2. Verify UMASK is set to 000
3. Check directory ownership:
   ```bash
   docker exec insurance_backend ls -la /app/instance
   ```

### Database Connection Issues

If the backend can't connect to the database:

1. Check that the database is healthy:

   ```bash
   docker-compose ps
   ```

2. Verify DATABASE_URL in `.env` matches your database configuration

3. Check database logs:
   ```bash
   docker-compose logs db
   ```
