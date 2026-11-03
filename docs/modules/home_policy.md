# Home Policy Module

Line-of-business module for home/property insurance quotes and policies.
Mirrors the Auto Policy module's structure almost exactly — a lightweight
pre-bind "quote" shell (`HomePolicy` + a single flat `HomePolicyDetail`
coverage row) that gets bound to a real `Policy`/`PolicyTerm` via
`bind_quote()`, after which financial/status fields are locked and must
change through the linked policy's own lifecycle actions instead.

See [design_docs/home_policy/HOME_POLICY_MODULE_AUDIT.md](../../design_docs/home_policy/HOME_POLICY_MODULE_AUDIT.md)
for the full audit (Phase 5b) — RBAC scoping, optimistic locking, and
field-lock/status-mirroring were all present from initial implementation,
unlike Auto Policy which needed a retrofit.

---

## Data Model

**DB table:** `home_policy`
**ORM class:** `models.HomePolicy`

| Column | Type | Notes |
|---|---|---|
| `id` | `INTEGER PK` | |
| `policy_number` | `VARCHAR` | |
| `insured_name` | `VARCHAR` | |
| `insurer_name` | `VARCHAR` | Free-text fallback before an `InsuranceCompany` is picked |
| `insurance_company_id` | `FK → InsuranceCompany` | |
| `broker_name`, `broker_branch` | `VARCHAR` | |
| `start_date`, `expiry_date` | `DATE` | |
| `premium` | `NUMERIC` | Locked once bound — see `_LOCKED_AFTER_BIND` |
| `policy_status` | `VARCHAR` | `quote` \| `active` \| `cancelled` \| `expired` (enum-validated) |
| `notes` | `TEXT` | |
| `linked_policy_id` | `FK → PolicyTerm` | Set once bound via `bind_quote()` |
| `client_customer_code` | `FK → account` | |
| `branch_id` | `FK → branches`, `ondelete='SET NULL'`, indexed | RBAC scoping — mirrors `AutoPolicy.branch_id` |
| `version` | `INTEGER` | Optimistic locking (`VersionedMixin`) |

**DB table:** `home_policy_detail`
**ORM class:** `models.HomePolicyDetail`

One-to-one coverage detail row per `HomePolicy` (no child collections, unlike
Auto's vehicles/drivers/coverages). `policy_type` (`homeowner` \| `condo` \|
`tenant`) drives which sections apply. Fields: risk address, year built,
construction/roof type, square footage, dwelling/contents/liability limits,
deductibles, mortgagee info, `endorsements` (JSON list).

**DB table:** `home_policy_change_log`
**ORM class:** `models.HomePolicyChangeLog`

Before/after `HomePolicyDetail` snapshot pair + computed diff
(`change_summary`), plus optional `premium_change`/`premium_type` for
financial-only entries. Same undo-latest-only convention as Auto Policy's
`AutoChangeLog`, enforced at the application layer
(`HomePolicyStateService.is_latest_change_log()`).

---

## Backend

**Files (`app/api/home_policy/`):**
- `home_policies.py` — policy CRUD, `convert-legacy`, `bind_quote`, `detail` upsert
- `changes.py` — change-log start/commit/list/get/delete, financials patch, standalone transaction recording
- `documents.py` — starter template download, change-letter regeneration

**Services (`app/services/home_policy/`):**
- `state_service.py` (`HomePolicyStateService`) — snapshot/diff/apply/commit/undo against the single `HomePolicyDetail` row
- `change_doc_service.py` (`HomeChangeDocumentService`) — generates the policy change letter `.docx` (shares the `policy_change_letter` template purpose with Auto Policy)

All routes use `@scoped_to(models.HomePolicy, home_policy_in_scope, param='policy_id', target='policy')`
for single-key routes, or a manual `_get_scoped_home_policy()` helper for the
two-key `changes/<log_id>` routes — same pattern as Auto Policy.

