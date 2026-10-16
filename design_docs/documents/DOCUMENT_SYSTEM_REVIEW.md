# Document Template & Generation System — Review & Improvement Proposal

**Status: REVIEW ONLY — no implementation until this is reviewed and a plan is explicitly approved.**

Scope (per discussion): **System 1 (Client Document Templates) + System 3 (Auto/Home
Change Letters)**, combined into one architecture. The Commercial Application wizard
(System 2) is explicitly **out of scope — do not touch**. Doc Wizard (System 4) is
covered separately below since its fate needs a decision.

---

## 1. Current state — four independent systems

The codebase has **four separate "upload a template → map variables → fill it in"
implementations**, each with its own data model, its own field/variable schema shape,
and (mostly) its own rendering engine:

| # | System | Model | Rendering engine | Live usage |
|---|---|---|---|---|
| 1 | Client Document Templates | `DocumentTemplate` | docxtpl (Jinja2) / pdftk (AcroForm) | **13 active templates, 64 generations** — the real workhorse |
| 2 | Commercial App wizard | `CommAppDocumentTemplate` + `FormComponent` + `ApplicationType` | raw python-docx scalar replace (`CommercialApplicationGenerator`) | 3 templates, 57 reusable form components — **out of scope** |
| 3 | Auto/Home change letters | borrows `DocumentTemplate` by category-name string match | hand-rolled OOXML paragraph/run surgery (`AutoChangeDocumentService`) | 1 generated so far (new this session) |
| 4 | Doc Wizard | `DocWizardTemplate` | separate generator, no DB field mapping | **0 templates ever created** — fully wired into the sidebar, unused |

This document proposes merging **#3 into #1** and recommends a decision on **#4**.

---

## 2. Concrete problems found (with evidence)

### 2.1 Confirmed data-consistency bug: duplicated custom-field storage

`DocumentTemplate` stores "custom fields" **twice**:

- `field_mappings` (TEXT column, JSON-encoded) — contains `database_fields`,
  `custom_fields`, `extracted_variables`. This is what the admin UI
  (`FieldMappingDialog.vue`) reads/writes.
- `custom_fields` (a **separate** TEXT column) — this is what generation actually
  reads field *definitions* from (name, type, default value) —
  [template_service.py:371](app/utils/documents/template_service.py).

[template.py's `update_field_mappings`](app/api/template.py) writes both:

```python
template.field_mappings = json.dumps({'database_fields': ..., 'custom_fields': data['custom_fields'], ...})
if data['custom_fields']:
    template.custom_fields = json.dumps({'fields': data['custom_fields']})
```

**The bug**: if you delete all custom fields in the admin UI (`data['custom_fields']`
is `[]`, which is falsy), `field_mappings.custom_fields` is correctly reset to `[]`,
but the separate `template.custom_fields` column is **never updated** — it's left
with the old stale field list, and since **generation reads from that stale
column**, deleted custom fields keep silently reappearing in generated documents.

This is exactly the same *class* of bug as the Auto/Home serializer field-drop bugs
found earlier this session (two independent copies of the same data silently
drifting apart) — except here it's drift in the *opposite* direction (stale data
persisting instead of being dropped).

### 2.2 JSON-as-TEXT columns throughout

`field_mappings` and `custom_fields` are `db.Text` columns holding manually
`json.dumps()`/`json.loads()`'d strings, not native `db.JSON` columns. This:
- Loses any DB-level validation/querying ability.
- Requires defensive `try/except json.JSONDecodeError` scattered through the
  codebase instead of the ORM handling serialization.
- Is inconsistent with every model built this session (`HomePolicyChangeLog`,
  `AutoChangeLog`) which correctly use native `db.JSON`.

### 2.3 System 3 duplicates System 1's entire storage/audit/filing pipeline

