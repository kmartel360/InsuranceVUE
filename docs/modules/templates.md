# Templates & Document Generation Module

The system provides two distinct but related template systems:

1. **Client Document Templates** — admins upload `.docx` or `.pdf` template files, map Jinja2/AcroForm variables to database fields, and generate client-specific documents on demand (pink slips, certificates, renewal letters, etc.).
2. **Commercial Application Template Management** — manages the section library, wizard steps, and application types that power the 8-step commercial insurance application wizard (separate from client document generation).

This document covers both.

### Current frontend boundary

The legacy commercial application/template-management dashboard is retired and
redirects to Coverage Builder Rewrite. Old policy-template records are not
silently converted or treated as rewrite template IDs.

**General Document Templates** now manages account-only documents. Uploads no
longer offer legacy policy requirements, coverage/template assignments, policy
filters, automatic policy change-letter hooks or the legacy Auto starter file.
Account field mapping and suggestions are restricted to shared account/Member
and additional-interest sources; legacy policy/Auto/Home/commercial sources,
policy test pickers and old repeater references are removed. A bookmark to an
old policy template's mapping page opens the rewrite template library instead.
Account generation also rejects old policy-dependent mappings explicitly.

**Policy Document Templates** remains the rewrite-only policy template manager
described below. Generate policy documents from the corresponding saved quote
or issued policy, not from an account dialog using legacy policy IDs.

Schema maintenance note (2026-11-02): the forward migration
[schema_index_names_001](../../migrations/versions/schema_index_names_001.py)
renames legacy `commapp_*` index names on `coverage_templates`,
`template_sections`, and `template_section_components` to match their current
table names. It preserves index definitions, uniqueness, and data; no template
workflow or API contract changes.

---

## Rewrite policy document backend

The rewrite uses separate templates (`policy_rewrite_document_templates`) and
the services in `app/services/policy/rewrite_documents/`. Legacy templates are
not migrated or used by the rewrite.

### API

All paths below are relative to `/api`. Template uploads/settings/source-file
downloads require an admin. Other operations require authentication; policy
operations also enforce the account's existing branch/brokerage scope.

| Method | Path | Purpose |
|---|---|---|
| GET | `/policy-rewrite/document-templates` | List active templates; filter by `purpose`, `contract_type`, or `line_of_business_id`. Shared templates are included, and a built-in that has an active branded replacement is left out so one document is not listed twice. Admins may request `include_inactive=true` to get every template, including inactive ones and replaced built-ins. |
| POST | `/policy-rewrite/document-templates` | Upload a `.docx` or fillable `.pdf`: multipart `file` plus a JSON `metadata` string. |
| GET | `/policy-rewrite/document-templates/<id>` | Settings and extracted Word variables/PDF field names (`template_fields`). |
| GET | `/policy-rewrite/document-templates/<id>/file` | Download the template source (admin only). |
| PUT | `/policy-rewrite/document-templates/<id>` | Update settings, mappings, inputs, or `is_active` with JSON. Deactivate rather than delete. |
| GET | `/policy-rewrite/document-field-catalogue` | Admin-only field picker for the explicit source, optionally restricted to a line. Forms also require `form_id` and `form_version`. See "Line field catalogue" below. |
| GET | `/accounts/<code>/policy-rewrite/quotes/<id>/document-fields?revision_id=<id>` | Fields and stable-key vehicle/location choices. Supply exactly one of `revision_id`, `cancellation_id`, or `saved_quote=true`. |
| GET | `/accounts/<code>/policy-rewrite/quotes/<id>/documents` | List generated documents for this rewrite policy. |
| POST | `/accounts/<code>/policy-rewrite/quotes/<id>/documents` | Generate from current saved quote/policy values without reviewing or issuing it. |
| POST | `/accounts/<code>/policy-rewrite/quotes/<id>/revisions/<revision_id>/documents` | Generate from an immutable `issue` or `change_issue` revision. |
| POST | `/accounts/<code>/policy-rewrite/quotes/<id>/cancellations/<cancellation_id>/documents` | Generate a cancellation letter from its saved cancellation snapshot. |
| POST | `/accounts/<code>/policy-rewrite/quotes/<id>/liability-slips` | Generate one flattened, automatically paginated liability-slip PDF for selected Auto vehicles. |

### Dedicated Auto liability slips

The Auto detail toolbar offers **Liability slips** beside Policy Change and View
financials, plus **Generate document** for ordinary templates. Saved Auto quote
editors also offer both actions. Rewrite policy rows in the account Policies tab
and saved quote rows in Quotes offer the general document action alongside their
existing coverage, renewal and issue controls. Home, prebuilt Commercial and
Forms detail toolbars offer the general action too. Legacy frontend actions
are retired; legacy backend APIs are unchanged.

Liability slips use the packaged, fillable single-card master in
`app/services/policy/rewrite_documents/assets/liability_slip.pdf`, preserving the
supplied bilingual wording. They do not require a template upload or fixed
vehicle-index mappings. Staff choose current saved quote/policy details or an
immutable issue/change-issue revision, then select one, several or all vehicles.
Each selected vehicle receives **one slip**, using that source's policy effective
and expiry dates. Quotes are allowed; generation never reviews or issues a quote,
changes a policy, or includes unsaved editor values.

The request contains `vehicle_keys` and exactly one of `saved_quote: true` or
`revision_id`. Current-saved requests also require `version`, obtained as
`quote_version` from `document-fields`; a stale source is `409` and must be
reloaded explicitly. Keys must be distinct and belong to that saved source.
Review and cancellation snapshots are not liability-slip sources.

The renderer fills uniquely named cards in one pdftk invocation, flattens them,
and lays out **four per Letter page**, with no fixed vehicle-count limit and
unused final-page slots completely blank. Long saved values auto-fit their
fields. One `Document` is saved in this rewrite policy's Documents panel, with
the selected revision (or current quote version in the audit) and vehicle keys.
An active client-document category named by the existing
`liability_slip_category_name` setting (default `LIABILITY SLIP`) is required;
missing/inactive configuration produces an explicit error. No category is
silently substituted or created. Opening the saved PDF can be retried without
generating another copy.

Upload metadata includes `name`, `purpose`, `document_category_id`, optional
`description`, `selection_type` (`policy`, `vehicle`, `location`; default `policy`),
`contract_type` (`commercial`, `auto`, `home`, `form`, `template`,
or null for shared), `line_of_business_id`, `field_mappings`, `input_fields`, and optionally
`replaces_template_id`. Purposes are `declarations`, `change_letter`,
`cancellation_letter`, `renewal_letter`, `pink_card`, `certificate`,
`insurer_form`, and `other`. A replacement must target a built-in template and
retain its purpose and scope; a partial unique index allows at most one active
replacement. Generating from the built-in ID automatically selects its active
replacement.

The admin source picker distinguishes **Forms**, **Commercial (prebuilt)**,
**Auto (prebuilt)** and **Home (prebuilt)**. Common policy, named-insured, insurer
and mailing-address fields remain available for every source. **Shared / all
sources** supports generic documents without making four copies. The older
`template` adapter is explicitly labelled **Legacy coverage-template lines**;
existing templates and saved line-only scopes are retained, not converted.

Forms templates require a specific published `form_id` / `form_version` pair.
The composite foreign key uses `RESTRICT`, so removing a referenced published
version cannot silently broaden a template into a shared document. The nullable
columns are added by `rewrite_document_sources_001`; existing templates are
unchanged. When changing a Forms template to another source, clear both pin
fields. A branded replacement retains the pin as well as purpose/type/line.

Generation is available for saved unissued quotes as well as issued policies.
The current-saved source uses saved quote values and resolved account addresses
for an unissued quote. For an issued policy it uses the latest active recorded
change and its asset corrections, or the corrected opening snapshot when no
active change exists, rather than the original quote draft. It never includes
unsaved editor changes or changes lifecycle state. Issued
revision and cancellation sources retain their immutable snapshots.
Purpose alone does not prevent preparing a document from a saved quote: change
and cancellation templates using only common fields can be generated for signing
too. Fields under `change.*` / `cancellation.*` still require the corresponding
saved event; unavailable event values are rejected, never invented.
Cancellation letters can also use a cancellation snapshot; a cancellation that was later
rescinded or reinstated is rejected with `409` because it is no longer in
effect. Generated filenames combine the template name and policy number,
shortened to 120 characters, with a unique suffix.

