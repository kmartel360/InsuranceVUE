# Commercial Coverage Field Mapping Paths

This document lists all available JSON paths for mapping template variables to Commercial Coverage database fields.

## How to Use

When creating field mappings in the template system:

- **Source Table**: `commercial_coverage`
- **Source Field**: Copy the path from below (e.g., `liability_data.general_aggregate`)
- **Variable Name**: Your template variable (e.g., `{{general_aggregate}}` or `{{chk_tenants_legal_liability}}`)

---

## Liability Data

**Base Path**: `liability_data`

### Monetary Fields

```
liability_data.general_aggregate
liability_data.each_occurrence
liability_data.products_and_completed_operations_aggregate
liability_data.personal_and_advertising_injury_liability
liability_data.medical_payments
liability_data.tenants_legal_liability
liability_data.non_owned_automobiles
liability_data.hired_automobiles
```

---

## Property Data

**Base Path**: `property_data`

### Building and Contents Fields

```
property_data.building_limit
property_data.business_personal_property
property_data.building_deductible
property_data.bpp_deductible
```

---

## Additional Coverages - Deductibles

**Base Path**: `additional_coverages.deductibles`

### Deductible Fields

```
additional_coverages.deductibles.each_occurrence_deductible
additional_coverages.deductibles.products_and_completed_operations_aggregate_deductible
additional_coverages.deductibles.personal_and_advertising_injury_liability_deductible
additional_coverages.deductibles.tenants_legal_liability_deductible
additional_coverages.deductibles.non_owned_automobiles_deductible
additional_coverages.deductibles.hired_automobiles_deductible
```

---

## Additional Coverages - Checkboxes

**Base Path**: `additional_coverages.checkboxes`

**Note**: These fields return boolean values. If your variable name starts with `chk_`, the system will automatically convert `true` to ☒ (checked) and `false` to ☐ (unchecked).

### Coverage Checkboxes

```
additional_coverages.checkboxes.chk_products_and_completed_operations_aggregate
additional_coverages.checkboxes.chk_personal_and_advertising_injury_liability
additional_coverages.checkboxes.chk_medical_payments
additional_coverages.checkboxes.chk_tenants_legal_liability
additional_coverages.checkboxes.chk_non_owned_automobiles
additional_coverages.checkboxes.chk_hired_automobiles
additional_coverages.checkboxes.chk_claims_made
additional_coverages.checkboxes.chk_occurrence
additional_coverages.checkboxes.chk_productions_and_completed_operations
additional_coverages.checkboxes.chk_employers_liability
additional_coverages.checkboxes.chk_cross_liability
additional_coverages.checkboxes.chk_waiver_of_subrogation
additional_coverages.checkboxes.chk_excess_liability
```

---

## Additional Coverages - Checkbox Only Fields

**Base Path**: `additional_coverages.checkbox_only_fields`

```
additional_coverages.checkbox_only_fields.claims_made
additional_coverages.checkbox_only_fields.occurrence
additional_coverages.checkbox_only_fields.employers_liability
additional_coverages.checkbox_only_fields.cross_liability
additional_coverages.checkbox_only_fields.waiver_of_subrogation
```

---

## Additional Coverages - Excess Liability

**Base Path**: `additional_coverages.excess_liability`

### Excess Liability Details

```
additional_coverages.excess_liability.amount
additional_coverages.excess_liability.insurance_company
additional_coverages.excess_liability.start_date
additional_coverages.excess_liability.end_date
```

---

## Custom Coverages

**Base Path**: `custom_coverages`

_Note: Structure depends on custom data entered. Access nested fields using dot notation._

```
custom_coverages.{your_custom_field_name}
```

---

## Example Mappings

### Example 1: Simple Liability Amount

- **Template Variable**: `{{general_aggregate}}`
- **Source Table**: `commercial_coverage`
- **Source Field**: `liability_data.general_aggregate`
- **Result**: Displays "$2,000,000"

### Example 2: Checkbox Field

- **Template Variable**: `{{chk_tenants_legal_liability}}`
- **Source Table**: `commercial_coverage`
- **Source Field**: `additional_coverages.checkboxes.chk_tenants_legal_liability`
- **Result**: Displays ☒ (checked) or ☐ (unchecked)

### Example 3: Deductible

- **Template Variable**: `{{tll_deductible}}`
- **Source Table**: `commercial_coverage`
- **Source Field**: `additional_coverages.deductibles.tenants_legal_liability_deductible`
- **Result**: Displays "$1000"

### Example 4: Excess Liability Details

- **Template Variable**: `{{excess_amount}}`
- **Source Table**: `commercial_coverage`
- **Source Field**: `additional_coverages.excess_liability.amount`
- **Result**: Displays "$5,000,000"

---

## Tips

1. **Checkbox Variables**: If your variable name starts with `chk_`, the system automatically converts boolean values to checkbox symbols (☒/☐)

2. **Nested Fields**: Use dot notation to access nested fields (e.g., `additional_coverages.deductibles.each_occurrence_deductible`)

3. **Three-Level Nesting**: Supported (e.g., `additional_coverages.excess_liability.insurance_company`)

4. **Null Values**: If a field is null or doesn't exist, it will display as an empty string in the generated document

5. **Custom Input**: The VCombobox in the field mapping dialog allows you to type custom JSON paths that aren't in the dropdown list

---

## Quick Reference Table

| Category         | Depth    | Example Path                                                  |
| ---------------- | -------- | ------------------------------------------------------------- |
| Liability Data   | 1 level  | `liability_data.general_aggregate`                            |
| Property Data    | 1 level  | `property_data.building_limit`                                |
| Deductibles      | 2 levels | `additional_coverages.deductibles.each_occurrence_deductible` |
| Checkboxes       | 2 levels | `additional_coverages.checkboxes.chk_occurrence`              |
| Excess Liability | 2 levels | `additional_coverages.excess_liability.amount`                |
| Custom Coverages | Variable | `custom_coverages.{field_name}`                               |
