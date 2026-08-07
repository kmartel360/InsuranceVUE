# Organizations Module

The organizations module manages the three-level company hierarchy: **Brokerage → Branch → User**. It also houses the commission split configuration (brokerage-branch and user-level agreements) that feeds into the commissions calculation engine.

All write routes require admin authentication (`require_admin()`). Read routes require only a valid session token (enforced globally by `load_user_from_token`).

---

## Hierarchy

```
Brokerage  (top-level legal entity)
  └─ Branch  (office / cost center, self-referencing parent for sub-branches)
       └─ User  (writing agent or manager assigned to the branch)
```

A `Policy` also carries a `branch_id` directly — the branch where it was written. This is how branch performance metrics and commission routing work.

---

## Data Model

### Brokerage

**DB table:** `brokerages`

| Column | Type | Nullable | Default | Notes |
|---|---|---|---|---|
| `id` | `INTEGER PK` | NO | — | |
| `name` | `VARCHAR(255)` | NO | — | Indexed |
| `legal_name` | `VARCHAR(255)` | YES | NULL | |
| `tax_id` | `VARCHAR(50)` | YES | NULL | |
| `address_line1` | `VARCHAR(255)` | YES | NULL | |
| `address_line2` | `VARCHAR(255)` | YES | NULL | |
| `city` | `VARCHAR(100)` | YES | NULL | |
| `province` | `VARCHAR(2)` | YES | NULL | |
| `postal_code` | `VARCHAR(10)` | YES | NULL | |
| `country` | `VARCHAR(2)` | NO | `'CA'` | |
| `phone` | `VARCHAR(20)` | YES | NULL | |
| `email` | `VARCHAR(255)` | YES | NULL | |
| `website` | `VARCHAR(255)` | YES | NULL | |
| `logo_url` | `VARCHAR(500)` | YES | NULL | |
| `primary_color` | `VARCHAR(7)` | YES | NULL | Hex color for branding |
| `default_commission_structure_id` | `INTEGER FK→commission_structures` | YES | NULL | |
| `settings` | `JSON` | YES | NULL | Freeform brokerage config blob |
| `is_active` | `BOOLEAN` | NO | `True` | Indexed |
| `created_at` / `updated_at` | `DATETIME` | NO | `utcnow()` | |

**Relationships:** `branches` (1:M), `users` (1:M)

---

### Branch

**DB table:** `branches`

| Column | Type | Nullable | Default | Notes |
|---|---|---|---|---|
| `id` | `INTEGER PK` | NO | — | |
| `brokerage_id` | `INTEGER FK→brokerages` | NO | — | CASCADE delete. Indexed |
| `office_code` | `VARCHAR(20)` | NO | — | Unique index |
| `name` | `VARCHAR(255)` | NO | — | |
| `address1` / `address2` | `VARCHAR(255)` | YES | NULL | |
| `city` | `VARCHAR(100)` | YES | NULL | |
| `province` | `VARCHAR(2)` | YES | NULL | |
| `postal_code` | `VARCHAR(10)` | YES | NULL | |
| `phone` / `email` | `VARCHAR` | YES | NULL | |
| `manager_user_id` | `INTEGER FK→users` | YES | NULL | |
| `commission_structure_id` | `INTEGER FK→commission_structures` | YES | NULL | Branch-level default structure |
| `branch_type` | `VARCHAR(20)` | NO | `'standard'` | |
| `parent_branch_id` | `INTEGER FK→branches` | YES | NULL | Self-referencing (sub-branches) |
| `cost_center_code` | `VARCHAR(50)` | YES | NULL | |
| `region` | `VARCHAR(100)` | YES | NULL | |
| `separate_accounting` | `BOOLEAN` | NO | `False` | |
| `bank_account` | `VARCHAR(100)` | YES | NULL | |
| `operating_hours` | `JSON` | YES | NULL | |
| `target_monthly_revenue` | `NUMERIC(12,2)` | YES | NULL | Used for performance % display |
| `target_monthly_policies` | `INTEGER` | YES | NULL | |
| `is_active` | `BOOLEAN` | NO | `True` | Indexed |
| `created_at` / `updated_at` | `DATE` | NO | `date.today()` | |

