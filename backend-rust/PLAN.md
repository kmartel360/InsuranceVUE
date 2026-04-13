# Rust / Axum Backend — Migration Plan

> **Status:** Planning  
> **Target port:** `5001` (Flask stays on `5000` during transition)  
> **Frontend test harness:** `frontend-rust/` (points to `:5001`)  
> **Goal:** Feature-parity Rust backend running against the same PostgreSQL database.

---

## 1. Why Axum

| Concern | Choice | Rationale |
|---|---|---|
| Web framework | **axum 0.8** | Most ergonomic async Rust HTTP; composes directly with `tower` middleware |
| Async runtime | **tokio 1** (full) | Axum requires it; de-facto standard |
| Database | **sqlx 0.8** (PostgreSQL) | Compile-time verified queries; async; no ORM magic to fight |
| Password hashing | **argon2 0.5** | Binary-compatible with existing `argon2-cffi` hashes — existing users log in immediately |
| JWT | **jsonwebtoken 9** | Same HS256 algorithm and payload shape as PyJWT |
| Cookie handling | **axum-extra** (`CookieJar`) | Signed & plain cookie extractors built in |
| CORS | **tower-http** `CorsLayer` | Declarative, matches existing `Flask-CORS` config exactly |
| Rate limiting | **tower-governor 0.5** | Leaky-bucket governor; per-route via `GovernorConfigBuilder` |
| Validation | **validator 0.18** | `#[derive(Validate)]` mirrors Marshmallow schema checks |
| Error handling | **thiserror 2** + **anyhow 1** | Typed domain errors (`thiserror`) + ad-hoc boxes (`anyhow`) |
| Tracing / logging | **tracing 0.1** + **tracing-subscriber** | Structured; plays well with `tower-http::TraceLayer` |
| Config / env | **dotenvy 0.15** + **config 0.14** | Matches `python-dotenv`; hierarchical env overrides |
| Email | **lettre 0.11** | SMTP/STARTTLS on port 587; same Gmail app-password flow |
| File uploads | **axum** multipart (built-in) | `Multipart` extractor; no extra crate needed |
| MIME detection | **mime_guess 2** | Replaces `python-magic` for upload type checking |
| UUIDs | **uuid 1** (v4 + serde) | `Uuid::new_v4()` for JTI generation |
| Time | **chrono 0.4** (serde) | `DateTime<Utc>` for JWT `exp`/`iat` |
| Streaming files | **tokio-util 0.7** (`ReaderStream`) | Efficient file download responses |
| Random/CSRF | **rand 0.8** | `hex::encode(rand::random::<[u8;32]>())` for CSRF tokens |

### Crates deliberately excluded

| Python dependency | Decision | Reason |
|---|---|---|
| docxtpl / python-docx / LibreOffice | **Stay in Flask** | Word template merging + PDF conversion requires LibreOffice; no viable Rust equivalent |
| pytesseract / pdf2image | **Stay in Flask** | OCR pipeline; keep `/api/auto-coverage/extract-pdf` proxied to Flask |
| reportlab | **Stay in Flask** | PDF generation; not yet ported |

During the transition period the Rust backend can **reverse-proxy** these specific endpoints to Flask via `hyper`/`reqwest`.

---

## 2. Project Structure

```
backend-rust/
├── Cargo.toml
├── Cargo.lock
├── .env.example
├── sqlx-data.json          ← offline query cache (CI use)
├── src/
│   ├── main.rs             ← tokio entry point; builds router; wires state
│   ├── config.rs           ← Config struct loaded from env/.env
│   ├── state.rs            ← AppState (db pool, config, email client)
│   ├── error.rs            ← AppError enum → IntoResponse
│   ├── db.rs               ← PgPool init helper
│   │
│   ├── auth/
│   │   ├── mod.rs
│   │   ├── handlers.rs     ← login, logout, refresh, verify, forgot/reset-password
│   │   ├── tokens.rs       ← generate_access_token, generate_refresh_token, verify_token
│   │   ├── cookies.rs      ← set_auth_cookies, clear_auth_cookies, _cookie_secure
│   │   ├── csrf.rs         ← CsrfLayer (tower middleware)
│   │   └── extractor.rs    ← CurrentUser FromRequestParts (cookie → Bearer fallback)
│   │
│   ├── middleware/
│   │   ├── mod.rs
│   │   └── operator.rs     ← X-Operator header extractor
│   │
│   ├── models/             ← sqlx row structs (not ORM; plain Rust structs)
│   │   ├── mod.rs
│   │   ├── user.rs
│   │   ├── client.rs
│   │   ├── policy.rs
│   │   ├── policy_event.rs
│   │   ├── insurance_company.rs
│   │   ├── commission.rs
│   │   └── ...             ← one file per domain
│   │
│   └── routes/             ← one module per Flask blueprint
│       ├── mod.rs          ← merge all routers + public path exemptions
│       ├── clients.rs
│       ├── policies.rs
│       ├── policy_events.rs
│       ├── contacts.rs
│       ├── insurance_companies.rs
│       ├── line_of_business.rs
│       ├── organizations.rs
│       ├── commissions.rs
│       ├── statements.rs
│       ├── analytics.rs
│       ├── dashboard.rs
│       ├── activities.rs
│       ├── documents.rs
│       ├── templates.rs
│       ├── users.rs
│       ├── budget.rs
│       ├── tax.rs
│       ├── renewals.rs
│       ├── prospects.rs
│       ├── referrals.rs
│       ├── system_settings.rs
│       └── health.rs
│
└── migrations/             ← copy of ../migrations/versions/ (or symlink)
    └── (alembic .sql exports OR sqlx migrate files)
```

---

## 3. Core Architecture Decisions

### 3.1 AppState

```rust
#[derive(Clone)]
pub struct AppState {
    pub db: PgPool,
    pub config: Arc<Config>,
    pub mailer: Arc<SmtpTransport>,  // lettre async transport
}
```

Passed to every handler via `axum::extract::State<AppState>`.

### 3.2 Authentication Extractor

Mirrors the Flask `load_user_from_token` middleware exactly:

