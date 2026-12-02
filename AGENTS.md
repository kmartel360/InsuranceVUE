# Agent Verification & CI Sync Rules

Keep the `main` CI quality gate (`.github/workflows/ci.yml`) green before finishing any change.

## 1. FastAPI Routers & Pydantic Schemas (`app/routers/**`, `app/schemas/**`)

- Whenever you add, rename, or change any route, parameter, request/response model, or field nullability/optionality, **regenerate the committed OpenAPI spec and TypeScript types**:
  ```bash
  pnpm --dir frontend-primevue run api:types
  pnpm --dir frontend-primevue run api:types:check
  ```
- `tests/test_asgi_strangler.py::test_committed_openapi_spec_matches_live_fastapi_routers` runs on every push to `main` and fails CI if `frontend-primevue/openapi.json` is stale.

## 2. SQLAlchemy Models & Migrations (`app/models/**`, `migrations/versions/**`)

- Verify migration graph integrity and zero ORM/schema drift against the disposable local PostgreSQL test DB (`127.0.0.1:6432`, credentials in `.env.test-db`):
  ```bash
  .venv/bin/python -m tests.check_migrations
  ```
- Confirm output ends with `ORM/schema drift operations: 0`.

## 3. Backend Checks Before Wrapping Up

- Lint critical syntax/undefined names:
  ```bash
  .venv/bin/ruff check --select E9,F63,F7,F82 app/ tests/ scripts/run_migrations.py
  ```
- Run the relevant pytest suites plus the fast `main` CI gate when touching shared backend layers:
  ```bash
  .venv/bin/pytest \
    tests/test_asgi_strangler.py \
    tests/test_auth.py \
    tests/test_security_hardening_p0_p1.py \
    tests/test_security_hardening_m_l.py \
    tests/test_observability.py \
    tests/test_observability_hardening.py \
    tests/test_ops_hardening.py \
    -q
  ```
- **Event-loop safety:** Never run synchronous SQLAlchemy queries directly inside `async def` FastAPI dependencies, middleware, or route wrappers — offload them with `starlette.concurrency.run_in_threadpool` (or use sync `def`) so waiting on `QueuePool` cannot deadlock in-flight `get_db()` teardowns.

## 4. Frontend Checks (`frontend-primevue/**`)

- Run TypeScript check (`pnpm --dir frontend-primevue run type-check`) and affected Vitest files (`pnpm --dir frontend-primevue exec vp test run <files>`).
- Run `pnpm --dir frontend-primevue run build` after schema regeneration, routing changes, or cross-module refactors.

## 5. Tauri Desktop & Android Releases (`tauri-app/**`, `.github/workflows/app-release.yml`)

- `.github/workflows/app-release.yml` only builds and publishes a new Windows/Android GitHub Release (and triggers the in-app updater) when the version in `tauri-app/src-tauri/tauri.conf.json` has no matching `v<version>` git tag.
- Whenever a change requires shipping an updated Windows or Android build, bump the version consistently across:
  - `tauri-app/src-tauri/tauri.conf.json` (`"version"`)
  - `tauri-app/src-tauri/Cargo.toml` (`version`)
  - `tauri-app/src-tauri/Cargo.lock` (the `insuremanager` package entry)
