# Template Variables Quick Reference

## Client & Policy Information

| Variable | Description | Example |
|----------|-------------|---------|
| `{{ client_name }}` | Client's formatted name | John Smith |
| `{{ insured_name }}` | Same as client_name | John Smith |
| `{{ address1 }}` | Address line 1 | 123 Main St |
| `{{ address2 }}` | Address line 2 | Suite 100 |
| `{{ city }}` | City | Toronto |
| `{{ province }}` | Province/State | ON |
| `{{ postal_code }}` | Postal/ZIP code | M5H 2N2 |
| `{{ policy_number }}` | Policy number | POL-2024-001 |
| `{{ term_start_date }}` | Policy start date | 2024-01-01 |
| `{{ term_expiry_date }}` | Policy expiry date | 2025-01-01 |
| `{{ certificate_export_date }}` | Current date | 2026-01-08 |
| `{{ insurance_company }}` | Insurance company name | ABC Insurance |

## Commercial Liability Coverage

### Coverage Amounts
| Variable | Description |
|----------|-------------|
| `{{ general_aggregate }}` | General aggregate limit |
| `{{ each_occurrence }}` | Each occurrence limit |
| `{{ products_and_completed_operations_aggregate }}` | Products & completed ops limit |
| `{{ personal_and_advertising_injury_liability }}` | Personal & advertising injury limit |
| `{{ medical_payments }}` | Medical payments limit |
| `{{ tenants_legal_liability }}` | Tenants legal liability limit |
| `{{ non_owned_automobiles }}` | Non-owned autos limit |
| `{{ hired_automobiles }}` | Hired autos limit |

### Deductibles
| Variable | Description |
|----------|-------------|
| `{{ each_occurrence_deductible }}` | Each occurrence deductible |
| `{{ products_and_completed_operations_aggregate_deductible }}` | Products & ops deductible |
| `{{ personal_and_advertising_injury_liability_deductible }}` | Personal & adv injury deductible |
| `{{ tenants_legal_liability_deductible }}` | Tenants liability deductible |
| `{{ non_owned_automobiles_deductible }}` | Non-owned autos deductible |
| `{{ hired_automobiles_deductible }}` | Hired autos deductible |

### Coverage Checkboxes (☑ or ☐)
| Variable | When Checked |
|----------|--------------|
| `{{ chk_general_aggregate }}` | When general aggregate has a value |
| `{{ chk_each_occurrence }}` | When each occurrence has a value |
| `{{ chk_products_and_completed_operations_aggregate }}` | When products & ops has a value |
| `{{ chk_personal_and_advertising_injury_liability }}` | When personal & adv injury has a value |
| `{{ chk_medical_payments }}` | When medical payments has a value |
| `{{ chk_tenants_legal_liability }}` | When tenants liability has a value |
| `{{ chk_non_owned_automobiles }}` | When non-owned autos has a value |
| `{{ chk_hired_automobiles }}` | When hired autos has a value |

### Policy Type Checkboxes
| Variable | Description |
|----------|-------------|
| `{{ chk_claims_made }}` | Claims made policy checkbox |
| `{{ chk_occurrence }}` | Occurrence policy checkbox |
| `{{ chk_employers_liability }}` | Employers liability checkbox |
| `{{ chk_cross_liability }}` | Cross liability checkbox |
| `{{ chk_waiver_of_subrogation }}` | Waiver of subrogation checkbox |
| `{{ chk_excess_liability }}` | Excess liability checkbox |

## Additional Coverage

### Excess Liability
| Variable | Description |
|----------|-------------|
| `{{ excess_liability_amount }}` | Excess liability amount |
| `{{ excess_liability_insurance_company }}` | Excess liability insurer |
| `{{ excess_liability_start }}` | Excess liability start date |
| `{{ excess_liability_end }}` | Excess liability end date |

### Other Fields
| Variable | Description |
|----------|-------------|
| `{{ description_of_operations }}` | Description of operations (multi-line) |

## Certificate Holder

| Variable | Description |
|----------|-------------|
| `{{ certificate_holder_name }}` | Certificate holder name |
| `{{ certificate_holder_address1 }}` | Certificate holder address line 1 |
| `{{ certificate_holder_address2 }}` | Certificate holder address line 2 |
| `{{ certificate_holder_city }}` | Certificate holder city |
| `{{ certificate_holder_province }}` | Certificate holder province |
| `{{ certificate_holder_postal_code }}` | Certificate holder postal code |

## Named Insured (if different)

| Variable | Description |
|----------|-------------|
| `{{ named_insured_name }}` | Named insured name |
| `{{ named_insured_address1 }}` | Named insured address line 1 |
| `{{ named_insured_address2 }}` | Named insured address line 2 |
| `{{ named_insured_city }}` | Named insured city |
| `{{ named_insured_province }}` | Named insured province |
| `{{ named_insured_postal_code }}` | Named insured postal code |

## Home Binder Specific

| Variable | Description |
|----------|-------------|
| `{{ home_value }}` | Home insurance value |
| `{{ home_liability }}` | Home liability amount |
| `{{ other_coverages }}` | Other coverage details |
| `{{ start_date }}` | Policy start (same as term_start_date) |
| `{{ expiry_date }}` | Policy expiry (same as term_expiry_date) |

## Conditional Blocks

Use Jinja2 conditionals to show/hide sections:

```
{% if excess_liability_amount %}
EXCESS LIABILITY
Amount: {{ excess_liability_amount }}
Company: {{ excess_liability_insurance_company }}
{% endif %}
```

```
{% if certificate_holder_name %}
CERTIFICATE HOLDER:
{{ certificate_holder_name }}
{{ certificate_holder_address1 }}
{% endif %}
```

## Tips

1. **Variables are case-sensitive** - Use exact names as shown
2. **Checkboxes** - Prefix with `chk_` to get ☑/☐ symbols
3. **Empty values** - Will render as empty string if not provided
4. **Line breaks** - Use Shift+Enter in Word for soft line breaks
5. **Tables** - Variables work inside table cells
6. **Formatting** - Apply Word formatting (bold, color, etc.) to variables

## Example Usage in Word

```
Policy Number: {{ policy_number }}

☐ Claims Made  {{ chk_claims_made }}
☐ Occurrence   {{ chk_occurrence }}

General Aggregate: {{ general_aggregate }}
Deductible: {{ general_aggregate_deductible }}

{{ chk_employers_liability }} Employers Liability Included
```

Will render as:

```
Policy Number: POL-2024-001

☐ Claims Made  ☑
☐ Occurrence   ☐

General Aggregate: $2,000,000
Deductible: $1,000

☑ Employers Liability Included
```