`AutoChangeDocumentService.generate()` ([change_doc_service.py](app/services/auto_policy/change_doc_service.py))
re-implements, from scratch, every piece of plumbing that `TemplateService.generate_document()`
already has:
- Resolving the destination folder (`FileStorageService.build_client_directory_path`
  vs. `TemplateService`'s own path logic)
- UUID/timestamp filename generation
- DOCX → PDF conversion
- `Document` record creation
- *(notably, it does **not** create a `DocumentGenerationLog` entry — change letters
  are invisible to the generation audit trail that every other template-based
  document gets)*

It also finds its template via a **fragile string match**:
```python
models.DocumentTemplate.query.filter(
    models.DocumentTemplate.category.ilike("%policy change%")
)
```
— category is a free-text admin-editable field with no constraint preventing two
templates from matching, or none matching (silently falling back to a ~400-line
programmatic letter builder with no way for an admin to see/edit its content).

### 2.4 The `{{changes_body}}` marker is solving a problem docxtpl already solves

The dynamic, richly-formatted "what changed" content (bold section headers,
indentation, dividers — built in `_build_changes_content`, ~200 lines of manual
`python-docx` paragraph construction) is spliced into the template via:
1. Find a paragraph containing the literal text `{{changes_body}}`.
2. Build the dynamic content into a **throwaway blank `Document()`**.
3. Manually walk its raw XML elements and `copy.deepcopy()` them into the real
   document at the marker's position, then delete the marker paragraph.

This is real, working code, but it's solving a problem **docxtpl already has a
first-class feature for**: `DocxTemplate.new_subdoc()` lets you build a
python-docx-like sub-document and insert it at a normal Jinja2 tag
(`{{p changes_body}}`) — no manual XML surgery needed. The ~80 lines of
`_inject_changes_body` + the blank-document throwaway hack would be deleted
entirely; `_build_changes_content`'s actual content-building logic (which is fine)
would just target a subdoc instead of a bare `Document()`.

### 2.5 Admin UX friction (your reported pain point, confirmed in code)

Uploading and configuring a template is a **two-stage, two-dialog process**:
`TemplateUploadDialog.vue` (upload + metadata) → close → reopen
`FieldMappingDialog.vue` separately to map variables. There's no:
- Single continuous flow from upload → map → test-generate.
- "Test generate with sample data" button before saving mappings — the only way
  to find out a mapping is wrong is to actually generate a real document against a
  real client/policy.
- Validation that *every* extracted `{{variable}}` has a mapping before saving
  (unmapped variables are flagged in the UI but saving isn't blocked).

### 2.6 No systematic guard against "silently missing field" bugs

`FieldResolver`'s ORM field list (`get_table_fields`) and its blocklist
(`_ORM_FIELD_BLOCKLIST`) are maintained by hand, same as the Auto/Home serializers
that had field-drop bugs fixed earlier this session. There is no automated test
asserting "every column on `Policy`/`Account`/etc. is either in the picker or
deliberately blocklisted" — new columns added to those models silently never
appear as mappable template fields until someone notices and adds them by hand.

### 2.7 Doc Wizard (System 4) is unused dead weight

Zero templates ever created, despite:
- Its own model (`DocWizardTemplate`), own storage dirs, own generator file
  (`app/services/doc_wizard/doc_wizard_generator.py`), own 3-page frontend module
  (list/editor/runner), own router entries, own sidebar link.
- A field/wizard schema shape (`wizard_config.steps[].fields[]`) that's a *third*
  distinct schema, different from both System 1's `field_mappings` and System 2's
  `FormComponent.field_schema`.
- Strictly fewer capabilities than System 1: no DB field auto-mapping, no
  client/policy linkage, no audit trail, no `Document` record (just a raw file
  download) — it's a **subset** of what System 1 does, not a complementary tool.

**Recommendation: delete it.** There's no migration concern (zero rows), and
keeping an unused, confusing "fourth way to do the same thing" visible in the admin
sidebar directly contradicts the "too many places for the same task" complaint.

---

## 3. Proposed target architecture

One system, `DocumentTemplate`, extended to cover both plain client documents and
code-driven "structured" documents (change letters, and any future equivalent for
other LOBs), with one rendering pipeline.

### 3.1 Schema changes

- `field_mappings`, `custom_fields` → convert `TEXT` → native `db.JSON` columns.
  Eliminates the stale-data bug in §2.1 by construction (single JSON write path,
  no more manually-synced duplicate columns) — **`custom_fields` as a separate
  column is deleted entirely**; everything lives under `field_mappings`.
- New field: `template_purpose` (nullable string enum, e.g. `'policy_change_letter'`)
  — an explicit, admin-set hook replacing the `category.ilike('%policy change%')`
  string-sniffing. Code paths that need to "find the template for X" query this
  field directly instead of pattern-matching free-text category names. Category
  remains purely a display/organization grouping, decoupled from behavior.
- New field: `supports_subdoc_vars` or simply document in the field-mapping UI
  which extracted variables are "rich content" (subdoc) vs. plain scalar — needed
  so `TemplateService.build_context()` knows to pass a `RichText`/subdoc object
  for a variable like `changes_body` instead of a plain string.

### 3.2 Rendering changes

- Replace `AutoChangeDocumentService._inject_changes_body` / the blank-`Document()` +
  raw-XML-copy hack with `DocxTemplate.new_subdoc()`. `_build_changes_content`'s
  logic is kept almost as-is, just targets the subdoc.
- `AutoChangeDocumentService.generate()` (and any future per-LOB equivalent) becomes
  a thin wrapper: resolve the `template_purpose='policy_change_letter'` template,
  build a `{..., "changes_body": subdoc}` context, and call
  `TemplateService.generate_document()` directly — so it automatically gets
  `DocumentGenerationLog` entries, consistent filename/storage conventions, and
  PDF conversion for free, instead of re-implementing all of it.
- The ~400-line "programmatic fallback" path (used when no template is configured)
  can likely be deleted once there's always a real, admin-editable template
  registered via `template_purpose` — removing an entire second code path that has
  to be kept in sync with the template-based one.

### 3.3 Admin UX changes

- Merge upload + field-mapping into a single page/stepper (upload → auto-extracted
  variables shown immediately → map each inline → optional "test generate" against
  a real client/policy before saving) rather than two separate dialogs.
- Block save while any extracted variable is unmapped (with an explicit
  "mark as intentionally unmapped" escape hatch), instead of only warning.

### 3.4 Guard-rail changes

- Add a backend test that walks every model in `FieldResolver.TABLE_MODEL_MAP`,
  diffs its actual SQLAlchemy columns against what `get_table_fields()` currently
  returns + the blocklist, and fails if any column falls through the cracks
  unaccounted for — same philosophy as the manual field-drop fixes done for
  Auto/Home this session, but automated so it doesn't require another live bug
  report to catch the next one.

---

## 4. Doc Wizard (System 4) — decision needed

Recommend full deletion: model, migration (drop table), API blueprint, service file,
3 frontend pages, router entries, sidebar link. Zero data to migrate. If you want to
keep *some* of its use case (ad-hoc one-off letters with manually-defined fields and
no DB linkage), that's already just "a `DocumentTemplate` with no `requires_policy`
and only custom fields, no database fields" — System 1 already covers it without
Doc Wizard existing at all.

---

## 5. Explicit non-goals

- Commercial Application wizard (System 2): `CommAppDocumentTemplate`,
  `FormComponent`, `ApplicationType`, `TemplateEngine`, `CommercialApplicationGenerator`,
  and the 8-step wizard UI are **not touched** by this plan.
- No change to the `docs/clientdocuments/{customer_code}/...` storage path
  convention — this review doesn't propose moving files, only consolidating code.

---

## 6. Open questions before locking an implementation plan

1. **`template_purpose` values**: besides `policy_change_letter`, are there other
   known upcoming "code builds the dynamic content, template holds the letterhead"
   use cases worth naming now (e.g. a future Home equivalent), or do we add values
   as they come up?
2. **Programmatic fallback removal**: are you comfortable removing the no-template
   fallback path entirely (requiring a template to always be configured for change
   letters), or should a fallback remain for safety?
3. **Doc Wizard**: confirm full deletion (recommended), or keep around dormant?
4. **Migration timing**: this touches a live table with 13 templates / 64 logs —
   should the JSON column conversion + `custom_fields` column removal happen as one
   migration, with a data-backfill step merging any currently-diverged
   `custom_fields` vs `field_mappings.custom_fields` into one before dropping the
   column?
5. **Admin UX rework scope**: do you want the single-page upload+mapping flow as
   part of this effort, or should that be a separate follow-up after the backend
   consolidation is stable?

Once these are answered, I'll turn this into a staged implementation plan (same
format as `../auto_policy/AUTO_POLICY_VERSIONING_PLAN.md` / `../home_policy/HOME_POLICY_CHANGE_LOG_PLAN.md`) and
we execute it stage by stage.
