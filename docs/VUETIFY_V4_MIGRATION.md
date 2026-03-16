# Vuetify 3 → 4 Migration Plan

Starting version: `vuetify@3.7.5`
Target version: `vuetify@^4.0.0`

Scan date: 2026-03-16

---

## Phase 1 — Install + Compat Shims ✅ COMPLETE (commit d5e6f4e)

Goal: upgrade the package without breaking anything. Add compat shims for major
visual/layout regressions so the app renders correctly while the code-level fixes
are applied in later phases.

- [x] Install `vuetify@4.0.2` + `sass@1.98.0`
- [x] Restore v3 breakpoints in `createVuetify()` (md/lg/xl/xxl thresholds)
- [x] Restore VBtn uppercase globally via `defaults.VBtn.class = 'text-uppercase'`
- [x] Fix `item.raw.x` → `item.x` in VSelect `#item` slots (TS broke build) — 6 files
- [x] Fix `hexToRgb` type in AnalyticsWeeklyOverview
- [x] Fix `order-lg` prop on VCol in CardBasic (removed in v4, use `:style`)
- [x] Remove shadow SCSS variables from Materio template (v4 removed them)
- [x] Reorder `@core/scss/base/_index.scss` to fix sass `@forward with` ordering
- [x] Force SCSS syntax for virtual `.sass` files (Vuetify 4 bug workaround)
- [x] Production build passes ✅ (16.32s)

---

## Phase 2 — VRow: `dense` prop ✅ COMPLETE (commit 8d9f3b1)

Fix: `<VRow dense>` → `<VRow density="compact">`
Dynamic: `:dense="condition"` → `:density="condition ? 'compact' : 'default'"`

- [x] `src/components/DynamicForm.vue` — dynamic `:dense`
- [x] `src/components/DocumentUploadDialog.vue`
- [x] `src/components/ImportDocumentsDialog.vue`
- [x] `src/components/auto-coverage/VehiclesSection.vue` — 6 instances
- [x] `src/components/auto-coverage/DriversSection.vue`
- [x] `src/views/commercial-applications/steps/Step7Coverage.vue`
- [x] `src/views/admin/billing/StatementDetail.vue`
- [x] `src/views/admin/organizations/BranchDetails.vue` — 2 instances
- [x] `src/views/pages/budget.vue`
- [x] `src/views/pages/analytics/book-of-business.vue` — 2 instances
- [x] `src/views/pages/clients.vue` — 2 instances
- [x] `src/views/pages/admin/UserForm.vue`
- [x] `src/views/pages/policies/[policyId]/auto-coverage.vue`

---

## Phase 3 — VRow: `align` prop ✅ COMPLETE (commit 8d9f3b1)

Fix: `<VRow align="center">` → `<VRow class="align-center">`

- [x] `src/views/commercial-applications/steps/Step7Coverage.vue` — 12 instances
- [x] `src/views/admin/billing/Statements.vue`
- [x] `src/views/admin/billing/StatementDetail.vue`
- [x] `src/views/admin/organizations/LineOfBusinessList.vue`
- [x] `src/views/admin/organizations/BranchDetails.vue`
- [x] `src/views/pages/admin/document-categories.vue`

---

## Phase 4 — VSelect/VAutocomplete `#item` slot: `item.raw.x` → `item.x` ✅ COMPLETE (Phase 1)

Fixed during Phase 1 (build was broken). All 6 files had `.raw` removed.

---

## Phase 5 — Typography classes (MD2 → MD3)

Use `npx vuetify-codemods` to automate, then review output.

| Old | New |
|---|---|
| `text-h1` – `text-h3` | `text-display-large/medium/small` |
| `text-h4` – `text-h6` | `text-headline-large/medium/small` |
| `text-body-1`, `text-subtitle-1` | `text-body-large` |
| `text-body-2` | `text-body-medium` |
| `text-caption` | `text-body-small` |
| `text-subtitle-2` | `text-label-large` |
| `text-overline` | `text-label-small` |

- [ ] Run `npx vuetify-codemods` in `frontend-new/`
- [ ] Review changed files and confirm visuals match
- [ ] Update any typography in SCSS files not covered by codemods

---

## Phase 6 — CSS / SCSS cleanup

- [ ] Review CSS reset regression — add selective resets for `h1-h6`, `ul/ol` if needed
- [ ] Review container max-width changes (md: 900→700px, lg: 1200→1000px)
- [ ] Review `rgba(var(--v-theme-*), N)` usages if theme transparency is ever added
- [ ] Remove any v3-compat shims added in Phase 1 that are no longer needed

---

## Already OK ✅

- `defaultTheme: 'light'` already set in `src/plugins/vuetify/index.ts`
- No `multi-line` prop on VSnackbar
- No `elevation-N` (N > 5) usage
- No `fill-height` + VContainer combos
- No `.offset-N` CSS classes
- No VForm `isValid.value` in slot templates
