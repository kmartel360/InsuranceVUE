# Coverage Builder Rewrite

## Boundary and first milestone

This is an independent, administrator-only form-definition library. It does not
replace the existing Component Library, Step Builder, Coverage Template Builder,
commercial application forms, or existing policy coverage screens. A published
form can be assigned to a line of business and rendered by the separate
Policy Rewrite workflow.

The first milestone starts with an empty library and supports:

- Creating components, saving unfinished drafts, and publishing immutable versions.
- Explicit sections (one or two columns), groups assigned to a column or spanning
  both, and fields inside groups. A group can place up to four controls on
  each line. One-column sections provide full-width content.
- Moving sections, groups and fields without changing their identities.
- Compact and Standard presentation, checkbox label side, radio layout
  (horizontal or vertical), and separate option labels and stored values.
- Text, long text, number (with an optional unit such as "sq ft"), CAD
  currency, date, checkbox, checkbox group, select, radio button, Canadian
  address and member picker fields, plus blank rows for spacing.
- Visible, screen-reader-only, or hidden full-width field labels.
- **Label only** fields for static text without an input or stored answer.
- Locked fields that keep their normal controls, filled from account or member
  data and read-only.
- Coverage tables: one line per coverage with a row label and up to six typed
  inputs (for example Coverage | Deductible | Limit), up to three extra inputs
  beside a coverage's name (for example Coverage | sq ft | Deductible | Limit),
  an Included checkbox enabled separately for each row (on the left or right),
  visual blank rows, N/A cells, per-row select options and per-row conditions.
- Repeating groups: staff add and remove items (for example vehicles) between a
  minimum and maximum, stacked as titled blocks or listed one item per line.
- Group color tones (neutral, blue, green, amber, rose, violet).
- One visibility condition per field or table row; required validation for
  visible fields and included rows.
- A shared design/test/read-only renderer and real iframe Desktop/Mobile preview.
- Optimistic locking, operator metadata and browsing published definitions.

