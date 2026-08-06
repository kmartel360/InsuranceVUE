# Commercial Application Wizard Structure Analysis

**Generated:** January 2025  
**Purpose:** Document the existing commercial application wizard structure to facilitate mapping to the new modular document system

---

## Executive Summary

The current commercial insurance application system uses a hardcoded 8-step wizard implemented in Vue.js components. Each step contains multiple logical sections that group related form fields. The wizard collects approximately 200+ data points across various business, operational, insurance, and property-related categories.

This document analyzes the existing structure to identify:

- **8 Application Components** (wizard steps)
- **35+ Reusable Sections** (form field groupings within steps)
- **200+ Individual Fields** with their data types and validation rules
- **Template Placeholder Mappings** for document generation

### Key Insights

1. **Components vs Sections Terminology:**
   - **Components** = Wizard Steps (Business Information, Operations, etc.)
   - **Sections** = Reusable form groupings (Broker Info, Address Form, Revenue Table, etc.)

2. **Data Structure Pattern:**
   - Top-level keys match wizard steps: `broker_info`, `insured_info`, `operations`, etc.
   - Nested objects represent sections: `location.construction{}`, `location.fire_protection{}`
   - Arrays represent repeating data: `revenue_breakdown[]`, `claims[]`, `mortgagees[]`

3. **Field Types Used:**
   - Text fields (name, address, description)
   - Number fields (year, sq_ft, revenue)
   - Date fields (effective_date, claim_date)
   - Boolean/Switch (consent, has_claims, is_active)
   - Select/Dropdown (province, business_type, coverage options)
   - Radio groups (yes/no questions)
   - Checkboxes (multi-select operations, coverage options)
   - Array/Repeater (revenue lines, parties, claims)
   - Nested objects (location details, coverage config)

---

## Application Components (Wizard Steps)

### Component 1: Business Information

**Component Code:** `business_information`  
**Order:** 1  
**Description:** Captures broker details, insured party information, and policy term requirements  
**File:** `Step1Business.vue` (512 lines)

**Sections Within Component:**

1. **Brokerage Information** (section: `broker_info_basic`)
2. **Broker Declaration** (section: `broker_declaration`)
3. **Customer Information** (section: `customer_info`)
4. **Named Insured** (section: `insured_name`)
5. **Postal Address** (section: `mailing_address_form`)
6. **Business Details** (section: `business_details`)
7. **Credit Score Consent** (section: `credit_consent`)
8. **Policy Term** (section: `policy_term`)

**Total Fields:** ~35 fields

---

### Component 2: Operations & Revenue

**Component Code:** `operations_revenue`  
**Order:** 2  
**Description:** Captures business operations, revenue breakdown, subcontracting details, and experience  
**File:** `Step2Operations.vue`

**Sections Within Component:**

1. **Operations Description** (section: `operations_description`)
2. **Revenue Breakdown** (section: `revenue_breakdown_table`)
3. **Work Distribution** (section: `work_distribution`)
4. **Subcontracting** (section: `subcontracting_details`)
5. **Experience** (section: `business_experience`)
6. **Employees** (section: `employee_info`)

**Total Fields:** ~25 fields + 10-row revenue table

---

### Component 3: Insurance History

**Component Code:** `insurance_history`  
**Order:** 3  
**Description:** Captures current policy details, other insurance, claims history, and insurance status  
**File:** `Step3InsuranceHistory.vue`

**Sections Within Component:**

1. **Current/Expiring Policy** (section: `current_policy`)
2. **Other Insurance Policies** (section: `other_policies_list`)
3. **Claims History** (section: `claims_history`)
4. **New Venture/Without Insurance** (section: `insurance_status`)

**Total Fields:** ~20 fields + variable arrays (other_policies[], claims[])

---

### Component 4: Other Exposures

**Component Code:** `other_exposures`  
**Order:** 4  
**Description:** Captures high-hazard operations, cross-border work, design exposure, and XCU work  
**File:** `Step4OtherExposures.vue`

**Sections Within Component:**

1. **High-Hazard Operations Checklist** (section: `high_hazard_operations`)
2. **Cross-Border Work** (section: `cross_border_work`)
3. **Design & Professional Services** (section: `design_exposure`)
4. **XCU Coverage** (section: `xcu_exposure`)

**Total Fields:** ~30 fields (25+ operation checkboxes + exposure questions)

---

### Component 5: Location & Premises

**Component Code:** `location_premises`  
**Order:** 5  
**Description:** Captures property location, construction details, fire/crime protection, occupancy, and renovations  
**File:** `Step5Premises.vue`

**Sections Within Component:**

1. **Physical Address** (section: `physical_address_form`)
2. **Construction Details** (section: `construction_details`)
3. **Building Updates** (section: `building_updates`)
4. **Fire Protection** (section: `fire_protection`)
5. **Crime Protection** (section: `crime_protection`)
6. **Occupancy Details** (section: `occupancy_details`)
7. **Adjacent Exposures** (section: `adjacent_exposures`)
8. **Renovations** (section: `renovation_details`)
9. **Property Status** (section: `property_status`)

**Total Fields:** ~70 fields across 9 nested sections

---

### Component 6: Additional Parties

**Component Code:** `additional_parties`  
**Order:** 6  
**Description:** Captures mortgagees, loss payees, additional insureds, and tenancy information  
**File:** `Step6AdditionalParties.vue`

**Sections Within Component:**

1. **Mortgagees** (section: `mortgagees_list`)
2. **Loss Payees** (section: `loss_payees_list`)
3. **Additional Insureds** (section: `additional_insureds_list`)
4. **Tenancy Information** (section: `tenancy_info`)