```rust
// Cookie-first, Authorization header fallback
pub struct CurrentUser(pub UserRow);

impl<S> FromRequestParts<S> for CurrentUser
where S: Send + Sync,
{
    type Rejection = AppError;

    async fn from_request_parts(parts: &mut Parts, state: &S) -> Result<Self, Self::Rejection> {
        // 1. Try access_token cookie
        let token = parts.extensions
            .get::<CookieJar>()
            .and_then(|j| j.get("access_token"))
            .map(|c| c.value().to_string())
            // 2. Fall back to Authorization: Bearer <token>
            .or_else(|| {
                parts.headers.get("Authorization")
                    .and_then(|v| v.to_str().ok())
                    .and_then(|s| s.strip_prefix("Bearer "))
                    .map(|s| s.to_string())
            });

        let token = token.ok_or(AppError::Unauthorized)?;
        let claims = verify_access_token(&token, &config.jwt_secret)?;
        // check blacklist, load user from db...
        Ok(CurrentUser(user))
    }
}
```

### 3.3 CSRF Middleware

Tower layer that checks `X-CSRF-Token` header matches `csrf_token` cookie on
mutating requests **only when** `access_token` cookie is present (Bearer-only
clients skip it, maintaining backwards compatibility):

```rust
pub struct CsrfLayer;

impl<S> Layer<S> for CsrfLayer {
    type Service = CsrfMiddleware<S>;
    fn layer(&self, inner: S) -> Self::Service { CsrfMiddleware { inner } }
}
```

### 3.4 Error Response Shape

Matches existing Flask shape so frontend requires zero changes:

```rust
#[derive(Serialize)]
struct ErrorBody {
    error: &'static str,
    #[serde(skip_serializing_if = "Option::is_none")]
    message: Option<String>,
}

impl IntoResponse for AppError {
    fn into_response(self) -> Response {
        let (status, body) = match self {
            AppError::Unauthorized => (401, ErrorBody { error: "Authentication required", .. }),
            AppError::Forbidden    => (403, ErrorBody { error: "Forbidden", .. }),
            AppError::NotFound     => (404, ErrorBody { error: "Not found", .. }),
            AppError::Conflict(v)  => (409, ErrorBody { error: "Version conflict", .. }),
            AppError::Validation(e)=> (422, ...),
            AppError::Internal     => (500, ErrorBody { error: "Internal server error", .. }),
        };
        (status, Json(body)).into_response()
    }
}
```

### 3.5 CORS Configuration

```rust
CorsLayer::new()
    .allow_origin(allowed_origins)   // from CORS_ORIGINS env var
    .allow_methods([GET, POST, PUT, PATCH, DELETE, OPTIONS])
    .allow_headers([
        CONTENT_TYPE, AUTHORIZATION,
        HeaderName::from_static("x-operator"),
        HeaderName::from_static("x-csrf-token"),
    ])
    .expose_headers([
        AUTHORIZATION,
        HeaderName::from_static("x-csrf-token"),
    ])
    .allow_credentials(true)
```

### 3.6 Rate Limiting

`tower-governor` per-route example (login endpoint):

```rust
let login_governor = GovernorConfigBuilder::default()
    .per_second(3)          // ~20/min burst equivalent
    .burst_size(20)
    .finish()
    .unwrap();

Router::new()
    .route("/api/auth/login",
        post(login_handler)
            .layer(GovernorLayer { config: Arc::new(login_governor) })
    )
```

---

## 4. Database Strategy

### Using sqlx (not an ORM)

Query example:
```rust
let client = sqlx::query_as!(
    ClientRow,
    "SELECT id, customer_code, first_name, last_name, email
     FROM clients WHERE customer_code = $1",
    customer_code
)
.fetch_optional(&state.db)
.await?
.ok_or(AppError::NotFound)?;
```

### Migrations

The existing Alembic migration history targets PostgreSQL. Rather than recreating
them in sqlx format, the Rust service can use the **same PostgreSQL database** —
Flask's `flask db upgrade` keeps the schema in sync. No parallel migration system
needed during the transition.

When Flask is eventually retired, export the final schema to a single
`migrations/001_initial.sql` sqlx migration file.

---

## 5. Current Status

| Module | Flask file | Routes | Status |
|---|---|---|---|
| Scaffold + health | — | `GET /health` | ✅ Done |
| Auth | `app/auth.py` | login, logout, refresh, verify, forgot-password, reset-password | ✅ Done |
| Clients | `app/api/client.py` | list, search, get, create, update, delete, todos | ✅ Done |
| Policies | `app/api/policy.py` | 7 routes | ❌ Not started |
| Policy events | `app/api/policy_event.py` | 5 routes | ❌ Not started |
| Contacts | `app/api/contact.py` | 5 routes | ❌ Not started |
| Insurance companies | `app/api/insurance_company.py` | 5 routes | ❌ Not started |
| Lines of business | `app/api/line_of_business.py` | 5 routes | ❌ Not started |
| Todos | `app/api/todo.py` | 5 routes | ❌ Not started |
| Renewals | `app/api/renewals.py` | 1 route | ❌ Not started |
| Activities | `app/api/activities.py` | 8 routes | ❌ Not started |
| Prospects | `app/api/prospects.py` | 6 routes | ❌ Not started |
| Referrals | `app/api/referral.py` | 5 routes | ❌ Not started |
| Dashboard | `app/api/dashboard.py` | 4 routes | ❌ Not started |
| Organizations | `app/api/organizations.py` | 25 routes | ❌ Not started |
| Users (self-service) | `app/api/user.py` | 7 routes | ❌ Not started |
| User management | `app/api/user_management.py` | 7 routes | ❌ Not started |
| Users extended | `app/api/users_extended.py` | 6 routes | ❌ Not started |
| System settings | `app/api/system_settings.py` | 5 routes | ❌ Not started |
| Commissions | `app/api/commissions.py` | 18 routes | ❌ Not started |
| Statements | `app/api/statements.py` | 13 routes | ❌ Not started |
| Budget | `app/api/budget.py` | 8 routes | ❌ Not started |
| Analytics | `app/api/analytics.py` | 9 routes | ❌ Not started |
| Tax | `app/api/tax.py` | 1 route | ❌ Not started |
| Tax profiles | `app/api/tax_profile.py` | 3 routes | ❌ Not started |
| Home office expenses | `app/api/home_office_expense.py` | 6 routes | ❌ Not started |
| Vehicle expenses | `app/api/vehicle_expense.py` | 6 routes | ❌ Not started |
| Auto coverage | `app/api/auto_coverage.py` | 6 routes | ❌ Not started |
| Commercial coverage | `app/api/commercial_coverage.py` | 5 routes | ❌ Not started |
| Documents | `app/api/document.py` | 20+ routes | ❌ Not started |
| Templates | `app/api/template.py` | 11 routes | ❌ Not started |
| Template management | `app/api/template_management.py` | 35 routes | ❌ Not started |
| Commercial application | `app/api/commercial_application.py` | 9 routes | ❌ Not started |
| Email templates | `app/api/email_template.py` | 8 routes | ❌ Not started |
| Data integrity | `app/api/data_integrity.py` | 2 routes | ❌ Not started |
| Migration (bulk) | `app/api/migration.py` | 13 routes | ❌ Not started |

