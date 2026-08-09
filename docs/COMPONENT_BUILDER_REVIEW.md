# Component Builder — Review & Recommendations

_Generated: 2026-08-08_

---

## 1. Placeholder / Name / Key — Current State

### What actually happens today

`document_generator.py` is the live document generation engine.
Its rule is simple and direct:

```
field.name  →  {{field_name}}  in the Word template
```

Examples:
| Field `name` | Word placeholder generated |
|---|---|
| `broker_name` | `{{broker_name}}` |
| `has_liability` (switch) | `{{has_liability}}`, `{{chk_has_liability_yes}}`, `{{chk_has_liability_no}}` |
| `coverage_type` (radio) | `{{coverage_type}}`, `{{chk_coverage_type_comprehensive}}`, … |
| `claim_amount` (repeater row 1) | `{{claim_amount_1}}` … `{{claim_amount_10}}` |

**The field's `name` (key) IS the placeholder. No mapping needed.**

### What `placeholder_map` is (and isn't)

`placeholder_map` is a JSON column on `FormComponent`, `WizardStep`, and `DocumentTemplate`.  
It was designed for an older architecture where field names might not match placeholder names and you needed an explicit override table.

**Today, for commercial applications:**
- `document_generator.py` does **not read** `placeholder_map` at all.
- `section_processor.py` still reads it as an override mechanism, but `section_processor.py`
  is the old validation/processing layer — it is no longer in the main document generation path.
- The frontend already sends `placeholder_map: {}` (empty) on every component save, which
  confirms it has no active role.

**For `DocumentTemplate` (non-commercial templates):**
- `template_engine.py` uses a dot-notation path system (`broker_info.name`) that is a
  completely separate system from the commercial application builder. `placeholder_map`
  there has a different meaning and IS still used.

### Recommendation on `placeholder_map`

| Scope | Action |
|---|---|
| `FormComponent.placeholder_map` | **Remove from UI and save payload** — it is dead weight in the current system. Keep the DB column for now (non-breaking), remove from `FormComponentSchema` in a future cleanup pass. |
| `WizardStep.placeholder_map` | **Remove from UI** — steps never generate placeholders directly. |
| `DocumentTemplate.placeholder_map` | **Keep** — used by the template engine dot-notation system. |
| `section_processor.py` | **Audit** — determine if the validate routes in `application_types.py` still need it, then either keep it for validation-only or consolidate into `document_generator.py`. |

**Bottom line: the builder is already correct. The field `name` is the placeholder.  
Just make sure names are unique, slug-safe (lowercase, underscores), and descriptive.**

---

## 2. Component Builder — Improvement Recommendations

### Priority 1 — Low effort, high everyday value

#### 2.1 Placeholder text per field
Fields currently have no way to set the grey hint text inside the input.

```json
{ "name": "insured_name", "placeholder": "e.g. ABC Holdings Ltd." }
```

Changes needed: add `placeholder` property to `FieldDef`; render in `DynamicForm.vue`.

#### 2.2 Helper text (caption below field)
A small note below an input explaining what to enter or a legal clarification.

```json
{ "name": "sin", "helper": "Required for sole proprietors only" }
```

Changes needed: add `helper` to `FieldDef`; render below input in `DynamicForm.vue`.

#### 2.3 Default values
Pre-fill a field with a known value.

```json
{ "name": "province", "default": "Ontario" }
```

Changes needed: `DynamicForm.vue` applies `field.default` when initialising the form model.

---

### Priority 2 — Medium effort, major UX impact

#### 2.4 Responsive column widths (sm / md / lg)
Currently only one `md` width is set. On mobile / Android all fields collapse to full-width regardless.

Proposed schema change:
```json
{ "name": "city", "sm": 12, "md": 6, "lg": 4 }
```

`DynamicForm.vue` would apply `col-span-{sm}` at small breakpoints, `md:col-span-{md}` at medium, `lg:col-span-{lg}` at large. The builder would expose three width dropdowns (or a single responsive preset).

#### 2.5 Min / Max constraints on number and currency fields
Already partially supported in `section_processor.py` validation but not exposed in the builder or enforced in `DynamicForm.vue`.

```json
{ "name": "revenue", "type": "number", "min": 0, "max": 50000000 }
```

#### 2.6 Required-if (conditional required)
A field is only required when another field has a particular value.

```json
{ "name": "sub_contractor_revenue", "required_if": { "field": "has_sub_contractors", "value": true } }
```

---

### Priority 3 — Higher effort, high architectural value

#### 2.7 Section-level conditional (show/hide the entire component)
Right now individual fields have `conditional` rules but the whole component has no equivalent in the UI. The link record (`StepComponents.conditional_logic`) already has the column — it just needs a UI editor in `StepBuilderStepPage.vue`.

#### 2.8 Read-only / calculated fields
A field that displays a formula result (e.g., total premium) but is not user-editable.

```json
{ "name": "total_premium", "type": "calculated", "formula": "base_premium + surcharge" }
```

This requires a simple expression evaluator in `DynamicForm.vue` and document generation awareness that the value is derived, not user-entered.

#### 2.9 Row pinning (explicit row groups)
Fields flow and wrap freely. For complex layouts where a specific trio of fields must always appear on the same row regardless of screen, a `row` grouping concept would help:

```json
{ "row": "dates", "fields": ["effective_date", "expiry_date", "payment_date"] }
```

---

### Priority 4 — Specialised / future

#### 2.10 Signature field
Draw or type a signature. Needed for formal application submission. Would be stored as base64 image and rendered in the Word document as an inline image.

#### 2.11 File attachment field
Attach a supporting document (e.g., prior loss runs) inline within the application form step.

#### 2.12 Auto-number / sequence field
A field pre-filled with an auto-generated reference number (application ID, quote number) — read-only and generated server-side.

---

## 3. Things already working correctly (do not change)

- Field `name` → Word `{{name}}` mapping — clean, automatic, no extra config needed.
- Checkbox pattern: `chk_{name}` for checkboxes, `chk_{name}_yes` / `chk_{name}_no` for switches.
- Radio pattern: `chk_{name}_{option_value}` per option — existing templates already use this.
- Repeater pattern: `{name}_1` … `{name}_10` — already generated for up to 10 rows.
- Conditional visibility per field — working in both builder and `DynamicForm.vue`.
- Bold/italic label formatting — stored as HTML in `field.label`, rendered with `v-html`.