**Total Fields:** ~10 fields + 3 variable arrays (parties with name, address, account#)

---

### Component 7: Coverage Schedule

**Component Code:** `coverage_schedule`  
**Order:** 7  
**Description:** Captures detailed coverage selections across property, liability, crime, and specialty coverages  
**File:** `Step7Coverage.vue`

**Sections Within Component:**

1. **Property Coverage** (section: `property_coverage`)
2. **Multi-Peril Coverage** (section: `multi_peril_coverage`)
3. **Business Interruption** (section: `business_interruption`)
4. **Equipment Breakdown** (section: `equipment_breakdown`)
5. **Crime Coverage** (section: `crime_coverage`)
6. **Liability Coverage** (section: `liability_coverage`)

**Total Fields:** ~60 fields (limits, deductibles, endorsements, checkboxes)

---

### Component 8: Review & Declarations

**Component Code:** `review_declarations`  
**Order:** 8  
**Description:** Final review of all entered data and applicant signature/declarations  
**File:** `Step8Review.vue`

**Sections Within Component:**

1. **Application Review** (section: `application_review`)
2. **Declarations** (section: `applicant_declarations`)
3. **Risk Recommendation** (section: `broker_recommendation`)

**Total Fields:** ~5 fields (signature, position, recommendation)

---

## Section Library Breakdown

Below is a detailed breakdown of each reusable section identified in the wizard, organized by complexity and reusability potential.

### High Reusability Sections (Used in Multiple Application Types)

#### Section: Mailing Address Form

**Section Code:** `mailing_address_form`  
**Section Type:** `form_group`  
**Description:** Standard mailing address capture with Canadian address validation  
**Used In Components:** `business_information`, potentially other application types

**Field Schema:**

```json
{
  "fields": [
    {
      "name": "mailing_address",
      "type": "text",
      "label": "Address",
      "required": true,
      "placeholder": "Street address",
      "validation": { "min_length": 5 }
    },
    {
      "name": "city",
      "type": "text",
      "label": "City",
      "required": true
    },
    {
      "name": "province",
      "type": "select",
      "label": "Province",
      "required": true,
      "options": ["AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT"]
    },
    {
      "name": "postal_code",
      "type": "text",
      "label": "Postal Code",
      "required": true,
      "placeholder": "A1A 1A1",
      "validation": { "pattern": "^[A-Z]\\d[A-Z] \\d[A-Z]\\d$" }
    },
    {
      "name": "country",
      "type": "text",
      "label": "Country",
      "required": true,
      "default": "Canada"
    }
  ]
}
```

**Placeholder Map:**

```json
{
  "mailing_address": "{{mailing_address}}",
  "city": "{{city}}",
  "province": "{{province}}",
  "postal_code": "{{postal_code}}",
  "country": "{{country}}"
}
```

---

#### Section: Physical Address Form

**Section Code:** `physical_address_form`  
**Section Type:** `form_group`  
**Description:** Physical location address (similar to mailing but for premises)  
**Used In Components:** `location_premises`

**Field Schema:** (Similar structure to `mailing_address_form` but with different field name prefix)

```json
{
  "fields": [
    {
      "name": "physical_address",
      "type": "text",
      "label": "Physical Address",
      "required": true
    }
    // ... same structure as mailing_address_form
  ]
}
```

---

#### Section: Contact Information

**Section Code:** `contact_info`  
**Section Type:** `form_group`  
**Description:** Phone, fax, email, website  
**Used In Components:** `business_information`

**Field Schema:**

```json
{
  "fields": [
    {
      "name": "phone",
      "type": "tel",
      "label": "Phone",
      "required": true,
      "placeholder": "(555) 555-5555",
      "validation": { "pattern": "^\\(\\d{3}\\) \\d{3}-\\d{4}$" }
    },
    {
      "name": "fax",
      "type": "tel",
      "label": "Fax",
      "required": false
    },
    {
      "name": "email",
      "type": "email",
      "label": "Email",
      "required": false,
      "validation": { "format": "email" }
    },
    {
      "name": "website",
      "type": "url",
      "label": "Website",
      "required": false
    }
  ]
}
```

---

#### Section: Revenue Breakdown Table

**Section Code:** `revenue_breakdown_table`  
**Section Type:** `repeater`  
**Description:** Table for entering operation types and corresponding revenue amounts  
**Used In Components:** `operations_revenue`

**Field Schema:**

```json
{
  "type": "repeater",
  "min_rows": 1,
  "max_rows": 10,
  "fields": [
    {
      "name": "operation",
      "type": "text",
      "label": "Operation/Classification",
      "required": true,
      "placeholder": "e.g., General Contracting"
    },
    {
      "name": "revenue",
      "type": "currency",
      "label": "Annual Revenue",
      "required": true,
      "validation": { "min": 0 }
    }
  ]
}
```

**Placeholder Map:**

```json
{
  "revenue_breakdown[0].operation": "{{revenue_line_1_operation}}",
  "revenue_breakdown[0].revenue": "{{revenue_line_1_amount}}",
  "revenue_breakdown[1].operation": "{{revenue_line_2_operation}}",
  "revenue_breakdown[1].revenue": "{{revenue_line_2_amount}}"
  // ... up to 10 lines
}
```

---

#### Section: Claims History

**Section Code:** `claims_history`  
**Section Type:** `repeater`  
**Description:** List of previous insurance claims with date, type, amount  
**Used In Components:** `insurance_history`

**Field Schema:**

```json
{
  "type": "repeater",
  "min_rows": 0,
  "fields": [
    {
      "name": "claim_date",
      "type": "date",
      "label": "Date of Loss",
      "required": true
    },
    {
      "name": "claim_type",
      "type": "select",
      "label": "Type of Claim",
      "required": true,
      "options": ["Property", "Liability", "Auto", "Other"]
    },
    {
      "name": "claim_amount",
      "type": "currency",
      "label": "Claim Amount",
      "required": true
    },
    {
      "name": "claim_description",
      "type": "textarea",
      "label": "Description",
      "required": false,
      "rows": 2
    },
    {
      "name": "claim_status",
      "type": "select",
      "label": "Status",
      "options": ["Open", "Closed", "Pending"]
    }
  ]
}
```

---

### Medium Reusability Sections (Contractor-Specific but Common)

#### Section: Brokerage Information Basic

**Section Code:** `broker_info_basic`  
**Section Type:** `form_group`  
**Description:** Broker details for application header  
**Used In Components:** `business_information`

**Field Schema:**

```json
{
  "fields": [
    {
      "name": "date",
      "type": "date",
      "label": "Date",
      "required": true,
      "default": "{{current_date}}"
    },
    {
      "name": "all_risks_branch",
      "type": "text",
      "label": "All-Risks Branch",
      "required": true
    },
    {
      "name": "name",
      "type": "text",
      "label": "Broker Name",
      "required": true
    },
    {
      "name": "phone",
      "type": "tel",
      "label": "Phone Number",
      "required": true
    }
  ]
}
```

**Placeholder Map:**

```json
{
  "date": "{{broker_date}}",
  "all_risks_branch": "{{broker_branch}}",
  "name": "{{broker_name}}",
  "phone": "{{broker_phone}}"
}
```

---

#### Section: Broker Declaration

**Section Code:** `broker_declaration`  
**Section Type:** `form_group`  
**Description:** Broker attestation about knowing the applicant  
**Used In Components:** `business_information`

**Field Schema:**

```json
{
  "fields": [
    {
      "name": "known_since_month",
      "type": "number",
      "label": "Known Applicant Since (Month)",
      "required": false,
      "validation": { "min": 1, "max": 12 },
      "placeholder": "MM"
    },
    {
      "name": "known_since_year",
      "type": "number",
      "label": "Known Applicant Since (Year)",
      "required": false,
      "placeholder": "YYYY"
    },
    {
      "name": "new_to_office",
      "type": "radio",
      "label": "New to Office?",
      "required": false,
      "options": ["Yes", "No"]
    },
    {
      "name": "reviewed_website",
      "type": "switch",
      "label": "Reviewed Company Website",
      "required": false
    }
  ]
}
```

---

#### Section: Business Details

**Section Code:** `business_details`  
**Section Type:** `form_group`  
**Description:** Business name, type, establishment year, tax numbers  
**Used In Components:** `business_information`

**Field Schema:**

```json
{
  "fields": [
    {
      "name": "operating_name",
      "type": "text",
      "label": "Operating Name (if different)",
      "required": false
    },
    {
      "name": "business_type",
      "type": "select",
      "label": "Business Type",
      "required": true,
      "options": ["Sole Proprietorship", "Partnership", "Corporation", "Limited Liability Company"]
    },
    {
      "name": "year_established",
      "type": "number",
      "label": "Year Established",
      "required": true,
      "validation": { "min": 1800, "max": 2030 }
    },
    {
      "name": "cra_business_number",
      "type": "text",
      "label": "CRA Business Number",
      "required": false,
      "placeholder": "123456789RC0001"
    }
  ]
}
```

---

#### Section: Operations Description

**Section Code:** `operations_description`  
**Section Type:** `textarea`  
**Description:** Narrative description of business operations  
**Used In Components:** `operations_revenue`

**Field Schema:**

```json
{
  "fields": [
    {
      "name": "description",
      "type": "textarea",
      "label": "Describe your business operations in detail",
      "required": true,
      "rows": 6,
      "hint": "Include types of work performed, typical project size, geographic area"
    }
  ]
}
```

**Placeholder Map:**

```json
{
  "description": "{{operations_description}}"
}
```

---

#### Section: Work Distribution

**Section Code:** `work_distribution`  
**Section Type:** `form_group`  
**Description:** Percentage breakdown of new vs repair work, subcontracting  
**Used In Components:** `operations_revenue`

**Field Schema:**

```json
{
  "fields": [
    {
      "name": "percentage_new_work",
      "type": "number",
      "label": "% New Work",
      "required": true,
      "validation": { "min": 0, "max": 100 },
      "suffix": "%"
    },
    {
      "name": "percentage_repair",
      "type": "number",
      "label": "% Repair/Renovation Work",
      "required": true,
      "validation": { "min": 0, "max": 100 },
      "suffix": "%"
    },
    {
      "name": "percentage_subcontracted",
      "type": "number",
      "label": "% Work Subcontracted",
      "required": true,
      "validation": { "min": 0, "max": 100 },
      "suffix": "%"
    }
  ]
}
```

---

#### Section: Subcontracting Details

**Section Code:** `subcontracting_details`  
**Section Type:** `form_group`  
**Description:** Subcontractor requirements and management  
**Used In Components:** `operations_revenue`

**Field Schema:**

```json
{
  "fields": [
    {
      "name": "subcontractors_certificates",
      "type": "radio",
      "label": "Do you obtain certificates of insurance from subcontractors?",
      "required": true,
      "options": ["Yes", "No"]
    },
    {
      "name": "subcontractor_minimum_limit",
      "type": "currency",
      "label": "Minimum Liability Limit Required",
      "required": false,
      "conditional": {
        "field": "subcontractors_certificates",
        "value": "Yes"
      }
    },
    {
      "name": "subcontractor_work_type",
      "type": "textarea",
      "label": "What type of work do subcontractors perform?",
      "required": false,
      "rows": 3
    }
  ]
}
```

---

#### Section: Business Experience

**Section Code:** `business_experience`  
**Section Type:** `form_group`  
**Description:** Years in business, experience in operations  
**Used In Components:** `operations_revenue`

**Field Schema:**

```json
{
  "fields": [
    {
      "name": "years_in_business_under_current_name",
      "type": "number",
      "label": "Years in Business Under Current Name",
      "required": true,
      "validation": { "min": 0 }
    },
    {
      "name": "years_experience_in_operations",
      "type": "number",
      "label": "Principal's Years of Experience in These Operations",
      "required": true,
      "validation": { "min": 0 }
    },
    {
      "name": "operated_under_different_name",
      "type": "radio",
      "label": "Have you operated under a different name?",
      "required": false,
      "options": ["Yes", "No"]
    }
  ]
}
```

---

#### Section: Employee Information

**Section Code:** `employee_info`  
**Section Type:** `form_group`  
**Description:** Number of employees and WSIB account  
**Used In Components:** `operations_revenue`

**Field Schema:**

```json
{
  "fields": [
    {
      "name": "full_time",
      "type": "number",
      "label": "Full-Time Employees",
      "required": true,
      "validation": { "min": 0 }
    },
    {
      "name": "part_time",
      "type": "number",
      "label": "Part-Time Employees",
      "required": false,
      "validation": { "min": 0 }
    },
    {
      "name": "seasonal",
      "type": "number",
      "label": "Seasonal Employees",
      "required": false,
      "validation": { "min": 0 }
    },
    {
      "name": "wsib_account_number",
      "type": "text",
      "label": "WSIB Account Number",
      "required": false
    }
  ]
}
```

---

#### Section: Current Policy

**Section Code:** `current_policy`  
**Section Type:** `form_group`  
**Description:** Details of existing/expiring insurance policy  
**Used In Components:** `insurance_history`

**Field Schema:**

```json
{
  "fields": [
    {
      "name": "policy_type",
      "type": "select",
      "label": "Policy Type",
      "required": false,
      "options": ["Commercial Property", "General Liability", "Package Policy", "Other"]
    },
    {
      "name": "broker",
      "type": "text",
      "label": "Current Broker",
      "required": false
    },
    {
      "name": "insurer",
      "type": "text",
      "label": "Current Insurer",
      "required": false
    },
    {
      "name": "expiry_date",
      "type": "date",
      "label": "Expiry Date",
      "required": false
    },
    {
      "name": "expiring_premium",
      "type": "currency",
      "label": "Current Premium",
      "required": false
    },
    {
      "name": "target_premium",
      "type": "currency",
      "label": "Target Premium",
      "required": false
    },
    {
      "name": "renewal_offered",
      "type": "radio",
      "label": "Renewal Offered?",
      "required": false,
      "options": ["Yes", "No"]
    }
  ]
}
```

---

#### Section: Insurance Status

**Section Code:** `insurance_status`  
**Section Type:** `form_group`  
**Description:** New venture, without insurance, cancellation status  
**Used In Components:** `insurance_history`

**Field Schema:**

```json
{
  "fields": [
    {
      "name": "is_new_venture",
      "type": "switch",
      "label": "Is this a new business venture?",
      "required": false
    },
    {
      "name": "currently_without_insurance",
      "type": "switch",
      "label": "Currently without insurance?",
      "required": false
    },
    {
      "name": "insurance_cancelled",
      "type": "switch",
      "label": "Has insurance ever been cancelled or non-renewed?",
      "required": false
    },
    {
      "name": "cancellation_reason",
      "type": "textarea",
      "label": "If yes, please explain",
      "required": false,
      "rows": 3,
      "conditional": {
        "field": "insurance_cancelled",
        "value": true
      }
    }
  ]
}
```

---

### Low Reusability / Specialized Sections

#### Section: High-Hazard Operations Checklist

**Section Code:** `high_hazard_operations`  
**Section Type:** `checkbox_group`  
**Description:** 25+ specialized operation types requiring additional underwriting  
**Used In Components:** `other_exposures`

**Field Schema:**

```json
{
  "type": "checkbox_group",
  "fields": [
    { "name": "airport", "label": "Airport work" },
    { "name": "alarm_system", "label": "Alarm System installation" },
    { "name": "asbestos", "label": "Asbestos abatement" },
    { "name": "blasting", "label": "Blasting operations" },
    { "name": "bridge_dam", "label": "Bridge or dam construction" },
    { "name": "caisson", "label": "Caisson work" },
    { "name": "cranes", "label": "Cranes over 5 tons" },
    { "name": "demolition", "label": "Demolition work" },
    { "name": "dock", "label": "Dock/marine work" },
    { "name": "excavation", "label": "Excavation over 15 feet" },
    { "name": "explosives", "label": "Explosives handling" },
    { "name": "fire_restoration", "label": "Fire/smoke restoration" },
    { "name": "gas_oil", "label": "Gas/Oil facilities" },
    { "name": "hot_tarring", "label": "Hot tar roofing" },
    { "name": "land_clearing", "label": "Land clearing" },
    { "name": "mould", "label": "Mould remediation" },
    { "name": "pesticides", "label": "Pesticide application" },
    { "name": "pile_driving", "label": "Pile driving" },
    { "name": "raising_moving", "label": "Raising/moving buildings" },
    { "name": "shoring", "label": "Shoring/underpinning" },
    { "name": "snow_removal", "label": "Snow removal (commercial)" },
    { "name": "sprinkler_system", "label": "Sprinkler system installation" },
    { "name": "tunneling", "label": "Tunneling work" },
    { "name": "underpinning", "label": "Underpinning" },
    { "name": "welding", "label": "Welding/cutting" }
  ]
}
```

**Placeholder Map:** Each checkbox maps to a checkbox symbol in template

```json
{
  "airport": "{{high_hazard_airport_checkbox}}",
  "alarm_system": "{{high_hazard_alarm_checkbox}}"
  // ... etc
}
```

---

#### Section: Cross-Border Work

**Section Code:** `cross_border_work`  
**Section Type:** `form_group`  
**Description:** USA and foreign work exposure questions  
**Used In Components:** `other_exposures`

**Field Schema:**

```json
{
  "fields": [
    {
      "name": "has_usa_work",
      "type": "switch",
      "label": "Do you perform work in the USA?",
      "required": false
    },
    {
      "name": "usa_work_percentage",
      "type": "number",
      "label": "% of Revenue from USA Work",
      "required": false,
      "suffix": "%",
      "conditional": { "field": "has_usa_work", "value": true }
    },
    {
      "name": "has_foreign_work",
      "type": "switch",
      "label": "Do you perform work outside USA/Canada?",
      "required": false
    },
    {
      "name": "foreign_work_countries",
      "type": "text",
      "label": "Which countries?",
      "required": false,
      "conditional": { "field": "has_foreign_work", "value": true }
    }
  ]
}
```

---

#### Section: Design Exposure

**Section Code:** `design_exposure`  
**Section Type:** `form_group`  
**Description:** Professional/engineering services questions  
**Used In Components:** `other_exposures`

**Field Schema:**

```json
{
  "fields": [
    {
      "name": "is_registered_designer",
      "type": "switch",
      "label": "Are you a registered designer/engineer?",
      "required": false
    },
    {
      "name": "is_registered_code_agent",
      "type": "switch",
      "label": "Are you a registered code agent?",
      "required": false
    },
    {
      "name": "performed_by_others",
      "type": "switch",
      "label": "Are design services performed by others?",
      "required": false
    }
  ]
}
```

---

#### Section: XCU Exposure

**Section Code:** `xcu_exposure`  
**Section Type:** `form_group`  
**Description:** Explosion, collapse, underground damage exposure  
**Used In Components:** `other_exposures`

**Field Schema:**

```json
{
  "fields": [
    {
      "name": "xcu_exposure",
      "type": "textarea",
      "label": "Describe any explosion, collapse, or underground (XCU) exposure",
      "required": false,
      "rows": 4,
      "hint": "Detail any work involving blasting, excavation near structures, or underground utilities"
    }
  ]
}
```

---

#### Section: Construction Details

**Section Code:** `construction_details`  
**Section Type:** `nested_group`  
**Description:** Building construction characteristics  
**Used In Components:** `location_premises`

**Field Schema:**

```json
{
  "type": "nested_group",
  "fields": [
    {
      "name": "year_built",
      "type": "number",
      "label": "Year Built",
      "required": true,
      "validation": { "min": 1800, "max": 2030 }
    },
    {
      "name": "sq_ft",
      "type": "number",
      "label": "Square Footage",
      "required": true,
      "suffix": "sq ft"
    },
    {
      "name": "stories",
      "type": "number",
      "label": "Number of Stories",
      "required": true,
      "validation": { "min": 1, "max": 100 }
    },
    {
      "name": "exterior_walls",
      "type": "select",
      "label": "Exterior Walls",
      "required": true,
      "options": [
        "Masonry",
        "Frame",
        "Concrete Block",
        "Steel",
        "Aluminum Siding",
        "Vinyl Siding",
        "Stucco"
      ]
    },
    {
      "name": "floors",
      "type": "select",
      "label": "Floors",
      "required": true,
      "options": ["Concrete", "Wood", "Steel", "Composite"]
    },
    {
      "name": "basement",
      "type": "radio",
      "label": "Basement",
      "required": true,
      "options": ["Full", "Partial", "None"]
    },
    {
      "name": "roof_construction",
      "type": "select",
      "label": "Roof Construction",
      "required": true,
      "options": ["Pitched", "Flat", "Hip", "Gable", "Combination"]
    },
    {
      "name": "roof_covering",
      "type": "select",
      "label": "Roof Covering",
      "required": true,
      "options": [
        "Asphalt Shingles",
        "Metal",
        "Tile",
        "Slate",
        "Cedar Shake",
        "Tar & Gravel",
        "Rubber Membrane",
        "Other"
      ]
    },
    {
      "name": "electrical",
      "type": "select",
      "label": "Electrical",
      "required": true,
      "options": ["Fuses", "Circuit Breakers", "Updated", "Unknown"]
    },
    {
      "name": "plumbing_type",
      "type": "select",
      "label": "Plumbing",
      "required": true,
      "options": ["Copper", "PVC", "Galvanized", "PEX", "Mixed", "Unknown"]
    },
    {
      "name": "heating_type",
      "type": "select",
      "label": "Heating Type",
      "required": true,
      "options": [
        "Forced Air Gas",
        "Forced Air Oil",
        "Electric Baseboard",
        "Heat Pump",
        "Radiant",
        "Other"
      ]
    },
    {
      "name": "fuel",
      "type": "select",
      "label": "Fuel Type",
      "required": false,
      "options": ["Natural Gas", "Propane", "Oil", "Electricity", "Wood", "Other"]
    }
  ]
}
```

**Placeholder Map:**

```json
{
  "year_built": "{{construction_year_built}}",
  "sq_ft": "{{construction_sq_ft}}",
  "stories": "{{construction_stories}}",
  "exterior_walls": "{{construction_exterior_walls}}"
  // ... etc
}
```

---

#### Section: Building Updates

**Section Code:** `building_updates`  
**Section Type:** `nested_group`  
**Description:** Tracking updates to electrical, plumbing, heating, roof  
**Used In Components:** `location_premises`

**Field Schema:**

```json
{
  "type": "nested_group",
  "fields": [
    {
      "name": "electrical_year",
      "type": "number",
      "label": "Electrical Updated (Year)",
      "required": false,
      "placeholder": "YYYY"
    },
    {
      "name": "electrical_extent",
      "type": "select",
      "label": "Extent of Electrical Update",
      "required": false,
      "options": ["Complete", "Partial", "Service Panel Only"]
    },
    {
      "name": "plumbing_year",
      "type": "number",
      "label": "Plumbing Updated (Year)",
      "required": false
    },
    {
      "name": "plumbing_extent",
      "type": "select",
      "label": "Extent of Plumbing Update",
      "required": false,
      "options": ["Complete", "Partial"]
    },
    {
      "name": "heating_year",
      "type": "number",
      "label": "Heating Updated (Year)",
      "required": false
    },
    {
      "name": "heating_extent",
      "type": "select",
      "label": "Extent of Heating Update",
      "required": false,
      "options": ["Complete", "Furnace Only"]
    },
    {
      "name": "roof_year",
      "type": "number",
      "label": "Roof Updated (Year)",
      "required": false
    },
    {
      "name": "roof_extent",
      "type": "select",
      "label": "Extent of Roof Update",
      "required": false,
      "options": ["Complete Replacement", "Re-shingled", "Patched"]
    }
  ]
}
```

---

#### Section: Fire Protection

**Section Code:** `fire_protection`  
**Section Type:** `nested_group`  
**Description:** Fire hydrants, sprinklers, alarms, extinguishers  
**Used In Components:** `location_premises`

**Field Schema:**

```json
{
  "type": "nested_group",
  "fields": [
    {
      "name": "hydrants_distance",
      "type": "number",
      "label": "Distance to Fire Hydrants (feet)",
      "required": false,
      "suffix": "ft"
    },
    {
      "name": "fire_dept_distance",
      "type": "number",
      "label": "Distance to Fire Department (miles)",
      "required": false,
      "suffix": "mi"
    },
    {
      "name": "portable_extinguishers",
      "type": "switch",
      "label": "Portable Fire Extinguishers",
      "required": false
    },
    {
      "name": "extinguishing_agent",
      "type": "select",
      "label": "Extinguishing Agent",
      "required": false,
      "options": ["ABC Dry Chemical", "CO2", "Water", "Foam", "Other"]
    },
    {
      "name": "has_sprinkler",
      "type": "switch",
      "label": "Automatic Sprinkler System",
      "required": false
    },
    {
      "name": "sprinkler_percentage",
      "type": "number",
      "label": "% of Building Sprinklered",
      "required": false,
      "suffix": "%",
      "conditional": { "field": "has_sprinkler", "value": true }
    },
    {
      "name": "sprinkler_design_occupancy",
      "type": "select",
      "label": "Sprinkler Design Occupancy",
      "required": false,
      "options": ["Light Hazard", "Ordinary Hazard Group 1", "Ordinary Hazard Group 2"],
      "conditional": { "field": "has_sprinkler", "value": true }
    },
    {
      "name": "standpipe_and_hose",
      "type": "switch",
      "label": "Standpipe and Hose",
      "required": false
    },
    {
      "name": "fire_alarm_type",
      "type": "select",
      "label": "Fire Alarm Type",
      "required": false,
      "options": ["None", "Local", "Central Station", "Direct to Fire Dept"]
    }
  ]
}
```

---

#### Section: Crime Protection

**Section Code:** `crime_protection`  
**Section Type:** `nested_group`  
**Description:** Burglar alarms, safes, security measures  
**Used In Components:** `location_premises`

**Field Schema:**

```json
{
  "type": "nested_group",
  "fields": [
    {
      "name": "burglar_alarm_type",
      "type": "select",
      "label": "Burglar Alarm Type",
      "required": false,
      "options": ["None", "Local", "Central Station", "Direct to Police"]
    },
    {
      "name": "safe_type",
      "type": "select",
      "label": "Safe Type",
      "required": false,
      "options": ["None", "Fireproof", "Burglary-Resistant", "Both"]
    },
    {
      "name": "safe_class",
      "type": "select",
      "label": "Safe Class",
      "required": false,
      "options": ["C", "E", "ER", "TL-15", "TL-30", "TRTL-30"],
      "conditional": { "field": "safe_type", "value": ["Burglary-Resistant", "Both"] }
    },
    {
      "name": "other_protection",
      "type": "textarea",
      "label": "Other Crime Protection Measures",
      "required": false,
      "rows": 2
    }
  ]
}
```

---

#### Section: Occupancy Details

**Section Code:** `occupancy_details`  
**Section Type:** `nested_group`  
**Description:** How the property is occupied, tenants, vacancy  
**Used In Components:** `location_premises`

**Field Schema:**

```json
{
  "type": "nested_group",
  "fields": [
    {
      "name": "sq_ft_by_insured",
      "type": "number",
      "label": "Sq Ft Occupied by Insured",
      "required": true,
      "suffix": "sq ft"
    },
    {
      "name": "occupied_as",
      "type": "text",
      "label": "Occupied As",
      "required": true,
      "hint": "e.g., Office, Warehouse, Shop"
    },
    {
      "name": "sq_ft_by_others",
      "type": "number",
      "label": "Sq Ft Occupied by Others",
      "required": false,
      "suffix": "sq ft"
    },
    {
      "name": "other_occupants",
      "type": "repeater",
      "label": "Other Occupants",
      "required": false,
      "fields": [
        { "name": "tenant_name", "type": "text", "label": "Tenant Name" },
        { "name": "occupancy_type", "type": "text", "label": "Type of Occupancy" },
        { "name": "sq_ft", "type": "number", "label": "Sq Ft", "suffix": "sq ft" }
      ]
    },
    {
      "name": "portion_vacant",
      "type": "switch",
      "label": "Is any portion vacant?",
      "required": false
    },
    {
      "name": "vacant_sq_ft",
      "type": "number",
      "label": "Vacant Sq Ft",
      "required": false,
      "suffix": "sq ft",
      "conditional": { "field": "portion_vacant", "value": true }
    },
    {
      "name": "vacancy_reason",
      "type": "text",
      "label": "Reason for Vacancy",
      "required": false,
      "conditional": { "field": "portion_vacant", "value": true }
    },
    {
      "name": "vacancy_duration",
      "type": "select",
      "label": "Expected Duration of Vacancy",
      "required": false,
      "options": ["< 30 days", "30-60 days", "60-90 days", "> 90 days"],
      "conditional": { "field": "portion_vacant", "value": true }
    }
  ]
}
```

---

#### Section: Adjacent Exposures

**Section Code:** `adjacent_exposures`  
**Section Type:** `nested_group`  
**Description:** Details of buildings/operations adjacent to insured property  
**Used In Components:** `location_premises`

**Field Schema:**

```json
{
  "type": "nested_group",
  "fields": [
    {
      "name": "left_distance",
      "type": "number",
      "label": "Distance to Left (feet)",
      "required": false,
      "suffix": "ft"
    },
    {
      "name": "left_occupancy",
      "type": "text",
      "label": "Left Occupancy",
      "required": false
    },
    {
      "name": "right_distance",
      "type": "number",
      "label": "Distance to Right (feet)",
      "required": false,
      "suffix": "ft"
    },
    {
      "name": "right_occupancy",
      "type": "text",
      "label": "Right Occupancy",
      "required": false
    },
    {
      "name": "behind_distance",
      "type": "number",
      "label": "Distance Behind (feet)",
      "required": false,
      "suffix": "ft"
    },
    {
      "name": "behind_occupancy",
      "type": "text",
      "label": "Behind Occupancy",
      "required": false
    },
    {
      "name": "front_distance",
      "type": "number",
      "label": "Distance in Front (feet)",
      "required": false,
      "suffix": "ft"
    },
    {
      "name": "front_occupancy",
      "type": "text",
      "label": "Front Occupancy",
      "required": false
    },
    {
      "name": "clear_all_directions",
      "type": "switch",
      "label": "Clear on all sides (100+ feet)",
      "required": false
    },
    {
      "name": "exposures_unknown",
      "type": "switch",
      "label": "Exposures unknown",
      "required": false
    }
  ]
}
```

---

#### Section: Renovation Details

**Section Code:** `renovation_details`  
**Section Type:** `nested_group`  
**Description:** Planned or ongoing renovation information  
**Used In Components:** `location_premises`

**Field Schema:**

```json
{
  "type": "nested_group",
  "fields": [
    {
      "name": "will_renovate",
      "type": "switch",
      "label": "Are renovations planned or in progress?",
      "required": false
    },
    {
      "name": "start_date",
      "type": "date",
      "label": "Start Date",
      "required": false,
      "conditional": { "field": "will_renovate", "value": true }
    },
    {
      "name": "completion_date",
      "type": "date",
      "label": "Expected Completion Date",
      "required": false,
      "conditional": { "field": "will_renovate", "value": true }
    },
    {
      "name": "description",
      "type": "textarea",
      "label": "Description of Work",
      "required": false,
      "rows": 3,
      "conditional": { "field": "will_renovate", "value": true }
    },
    {
      "name": "structural_work",
      "type": "switch",
      "label": "Involves structural work?",
      "required": false,
      "conditional": { "field": "will_renovate", "value": true }
    },
    {
      "name": "structural_details",
      "type": "textarea",
      "label": "Structural Work Details",
      "required": false,
      "rows": 2,
      "conditional": { "field": "structural_work", "value": true }
    },
    {
      "name": "renovation_value",
      "type": "currency",
      "label": "Value of Renovations",
      "required": false,
      "conditional": { "field": "will_renovate", "value": true }
    },
    {
      "name": "occupied_during",
      "type": "radio",
      "label": "Building occupied during renovations?",
      "required": false,
      "options": ["Yes", "No", "Partial"],
      "conditional": { "field": "will_renovate", "value": true }
    },
    {
      "name": "performed_by",
      "type": "select",
      "label": "Work Performed By",
      "required": false,
      "options": ["Insured", "Licensed Contractors", "Mix of Both"],
      "conditional": { "field": "will_renovate", "value": true }
    },
    {
      "name": "contractors_have_cgl",
      "type": "switch",
      "label": "Contractors have CGL insurance?",
      "required": false,
      "conditional": { "field": "performed_by", "value": ["Licensed Contractors", "Mix of Both"] }
    }
  ]
}
```

---

#### Section: Mortgagees List

**Section Code:** `mortgagees_list`  
**Section Type:** `repeater`  
**Description:** List of mortgage holders with interest in property  
**Used In Components:** `additional_parties`

**Field Schema:**

```json
{
  "type": "repeater",
  "min_rows": 0,
  "fields": [
    {
      "name": "name",
      "type": "text",
      "label": "Mortgagee Name",
      "required": true
    },
    {
      "name": "address",
      "type": "text",
      "label": "Address",
      "required": true
    },
    {
      "name": "account_number",
      "type": "text",
      "label": "Account/Loan Number",
      "required": false
    }
  ]
}
```

---

#### Section: Loss Payees List

**Section Code:** `loss_payees_list`  
**Section Type:** `repeater`  
**Description:** List of parties to be paid in event of loss  
**Used In Components:** `additional_parties`

**Field Schema:** (Same structure as mortgagees_list)

---

#### Section: Additional Insureds List

**Section Code:** `additional_insureds_list`  
**Section Type:** `repeater`  
**Description:** Parties to be added as additional insureds on liability policy  
**Used In Components:** `additional_parties`

**Field Schema:** (Same structure as mortgagees_list)

---

#### Section: Tenancy Information

**Section Code:** `tenancy_info`  
**Section Type:** `form_group`  
**Description:** Details if insured is a tenant  
**Used In Components:** `additional_parties`

**Field Schema:**

```json
{
  "fields": [
    {
      "name": "is_tenant",
      "type": "switch",
      "label": "Is the insured a tenant?",
      "required": false
    },
    {
      "name": "lease_reviewed",
      "type": "switch",
      "label": "Has lease been reviewed for hold harmless/indemnity clauses?",
      "required": false,
      "conditional": { "field": "is_tenant", "value": true }
    },
    {
      "name": "landlord_name",
      "type": "text",
      "label": "Landlord Name",
      "required": false,
      "conditional": { "field": "is_tenant", "value": true }
    }
  ]
}
```

---

#### Section: Property Coverage

**Section Code:** `property_coverage`  
**Section Type:** `nested_group`  
**Description:** Building and contents coverage limits and options  
**Used In Components:** `coverage_schedule`

**Field Schema:**

```json
{
  "type": "nested_group",
  "fields": [
    {
      "name": "building_limit",
      "type": "currency",
      "label": "Building Limit",
      "required": false
    },
    {
      "name": "contents_limit",
      "type": "currency",
      "label": "Contents Limit",
      "required": false
    },
    {
      "name": "deductible",
      "type": "currency",
      "label": "Deductible",
      "required": false
    },
    {
      "name": "valuation",
      "type": "select",
      "label": "Valuation",
      "required": false,
      "options": ["Replacement Cost", "Actual Cash Value", "Agreed Value"]
    },
    {
      "name": "coinsurance",
      "type": "select",
      "label": "Coinsurance",
      "required": false,
      "options": ["80%", "90%", "100%", "None"]
    },
    {
      "name": "earthquake_coverage",
      "type": "switch",
      "label": "Earthquake Coverage",
      "required": false
    },
    {
      "name": "flood_coverage",
      "type": "switch",
      "label": "Flood Coverage",
      "required": false
    }
  ]
}
```

---

#### Section: Liability Coverage

**Section Code:** `liability_coverage`  
**Section Type:** `nested_group`  
**Description:** Commercial general liability coverage options  
**Used In Components:** `coverage_schedule`

**Field Schema:**

```json
{
  "type": "nested_group",
  "fields": [
    {
      "name": "cgl_limit",
      "type": "select",
      "label": "CGL General Aggregate Limit",
      "required": false,
      "options": ["$1,000,000", "$2,000,000", "$3,000,000", "$5,000,000", "$10,000,000"]
    },
    {
      "name": "occurrence_limit",
      "type": "select",
      "label": "Per Occurrence Limit",
      "required": false,
      "options": ["$1,000,000", "$2,000,000", "$3,000,000", "$5,000,000"]
    },
    {
      "name": "tenants_legal",
      "type": "switch",
      "label": "Tenant's Legal Liability",
      "required": false
    },
    {
      "name": "non_owned_auto",
      "type": "switch",
      "label": "Non-Owned Auto Liability",
      "required": false
    },
    {
      "name": "employers_bi",
      "type": "switch",
      "label": "Employer's Bodily Injury",
      "required": false
    },
    {
      "name": "voluntary_compensation",
      "type": "switch",
      "label": "Voluntary Compensation",
      "required": false
    },
    {
      "name": "crane_hoist",
      "type": "switch",
      "label": "Crane & Hoist Liability",
      "required": false
    },
    {
      "name": "xcu_coverage",
      "type": "radio",
      "label": "XCU Coverage",
      "required": false,
      "options": ["Included", "Excluded", "Removed"]
    },
    {
      "name": "rip_and_tear",
      "type": "switch",
      "label": "Rip and Tear Coverage",
      "required": false
    },
    {
      "name": "pollution_coverage",
      "type": "switch",
      "label": "Pollution Liability",
      "required": false
    },
    {
      "name": "umbrella_limit",
      "type": "select",
      "label": "Umbrella Liability Limit",
      "required": false,
      "options": ["None", "$1,000,000", "$2,000,000", "$5,000,000", "$10,000,000"]
    }
  ]
}
```

---

#### Section: Applicant Declarations

**Section Code:** `applicant_declarations`  
**Section Type:** `form_group`  
**Description:** Signature and attestation fields  
**Used In Components:** `review_declarations`

**Field Schema:**

```json
{
  "fields": [
    {
      "name": "applicant_name_position",
      "type": "text",
      "label": "Applicant Name & Position",
      "required": true,
      "hint": "Full name and title (e.g., John Smith, President)"
    },
    {
      "name": "signature_date",
      "type": "date",
      "label": "Date",
      "required": true,
      "default": "{{current_date}}"
    }
  ]
}
```

---

#### Section: Broker Recommendation

**Section Code:** `broker_recommendation`  
**Section Type:** `form_group`  
**Description:** Broker's recommendation to bind or decline risk  
**Used In Components:** `review_declarations`

**Field Schema:**

```json
{
  "fields": [
    {
      "name": "recommend_risk",
      "type": "radio",
      "label": "Broker Recommendation",
      "required": true,
      "options": ["Recommend Risk", "Do Not Recommend Risk"]
    },
    {
      "name": "recommendation_notes",
      "type": "textarea",
      "label": "Notes/Comments",
      "required": false,
      "rows": 4
    }
  ]
}
```

---

## Template Placeholder Mapping Summary

### Mapping Pattern

The document generator maps form field names to Word template placeholders using this pattern:

**Pattern:** `{{section_prefix_field_name}}`

**Examples:**

- `broker_info.name` → `{{broker_name}}`
- `insured_info.mailing_address` → `{{mailing_address}}`
- `operations.description` → `{{operations_description}}`
- `location.construction.year_built` → `{{construction_year_built}}`
- `coverage.liability.cgl_limit` → `{{liability_cgl_limit}}`

### Array/Repeater Mapping

Arrays use indexed placeholders:

**Pattern:** `{{section_field_index_property}}`

**Examples:**

- `revenue_breakdown[0].operation` → `{{revenue_line_1_operation}}`
- `revenue_breakdown[0].revenue` → `{{revenue_line_1_amount}}`
- `claims[0].claim_date` → `{{claim_1_date}}`
- `mortgagees[0].name` → `{{mortgagee_1_name}}`

### Checkbox/Boolean Mapping

Checkboxes render as Unicode symbols:

**Pattern:** `{{field_name_checkbox}}`

**Rendering:**

- `true` → `☒` (checked box U+2612)
- `false` → `☐` (empty box U+2610)

**Examples:**

- `high_hazard.operations.airport` → `{{high_hazard_airport_checkbox}}`
- `coverage.liability.xcu_coverage` → `{{liability_xcu_checkbox}}`

---

## Implementation Recommendations

### 1. Database Configuration Approach

**Recommended Strategy:** Hybrid approach combining database-driven configuration with existing hardcoded components for stability

#### Phase 1: Catalog Existing (Current Task)

- ✅ Create section records in `section_library` table for all 35+ sections
- ✅ Create component records in `application_components` table for all 8 steps
- ✅ Create junction records in `component_sections` linking sections to components
- ⏳ Keep existing Vue components functional (Step1Business.vue, etc.)

#### Phase 2: Gradual Migration

- Build new dynamic form renderer component
- Test with one wizard step at a time
- Compare output between hardcoded and dynamic versions
- Migrate when confidence is high

#### Phase 3: Full Dynamic System

- Replace hardcoded Step components with dynamic renderer
- Load component/section configuration from database
- Generate forms based on field_schema JSON
- Maintain backward compatibility for existing applications

### 2. Field Schema JSON Structure

**Recommended format for `section_library.field_schema`:**

```json
{
  "version": "1.0",
  "type": "form_group",
  "fields": [
    {
      "name": "field_name",
      "type": "text|number|date|select|switch|radio|textarea|currency|tel|email|url",
      "label": "Display Label",
      "required": true|false,
      "placeholder": "Placeholder text",
      "hint": "Help text below field",
      "default": "Default value",
      "validation": {
        "min": 0,
        "max": 100,
        "min_length": 5,
        "max_length": 255,
        "pattern": "regex pattern",
        "format": "email|phone|postal_code|currency"
      },
      "options": ["Option 1", "Option 2"],
      "conditional": {
        "field": "other_field_name",
        "operator": "equals|not_equals|in|not_in",
        "value": "comparison_value"
      },
      "suffix": "sq ft|%|years",
      "prefix": "$|#"
    }
  ]
}
```

**For repeater sections:**

```json
{
  "version": "1.0",
  "type": "repeater",
  "min_rows": 0,
  "max_rows": 10,
  "default_rows": 1,
  "add_button_text": "Add Row",
  "remove_button_text": "Remove",
  "fields": [
    {
      "name": "sub_field_1",
      "type": "text",
      "label": "Column 1"
    },
    {
      "name": "sub_field_2",
      "type": "currency",
      "label": "Column 2"
    }
  ]
}
```

**For nested groups:**

```json
{
  "version": "1.0",
  "type": "nested_group",
  "label": "Group Heading",
  "collapsible": true,
  "collapsed_by_default": false,
  "fields": [
    // ... nested field definitions
  ]
}
```

### 3. Placeholder Mapping Storage

**Recommended: Store in `application_components.placeholder_map` as JSON:**

```json
{
  "broker_info": {
    "name": "{{broker_name}}",
    "phone": "{{broker_phone}}",
    "all_risks_branch": "{{broker_branch}}"
  },
  "insured_info": {
    "name": "{{insured_name}}",
    "mailing_address": "{{mailing_address}}",
    "city": "{{city}}"
  }
}
```

**Alternative: Store in `section_library.placeholder_map`:**

Each section knows its own placeholder mappings, components inherit them.

### 4. Handling Arrays and Nested Objects

**Challenge:** `form_data` has nested structures like:

```json
{
  "location": {
    "construction": {
      "year_built": 1995,
      "sq_ft": 5000
    }
  },
  "revenue_breakdown": [
    { "operation": "General Contracting", "revenue": 500000 },
    { "operation": "Renovations", "revenue": 200000 }
  ]
}
```

**Recommendation:**

1. **Nested Objects:** Use dot notation in placeholder_map

   ```json
   {
     "location.construction.year_built": "{{construction_year_built}}",
     "location.construction.sq_ft": "{{construction_sq_ft}}"
   }
   ```

2. **Arrays:** Use templated placeholder names with index substitution

   ```json
   {
     "revenue_breakdown[{index}].operation": "{{revenue_line_{index}_operation}}",
     "revenue_breakdown[{index}].revenue": "{{revenue_line_{index}_amount}}"
   }
   ```

3. **Document Generator Enhancement:** Update `_fill_contractor_with_location_template` to handle dynamic placeholder resolution from database configuration

### 5. Component Dependencies

**Implement `depends_on_components` for conditional steps:**

```json
{
  "component_code": "location_premises",
  "depends_on_components": [
    {
      "component_code": "business_information",
      "required_fields": ["insured_info.name", "policy_info.effective_date"]
    }
  ]
}
```

**Use for:**

- Disabling steps until prerequisites are met
- Validation before allowing progression
- Dynamic step visibility

### 6. Section Reusability Tiers

**Tier 1 - Universal (Use across all application types):**

- `mailing_address_form`
- `physical_address_form`
- `contact_info`
- `business_details`
- `employee_info`
- `claims_history`

**Tier 2 - Category-Specific (Contractors, Professional Services, etc.):**

- `operations_description`
- `revenue_breakdown_table`
- `subcontracting_details`
- `high_hazard_operations`

**Tier 3 - Application-Specific (Single application type):**

- `xcu_exposure` (Contractors only)
- `renovation_details` (Property/Contractors)

**Implementation:** Use `section_library.used_in_components` to track which components reference each section.

### 7. Migration Path from Hardcoded to Dynamic

**Step-by-Step Migration:**

1. **Populate Database (Week 1)**
   - Run seed script to create all 35+ sections
   - Create all 8 components
   - Link sections to components with proper order_position
   - Verify against existing Vue components

2. **Build Dynamic Form Renderer (Week 2-3)**
   - Create `DynamicFormSection.vue` component
   - Accepts `field_schema` JSON prop
   - Renders appropriate Vuetify components based on field type
   - Handles validation, conditional logic, nested structures

3. **Create Hybrid Step Components (Week 4)**
   - Wrap existing Step1Business.vue with database loader
   - Load section configuration from API
   - Compare rendered output with hardcoded version
   - Flag discrepancies

4. **Test and Validate (Week 5-6)**
   - Generate test applications using both systems
   - Compare generated Word documents
   - Verify placeholder replacement accuracy
   - Test all conditional logic and validation rules

5. **Replace Components One at a Time (Week 7-10)**
   - Start with simplest step (Step 1 or Step 8)
   - Replace hardcoded component with dynamic renderer
   - Monitor for issues
   - Proceed to next step only when stable

6. **Full Cutover (Week 11-12)**
   - Remove hardcoded Step components
   - ApplicationWizard.vue loads steps from database
   - All forms dynamically generated
   - Maintain migration rollback plan

### 8. Frontend Dynamic Form Component Architecture

**Recommended Component Structure:**

```
src/components/forms/
  DynamicFormRenderer.vue         (Main entry point)
  DynamicFormSection.vue          (Renders a section with heading)
  DynamicFormField.vue            (Renders single field based on type)
  DynamicFormRepeater.vue         (Handles array/repeater sections)
  DynamicFormNestedGroup.vue      (Handles nested object sections)
  validators.js                   (Validation rule generators)
  conditionalLogic.js             (Show/hide logic evaluator)
```

**DynamicFormField.vue props:**

```javascript
props: {
  fieldConfig: Object,    // Field schema from database
  modelValue: Any,        // v-model binding
  formData: Object,       // Full form data for conditional logic
}
```

**Field type mapping:**

- `text` → `v-text-field`
- `number` → `v-text-field type="number"`
- `currency` → `v-text-field` with currency formatting
- `date` → `v-text-field type="date"`
- `select` → `v-select`
- `radio` → `v-radio-group`
- `switch` → `v-switch`
- `checkbox` → `v-checkbox`
- `textarea` → `v-textarea`
- `tel` → `v-text-field type="tel"`
- `email` → `v-text-field type="email"`
- `url` → `v-text-field type="url"`

---

## Data Structure Examples

### Example 1: Simple Text Field

```json
{
  "section_code": "operations_description",
  "section_type": "textarea",
  "name": "Operations Description",
  "field_schema": {
    "version": "1.0",
    "type": "form_group",
    "fields": [
      {
        "name": "description",
        "type": "textarea",
        "label": "Describe your business operations in detail",
        "required": true,
        "rows": 6,
        "placeholder": "Include types of work performed, typical project size, geographic area...",
        "hint": "Provide enough detail for underwriters to assess risk"
      }
    ]
  },
  "placeholder_map": {
    "description": "{{operations_description}}"
  }
}
```

### Example 2: Revenue Breakdown Repeater

```json
{
  "section_code": "revenue_breakdown_table",
  "section_type": "repeater",
  "name": "Revenue Breakdown",
  "field_schema": {
    "version": "1.0",
    "type": "repeater",
    "min_rows": 1,
    "max_rows": 10,
    "default_rows": 3,
    "add_button_text": "Add Revenue Line",
    "remove_button_text": "Remove",
    "fields": [
      {
        "name": "operation",
        "type": "text",
        "label": "Operation/Classification",
        "required": true,
        "placeholder": "e.g., General Contracting"
      },
      {
        "name": "revenue",
        "type": "currency",
        "label": "Annual Revenue",
        "required": true,
        "validation": { "min": 0 },
        "prefix": "$"
      }
    ]
  },
  "placeholder_map": {
    "revenue_breakdown[{index}].operation": "{{revenue_line_{index}_operation}}",
    "revenue_breakdown[{index}].revenue": "{{revenue_line_{index}_amount}}"
  },
  "max_array_index": 10
}
```

### Example 3: Construction Details Nested Group

```json
{
  "section_code": "construction_details",
  "section_type": "nested_group",
  "name": "Construction Details",
  "field_schema": {
    "version": "1.0",
    "type": "nested_group",
    "label": "Building Construction",
    "collapsible": true,
    "collapsed_by_default": false,
    "fields": [
      {
        "name": "year_built",
        "type": "number",
        "label": "Year Built",
        "required": true,
        "validation": { "min": 1800, "max": 2030 }
      },
      {
        "name": "sq_ft",
        "type": "number",
        "label": "Square Footage",
        "required": true,
        "suffix": "sq ft"
      },
      {
        "name": "stories",
        "type": "number",
        "label": "Number of Stories",
        "required": true,
        "validation": { "min": 1, "max": 100 }
      },
      {
        "name": "exterior_walls",
        "type": "select",
        "label": "Exterior Walls",
        "required": true,
        "options": [
          "Masonry",
          "Frame",
          "Concrete Block",
          "Steel",
          "Aluminum Siding",
          "Vinyl Siding",
          "Stucco"
        ]
      },
      {
        "name": "roof_construction",
        "type": "select",
        "label": "Roof Construction",
        "required": true,
        "options": ["Pitched", "Flat", "Hip", "Gable", "Combination"]
      }
    ]
  },
  "placeholder_map": {
    "construction.year_built": "{{construction_year_built}}",
    "construction.sq_ft": "{{construction_sq_ft}}",
    "construction.stories": "{{construction_stories}}",
    "construction.exterior_walls": "{{construction_exterior_walls}}",
    "construction.roof_construction": "{{construction_roof_construction}}"
  }
}
```

### Example 4: Conditional Fields

```json
{
  "section_code": "subcontracting_details",
  "section_type": "form_group",
  "name": "Subcontracting Details",
  "field_schema": {
    "version": "1.0",
    "type": "form_group",
    "fields": [
      {
        "name": "subcontractors_certificates",
        "type": "radio",
        "label": "Do you obtain certificates of insurance from subcontractors?",
        "required": true,
        "options": ["Yes", "No"]
      },
      {
        "name": "subcontractor_minimum_limit",
        "type": "currency",
        "label": "Minimum Liability Limit Required",
        "required": false,
        "prefix": "$",
        "conditional": {
          "field": "subcontractors_certificates",
          "operator": "equals",
          "value": "Yes"
        }
      },
      {
        "name": "subcontractor_work_type",
        "type": "textarea",
        "label": "What type of work do subcontractors perform?",
        "required": false,
        "rows": 3,
        "conditional": {
          "field": "subcontractors_certificates",
          "operator": "equals",
          "value": "Yes"
        }
      }
    ]
  }
}
```

---

## Testing and Validation Strategy

### 1. Field Schema Validation

- JSON schema validator for field_schema structure
- Ensure all required properties present
- Validate field types against allowed values
- Check conditional logic references valid fields

### 2. Placeholder Mapping Validation

- Verify all placeholders in template have corresponding form fields
- Ensure all form fields have placeholder mappings
- Check for orphaned placeholders (in template but not in forms)
- Validate array index patterns

### 3. Rendering Tests

- Unit tests for DynamicFormField component with all field types
- Integration tests for DynamicFormSection with multiple fields
- Test conditional logic show/hide behavior
- Test validation rules enforcement

### 4. Data Integrity Tests

- Compare form_data output from hardcoded vs dynamic forms
- Validate nested object structure preservation
- Ensure array ordering maintained
- Check data type conversions (string to number, etc.)

### 5. Document Generation Tests

- Generate documents with both systems
- Compare placeholder replacement accuracy
- Verify checkbox rendering (☒/☐)
- Validate table/repeater rendering

---

## Next Steps

### Immediate Actions (This Sprint)

1. **Create Database Seed Script for All Sections**
   - Generate SQL/Python script to insert all 35+ sections
   - Set proper `section_type`, `field_schema`, `placeholder_map`
   - Link sections to components via `component_sections`
   - Verify data integrity

2. **Design Dynamic Form Renderer Components**
   - Spec out component architecture
   - Define props and interfaces
   - Create wireframes for complex field types (repeaters, nested groups)
   - Plan state management approach

3. **Create Comparison Testing Framework**
   - Build side-by-side form renderer
   - Load same form_data into both hardcoded and dynamic versions
   - Display differences in output
   - Log discrepancies for analysis

### Short-Term Actions (Next 2-4 Weeks)

4. **Build DynamicFormField Component**
   - Implement all field type renderers
   - Add validation rule support
   - Implement conditional logic evaluator
   - Test with sample field schemas

5. **Build DynamicFormRepeater Component**
   - Handle array data structures
   - Add/remove row functionality
   - Index-based placeholder resolution
   - Test with revenue_breakdown, claims, parties

6. **Integrate with One Wizard Step**
   - Choose simplest step (Step 1 or Step 8)
   - Load configuration from database API
   - Render using dynamic components
   - Compare output with hardcoded version

### Medium-Term Actions (1-3 Months)

7. **Migrate All Wizard Steps**
   - Replace hardcoded components one by one
   - Test thoroughly after each replacement
   - Monitor for issues in production
   - Collect user feedback

8. **Enhance Document Generator**
   - Update to use dynamic placeholder mappings from database
   - Add support for dynamic array indexing
   - Improve error handling for missing placeholders
   - Add logging for template filling process

9. **Build Admin UI Enhancements**
   - Section library management with field schema builder
   - Component configuration with section linking
   - Placeholder mapping visual editor
   - Template placeholder extraction and validation

### Long-Term Actions (3-6 Months)

10. **Support Multiple Application Types**
    - Create Business & Professional Services application type
    - Identify shared sections vs specialized sections
    - Build application type selector in wizard
    - Test cross-application-type section reuse

11. **Advanced Features**
    - Field dependency graphs for complex conditional logic
    - Version control for section schemas
    - A/B testing for form designs
    - Analytics on field completion rates

---

## Summary

This analysis documents the existing commercial insurance application wizard structure with:

- **8 Application Components** representing wizard steps
- **35+ Reusable Sections** representing form field groupings
- **200+ Individual Fields** across all steps
- **Comprehensive field schemas** for each section
- **Placeholder mapping patterns** for document generation
- **Implementation recommendations** for migrating to modular system
- **Testing strategies** to ensure data integrity
- **Clear migration path** from hardcoded to dynamic forms

The goal is to preserve the existing functionality while building a flexible, database-driven system that can support multiple application types and easy customization without code changes.

---

**Document Version:** 1.0  
**Last Updated:** January 2025  
**Author:** System Analysis  
**Status:** Ready for Review
