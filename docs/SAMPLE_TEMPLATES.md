# Sample Certificate Template Structure

Since we cannot create actual .docx files here, below is the structure you should follow when creating your Word templates:

## Commercial Certificate Template (certifcateofliability.docx)

```
CERTIFICATE OF LIABILITY INSURANCE

Insured Name: {{ insured_name }}
Address: {{ address1 }}
         {{ address2 }}
City: {{ city }}, {{ province }} {{ postal_code }}

Policy Number: {{ policy_number }}
Term: {{ term_start_date }} to {{ term_expiry_date }}

COMMERCIAL GENERAL LIABILITY

{{ chk_claims_made }} Claims Made    {{ chk_occurrence }} Occurrence

Coverage                                              Limit              Deductible
{{ chk_general_aggregate }} General Aggregate         {{ general_aggregate }}
{{ chk_each_occurrence }} Each Occurrence             {{ each_occurrence }}    {{ each_occurrence_deductible }}
{{ chk_products_and_completed_operations_aggregate }} Products & Completed Ops  {{ products_and_completed_operations_aggregate }}  {{ products_and_completed_operations_aggregate_deductible }}
{{ chk_personal_and_advertising_injury_liability }} Personal & Adv Injury  {{ personal_and_advertising_injury_liability }}  {{ personal_and_advertising_injury_liability_deductible }}
{{ chk_medical_payments }} Medical Payments           {{ medical_payments }}
{{ chk_tenants_legal_liability }} Tenants Legal Liability  {{ tenants_legal_liability }}  {{ tenants_legal_liability_deductible }}
{{ chk_non_owned_automobiles }} Non-Owned Autos       {{ non_owned_automobiles }}  {{ non_owned_automobiles_deductible }}
{{ chk_hired_automobiles }} Hired Autos               {{ hired_automobiles }}  {{ hired_automobiles_deductible }}

Additional Coverage:
{{ chk_employers_liability }} Employers Liability
{{ chk_cross_liability }} Cross Liability
{{ chk_waiver_of_subrogation }} Waiver of Subrogation

{% if excess_liability_amount %}
EXCESS LIABILITY
Amount: {{ excess_liability_amount }}
Company: {{ excess_liability_insurance_company }}
Period: {{ excess_liability_start }} to {{ excess_liability_end }}
{% endif %}

DESCRIPTION OF OPERATIONS:
{{ description_of_operations }}

Insurance Company: {{ insurance_company }}

CERTIFICATE HOLDER:
{{ certificate_holder_name }}
{{ certificate_holder_address1 }}
{{ certificate_holder_address2 }}
{{ certificate_holder_city }}, {{ certificate_holder_province }} {{ certificate_holder_postal_code }}

Certificate Date: {{ certificate_export_date }}
```

## Auto Binder Template (auto_binder.docx)

```
AUTO INSURANCE BINDER

Insured: {{ insured_name }}
Address: {{ address1 }}, {{ city }}, {{ province }} {{ postal_code }}

Policy Number: {{ policy_number }}
Effective: {{ term_start_date }}
Expiry: {{ term_expiry_date }}

[Your auto-specific fields here]

Certificate Holder:
{{ certificate_holder_name }}
{{ certificate_holder_address1 }}
{{ certificate_holder_city }}, {{ certificate_holder_province }}

Date: {{ certificate_export_date }}
```

## Home Binder Template (home_binder.docx)

```
HOME INSURANCE BINDER

Insured: {{ client_name }}
Property Address: {{ address1 }}, {{ city }}, {{ province }} {{ postal_code }}

Policy Number: {{ policy_number }}
Policy Period: {{ start_date }} to {{ expiry_date }}

Coverage Details:
Home Value: {{ home_value }}
Liability: {{ home_liability }}
Other Coverages: {{ other_coverages }}

Insurance Company: {{ insurance_company }}

Certificate Holder:
{{ certificate_holder_name }}

Issue Date: {{ certificate_export_date }}
```

## Liability Slip Template (liability_slip.docx)

```
LIABILITY SLIP

Insured: {{ insured_name }}
Address: {{ address1 }}, {{ city }}, {{ province }}

Policy: {{ policy_number }}
Term: {{ term_start_date }} to {{ term_expiry_date }}

[Your liability-specific fields here]

Date: {{ certificate_export_date }}
```

## Creating Templates in Microsoft Word

1. Open Microsoft Word
2. Type your template structure
3. Insert Jinja2 variables using {{ variable_name }}
4. Format as desired (fonts, colors, tables, etc.)
5. Save as .docx in the docs/ directory
6. Use the exact filenames listed above

## Tips:
- Variables in double curly braces {{ }} will be replaced with actual data
- Checkbox variables (chk_*) will show ☑ or ☐
- Conditional blocks use {% if %}...{% endif %}
- Keep variable names exactly as shown (case-sensitive)
- You can use tables, formatting, headers, footers, etc.
- Test with sample data to ensure variables are replaced correctly
