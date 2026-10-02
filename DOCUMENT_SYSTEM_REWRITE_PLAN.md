# Document Template System Rewrite — Implementation Plan

Decisions locked in from `DOCUMENT_SYSTEM_REVIEW.md`'s open questions:

1. **`template_purpose`**: only one value needed right now — `policy_change_letter`.
   Auto's existing "liability slip" style templates (fill-in-the-blank, and the
   vehicle-picker variant) are already well served by System 1's existing
   `requires_policy` / vehicle-picker (`auto_vehicle_selected_N`) mechanism — no new
   purpose values needed for those.
2. **One shared, LOB-agnostic change-letter template** — same letterhead, same
   `changes_body` mechanism, usable for Auto, Home, and any future LOB. Not one
   template per LOB.
3. **Programmatic (no-template) fallback is removed entirely.** A template must
   always be configured for change letters going forward.
4. **Doc Wizard is deleted completely** — model, migration, backend, frontend, router,
   sidebar link.
5. **No data migration concerns** — all 13 existing `DocumentTemplate` rows will be
   manually re-uploaded/reconfigured by the user after the rework. Schema changes
   can freely drop/reshape columns without a backfill step.
6. **Full admin UX rework included** — merge upload + field-mapping into one
   continuous flow as part of this same effort.

---

## Stage 1 — Delete Doc Wizard (System 4) ✅ COMPLETE

- `models.py`: remove `DocWizardTemplate` class.
- Migration: drop `doc_wizard_templates` table.
- Remove `app/api/doc_wizard.py`; unregister `doc_wizard_bp` in `app/api/__init__.py`.
- Remove `app/services/doc_wizard/` (generator file).
- Remove frontend: `frontend-primevue/src/modules/doc-wizard/` (3 pages + router.ts),
  `frontend-primevue/src/services/docWizardApi.ts`.
- Remove doc-wizard route import/spread in `frontend-primevue/src/router/index.ts`.
- Remove sidebar link in `frontend-primevue/src/components/layout/AppSidebar.vue`.
- Remove unused storage dirs (`instance/doc_wizard_templates/`,
  `instance/doc_wizard_generated/`) if empty.
- Verify: Flask app loads + routes list no longer shows `/doc-wizard/*`;
  `pnpm run type-check` clean; no dangling imports.

## Stage 2 — Schema rework on `DocumentTemplate` ✅ COMPLETE

- `models.py` `DocumentTemplate`:
  - `field_mappings`: `db.Text` → `db.JSON` (native dict, not a JSON-encoded string).
  - Remove `custom_fields` column entirely — custom field defs live only inside
    `field_mappings['custom_fields']` (single source of truth, fixes the
    stale-data bug from the review).
  - Add `template_purpose = db.Column(db.String(50), nullable=True, index=True)`.
- Migration: since no data needs to survive, this can be a straightforward
  drop-and-recreate of the affected columns (confirm with user before wiping the
  13 existing rows — likely just delete all existing `DocumentTemplate` +
  `DocumentGenerationLog` rows in the migration, or let the user re-upload over/
  replace them manually; either is fine since they'll be redone).
- Update every backend read/write site to use native dict/list instead of
  `json.dumps`/`json.loads`:
  - `app/api/template.py` (list/upload/update_field_mappings/get-single routes)
  - `app/utils/documents/template_service.py` (`save_template`, `build_context`,
    the custom-fields-reading block)
  - `app/utils/documents/field_resolver.py` if it touches these fields directly
    (verify)
- Update frontend `templateApi.ts` types/parsing if any manual JSON parsing of
  `field_mappings` exists (verify — likely none, since axios already returns
  parsed JSON from the JSON HTTP response; it's only the *backend's* DB storage
  that was double-encoded).
- Verify: upload a fresh template, configure mappings, generate — full round trip
  works with the new native JSON columns.

## Stage 3 — Merge Auto/Home change letters into System 1 ✅ COMPLETE

- Add a subdoc extension point to `TemplateService.generate_document()`: an
  optional parameter (e.g. `extra_context_builder: Callable[[DocxTemplate], dict]`)
  invoked after the `DocxTemplate` is constructed but before `render()`, so callers
  can create `doc.new_subdoc()`-based rich-content variables (like `changes_body`)
  and merge them into the context. PDF-form path unaffected (docx-only feature).
- Rewrite `AutoChangeDocumentService`:
  - `_find_template()` → query `DocumentTemplate.query.filter_by(template_purpose='policy_change_letter', is_active=True)` instead of `category.ilike('%policy change%')`.
  - Remove `_build_letter_programmatic` and the entire no-template fallback branch;
    raise a clear actionable error if no template is configured.
  - Remove `_replace_scalar_placeholders` + `_inject_changes_body` (the manual
    blank-`Document()` + raw-XML-copy hack) — scalars (`to_insurer`, `from_broker`,
    `policy_number`, `named_insured`, `effective_date`, `notes`) become normal
    Jinja2 `{{var}}` tags rendered by docxtpl; `changes_body` becomes a
    `{{p changes_body}}` subdoc tag built via the new extension point.
  - `_build_changes_content`'s actual paragraph-building logic is kept almost as-is,
    just targets a subdoc obtained from `doc.new_subdoc()` instead of a bare
    `Document()`.
  - `generate()` becomes a thin wrapper that resolves the template, builds the
    scalar context + subdoc, and calls `TemplateService.generate_document()` (or a
    shared internal helper) so change letters automatically get
    `DocumentGenerationLog` entries, consistent filename/storage conventions, and
    PDF conversion — instead of reimplementing all of it.
- One shared template (not per-LOB): the existing `{{changes_body}}` design already
  only needs the letterhead scalars above — no Auto-specific or Home-specific
  fields in the template itself. `HomePolicyStateService`'s future change-letter
  generation (not yet built) will reuse the exact same template via the same
  `template_purpose` lookup — no separate Home letter template needed.
- Verify: generate a real Auto change letter end-to-end against the current dev
  data (there's already 1 `AutoChangeLog` with a `change_document_id` — can
  regenerate it) and confirm visual output (headers/bold/indentation) matches the
  old hand-rolled version.

## Stage 4 — Admin UX rework: single-flow upload + field mapping ✅ COMPLETE

- Merge `TemplateUploadDialog.vue` + `FieldMappingDialog.vue` into one continuous
  page/stepper: upload file → extracted variables shown immediately → map each
  inline (database field or custom field) → optional "test generate" against a
  real client/policy → save.
- Block save while any extracted variable is unmapped (escape hatch: explicit
  "leave unmapped" marker per variable, rather than silently allowing it).
- Exact page layout to be designed when this stage starts (not pre-designed here).

## Stage 5 — Guard-rail: automated field-coverage test ✅ COMPLETE

- Add a backend test that walks every model in `FieldResolver.TABLE_MODEL_MAP`,
  diffs its actual SQLAlchemy columns against `get_table_fields()` + the
  blocklist, and fails if a column falls through unaccounted for. Prevents the
  "silently missing field" bug class from recurring without a live incident.

---

## Explicit non-goals (unchanged)

- Commercial Application wizard (System 2) — not touched.
- Document storage path conventions (`docs/clientdocuments/...`) — not changed.
