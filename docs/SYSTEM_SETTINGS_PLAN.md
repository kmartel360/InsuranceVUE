# System Settings — Implementation Plan

## Current State

The `SystemSettings` model, `SettingsService`, and the `/api/system-settings` REST endpoints exist and work correctly. However the feature is **incomplete** — `SettingsService.get()` has zero callers in the application. Settings can be edited via the UI but changing a value does nothing at runtime because no service reads from the DB. This document captures everything needed to make the system fully operational.

---

## Phase 1 — Fix the Infrastructure (pre-requisite for everything else)

These are code-quality issues in the existing files that should be resolved before wiring in any real consumers.

### 1.1 `system_settings.py` — remove the local `require_admin` helper

`system_settings.py` defines its own `get_current_user()` and `require_admin()` functions, duplicating the app-wide auth pattern. Replace with the shared decorator/utility used by other blueprints.

**File**: `app/api/system_settings.py`  
**Action**: Delete `get_current_user()` and `require_admin()` and import the equivalent from wherever the rest of the API does auth.

---

### 1.2 `system_settings.py` — move `import json` to the top

`import json` is buried inside the route handler inside a `try:` block. It's a stdlib module.

**File**: `app/api/system_settings.py`  
**Action**: Move `import json` to the module-level imports at the top.

---

### 1.3 `system_settings.py` — log audit failures instead of swallowing them silently

Two `except Exception as audit_error: pass` clauses in `update_system_setting` and `clear_settings_cache` silently drop errors.

**File**: `app/api/system_settings.py`  
**Action**: Replace `pass` with `logger.warning("Audit log failed: %s", audit_error)`.

---

### 1.4 `system_settings.py` — remove manual `updated_at` assignment

`update_system_setting` manually sets `setting.updated_at = db.func.current_timestamp()`. The `SystemSettings` model already has `onupdate=datetime.utcnow` — the assignment is redundant and inconsistent (DB time vs. Python time).

**File**: `app/api/system_settings.py`  
**Action**: Delete the manual `setting.updated_at = ...` line.

---

### 1.5 `settings_service.py` — document the multi-worker cache limitation

`SettingsService._cache` is a process-level dict. In a multi-worker gunicorn deployment, `clear_cache()` from one request only clears one worker's cache — other workers keep stale values.

**Short-term action**: Add a comment above `_cache = {}` documenting this limitation and that cache is best-effort (cleared on deploy/restart).  
**Long-term**: Consider a TTL-based approach (e.g. store a `_cached_at` timestamp per key and invalidate after N minutes) so stale data self-heals without requiring manual cache clearing.

---

### 1.6 `settings_service.py` — `set()` should flush, not commit

`SettingsService.set()` calls `db.session.commit()` unconditionally. Every other service in this codebase flushes but does not commit — committing inside a service method can cause partial commits if called inside a larger transaction.

**File**: `app/utils/settings_service.py`  
**Action**: Replace `db.session.commit()` with `db.session.flush()` in `SettingsService.set()` and `bulk_set()`. The caller is responsible for committing.

---

### 1.7 Remove the low-value `/api/system-settings/categories` endpoint

