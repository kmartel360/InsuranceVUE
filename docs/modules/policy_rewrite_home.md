# Policy Rewrite Home Coverage Rules

This reference applies only to Home, Condo, and Tenant contracts in
`frontend-primevue/src/modules/policy-rewrite/`. It does not change legacy Home policy
records or editors described in [home_policy_coverage_breakdown.md](./home_policy_coverage_breakdown.md).

## Multi-location contract

Home contract schema version 2 stores an ordered `locations` list. Each location has a stable
`location_id`, its own `policy_type`, property details, coverages, endorsements, and deductibles.
This allows one insurer policy to cover different risk types, such as a homeowner dwelling and a
tenant-occupied property.

The policy number, insurer, effective and expiry dates, named insureds, and aggregate premium
remain shared at the quote level. The rewrite does not automatically sum premiums extracted from
later location PDFs; review and enter the policy's aggregate premium in Policy Information.

Applying a PDF import fills an empty location or adds a new one; it does not replace an existing
location. The first imported location may populate the policy term and premium. Later location
imports leave those shared policy values unchanged. Existing schema version 1 single-location
contracts are normalized into one location when loaded by the editor or accepted by the backend.

## Required coverages

Required coverages are always recorded as `included`; the quote form does not offer a
not-included choice. If an imported PDF does not identify a required coverage, the rewrite
adds it with unknown amounts rather than inferring a limit or deductible.

| Homeowner | Condo | Tenant |
|---|---|---|
| Dwelling | Contents | Contents |
| Detached Private Structures | Improvements & Betterments | Additional Living Expenses |
| Contents | Loss Assessment | Liability |
| Additional Living Expenses | Contingent Liability | |
| Liability | Unit Owner's Protection | |
| | Additional Living Expenses | |
| | Liability | |

Liability limits are offered as $1M, $2M, $3M, $4M, or $5M. A nonstandard value explicitly
extracted from a source quote remains available for review rather than being discarded.

## Property details

The Property tab includes all structured dwelling details extracted by the Home quote parser:
risk location, year/structure/construction, roof, living area and stories, bathrooms,
occupancy date and type, mortgage/family/unit counts, in-law suite, basement, garage, and
distances to the hydrant and fire hall. It also exposes the extracted coverage type, single
limit, and guaranteed replacement cost indicators. Unavailable source values remain blank.

Each insured location can also record multiple mortgage companies. Lenders can be selected
from the shared additional-interest directory or entered by name; selected directory entries
retain their address details in the saved contract.

## Deductibles

The base deductible choices are $500, $1,000, $1,500, $2,000, $2,500, and $5,000. The
optional Water Damage Deductible uses the same choices and remains blank when the carrier
does not use one or the quote does not identify one.

Optional endorsements inherit the base deductible when their own deductible is not recorded.
A specific deductible extracted for an endorsement takes precedence and is preserved. The
inherited value is not copied into the endorsement row, so a later base-deductible edit does
not overwrite a source-specific endorsement deductible.

Endorsements have a binary selection: checked means taken; unchecked means declined. When
applying a PDF import, an endorsement is taken only when the parser explicitly identifies it as
included. An endorsement missing from the parsed quote, or not identified as included, is
recorded as declined.

## Optional endorsements

The catalogue offers Sewer Backup, Overland Water, Ground Water, Above Ground Water Damage,
Service Line, By-Laws, and Claims Forgiveness. Service Line and By-Laws apply to Homeowner
and Condo; the other listed endorsements apply to all three policy types.

All Risk Contents is not a separate catalogue item because it duplicates Contents for this
rewrite workflow. New PDF rows labelled All Risk Contents map to Contents. An older saved
All Risk Contents row is retained as an unclassified source row when the quote is edited;
legacy deductible values are moved to the base deductible field when available.

The catalogue describes coverage capture and review only; it does not calculate rates or
represent a carrier-specific product catalogue.
