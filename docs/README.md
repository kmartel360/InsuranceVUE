# Document Templates

This directory contains Word document templates (.docx) used for generating certificates and binders.

## Required Templates

### Commercial Certificate
Place one of these files (in order of preference):
- `certifcateofliability_repaired.docx`
- `certifcateofliability_fixed.docx`
- `certifcateofliability.docx`

### Auto Binder
- `auto_binder.docx`

### Home Binder
- `home_binder.docx`

### Liability Slip
- `liability_slip.docx`

## Template Variables

Templates use Jinja2 syntax for variable substitution. Common variables include:

### Client Information
- `{{ client_name }}` - Client's formatted name
- `{{ insured_name }}` - Same as client_name
- `{{ address1 }}`, `{{ address2 }}`, `{{ city }}`, `{{ province }}`, `{{ postal_code }}`

### Policy Information
- `{{ policy_number }}` - Policy number
- `{{ term_start_date }}` - Policy start date
- `{{ term_expiry_date }}` - Policy expiry date
- `{{ certificate_export_date }}` - Current date

### Coverage Information (Commercial Certificate)
- `{{ general_aggregate }}`, `{{ each_occurrence }}`
- `{{ products_and_completed_operations_aggregate }}`
- `{{ personal_and_advertising_injury_liability }}`
- `{{ medical_payments }}`, `{{ tenants_legal_liability }}`
- `{{ non_owned_automobiles }}`, `{{ hired_automobiles }}`
- `{{ description_of_operations }}`
- `{{ insurance_company }}`

### Deductibles
- `{{ each_occurrence_deductible }}`
- `{{ tenants_legal_liability_deductible }}`
- (and other coverage-specific deductibles)

### Checkboxes
- `{{ chk_claims_made }}`, `{{ chk_occurrence }}`
- `{{ chk_employers_liability }}`
- `{{ chk_cross_liability }}`
- `{{ chk_waiver_of_subrogation }}`
- (and coverage-specific checkboxes)

### Certificate Holder
- `{{ certificate_holder_name }}`
- `{{ certificate_holder_address1 }}`, `{{ certificate_holder_address2 }}`
- `{{ certificate_holder_city }}`, `{{ certificate_holder_province }}`
- `{{ certificate_holder_postal_code }}`

### Excess Liability
- `{{ excess_liability_amount }}`
- `{{ excess_liability_insurance_company }}`
- `{{ excess_liability_start }}`, `{{ excess_liability_end }}`

## Creating Templates

1. Create your document in Microsoft Word
2. Insert Jinja2 variable placeholders using the syntax `{{ variable_name }}`
3. Use conditional logic if needed: `{% if variable %}...{% endif %}`
4. Save as .docx format
5. Place in this directory with the appropriate filename

## Library Requirements

The document generation system requires:
- `docxtpl` - For template rendering
- `python-docx` (optional) - For PDF conversion
- `reportlab` (optional) - For PDF fallback
- LibreOffice (`soffice`) (optional) - For best PDF conversion quality

Install with:
```bash
pip install docxtpl python-docx reportlab
```
