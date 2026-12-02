# InsureManager — Insurance Client Management

Full-stack insurance brokerage operations workspace for managing accounts, household/business members, policy quoting and lifecycles (Auto, Home, Commercial), renewals, activities, commissions, client documents, and templates.

## Architecture & Tech Stack

- **Backend**: Python 3.11+ with **FastAPI** (`app/asgi.py`, `app/routers/`, `app/schemas/` using Pydantic v2) as the ASGI front door mounting legacy **Flask** blueprints (`app/api/`) during incremental modernization (see [docs/modules/backend_modernization_plan.md](docs/modules/backend_modernization_plan.md)).
- **Database**: **PostgreSQL 18** + SQLAlchemy + Alembic / Flask-Migrate. Domain models live in `app/models/` (re-exported via root `models.py` for backwards compatibility).
- **Frontend**: **Vue 3** + **PrimeVue 4** + **Tailwind CSS v4** + **TypeScript** + **Pinia** in `frontend-primevue/`, built with **Vite+** (`vp`) and `pnpm`.
- **Desktop & Mobile Clients**: Unified **Tauri v2** shell in `tauri-app/` targeting internal **Windows** (WebView2 + Outlook Classic COM + auto-updater) and **Android** (`.apk` sideload) clients, both loading `https://insure.kmartel.com` directly.
- **Deployment**: Docker Compose (`docker-compose.yml`) running `backend` (Gunicorn + Uvicorn ASGI workers), `frontend` (Nginx), and `db` (`postgres:18-alpine`).

## Repository Layout

```text
app/
  asgi.py            FastAPI ASGI entrypoint mounting Flask fallback
  models/            SQLAlchemy domain model package (re-exported by models.py)
  routers/           Typed FastAPI routers
  schemas/           Pydantic v2 request/response schemas
  services/          Domain & integration services
  api/               Legacy Flask blueprints (incrementally retiring)
  validation/        Shared Pydantic / domain validation boundary
frontend-primevue/   Active Vue 3 + PrimeVue 4 + TypeScript frontend
tauri-app/           Unified Tauri v2 Windows + Android client shell
migrations/          Alembic migrations and verified schema baselines
scripts/             Deployment & operational utilities (e.g. run_migrations.py)
tests/               Pytest suite and test fixtures (tests/fixtures/)
docs/
  modules/           Current per-module architecture & API documentation
  archive/           Historical design_docs/ and design_review/ records
  clientdocuments/   Runtime client upload storage (gitignored; Docker volume)
instance/            Runtime templates, logs, and generated files (gitignored; Docker volume)
```

## Local Development

### Backend

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt

cp .env.example .env
# Edit .env with DATABASE_URL, SECRET_KEY, and integration credentials

python run.py   # Starts Uvicorn serving app.asgi:app on http://localhost:5000
```

#### Database Migrations

```bash
export FLASK_APP=app:create_app
python -m flask db migrate -m "describe change"
python -m flask db upgrade
```

#### Backend Linting & Type Checking

```bash
ruff check app tests scripts
pyright
```

### Frontend (`frontend-primevue/`)

```bash
cd frontend-primevue
pnpm install
pnpm dev              # Start Vite+ dev server
pnpm run type-check   # vue-tsc type check
pnpm run lint:check   # Oxlint check
pnpm run format:check # Oxfmt check
pnpm test             # Run Vitest unit tests
```

#### Regenerating OpenAPI → TypeScript Types

```bash
cd frontend-primevue
pnpm run api:types        # Export OpenAPI schema and regenerate src/api/generated/schema.d.ts
pnpm run api:types:check  # Verify generated types are up to date
```

## Testing

Backend tests require an isolated disposable PostgreSQL 18 container (`compose.test-db.yml`) — they intentionally refuse to run against a development database. See [docs/testing-postgres.md](docs/testing-postgres.md) and [tests/README.md](tests/README.md) for full details.

```bash
# 1. Start the disposable Postgres 18 test container
docker compose --env-file .env.test-db -f compose.test-db.yml up -d --wait

# 2. Export TEST_DATABASE_URL in your test shell
set -a && source .env.test-db && set +a
export TEST_DATABASE_URL="postgresql+psycopg://insurance_test:${TEST_DB_PASSWORD}@127.0.0.1:6432/insurance_test"

# 3. Run pytest and migration drift verification
.venv/bin/python -m pytest -q
.venv/bin/python -m tests.check_migrations
```

## Deployment

See [DOCKER_DEPLOYMENT.md](DOCKER_DEPLOYMENT.md) for environment variables, Unraid `PUID`/`PGID` permissions, and Docker Compose deployment instructions.

## Documentation

- [PRODUCT.md](PRODUCT.md) — Product purpose and design principles
- [DESIGN.md](DESIGN.md) — UI design system tokens and standards
- [DOCKER_DEPLOYMENT.md](DOCKER_DEPLOYMENT.md) — Docker / Unraid deployment guide
- [docs/modules/](docs/modules/) — Active module guides (accounts, members, policies, commissions, templates, coverage builder, backend modernization plan)
- [docs/testing-postgres.md](docs/testing-postgres.md) — Disposable PostgreSQL test setup
- [tests/README.md](tests/README.md) — Test suite structure and acceptance workflows
- [docs/archive/](docs/archive/) — Historical audits and design reviews