### Commercial certificate of liability

The supplied certificate is prepared as a separate
[`Certificate_of_Liability_Ready.pdf`](../../Certificate_of_Liability_Ready.pdf);
the original is unchanged. The one-page wording/layout is retained. The revised
master normalizes 73 original fields, adds missing Auto/Excess limits, Excess
policy number, address lines, notice days and brokerage/authorization fields,
and clears every prechecked box. Printed example brokerage and authorization
values are removed; the signature area is left blank, not automatically signed.

[`Certificate_of_Liability_template.json`](../../Certificate_of_Liability_template.json)
is reviewed upload metadata for **Commercial (prebuilt)**, **whole policy**,
purpose **Certificate**. Add the chosen active client-document
`document_category_id` before using it as upload API metadata. It is not a
database seed and nothing is automatically uploaded or activated.
The editor's advanced JSON importer reads mappings only, not this full metadata
package. For a complete setup, use the upload API metadata or also configure the
questions and explicit Leave blank assignments in the editor.
[`Certificate_of_Liability_field_matching.csv`](../../Certificate_of_Liability_field_matching.csv)
lists every original/revised name, source and assignment:

- **76 data-driven targets:** CGL policy/insurer/dates, named insured and mailing
  address, liability operations/options/limits, account code, assigned broker
  helpers, assigned brokerage name and branch office address, generation date,
  and the separately recorded Auto/Excess insurance.
  Their own insurer, number and dates are never taken from the CGL policy.
- **17 targets from 7 questions:** certificate holder and additional-insured
  contact pickers (including both address lines), two certificate description
  lines, integer cancellation-notice days (0–365), and fax/email answers.
  Questions have
  sections/widths and are entered only when generating; answers are not saved on
  the policy or in document audits.

- **9 explicitly blank targets:** two unconfigured custom coverage rows and the
  signature area. The generic printed Other Liability row is also unconfigured;
  no coverage or authorization is invented. Administrators may deliberately
  configure those fields later.

Optional generation inputs, including either certificate description line, may
be omitted or sent as `null` to leave the corresponding PDF fields blank.
Required template inputs still reject `null`.

For an existing certificate template, explicitly remap the four brokerage
fields; JSON import does not overwrite existing mappings. Use
`policy.brokerage_name` for `brokerage_name` and `addresses.branch.street_display`,
`addresses.branch.city_province`, and `addresses.branch.postal_code` for
`brokerage_address1`, `brokerage_city_province`, and `brokerage_postal_code`.
Remove the three old address questions after remapping. The address comes from
the assigned branch, not the brokerage main office or the client's address.

Map the assigned writing agent's email with `policy.broker_email`
(**Assigned Writing Broker Email (helper)** in Data fields). This is the email
on the policy's assigned User record, not the logged-in document operator.
New snapshots preserve it with the existing broker name/phone. Older snapshots
without this field resolve the current email using their saved agent assignment;
no assignment means blank, with no fallback to another user. Reading an older
snapshot does not modify it.