**Total routes remaining: ~232 across 34 files**

---

## 6. Migration Phases

Priority is determined by: (a) how many frontend screens are blocked without it, (b) complexity, and (c) service dependencies. Flask stays running on `:5000` throughout — the Rust backend on `:5001` is verified screen-by-screen before Flask is retired.

### Tier 0 — Already Complete ✅

| What | Notes |
|---|---|
| Project scaffold | `main.rs`, `config.rs`, `state.rs`, `error.rs`, `db.rs`, `health.rs` |
| Auth system | All 6 auth endpoints with cookie auth, CSRF, token rotation |
| Clients | All 7 client endpoints with full-text search and pagination |

---

### Tier 1 — Core Data Model (unblocks almost every screen)

These modules must be done together because `PolicyEvent` depends on `Policy`, and both block the main policy management screen.

**Estimated effort: ~3 days**

#### `routes/policies.rs` (from `policy.py`, 528 LOC)

```
GET    /api/policies                     list_policies        paginated, filter by client_id / status / lob / date range
POST   /api/policies                     create_policy        optimistic locking writes _version=1
GET    /api/policies/<id>                get_policy
PUT    /api/policies/<id>                update_policy        requires _version field (optimistic lock)
DELETE /api/policies/<id>                delete_policy        also deletes associated policy_events
GET    /api/policies/<id>/events         list_policy_events   (shorthand — may live in policy_events.rs)
POST   /api/policies/<id>/convert-renewal  convert_renewal
```

**Implementation notes:**
- `Policy` row struct needs: `id, policy_number, client_id, insurance_company_id, line_of_business_id, status, premium, effective_date, expiry_date, writing_user_id, commission_agreement_id, _version, ...`
- `#[sqlx(rename = "_version")]` on the version field
- Optimistic lock: `UPDATE policies SET ..., _version = _version + 1 WHERE id = $1 AND _version = $2` — if `rows_affected() == 0` return `AppError::Conflict`
- `DELETE` must first `UPDATE policies SET commission_agreement_id = NULL` and `UPDATE policy_events SET commission_agreement_id = NULL` to clear FK references

#### `routes/policy_events.rs` (from `policy_event.py`, 381 LOC)

```
GET    /api/policy-events/<id>           get_policy_event
POST   /api/policies/<id>/events         create_policy_event   triggers CommissionCalculator
PUT    /api/policy-events/<id>           update_policy_event
DELETE /api/policy-events/<id>           delete_policy_event
POST   /api/policy-events/<id>/recalculate  recalculate         re-runs commission calc
```

**Implementation notes:**
- Creating or updating a `PolicyEvent` must run the commission calculation inline:
  - Find the active `CommissionCompanyAgreement` for (insurer, LOB, transaction_type, date)
  - Apply the percentage split from the `CommissionStructure`
  - Insert or update a `CommissionCalculation` row
  - Create `BillingLedger` entries (PREMIUM_RECEIVABLE + COMMISSION_EARNED)
- Port `commission_calculator.py` logic into a Rust module: `services/commission_calculator.rs`
  - Inputs: `PolicyEvent`, `CommissionCompanyAgreement`, `CommissionStructure`
  - Outputs: `CommissionCalculation` row + 2 `BillingLedger` entries
  - All DB writes happen in a single `sqlx` transaction

#### `routes/todos.rs` (from `todo.py`, 134 LOC)

**Note:** `GET /api/clients/<id>/todos` is already implemented in `clients.rs`. Remaining:

```
POST   /api/todos                        create_todo
GET    /api/todos/<id>                   get_todo
PUT    /api/todos/<id>                   update_todo
DELETE /api/todos/<id>                   delete_todo
PATCH  /api/todos/<id>/complete          complete_todo
```

Simple CRUD — no business logic. `UserTodo` model with `client_id`, `user_id`, `title`, `due_date`, `is_completed`.

#### `routes/contacts.rs` (from `contact.py`, 146 LOC)

```
GET    /api/clients/<id>/contacts        list_contacts
POST   /api/clients/<id>/contacts        create_contact
GET    /api/contacts/<id>                get_contact
PUT    /api/contacts/<id>                update_contact
DELETE /api/contacts/<id>                delete_contact
```

Simple CRUD. `Contact` model with `client_id`, `first_name`, `last_name`, `phone`, `email`, `relationship`.

#### `routes/renewals.rs` (from `renewals.py`, 118 LOC)

```
GET    /api/renewals                     list_renewals   filter by date window (default 60-day lookahead)
```

Single aggregation query joining `Policy → Client → InsuranceCompany`. Returns policies expiring within `?days=60` window grouped by expiry week.

---

### Tier 2 — Reference Data (unblocks dropdowns and lookup screens)

**Estimated effort: ~1.5 days** — these are all simple CRUD with no business logic.

#### `routes/insurance_companies.rs` (from `insurance_company.py`, 101 LOC)

```
GET    /api/insurance-companies          list
POST   /api/insurance-companies          create
GET    /api/insurance-companies/<id>     get
PUT    /api/insurance-companies/<id>     update
DELETE /api/insurance-companies/<id>     delete (guard: policies exist)
```

#### `routes/line_of_business.rs` (from `line_of_business.py`, 146 LOC)