### Policy endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/home-policy/` | List policies (branch-scoped, filter by `status`/`search`/`customer_code`) |
| `POST` | `/home-policy/` | Create a quote |
| `GET` | `/home-policy/<id>` | Single policy + detail |
| `PUT` | `/home-policy/<id>` | Update shell fields (requires `version`; locked once bound) |
| `PUT` | `/home-policy/<id>/detail` | Upsert `HomePolicyDetail` coverage fields directly (no change log) |
| `POST` | `/home-policy/<id>/bind` | Convert quote → bound policy (creates linked `PolicyTerm`, issues it) |
| `GET` | `/home-policy/by-policy/<policy_id>` | Look up the `HomePolicy` linked to a main `Policy` |
| `POST` | `/home-policy/convert-legacy/<policy_id>` | Backfill a `HomePolicy` shell for an existing `PolicyTerm` |

### Change log endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/home-policy/<id>/changes/start` | Snapshot current state (no write) |
| `POST` | `/home-policy/<id>/changes/commit` | Apply after-state, diff, persist change log, optionally generate letter |
| `POST` | `/home-policy/<id>/changes/bind` | Atomically apply a bound-policy change, create its Policy event, and link the change log |
| `GET` | `/home-policy/<id>/changes` | List change logs |
| `GET` | `/home-policy/<id>/changes/<log_id>` | Single change log with full before/after state |
| `DELETE` | `/home-policy/<id>/changes/<log_id>` | Undo (latest-only) |
| `PATCH` | `/home-policy/<id>/changes/<log_id>/financials` | Patch premium/linkage fields on a log |
| `POST` | `/home-policy/<id>/transactions` | Record a financial-only log entry (no structural change) |

### Document endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/home-policy/change-letter-template/starter` | Download starter `.docx` template (no scope check — generic, non-policy-specific content) |
| `POST` | `/home-policy/<id>/changes/<log_id>/regenerate-letter` | Force-regenerate the change letter |

---

## Frontend

```
services/
  homePolicyApi.ts  — all Home Policy API functions + types (HomePolicy, HomePolicyDetail, HomePolicyEndorsement)

modules/home-policy/pages/
  HomePolicyListPage.vue          — list/search
  HomePolicyDetailPage.vue        — read-only detail view (Policy Information / Property / Coverage tabs + transaction history)
  HomePolicyNewBusinessPage.vue   — create a new quote
  HomePolicyAssetsPage.vue        — edit coverage (quote stage, no change log)
  HomePolicyChangePage.vue        — policy change flow (bound stage, creates a change log)

components/policies/
  PolicyInformationPanel.vue  — shared with Auto Policy; takes a `readonly` prop
                                 (true on both detail pages, false on all edit pages)
```

**Read-only enforcement:** `HomePolicyDetailPage.vue` is purely informational
outside of its two edit entry points ("Edit Assets" → `HomePolicyAssetsPage.vue`,
"Make a Change" → `HomePolicyChangePage.vue`). The embedded
`PolicyInformationPanel` is rendered with `readonly` on the detail page so its
inputs are disabled and its Save button hidden — edits only happen via the
dedicated edit pages, which render the same component without `readonly`.

---

## Key Workflows

**New business (quote flow):**
`HomePolicyNewBusinessPage` → `POST /home-policy/` → status `quote` →
`HomePolicyAssetsPage` to fill in `HomePolicyDetail` → `POST /home-policy/<id>/bind`
→ creates linked `PolicyTerm`, runs `PolicyLifecycleService.issue()`, status → `active`.

**Policy change (bound policy):**
`HomePolicyChangePage` → `POST /home-policy/<id>/changes/start` (snapshot) →
user edits coverage → `POST /home-policy/<id>/changes/bind` with the change and
versioned `policy_action` → coverage, Policy event, and log linkage commit in
one transaction. A failure rolls back all three; a stale Policy version returns
409 and does not apply the command twice. The change letter is generated after
commit via `HomeChangeDocumentService`; generation failure is returned as a
warning and does not make the successful policy change appear to have failed.
The separate `/changes/commit` endpoint remains for workflows that do not bind
a Policy action in the same request.

**Status mirroring:** Lifecycle actions on the linked `PolicyTerm`
(cancel/reinstate/renew) call `PolicyEventHandler._sync_home_policy_status()`
after every transition, mapping `PolicyTerm.policy_status` onto
`HomePolicy.policy_status`'s narrower `quote/active/cancelled/expired`
vocabulary — keeping the two records from drifting once bound.