Returns a list of category names with counts. No frontend consumer exists. The information is static (categories don't change at runtime). Can be added back if a frontend admin UI specifically needs it.

**File**: `app/api/system_settings.py`  
**Action**: Remove `get_settings_categories()` route.

---

## Phase 2 — Seed the Settings

Create a migration or seed script that inserts the initial rows into `system_settings`. All settings should be inserted with `is_editable = True` unless marked otherwise below.

The seed script should be idempotent — use `INSERT ... ON CONFLICT (key) DO NOTHING` (or SQLAlchemy equivalent) so it can be run safely on an existing database.

---

## Phase 3 — Wire in Real Consumers

For each setting below, the implementation work is:

1. Seed the row (Phase 2)
2. Replace the hardcoded value with `SettingsService.get('key', default=<current hardcoded value>)`

The `default=` fallback ensures existing deployments keep working even if the setting row is missing.

---

## Settings Catalogue

### Category: `documents`

| Key                               | Type   | Default                       | `is_editable` | Description                                                                                                                                                                                                   |
| --------------------------------- | ------ | ----------------------------- | ------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `documents.client_storage_path`   | string | `docs/clientdocuments`        | ✅            | Root path for all client document uploads. Currently `DocumentService.BASE_UPLOAD_DIR` class constant in `app/utils/document_service.py`.                                                                     |
| `documents.template_storage_path` | string | `instance/document_templates` | ✅            | Root path for `.docx` template uploads. Currently `TemplateService.TEMPLATE_STORAGE_PATH` class constant in `app/utils/template_service.py`.                                                                  |
| `documents.max_upload_size_mb`    | int    | `10`                          | ✅            | Maximum file size (MB) for document and template uploads. Currently duplicated as `DocumentService.MAX_FILE_SIZE`, `TemplateService.MAX_FILE_SIZE`, and `config.MAX_CONTENT_LENGTH` — all hardcoded to 10 MB. |
| `documents.generated_output_path` | string | `docs/templates`              | ✅            | Base path for template-generated documents when no client is associated. Currently `docs/templates/{template_folder}` hardcoded in `app/utils/template_service.py` line 502.                                  |

**Consumer files to update after seeding:**

- `app/utils/document_service.py` — `BASE_UPLOAD_DIR` and `MAX_FILE_SIZE`
- `app/utils/template_service.py` — `TEMPLATE_STORAGE_PATH`, `MAX_FILE_SIZE`, `output_dir` fallback
- `app/config.py` — `MAX_CONTENT_LENGTH` (note: Flask reads this at startup, so this setting would need to be applied during `create_app()`)

---

### Category: `pagination`

| Key                            | Type | Default | `is_editable` | Description                                                                                                                                                                                                                          |
| ------------------------------ | ---- | ------- | ------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `pagination.default_page_size` | int  | `50`    | ✅            | Default number of rows returned per page across all list endpoints. Currently the literal `50` is copy-pasted into: `additional_interests.py`, `activities.py`, `budget.py`, `client.py`, `contact.py`, `commercial_application.py`. |
| `pagination.max_page_size`     | int  | `100`   | ✅            | Hard ceiling on the `per_page` query parameter. Currently inconsistent — `contact.py` and `additional_interests.py` cap at 100, `activities.py` and `budget.py` cap at 500. Standardise to 100 (raise if needed).                    |

**Consumer files to update:**

- `app/api/additional_interests.py`
- `app/api/activities.py`
- `app/api/budget.py`
- `app/api/client.py`
- `app/api/contact.py`
- `app/api/commercial_application.py`

---

### Category: `auth`

| Key                                | Type | Default | `is_editable` | Description                                                                                                                    |
| ---------------------------------- | ---- | ------- | ------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| `auth.access_token_expiry_hours`   | int  | `1`     | ✅            | JWT access token lifetime in hours. Currently `JWT_EXPIRATION_HOURS = 1` module constant in `app/auth.py`.                     |
| `auth.password_reset_expiry_hours` | int  | `1`     | ✅            | Password reset token lifetime in hours. Currently hardcoded `expiration_hours=1` in the password reset route in `app/auth.py`. |

**Note**: `SECRET_KEY`, `DATABASE_URL`, and `FLASK_ENV` must remain environment variables — never store secrets in the database.

**Consumer files to update:**

- `app/auth.py` — `JWT_EXPIRATION_HOURS` constant and the password reset `generate_token` call

---

### Category: `renewals`

| Key                             | Type | Default | `is_editable` | Description                                                                                                                                                                                                                                        |
| ------------------------------- | ---- | ------- | ------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `renewals.reminder_days_before` | int  | `30`    | ✅            | Days before policy expiry to consider a policy "due for renewal". Used by the `renewal_window` filter on the client list endpoint (`app/api/client.py` line 80). Currently the caller passes the value directly — no default enforced server-side. |
| `renewals.overdue_grace_days`   | int  | `14`    | ✅            | Days past expiry before a policy is considered lapsed rather than just overdue. No current consumer — this would be used by a future "overdue policies" dashboard query.                                                                           |

**Consumer files to update:**

- `app/api/client.py` — `renewal_window` filter default

---

### Category: `commissions`

| Key                            | Type | Default | `is_editable` | Description                                                                                                                                                                                           |
| ------------------------------ | ---- | ------- | ------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `commissions.max_rate_percent` | int  | `100`   | ✅            | Maximum allowed commission rate (%) on any company agreement. Currently the validation in `app/services/validation_helpers.py:validate_commission_rate()` hardcodes the range as 0–1.0 (i.e. 0–100%). |

**Consumer files to update:**

- `app/services/validation_helpers.py` — `validate_commission_rate()`

---

### Category: `branding`

These have no current consumer but are needed for generated documents (certificates, letters, commercial applications) to carry the brokerage's identity without hardcoding.

| Key                          | Type   | Default   | `is_editable` | Description                                                            |
| ---------------------------- | ------ | --------- | ------------- | ---------------------------------------------------------------------- |
| `branding.brokerage_name`    | string | _(empty)_ | ✅            | Brokerage name used in document headers and email footers.             |
| `branding.brokerage_phone`   | string | _(empty)_ | ✅            | Contact phone printed on generated documents.                          |
| `branding.brokerage_email`   | string | _(empty)_ | ✅            | Reply-to / contact email for generated documents.                      |
| `branding.brokerage_address` | string | _(empty)_ | ✅            | Full mailing address printed on certificates of insurance and letters. |

**Consumer files to update (once placeholders are wired in):**

- `app/services/document_generator.py`
- `app/utils/template_service.py` — field mapping context passed to Jinja2
- `app/utils/email_renderer.py`

---

## Settings Explicitly Excluded

| What                                                                        | Reason                                                                                                                 |
| --------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| `SECRET_KEY`                                                                | Must stay as env var — never in DB                                                                                     |
| `DATABASE_URL`                                                              | Deployment-time, not operator-editable                                                                                 |
| `FLASK_ENV` / `DEBUG`                                                       | Deployment config, not runtime                                                                                         |
| `DocumentCategory` IDs (e.g. `category_id = 25` for Commercial Application) | These should be looked up by `name`, not stored as a setting; a lookup-by-name is more robust than a stored integer PK |

---

## Implementation Order (suggested)

1. **Phase 1** — clean up the infrastructure (no DB changes needed)
2. **Seed `pagination.*`** + wire into the 6 API files — highest bang for buck, removes scattered magic numbers
3. **Seed `documents.*`** + wire into `DocumentService` and `TemplateService` — resolves the biggest deployment-flexibility gap
4. **Seed `branding.*`** — enables proper document personalisation
5. **Seed `renewals.*`** — enables consistent renewal filtering logic
6. **Seed `auth.*`** — lower priority, existing defaults are sensible
7. **Seed `commissions.*`** — low priority, 0–100% range is unlikely to change