**Relationships:** `users` (1:M), `policies` (1:M), `parent_branch` (self-ref)

**Deletion guards** (enforced at route level before `db.session.delete`):
- Cannot delete if branch has users → reassign first
- Cannot delete if branch has child branches → delete/reassign first
- Cannot delete if branch has linked policies → reassign/remove first

---

### BrokerageBranchAgreement

**DB table:** `brokerage_branch_agreements`

Defines what fraction of total commission goes to the brokerage (vs. the branch) per transaction type.

| Column | Type | Nullable | Notes |
|---|---|---|---|
| `id` | `INTEGER PK` | NO | |
| `brokerage_id` | `FK→brokerages` | NO | CASCADE. Indexed |
| `branch_id` | `FK→branches` | NO | CASCADE. Indexed |
| `transaction_type` | `VARCHAR(10)` | NO | `'NBS'`, `'RWL'`, etc. |
| `brokerage_percentage` | `NUMERIC(5,2)` | NO | e.g. 30.00 → brokerage keeps 30% |
| `effective_date` | `DATE` | YES | NULL = always effective |
| `end_date` | `DATE` | YES | NULL = currently active |
| `is_active` | `BOOLEAN` | NO | `True` |
| `notes` | `VARCHAR(512)` | YES | |
| `created_at` | `DATETIME` | NO | `utcnow()` |
| `created_by` | `FK→users` | YES | SET NULL on user delete |

**Computed property:** `branch_percentage` = `100 − brokerage_percentage`

**DELETE behavior:** Soft-delete only — sets `is_active = False`. Records are never hard-deleted.

---

### UserCommissionAgreement

**DB table:** `user_commission_agreements`

Defines what % of gross commission a specific writing agent earns per transaction type.

| Column | Type | Nullable | Notes |
|---|---|---|---|
| `id` | `INTEGER PK` | NO | |
| `branch_id` | `FK→branches` | NO | CASCADE. Indexed |
| `user_id` | `FK→users` | NO | CASCADE. Indexed |
| `transaction_type` | `VARCHAR(10)` | NO | `'NBS'`, `'RWL'`, etc. |
| `user_percentage` | `NUMERIC(5,2)` | NO | Agent's % of gross commission |
| `effective_date` | `DATE` | YES | |
| `end_date` | `DATE` | YES | NULL = currently active |
| `is_active` | `BOOLEAN` | NO | `True` |
| `notes` | `VARCHAR(512)` | YES | |
| `created_at` | `DATETIME` | NO | `utcnow()` |
| `created_by` | `FK→users` | YES | SET NULL on user delete |

**DELETE behavior:** Soft-delete only — sets `is_active = False`.

> **Relationship to CommissionCalculation:** These two agreement types (brokerage-branch + user) are the second and third tiers resolved by `CommissionCalculator`. All three tiers must exist or the calculation raises `CommissionCalculationError`. See [commissions.md](commissions.md).

---

## Backend

**Blueprints:**
- `organizations_bp` in `app/api/organizations.py` — url_prefix `/organizations`, registered on `api_bp`
- `users_extended_bp` in `app/api/users_extended.py` — url_prefix `/users`, registered on `api_bp`

**Auth rules:**
- All `POST / PUT / DELETE` routes: `require_admin()` — returns 403 if caller is not an admin
- All `GET` routes: any authenticated user (token required globally, no further check)

