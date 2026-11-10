# Coverage Builder Rewrite

## Boundary and first milestone

This is an independent, administrator-only form-definition library. It does not
replace the existing Component Library, Step Builder, Coverage Template Builder,
commercial application forms, or any policy coverage screen.

The first milestone starts with an empty library and supports:

- Creating components, saving unfinished drafts, and publishing immutable versions.
- Explicit sections (one or two columns), groups assigned to columns, and fields
  inside groups. One-column sections provide full-width content.
- Moving sections, groups and fields without changing their identities.
- Compact and Standard presentation, checkbox label side, and separate option
  labels and stored values.
- Text, long text, number, CAD currency, date, checkbox and select fields.
- One visibility condition per field; required validation for visible fields.
- A shared design/test/read-only renderer and real iframe Desktop/Mobile preview.
- Optimistic locking, operator metadata and browsing published definitions.

Policy attachment, legacy-definition import, composite coverage templates,
document mapping, defaults, calculations, repeaters/tables, dependent option
lists, undo/redo and specialized insurance controls are later milestones.
Unsupported schema properties are rejected, not silently discarded.

**No policy answers are persisted by this module.** Test answers exist only in
editor memory and are not included in draft or publish requests.

## Routes and ownership

- Admin dashboard > Commercial Applications > **Coverage Builder Rewrite**
- `/admin/coverage-builder-rewrite`: library
- `/admin/coverage-builder-rewrite/new`: new component
- `/admin/coverage-builder-rewrite/:id`: draft editor
- `/coverage-builder-rewrite/preview`: authenticated, admin-only standalone preview
  document, without the application shell

Frontend implementation: `frontend-primevue/src/modules/coverage-builder-rewrite/`.
It does not import the legacy wizard renderers or services.

Backend: `app/api/coverage_builder_rewrite.py`,
`app/api/coverage_builder_rewrite_schemas.py`, and
`app/services/coverage_builder_rewrite.py`. Persistence is additive in root
`models.py`; no legacy definition or answer table is repurposed.

All API paths are under `/api/coverage-builder-rewrite/components`, require
administrator access, and return `{success: true, data: ...}` on success:

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | List summaries |
| POST | `/` | Create draft |
| GET | `/:id` | Draft and version summaries |
| PUT | `/:id` | Save full draft, with optimistic `version` token |
| POST | `/:id/publish` | Publish saved draft, with `version` token |
| GET | `/:id/versions/:number` | Read immutable published snapshot |

There are no delete or published-version mutation endpoints.

## Definition contract

`schema_version: 1` is the format version, not a component's publication number.
The optimistic `version` token is independent of both.

```text
Component draft: name + description + definition
  Definition: schema_version + layout + sections[]
    Section: id + title + columns (1 or 2) + groups[]
      Group: id + title + column (1 or 2) + fields[]
        Field: id + key + label + type + required
               + checkbox_label_position + options[] + optional show_when
          Option: id + label + value
          Condition: field_id + operator + optional value
```

IDs are permanent UUIDs, distinct from display labels and data keys. Field keys
are component-local flat identifiers. Runtime test answers are keyed by field
ID; active output resolves them to data keys. Once published, a field ID's
key/type binding and an option ID's stored value cannot be redefined. Removal
from a later draft does not change older versions or allow reassignment of a
historical field key to a new identity.

Group/field array order defines order within each column. Mobile reads column 1
then column 2 for each section. Switching a section to one column moves its groups
to column 1. Moving a field or group never renames its data keys.

Drafts may have unfinished fields. Publishing validates complete keys, labels
and options. Duplicate identities, duplicate nonblank keys, invalid column
assignments and dangling/circular conditions are rejected even in drafts.
To bound request size, definitions are limited to 50 sections, 25 groups per
section, 50 fields per group, 1,000 fields total, 50 options per field and
5,000 options total.

## Hidden-answer semantics

An answer is retained when its field becomes hidden, so toggling the controlling
choice back restores it. Hidden answers are excluded from active output and
required validation. A retained answer on a hidden controller cannot activate a
dependent field. An unanswered checkbox is not an explicit unchecked answer.

Visibility comparisons use typed values; there is no string/boolean coercion.
Conditions reference stable field IDs rather than labels or editable positions.
Invalid rules produce an explicit error in preview and cannot be published.

## Preview and publication

The Design canvas displays all fields, including conditional fields, and selects
them for editing. Test form uses the same rewrite renderer in a separate document,
so its viewport—not the editor's viewport—controls responsive layout. Desktop is
1100px and Mobile is 390px. Fit scales the viewport without changing its layout
width; turning Fit off provides 100% viewing with internal scrolling.

Messages are restricted to the same origin and the exact parent/iframe window.
Preview answers are not written to local storage, API requests or component JSON.

Publishing requires a saved draft and confirmation. It creates a complete
name/description/definition snapshot, never a pointer to mutable draft JSON.
Subsequent saves do not rewrite that snapshot. Conflicts preserve the open local
draft and require explicit reload/reconciliation rather than overwriting.

## Rollout

Apply the additive builder migration through the normal application deployment
process before using the library. Implementation verification uses only the
disposable test database; it does not apply migrations to an application database.
There is no enrollment, import, seed, or policy migration in this milestone.

Frontend tests live alongside the rewrite services/components/pages. Backend
tests are in `tests/test_coverage_builder_rewrite.py`. Legacy builder regression
tests remain in place and should run alongside this module's focused tests.