Contact questions also expose **City, Province (combined)**, for example
`input.holder.city_province` or `input.additional_insured.city_province` (using
the question's actual key). This prints `Ottawa, ON`; missing parts are omitted
without stray commas, and an unselected contact stays blank. City and province
remain separately available.

Auto output is gated by `contract.liability.auto_insurance.included`, Excess by
`contract.liability.excess_insurance.included`. Unchecked records keep their saved
details but print no insurer, dates, amounts or selected options. Personal injury
and personal/advertising injury use distinct fields and their own inclusion
checkboxes; neither borrows the other's deductible/limit. Zero deductibles print
as `0.00`, not blank. Amounts use the existing currency formatter; dates use the
existing ISO date order.

This uses the ordinary rewrite template generation workflow, not the dedicated
Auto liability-slip action. The provided
[`Certificate_of_Liability_SAMPLE.pdf`](../../Certificate_of_Liability_SAMPLE.pdf)
is synthetic, flattened and marked **SAMPLE - NOT VALID FOR INSURANCE PURPOSES**.

### Auto application remarks printing

The rewrite Auto **Application Remarks** tab captures the supplied
[`autoremarks.pdf`](../../autoremarks.pdf) questionnaire in one form. The original
is two Letter pages with **no AcroForm fields** and remains unchanged; it cannot
be assigned directly as a fillable template.

- Optional answers live in `contract_data.application_remarks`. Underwriting,
  date/time bound (Toronto), relationships, cross-file, payment, ownership,
  excluded-driver/non-payment details, other operators and vehicle-use
  explanations are recorded independently of lifecycle and financial commands.
- Account Executive prefills from the policy's writing agent and can be
  corrected or explicitly cleared. Saved overrides take precedence; historical
  reports use the broker information in that exact snapshot, not today's profile.
  Vehicle use and business percentage read directly from the selected vehicle
  data; older duplicate remarks percentages are retained but are not used by
  this tab or report. Applicability and explanations remain explicit user answers.
  Recorded driver lapse history is shown as reference only; it never selects
  non-payment or copies an explanation automatically. OPCF 28A remains manual.
- Each vehicle has separate Collision, Comprehensive, All Perils, OPCF 43,
  OPCF 20, OPCF 27, Accident Waiver, Minor Conviction Protection and
  UBI/Telematics discussion answers. Included/Excluded coverage is shown for
  reference, never inferred as Applicable/Declined/Does not qualify. UBI uses
  Accepted/Declined/Does not qualify and does not add a new purchased coverage.
- Vehicle records use `vehicle_key`; document helpers project each matching
  record to `contract.vehicles[].application_remarks.*` before internal keys
  are filtered from the template catalogue. Reordering vehicles does not move
  their answers. Removing/replacing a vehicle removes its draft-specific
  remarks; PDF replacement reports that clearing while retaining policy-wide
  answers.
- Manual confirmations and explanations start blank on renewal; the writing
  agent default and recorded vehicle facts remain available. Predecessor snapshots/source evidence
  remain unchanged. Issued corrections use administrator **Edit assets**,
  preserving the immutable prior revisions and both financial ledgers.
- **Print Application Remarks** downloads one paginated PDF for all vehicles,
  including long notes and repeatable operators. It uses the saved source, not
  unsaved editor input; all quote/policy edits must be saved before printing.
  The original wording, typography, questions, dividers and blank signature
  areas are retained. Page one prints only the selected choice (including
  Yes/No and payment method), rather than all alternatives. Not Applicable
  omits associated details without deleting them; unanswered choices remain
  blank and do not print unconfirmed explanations. A single vehicle keeps the original two-page layout;
  multiple vehicles add native choice rows below each original coverage
  explanation, with up to four vehicles per batch and intact coverage sections
  across pages. Long answers and additional operators/use details are printed
  in numbered continuations referenced from the original spaces, never truncated.
  No signature or agreement is captured/inferred.

`GET /accounts/:customer_code/policy-rewrite/quotes/:quote_id/auto-remarks`
accepts either `saved_quote=true&version=<current version>` or
`revision_id=<recorded revision>`. It checks account scope, rejects stale saved
versions with `409`, and permits exact review/issue/change/asset revisions for
this report only. General template generation retains its issued-revision
restriction. Current-source capture holds a shared quote lock so a correction
cannot change between the version check and snapshot resolution.

The PDF is rendered by
`app/services/policy/rewrite_documents/auto_remarks.py` using existing pypdf and
ReportLab dependencies and the packaged vector master
`app/services/policy/rewrite_documents/assets/auto_remarks_layout.pdf`.
The master preserves original questions and clean reusable coverage fragments;
page-one choice words are removed from its artwork so only recorded selections
are added. Coverage pages retain all original choices and checked selections.
No template upload, category setting, migration or stored Document is needed.
Printing is a read-only download and does not create audit,
policy, lifecycle or financial records. Both the form and print service are
rewrite-owned; legacy templates/forms are unaffected.

[`Auto_Application_Remarks_SAMPLE.pdf`](../../Auto_Application_Remarks_SAMPLE.pdf)
demonstrates one four-vehicle report with independent decisions and unanswered
items. Every page is marked **SAMPLE - NOT VALID FOR INSURANCE PURPOSES**.

### Line field catalogue

`GET /policy-rewrite/document-field-catalogue` lets an admin choose mapping
paths before any policy exists. It returns
`{contract_type, line_of_business_id, fields: [{path, label, type, scope}]}`
from the same definitions the generation context uses, with the same safe-key
filter, so a path offered here is accepted when a template is saved.

- Query: `contract_type` and optionally `line_of_business_id`; Forms require
  `form_id` and `form_version` as well. A line-only request keeps the older
  inferred-source behavior, but the new picker sends the source explicitly.
  This distinguishes prebuilt Commercial from builder Forms even on the same
  line. A source/line mismatch is `422`, an unknown line or published form
  version `404`, and a line that has no rewrite adapter `422`.
  `contract_type=template` without a
  line returns only the template-metadata paths, because the component fields
  depend on the line's live coverage template.
- Template lines list `contract.values.<component>[].<field>` for the line's live
  template including every optional specialty step, plus
  `contract.coverage_template.code`/`.name`. Component fields that look like
  banking data are never listed.
- Prebuilt Commercial fields are derived from its coded contract schema:
  Broker Declaration, Credit Consent, Customer Information/history, Operations,
  repeating locations with Information/Coverage, Non-Location Coverages
  (including Business Interruption and Equipment Breakdown), and Liability.
  Optional fields on older snapshots resolve as blank rather than disappearing
  from the catalogue. Transport coverage named `transit` remains available;
  banking-specific transit-number fields are still excluded.
- Forms use the selected immutable form/page/component definitions, not the
  latest drafts or the form currently assigned to the line. Published data keys
  replace internal answer IDs:
  `contract.policy_answers.<page>.<component>.<field>` and
  `contract.locations[].answers.<page>.<component>.<field>`.
  Repeating groups append `<repeat_key>[]`, addresses expose their five parts,
  and coverage tables expose their row/column and extra-input keys. Static
  labels, spacers, member-picker IDs and N/A table cells are not mappable.
  Account/member-backed fields use only the locked values frozen into the
  selected policy snapshot. Unselected specialty pages supply blank answers.
  Other recorded answers are retained; templates should use the included/choice
  flags when conditionally displaying coverage.
- `scope` is `policy`, `change` (valid only for `change_letter` templates) or
  `cancellation` (valid only for `cancellation_letter` templates); the admin UI
  should offer only scopes that suit the chosen purpose.
- Paths use `[]` for repeated items and `type: "array"` for the list itself.
  Lists need an explicit PDF conversion (membership, join, or single-answer
  choice), not raw object output. For repeated records, pick a scalar and give
  an explicit index (`contract.vehicles[0].make`). Word aliases remain scalar;
  Word templates can loop over lists directly.
- Internal identifiers (`*_id`, vehicle keys), commission data and
  banking-related fields are never offered. The insurer and line names are
  available as `company.name` and `line.name`.

### Template context and mappings

#### Typed PDF mappings and onboarding a new PDF

Existing string mappings remain supported. PDF mappings may also use a validated
rule object; Word aliases remain source-path strings. Rules live in the existing
`field_mappings` JSON column, so this extension needs no additional migration.

```json
{
  "birth_day": {"source": "contract.credit_consent.date_of_birth", "format": "day"},
  "occurrence": {"source": "contract.liability.commercial_liability_type", "contains": "occurrence"},
  "second_payee": {
    "source": "contract.customer_information.loss_payees.rows[1].name_address",
    "blank_if_missing": true
  }
}
```

Rules support `format` (`raw`, `yes_no`, `day`, `month`, `year`, `date`,
`currency`, `number`, `join`), list `contains`, a condition source path `when`,
`blank_if_missing`, and `option_map` (saved answer to exact stored PDF option).
`when` alone means a checked boolean; `when_value` compares another scalar
answer exactly (for example `actual_loss_sustained` for an interruption basis).
Boolean option-map keys are `"true"` / `"false"`. A missing optional row is
blank only when explicitly configured; unknown paths and malformed data still
fail. Date parts accept ISO dates or year-month values; zero amounts are kept.

Template detail includes additive `pdf_fields` metadata: name, type, exact
options, radio classification, pages and warnings. The editor displays these,
offers output rules and status filtering, and accepts a JSON import containing
`field_mappings`. Imports fill only compatible, previously unmapped targets;
existing mappings are never overwritten, skipped entries are counted, and Save
is still required. Changing a source resets its old output rules; canonical
consent/applicant date-part boxes and CGL occurrence/claims-made boxes receive
their matching date or membership rule. Lists are available for PDF membership/join/single-answer
rules, not for direct Word aliases.

Rewrite rendering distinguishes a single checkbox from a choice group.
Booleans select the exact Yes/No state when both exist, while false clears an
ordinary single checkbox. Nullable/unanswered choices are blank. A one-element
answer list may fill a radio group; conflicting answers and unknown options
raise a field-specific error instead of silently selecting the first choice or
turning the answer off. This strict conversion is rewrite-only.

Fixed repeating slots are checked before any document is created. If saved rows
exceed the configured slots, generation returns `409 DOCUMENT_ROW_OVERFLOW`
with counts and a confirmation token. The dialog requires acknowledgement
before resubmitting `overflow_confirmation`. The token is bound to the template
mappings, source/version, asset selection and counts; changed sources require a
new acknowledgement. No continuation pages are generated.

New snapshot `document_details` freeze account primary phone and the assigned
writing broker's branch/name/phone. They are exposed as `policy.account_primary_phone`,
`policy.broker_branch_name`, `policy.broker_name`, and `policy.broker_phone`.
Older immutable snapshots without these details leave them blank rather than
reading today's account or staff profile. Separately, new snapshots freeze
the assigned brokerage name and branch address. Older snapshots that lack
those office details look up the current organization records by the brokerage
and branch IDs saved in the selected snapshot, without rewriting it.
`policy.account_customer_code`,
`policy.generation_date`, and `policy.named_insured_company_name` are also
available; the latter reads only the first saved insured's company name, never
a personal-name fallback. Commercial consent output is suppressed unless
`received` is true, without deleting recorded consent data. The optional helper
`contract.credit_consent.home_address_display` combines entered address parts.

For every new supplied PDF, use the reusable offline command:

```bash
# Separate copy; standardize Yes/No export values and repair actual radio flags.
python -m app.utils.documents.pdf_forms original.pdf \
  --normalize-copy ready.pdf --report normalization.json

# Test every stored choice with the production pdftk/fdfgen renderer and
# validate a draft's field names, source paths, rule schema and output options.
python -m app.utils.documents.pdf_forms ready.pdf \
  --mappings mapping_draft.json --roundtrip --report validation.json

# Also exercise every configured mapping with explicit synthetic QA document
# data, including dates, false answers, optional rows and consent on/off cases.
python -m app.utils.documents.pdf_forms ready.pdf \
  --mappings mapping_draft.json --context qa_context.json --report mapped.json
```

Mapping drafts identify a prebuilt `contract_type` (`commercial`, `auto`,
`home`) and contain `field_mappings`; builder Forms require server-side
validation against their pinned published version. Inspect warnings and
unmapped fields, then test representative saved application values in the UI;
an option roundtrip alone does not establish semantic mapping correctness.
The Automotive Services application uses Commercial, not personal Auto.

Normalization preserves names, pages and printed content. It standardizes only
actual Yes/No option variants, leaves other options unchanged, refuses merged
choices and action-dependent button changes, and never overwrites the original.
An explicitly verified, unsigned field mistakenly typed Signature can be
repaired with `--text-field FIELD` alongside `--normalize-copy`; genuine
signature fields must remain unmapped. `--roundtrip` requires pdftk and fails
explicitly when it is unavailable.

Word templates use Jinja variables and loops over `policy`, `insureds`,
`addresses`, `company`, `line`, `commission_basis`, `contract`, and `input`;
change/cancellation sources also expose their respective event data. Data is
copied from the selected snapshot, not current account/member/quote values,
except `policy.policy_number`: new documents always use the selected term's
current audited policy number (including a binder-to-policy correction).
The selected snapshot and previously generated files are never rewritten.
Auto includes its risk address; Home keeps risk addresses inside its locations.
Word rendering uses an escaping, strict-undefined Jinja sandbox: unavailable
fields fail explicitly rather than producing a misleading blank document. A
field that exists but has no value (`null` in the snapshot, or an optional input
left empty) renders as blank text, never the word "None"; `0` and `false` are
kept as real values.

#### Home binder helpers

Choose **Home (prebuilt)** and **Selected location**. The Home binder helpers use
the exact selected saved location, not the current editor or another address:

| Picker field | Mapping path |
|---|---|
| Risk Address - Full (helper) | `selected_location.risk_address_display` |
| Dwelling Limit (helper) | `selected_location.dwelling_limit` |
| Contents Limit (helper) | `selected_location.contents_limit` |
| Liability Limit (helper) | `selected_location.liability_limit` |
| Base Deductible (helper) | `selected_location.base_deductible` |
| Water Damage Deductible (helper) | `selected_location.water_damage_deductible` |
| Guaranteed Replacement Cost Status (helper) | `selected_location.guaranteed_replacement_cost_status` |
| Endorsements (helper) | `selected_location.endorsements_display` |
| Mortgage Company and Address (helper) | `selected_location.mortgages[].display` |

Guaranteed Replacement Cost prints **Yes**, **No**, or **Not recorded**; an
unanswered field is never presented as a guarantee or as an explicit decline.
The Home binder maps **Yes** to **Included**, labels the selection list
**Included endorsements**, and shows only the base deductible as a separate
deductible field. The recorded per-endorsement deductibles remain in that list.
Coverage rows are authoritative when present; only included limits print.
Older saved locations with no corresponding row can use their recorded property
limit. No new limit is calculated.

Endorsements print only included Sewer Backup, Overland Water, Ground Water and
Above Ground Water Damage, in that order, one per line. Each line includes the
recorded limit and deductible when present. A missing endorsement deductible
uses the recorded location base deductible, matching the Home editor; it does
not invent a value or substitute the separate Water Damage Deductible.
The base helper retains the editor's fallback to older recorded all-peril or
contents deductibles when the newer base field is absent. Zero remains zero.
Mortgage display combines the name and recorded address on separate lines.
Use explicit indexed mortgage slots with `blank_if_missing` so excess mortgage
rows trigger the existing overflow confirmation instead of disappearing silently.

#### Auto binder fields and combined-name helpers

Choose **Auto (prebuilt)** as the template source and **Selected vehicle** under
**Print for**. In **Field mappings**, search
for the labels below rather than selecting a generic coverage row:

| Picker group / field | Mapping path |
|---|---|
| Policy / Named Insureds - Combined Names (helper) | `policy.named_insureds_display` |
| Selected vehicle / Year Make Model (helper) | `selected_vehicle.year_make_model` |
| Selected vehicle / Liability Limit (helper) | `selected_vehicle.liability_limit` |
| Selected vehicle / All Perils Deductible (helper) | `selected_vehicle.all_perils_deductible` |
| Selected vehicle / Collision Deductible (helper) | `selected_vehicle.collision_deductible` |
| Selected vehicle / Comprehensive Deductible (helper) | `selected_vehicle.comprehensive_deductible` |
| Selected vehicle / Endorsements (helper) | `selected_vehicle.endorsements_display` |

The Endorsements helper prints only included selections, one per line, in this order:
`OPCF 5A - Permission to Rent or Lease`, `OPCF 23A - Lienholder Protection`,
`Waiver of Depreciation - 36 months`, and `OPCF 20 - $1,500.00`.
The duration comes from the saved OPCF 43 notes and the dollar limit from
`loss_of_use.limit_amount`; missing values leave only the label. Excluded,
unknown and absent endorsements are omitted; no included selections produce
blank text. Use a multiline PDF text box tall enough for four lines with a
sufficient character limit (or a Word field), with the original/raw output format.

Map once, then choose vehicle 8 (or any other saved vehicle) in **Generate
Document**. Neither a vehicle index nor a coverage index belongs in these mappings:
the helper finds `tpl`, `all_perils`, `collision` or `comprehensive` by code,
independent of coverage-row order.

Amounts are numeric and appear only when that coverage is **included**. Excluded,
unknown and missing coverage amounts are blank; an included zero deductible
remains `0`. Corresponding `liability_status`, `all_perils_status`,
`collision_status` and `comprehensive_status` fields contain `Included`,
`Excluded`, `Unknown`, or `Not specified` if no row was recorded. Retained raw
coverage amounts remain available under the original coverage-list paths.

The shared combined-name helper joins the saved named insureds in order with
` & `, e.g. `Kevin Martel & Stephanie Martel`. Companies use their company name;
blank name parts are skipped. The vehicle helper joins year, make and model,
e.g. `2024 Toyota Corolla`. Helpers read the selected saved source: an immutable
revision/cancellation snapshot, or current saved quote values when explicitly
chosen. They do not modify stored policy data.
They are available to both Word and fillable PDF mappings. Word loops can also
read `vehicle.year_make_model` / `vehicle.liability_limit` while looping over
`contract.vehicles`.

PDF `field_mappings` map AcroForm field names to context paths, e.g.
`{"PolicyNumber": "policy.policy_number", "VIN": "selected_vehicle.vin"}`.
**Selected location** similarly exposes `selected_location.*` for Home,
prebuilt Commercial and pinned Forms. The asset must belong to the exact selected
saved source; missing, foreign, or ambiguous keys are rejected. Switching source
clears the choice, and late responses cannot restore a previous source's options.
Uploaded templates currently select exactly one asset per generation.

The additive `rewrite_document_selection_001` migration defaults existing
templates to **Whole policy / application** without changing their mappings.
Their indexed paths remain supported. Changing Print for requires remapping any
incompatible paths; it does not silently convert fixed indices.
Genuine nested repeaters (drivers, coverage rows, form repeaters) still use `[]`
and require explicit indices for scalar mappings.
There is no page-count limit: uploaded Word/PDF layouts retain their own pages.
PDFs must contain fillable fields; this is not a blank-PDF overlay editor.
Only scalar values can fill a PDF field. Word mappings optionally provide
top-level aliases, e.g. `{"policy_number": "policy.policy_number"}`; aliases
cannot replace reserved namespaces. Unmapped PDFs may be uploaded for
configuration but cannot be generated until at least one field is mapped.

The server rejects a mapping with `422` when it could never resolve:

- `change.*` paths are valid only on `change_letter` templates and
  `cancellation.*` paths only on `cancellation_letter` templates, because those
  namespaces exist only in that kind of letter's context.
- `input.*` paths must name an input the template declares. A text, date,
  number or checkbox input is `input.<key>`; an entity input exposes only its
  contact parts, `input.<key>.<part>` with `part` one of `name`, `address1`,
  `address2`, `city`, `province`, `postal_code`.
- A branded replacement keeps the built-in's `purpose`, `contract_type`,
  selection context, form pin and line exactly; they cannot be edited on a replacement.
- Mappings edited or uploaded for a source must exist in its catalogue (or name
  a declared one-off input). A source change cannot silently keep incompatible
  coverage mappings.

For unmapped fields the editor offers up to three fuzzy suggestions, reusing the
legacy client-side insurance synonym/scoring utility. Only the current permitted
source/purpose catalogue and declared inputs are considered; no legacy resolver
or remote matcher is called. Staff explicitly apply each suggestion, existing
mappings are untouched, and suggestions never guess repeater indices or meaningless
field names such as `undefined_42`.

The template file itself is immutable after upload; upload a new template to
change it. A template whose category was later deactivated cannot be saved,
activated or deactivated until its category is changed, because every update
re-validates the whole template.

### One-off inputs and contacts

Generation accepts `{"template_id": 123, "inputs": {...}}`. Input definitions
contain `key`, `label`, `type` (`text`, `date`, `number`, `checkbox`, `choice`, or `entity`),
optional `required`, and `sensitive` (the generate dialog masks these text
inputs and marks them with a lock icon). Dates
use `YYYY-MM-DD`; numbers must be finite and bounded to 24 digits; checkboxes
require JSON booleans. Unknown fields and invalid/missing required values are
rejected.

Optional `section`, `width` (`full`, `half`, `third`) and `help_text` arrange
questions in document order, with full-width controls on mobile. Choice inputs
declare `options: [{label, value}]`: staff see labels while generation uses the
PDF's exact stored option values. Number inputs may set `min`, `max` and `integer`;
both the dialog and backend enforce these limits. For example, scheduled
withdrawal day is an integer from 1 to 31, not a calendar date. Banking identifiers
must use text inputs so leading zeros survive.

`blank_fields` records PDF fields deliberately left blank, separately from
unfinished assignments. It cannot overlap mapped fields or reference missing
fields. Generation explicitly clears these fields, including any template
defaults. Apply migration `rewrite_document_inputs_001` before starting the
updated backend (`python -m flask --app run.py db upgrade`). Existing mappings,
inputs and documents are retained; all existing templates start with an empty
blank-field list. The extra question metadata uses the existing `input_fields`
JSON column.

For certificate holders and additional insureds, define separate entity inputs
with `entity_type: "additional_interest"`. Each accepts one integer contact ID;
the renderer receives that contact's name and address under `input.<key>`.
The shared authenticated `/additional-interests` search/create endpoints
support selecting existing contacts and adding a new contact from the generate
dialog. Inline contact creation is an explicit persistent contact operation,
separate from transient document inputs.

**No entered input values or rendered context are saved to the database or
generation logs.** This applies to every one-off field, not just fields marked
sensitive. The audit contains only document/source/template IDs, selected
contact/asset IDs, and saved-quote version metadata.
Renderer failures log identifiers and exception type, never raw
renderer messages or tracebacks that could contain input values. Temporary Word
and FDF files are cleaned up; failed generation/audit persistence rolls back the
document record and removes partial output. The generated PDF itself may be
stored.

### Admin screens and the policy Documents panel

The screens live in `frontend-primevue/src/modules/policy-rewrite/` and reach the
API only through `src/services/policyRewriteDocumentsApi.ts`. They share nothing
with the legacy template or client-document screens, and rewrite documents are
listed only in the policy Documents panel, not in the legacy client Documents tab.

**Admin screens** (admin only; linked from Admin, Templates & Documents,
"Rewrite Document Templates"):

- `/admin/policy-rewrite/document-templates` lists each template's name, purpose,
  source (shared, a prebuilt type, a published form version, or an explicitly
  source-qualified line), format, category and
  status, with tags for built-ins and branded replacements. The purpose filter
  works on the loaded rows. "Show inactive templates" requests
  `include_inactive=true`, which also reveals built-ins that a replacement hides.
  Activate and deactivate save immediately and reload the list because they
  change which built-in is visible. Each row can download the source file.
- **Upload template** takes a `.docx` or fillable `.pdf`, a name (suggested from
  the file name), purpose, scope, an active client-document category and an
  optional description. Replacing a built-in sends the built-in's own purpose and
  scope, as the server requires. After upload the app opens the new template on
  its Data-driven fields tab so it can be finished.
- `/admin/policy-rewrite/document-templates/:templateId` (`?tab=settings`,
  `mappings` or `inputs`) edits one template. Settings covers name, description,
  category, purpose and scope; purpose and scope are locked on a replacement.
  The editor opens on **Data-driven fields**, alongside **User-input fields**
  and Settings. **Assign document fields** lists detected fields and lets the
  admin choose Saved data, Ask user, or (PDF only) Leave blank. Unassigned fields
  remain visible. Ask user creates the question and mapping in one step, deriving
  radio options from the PDF; it never guesses a data mapping. Data-driven fields
  connects automatic fields to friendly catalogue labels. Advanced output rules,
  existing Word/contact input bindings and internal keys remain available under
  disclosure controls. User-input fields edits labels, type, sections, widths,
  help, required status, order, choices and numeric limits. Reclassifying the
  last PDF field using a question removes that unused question; shared questions
  are retained. **Preview generation form** uses the actual generation renderer
  with disabled, empty controls and performs no generation or answer storage.
  **Show source PDF** opens an authenticated, read-only PDF reference beside the
  editor on wide screens. It lazy-loads a bundled PDF.js renderer and worker
  (no external viewer/CDN), renders pages at the available width, and supports
  multi-page navigation. Printed areas without AcroForm fields cannot be
  assigned; add those fields to the source PDF first.
  Production nginx explicitly serves `.mjs` workers as `application/javascript`
  and returns 404 for missing modules; an `application/octet-stream` response
  prevents browsers from loading the PDF worker. Rebuild/redeploy the frontend
  image when changing this nginx configuration.
  Save changes sends the edits from all three tabs
  together; Discard changes reverts them. Mapping edits are blocked, rather than
  dropped, while the field list cannot be loaded.

**Policy Documents panel.** Issued Auto, Home, prebuilt Commercial and builder
Form policies have a Documents tab
listing the generated files (view and download) and a **Generate document**
dialog. The dialog offers the templates for the policy's contract type and line,
grouped by purpose, then the snapshot to generate from: an issued revision for
most documents, a policy change for change letters, and a cancellation that is
still in effect for cancellation letters. Saved Auto/Home/Commercial/Form quote
editors also expose **Generate document**. The current saved source is available
for every purpose, with a notice to save editor changes first.
Templates configured for a selected asset show a required vehicle/location picker.
Quote-editor generation immediately opens the saved PDF; an opening failure
offers **Open PDF** to retry without generating another copy.
The template's one-off inputs appear as
a form in which sensitive text is masked and certificate holder and additional
insured are contact pickers that can add a contact inline. After selection, each
picker shows the full contact name and saved mailing address for confirmation
(or **No address on file**). Only the contact ID is sent with the generation
request. Typed values exist
only while the dialog is open. They are cleared on close and after a successful
generation, and are never stored in the database, Pinia, browser storage or logs.
Form templates are filtered by the pinned form/version as well as line, and the
server checks that pin against the selected saved source, not a different
revision or the editor's unsaved values. Automatic change letters use the same matching, preferring
a matching pinned-form template over a generic line/type/shared template.
Legacy coverage-template lines still have no policy page; the API supports them.

### Automatic change letters

Issuing a policy change generates its change letter; this is the only document
that is generated automatically. The issue command
(`POST /accounts/<code>/policy-rewrite/quotes/<id>/changes/<change_id>/issue`)
accepts `generate_change_letter`, a boolean that defaults to `true` and is set by
the issue dialog's "Generate change letter" checkbox (on each time the dialog
opens). Review, reverse and withdraw reject the field with `422`. While it is
true, the response gains a `documents` block next to `version` and `change`; the
block is omitted when it is false and for every other command:

```json
{
  "generated": [{ "template_id": 3, "name": "Change letter", "document_id": 41 }],
  "skipped": [{ "template_id": 4, "name": "Reason letter", "reason": "requires_inputs" }],
  "failed": [{ "template_id": 5, "name": "Broken letter", "message": "The document could not be generated." }]
}
```

- **Which templates:** active `change_letter` templates that suit the policy's
  contract type and line. Only the most specific scope applies: templates for the
  policy's line, otherwise those for its contract type, otherwise shared ones.
  Every template at that scope generates.
- **Skipped, never guessed:** a template with a required one-off input is skipped
  with `requires_inputs`, because nobody is present to type it, and the next
  broader scope is not used instead. Templates needing a vehicle/location
  selection are also skipped with `requires_inputs`. Staff can generate it from the policy's
  Documents tab. No new letter starts after 45 seconds, and the rest are skipped
  with `time_limit`.
- **Never blocks the change:** the change is committed before any letter starts.
  A letter that fails is rolled back on its own and reported in `failed`, with a
  controlled business message or a generic one. The log records only the quote,
  change and template identifiers and the exception type, never the exception
  text. The issued change and the other letters are unaffected, so staff can still
  generate the letter from Documents.
- **Traceable:** each file is saved against the change's `change_issue` revision
  and its audit entry carries `automatic: true`; the same template generated by
  hand is not marked.