### Brokerage routes — `app/api/organizations.py`

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/organizations/brokerages` | any | List brokerages. Query: `is_active`, `search` |
| `POST` | `/api/organizations/brokerages` | admin | Create brokerage. Body: BrokerageSchema |
| `GET` | `/api/organizations/brokerages/<id>` | any | Detail + stats (branch count, user count) |
| `PUT` | `/api/organizations/brokerages/<id>` | admin | Partial update via BrokerageSchema |
| `DELETE` | `/api/organizations/brokerages/<id>` | admin | Hard delete (blocked if branches or users exist) |

### Branch routes — `app/api/organizations.py`

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/organizations/branches` | any | List branches. Query: `brokerage_id`, `is_active`, `search` |
| `POST` | `/api/organizations/branches` | admin | Create branch. Validates unique `office_code`. Body: BranchSchema |
| `GET` | `/api/organizations/branches/<id>` | any | Detail + stats + users + brokerage_agreements + user_agreements |
| `PUT` | `/api/organizations/branches/<id>` | admin | Partial update via BranchSchema |
| `DELETE` | `/api/organizations/branches/<id>` | admin | Hard delete (blocked if users, child branches, or policies exist) |
| `GET` | `/api/organizations/branches/<id>/performance` | any | Monthly metrics (policies, premium, commissions). Query: `year`, `month` |

### Brokerage-branch agreement routes

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/organizations/branches/<id>/agreements/brokerage` | any | List brokerage split agreements for branch. Query: `include_inactive` |
| `POST` | `/api/organizations/branches/<id>/agreements/brokerage` | admin | Create brokerage split agreement |
| `PUT` | `/api/organizations/branches/<id>/agreements/brokerage/<agr_id>` | admin | Update agreement |
| `DELETE` | `/api/organizations/branches/<id>/agreements/brokerage/<agr_id>` | admin | Soft-delete (sets `is_active=False`) |

### User commission agreement routes

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/organizations/branches/<id>/agreements/users` | any | List user commission agreements for branch. Query: `include_inactive` |
| `POST` | `/api/organizations/branches/<id>/agreements/users` | admin | Create user commission agreement |
| `PUT` | `/api/organizations/branches/<id>/agreements/users/<agr_id>` | admin | Update agreement |
| `DELETE` | `/api/organizations/branches/<id>/agreements/users/<agr_id>` | admin | Soft-delete |
| `GET` | `/api/organizations/users/<user_id>/commission-agreements` | any | All agreements for a user across all branches. Query: `include_inactive` |

### User-branch assignment routes

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/organizations/users/unassigned` | any | Active users with no `branch_id` |
| `POST` | `/api/organizations/branches/<id>/users/<user_id>/assign` | admin | Set `user.branch_id` + `user.brokerage_id` |
| `DELETE` | `/api/organizations/branches/<id>/users/<user_id>/remove` | admin | Null out `user.branch_id` + `user.brokerage_id` |

### Extended user routes — `app/api/users_extended.py`

| Method | Path | Auth | Description |
|---|---|---|---|
| `PUT` | `/api/users/<id>/organizational` | admin | Update employment/licensing/org fields (brokerage_id, branch_id, user_level, hire_date, license_number, etc.) |
| `GET` | `/api/users/<id>/commission-summary` | any | Commission totals for a period. Query: `period` (YYYY-MM) or `year` |
| `GET` | `/api/users/<id>/targets` | any | Performance vs monthly targets. Query: `year` |
| `GET` | `/api/users/<id>/branch-access` | any | Branch permission flags (can_manage_branches, can_view_all_clients, accessible_branch_ids) |
| `PUT` | `/api/users/<id>/branch-access` | admin | Update accessible_branch_ids and can_view_all_clients |
| `GET` | `/api/users/by-branch/<branch_id>` | any | Users in a branch. Query: `is_active`, `user_level` |

---

## Frontend

**Service:** `frontend-primevue/src/services/organizationsApi.ts`

Exports three API objects:

```typescript
// Brokerages
brokeragesApi.list(params?)                    // GET /api/organizations/brokerages
brokeragesApi.create(data)                     // POST /api/organizations/brokerages
brokeragesApi.update(id, data)                 // PUT /api/organizations/brokerages/<id>
brokeragesApi.remove(id)                       // DELETE /api/organizations/brokerages/<id>