```
GET    /api/lines-of-business            list
POST   /api/lines-of-business            create
GET    /api/lines-of-business/<id>       get
PUT    /api/lines-of-business/<id>       update
DELETE /api/lines-of-business/<id>       delete (guard: policies exist)
```

Flask registers this at both `/api/lines-of-business` and `/api/lob` — register both aliases in the Axum router.

#### `routes/referrals.rs` (from `referral.py`, 129 LOC)

```
GET    /api/clients/<id>/referrals       list_referrals_for_client
GET    /api/referrals                    list_all_referrals
POST   /api/referrals                    create_referral
PUT    /api/referrals/<id>              update_referral
DELETE /api/referrals/<id>              delete_referral
```

Simple CRUD. `Referral` model with `referring_client_id`, `referred_client_id`, `notes`, `date`.

---

### Tier 3 — Activities, Prospects, Dashboard (unblocks client activity screens)

**Estimated effort: ~2 days**

#### `routes/activities.rs` (from `activities.py`, 336 LOC)

```
GET    /api/clients/<id>/activities      list_client_activities
POST   /api/activities                   create_activity
GET    /api/activities/<id>              get_activity
PUT    /api/activities/<id>              update_activity
DELETE /api/activities/<id>              delete_activity
POST   /api/activities/bulk-close        bulk_close_activities   set status=closed for id[]
POST   /api/activities/bulk-open         bulk_open_activities
GET    /api/activities/statistics        activity_statistics     count by type / status
```

**Implementation notes:**
- `bulk_close` / `bulk_open`: `UPDATE activities SET status = $1 WHERE id = ANY($2)` using `sqlx`'s `vec_to_pg_array` or `QueryBuilder` push_values
- Statistics: single aggregation query with `GROUP BY type, status`

#### `routes/prospects.rs` (from `prospects.py`, 276 LOC)

```
GET    /api/prospects                    list_prospects (paginated, filter by status/source)
POST   /api/prospects                    create_prospect
GET    /api/prospects/<id>               get_prospect
PUT    /api/prospects/<id>               update_prospect
DELETE /api/prospects/<id>               delete_prospect
POST   /api/prospects/<id>/convert       convert_to_client   creates Client + optionally a Policy
```

**Implementation notes for `convert`:**
- Wrap in a db transaction: insert `Client`, optionally insert `Policy`, set `prospect.status = 'converted'`, set `prospect.converted_client_id`
- Return the new client record

#### `routes/dashboard.rs` (from `dashboard.py`, 277 LOC)

```
GET    /api/dashboard/stats              dashboard_stats         summary counts (clients, policies, renewals)
GET    /api/dashboard/card-stats         card_stats              KPI cards (premiums, commissions YTD)
GET    /api/dashboard/renewal-pipeline   renewal_pipeline        policies expiring in next 30/60/90 days
GET    /api/dashboard/cross-sell         cross_sell_opportunities  clients with < N policies
```

All read-only aggregation queries. No business logic — just SQL.

---

### Tier 4 — User & Organization Management

**Estimated effort: ~2 days**

#### `routes/users.rs` (from `user.py`, 256 LOC)

Self-service profile routes (any authenticated user):

```
GET    /api/user/me                      get_current_user
PUT    /api/user/me                      update_profile          (email, phone, display name)
PUT    /api/user/me/password             change_password         argon2 hash + verify old password
GET    /api/user/me/notifications        list_notifications
PATCH  /api/user/me/notifications/<id>   mark_notification_read
GET    /api/user/me/preferences          get_preferences
PUT    /api/user/me/preferences          update_preferences
```

#### `routes/user_management.rs` (admin-only, from `user_management.py`, 433 LOC)

```
GET    /api/admin/users                  list_users
POST   /api/admin/users                  create_user             argon2 hash initial password
GET    /api/admin/users/<id>             get_user
PUT    /api/admin/users/<id>             update_user
DELETE /api/admin/users/<id>             delete_user
POST   /api/admin/users/<id>/reset-password  admin_reset_password
PATCH  /api/admin/users/<id>/toggle-admin    toggle_admin_flag
```

**Implementation notes:** All routes check `current_user.is_admin` — return 403 if not. Use `AppError::Forbidden`.

#### `routes/users_extended.rs` (from `users_extended.py`, 465 LOC)

```
GET    /api/users                        list_all_users          for dropdowns (writing agent selector)
GET    /api/users/<id>/commission-summary  user_commission_summary   YTD breakdown
GET    /api/users/<id>/policies          list_user_policies
GET    /api/users/<id>/branch            get_user_branch_assignment
PUT    /api/users/<id>/branch            set_user_branch
GET    /api/users/<id>/commission-agreement  get_user_commission_agreement
```

#### `routes/organizations.rs` (from `organizations.py`, 973 LOC)

The largest reference-data module — 25 routes covering 3 entity levels:

```
--- Brokerages ---
GET    /api/brokerages                   list
POST   /api/brokerages                   create
GET    /api/brokerages/<id>              get
PUT    /api/brokerages/<id>              update
DELETE /api/brokerages/<id>              delete

--- Branches (within a brokerage) ---
GET    /api/brokerages/<id>/branches     list_branches
POST   /api/brokerages/<id>/branches     create_branch
GET    /api/branches/<id>                get_branch
PUT    /api/branches/<id>                update_branch
DELETE /api/branches/<id>                delete_branch

--- Commission Structures ---
GET    /api/commission-structures        list
POST   /api/commission-structures        create   (validate brokerage%+branch%+user%=100)
GET    /api/commission-structures/<id>   get
PUT    /api/commission-structures/<id>   update
DELETE /api/commission-structures/<id>   delete

--- Brokerage-Branch Agreements (override splits) ---
GET    /api/brokerages/<id>/branch-agreements         list
POST   /api/brokerages/<id>/branch-agreements         create
PUT    /api/branch-agreements/<id>                    update
DELETE /api/branch-agreements/<id>                    delete

--- User Commission Agreements ---
GET    /api/users/<id>/commission-agreements          list
POST   /api/users/<id>/commission-agreements          create
PUT    /api/user-commission-agreements/<id>           update
DELETE /api/user-commission-agreements/<id>           delete

--- org-wide summary ---
GET    /api/organizations/summary        org_summary   brokerage tree with head counts
```

