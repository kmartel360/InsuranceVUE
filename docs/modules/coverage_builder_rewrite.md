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
- Compact and Standard presentation, checkbox label side, radio layout
  (horizontal or vertical), and separate option labels and stored values.
- Text, long text, number, CAD currency, date, checkbox, select, radio button,
  Canadian address and member picker fields.
- Locked fields that display account or member data and cannot be edited.
- Coverage tables: one line per coverage with a row label and up to six typed
  inputs (for example Coverage | Deductible | Limit), an optional Included
  checkbox, N/A cells, per-row select options and per-row conditions.
- Group color tones (neutral, blue, green, amber, rose, violet).
- One visibility condition per field or table row; required validation for
  visible fields and included rows.
- A shared design/test/read-only renderer and real iframe Desktop/Mobile preview.
- Optimistic locking, operator metadata and browsing published definitions.

Pages, forms and policy attachment (including freezing locked values at
review/issue) follow in the order described in
[Composition: pages and forms](#composition-pages-and-forms).
Legacy-definition import, document mapping, defaults, calculations,
user-added repeating rows, dependent option lists, undo/redo and specialized
insurance controls are later milestones.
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
`app/api/coverage_builder_rewrite_schemas.py`,
`app/services/coverage_builder_rewrite.py` and, for locked-field values,
`app/services/coverage_builder_rewrite_source.py`. Persistence is additive in
root `models.py`; no legacy definition or answer table is repurposed.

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

One read-only endpoint, `GET /api/coverage-builder-rewrite/source-context/:customer_code`
(administrator only; 404 for an unknown or malformed code), returns the account
and member values that locked fields and member pickers read. See
[Locked fields and member pickers](#locked-fields-and-member-pickers).

## Definition contract

`schema_version: 1` is the format version, not a component's publication number.
The optimistic `version` token is independent of both.

```text
Component draft: name + description + definition
  Definition: schema_version + layout + sections[]
    Section: id + title + columns (1 or 2) + groups[]
      Group: id + title + column (1 or 2) + tone + kind (fields | table)
             + fields[] + table (only when kind = table)
        Field: id + key + label + type + required
               + checkbox_label_position + radio_layout + address_line2
               + default_province + member_default + options[]
               + optional source + optional show_when
          Option: id + label + value
          Source: entity (account | member) + attribute
                  + picker_field_id (member only) + address_type (member address only)
          Condition: field_id + operator + optional value
        Table: row_header + included_column + included_label + columns[] + rows[]
          Column: id + key + label + type (text | number | currency | select)
                  + options[]
          Row: id + key + label + required + na_column_ids[]
               + option_overrides[] + optional show_when
            Override: column_id + options[]
```

IDs are permanent UUIDs, distinct from display labels and data keys. Field and
row keys share one component-local namespace; column keys are unique within
their table. Runtime test answers are keyed by field ID (`rowId:columnId` and
`rowId:included` for table cells, `fieldId:part` for address parts); active
output resolves them to data keys.
Once published, a field or row ID's key, a column ID's key and type, and an
option ID's stored value cannot be redefined, and a table's published column key
cannot move to a different column. The one permitted type change is between
select and radio: both are single-choice fields that store the same option
values, so a published field may switch either way. Removal
from a later draft does not change older versions or allow reassignment of a
historical field key to a new identity.

Group/field array order defines order within each column. Mobile reads column 1
then column 2 for each section. Switching a section to one column moves its groups
to column 1. Moving a field or group never renames its data keys.

Drafts may have unfinished fields. Publishing validates complete keys, labels
and options. Duplicate identities, duplicate nonblank keys, invalid column
assignments and dangling/circular conditions are rejected even in drafts.
To bound request size, definitions are limited to 50 sections, 25 groups per
section, 50 fields per group, 6 columns and 100 rows per table, 1,000 fields and
table rows total, 50 options per field, column or row override and 5,000 options
total.

## Radio buttons

A radio field is a single-choice field, like select. It shares the select
field's options, answer value, validation and condition rules. Only the
presentation differs.

- `radio_layout` is `horizontal` (default; options wrap on one line) or
  `vertical` (one option per line). Drafts saved before radio buttons existed
  load as `horizontal`.
- Publishing requires at least one option with a label and value. A condition
  controlled by a radio field must compare against one of its option values;
  the rule editor offers them in a list (as it does for select controllers).
- An optional radio field shows a **Clear** link once answered. Clearing
  stores `null`, as select's clear button does, and moves focus to the first
  option. Required radio fields have no Clear link.
- Rendering: a `radiogroup` named by the field label, with its own label for
  each option and a native name scoped to each renderer instance, so arrow
  keys move within the group. Wrapped option labels hang beside the radio.
- In the editor, switching between select and radio keeps the options and
  test answer; switching to any other type clears them. Table columns cannot
  be radio buttons; they stay select so each coverage keeps one line.

## Address fields

Addresses are Canadian only: street, optional line 2, city, province and postal
code.

- Each part is a separate answer (`fieldId:address1`, `:address2`, `:city`,
  `:province`, `:postal_code`). Output nests them under the field key:
  `{"risk_address": {"address1": "50 Elm Road", "address2": null, "city":
  "Kanata", "province": "ON", "postal_code": "K2K 1X1"}}`.
- `address_line2` (default on) shows the second line. `default_province`
  preselects a province until staff choose one; a province on its own does not
  count as an answered address.
- Postal codes are upper-cased and formatted `A1A 1A1`. Any part entered, or
  `required`, makes street, city, province and postal code required; an invalid
  postal code reads "Enter a postal code like A1A 1A1."
- Layout: street and line 2 are full width; city, province and postal code share
  a line, wrapping to two lines on narrow viewports.
- Rules on an address controller offer **Province is / Province is not** (a
  province code) and **Address entered / Address empty**.

## Locked fields and member pickers

Text, date and address fields can read account or member data instead of staff
input. A locked field shows the value with a lock caption (for example "From
Principal driver · Date of birth"), cannot be edited and has no editable
prefill. It shows "—" until an account is loaded, then "Not on file" when the
record has no value.

| Entity | Attributes |
|---|---|
| Account | customer code, account name, primary phone, primary email, address |
| Member | full or company name, first name, last name, date of birth, relationship, primary phone, primary email, address (primary, mailing, home or billing) |

The attribute's type must match the field's type; there are no account date
attributes. Changing a field to an incompatible type clears its source.

A **member picker** field (`type: member`) chooses one active member of the
account. Its answer and output are the member ID. `member_default` is
`primary_insured` (default) or `none`. The primary insured is the account's
primary (or first) insured, or the first business on a commercial account. The
picker lists businesses, then insureds, then contacts; ended member links are
excluded. Member sources name the
picker they read (`picker_field_id`), so one form can use two pickers (for
example principal and occasional driver). A picker referenced by a source cannot
be removed or retyped until the source changes. Rules on a picker controller
offer only **Member chosen / No member chosen**.

Publishing requires a picker for every member source and an `address_type` for
every member address. Account sources never name a picker. A required locked
field with no value explains what to fix, such as "Jane Doe has no date of birth
on file. Update the member."

**Values follow the account while quoting, then freeze at review/issue.** This
is a recorded decision: until policy attachment exists, the builder only resolves
live values. The attachment milestone must snapshot resolved locked values when
a quote moves to review or issue, so later account edits never rewrite issued
coverage.

In Test form, **Test account** searches accounts and loads their source context.
It is shown only when the component has a member picker or a locked field.
Loading a different account re-applies picker defaults. The context is sent to
the preview with the test answers and is never saved.

## Coverage tables

A table group lays out one coverage per row:

```text
Coverage                 Deductible   Limit      Form      Included
Water damage — sewer     $1,000       $50,000    Broad        ☑
Glass breakage           $250         $5,000     —            ☐
```

Active output nests cell answers under the row key:

```json
{"water": {"included": true, "deductible": 1000, "limit": 50000, "form": "broad"},
 "glass": {"included": false}}
```

- **Included**: when enabled, unchecked rows are declined. Their cells are
  disabled, and their retained answers are excluded from output and validation.
  `included` appears in output only once it has been answered.
- **N/A cells** render "—" and are never output or validated. An N/A column
  cannot have row options.
- **Row options** replace a select column's options for one row.
- **Row conditions** may reference regular fields only, never rows or cells. A
  hidden row keeps its answers, like a hidden field.
- **Validation**: a required row requires every applicable cell while the row is
  visible and included. In any included row, selects must hold a current option
  and numbers must be finite.
- **Publishing** requires at least one row, a column or the Included checkbox, a
  label for the Included checkbox, and an applicable column or Included on every
  row. Every applicable select cell also needs options, either the column's or
  the row's own.
- **Editing**: a group's kind can change only while it is empty. Changing a
  column's type clears its options, its row overrides and its test answers.

Tables keep one line per coverage with a header row until the container is too
narrow, then stack each coverage into labelled two-column cells. Tables with 1–2
columns stack at 30rem, 3–4 columns at 43rem and 5–6 columns at 56rem. The
breakpoint is the group's width, so a half-width group stacks sooner than a
full-width one.

## Group tones

Tones color a group's border, background and title band. They are visual only
and carry no meaning or data. Tones mix with PrimeVue's semantic content and
text tokens, so they adapt to dark mode. Title text stays at least 4.5:1 for
every tone in both themes.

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

## Composition: pages and forms

A component is one reusable block of fields. A complete coverage form is
assembled from components in two more levels. Every level has its own draft,
immutable published versions and optimistic locking, and pins the exact published
versions of the level below it:

```text
Component            fields, groups, tables
  Page               ordered, pinned components
    Form             ordered, pinned pages + page rules + offered specialty pages
      Line of business   chooses the form for the line
        Policy           answers + specialty pages added to that policy
```

Agreed decisions:

| Topic | Decision |
|---|---|
| Pages | A separate reusable **page library** (like the legacy Step Builder), not pages copied into each form. |
| Versioning | Pinned. A published page pins component versions; a published form pins page versions. Publishing a newer component never changes a published page, form or policy. |
| Pin cascade | A component fix is three publishes (component, page, form). Page and form editors show "newer version available" with a one-click update. A bulk "update everything that uses this" helper is a later follow-up. |
| Regular pages | Always part of the form. There is no optional flag. |
| Page rules | A form may hide a regular page unless an earlier answer matches (for example a Flood page shown only when "in flood zone" is Yes). Rules live on the form's placement of the page, not on the page, so pages stay reusable. A page may only depend on pages before it. They reuse the field condition operators. |
| Specialty pages | A page with `kind: specialty` (the equivalent of the legacy coverage page's specialty forms). It is not in the form's normal page order. A form lists the specialty pages it **offers**; staff add one from an "Add specialty page" dropdown on the policy. The choice is stored with that policy's coverage answers and carries through renewals. Auto-adding from an answer is a possible later rule. |
| Attachment | Per line of business, on the Lines of Business admin page (a "Rewrite Forms" group beside Coded Forms and Admin-Built Templates). The legacy coverage template or coded form stays the default until a rewrite form is chosen. |

Delivery order:

| # | Milestone | Status |
|---|---|---|
| 1 | **Page library**: admin-only, no policy impact | built; verified in a real browser |
| 2 | **Form builder**: pinned pages in order, offered specialty pages, whole-form preview; publishing enforces one placement of a component per form | planned |
| 3 | **Page rules** on form placements | planned |
| 4 | **Attachment and policy**: nullable line-of-business column, a `form` coverage adapter beside the existing template adapter, answer persistence, freezing locked values at review/issue, renewals and endorsements. Shared infrastructure, so it is logged in [policy_rewrite_isolation.md](./policy_rewrite_isolation.md) | planned |
| 5 | Legacy-definition import, document mapping, calculations, bulk "update dependents" helper | later |

### Pages

Routes (administrator only):

- `/admin/coverage-builder-rewrite/pages`: page library
- `/admin/coverage-builder-rewrite/pages/new`: new page
- `/admin/coverage-builder-rewrite/pages/:id`: draft editor

Backend: routes in `app/api/coverage_builder_rewrite.py` (a second blueprint
registered beside the component routes), `app/api/coverage_builder_rewrite_page_schemas.py`,
`app/services/coverage_builder_rewrite_pages.py` and migration
`coverage_builder_rewrite_002`. Frontend, in the module directory:
`pages/CoverageRewritePageLibraryPage.vue`, `pages/CoverageRewritePageEditorPage.vue`,
`services/pagesApi.ts` and `services/pageDefinition.ts`.

API paths are under `/api/coverage-builder-rewrite/pages`, with the same
envelope, errors, optimistic `version` token and publish flow as components:

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | List summaries (kind, placement count, status) |
| POST | `/` | Create draft |
| GET | `/:id` | Draft, version summaries and resolved components |
| PUT | `/:id` | Save full draft, with `version` token |
| POST | `/:id/publish` | Publish saved draft, with `version` token |
| GET | `/:id/versions/:number` | Read an immutable snapshot and its resolved components |

```text
Page draft: name + description + kind (standard | specialty) + definition
  Definition: schema_version + components[]
    Placement: id + key + component_id + version
```

- `id` is a permanent UUID for the placement. `key` names the placement within
  the page (`^[a-z][a-z0-9_]*$`, unique within the page) and is the namespace for
  that component's answers.
- `component_id` and `version` pin one **published** component version. A version
  that does not exist is rejected in drafts and at publish.
- Identity is checked against every published version of the page. Once
  published, a placement id's `key` and `component_id` cannot change. Its key
  cannot be given to another placement and stays reserved after the placement is
  removed. Only `version` may move (the "update available" flow). A violation is
  a 409 whose `details` map placement ids to messages. Answers saved against an
  earlier version stay valid because component field identities are permanent.
- Save and publish need the `version` token. A stale token is a 409
  `Version conflict` with `details: {current_version, provided_version}`, and the
  open draft is kept.
- A component can be placed at most once per page, a page has at most 50
  placements, and a published page needs at least one.
- `kind` is chosen at creation and can change only while the page has never been
  published.
- A page response includes each placement's resolved component: its name, pinned
  version, latest published version, an `update_available` flag and the pinned
  definition used for preview. Published snapshots store only the pins.
- The full page response (not the list or `versions/:number`) also carries
  `published_placements` (`[{id, key, component_id}]` for every identity a
  published version used), which the editor uses to lock those keys, and lists
  `versions` newest first.
- The page preview stacks each placement's pinned component in order and uses the
  same renderer, iframe viewport and test account as the component preview. For a
  page, the parent posts `blocks` (`id`, `key`, `title`, `definition` per
  placement) instead of one `definition`, and answers travel as one answers
  object per placement id. The same-origin and exact-window checks apply.
  Answers are kept per placement and are never persisted. The test-account picker
  appears only when a placed component has member or account-sourced fields.

Editor behaviour:

- Unsaved changes are guarded by a "Leave without saving?" confirmation on route
  changes and by the browser's `beforeunload` prompt. Reloading over unsaved work
  asks first. After a placement is removed, focus moves to the neighbouring
  row's remove button (or to "Add component" when the list is empty).
- The shared Axios interceptor in `services/api.ts` rejects every 409 with the
  response body plus `type: "VERSION_CONFLICT"` (not an `AxiosError`) and opens
  the global "Record Changed" dialog. Code that needs a 409's `message` or
  `details` must read that shape. `pageFailure` in `pagesApi.ts` accepts both
  shapes, and its tests send a 409 through the real interceptor.

## Rollout

Apply the additive builder migrations (`coverage_builder_rewrite_001` for
components, `coverage_builder_rewrite_002` for pages) through the normal
application deployment process before using the library. Implementation verification uses only the
disposable test database; it does not apply migrations to an application database.
There is no enrollment, import, seed, or policy migration in this milestone.

Frontend tests live alongside the rewrite services/components/pages. Backend
tests are in `tests/test_coverage_builder_rewrite.py` and
`tests/test_coverage_builder_rewrite_pages.py`. Legacy builder regression
tests remain in place and should run alongside this module's focused tests.