// Branches
branchesApi.list(params?)                      // GET /api/organizations/branches
branchesApi.get(id)                            // GET /api/organizations/branches/<id>
branchesApi.create(data)                       // POST /api/organizations/branches
branchesApi.update(id, data)                   // PUT /api/organizations/branches/<id>
branchesApi.remove(id)                         // DELETE /api/organizations/branches/<id>
branchesApi.createBrokerageAgreement(branchId, data)
branchesApi.updateBrokerageAgreement(branchId, agrId, data)
branchesApi.deleteBrokerageAgreement(branchId, agrId)
branchesApi.createUserAgreement(branchId, data)
branchesApi.updateUserAgreement(branchId, agrId, data)
branchesApi.deleteUserAgreement(branchId, agrId)
branchesApi.getUnassignedUsers()               // GET /api/organizations/users/unassigned
branchesApi.assignUser(branchId, userId)       // POST …/users/<id>/assign
branchesApi.removeUser(branchId, userId)       // DELETE …/users/<id>/remove

// User agreements (cross-branch view)
userAgreementsApi.getUserCommissionAgreements(userId, allBranches?)
```

Also exports `lobApi` — CRUD for `LineOfBusiness` (used in `LineOfBusinessPage.vue`).

**Pages (all under `frontend-primevue/src/pages/admin/`):**

| Page | Purpose |
|---|---|
| `BrokeragesPage.vue` | List, create, edit, delete brokerages |
| `BranchesPage.vue` | List all branches; filter by brokerage; create/delete |
| `BranchDetailPage.vue` | Single branch: edit metadata, manage brokerage agreements, assign/remove users, manage user commission agreements |
| `UserFormPage.vue` | User create/edit; populates brokerage/branch dropdowns; fetches and manages user commission agreements |
| `UserManagementPage.vue` | User list filtered by brokerage/branch |
| `LineOfBusinessPage.vue` | LOB CRUD (separate concern, same service file) |

---

## Key Workflows

### Creating an org hierarchy from scratch

1. Create a `Brokerage` (`POST /api/organizations/brokerages`)
2. Create one or more `Branch` records under it (`POST /api/organizations/branches`, set `brokerage_id`)
3. Assign users to their branches (`POST /api/organizations/branches/<id>/users/<user_id>/assign`)
4. Create brokerage-branch commission split agreements (`POST /api/organizations/branches/<id>/agreements/brokerage`)
5. Create individual user commission agreements (`POST /api/organizations/branches/<id>/agreements/users`)

Once steps 4 and 5 are complete for a given transaction type, `CommissionCalculator` can resolve all three tiers and produce commission calculations for policy events on policies written by those users.

### Commission agreement precedence

Multiple agreements can exist per branch per transaction type (e.g. different rates for different effective date ranges). The commission calculator picks the active agreement matching the event date — `is_active=True` and `effective_date ≤ event_date ≤ end_date` (or `end_date IS NULL`). If multiple match, the one with the most recent `effective_date` wins.

---

## Known Gaps

| Gap | Severity | Notes |
|---|---|---|
| `GET /api/organizations/brokerages` does not return branches inline — requires a separate `GET /branches?brokerage_id=X` call | Low | Current frontend pattern handles this fine |
| No route to get a brokerage's commission performance in aggregate (only per-branch) | Low | Could be added when brokerage-level reporting is needed |
| `PUT /api/users/<id>/organizational` uses raw `setattr()` loop rather than Marshmallow schema | Medium | Works correctly now that the route is admin-only, but a schema would add explicit field validation and prevent future regressions |
| Google Calendar OAuth tokens (`google_calendar_access_token`, `google_calendar_refresh_token`) stored as plaintext TEXT columns on the User model | Low | Tokens are short-lived; DB access is already privileged. Encrypt if compliance requires it |