Pages, forms and policy attachment (including freezing locked values at
review/issue) are described in [Composition: pages and forms](#composition-pages-and-forms).
Legacy-definition import, document mapping, defaults, calculations,
dependent option lists, undo/redo and specialized
insurance controls are later milestones.
Unsupported schema properties are rejected, not silently discarded.

The standalone builder does not persist test answers. Policy answers are stored
separately in Policy Rewrite quote and lifecycle snapshots.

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
| POST | `/:id/publish-readiness` | Check a saved draft and return actionable publish issues |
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
      Group: id + title + column (1 or 2) + span + field_columns (1–4)
             + field_layout (columns | rows) + optional label_placement (beside | above)
             + tone + kind (fields | table | repeat) + fields[]
             + table (only when kind = table) + repeat (only when kind = repeat)
        Field: id + key + label + type + required + label_display
               + legacy column (1 or 2) + cell_span (1–4 | full) + new_line
               + unit + checkbox_label_position
               + radio_layout + address_line2 + default_province
               + member_default + options[]
               + optional source + optional show_when
        Repeat: key + item_label + min_items + max_items
                + layout (stacked | line) + title_field_ids[]
          Option: id + label + value
          Source: entity (account | member) + attribute
                  + picker_field_id (member only) + address_type (member address only)
          Condition: field_id + operator + optional value
        Table: row_header + included_column + included_label
               + included_position (left | right) + columns[] + rows[]
          Column: id + key + label + type (text | number | currency | select)
                  + options[]
          Row: id + type (coverage | spacer) + optional included_checkbox
               + key + label + required + na_column_ids[] + inputs[]
               + option_overrides[] + optional show_when
            Input: id + key + label + type (text | number | currency) + unit
            Override: column_id + options[]
```

IDs are permanent UUIDs, distinct from display labels and data keys. Field and
row keys share one component-local namespace; column keys are unique within
their table. A repeating group's key joins the component-local namespace, while
the fields inside it form their own namespace because each item outputs its own
record. Row input keys share their table's column-key namespace, and `included`
is reserved. Runtime test answers are keyed by field ID (`rowId:columnId` and
`rowId:included` for table cells, the input ID for row inputs, `fieldId:part`
for address parts, `groupId:items` for a repeating group's item list and
`itemId:fieldId` for a field in one item); active output resolves them to data
keys. IDs never contain colons.
Once published, a field or row ID's key, a column ID's key and type, and an
option ID's stored value cannot be redefined, and a table's published column key
cannot move to a different column. A published repeating group keeps its key, a
published row input keeps its key and type, and a published field cannot move
into or out of a repeating group, because its saved answers live there. The one permitted type change is between
select and radio: both are single-choice fields that store the same option
values, so a published field may switch either way. Removal
from a later draft does not change older versions or allow reassignment of a
historical field key to a new identity.

Group array order defines order within each section column. Row-layout fields
read left to right, then top to bottom, including when lines stack on mobile.
Switching a section to one column moves its groups
to column 1 and clears spanning. Moving a field or group never renames its data
keys.

Drafts may have unfinished fields. Publishing validates complete keys, labels
and options. Duplicate identities, duplicate nonblank keys, invalid column
assignments and dangling/circular conditions are rejected even in drafts.
To bound request size, definitions are limited to 50 sections, 25 groups per
section, 50 fields per group, 6 columns and 100 rows per table, 3 inputs per row,
1,000 fields and table rows total, 50 options per field, column or row override
and 5,000 options total. A repeating group allows 0–25 items.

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

## Checkbox groups

A checkbox group (`type: checkbox_group`) lets staff tick any number of
options. It shares the option editor and `radio_layout` with select and radio.

- The answer and output are a list of option values in option order, whatever
  order they were ticked in. Unticking every option outputs `[]`.
- Required means at least one option. Every value must be a current option.
- Rules offer **includes** / **doesn't include** an option and **Any selected**
  / **None selected**. Like an unanswered checkbox, an untouched group matches
  none of them; **None selected** matches only after options were unticked.
- Checkbox groups cannot be table columns, repeating line items or item titles.

## Blank rows, labels and units

- **Label only** (`type: label`) displays plain text, not an input. Choose it in
  the field Type selector and enter the text in Label. It uses the group's row
  grid, cell width and Start on a new line settings, so it can sit beside other
  controls or span a whole line. It remains visible in previews and issued views.
  Labels have no data key, required flag, source, options or answer output.
  They can be shown conditionally using an answer field, but cannot control
  field or page visibility themselves. Text is escaped, never rendered as HTML.
  Label text is required to publish; a component containing only labels is valid.
  Like blank rows, labels are not supported in repeating one-item-per-line tables.

- **Blank rows/cells** (`type: spacer`) add a visual gap. In a row layout they
  occupy a cell (or the configured cell width). They have no key, label, requirement, data source
  or answer, never appear in output and cannot control visibility. The editor
  lists them as "Blank row". In multi-cell groups they only show while cells
  sit side by side, so stacked fields have no empty gaps.
- **Label display** (`label_display`): `visible` (default), `hidden` keeps the
  control in its column with the label available to screen readers only, and
  `hidden_full_width` also lets the control take the label's space. Blank rows
  and repeating line items have no label setting; line items use column headers.
- **Units** (`unit`, up to 20 characters) apply to number fields only. The unit
  shows after the input, is read as "Area, in sq ft", and appears after the value
  when read-only. Output stores the plain number. Changing the type clears it.
- **Number formatting**: plain number fields, table columns and extra table
  inputs omit thousands separators by default, so values such as years remain
  unambiguous. Enable **Use thousands separators** when larger values benefit
  from grouping. Currency inputs always retain currency formatting.

## Layout: spanning groups and field lines

In a two-column section, a group's **Position** is column 1, column 2 or **Both
columns** (`span: true`, stored with `column: 1`). A spanning group takes the full
width; groups before and after it keep their own two-column bands, so a section
can read "Insured | Location", then a full-width coverage table, then "— |
Discounts". Section columns sit side by side once the form is at least 52rem
wide.

A fields or stacked repeating group uses **Fields per line** (`field_columns`,
1–4) and equal-width cells, not arbitrary field widths. New groups use
`field_layout: rows`. Fields fill left to right in definition order:

- **Width** (`cell_span`) is 1–4 cells or **Full line**. Full line follows the
  group's capacity when it changes. Reducing capacity clamps numeric widths.
- **Start on a new line** (`new_line`) breaks before that field.
- **Labels** can sit beside or above controls per group (`label_placement`).
  Until explicitly chosen, this inherits Compact/Standard presentation.
- Every line is as tall as its tallest field. Hidden fields keep their cell,
  so later fields never shift when answers change. Entirely hidden lines
  disappear. Explicit blank cells are visual only and never enter output.
- Responsive layout depends on the group's actual width, not the browser
  width. Above-label groups fit two cells at 24rem, three at 36rem and four
  at 48rem. Beside-label groups require 40rem, 60rem and 80rem respectively.
  Four-cell lines collapse to two, then one; three-cell lines collapse to one.
  Spanning controls clamp to available cells. Narrow layouts drop empty cells.
- Tables and repeating **one item per line** layouts continue to lay out
  their own columns and keep `field_columns: 1`.

Older definitions without `field_layout` retain their column metadata. The
renderer pairs their column entries into rows without changing IDs or keys.
The first field-width, new-line or capacity edit converts that group to row
layout, inserting visual blank cells only where needed to preserve positions.
If conversion would exceed 50 fields including blank cells, it reports an error
and leaves the group unchanged. Published definitions and policy snapshots are
never rewritten; no database migration is needed.

Group titles, table and line headers, field rows, table rows and repeat rows all
share one row height (one small control plus the same padding), so a fields
group beside a coverage table lines up row for row. Labels that wrap to two
lines still fit that height. A row grows only for longer labels, validation
messages, the design-mode "Conditional" caption, or taller controls (textareas,
vertical radios, locked values, addresses). Labels centre on the control's
first line.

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
input. During editing and testing, a locked field keeps its real controls:
text/date inputs and every address part remain visible, filled and read-only,
not disabled. Province uses a read-only text input because Select has no
read-only mode. Text remains focusable and copyable; edits and postal-code
formatting cannot override the source.

A lock icon identifies each sourced control, with a caption such as "From
Principal driver · Date of birth" below the label (or below the controls when
the label is hidden). Empty controls show "Load an account" until context is
loaded, then "Not on file". The design canvas uses the source caption as its
placeholder. Issued/read-only views keep their existing text presentation.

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

A table group lays out one coverage per row. New tables put the Included
checkbox before the coverage name:

```text
   Coverage                 Deductible   Limit      Form
☑  Water damage — sewer     $1,000       $50,000    Broad
☐  Glass breakage           $250         $5,000     —
```

Active output nests cell answers under the row key:

```json
{"water": {"included": true, "deductible": 1000, "limit": 50000, "form": "broad"},
 "glass": {"included": false}}
```

- **Included**: select a coverage row and toggle **Show Included checkbox**.
  Rows without a checkbox are always included when visible; any retained
  Included answer on those rows is ignored and excluded from output. On rows
  with a checkbox, unchecked rows are declined. Their cells are
  disabled, and their retained answers are excluded from output and validation.
  `included` appears in output only once it has been answered.
  The table settings still control the shared heading and left/right position.
  Older rows without `included_checkbox` inherit the table's `included_column`
  setting; new rows copy that default, so existing tables keep their behavior.
- **Blank rows**: use **+ Blank row** under the table's Rows list, then move it
  with Up/Down. Blank rows can be duplicated or removed. They add one row of
  spacing in design, test, preview and policy forms, with no labels, keys,
  inputs, Included checkbox, conditions, validation or output values. They
  count toward the table's row limit but not as a coverage when publishing;
  a table with only blank rows cannot be published. If all real coverage rows
  are hidden, blank rows do not keep the table visible.
- **N/A cells** render "—" and are never output or validated. An N/A column
  cannot have row options.
- **Row options** replace a select column's options for one row.
- **Row conditions** may reference regular fields only, never rows or cells. A
  hidden row keeps its answers, like a hidden field.
- **Validation**: a required row requires every applicable cell while the row is
  visible and included. In any included row, selects must hold a current option
  and numbers must be finite.
- **Publishing** requires at least one coverage row, a column or an enabled
  Included checkbox, and a label when any row has that checkbox. Each coverage
  row needs an applicable column, an extra input or its own Included checkbox.
  Every applicable select cell also needs options, either the column's or the
  row's own.
- **Row inputs**: a row can hold up to three extra inputs (text, number or
  currency, each with an optional unit) beside its name, in the order shown.
  They answer by input ID and output under the row next to the cells, for
  example `{"outbuilding": {"included": true, "sq_ft": 240, "deductible": 500}}`.
  They follow the row's Included checkbox and requirement. With a unit, the unit
  replaces the visible label and the input is named "Outbuilding Area, in sq ft".
- **Included position**: `left` (default for new tables) puts the checkbox
  before the coverage name, which becomes its label; `right` draws its own
  column after the last input. Tables saved before this setting existed keep
  `right`. Change it with the table's **Checkbox position** setting.
- **Editing**: a table can change kind only while it is empty. Changing a
  column's type clears its options, its row overrides and its test answers.
  Changing a row input to text clears its unit.

Tables keep one line per coverage with a header row until the container is too
narrow, then stack each coverage into labelled two-column cells. Tables with 1–2
columns stack at 30rem, 3–4 columns at 43rem and 5–6 columns at 56rem. The
breakpoint is the group's width, so a half-width group stacks sooner than a
full-width one.

## Repeating groups

A repeating group (`kind: repeat`) holds template fields that staff fill in once
per item, for example one block per vehicle.

```json
{"vehicles": [{"year": 2019, "make": "Honda"}, {"leased": true, "lessor": "Bank"}]}
```

- **Items**: the form starts with `min_items` items. **Add vehicle** stays
  available until `max_items` ("Up to 3 vehicles.") and moves focus to the new
  item; remove buttons stay disabled at the minimum and return focus to Add.
  Removing an item drops its answers. Output lists every item, even an empty
  one, so positions stay meaningful.
- **Names**: `item_label` names the items in buttons, counts and errors
  ("Add at least 1 vehicle."), with simple plurals and acronyms kept ("ATVs").
  Up to three `title_field_ids` (text, number, currency, date, select or radio)
  extend a stacked item's title, as in "Vehicle 1 · 2019 Honda".
- **Layouts**: `stacked` gives each item a titled block that can use two field
  columns. `line` lists one item per line under column headers, for at most six
  text, number, currency, date, select, checkbox or member picker fields. A
  hidden field leaves its cell empty so columns stay aligned. Below 36rem, line
  items stack with each cell labelled.
- **Answers**: `groupId:items` holds the item IDs; a field in an item answers at
  `itemId:fieldId`. Items are validated one by one, along with the count.
- **Design and read-only**: Design shows one sample item whose fields can be
  selected. Read-only shows the items without Add or Remove, or "No vehicles
  listed."
- **Editing**: a fields group and a repeating group convert into each other while
  none of their fields is published. Drafts may hold an empty group; publishing
  requires a field and the line-layout limits.

## Condition and picker scope

A field inside a repeating group can show or hide on a top-level field or on
another field in the same item; it reads that item's own answer. Top-level
fields and table rows can only use top-level fields, and page rules in forms use
top-level fields only. Blank rows never control anything. A member picker inside
a repeating group can only fill locked fields in the same group, so each vehicle
can name its own driver. The editor refuses a move or type change that would
break a rule or source and explains which to change first.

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

Publishing requires a saved draft and confirmation. Before asking for
confirmation, the editor checks the saved version for publish readiness. Issues
identify the affected structure item where possible; selecting one opens that
item's Properties panel. The check is read-only and publishing revalidates the
same rules to cover concurrent edits. It creates a complete
name/description/definition snapshot, never a pointer to mutable draft JSON.
Subsequent saves do not rewrite that snapshot. Conflicts preserve the open local
draft and require explicit reload/reconciliation rather than overwriting.

Unpublished fields and coverage rows can be duplicated from their Properties
panel. Duplicates receive new identities and collision-free data keys, while
option IDs are regenerated and test answers remain editor-only. The editor keeps
its three-pane layout on wide screens and provides Structure, Canvas and
Properties tabs when the available width is narrow. Structure items remain
button-navigable with arrow, Home and End keys.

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
| 2 | **Form builder**: pinned pages in order, offered specialty pages, whole-form preview; publishing enforces one placement of a component per form | built; verified in a real browser |
| 3 | **Page rules** on form placements | built; verified with backend and frontend contract tests |
| 4 | **Attachment and policy**: nullable line-of-business form assignment, a `form` coverage adapter, policy/location answer persistence, effective-dated changes, review/issue freezing, renewals and admin asset correction. Shared infrastructure, logged in [policy_rewrite_isolation.md](./policy_rewrite_isolation.md) | built; focused lifecycle tests pass |
| 5 | Legacy-definition import, document mapping, calculations, bulk "update dependents" helper | later |

### Policy Rewrite attachment

#### Coded commercial core

New **Commercial Quote** actions now open the separate
`/accounts/:customerCode/policy-rewrite/commercial-quotes/...` path. Its coded
`commercial` adapter owns contracts marked `commercial_schema_version: 1`; it
does not require or render a builder form. Commercial-segment lines other than
Auto/Home are available, even when they retain a legacy template or rewrite
form assignment. An explicit `contract_type: commercial` selects this path on
creation; existing quotes cannot be converted through an update.

The coded core has **Policy Information**, **Customer Information**, **Operations**,
**Location Information**, **Location Coverage**, **Non-Location Coverages**, and
**Liability** tabs:

- Policy Information retains shared policy metadata and named insured selection.
  Read-only Branch, Broker Name and Broker Phone resolve from the quote's assigned
  branch/writing user (or the account assignments before first save), using the
  user's Personal Info name and phone, never the logged-in operator.
- Broker Declaration records an optional month/year (`YYYY-MM`, displayed by a
  month control) and nullable Yes/No for new business to the office. Unanswered
  is distinct from No.
- Customer Name displays every selected named insured, not the account name and
  not an independently editable name.
- Customer Information copies the **Customer Information** component's layout
  and fields: sourced, read-only account Postal Address; Credit Consent; conditional
  consent-holder names/date of birth; phone; and home address. Broker Declaration
  is shown only on Policy Information. The builder component is unchanged.
- Consent/contact details are policy answers, not updates to shared members.
  All Credit Consent details (names, date of birth, phone and home address)
  are hidden until consent is checked, including on read-only views. Hiding them
  retains their answers. A single date control replaces the draft component's
  separate day/month/year inputs.
- Customer Information preserves the source's stacked, blue-tinted groups,
  title bands, compact inline labels, row dividers and small controls. Consent
  names share a three-cell row when wide enough; addresses retain the source's
  street lines and responsive city/province/postal-code grid. Customer Name
  remains sourced from named insureds and Broker Declaration stays on Policy
  Information.

Customer Information also includes six coded groups: **Website**, **Experience**,
**Current or Most Recent Policy for This Particular Risk**, **Other Policies Held
by Insured**, **Commercial Insurance History**, and **Claims Information (5 Years)**.
The two policy lists and claims are independently repeatable, with stable row IDs,
add/remove controls and responsive stacked fields on narrow screens. Broker,
insurer and policy type are free-text historical answers, not links or writes to
shared policy records. Premiums, payments and reserves are optional CAD amounts.

The same business/customer information tab includes **Loss Payees**, a repeatable
Name and Address / Interest group stored at `customer_information.loss_payees.rows`.
Each entry has a stable ID; both answers are optional free text, not updates to
shared contacts. Older contracts default to no entries. Add/remove and read-only
behavior follows the existing repeaters across quote, detail, corrections and
changes. Document mappings expose `contract.customer_information.loss_payees.rows[].name_address`
and `.interest`; the contractor PDF's three existing slots map to indices 0–2.
The application list is not capped to the PDF's capacity, and the PDF is unchanged.

The new answers live under `customer_information` in the commercial contract.
Old contracts without that object remain editable; blank defaults are supplied
without migrating existing snapshots. Yes/No answers are nullable and clearable.
Different-name details, insurance-history explanations, Other Explanation text
and open-claim reserves are conditional; hidden values are retained. The New
Venture, Without Insurance and No Losses checkboxes are **section-level** answers:
they do not hide, disable or delete the repeated entries. Claims notes remain
available independently. Fields capture information rather than imposing new
mandatory issue requirements. The existing lifecycle carries these answers
through quote save, review/issue, corrections, changes and renewal.

These values are stored in the existing quote contract JSON and shared
review/issue, change, renewal and asset-correction snapshots; no migration is
required. Postal Address is resolved while preparing quotes/reviews and retained
in issued snapshots. Blank answers do not block issue. Existing form-backed
quotes retain their pinned forms and their original routes and editors; no
existing policy or builder definition is migrated or rewritten. The quote,
detail and correction page scaffolds are shared, but commercial renders coded
components rather than resolving builder definitions.

**Non-Location Coverages** extracts the **Multi-Peril Coverage** and **Crime
Coverage** drafts (components 7 and 6 in remote_dev_18). Multi-Peril retains its
Contractors Equipment, Tool and Installation Floater tables. Crime retains its
Comprehensive 3D sections, Form A/B, Third Party/Client Extension and Social
Engineering rows. The source's blue Multi-Peril groups, neutral Crime group,
left-of-label checkboxes, non-applicable cells and blank rows are preserved.

The supplied `Business_interruption.png` and `equipment_breakdown.png` are
recreated as editable **Business Interruption** and **Equipment Breakdown**
sections, not embedded images. Their coverage wording, explanatory notes and
coverage/Co-Ins/Limit or coverage/Deductible/Limit columns are retained, with
stacked controls on narrow screens and left-hand checkboxes.

- Business Interruption has a single optional profits basis: Actual Loss
  Sustained or Specified Limit, never both. Each form records one indemnity
  period (12, 18 or 24 months) and one ordinary-payroll duration (90 or 180 days).
  Switching forms, durations or checkboxes preserves previously entered answers
  and amounts; inactive form controls and unselected limits are disabled.
- Actual Loss Sustained and its payroll rows display fixed ALS wording and N/A
  co-insurance, not money inputs. Specified Limit displays fixed 100% co-insurance;
  its payroll rows display 80%. Gross Rent displays 100%. Extensions, Extra Expense
  and Other retain their own selection and limits; Other also records a description
  and co-insurance. These amounts do not affect the policy premium or ledger.
- Equipment Breakdown records deductible/limit, production machinery, consequential
  loss/spoilage limit, three nullable alarm/monitoring/backup-power answers and
  Business Interruption Follow Forms. The three follow-up questions always remain
  visible, regardless of the $25,000 threshold or spoilage checkbox. Image wording
  about worksheets, matching limits or supplements remains guidance, not new
  mandatory save/issue validation or automatic document generation.
- The optional `non_location_coverages.business_interruption` and
  `non_location_coverages.equipment_breakdown` objects use existing contract JSON
  and are retained through save, review/issue, corrections, changes and renewal.
  Existing contracts stay valid without adding those objects or migrating data.
  The original image files and builder definitions are unchanged.

The four Non-Location sections (Multi-Peril, Crime, Business Interruption and
Equipment Breakdown) expand/collapse independently and start expanded. Collapsing
only hides the section; it does not clear answers or change the contract. The
same toggles remain available when viewing read-only policies.

**Liability** extracts **All-Risks Liability** (component 1): Operation,
side-by-side Type of Insurance/Coverages, and the two-column Coverage Extensions
group, stacking on narrower screens. Claims Made and Occurrence remain independent
checkboxes, as do the source's insurance options and coverage rows. Crane/lift
details remain optional free text, matching the source controls. Obvious spelling
errors in source labels are corrected without changing their meaning.
Type of Insurance options and Coverage Extensions retain the source's checkbox
on the left and label on the right, including on narrow screens. Credit Consent
keeps its separate source layout with the label before the checkbox.

The Liability tab also records **Other Policies - Auto Insurance** and **Other
Policies - Excess Insurance**. Each is one optional, manually entered record at
`liability.auto_insurance` / `liability.excess_insurance`: certificate inclusion,
insurer, policy number and its own effective/expiry dates. Auto records Described,
All Owned and Leased Automobiles and separate deductible/limit pairs for combined
liability, bodily injury per person/per accident and property damage. Excess has
separate each-occurrence and aggregate deductible/limit pairs.

These are information-only records, not links to account policies and not new
policy, premium or commission entries. Clearing certificate inclusion retains
the recorded details and amounts. The certificate mappings blank that policy's
output while inclusion is unchecked. Existing commercial contracts default to
blank records; all fields remain optional. The shared commercial Liability
component and contract serializer carry them through quote save, review/issue,
read-only views, corrections, changes and renewal, without a migration.

Answers are stored under `non_location_coverages` and `liability` in the existing
commercial contract JSON, with explicit coded keys for source rows that have
blank builder keys. Unchecking a coverage retains its deductible/limit and
disables the amount inputs. All fields are optional; old contracts default blank
without rewriting snapshots or adding issue requirements. Quote editing,
read-only issued/latest/change views, audited corrections, changes and renewals
carry these answers. No migration or builder definition changes are required.

**Operations** extracts component 5 from remote_dev_18, retaining the ten blue
groups, source order, compact inline labels, full-width description, numbered
Operations and Revenue line repeater, subcontracting question spans and two-column
high-hazard checklist. High-hazard and professional-liability checkboxes precede
their labels. Source Yes/No radio controls remain nullable radios; the three
source Yes/No checkbox groups remain independent checkbox selections, not radios.
The foreign-country operations question and revenue/percentage/limit controls stay
free text, as authored. Follow-up fields remain visible because the source defines
no visibility rules; changing an answer does not clear recorded details.

Answers live under optional `operations` in the commercial contract. A blank
one-row revenue list defaults deterministically to ID `initial-operation`, scoped
to that contract; added rows receive stable UUIDs. The source's 1–10 row bounds
are preserved, with blank answers allowed. Revenue figures are recorded information,
not policy premium or financial ledger inputs. Quote save/review/issue, read-only
detail, corrections, changes and renewal preserve the full object and row IDs.
Existing contracts default blank without a database migration. The separate
Liability description is not synchronized or overwritten.

Specialty builder pages will be integrated into
this new contract in a later slice;
the existing form-backed specialty workflow is not changed by this first slice.

The coded `RewriteCommercialLocationCoverages.vue` component extracts
the **Location Coverages** draft (component 8 in remote_dev_18) without modifying
it. It preserves Building, Condo, Electronic Data Processing and Sign Floater
tables, left-of-label checkboxes, non-applicable cells, label-only rows and
spacers. Blue tinted groups/title bands, compact row rhythm, column proportions,
aligned checkbox placeholders and responsive stacked rows match the source
renderer. Unchecked coverage rows retain their values and disable their amount
inputs. Laptop count and CAD value are dedicated inputs rather than coverage
amount rows. Co-insurance stays free text; clearing or unchecking a row does not
silently erase its other answers. All fields are optional.

**Location Information** extracts component 3, preserving its compact blue
groups: Location/visit details on the left, Construction Details on the right,
then Protection and Occupancy, Occupancy & Exposures, and Renovations. The
source's field-column placement, exposure triplets, full-width rows and
renovation date pair are retained, stacking on narrower screens. Protection's
second field column remains empty as in the draft. Spelling errors are corrected.

The **Location Information** and **Location Coverage** tabs share a selected
location. Staff can add separate buildings and confirm removal of a building
and its recorded coverage. Each location has a stable `location_id`, an independent
address, information and coverage model under `locations` in the commercial
contract JSON. Coverage is now **live and saved per location**, replacing the
earlier read-only preview. Switching locations never copies or combines answers.
Location addresses do not update shared account/member addresses.

Old contracts without locations default to an empty list; no location is
required to save or issue. A new location starts with Ontario as the source
address's default province. Dates remain optional ISO calendar dates and the
source's free-text area, distance/year and renovation-value controls remain text.
Inside/Outside is shown only when the broker visited; the non-operational
explanation is shown only for No. Hiding retains answers. Other follow-up
questions retain their source visibility rather than introducing new rules.
Blank source field/option keys receive explicit coded identifiers; existing
Complete/Partial, assessment, Yes/No and Insured/Contractor labels retain their
meaning. New answers persist through review/issue, corrections, effective-dated
changes and renewal. No migration, builder runtime or remote database writes.

##### Location dropdown choices still to define

The user will provide these **17 lists later**. Until then their dropdowns are
disabled and labelled **Options to be configured**; no choices are invented.

| Group | Missing choices |
|---|---|
| Construction Details | Exterior Walls; Floors; Basement; Roof Construction; Roof Covering; Roofing Update Details; Electrical System; Plumbing; Primary Heating; Heating Fuel |
| Protection and Occupancy | Distance to Fire Hydrant; Distance to Fire Hall; Extinguishing Agent; Fire Alarm Type; Burglar Alarm Type; Safe Type; Safe Class/Rating |

Roofing Update Details has an unusable combined **Complete Partial** label and
a blank entry in the source; it remains on the missing-list backlog. Electrical,
Plumbing and Heating Update Details already have separate Complete/Partial
choices and are usable. Broker Assessment already has Excellent, Very Good,
Good, Average and Fair. These lists are coded locally, not linked to the builder.

Evidence: `tests/test_policy_rewrite_commercial.py`, the commercial component
tests, and the quote/detail/change page tests cover persistence, assigned broker
sources, optional answers, frozen addresses, same-line coexistence with existing
form contracts, changes, renewals and audited corrections.

#### Existing form-backed path

An administrator assigns a published form to a line of business in Lines of
Business. New rewrite quotes pin that published form version; later form
publishes do not change existing contracts. The `form` line adapter persists
policy-wide answers separately from each location's answers and stable location
IDs. For now, one Canadian address represents one building; account addresses
may be copied into locations but are independent values. The shared policy
change flow adds, edits or removes locations effective-dated, and renewals carry
forward locations from the expiring contract.

The policy editor renders regular pages and policy-added specialty pages. Blank
answers do not block issue. Account/member-backed locked values remain live while
quoting and are frozen into review/issue snapshots; repeating-group member
pickers and their locked fields are frozen per item as well. Form-backed changes
use the shared review/issue lifecycle and preserve the pinned form version.

Administrator-only **Edit assets** corrects an issued form-backed contract
without creating a policy change or financial transaction. Corrections append
`asset_baseline` / `asset_edit` revisions and become the baseline for subsequent
rewrite lifecycle work. The UI is separate from the builder and lives in
Policy Rewrite; legacy policy screens and other commercial coverage paths are
unchanged.

Form-backed quotes keep policy metadata on a **Policy Information** tab and
coverage answers on a separate **Coverage** tab, using the shared Auto/Home
policy-information panel. The line of business selects the assigned form and is
locked after the quote is first saved; changing it before save confirms before
discarding entered form answers. Insurer agreements are filtered by line and
insurer. Renewal identity fields remain locked, while term expiry and premium
can be updated. Form-backed policy changes can update named insureds and mailing
address without changing the saved insurer, policy number or term.

Issued form-backed policies present **Policy Information**, **Coverage** and
**Documents** tabs. Documents can be viewed, downloaded and generated from issued
or cancellation snapshots. Rewrite document templates explicitly select a
published form/version; their common fields remain available alongside the
published-key form fields. Prebuilt Commercial is a separate document source
and includes its coded sections and repeating locations. See
[Templates & Document Generation](templates.md) for scoping and mapping paths.

Policy endpoints:

- `GET /api/accounts/:customer_code/policy-rewrite/lines/:line_id/coverage-form`
  loads the assigned form for a new quote.
- `GET /api/policy-rewrite/quotes/:quote_id/coverage-form` loads the pinned form
  and current contract.
- `PUT /api/accounts/:customer_code/policy-rewrite/quotes/:quote_id/assets`
  saves an admin asset correction with an optimistic version token.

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
  `details` must read that shape. `failureBody` in `pagesApi.ts` accepts both
  shapes and is shared by `pageFailure` and the forms' `formFailure`; their tests
  send a 409 through the real interceptor.

### Forms

A form is an ordered list of pinned **regular** pages plus the **specialty**
pages it offers. Nothing consumes forms yet: attaching one to a line of business
and answering it on a policy is milestone 4.

Routes (administrator only), with a Components / Pages / Forms tab bar shared by
the three libraries:

- `/admin/coverage-builder-rewrite/forms`: form library
- `/admin/coverage-builder-rewrite/forms/new`: new form
- `/admin/coverage-builder-rewrite/forms/:id`: draft editor

Backend: routes in `app/api/coverage_builder_rewrite.py` (a third blueprint,
`forms_bp`), `app/api/coverage_builder_rewrite_form_schemas.py`,
`app/services/coverage_builder_rewrite_forms.py` and migration
`coverage_builder_rewrite_003`. Frontend, in the module directory:
`pages/CoverageRewriteFormLibraryPage.vue`, `pages/CoverageRewriteFormEditorPage.vue`,
`components/CoverageRewriteFormPageSection.vue`,
`components/CoverageRewriteFormPreview.vue`, `services/formsApi.ts` and
`services/formDefinition.ts`.

API paths are under `/api/coverage-builder-rewrite/forms`, with the same
envelope, errors, optimistic `version` token and publish flow as pages:

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | List summaries (page count, specialty count, status) |
| POST | `/` | Create draft |
| GET | `/:id` | Draft, version summaries and resolved pages |
| PUT | `/:id` | Save full draft, with `version` token |
| POST | `/:id/publish` | Publish saved draft, with `version` token |
| GET | `/:id/versions/:number` | Read an immutable snapshot and its resolved pages |

```text
Form draft: name + description + definition
  Definition: schema_version + pages[] + specialty_pages[]
    Placement: id + key + page_id + version + optional show_when
    show_when: earlier page placement + component placement + field + typed condition
```

- `id` is a permanent UUID for the placement. `key` names the placement within
  the form (`^[a-z][a-z0-9_]*$`, at most 100 characters) and is the namespace for
  that page's answers. Ids and keys are unique across both lists.
- `page_id` and `version` pin one **published** page version. `pages` accept only
  `standard` pages and `specialty_pages` only `specialty` pages. A pin that does
  not exist or has the wrong kind is a 422 on save whose `details` map placement
  ids to messages.
- A page can be placed at most once per form (across both lists), and each list
  has at most 50 placements.
- A regular page may have one `show_when` condition. It names a field by the
  earlier regular page placement, component placement and stable field id, then
  reuses that field's typed `equals`, `not_equals`, `truthy` or `falsy` operator.
  The API rejects forward, missing, mismatched and specialty-page references,
  including values that do not match the controller's type or current options.
  Specialty pages remain manually offered; they cannot have page rules.
- Rules are stored in the form's JSON definition, so milestone 3 needs no new
  database migration. They are part of the immutable published form snapshot.
- Identity is checked against every published version of the form, as for pages:
  a published placement's `key` and `page_id` cannot change, a key stays reserved
  after its placement is removed, and only `version` may move. A violation is a
  409 `Version conflict` whose `details` map placement ids to messages.
- A stale `version` token is a 409 `Version conflict` with
  `details: {current_version, provided_version}`, and the open draft is kept.
- Publishing needs at least one regular page and refuses a component that sits
  on more than one of the form's pages (regular or specialty), so a component's
  answers are asked once. That is a 422 whose `details` are keyed by the involved
  page placement ids, for example `"Dwelling" is also on "Roof" and "Water damage".`
  A draft with duplicates can still be saved. Publishing an unchanged draft is a
  409 ("The saved draft has no unpublished changes."), and a failed publish
  leaves no version row.
- The full form response (not the list or `versions/:number`) carries `pages[]`,
  one resolved page per placement (placement id, page id, name, kind, pinned
  version, `latest_version`, `update_available` and its pinned components), plus
  `published_placements` (`[{id, key, page_id}]`) for locking published keys. It
  lists `versions` newest first. Published snapshots store only the pins.

Editor behaviour:

- Two lists: **Pages** (always part of the form, in order) and **Specialty pages**
  (offered; staff add one from a list on the policy). Each picker offers the
  latest published version of pages of the right kind that are not already on the
  form, and hints at unpublished pages that are not listed.
- Each row shows the pinned version and its components, move and remove
  controls, the placement key (locked once published), "Version N is available."
  with **Update to vN**, and a per-row warning when it shares a component with
  another page. A banner repeats that warning, and Publish stays disabled while
  it applies (the backend enforces it regardless).
- The preview shows one page at a time as tabs: every regular page, plus
  specialty pages added from **Add specialty page to preview** and dropped with
  **Remove from preview**, as staff will do on a policy. One iframe is reused,
  each page keeps its own test answers (in editor memory only, never saved) and
  the Test account control appears once a loaded page uses account or member data.
  A regular page with a rule appears only when the earlier controller page and
  controller field are visible and the typed answer matches. Hidden page answers
  are retained, and a page whose rule cannot be evaluated is not shown; the
  preview reports the load or rule error. The shown page stays active when pages
  are reordered.
- Pinned page definitions load lazily: the active tab, the pages needed to
  evaluate existing rules, and (on demand) earlier pages used to configure a rule
  are fetched and cached.
- The leave, `beforeunload` and reload guards, conflict handling and focus
  management match the page editor. Removing a row moves focus to the
  neighbouring row's remove button or the picker, moving a row keeps focus on its
  control, and a status line announces both. The editor sits in the app's
  `keep-alive` tab cache, so choosing "Leave" keeps an unsaved draft in that tab
  until it is closed, as in the component and page editors.
- Long unbroken names wrap in the headings, rows, library and history dialog, and
  preview tab names truncate at 16rem with the full name in a tooltip.

## Rollout

Apply the additive builder migrations (`coverage_builder_rewrite_001` for
components, `coverage_builder_rewrite_002` for pages, `coverage_builder_rewrite_003`
for forms and `coverage_builder_rewrite_004` for line assignment and asset
revision types) through the normal application deployment process before using
the library. Implementation verification uses only the disposable test
database; it does not apply migrations to an application database. The migrations
do not enroll, import, or seed existing policies.

Frontend tests live alongside the rewrite services/components/pages. Backend
tests are in `tests/test_coverage_builder_rewrite.py`,
`tests/test_coverage_builder_rewrite_pages.py` and
`tests/test_coverage_builder_rewrite_forms.py`. Policy adapter and lifecycle
tests are in `tests/test_policy_rewrite_form_lines.py` and
`tests/test_policy_rewrite_form_lifecycle.py`. Legacy builder regression tests
remain in place and should run alongside this module's focused tests.
## Commercial document answer handling

The coded Commercial current-insurance situation is a single choice (New
Venture, Currently Without Insurance, or Other). Its existing boolean JSON
fields are retained for compatibility; the editor sets them exclusively and
the backend rejects conflicting submissions. Operations Yes/No answer lists
retain their list shape but accept at most one answer and use radio controls.
Old conflicting answers remain visible as a correction-required state, never
silently prioritized. Genuine multi-select coverage lists remain multi-select.

Commercial document context suppresses credit-consent identity/address values
when consent is unchecked without changing saved answers. The
`home_address_display` and current-policy `insurance_situation` helpers support
PDF formatting/option rules. See [Templates](templates.md#typed-pdf-mappings-and-onboarding-a-new-pdf)
for the reusable PDF normalization and mapping-validation workflow.
