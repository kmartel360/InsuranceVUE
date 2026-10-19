# Documents & Templates Module Audit

Started: 2026-10-18 · Phase 6 of `../CODE_AUDIT_PLAN.md` ("Documents & Templates").

**Scope reviewed:** `app/api/document.py` (general client/business document storage,
1918 lines), `app/api/template.py` (client document-template system —
`DocumentTemplate`), `app/api/document_templates.py` (commercial-app "application
type" templates — `CommAppDocumentTemplate`), `app/api/commercial_app/*.py`
(section library, wizard-step/coverage-section linking, coverage templates),
`app/services/documents/*.py` + `app/utils/documents/*.py` (the real
implementations behind the `app/services/*.py` / `app/utils/*.py` compat shims),
`models.py` (`Document`, `DocumentCategory`, `DocumentTemplate`,
`DocumentGenerationLog`, `CommAppDocumentTemplate`, `FormComponent`,
`TemplateSection`, `CoverageTemplate`), `docs/modules/templates.md`,
`docs/modules/template_field_catalog.md`, and the pre-existing
`design_docs/documents/DOCUMENT_SYSTEM_REVIEW.md` +
`DOCUMENT_SYSTEM_REWRITE_PLAN.md` (a prior, already-executed rewrite of the
client-document-template system — verified against current code rather than
re-derived from scratch, see below).

This is a **review-only pass** — nothing below has been fixed yet except the two
zero-risk dead-code deletions listed under "Fixed during this audit." Findings #1
and #2 are High severity (authorization gaps) and need explicit sign-off before
any code changes, per the standing process.

**Important context found before starting:** this module already went through one
deep review + rewrite earlier (`DOCUMENT_SYSTEM_REVIEW.md` → `DOCUMENT_SYSTEM_REWRITE_PLAN.md`,
5 stages, all marked "✅ COMPLETE"). I verified each stage against the current
code rather than trusting the markers at face value (Phase 0 already found one
case this session of a plan's prose claiming "done" while reality disagreed).
**Stages 1-4 verified genuinely complete** (Doc Wizard fully deleted, `DocumentTemplate`
schema converted to native JSON + `template_purpose`, Auto change-letter generation
rewritten onto `docxtpl.new_subdoc()`, admin UX merged into one `TemplateWizardDialog.vue`).
**Stage 5 (automated field-coverage guard-rail test) is NOT actually done** — see
Finding #3. This rewrite only ever covered the *client document template* system
(`DocumentTemplate`/`FieldResolver`/`TemplateService`) and the Auto/Home change-letter
generators that borrow it — it explicitly excluded the Commercial Application wizard
and did not touch the general document-storage routes in `app/api/document.py`,
both of which still needed their own review (below).

---

## Fixed during this audit

| # | Finding | Fix |
|---|---|---|
| F1 | `register_blueprint(app)` at the bottom of `app/api/commercial_app/form_components.py` calls `app.register_blueprint(template_mgmt_bp)` — `template_mgmt_bp` is never defined or imported anywhere in the codebase. This function is never called (the real blueprint, `commercial_app_bp`, is registered via package-level import side-effects in `app/api/commercial_app/__init__.py`) — pure leftover cruft from an earlier single-blueprint architecture that would `NameError` if anything ever invoked it. | Deleted the dead function and its `REGISTER BLUEPRINT` section comment. |
| F2 | `frontend-primevue/src/components/templates/TemplateUploadDialog.vue` is an orphaned leftover from the already-completed admin-UX rework (`DOCUMENT_SYSTEM_REWRITE_PLAN.md` Stage 4) — superseded by `TemplateWizardDialog.vue` (the single upload→map→generate flow), confirmed via a repo-wide grep showing zero remaining imports of `TemplateUploadDialog`. | Deleted the file via `git rm`. |

Both verified via `pnpm run type-check` (frontend) and `python -m py_compile` (backend) — clean, plus a repeat full test run (59/59 passing, unaffected since neither file had any live references).

---

## Findings

| # | Severity | Location | Issue |
|---|---|---|---|
| 1 | **High** | Every route in `app/api/document.py` except the business/tax-document ones | **No RBAC/branch/account scoping anywhere in the general document-storage system.** `list_all_documents()` (`GET /documents`) runs `Document.query` with zero filter — any authenticated user can page through every document for every client in the system. `get_client_documents(customer_code)`, `get_document(id)`, `view_document(id)`, `download_document(id)`, `update_document(id)`, `delete_document(id)`, `reassign_document_to_policy(id)` all load by raw ID/customer_code with no check that the requesting user's branch/account access includes that client. No `document_in_scope()`/`apply_document_visibility()` helper exists at all in `app/api/utils.py` (every other scoped module — Account, Policy, AutoPolicy, HomePolicy, Activity — has one). By contrast, `business_documents()` (the agent's own tax receipts) correctly scopes to `user_id = g.current_user_id` — so the pattern is known and used elsewhere in the very same file, just never applied to client documents. This is the same class of gap as Auto Policy's Finding #1 before it was fixed. |
| 2 | **High** | `app/api/template.py` (`document_template_bp`) | **No admin gate on any mutating route, and no `register_error_handlers()` at all.** `upload_template()`, `update_template()`, `delete_template()`, and `update_field_mappings()` (which controls what database fields appear on every generated client document) have no `require_admin()` call anywhere in the file and no blueprint-level `before_request` guard — any authenticated non-admin user can upload a replacement template, edit field mappings, or delete templates outright. Contrast with the structurally identical commercial-app template blueprint (`document_templates_bp` in `app/api/document_templates.py`), which correctly gates all mutating methods via a `before_request` `_guard_writes()` calling `require_admin()`. Separately, `register_error_handlers(document_template_bp)` is never called (every other blueprint in the app does this per `copilot-instructions.md`) — an unhandled exception here returns a raw Flask/Werkzeug HTML 500 page instead of the app's `{'success': False, 'error': ...}` JSON envelope, which will break the frontend's error handling for this blueprint specifically. |
| 3 | **Medium** | `tests/` vs. `design_docs/documents/DOCUMENT_SYSTEM_REWRITE_PLAN.md` Stage 5 | **Plan says done, reality disagrees** (same bug class Phase 0 found in `BACKEND_CLEANUP_PLAN.md`, finding #8). Stage 5 — "add a test that walks every model in `FieldResolver.TABLE_MODEL_MAP`, diffs its columns against `get_table_fields()` + the blocklist, fails on any silently-missing column" — is marked "✅ COMPLETE" but no such test exists anywhere in `tests/` (grepped for `TABLE_MODEL_MAP`/`FieldResolver`/`field_catalog` — zero matches outside the service file itself). This specific guard-rail was the plan's stated fix for the exact "silently missing field" bug class that caused the Auto/Home serializer bugs fixed earlier this session (per §2.6 of `DOCUMENT_SYSTEM_REVIEW.md`) — right now nothing prevents that bug class from recurring here. |
| 4 | **Medium** | Whole module | **Zero automated test coverage.** No `tests/test_document*.py` or `tests/test_template*.py` exists. This is one of the largest code surfaces in the backend (`app/api/document.py` alone is 1918 lines; `field_resolver.py` is 1702 lines; `template_service.py` is 858 lines) and has zero regression protection for upload validation, path-traversal guards (`_path_is_under`, already correctly implemented — see "Current limitations"), field-mapping resolution, or document generation. |
| 5 | **Low** (already logged as Phase-0 finding #11, confirmed still open) | `app/api/document.py` `upload_client_document()`, ~L450 | `uploaded_by = 'admin'  # TODO: Get from current_user when auth is implemented` is hardcoded — every client-document upload's audit trail attributes `uploaded_by` to the literal string `'admin'` regardless of who actually uploaded it. The TODO is stale: auth has been fully implemented since Phase 1, and the very same function already successfully calls `get_current_user()` ~20 lines later (for activity creation) — it just never reuses that for `uploaded_by`. Should use `get_operator()` (`app/utils/audit.py`) per the documented convention. |
| 6 | **Low** (already logged as Phase-0 finding #9, confirmed still open) | `app/api/document.py` L484, 1752, 1802, 1902 | Four genuinely bare `except:` clauses (catch-all, including `KeyboardInterrupt`/`SystemExit`). Three of the four are benign best-effort temp-file cleanup (swallowing a failed `os.remove()` during error-path cleanup is reasonable). The fourth (L484, inside `upload_client_document()`) wraps `get_current_user()` and silently discards any failure — if current-user resolution throws for a real reason, the resulting activity record silently gets no user attribution with zero visibility into why. |
| 7 | **Low** | `app/services/{document_generator,pdf_extractor,section_processor,template_engine}.py`, `app/utils/{field_resolver,document_service,email_renderer,file_storage,template_service}.py` | **Half-finished shim-layer migration, backwards from the usual pattern.** All 9 of these top-level files are 2-line `from app.services.documents.X import *` / `from app.utils.documents.X import *` re-export shims — the real implementations live in the `documents/` subpackages. This itself is a reasonable compat-shim pattern (same idea as `clientsApi.ts` on the frontend) **except** the migration was never finished in the expected direction: most existing call sites (14+ for `document_service` alone, across `account.py`, `account_members.py`, `document.py`, `policy.py`, `policy_event.py`, `document_templates.py`, even *internally* inside `app/utils/documents/template_service.py` itself) still import the **old shim path**, while only the newer per-LOB `change_doc_service.py` files (auto_policy/home_policy/commercial_coverage_v2, written after the subpackage move) import the **new path** directly. A new contributor has no way to tell which path is "the real one" without reading the 2-line shim file first. Not a correctness bug (both paths resolve to the same code), purely a maintainability/discoverability smell. |
| 8 | **Low** | `docs/modules/templates.md` | **Substantially stale**, describing the pre-rewrite schema even though `DOCUMENT_SYSTEM_REWRITE_PLAN.md` Stages 1-4 are already complete: still documents `custom_fields` as a live `TEXT` column (removed entirely — single source of truth is now `field_mappings` JSON), still describes `field_mappings` as `TEXT` (now native `db.JSON`), still references `frontend-primevue/src/pages/admin/DocumentTemplatesPage.vue` (moved to `modules/document-templates/pages/`) and the two-dialog upload flow (merged into `TemplateWizardDialog.vue`), and never mentions `template_purpose` at all. Its "Part 2" section is wrong in a different way — it describes routes (`/components`, `/coverages`, `/application-types`) and a blueprint file (`app/api/template_management.py`) that don't exist; the real routes are `/coverage-sections`, `/coverage-templates`, `/section-library` split across `app/api/document_templates.py` + `app/api/commercial_app/{form_components,sections,coverage_templates}.py`, and it never mentions the already-renamed models (`TemplateSection`, `CoverageTemplate`, `FormComponent` — the doc still uses their pre-rename names `ApplicationComponent`/`ApplicationType`/`ApplicationFormComponent`). |
| 9 | **Info** | `app/api/document_templates.py` (`document_templates_bp`, prefix `/api/template-management`) and `app/api/commercial_app/__init__.py` (`commercial_app_bp`, **same prefix** `/api/template-management`) | Two separate blueprints, in two separate files/packages, share the exact same URL prefix. Works today only because their route paths happen not to collide (`/templates*` vs. `/section-library*`/`/coverage-sections*`/`/coverage-templates*`/`/section-schema*`) — there's no structural reason a future route couldn't accidentally collide. Conceptually this is one feature ("commercial app template management") split across two unrelated-looking blueprint registrations for historical reasons; consolidating under one blueprint (or at least one package) would remove the trap. |
| 10 | **Info** | `docs/modules/template_field_catalog.md` | Already contains its own well-scoped cleanup list (remove `'user'` from `FieldResolver.TABLE_MODEL_MAP` — unreachable + an info-disclosure risk if ever wired up; add `account_member` to the field picker; consolidate `contact`/`named_insured_contact` into one picker entry; filter `_version`/`events_json`/CRM-pipeline noise fields out of the `client`/`policy` field lists). Not re-derived here — cross-referenced since it's still accurate and still open. |

---

## Current limitations (by design, not bugs — documented for awareness)

- **Path-traversal protection is already correctly implemented** for document
  serving (`_path_is_under()` in `document.py`, used by both `view_document()` and
  `download_document()` to confirm the resolved absolute path stays under an
  allow-listed base directory before calling `send_file()`). This was the one item
  the Phase 6 checklist flagged as needing re-verification — confirmed sound, no
  finding needed.
- **`field_mappings` JSON blob (not a normalized table)** is a deliberate, already-justified
  design choice (see `docs/modules/templates.md`'s "Key Design Decisions" — still
  accurate despite the rest of that doc being stale): each template's mappings are
  read/written as a single unit, never queried row-by-row, so a normalized table
  would add join overhead for no real benefit.
- **Two blueprints sharing one URL prefix** (`document_templates_bp` +
  `commercial_app_bp`, both on `/api/template-management`) works today for
  historical reasons rather than by design — see Finding #9.
- **Commercial Application wizard (System 2) was explicitly scoped out** of the
  prior rewrite (`DOCUMENT_SYSTEM_REVIEW.md` §5) and is scoped out of this audit's
  "fix now" recommendations too, for the same reason — it's a large, working,
  independent system (`CommAppDocumentTemplate`/`FormComponent`/`TemplateSection`/`CoverageTemplate`,
  raw `python-docx` scalar replacement via `CommercialApplicationGenerator`) that
  wasn't broken and has its own already-planned follow-up (Phase 5d in
  `CODE_AUDIT_PLAN.md`, not started). Findings #2 and #9 above touch its blueprint
  wiring but not its core generation logic.

## Old / dead code identified

- `register_blueprint(app)` in `form_components.py` — **removed this audit** (F1).
- `TemplateUploadDialog.vue` — **removed this audit** (F2).
- `custom_fields` column on `DocumentTemplate` — **already removed** by the prior
  rewrite (Stage 2); confirmed gone from `models.py`, not a current dead-code item,
  just flagged in case anyone finds a reference to it in older docs/branches.
- Doc Wizard (`DocWizardTemplate`, `app/api/doc_wizard.py`, `app/services/doc_wizard/`,
  `frontend-primevue/src/modules/doc-wizard/`) — **confirmed fully deleted** by the
  prior rewrite (Stage 1); only remaining traces are historical migration files
  (expected/correct) and a stale `.pyc` cache file (harmless, regenerates/ignored).
- The 9 top-level shim files in `app/services/`/`app/utils/` (Finding #7) are not
  dead code — they're live, actively-imported compat shims — but are a half-finished
  migration worth finishing (see reflection below) rather than something to delete
  outright today.

---

## If rewriting this module from scratch (not committed to — reflection only)

**Pros of the current design, worth keeping — most of this is already the result
of the prior rewrite, and it's genuinely good:**
- **`template_purpose` as an explicit, admin-set hook** (replacing a fragile
  `category.ilike('%policy change%')` string-sniff) is exactly the right fix for
  "find the one template that does X" — a rewrite today wouldn't do this
  differently.
- **`DocxTemplate.new_subdoc()` for rich dynamic content** (the Auto/Home change
  letters' `changes_body`) instead of hand-rolled raw-XML paragraph surgery is the
  correct way to mix structured diff content into a Jinja2-templated Word
  document — this was clearly the single biggest implementation-quality win from
  the prior rewrite, and a from-scratch design would land on the same approach.
- **`field_catalog.json` decoupling JSON-blob field discovery from Python code**
  (commercial coverage / home coverage / vehicle fields that can't be introspected
  from the ORM schema) is a good pragmatic choice — adding a template-mappable
  field to a JSON column is a JSON-file edit, not a deploy.
- **One shared, LOB-agnostic change-letter template** (rather than one per LOB)
  keeps the "a human can open this file in Word and restyle the letterhead"
  property without multiplying near-identical templates.

**What I'd change:**

1. **RBAC scoping needs to be structural, not a per-route habit** (Finding #1).
   Every other scoped module in this app had the exact same gap at some point
   (Auto Policy, originally Policy itself) before being fixed — a rewrite would
   push ownership scoping into something a new route *can't* forget (a decorator
   applied at the blueprint level, or a query-wrapper required by a lint rule)
   rather than relying on each new file's author remembering the
   `apply_X_visibility()` convention from a different module.
2. **Admin-gating inconsistency between near-identical blueprints** (Finding #2)
   — `document_templates_bp` (commercial app) has a `before_request` admin guard;
   `document_template_bp` (client documents, singular name — already confusingly
   close) doesn't. A from-scratch design would put the "mutating routes need
   admin" guard in one shared decorator/helper applied uniformly to every
   template-management blueprint, rather than each blueprint author re-deciding
   whether to add it.
3. **The shim-layer migration (Finding #7) should be finished, not left half-done.**
   Either: (a) update all ~14 remaining old-path imports to the new
   `app.services.documents.*`/`app.utils.documents.*` paths and delete the 9 shim
   files, or (b) if the top-level flat names are actually preferred long-term,
   move the code back and delete the `documents/` subpackages instead. Either
   direction is fine; leaving both live indefinitely means every new contributor
   re-asks "which one do I import from" — small drag on every future change here.
4. **Four separate "upload a template → map variables → fill it in" concepts
   still coexist** (System 1 `DocumentTemplate`/`FieldResolver`, System 2's
   `CommAppDocumentTemplate`/`FormComponent` wizard, and the still-distinct
   `CoverageTemplate` layer on top of System 2). The prior rewrite correctly
   merged System 3 (change letters) and deleted System 4 (Doc Wizard) into/out of
   System 1, and correctly chose *not* to touch System 2 in the same pass (it's
   large, working, and has fundamentally different requirements — a dynamic
   multi-step wizard vs. a flat field-mapping form). I'd keep that boundary as-is
   today too — forcing System 2 onto `FieldResolver`/`TemplateService` would be a
   bigger, riskier unification than the value it'd return, given System 2 already
   has its own well-separated `SectionProcessor`/`TemplateEngine`. Worth
   re-evaluating only if System 2 itself needs a rewrite later (tracked
   separately as Phase 5d).
5. **`app/api/document.py` doing three unrelated jobs in one 1918-line file**
   (general client-document CRUD, business/tax-receipt upload+summary, and
   PDF-merge/scan/import utilities) makes the RBAC gap (Finding #1) easy to miss —
   the business/tax section correctly scopes by `user_id` right next to the client
   -document section that doesn't scope at all, in the same file, and it's easy to
   assume "this file handles auth" uniformly when it doesn't. A rewrite would
   split this into `document.py` (client documents, scoped), `business_documents.py`
   (tax receipts, already-correct user-scoping), and `document_merge.py`
   (PDF utilities) — mirroring how `commissions.py` was already split into
   sub-blueprints.
6. **Add the Stage 5 guard-rail test that was already planned but never
   written** (Finding #3) — this is cheap, already fully specified in
   `DOCUMENT_SYSTEM_REWRITE_PLAN.md`, and directly prevents the one bug class
   (`field_resolver.py`'s hand-maintained field list silently missing a new
   column) that this exact module is most exposed to going forward.

---

## Status

| Item | Status |
|---|---|
| Prior rewrite (`DOCUMENT_SYSTEM_REVIEW.md`/`REWRITE_PLAN.md`) Stage 1-5 claims verified against current code | ✅ Done — Stages 1-4 confirmed genuinely complete; **Stage 5 found NOT done, see Finding #3** |
| Full route-by-route read (`document.py`, `template.py`, `document_templates.py`, `commercial_app/{form_components,sections,coverage_templates}.py`) | ✅ Done |
| Service-layer read (`documents/document_generator.py`, `template_engine.py`, `section_processor.py`, `pdf_extractor.py`, `default_change_letter_template.py`, `auto_policy/change_doc_service.py`) | ✅ Done |
| Utils-layer read (`documents/field_resolver.py`, `template_service.py`, `document_service.py`, `file_storage.py`, `email_renderer.py`) | ✅ Done |
| RBAC scoping check | ✅ Done — **gap found, Finding #1, needs sign-off** |
| Admin-gate / error-handler check on template blueprints | ✅ Done — **gap found, Finding #2, needs sign-off** |
| Dead-code sweep | ✅ Done — 2 items found and removed (F1, F2); shim-layer half-migration logged (Finding #7, not removed, needs a direction decision) |
| Documentation accuracy check (`docs/modules/templates.md`, `template_field_catalog.md`) | ✅ Done — `templates.md` found substantially stale (Finding #8); `template_field_catalog.md` confirmed still accurate |
| Path-traversal re-check (Phase 6 checklist item) | ✅ Done — already correctly implemented, no finding |
| Test coverage check | ✅ Done — zero coverage, Finding #4 |
| Fixes applied | F1 (dead `register_blueprint`) + F2 (orphaned `TemplateUploadDialog.vue`) removed. Findings #1-#6, #8-#9 open, awaiting sign-off before further changes. |