- **Synchronous:** letters are written inside the issue request, so issuing takes
  longer by roughly one document conversion per letter. The 45 second budget keeps
  the worst case inside the 120 second gunicorn timeout, because one Word
  conversion may take up to 60 seconds.
- **Nothing is seeded:** no change letter ships built in. Automatic generation
  starts once an admin uploads and activates a `change_letter` template.

The changes page shows one confirmation sentence when letters were added to the
policy's Documents, and a warning that lists every skipped or failed letter with a
pointer to the Documents tab. It uses in-page messages rather than toasts.

### Storage, deployment and remaining work

Template files use the configured `documents.template_storage_path` with a
`policy_rewrite` subdirectory, in one folder per document category:
`policy_rewrite/<category>/<file name>_<8 hex>.<ext>`, for example
`policy_rewrite/certificates/certificate_3f9a1c2e.pdf`. The folder is the
category name in lowercase ASCII with underscores, at most 100 characters
(`category_<id>` when the name has no letters or digits). The file keeps its
uploaded name, sanitized and shortened to 120 characters, and a random
8-character suffix. Files are created exclusively and the name is checked
against every stored template, so an upload never overwrites another file;
downloads still use the original file name. Changing a template's category
copies its file into the new category's folder under a fresh suffix and deletes
the old file only after the change is saved; files outside the template storage
are never deleted. Renaming a category does not move files already stored.
Templates uploaded before this layout keep their existing file until their
category changes.