**Implementation notes:**
- Commission structure creation must validate: `brokerage_pct + branch_pct + user_pct == 100.0` — return 422 if not
- `delete_branch` must guard: fail if users are assigned to it

#### `routes/system_settings.rs` (from `system_settings.py`, 332 LOC)

```
GET    /api/system-settings              list_all_settings     (admin only)
GET    /api/system-settings/<key>        get_setting
PUT    /api/system-settings/<key>        update_setting        (admin only)
POST   /api/system-settings/cache/clear  clear_cache           (admin only)
GET    /api/system-settings/paginations  get_pagination_config
```

**Implementation notes:**
- Implement a `SettingsCache` — `Arc<RwLock<HashMap<String, String>>>` in `AppState`
- On first read of a key: load from DB, write to cache
- On `clear_cache`: drain the `HashMap`
- On update: write to DB + update cache atomically

---

### Tier 5 — Financial / Commissions System

The most complex business logic in the backend. Port services alongside route modules.

**Estimated effort: ~4 days**

#### Service: `services/commission_calculator.rs` (from `commission_calculator.py`)

This service is consumed by `policy_events.rs` (Tier 1) but complex enough to list here.

Inputs:
- `PolicyEvent` record
- `CommissionCompanyAgreement` (the applicable rate)
- `CommissionStructure` (the applicable split)

Algorithm:
1. `gross_commission = event.premium * agreement.commission_rate / 100.0`
2. `brokerage_amount = gross_commission * structure.brokerage_pct / 100.0`
3. `branch_amount = gross_commission * structure.branch_pct / 100.0`
4. `user_amount = gross_commission * structure.user_pct / 100.0`
5. Insert `CommissionCalculation` row (or update existing)
6. Insert/update `BillingLedger` entries:
   - `PREMIUM_RECEIVABLE`: debit `event.premium`
   - `COMMISSION_EARNED`: credit `gross_commission`
   - `REMITTANCE_DUE`: debit `gross_commission` (to insurer)

All wrapped in a single `BEGIN`/`COMMIT` transaction passed into the function.

#### `routes/commissions.rs` (from `commissions.py`, 1073 LOC)

```
--- Commission Structures (CRUD) ---
GET    /api/commission-structures                list
POST   /api/commission-structures                create
GET    /api/commission-structures/<id>           get
PUT    /api/commission-structures/<id>           update
DELETE /api/commission-structures/<id>           delete

--- Company Agreements ---
GET    /api/commission-agreements                list (filter: company, lob, active)
POST   /api/commission-agreements                create
GET    /api/commission-agreements/<id>           get
PUT    /api/commission-agreements/<id>           update   (check version)
DELETE /api/commission-agreements/<id>           delete   (clear FK on policies first)
POST   /api/commission-agreements/<id>/deactivate  set end_date = today

--- Calculations ---
GET    /api/commission-calculations              list (filter: policy_event, date range)
GET    /api/commission-calculations/<id>         get
POST   /api/policy-events/<id>/recalculate       recalculate   re-run calculator

--- Bulk recalculate ---
POST   /api/commissions/bulk-recalculate         bulk_recalculate   for a date range / company
GET    /api/commissions/summary                  commission_summary   aggregate by month / LOB / user
GET    /api/commissions/structures/validate      validate_structure  (used by wizard)
```

**Implementation notes:**
- Port `company_agreement_service.py` collision detection: when creating/updating an agreement, check for overlapping date ranges for the same (company, LOB) pair — return 409 `conflict` if found
- `bulk_recalculate` should process in batches of 100 using a stream; respond with a count of updated records

#### `routes/statements.rs` (from `statements.py`, 389 LOC)

```
GET    /api/statements                   list_statements     (filter: company, month, status)
POST   /api/statements                   create_statement
GET    /api/statements/<id>              get_statement       (with items)
PUT    /api/statements/<id>              update_statement
DELETE /api/statements/<id>              delete_statement

GET    /api/statements/<id>/items        list_items
POST   /api/statements/<id>/items        add_item
PUT    /api/statement-items/<id>         update_item
DELETE /api/statement-items/<id>         delete_item

POST   /api/statements/<id>/auto-match   auto_match_items    matches items to PolicyEvents by policy number
POST   /api/statements/<id>/reconcile    reconcile           creates CommissionCalculation entries for matched items
GET    /api/statements/<id>/discrepancies  get_discrepancies   items where amount != calculated
```

**Implementation notes for `auto_match`:**
- For each `StatementItem` where `policy_event_id IS NULL`:
  - Look up `PolicyEvent` by `policy_number` + `transaction_type` + approximate date
  - If found: `UPDATE statement_items SET policy_event_id = $1 WHERE id = $2`
- Wrapped in a transaction; return match count

#### `routes/budget.rs` (from `budget.py`, 488 LOC)

```
GET    /api/budgets                      list_budgets     (filter: user_id, year)
POST   /api/budgets                      create_budget
GET    /api/budgets/<id>                 get_budget
PUT    /api/budgets/<id>                 update_budget
DELETE /api/budgets/<id>                 delete_budget
GET    /api/budgets/projection           budget_projection  compare budget vs actual commissions
POST   /api/budgets/copy-year            copy_year_budget   duplicate all entries to next year
GET    /api/budgets/summary              budget_summary     totals by month
```

---

### Tier 6 — Analytics

Pure SQL aggregation — no mutating routes. All read-only.

**Estimated effort: ~2 days** (mainly writing the SQL)

#### `routes/analytics.rs` (from `analytics.py`, 877 LOC)

```
GET    /api/analytics/book-of-business             book_of_business        premium + count by LOB, company, status
GET    /api/analytics/earnings                     commission_earnings     gross/net commission by period and user
GET    /api/analytics/retention                    client_retention_rate   new vs renewed vs lapsed policies
GET    /api/analytics/growth                       business_growth         premium trend MoM/YoY
GET    /api/analytics/top-clients                  top_clients             ranked by premium/commission
GET    /api/analytics/top-companies                top_insurance_companies ranked by premium volume
GET    /api/analytics/policy-mix                   policy_type_mix         pie chart data by LOB
GET    /api/analytics/commission-by-structure      commission_by_structure breakdown by structure/branch/user
GET    /api/analytics/expiry-forecast              expiry_forecast         renewal premium at risk by month
```

