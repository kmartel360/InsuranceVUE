# Component Editor — UX Improvement Backlog

Working notes for the admin Component Builder (`ComponentEditorPage.vue` and friends). Organized by
priority so we can review and decide what to act on next.

---

## 0. Reported pain point — fields always insert at the bottom

**Status: confirmed in code, not yet fixed.**

`addField()` in [ComponentEditorPage.vue](frontend-primevue/src/modules/commercial-app/pages/ComponentEditorPage.vue#L667)
always does `fields.push(...)` — both the top "Add Field" button and the one at the bottom of the
list call the same function with no position argument. On a large component, inserting 3 fields into
the middle means: click Add Field 3 times (landing at the very bottom each time), then drag each one
up past every field in between, one at a time. This is the biggest everyday friction point reported.

**Proposed fixes (not mutually exclusive):**

1. **Inline "insert here" control (recommended, low effort)** — add a small `+` affordance between
   each field row in the draggable list (hover-revealed, like a divider). Clicking it calls
   `fields.splice(idx, 0, newField)` at that exact position. No schema change, no new architecture —
   just a new click target plus an indexed insert. This directly kills the "add 3, then drag 3" problem.
2. **"Insert after selected field"** — track whichever field was last focused/expanded and make the
   existing "Add Field" button insert immediately after it instead of always appending to the end.
   Pairs well with #1; could be the default behavior when a field is focused, falling back to append
   when nothing is selected.
3. **Field duplication** (see §2 below) — duplicating an existing field inserts the copy directly
   after the original, which solves the common "I need 3 fields similar to this one" case without any
   dragging at all.

---

## 1. Component Editor — general UX/UI improvements

Grounded in a confirmed gap: `reusability_info` is already computed server-side but never rendered
client-side.

- **Usage-count badge** — show how many components/steps reference a given field or component before
  editing/deleting it (surfacing the existing `reusability_info` data).
- **Rename-safety warning** — warn when renaming a field `key` that's referenced elsewhere (formulas,
  `dependent_options`, conditional rules), since the field resolver matches by key.
- **Field duplication** — "copy this field" button, inserts the copy right after the original (also
  solves part of §0).
- **Schema validation** — a "Validate" action that flags common authoring mistakes (duplicate keys,
  dangling `required_if`/conditional references, orphaned `group` ids) before save.
- **Search/filter fields** — a quick filter box above the field list for components with dozens of
  fields, instead of scrolling.
- **Visual grouping** — clearer visual separation between field `group`s in the editor list (currently
  groups only affect rendering, not the authoring list).
- **Optimistic locking** — version-conflict handling consistent with the rest of the app (409 +
  `current_version`/`provided_version`) in case two admins edit the same component.
- **Unsaved-changes guard** — confirm-on-navigate-away if the schema has unsaved edits.

---

## 2. New field / design-element types

Grounded in the current `fieldTypes` list in
[ComponentEditorPage.vue:549](frontend-primevue/src/modules/commercial-app/pages/ComponentEditorPage.vue#L549)
(text, number, currency, date, email, tel, checkbox, switch, select, radio, textarea, label, heading,
calculated, break, divider, vdivider). Here's what's missing:

**Input types**
- **File/image upload** — biggest gap. No way to attach photos, inspection reports, or scanned docs to
  a dynamic coverage component today; everything file-related lives in the separate Document
  Management system.
- **Signature capture** — common for insurance applications/attestations.
- **Multi-select (tags/chips)** — only single-select/radio exist today; no way to pick multiple values
  into one field.
- **Time and date range** (start/end as one logical field) — currently you'd hand-build two separate
  date fields with no pairing.
- **Percentage/slider input** — numeric fields with a `%` suffix exist via prefix/suffix already, but a
  slider UI would suit things like the "Business Use %" pattern hardcoded in `VehicleCard.vue`.

**Composite/structured fields**
- **Address block** — a single field type that stores structured `{street, city, province, postal}`
  under one key, instead of an admin manually building 4 separate text fields every time (this exact
  4-field pattern repeats across multiple components today).
- **Phone with extension** — `tel` exists but has no structured `ext` field.

**Layout/decorative elements** (not data fields, pure design)
- **Alert/callout banner** — colored box with icon for compliance notices/warnings (distinct from
  `label`, which is plain text).
- **Static image/logo block.**
- **Tabs or accordion container** — group fields into switchable panels inside one component, rather
  than everything stacked vertically. Ties into the "locked view" discussion in §3.
- **Spacer** — more granular vertical gap control than `break`.

**Priority**: file upload and address block — most commonly needed, and currently force the clunkiest
workarounds.

---

## 3. "Locked" / read-only view design

Goal: let a component render as collapsible, expandable summary cards (like the auto-coverage
driver/vehicle expander) instead of a flat always-editable form, once issued/locked.

- **Phase A** — reuse the existing "Show Preview" toggle in `ComponentEditorPage.vue` as the base;
  add a read-only rendering mode to `DynamicForm.vue` that collapses each `group` into a summary row.
- **Phase B** — expandable/collapsible cards per group (mirroring the auto module's DataTable-expander
  pattern) so locked components look like a reviewable summary rather than a disabled form.
- **Phase C** — admin-configurable "summary fields" per group (pick which 2-3 fields show in the
  collapsed header row, e.g. driver name + license #).

---

## 4. WYSIWYG drag-and-drop editor — effort estimate

- **Phase 1 (low risk)** — visual boxes over the existing flow/column-span model (array order +
  `md`/`sm`/`lg` span, 1–12 grid). No schema change; essentially a better-looking version of the
  current draggable list with resize handles for column span instead of a dropdown.
- **Phase 2 (large effort)** — a true `x/y/w/h` coordinate-based canvas. Requires a schema migration
  (`field_schema` would need real position data, not just array order + span), changes to
  `field_resolver.py`'s rendering assumptions, and a new renderer in `DynamicForm.vue`. Not
  recommended unless Phase 1 proves insufficient.

---

## 5. Open-source alternatives evaluated (for Phase 2-style WYSIWYG)

| Library | License | Vue support | Verdict |
|---|---|---|---|
| Form.io | MIT | Generic JS, own schema | Rejected — own JSON schema format incompatible with `field_schema`; would require replacing the whole rendering engine. |
| SurveyJS Survey Creator | Commercial (per-developer) | Official `survey-creator-vue` | Rejected — requires a paid license for production use. |
| **GridStack.js** | **MIT** | **Official Vue 3 wrapper** | **Accepted** — pure drag/resize/collision grid engine, schema-agnostic, doesn't touch the existing field palette/property panel/backend. |

**Status: prototype built.** An isolated, non-production sandbox exists at `/admin/gridstack-sandbox`
(not linked in the Admin Dashboard nav — direct URL only) with a tabbed palette (Fields / Static /
Structure), per-widget style settings (bold/italic/color/alignment/size), and JSON export. Useful for
evaluating the interaction model before deciding whether to invest in wiring it into the real
Component Editor.

---

## Suggested next step

Pick one of:
- (a) Ship the §0 fix (insert-at-position) — small, isolated, highest day-to-day impact.
- (b) Pick 1-2 items from §1 (general UX) to ship alongside it.
- (c) Decide whether the GridStack prototype (§5) is worth wiring into production, or whether Phase 1
  of §4 (visual boxes over the existing flow model) gets most of the value for far less effort.