Generated PDFs use the existing configured client document storage. Output
records reference the rewrite quote and exact revision
or cancellation and template, leaving the legacy `policy_id`/`template_id`
unset. Their FKs use `SET NULL`; no hard-delete API is added for rewrite
templates. Scoped view/download endpoints support the configured storage root.
Legacy lists exclude rewrite documents; reassignment/merging into legacy policy
documents is blocked to preserve the source association and access boundary.

Deploy code and apply `flask db upgrade` for
`rewrite_document_templates_001`. The earlier
`rewrite_snapshot_contract_key_001` now widens Alembic's version column to 64
characters before recording its longer revision name; revision IDs are unchanged.
Validation covers the captured-baseline-to-head upgrade plus a round-trip of the
new document migration. Word rendering needs LibreOffice; PDF forms need
`pdftk`/`fdfgen` (already declared in the production image/dependencies).

The backend ships no built-in documents. Built-in/branded template selection is
supported, but seeding built-ins remains future work. The only lifecycle trigger
is the automatic change letter described above; declarations,
cancellation/renewal letters, certificates, and other forms remain on demand.

## Part 1 — Client Document Templates

### Data Model

#### DocumentTemplate

**DB table:** `document_templates`

| Column | Type | Nullable | Default | Notes |
|---|---|---|---|---|
| `id` | `INTEGER PK` | NO | — | |
| `name` | `VARCHAR(200)` | NO | — | `UNIQUE` |
| `description` | `TEXT` | YES | NULL | |
| `category` | `VARCHAR(100)` | YES | NULL | Indexed. Free-form (e.g. "Auto", "Home", "Commercial") |
| `template_filename` | `VARCHAR(255)` | NO | — | Original upload filename |
| `template_path` | `TEXT` | NO | — | Absolute path to file on disk |
| `file_size` | `INTEGER` | YES | NULL | Bytes |
| `template_type` | `VARCHAR(20)` | NO | `'docx'` | `'docx'` (Word/Jinja2) or `'pdf_form'` (AcroForm PDF) |
| `field_mappings` | `TEXT` | NO | — | JSON blob — see structure below |
| `custom_fields` | `TEXT` | YES | NULL | JSON blob — deprecated, now lives inside `field_mappings` |
| `is_active` | `BOOLEAN` | NO | `True` | Indexed. Soft disable flag |
| `requires_policy` | `BOOLEAN` | NO | `False` | Whether `policy_id` is mandatory at generation time |
| `show_coverages` | `BOOLEAN` | NO | `False` | Show commercial coverage picker in generation UI |
| `show_certificate_holder` | `BOOLEAN` | NO | `False` | Show certificate holder contact picker |
| `show_named_insured` | `BOOLEAN` | NO | `False` | Show named insured contact picker |
| `policy_type` | `VARCHAR(50)` | YES | NULL | Optional LOB filter (e.g. `'auto'`, `'home'`, `'commercial'`) |
| `default_filename_pattern` | `VARCHAR(255)` | YES | NULL | Output filename template |
| `uploaded_at` | `DATETIME` | NO | `utcnow()` | |
| `uploaded_by` | `VARCHAR(128)` | YES | NULL | Email/username of uploader |
| `created_at` / `updated_at` | `DATETIME` | NO | `utcnow()` | |
| `version` | `INTEGER` | NO | `1` | Optimistic locking |

**`field_mappings` JSON structure:**
```json
{
  "extracted_variables": ["policy_number", "vehicle_1_make", "chk_collision"],
  "database_fields": [
    {
      "variable_name": "policy_number",
      "source_table": "policy",
      "source_field": "policy_number"
    }
  ],
  "custom_fields": [
    {
      "name": "certificate_holder_name",
      "field_type": "text",
      "default_value": null,
      "options": []
    }
  ]
}
```

`extracted_variables` is populated automatically on upload. `database_fields` and `custom_fields` are configured by the admin in the field mapping UI.

**Relationships:**
- `documents` → `Document` (back_populates) — generated output files
- `generation_logs` → `DocumentGenerationLog` (cascade delete on template delete)

---

#### DocumentGenerationLog

**DB table:** `document_generation_log`

Immutable audit record for every generation attempt (success or failure).

| Column | Type | Nullable | Notes |
|---|---|---|---|
| `id` | `INTEGER PK` | NO | |
| `template_id` | `FK → document_templates` | NO | Indexed |
| `document_id` | `FK → documents` | YES | `SET NULL` on document delete |
| `client_customer_code` | `VARCHAR(6)` | YES | |
| `policy_id` | `INTEGER` | YES | |
| `generated_by` | `VARCHAR(128)` | YES | Email/username |
| `generated_at` | `DATETIME` | NO | Indexed |
| `field_values_snapshot` | `TEXT` | YES | JSON of the mapped `database_fields` values only. Values typed into the generate dialog (`custom_fields`, e.g. banking details) are never stored; failed attempts store `NULL`. Existing rows were scrubbed by migration `scrub_generation_log_inputs_001`. |
| `success` | `BOOLEAN` | NO | |
| `error_message` | `TEXT` | YES | Populated on failure |

---

### Backend

**Blueprint:** `document_template_bp` in `app/api/template.py`  
**url_prefix:** `/api` (unusual — routes are `/api/document-templates/*` and `/api/template-fields/*`)  
**Registered:** directly on the Flask `app` in `app/__init__.py` (not on `api_bp`)

**Services:**
- `app/utils/documents/template_service.py` — `TemplateService` — upload, context build, rendering
- `app/utils/documents/field_resolver.py` — `FieldResolver` — resolves DB values at generation time
- `app/utils/field_resolver.py` — shim re-exporting from the above (backward compat)
- `app/utils/documents/field_catalog.json` — curated field lists for JSON-backed columns

