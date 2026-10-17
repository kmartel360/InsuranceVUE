# Auto Coverage API — Retired

The legacy Auto Coverage API (`AutoCoverage` model/table, one-to-one with
`Policy`, storing `drivers`/`vehicles`/`coverages`/`endorsements` as JSON
blobs) has been fully retired as of migration `20261016_005_drop_auto_coverage_table`.

All auto insurance policy data now lives in the **Auto Policy module**
(`AutoPolicy`, `AutoVehicle`, `AutoVehicleCoverage`, `AutoDriver`,
`AutoChangeLog` models; `app/api/auto_policy/*` blueprint;
`frontend-primevue/src/modules/auto-policy/`). See
`design_docs/auto_policy/AUTO_POLICY_MODULE_PLAN.md` and
`design_docs/auto_policy/AUTO_POLICY_DEAD_CODE_FINDINGS.md` for details.

Two small pieces of the old `app/api/auto_coverage.py` file were kept because
they have live callers unrelated to the legacy table:

- `GET /policies/<id>/auto-coverage` — now reads from the new module's
  `AutoVehicle` records (via `vehicles_for_policy()` in
  `app/utils/documents/field_resolver.py`) instead of the old JSON blob. Used
  by `GenerateDocumentDialog.vue` for document generation.
- `POST /auto-coverage/extract-pdf` — PDF extraction helper used by
  `ProspectPdfImportDialog.vue`; unrelated to the retired storage model.