**Implementation notes:**
- All queries accept `?from_date=&to_date=&user_id=&company_id=` query params
- Use `QueryBuilder<Postgres>` for dynamic WHERE clause construction
- All responses are JSON arrays — no pagination needed (analytics is bounded by date range)

---

### Tier 7 — Expenses & Tax (low priority)

**Estimated effort: ~1 day** — all simple CRUD.

#### `routes/tax.rs` (from `tax.py`, 21 LOC)

```
GET    /api/tax-rates                    list_tax_rates   (static lookup — may just hardcode)
```

#### `routes/tax_profiles.rs` (from `tax_profile.py`, 191 LOC)

```
GET    /api/tax-profiles                 list
POST   /api/tax-profiles                 create
PUT    /api/tax-profiles/<id>            update
```

#### `routes/home_office_expenses.rs` (from `home_office_expense.py`, 156 LOC)

```
GET    /api/home-office-expenses         list (filter: user_id, year)
POST   /api/home-office-expenses         create
GET    /api/home-office-expenses/<id>    get
PUT    /api/home-office-expenses/<id>    update
DELETE /api/home-office-expenses/<id>    delete
GET    /api/home-office-expenses/summary  yearly_summary
```

#### `routes/vehicle_expenses.rs` (from `vehicle_expense.py`, 207 LOC)

```
GET    /api/vehicle-expenses             list (filter: user_id, year)
POST   /api/vehicle-expenses             create
GET    /api/vehicle-expenses/<id>        get
PUT    /api/vehicle-expenses/<id>        update
DELETE /api/vehicle-expenses/<id>        delete
GET    /api/vehicle-expenses/cca-summary  CCA depreciation summary   (CCA rate formula)
```

---

### Tier 8 — Documents & File Handling (most complex — last)

These modules involve filesystem I/O, multipart uploads, file streaming, and external processes.

**Estimated effort: ~5 days**

#### `routes/documents.rs` (from `document.py`, 1939 LOC)

```
GET    /api/clients/<id>/documents           list_client_documents
POST   /api/clients/<id>/documents           upload_document            multipart/form-data
GET    /api/documents/<id>                   get_document_metadata
GET    /api/documents/<id>/download          download_document          stream file
GET    /api/documents/<id>/view              view_document_inline       Content-Disposition: inline
DELETE /api/documents/<id>                   delete_document            delete file + DB row
PUT    /api/documents/<id>                   update_document_metadata   rename, recategorize
POST   /api/clients/<id>/documents/scan      scan_filesystem            find unregistered files in docs/
POST   /api/clients/<id>/documents/import    import_scanned_files
GET    /api/document-categories              list_categories
POST   /api/document-categories              create_category            (admin only)
PUT    /api/document-categories/<id>         update_category
DELETE /api/document-categories/<id>         delete_category
POST   /api/documents/merge                  merge_pdfs                 → reverse-proxy Flask :5000
POST   /api/clients/<id>/policies/<pid>/documents  upload_policy_document
GET    /api/clients/<id>/policies/<pid>/documents  list_policy_documents
```

**Implementation notes:**
- File storage path: `docs/clientdocuments/{customer_code}/{general|policy_id}/{uuid}.ext` — replicate exactly
- Upload handler: `axum::extract::Multipart`, validate extension whitelist + MIME (`mime_guess`), enforce 10 MB limit, save with `tokio::fs::File`
- Download/view: `tokio::fs::File` → `tokio_util::io::ReaderStream` → `axum::body::Body` stream
- **PDF merge (`/documents/merge`)**: Keep as Flask-only (PyPDF2 dependency) — add a reverse-proxy call to `http://localhost:5000/api/documents/merge`

#### `routes/templates.rs` + `routes/template_management.rs` (from `template.py` 656 LOC + `template_management.py` 1102 LOC)

The 4-tier object model: `DocumentTemplate → TemplateField → FieldMapping → GenerationLog`

```
--- Template file management ---
POST   /api/templates                    upload_template         .docx multipart upload → instance/document_templates/
GET    /api/templates                    list_templates
GET    /api/templates/<id>               get_template
DELETE /api/templates/<id>               delete_template
POST   /api/templates/<id>/extract-fields  extract_fields        → reverse-proxy Flask :5000 (docxtpl)

--- Field mappings ---
GET    /api/templates/<id>/field-mappings     list_field_mappings
POST   /api/templates/<id>/field-mappings     create_field_mapping
PUT    /api/template-field-mappings/<id>      update_field_mapping
DELETE /api/template-field-mappings/<id>      delete_field_mapping

--- Document generation ---
POST   /api/templates/<id>/generate      generate_document       → reverse-proxy Flask :5000 (docxtpl)
GET    /api/generation-logs              list_generation_logs
GET    /api/generation-logs/<id>         get_generation_log
```

**Implementation notes:**
- `.docx` template upload: same pattern as document upload but store in `instance/document_templates/{uuid}.docx`
- Placeholder extraction (`extract_fields`) and document generation (`generate_document`): **reverse-proxy to Flask :5000** — these require `docxtpl` which has no Rust equivalent. See Section 7 (Reverse-Proxy Strategy).

#### `routes/commercial_application.rs` (from `commercial_application.py`, 288 LOC)

```
GET    /api/commercial-applications           list
POST   /api/commercial-applications           create   (wizard draft save)
GET    /api/commercial-applications/<id>      get
PUT    /api/commercial-applications/<id>      update   (wizard step update)
DELETE /api/commercial-applications/<id>      delete
GET    /api/commercial-applications/<id>/pdf  generate_pdf    → reverse-proxy Flask :5000
POST   /api/commercial-applications/<id>/submit  submit_application
GET    /api/commercial-applications/<id>/document  export_to_docx  → reverse-proxy Flask :5000
```

CRUD portion is straightforward — `form_data` stored as `JSONB`, `status` as varchar. Generation routes proxy to Flask.

#### `routes/email_templates.rs` (from `email_template.py`, 417 LOC)