#### Routes — `app/api/template.py`

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/document-templates` | List templates. Query: `category`, `is_active`, `search`, `page`, `per_page`. Returns paginated `{data, total, page, per_page, pages}`. |
| `POST` | `/api/document-templates/upload` | Upload a new template (multipart). Form fields: `file`, `name`, `description`, `category`, `requires_policy`, `policy_type`, `show_coverages`, `show_certificate_holder`, `show_named_insured`. Returns `{template, message}` 201. |
| `GET` | `/api/document-templates/<id>` | Single template with full `field_mappings` JSON. |
| `PUT` | `/api/document-templates/<id>` | Update template metadata. Body: any subset of top-level fields. |
| `DELETE` | `/api/document-templates/<id>` | Hard delete template and cascade-delete generation logs. |
| `POST` | `/api/document-templates/<id>/field-mappings` | Save field mapping config. Body: `{database_fields: [{variable_name, source_table, source_field}], custom_fields: [{name, field_type, default_value, options}]}`. Validates every mapping via `FieldResolver.validate_mapping()`. Increments `version`. |
| `GET` | `/api/template-fields/available-tables` | List all resolvable source tables. Returns `{tables: [{name, label, description, requires}]}`. |
| `GET` | `/api/template-fields/table/<table_name>/fields` | Fields for a given table. Returns `{fields: [{name, label, type}]}`. |
| `POST` | `/api/document-templates/<id>/generate` | Generate document. Body: `{client_code, policy_id?, custom_values?, certificate_holder?, named_insured?, selected_vehicle_indices?, activity_params?}`. Returns `{document: {id, filename, download_url, ...}}` 201. |
| `GET` | `/api/document-templates/<id>/generations` | Generation history for a template. Returns paginated log records. |

---

### Services Deep-Dive

#### TemplateService (`app/utils/documents/template_service.py`)

| Method | Purpose |
|---|---|
| `extract_variables(docx_path)` | Extract Jinja2 `{{ var }}` placeholders from `.docx` via `docxtpl.get_undeclared_template_variables()` |
| `extract_pdf_fields(pdf_path)` | Extract AcroForm field names from `.pdf` via `pdftk dump_data_fields_utf8` |
| `validate_file(file)` | Check extension (`.docx`/`.pdf`), size (≤ `SettingsService` limit, default 10 MB), non-empty |
| `save_template(file, metadata)` | Save file to `instance/document_templates/{uuid}.docx`, extract variables, create `DocumentTemplate` DB record |
| `build_context(template, client_code, policy_id, custom_values, ...)` | Resolve all `database_fields` via `FieldResolver`, apply `custom_values` override, add system fields (`current_date`, `current_year`, `today`), convert `chk_*` booleans → `☑`/`☐` symbols |
| `fill_pdf_form(template_path, context, output_path)` | Fill AcroForm using `fdfgen` + `pdftk`. Type-aware: Button fields matched to their export value (e.g. `'Yes'`/`'On'`); Choice fields set to option string |
| `generate_document(template_id, client_code, policy_id, custom_values, ...)` | Main entry point: validate → build context → render (docxtpl for `.docx`, pdftk for `.pdf`) → save to `docs/clientdocuments/{customer_code}/{policy_id_or_general}/{uuid}.pdf` → create `Document` + `DocumentGenerationLog` records → return `Document` |

#### FieldResolver (`app/utils/documents/field_resolver.py`)

Resolves database field values at generation time. Uses two strategies:

**1. ORM introspection** — for standard DB columns. Tables and their SQLAlchemy models:

| Pseudo-table name | Model | Notes |
|---|---|---|
| `client` | `Client` (= `Account`) | Account fields (name, address, etc.) |
| `policy` | `Policy` | Policy fields |
| `account_member` | `AccountMember` | Primary personal member linked to account |
| `contact` | `AdditionalInterest` | Policy's primary additional interest |
| `named_insured_contact` | `AdditionalInterest` | Named insured contact (fallback to primary if no ID provided) |
| `insurance_company` | `InsuranceCompany` | The policy's insurer |
| `commercial_coverage` | `CommercialCoverage` | Commercial policy's coverage record |
| `policy_type` | `LineOfBusiness` | LOB name |
| `user` | `User` | Writing agent on the policy |
| `home_coverage` | `HomeCoverage` | Home policy's coverage record |
| `auto_vehicle_1` … `auto_vehicle_8` | `AutoVehicle` | Fixed vehicle slot — always uses vehicle at index N−1 in the vehicles array (from the policy's linked `AutoPolicy`) |
| `auto_vehicle_selected_1` … `auto_vehicle_selected_8` | `AutoVehicle` | User-chosen vehicle slot — index resolved from `selected_vehicle_indices[N−1]` at generation time |

**2. Field catalog** (`app/utils/documents/field_catalog.json`) — for fields inside JSON columns that can't be introspected from the ORM schema:

| Catalog key | # fields | Coverage |
|---|---|---|
| `commercial_coverage` | 67 | Liability limits, property limits, deductibles, excess, endorsements, checkboxes |
| `home_coverage` | 46 | Dwelling, contents, water, deductibles, insured info |
| `auto_vehicle` | 50 | Vehicle info, liability, OPCF endorsements, computed display fields |

The catalog is loaded once from disk and cached in memory. To add/remove fields from JSON-backed tables, edit `field_catalog.json` — no Python changes required.

**Key resolver methods:**

| Method | Purpose |
|---|---|
| `resolve(table, field_path, ...)` | Main entry: validate table → query DB → get field value. Supports dot-notation paths for nested JSON (e.g. `liability_data.general_aggregate`) |
| `_compute_endorsements_summary(v)` | Format vehicle endorsements as newline-separated list for templates |
| `_compute_endorsement_display(v, key)` | Single endorsement display string (e.g. `OPCF 20 – Loss of Use ($1,500)`) |
| `_compute_vehicle_formatted(v, field_path)` | Format deductible as `$500` or `Included` |
| `_compute_vehicle_flag(v, field_path)` | Boolean flag for `chk_*` checkbox variables |
| `validate_mapping(table, field)` | Called at save time — returns `(True, None)` or `(False, error_str)` |
| `get_available_tables()` | Returns all pseudo-table names with labels for the field picker UI |
| `get_table_fields(table_name)` | Returns all visible fields for a table (ORM columns filtered by blocklist + catalog fields) |

**ORM field blocklist** — columns never shown in the field picker: `id`, `version`, timestamps, security fields (`password_hash`, `token`, etc.), raw JSON blobs (`coverage_data`, `vehicles`, `form_data`), and all `*_id` FK columns.

---

### Checkbox Handling

**Word (`.docx`) templates:**
- Variables named `chk_*` (e.g. `chk_collision`, `chk_opcf_43`) are converted by `build_context()` before Jinja2 rendering:
  - Truthy → `☑` (U+2612)
  - Falsy → `☐` (U+2610)
- Templates must use a font that renders Unicode box characters (e.g. DejaVu Sans, Arial Unicode).

**PDF AcroForms:**
- Booleans are **not** pre-converted. `fill_pdf_form()` handles type-awareness:
  - `Button` fields: truthy values are matched to the field's export value (`'Yes'`, `'On'`, etc.) via `pdftk dump_data_fields_utf8` metadata.
  - `Choice` / `Text` fields: values are passed through as strings.

---

### End-to-End Workflow

```
1. Upload
   User → DocumentTemplatesPage → TemplateUploadDialog
     → POST /api/document-templates/upload (multipart: file + metadata)
     → Backend extracts Jinja2/AcroForm variable names from file
     → DocumentTemplate record created with extracted_variables list
     → File stored: instance/document_templates/{uuid}.docx

2. Configure Field Mappings
   User → DocumentTemplatesPage → click template → "Field Mappings"
     → GET /api/document-templates/<id>  (load current mappings)
     → GET /api/template-fields/available-tables  (load table choices)
     → For each variable: select source_table → GET /api/template-fields/table/<name>/fields
     → Add custom fields (free-text, checkbox, date, radio)
     → POST /api/document-templates/<id>/field-mappings
     → Backend validates every mapping via FieldResolver.validate_mapping()
     → template.field_mappings JSON updated, version incremented

3. Generate Document
   User → DocumentTemplatesPage → click template → generate icon
     → [Generation Dialog]
       - Select client code (required)
       - Select policy (if requires_policy or LOB filter set)
       - Select certificate holder / named insured contacts (if show_* flags set)
       - For auto policies: optionally reorder vehicle slots (selected_vehicle_indices)
       - Fill in custom field values
     → POST /api/document-templates/<id>/generate
     → Backend: FieldResolver.resolve() for each database_field mapping
     → custom_values override applied
     → System fields injected: current_date, current_year, today
     → Rendered: docxtpl (Word) or pdftk + fdfgen (PDF AcroForm)
     → Output saved: docs/clientdocuments/{customer_code}/{general|policy_id}/{uuid}.pdf
     → Document record created (linked to client/policy, searchable)
     → DocumentGenerationLog record written (success + database-field-only snapshot; typed-in values are never stored)
     → download_url returned to frontend
```

---

### Frontend

**Pages:**
- `frontend-primevue/src/pages/admin/DocumentTemplatesPage.vue` — main template management UI: list, upload, edit, configure field mappings, generate, view generation history.

**Components:**
- `frontend-primevue/src/components/templates/TemplateUploadDialog.vue` — modal for uploading new `.docx`/`.pdf` templates. Props: `modelValue: boolean`. Emits: `update:modelValue`, `upload-complete`.

**Service:** `frontend-primevue/src/services/templateApi.ts`

```typescript
// Key types
interface DocumentTemplate {
  id: number;
  name: string;
  description?: string;
  category?: string;
  template_filename: string;
  file_size?: number;
  template_type: 'docx' | 'pdf_form';
  is_active: boolean;
  requires_policy: boolean;
  show_coverages: boolean;
  show_certificate_holder: boolean;
  show_named_insured: boolean;
  policy_type?: string;
  version: number;
  field_mappings?: {
    extracted_variables: string[];
    database_fields: Array<{ variable_name: string; source_table: string; source_field: string }>;
    custom_fields: CustomFieldDef[];
  };
}

