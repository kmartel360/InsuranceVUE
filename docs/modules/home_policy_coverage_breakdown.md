# Home / Condo / Tenant — Asset Details & Coverage Breakdown

Reference for every field on `models.HomePolicyDetail` (one-to-one with `Policy`, table
`home_policy_details`), showing which asset-detail and coverage fields apply to each of
the three Ontario residential policy types: **Homeowner**, **Condo**, **Tenant**.

Source of truth: [models.py](../../models.py) `HomePolicyDetail` (~line 3299),
serialized by [app/api/home_policy/home_policies.py](../../app/api/home_policy/home_policies.py),
edited via [HomePolicyCoverageEditPage.vue](../../frontend-primevue/src/modules/home-policy/pages/HomePolicyCoverageEditPage.vue).

`policy_type` (`homeowner` | `condo` | `tenant`) is the single column that drives which
of the sections below are applicable/shown in the UI.

---

## 1. Asset Details (Property / Risk Location)

These fields describe the physical risk and apply the same way **regardless of policy type**
(a tenant's unit still has a construction type, roof, etc., even though the tenant doesn't
insure the building itself).

| Field | Type | Notes |
|---|---|---|
| `risk_address` | `VARCHAR(256)` | Street address of the insured risk (may differ from mailing address) |
| `risk_city` | `VARCHAR(100)` | |
| `risk_province` | `VARCHAR(2)` | Default `'ON'` |
| `risk_postal_code` | `VARCHAR(10)` | |
| `year_built` | `INTEGER` | |
| `construction_type` | `VARCHAR(50)` | `frame` \| `brick` \| `concrete` \| `stone` \| `stucco` |
| `roof_type` | `VARCHAR(50)` | `asphalt_shingle` \| `metal` \| `flat` \| `clay_tile` \| `cedar_shake` |
| `roof_year` | `INTEGER` | Year roof last updated/replaced |
| `square_footage` | `INTEGER` | |
| `num_stories` | `INTEGER` | |
| `occupancy_type` | `VARCHAR(30)` | `owner_occupied` \| `tenant_occupied` \| `seasonal` |

> **Not modeled** (intentionally dropped by the quote-import mapper — see
> `app/services/quote_import_service.py:map_home_extracted_to_detail()`): security/alarm
> details, bathroom/bedroom counts, single-limit flag, and other extractor-only fields
> that have no structured column.

---

## 2. Coverage Fields by Policy Type

| Field | Homeowner | Condo | Tenant | Notes |
|---|:---:|:---:|:---:|---|
| `dwelling_limit` | ✅ | — | — | "Building Limit" — the dwelling structure itself |
| `detached_structures` | ✅ | — | — | Detached structures limit (garage, shed, etc.) — column exists but **not currently exposed in the edit UI** |
| `improvements_limit` | — | ✅ | — | "Improvements & Betterments" — unit owner's upgrades to the unit |
| `loss_assessment` | — | ✅ | — | Condo corporation special-assessment coverage |
| `unit_owners_protection` | — | ✅ | — | Boolean — condo-specific checkbox ("Unit Owner's Protection") |
| `contents_limit` | ✅ | ✅ | ✅ | Personal property / contents — common to all three |
| `contents_deductible` | ✅ | ✅ | ✅ | Column exists; in practice the UI reuses `all_peril_deductible` for this row (see below) |
| `additional_living` | ✅ | ✅ | ✅ | Additional Living Expenses — common to all three |
| `liability_limit` | ✅ | ✅ | ✅ | Personal liability — common to all three; options: $1M / $2M / $5M |
| `all_risk_contents` | ✅ | ✅ | ✅ | Boolean — `true` = all-risk, `false` = named perils (checkbox, all types) |
| `all_peril_deductible` | ✅ | ✅ | ✅ | See deductible placement rules below |
| `mortgagee_name` / `mortgagee_address` | ✅ | ✅ | — | Mortgagee / loss payee — homeowner & condo only, not applicable to tenants |
| `endorsements` | ✅ | ✅ | ✅* | JSON array of carrier-specific endorsements (see §4) — *tenant has a reduced set |

### Deductible placement (`all_peril_deductible`)

The same column holds the deductible for different coverage rows depending on type, because
only one "all-peril" deductible applies per policy:

- **Homeowner**: deductible shown next to **Building Limit** (dwelling).
- **Condo / Tenant**: deductible shown next to **Contents** (there's no dwelling row).

### Auto-calculated amounts (UI convenience, not enforced server-side)

The coverage edit page auto-fills related limits as a percentage when a base limit changes
(user can still override):

| Trigger | Auto-fills | Formula |
|---|---|---|
| Homeowner: `dwelling_limit` changes | `contents_limit`, `additional_living` | 60% of building limit |
| Condo / Tenant: `contents_limit` changes | `additional_living` | 60% of contents limit |

---

## 3. Coverage Summary by Type (quick reference)

**Homeowner** — dwelling + detached structures + contents + liability + additional living
+ mortgagee

**Condo** — contents + improvements & betterments + loss assessment + unit owner's protection
+ liability + additional living + mortgagee *(no dwelling — the condo corporation insures the building)*

**Tenant** — contents + liability + additional living only *(no dwelling, no improvements,
no mortgagee — tenants don't own the structure or have a lender on title)*

---

## 4. Endorsements (`endorsements` JSON column)

Stored as `[{"code": ..., "label": ..., "limit": ..., "deductible": ...}, ...]`. Available
presets (`COMMON_ENDORSEMENTS` in
[frontend-primevue/src/services/homeApi.ts](../../frontend-primevue/src/services/homeApi.ts)):

| Code | Label | Homeowner | Condo | Tenant | Limit options | Deductible |
|---|---|:---:|:---:|:---:|---|---|
| `SEWER_BU` | Sewer Backup | ✅ | ✅ | ✅ | free-form $ | yes |
| `OVERLAND` | Overland Water | ✅ | ✅ | ✅ | free-form $ | yes |
| `GROUND_WATER` | Ground Water | ✅ | ✅ | ✅ | free-form $ | yes |
| `ABOVE_GROUND` | Above Ground Water Damage | ✅ | ✅ | ✅ | free-form $ | yes |
| `SERVICE_LINE` | Service Line Coverage | ✅ | ✅ | — | $10,000 / $15,000 / $20,000 | yes |
| `CLAIMS_FORGIVE` | Claims Forgiveness | ✅ | ✅ | ✅ | none | none |

`SERVICE_LINE` is excluded for tenants (`TENANT_ENDORSEMENTS` filters it out) since tenants
don't own the service line running to the structure.

---

## 5. Quick Field Checklist

```
Asset details (all types):
  risk_address, risk_city, risk_province, risk_postal_code,
  year_built, construction_type, roof_type, roof_year,
  square_footage, num_stories, occupancy_type

Homeowner only:
  dwelling_limit, detached_structures

Condo only:
  improvements_limit, loss_assessment, unit_owners_protection

All types (coverage):
  contents_limit, contents_deductible, liability_limit,
  additional_living, all_risk_contents, all_peril_deductible

Homeowner + Condo only:
  mortgagee_name, mortgagee_address

All types:
  endorsements[] (tenant excludes SERVICE_LINE)
```