```
GET    /api/email-templates              list
POST   /api/email-templates              create
GET    /api/email-templates/<id>         get
PUT    /api/email-templates/<id>         update
DELETE /api/email-templates/<id>         delete
POST   /api/email-templates/<id>/preview   preview   render Jinja2 → reverse-proxy Flask :5000
GET    /api/email-templates/categories   list_categories
PUT    /api/email-templates/<id>/set-default  set_default
```

#### Coverage sub-resources

```
--- routes/auto_coverage.rs ---
GET    /api/policies/<id>/auto-coverage       get_auto_coverage
POST   /api/policies/<id>/auto-coverage       create_auto_coverage    (vehicles JSON)
PUT    /api/auto-coverage/<id>                update_auto_coverage
DELETE /api/auto-coverage/<id>                delete_auto_coverage
POST   /api/auto-coverage/extract-pdf         extract_from_pdf        → reverse-proxy Flask :5000 (OCR)
GET    /api/auto-coverage/<id>/export         export_schedule

--- routes/commercial_coverage.rs ---
GET    /api/policies/<id>/commercial-coverage  get_commercial_coverage
POST   /api/policies/<id>/commercial-coverage  create_commercial_coverage  (GL/property JSON)
PUT    /api/commercial-coverage/<id>           update_commercial_coverage
DELETE /api/commercial-coverage/<id>           delete_commercial_coverage
GET    /api/commercial-coverage/<id>/export    export_schedule
```

---

### Tier 9 — Admin / Maintenance (lowest priority)

**Estimated effort: ~1 day**

#### `routes/data_integrity.rs` (from `data_integrity.py`, 143 LOC)

```
GET    /api/admin/data-integrity/check    run_integrity_check   scans for orphaned records, FK violations
POST   /api/admin/data-integrity/repair   repair_issues         admin only; fixes specific issue types
```

#### `routes/migration_tools.rs` (from `migration.py`, 1464 LOC — bulk assignment)

```
GET    /api/migration/writing-agents           list_migration_users
POST   /api/migration/reassign-writing-agent   bulk_reassign_writing_agent
GET    /api/migration/commission-agreements    list_migration_agreements
POST   /api/migration/reassign-agreement       bulk_reassign_agreement
POST   /api/migration/clone-agreement          clone_agreement_for_company
POST   /api/migration/preview-reassign         preview_bulk_reassign   (dry-run)
...
```

**Note:** These are one-time administrative tools. Consider leaving on Flask permanently — there is no urgency to port them.

---

## 7. Reverse-Proxy Strategy for Flask-Only Endpoints

Certain Flask endpoints use Python-specific libraries with no viable Rust crate:

| Endpoint | Reason to keep in Flask |
|---|---|
| `POST /api/documents/merge` | PyPDF2 `PdfWriter` merge |
| `POST /api/templates/<id>/extract-fields` | `docxtpl` placeholder scanner |
| `POST /api/templates/<id>/generate` | `docxtpl` template engine + LibreOffice PDF |
| `POST /api/email-templates/<id>/preview` | Jinja2 template rendering |
| `POST /api/commercial-applications/<id>/document` | `docxtpl` + `docx2pdf` |
| `POST /api/commercial-applications/<id>/pdf` | `docxtpl` + `docx2pdf` |
| `POST /api/auto-coverage/extract-pdf` | Tesseract OCR pipeline |

**Pattern:** Add a `proxy_to_flask()` helper in Rust using `reqwest` that forwards the full request (headers + body) to `http://127.0.0.1:5000{path}` and streams the response back:

```rust
// src/proxy.rs
pub async fn proxy_to_flask(
    State(state): State<AppState>,
    original_req: Request,
) -> Result<Response, AppError> {
    let flask_url = format!("http://127.0.0.1:{}{}", state.config.flask_port, original_req.uri());
    let response = state.http_client   // reqwest::Client in AppState
        .request(original_req.method().clone(), &flask_url)
        .headers(original_req.headers().clone())
        .body(reqwest::Body::wrap_stream(original_req.into_body().into_data_stream()))
        .send()
        .await
        .map_err(|_| AppError::Internal)?;
    // Convert reqwest::Response → axum::Response
    ...
}
```

Add `http_client: reqwest::Client` to `AppState`. Axum handler simply calls `proxy_to_flask(state, req).await`.

**In production Docker:** Both `backend-rust` and `backend` (Flask) containers run in the same compose network — use `http://backend:5000` as the proxy target instead of `localhost`.

---

## 8. Docker Integration

Add to `docker-compose.yml` when Rust is ready for production:

```yaml
backend-rust:
  image: ${DOCKERHUB_USERNAME}/insurance_backend_rust:latest
  ports:
    - "5001:5001"
  environment:
    - DATABASE_URL=${DATABASE_URL}
    - SECRET_KEY=${SECRET_KEY}
    - FLASK_ENV=${FLASK_ENV}
    - CORS_ORIGINS=${CORS_ORIGINS}
    - GMAIL_USER=${GMAIL_USER}
    - GMAIL_APP_PASSWORD=${GMAIL_APP_PASSWORD}
    - FLASK_PROXY_URL=http://backend:5000  # for reverse-proxied endpoints
  depends_on:
    - db
    - backend   # Flask stays running for proxy endpoints
  volumes:
    - ./docs:/app/docs          # shared document storage
    - ./instance:/app/instance  # shared template storage
```

**Dockerfile strategy:** Multi-stage build — `rust:1.82-slim` builder + `debian:bookworm-slim` runner. Copy only the binary. Final image is ~20 MB.

```dockerfile
FROM rust:1.82-slim AS builder
WORKDIR /app
COPY Cargo.toml Cargo.lock ./
COPY src ./src
RUN cargo build --release

FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y libssl3 ca-certificates && rm -rf /var/lib/apt/lists/*
COPY --from=builder /app/target/release/insurance-backend-rust /usr/local/bin/
EXPOSE 5001
CMD ["insurance-backend-rust"]
```

---

## 9. Compatibility Guarantees

The Rust backend must produce **identical JSON response shapes** to Flask on every endpoint — the frontend requires zero changes (it just targets `:5001` instead of `:5000`).

Key shapes to preserve:

