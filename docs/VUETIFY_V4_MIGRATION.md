# Vuetify 3 → 4 Migration Plan

Starting version: `vuetify@3.7.5`
Target version: `vuetify@^4.0.0`

Scan date: 2026-03-16

---

## Phase 1 — Install + Compat Shims ✅ IN PROGRESS

Goal: upgrade the package without breaking anything. Add compat shims for major
visual/layout regressions so the app renders correctly while the code-level fixes
are applied in later phases.

- [ ] Install `vuetify@^4.0.0` + `vite-plugin-vuetify@^3.0.0`
- [ ] Restore v3 breakpoints in `createVuetify()` (md/lg/xl/xxl thresholds)
- [ ] Restore VBtn uppercase globally via `defaults.VBtn.class = 'text-uppercase'`
- [ ] Declare CSS layer order in global SCSS entry point
- [ ] Verify dev server starts with no console errors
- [ ] Verify production build passes (`npm run build`)

---

## Phase 2 — VRow: `dense` prop (26 instances)

Fix: `<VRow dense>` → `<VRow density="compact">`
Dynamic: `:dense="condition"` → `:density="condition ? 'compact' : 'default'"`

- [ ] `src/components/DynamicForm.vue` — line 3 (dynamic `:dense`)
- [ ] `src/components/DocumentUploadDialog.vue` — line 328
- [ ] `src/components/ImportDocumentsDialog.vue` — line 324
- [ ] `src/components/auto-coverage/VehiclesSection.vue` — lines 55, 95, 165, 190, 634, 686
- [ ] `src/components/auto-coverage/DriversSection.vue` — line 63
- [ ] `src/views/commercial-applications/steps/Step7Coverage.vue` — line 1859
- [ ] `src/views/admin/billing/StatementDetail.vue` — line 356
- [ ] `src/views/admin/organizations/BranchDetails.vue` — lines 472, 517
- [ ] `src/views/pages/budget.vue` — line 428
- [ ] `src/views/pages/analytics/book-of-business.vue` — lines 224, 272
- [ ] `src/views/pages/clients.vue` — lines 708, 760
- [ ] `src/views/pages/admin/UserForm.vue` — line 553
- [ ] `src/views/pages/policies/[policyId]/auto-coverage.vue` — line 108

---

## Phase 3 — VRow: `align` prop (16 instances)

Fix: `<VRow align="center">` → `<VRow class="align-center">`

- [ ] `src/views/commercial-applications/steps/Step7Coverage.vue` — lines 178, 242, 295, 318, 341, 364, 417, 464, 511, 559, 602, 658
- [ ] `src/views/admin/billing/Statements.vue` — line 250
- [ ] `src/views/admin/billing/StatementDetail.vue` — line 333
- [ ] `src/views/admin/organizations/LineOfBusinessList.vue` — line 169
- [ ] `src/views/pages/admin/document-categories.vue` — line 303

---

## Phase 4 — VSelect/VAutocomplete `#item` slot: `item.raw.x` → `item.x`

In v4, `item` in `#item` slot = `internalItem.raw` directly. So `item.raw.x` → `item.x`.

- [ ] `src/components/ActivityDialog.vue` — slot line 415; `.raw` at 409, 419
- [ ] `src/components/ActivityFieldsSection.vue` — slot lines 102, 136; `.raw` at 96, 106, 130, 140
- [ ] `src/components/DocumentMergeDialog.vue` — slot line 104; `.raw` at 106, 108, 109
- [ ] `src/components/TemplateUploadDialog.vue` — slot line 409; `.raw` at 412
- [ ] `src/components/GenerateDocumentDialog.vue` — slot lines 911, 933; `.raw` at 914, 937
- [ ] `src/views/admin/template-management/application-types.vue` — slot line 225; `.raw` at 230, 232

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
