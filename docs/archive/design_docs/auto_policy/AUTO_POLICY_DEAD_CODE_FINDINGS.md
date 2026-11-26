# Auto Coverage / Auto Policy — Dead Code Findings

Started: 2026-10-16 · Triggered by discovering `Account.is_test_auto_account`
was fully orphaned (see `../accounts/ACCOUNTS_MODULE_AUDIT.md` finding #4) —
prompted a deeper dead-code pass across both auto-insurance systems in this
codebase, front and back.

**Scope reviewed:** `app/api/auto_coverage.py` (legacy system, full file),
`app/api/auto_policy/*` (new module — `policies.py`, `vehicles.py`,
`drivers.py`, `changes.py`, `documents.py`), `models.py` (`AutoCoverage` vs.
`AutoPolicy`/`AutoVehicle`/`AutoVehicleCoverage`/`AutoDriver`/`AutoChangeLog`),
`frontend-primevue/src/router/index.ts`, `frontend-primevue/src/modules/auto-policy/*`,
`AutoCoveragePage.vue`, `ClientAutoPoliciesTab.vue`, `GenerateDocumentDialog.vue`,
`accountsApi.ts`/`autoApi.ts`/`coverageApi.ts`.

---

## Two parallel systems — what's actually live

| System | Status |
|---|---|
| **New module** (`modules/auto-policy/*`, `AutoPolicy`/`AutoVehicle`/`AutoVehicleCoverage`/`AutoDriver`/`AutoChangeLog`) | ✅ Live — routed (`frontend-primevue/src/modules/auto-policy/router.ts`), reached via `ClientAutoPoliciesTab.vue` on Account Detail, and the versioned `/changes/*` commit flow is actively used. |
| **Legacy system** (`app/api/auto_coverage.py`, `models.AutoCoverage`) | ⚠️ Mostly dead, one live path remains | The `AutoCoveragePage.vue` route (`policies/:policyId/auto-coverage`) is defined but **unreachable** — no component links to it. The backend GET route is still legitimately called by `GenerateDocumentDialog.vue` as a fallback for policies not yet migrated to `AutoPolicy` (`convert_legacy_policy()` migrates on-demand, not guaranteed complete for every policy). `AutoCoverage.coverages`/`.endorsements` JSON columns are already commented `# DEPRECATED columns kept until confirmed empty in production`. |

`ClientAutoPoliciesTab.vue` (despite living under `components/accounts/`,
the old system's naming convention) is **not** part of the legacy system —
it calls the new module's `autoApi.ts` and is actively used.

## Findings

| # | Severity | Location | Issue |
|---|---|---|---|
| 1 | ✅ **Fixed** | `models.py` `Account.is_test_auto_account`, `app/api/account.py` `toggle_test_auto()`, `accountsApi.ts` `toggleTestAutoAccount()` | Confirmed fully orphaned — removed. See `../accounts/ACCOUNTS_MODULE_AUDIT.md` finding #4. |
| 2 | ✅ **Fixed** | `frontend-primevue/src/router/index.ts` (`auto-coverage` route), `AutoCoveragePage.vue` | Route and page were unreachable from any in-app navigation/link — deleted both. Superseded by finding #6 below (the whole legacy model is now gone, not just this page). |
| 3 | ✅ **Fixed** | `app/api/auto_policy/vehicles.py` (`list_vehicles`, `update_vehicle`, `remove_vehicle`), `drivers.py` (`list_drivers`, `update_driver`, `remove_driver`), `policies.py` (`delete_policy`) | 7 individual CRUD routes with no frontend caller anywhere — removed, compile-verified, full test suite green. |
| 4 | ✅ **Fixed** | `app/api/auto_coverage.py` | Stray leftover comment `## Triggger Build` removed as part of the file's full-retirement rewrite (finding #6). |
| 5 | Info (unrelated, found in passing) | `docs/modules/template_field_catalog.md` item 1 | Already notes `auto_coverage` should be removed from `get_available_tables()` in the document-template field picker — "always 0 fields". Independent confirmation that the legacy table/UI combo is considered dead elsewhere in the codebase. Doc updated to reflect the model is now actually gone. |
| 6 | ✅ **Fixed** — full retirement | `models.py` (`AutoCoverage`, `Policy.auto_coverage`, `Policy.has_auto_coverage`), `app/api/schemas.py` (`AutoCoverageSchema`, `PolicySchema.has_auto_coverage`), `app/api/auto_coverage.py`, `app/utils/documents/field_resolver.py`, `app/services/policy/policy_lifecycle_service.py`, `app/services/auto_policy/legacy_migration_service.py`, migration `20261016_005` | Investigation found the model was **not** purely dead: it was actively written during policy renewal (`policy_lifecycle_service.py`) and read as a document-generation fallback (`field_resolver.py`'s `vehicles_for_policy()`). Of 17 `AutoCoverage` rows in dev, 14 already had a migrated `AutoPolicy` link; 3 policies (policy_id 516, 659, 660) did not. **User explicitly authorized full deletion** of all legacy data, including the 3 un-migrated policies' vehicle data, rather than writing a bulk-migration script for such a small volume. The model, schema, routes, renewal-copy logic, and legacy-read fallback were all removed, and the `auto_coverage` table was dropped via migration `20261016_005_drop_auto_coverage_table`. The two still-live pieces of `auto_coverage.py` (`GET /policies/<id>/auto-coverage`, now reading purely from the new module; and `POST /auto-coverage/extract-pdf`, PDF import, unrelated to the retired table) were preserved. |

## Not dead (confirmed, ruled out during this pass)

- `ClientAutoPoliciesTab.vue` — live, part of the new module, not the legacy one.
- No duplicate "add vehicle"/"add driver" logic between the two systems — the legacy system never had structured vehicle/driver CRUD (flat JSON blob only), so there's no true overlap to de-duplicate.
- No TODO/FIXME/HACK comments found in either system.
- Old `DriversSection.vue`/`DriverMemberDiffPanel.vue` components (suspected legacy UI) no longer exist — already deleted in the prior Member/Driver Unification work.

## Status

| Item | Status |
|---|---|
| `is_test_auto_account` full removal (Finding #1) | ✅ Done — migration `20261016_004`, full test suite (24 passed) + `pnpm run type-check` clean |
| Findings #2, #3, #4 (route/page deletion, orphaned CRUD routes, stray comment) | ✅ Done |
| Finding #6 — full `AutoCoverage` model/table retirement | ✅ Done — migration `20261016_005` applied against dev DB; all code references removed; full backend test suite (24 passed), app factory boot check, and frontend `pnpm run type-check` all green. 3 un-migrated policies' legacy vehicle data permanently discarded per explicit user authorization. |