| Scenario | Flask shape | Must match |
|---|---|---|
| Success (most routes) | `{ "data": [...], "success": true }` | ✅ |
| Auth routes | `{ "user": {...}, "message": "..." }` | ✅ Already fixed |
| Paginated lists | `{ "data": [], "total": 0, "page": 1, "per_page": 25, "pages": 1 }` | ✅ |
| Errors | `{ "error": "<label>", "message": "<detail>" }` | ✅ |
| Version conflict | HTTP 409 + `{ "error": "Version conflict", "current_version": N, "provided_version": N }` | ✅ |
| Validation error | HTTP 422 + `{ "error": "Validation failed", "details": {...} }` | Must match |
| Created resource | HTTP 201 + `{ "data": {...}, "success": true }` | Must match |

**Test approach:** For each module, run identical requests against Flask `:5000` and Rust `:5001` and diff the JSON output. The `jq` command makes this easy:

```bash
curl -s http://localhost:5000/api/policies?page=1 | jq . > flask.json
curl -s http://localhost:5001/api/policies?page=1 | jq . > rust.json
diff flask.json rust.json
```

---

## 10. Risks & Mitigations

| Risk | Mitigation |
|---|---|
| argon2 hash format mismatch | Verified: Rust `argon2` crate reads the `$argon2id$v=19$...` format written by Python `argon2-cffi` |
| JWT payload key differences | Unit test token round-trip: Python generates → Rust verifies, and vice versa |
| `SameSite=Strict` cookie path scoping | Mirror Flask exactly: refresh cookie has `path=/api/auth/refresh` |
| sqlx offline mode in CI | Commit `sqlx-data.json` cache; run `cargo sqlx prepare` locally before pushing |
| LibreOffice/docxtpl can't be ported | Reverse-proxy those routes to Flask permanently (documented in Section 7) |
| Schema drift (Alembic vs Rust) | Rust uses the same PG DB; run `flask db upgrade` before `cargo run` |
| `JSONB` column deserialization | Use `Option<sqlx::types::Json<serde_json::Value>>` for all nullable JSON columns |
| `_version` column name starts with `_` | Add `#[sqlx(rename = "_version")]` to the struct field |
| Concurrent writes during migration | Flask and Rust share same DB — one write per record at a time; no distributed locking needed |
| Float precision in commission math | Use `NUMERIC`/`Decimal` (`rust_decimal` crate) not `f64` for currency calculations |

**Add to `Cargo.toml` for monetary precision:**
```toml
rust_decimal = { version = "1", features = ["db-postgres"] }
```

---

## 11. Implementation Checklist (ordered)

### Phase A — Tier 1 Core (start here)

- [ ] `src/services/commission_calculator.rs` — port calculator logic (needed by policy_events)
- [ ] `src/services/ledger_service.rs` — billing ledger entry creation
- [ ] `src/routes/policies.rs` — 7 routes + optimistic locking
- [ ] `src/routes/policy_events.rs` — 5 routes + inline commission calc
- [ ] `src/routes/todos.rs` — 4 remaining routes (GET already in clients.rs)
- [ ] `src/routes/contacts.rs` — 5 routes
- [ ] `src/routes/renewals.rs` — 1 route

### Phase B — Tier 2 Reference Data

- [ ] `src/routes/insurance_companies.rs`
- [ ] `src/routes/line_of_business.rs` (register both `/lob` and `/lines-of-business` aliases)
- [ ] `src/routes/referrals.rs`

### Phase C — Tier 3 Activities & Dashboard

- [ ] `src/routes/activities.rs` — bulk close/open + statistics
- [ ] `src/routes/prospects.rs` — convert-to-client action
- [ ] `src/routes/dashboard.rs` — 4 aggregation routes

### Phase D — Tier 4 Users & Organizations

- [ ] `src/routes/users.rs` (self-service profile)
- [ ] `src/routes/user_management.rs` (admin CRUD)
- [ ] `src/routes/users_extended.rs`
- [ ] `src/routes/organizations.rs` — 25 routes, brokerage/branch/commission-structure
- [ ] `src/routes/system_settings.rs` + `SettingsCache` in AppState

### Phase E — Tier 5 Financial

- [ ] `src/services/company_agreement_service.rs` — overlap conflict detection
- [ ] `src/services/validation_helpers.rs` — commission validation
- [ ] `src/routes/commissions.rs` — 18 routes
- [ ] `src/services/statement_service.rs` — auto-match + reconciliation
- [ ] `src/routes/statements.rs` — 13 routes
- [ ] `src/routes/budget.rs` — 8 routes

### Phase F — Tier 6 Analytics

- [ ] `src/routes/analytics.rs` — 9 aggregation-only routes

### Phase G — Tier 7 Expenses & Tax

- [ ] `src/routes/tax.rs`
- [ ] `src/routes/tax_profiles.rs`
- [ ] `src/routes/home_office_expenses.rs`
- [ ] `src/routes/vehicle_expenses.rs`

### Phase H — Tier 8 Documents

- [ ] `src/proxy.rs` — `proxy_to_flask()` helper using `reqwest`
- [ ] Add `reqwest` to `Cargo.toml`; add `http_client: reqwest::Client` to `AppState`
- [ ] `src/routes/documents.rs` — upload (multipart), stream download, metadata CRUD; merge → proxy
- [ ] `src/routes/templates.rs` — .docx upload + metadata CRUD; extract/generate → proxy
- [ ] `src/routes/template_management.rs` — field mappings + generation logs
- [ ] `src/routes/commercial_application.rs` — CRUD + proxy generate routes
- [ ] `src/routes/email_templates.rs` — CRUD + proxy preview
- [ ] `src/routes/auto_coverage.rs` — CRUD + proxy PDF extract
- [ ] `src/routes/commercial_coverage.rs`

### Phase I — Tier 9 Admin

- [ ] `src/routes/data_integrity.rs`
- [ ] `src/routes/migration_tools.rs` *(optional — low urgency)*

### Phase J — Production Cutover

- [ ] Add `backend-rust` service to `docker-compose.yml`
- [ ] Write multi-stage `Dockerfile` for `backend-rust`
- [ ] Update `build-and-push.ps1` to build and tag `backend-rust` image
- [ ] Flip `frontend-primevue` vite proxy from `:5000` to `:5001`
- [ ] Decommission Flask backend
- [ ] Export final schema to `backend-rust/migrations/001_initial.sql` (for fresh installs)


