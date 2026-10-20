# Document Template Field Mapping — Grouping & Cross-Table Fields (Design Discussion)

Status: **discussion / not yet decided — no implementation started.** This document
captures the current architecture and the open questions to resolve before building
anything. See [docs/modules/templates.md](./templates.md) for the base template system.

## The two asks

1. **Logical field ordering** — within a single source table (e.g. "Policy"), the
   Source Field picker lists fields alphabetically. Group them by meaning instead
   (identification, dates, financial, status, address, …).
2. **Cross-table convenience fields** — some fields a user thinks of as belonging to
   "Policy" (e.g. **Insurance Company name**) actually live on a related table
   (`InsuranceCompany`, joined via `PolicyTerm.insurance_company_id`). Today the user
   must know to switch the *table* selector to "Insurance Company" to find it.

## Current architecture (as of 2026-10-20)

### Table picker — already grouped
`FieldResolver.get_available_tables()` ([app/utils/documents/field_resolver.py](../../app/utils/documents/field_resolver.py#L1279))
returns every source table tagged with a `category`. `policy`, `policy_type`
(Line of Business), and `insurance_company` are **all three already in the
`'Policy'` category** at the table level:

```python
{'name': 'policy', 'label': 'Policy', 'category': 'Policy', 'requires': ['policy_id']},
{'name': 'policy_type', 'label': 'Policy Type / Line of Business', 'category': 'Policy', ...},
{'name': 'insurance_company', 'label': 'Insurance Company', 'category': 'Policy', ...},
```

The frontend (`TemplateFieldMappingPage.vue`, `groupedTables`) already renders this as
an optgroup-style table picker. So the "table" level is solved — the gap is one level
down.

### Field picker — flat and alphabetical
`FieldResolver.get_available_tables_fields()` (the `fields` branch of `resolve`'s
sibling function, ~[field_resolver.py:1517](../../app/utils/documents/field_resolver.py#L1517))
introspects SQLAlchemy columns for ORM-backed tables and returns:

```python
return sorted(fields, key=lambda x: x['name'])
```

No category metadata at all for ORM columns. Contrast with JSON-catalog-backed tables
(`home_coverage`, `auto_vehicle`, commercial coverage), which already derive a
`category` from a dot-prefix naming convention via `_catalog_field_category()`
([field_resolver.py:474](../../app/utils/documents/field_resolver.py#L474)) — the
frontend already groups by `category` when a table has more than one
(`fieldsHaveCategories()` / `fieldOptionsFor()` in `TemplateFieldMappingPage.vue`).
So the **grouping mechanism already exists on the frontend** — ORM tables just never
populate the `category` key to trigger it.

### Cross-table resolution — exists, but only inside `resolve()`
`FieldResolver.resolve('insurance_company', 'name', ..., policy_id=...)` already looks
up the policy's `insurance_company_id` and queries `InsuranceCompany`
([field_resolver.py:884](../../app/utils/documents/field_resolver.py#L884)). The join
is mechanically solved — it's just that the **user has to pick `insurance_company` as
the table** to reach it, rather than finding it inside `policy`'s field list.

### Storage format
`DocumentTemplate.field_mappings.database_fields[]` stores
`{variable_name, source_table, source_field}` verbatim (validated by
`FieldResolver.validate_mapping(table, field)`). Any redesign needs to either keep
feeding this exact shape (safest — no migration of existing saved mappings) or
introduce a new field type and a one-time migration.

## Open questions

### A. Field grouping (alphabetical → logical)
1. Grouping axis: business concept (Identification / Dates / Financial / Status /
   Address) per table, vs. some other taxonomy?
2. Fixed curated order per table (e.g. `policy_number`, `status`, `effective_date`,
   `expiry_date` always first) vs. alphabetical-within-category? Curated order means
   maintaining a priority list per table as the schema evolves.
3. Where should the category metadata live — a Python dict per table (mirroring
   `_CATALOG_FIELD_CATEGORY_LABELS`), or a new section of `field_catalog.json` so it's
   editable without touching Python?
4. Roll out to every ORM table (`client`, `account_member`, `contact`, `policy`,
   `policy_type`, `insurance_company`, …) at once, or start with the highest-traffic
   ones (`policy`, `client`) first?

### B. Cross-table "pull in" fields (Insurance Company under Policy)
5. **Merge vs. convenience-copy**: does picking "Policy" fully absorb
   `insurance_company` / `policy_type` fields (those two table entries could then
   disappear from the table picker), or does "Policy" show just the commonly-needed
   related fields (insurer name, LOB name) as a convenience while the standalone
   tables remain for less-common fields (insurer address, claims phone)?
6. How far does this generalize? Policy → `insurance_company`/`policy_type` is the
   concrete example, but the same relationship shape exists for `account_member` →
   `Account`, `PolicyTerm` → `Branch`/writing `User`, `contact` → `AdditionalInterest`.
   One-off fix just for Insurance Company, or a general "related-entity field"
   capability in `FieldResolver`?
7. **Storage/back-compat**: when a user picks "Policy › Insurance Company Name", does
   `source_table` stay `'insurance_company'` under the hood (pure UI relabel/merge —
   no format change, existing saved mappings keep resolving exactly as today), or do
   we need a new compound identifier so the resolver knows "this field, selected from
   Policy's list, actually means `insurance_company.name`"? Former is much lower risk.
8. Does `FieldResolver.suggest_mappings()` (the fuzzy matcher used by "Suggest All" /
   the per-variable popover) need to be grouping-aware too — e.g. so a variable named
   `insurer_name` gets suggested from the merged Policy list rather than requiring the
   matcher to already search the separate Insurance Company table?
9. Any related entities where the join is one-to-many or ambiguous (not a safe
   "pull in one field")? Those would have to stay separate tables rather than merge.

## Non-goals (for now)
- No change to how `FieldResolver.resolve()` actually fetches values — the join logic
  already works; this is purely about field **discovery/UX**, not resolution.
- No change to the `field_mappings` JSON storage format unless question A7 above
  concludes it's unavoidable.

## Next step
Decide on questions A1–A4 and B5–B9 above, then come back for a concrete design
(API response shape for `get_table_fields`, frontend picker changes, and whether a
`field_catalog.json`-style config file should carry the new category/merge metadata).