interface GeneratePayload {
  client_code: string;
  policy_id?: number;
  custom_values?: Record<string, string | boolean>;
  certificate_holder?: { id: number };
  named_insured?: { id: number };
  selected_vehicle_indices?: number[];  // 0-based, maps to auto_vehicle_selected_N slots
  activity_params?: { description?: string; status?: string; priority?: string };
}

interface CustomFieldDef {
  name: string;
  field_type: 'text' | 'checkbox' | 'date' | 'radio';
  default_value: string | boolean | null;
  options?: string[];  // Radio options only
}

// API methods
templateApi.list(params?)                           // GET /api/document-templates
templateApi.get(id)                                 // GET /api/document-templates/<id>
templateApi.upload(file, metadata)                  // POST /api/document-templates/upload (multipart)
templateApi.update(id, payload)                     // PUT /api/document-templates/<id>
templateApi.delete(id)                              // DELETE /api/document-templates/<id>
templateApi.saveFieldMappings(id, mappings)         // POST /api/document-templates/<id>/field-mappings
templateApi.getAvailableTables()                    // GET /api/template-fields/available-tables
templateApi.getTableFields(tableName)               // GET /api/template-fields/table/<name>/fields
templateApi.generate(templateId, payload)           // POST /api/document-templates/<id>/generate
templateApi.downloadBlob(documentId)                // GET /api/documents/<id>/download (via documentsApi)
templateApi.listCategories()                        // GET /api/document-categories
```

---

## Part 2 — Commercial Application Template Management

This system manages the building blocks of the **8-step commercial insurance application wizard**. It is architecturally separate from the client document template system above — it does not use `FieldResolver` or `TemplateService`.

### Blueprint

**Blueprint:** `template_mgmt_bp` in `app/api/template_management.py`  
**url_prefix:** `/api/template-management`  
**Registered:** directly on the Flask `app` in `app/__init__.py`

### Concepts

| Concept | Model | Description |
|---|---|---|
| Application Type | `CommAppDocumentTemplate` | Top-level application type (e.g. "Commercial General Liability"). References a `.docx` template file with Jinja2 placeholders for the final generated Word export. |
| Wizard Step | `ApplicationComponent` | A step in the 8-step wizard (e.g. "Business Info", "Coverage Details"). Has an order, name, and links to form components. |
| Form Component | `ApplicationFormComponent` (section library) | A reusable form section (e.g. "General Liability Limits"). Can be linked to multiple wizard steps. |

### Routes — `app/api/template_management.py`

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/template-management/templates` | List commercial application templates. Query: `category`, `is_active`, `page`, `limit`. |
| `GET` | `/api/template-management/templates/<id>` | Single application type template. |
| `POST` | `/api/template-management/templates` | Upload new commercial template (multipart: `file`, `name`, `description`, `category`). |
| `PUT` | `/api/template-management/templates/<id>` | Update template metadata. |
| `POST` | `/api/template-management/templates/<id>/placeholders` | Re-scan template file and extract Jinja2 placeholders. Returns `{template, extracted_count, placeholders}`. |
| `DELETE` | `/api/template-management/templates/<id>` | Soft delete (`is_active = False`). |
| `GET` | `/api/template-management/section-library` | List form components. Query: `section_type`, `is_active`, `page`, `limit`. |
| `GET/POST/PUT/DELETE` | `/api/template-management/section-library/<id>` | Form component CRUD. |
| `GET` | `/api/template-management/section-library/<id>/usage` | How many wizard steps use this component. |
| `GET/POST/PUT/DELETE` | `/api/template-management/components` | Wizard step CRUD. |
| `GET` | `/api/template-management/components/<id>/components` | Form components linked to a wizard step. |
| `POST` | `/api/template-management/components/<step_id>/sections/<section_id>` | Link a form component to a wizard step. Body: `{order_position?, is_required?, conditional_logic?}`. |
| `DELETE` | `/api/template-management/components/<step_id>/sections/<section_id>` | Unlink component from step. |
| `GET/POST/PUT/DELETE` | `/api/template-management/coverages` | Coverage type CRUD. |
| `GET/POST/PUT/DELETE` | `/api/template-management/application-types` | Application type CRUD (multipart for file upload). |
| `GET` | `/api/template-management/application-types/<id>/placeholder-reference` | Download a Word doc listing all Jinja2 placeholders in this application type (admin reference). Returns binary `.docx`. |

### Frontend

**Pages:**
- `frontend-primevue/src/pages/admin/TemplateManagementDashboardPage.vue` — overview dashboard with stats (template count, component count, wizard steps, application types) and navigation cards to each sub-section.

**Service:** `frontend-primevue/src/services/commercialWizardApi.ts`

```typescript
templateManagementApi.getTemplates(params?)                    // GET /api/template-management/templates
templateManagementApi.getTemplate(id)
templateManagementApi.getSectionLibraryList(params?)           // GET /api/template-management/section-library
templateManagementApi.getSectionLibraryItem(id)
templateManagementApi.createSectionLibraryItem(data)
templateManagementApi.updateSectionLibraryItem(id, data)
templateManagementApi.deleteSectionLibraryItem(id)
templateManagementApi.getSections(params?)                     // GET /api/template-management/components (wizard steps)
templateManagementApi.createSection(data)
templateManagementApi.getSectionComponents(stepId)             // GET /api/template-management/components/<id>/components
templateManagementApi.linkComponent(stepId, sectionId, config?)
templateManagementApi.unlinkComponent(stepId, sectionId)
templateManagementApi.getApplicationTypes(params?)             // GET /api/template-management/application-types
templateManagementApi.getApplicationType(id)
templateManagementApi.updateApplicationType(id, data)
```

---

## Key Design Decisions

### Why JSON blob for field_mappings (not a normalized table)

Each template has its own set of Jinja2 variable names (extracted from the `.docx` file). The mappings are template-specific configuration — they don't have entity relationships with other tables. A normalized `document_template_field` table would produce 50–200 rows per template, but those rows would still be read and written as a unit every time (no individual row is ever queried in isolation). The JSON blob approach is therefore the correct pragmatic choice here.

The downside — "which templates use field X?" can't be answered by SQL — is not a current operational need.

### Why blueprint is on app, not api_bp

Both template blueprints carry their own `/api/` prefix and were registered directly on the Flask app. This works correctly but is inconsistent with sub-blueprints (commissions, organizations, etc.) that are registered on `api_bp`. If these are ever moved to `api_bp`, the `url_prefix='/api'` on the blueprint would need to be removed to avoid double-prefixing.

### Vehicle slot pseudo-tables

The `auto_vehicle_1`–`auto_vehicle_8` pseudo-tables always map to fixed index positions in the vehicles JSON array (0-based). The `auto_vehicle_selected_1`–`auto_vehicle_selected_8` tables instead read from the `selected_vehicle_indices` array passed at generation time — allowing the UI to let the user choose which vehicles appear in which template slots (e.g. "top 3 vehicles for certificate").

### field_catalog.json decouples field picker from Python

Fields inside JSON columns (commercial coverage liability limits, vehicle endorsements, etc.) cannot be discovered via ORM introspection. `field_catalog.json` provides the curated list. Adding or removing catalog fields requires only editing the JSON file — no Python deployment.

### `show_*` feature flags as columns

`show_coverages`, `show_certificate_holder`, `show_named_insured` are stored as individual boolean columns rather than a JSON feature-flags object. This is appropriate for the current three flags but would require a migration per new flag. If the number of per-template UI flags grows significantly, consolidating into a `features: JSON` column would reduce migrations.

---

## Known Gaps

| Gap | Severity | Notes |
|---|---|---|
| No Marshmallow validation on template upload or field-mapping save routes | Medium | Field mapping save validates via `FieldResolver.validate_mapping()` but the outer request body is not schema-validated |
| `show_*` columns not extensible without migrations | Low | Not a current problem |
| No generation retry or partial-failure recovery | Low | `DocumentGenerationLog.success=False` records the failure but no retry mechanism exists |
| `commercialWizardApi.ts` and `templateApi.ts` are distinct services — ensure new contributors don't conflate client-document templates with commercial wizard config | Low | Names are now clear; keep the distinction noted in copilot-instructions |
