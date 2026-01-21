# Commercial Application Wizard System

**Status**: Active Development | Step 6 (Additional Parties) Recently Completed  
**Last Updated**: January 21, 2026

---

## Overview

A comprehensive 8-step wizard for collecting commercial insurance application data with full Word document export capabilities. The wizard replaces manual form filling with a structured digital workflow, collecting data across business information, operations, insurance history, exposures, premises, additional parties, coverage schedules, and declarations.

### Key Capabilities
- **8-Step Guided Workflow**: Progressive disclosure of complex insurance data
- **Dynamic Form Validation**: Context-aware field requirements
- **Checkbox-Based Yes/No Questions**: Unicode checkbox formatting (☑/☐)
- **Table-Based Multi-Row Data**: Operations, claims, occupants with fixed row counts
- **Conditional Field Display**: Show/hide fields based on prior answers
- **Save as Draft**: Persistent storage with edit capability
- **Word Document Export**: 242+ field mappings to template placeholders
- **Address Prefill**: Copy business address to premises with checkbox

---

## System Architecture

### Components

```
┌──────────────────────────────────────────────────────────────────┐
│  Frontend (Vue 3 + Vuetify 3)                                    │
│  ├─ ApplicationWizard.vue              (Main orchestrator)       │
│  ├─ steps/Step1Business.vue            (Business info)           │
│  ├─ steps/Step2Operations.vue          (Operations & revenue)    │
│  ├─ steps/Step3InsuranceHistory.vue    (Insurance & claims)      │
│  ├─ steps/Step4OtherExposures.vue      (High hazard ops)         │
│  ├─ steps/Step5Premises.vue            (Location & premises)     │
│  ├─ steps/Step6AdditionalParties.vue   (Additional parties)      │
│  ├─ steps/Step7Coverage.vue            (Coverage schedule)        │
│  └─ steps/Step8Review.vue              (Review & submit)         │
└──────────────────────────────────────────────────────────────────┘
                            ↓ HTTP (JWT)
┌──────────────────────────────────────────────────────────────────┐
│  Backend (Flask)                                                 │
│  ├─ app/api/client.py                  (CRUD endpoints)          │
│  ├─ app/services/document_generator.py (Word export)             │
│  └─ models.py                          (CommercialApplication)   │
└──────────────────────────────────────────────────────────────────┘
                            ↓
┌──────────────────────────────────────────────────────────────────┐
│  Database (SQLite/SQLAlchemy)                                    │
│  └─ commercial_applications                                      │
│      ├─ id, client_id, status, application_type                  │
│      ├─ form_data (JSON) - All wizard data                       │
│      ├─ created_at, updated_at                                   │
│      └─ created_by, modified_by                                  │
└──────────────────────────────────────────────────────────────────┘
                            ↓
┌──────────────────────────────────────────────────────────────────┐
│  Word Template                                                   │
│  └─ APPLICATION - Contractors (With Business Location).docx      │
│      └─ 220+ placeholders ({{field_name}}, {{chk_field}})        │
└──────────────────────────────────────────────────────────────────┘
```

---

## Wizard Steps

### Step 1: Business Information

**File**: `Step1Business.vue`

**Sections**:
1. **Broker Information**
   - Name, branch, phone, email
   - How long known (month/year dropdowns)
   - New to office checkbox
   - Website existence (Yes/No checkboxes)

2. **Insured/Customer Information**
   - ARIB number, insured name, operating name
   - Mailing address (street, city, province, postal)
   - Phone, fax, email, website
   - Years in business

3. **Policy Information**
   - Effective date, expiry date

**Placeholders**: 22 fields

**Key Features**:
- Client prefill from selected customer
- Province dropdown (Canadian provinces/territories)
- Website Yes/No checkboxes: `{{chk_website_yes}}`, `{{chk_website_no}}`

---

### Step 2: Operations & Revenue

**File**: `Step2Operations.vue`

**Sections**:
1. **Revenue Breakdown**
   - v-data-table with 10 rows
   - Fields per row: operation, revenue
   - Add/remove rows dynamically
   - Auto-calculated total revenue
   - Placeholders: `{{operation_1}}` to `{{operation_10}}`, `{{revenue_1}}` to `{{revenue_10}}`

2. **Other Business Operations**
   - Yes/No radio: has_other_business_operations
   - Conditional textarea: other_business_details

3. **Subcontractor Information**
   - Yes/No: subcontractors_hired
   - Conditional fields:
     - percentage_subcontracted (with % suffix)
     - subcontractor_insurance_required (Yes/No)
     - subcontractor_minimum_limit ($ amount)
     - subcontractor_work_type (textarea)

4. **Experience**
   - Years in business under current name
   - Years experience in operations
   - Operated under different name (Yes/No)
   - Conditional: previous_business_names

5. **Employees**
   - Full time count
   - Part time count

**Placeholders**: 29 fields

**Key Features**:
- Dynamic table with Add/Delete row buttons
- Computed total revenue display
- Conditional field visibility based on Yes/No answers

---

### Step 3: Insurance History

**File**: `Step3InsuranceHistory.vue`

**Sections**:
1. **Current/Most Recent Policy**
   - Policy type, broker, insurer
   - Expiry date, expiring premium, target premium
   - Renewal offered (Yes/No/N/A)

2. **Insurance Status** (Checkboxes)
   - New venture (no insurance before)
   - Currently without insurance
   - Other explanation (with textarea)
   - Placeholders: `{{chk_new_venture}}`, `{{chk_without_insurance}}`, `{{chk_other_explanation}}`

3. **Cancellation History**
   - Ever been cancelled/refused/non-renewed (Yes/No checkboxes)
   - Conditional explanation textarea
   - Placeholders: `{{chk_cancelled_yes}}`, `{{chk_cancelled_no}}`

4. **Other Policies** (3 rows)
   - v-data-table: coverage_type, other_insurer, policy_number, other_expiry_date
   - Placeholders: `{{coverage_type_1}}` to `{{coverage_type_3}}`, etc.

5. **Claims History** (6 rows)
   - v-data-table: date, type, description, amount_paid, status
   - Status dropdown: Open/Closed/Pending
   - Placeholders: `{{claim_date_1}}` to `{{claim_date_6}}`, etc.

**Placeholders**: 50 fields (7 policy + 3 status checkboxes + 12 other policies + 30 claims)

**Key Features**:
- Fixed-row tables (no add/delete)
- Checkbox status indicators
- Conditional sections

---

### Step 4: Other Exposures

**File**: `Step4OtherExposures.vue` (renamed from Step8HighHazard)

**Sections**:
1. **High Hazard Operations** (25 checkboxes)
   - Grid layout (3 columns)
   - Operations:
     - airport, alarm_system, asbestos, blasting, bridge_dam, caisson
     - cranes, demolition, dock, excavation, explosives, fire_restoration
     - gas_oil, hot_tarring, land_clearing, mould, pesticides, pile_driving
     - raising_moving, shoring, snow_removal, sprinkler_system, tunneling
     - underpinning, welding
   - Placeholders: `{{chk_hazard_airport}}` to `{{chk_hazard_welding}}`

2. **Operations in USA**
   - Yes/No radio: has_usa_work
   - Conditional textarea: usa_work_description

3. **Operations in Foreign Countries**
   - Yes/No radio: has_foreign_work
   - Conditional textarea: foreign_work_descript

4. **Design Exposure**
   - Registered designer (Yes/No checkboxes)
   - Registered code agent (Yes/No checkboxes)
   - Placeholders: `{{chk_designer_yes}}`, `{{chk_designer_no}}`, `{{chk_code_agent_yes}}`, `{{chk_code_agent_no}}`

5. **XCU Exposure**
   - xcu_exposure text field
   - xcu_details textarea

6. **Performed by Others**
   - Yes/No checkboxes
   - Conditional details textarea
   - Placeholders: `{{chk_performed_others_yes}}`, `{{chk_performed_others_no}}`

**Placeholders**: 37 fields (25 hazard checkboxes + 12 other fields)

**Key Features**:
- Checkbox grid layout for visual clarity
- All operations tracked individually
- Multiple conditional sections

---

### Step 5: Location & Premises

**File**: `Step5Premises.vue`

**Status**: ✅ Recently completed with comprehensive updates

**Sections**:

#### 1. Physical Address
- Street address, city, province, postal code
- **NEW**: "Same as business address" checkbox for auto-prefill
- Placeholders: `{{premises_address}}`, `{{premises_city}}`, `{{premises_province}}`, `{{premises_postal}}`

#### 2. Broker Site Visit
- Broker visited (Yes/No radio)
- Conditional fields:
  - Inside/Outside checkboxes
  - Visit date
  - Assessment dropdown: Excellent, Very Good, Good, Average, Fair, Poor
- Placeholders: `{{chk_broker_visited_yes}}`, `{{chk_broker_visited_no}}`, `{{chk_broker_inside}}`, `{{chk_broker_outside}}`, `{{broker_visit_date}}`, `{{broker_assessment}}`

#### 3. Operational Status
- Is operational on effective date (Yes/No radio)
- Conditional: not_operational_reason (required if No)
- Placeholders: `{{chk_operational_yes}}`, `{{chk_operational_no}}`, `{{not_operational_reason}}`

#### 4. Renovations
- Will renovate (Yes/No radio): `{{chk_renovations_yes}}`, `{{chk_renovations_no}}`
- Conditional fields (12 total):
  - Start/completion dates
  - Description
  - Structural work (Yes/No): `{{chk_structural_work_yes}}`, `{{chk_structural_work_no}}`
  - Structural details (conditional)
  - Renovation value
  - Occupied during (Yes/No): `{{chk_occupied_during_yes}}`, `{{chk_occupied_during_no}}`
  - Occupied explanation (conditional)
  - Performed by (Insured/Contractors radio): `{{chk_renovations_insured}}`, `{{chk_renovations_contractors}}`
  - Insured experience or Contractors have CGL
  - Contractors CGL checkboxes: `{{chk_contractors_cgl_yes}}`, `{{chk_contractors_cgl_no}}`

#### 5. Construction Details
- **Building Info**: stories, year_built, total_sq_ft
- **Materials**:
  - Exterior walls (dropdown: 10 options)
  - Floors (dropdown: 8 options)
  - Basement (dropdown: 5 options)
  - Roof construction (dropdown: 6 options)
  - Roof covering (dropdown: 15 options)
- **Systems**:
  - Plumbing type (dropdown: 7 options including Copper, Lead, Plastic, Galvanized, Stainless Steel, Steel, Copper/plastic PVC mix)
  - Heating type (dropdown: 34 options including furnace types, wood burning options, geothermal, etc.)
  - Fuel (dropdown: 18 options including Natural Gas, Propane, Oil, Electric, Wood, Solar, Combination, etc.)
  - Electrical (dropdown: 100/200/400 Amp, Other)
  - Breakers or Fuses (dropdown)

- Placeholders: `{{stories}}`, `{{year_built}}`, `{{square_footage}}`, `{{construction_walls}}`, `{{construction_floors}}`, `{{construction_basement}}`, `{{construction_roof}}`, `{{roof_covering}}`, `{{plumbing_type}}`, `{{heating_type}}`, `{{heating_fuel}}`, `{{electrical_type}}`

#### 6. Building Updates
- Four systems: electrical, plumbing, heating, roof
- Each system has: year (number), extent (dropdown: N/A, Partial, Complete)
- Placeholders: `{{electrical_year}}`, `{{electrical_extent}}`, `{{plumbing_year}}`, `{{plumbing_extent}}`, `{{heating_year}}`, `{{heating_extent}}`, `{{roof_year}}`, `{{roof_extent}}`

#### 7. Fire Protection
- **Distance Fields**:
  - Hydrants: dropdown (Unprotected, Within 150m, Within 300m, Over 300m)
  - Fire Dept: dropdown (Within 5k, Within 8k, Within 13k, Over 13k)
  
- **Portable Fire Extinguishers** (Yes/No radio):
  - Checkboxes: `{{chk_portable_extinguishers_yes}}`, `{{chk_portable_extinguishers_no}}`
  - Conditional: Extinguishing agent dropdown (Wet Chemical, Carbon Dioxide, Foam, Halon, Dry Chemical)

- **Sprinkler System** (Yes/No radio):
  - Checkboxes: `{{chk_sprinkler_yes}}`, `{{chk_sprinkler_no}}`
  - Conditional fields:
    - Sprinkler percentage
    - Sprinkler design occupancy (textarea: "Was it designed for current occupancy or previous?")

- **Standpipe and Hose** (Yes/No radio):
  - Checkboxes: `{{chk_standpipe_yes}}`, `{{chk_standpipe_no}}`

- **Fire Alarm Type**: dropdown (Local, Central Station, Direct to Fire Dept, None)

- Placeholders: `{{distance_to_hydrant}}`, `{{distance_to_fire_hall}}`, `{{extinguishing_agent}}`, `{{sprinkler_percentage}}`, `{{sprinkler_design_occupancy}}`, `{{fire_alarm_type}}`

#### 8. Crime Protection
- Burglar alarm type (dropdown: Local, Central Station, Direct to Fire Dept, None)
- Safe type, safe class
- Other crime protection measures (textarea)
- Placeholders: `{{burglar_alarm_type}}`, `{{safe_type}}`, `{{safe_class}}`, `{{other_protection}}`

#### 9. Occupancy of Building
- Square footage by insured
- Occupied as (Owner/Tenant dropdown)
- Square footage by others

- **Other Occupants** (5 rows):
  - v-data-table with single text field per row
  - Simple input: business/tenant name and type
  - Placeholders: `{{occupant_1}}` to `{{occupant_5}}`

- **If Owner** (conditional section):
  - Portion vacant (Yes/No radio): `{{chk_portion_vacant_yes}}`, `{{chk_portion_vacant_no}}`
  - If vacant=Yes (conditional):
    - Vacant square footage
    - Vacancy reason (textarea)
    - Vacancy duration (textarea)

- Placeholders: `{{sq_ft_by_insured}}`, `{{occupied_as}}`, `{{sq_ft_by_others}}`, `{{vacant_sq_ft}}`, `{{vacancy_reason}}`, `{{vacancy_duration}}`

#### 10. Exposures (Surrounding Buildings)
- Four directions: Left, Right, Behind, Front
- Each direction: distance (feet), occupancy (text)
- Special checkboxes:
  - Clear all directions
  - Exposures unknown
- Placeholders: `{{left_distance}}`, `{{left_occupancy}}`, `{{right_distance}}`, `{{right_occupancy}}`, `{{behind_distance}}`, `{{behind_occupancy}}`, `{{front_distance}}`, `{{front_occupancy}}`, `{{chk_clear_all_directions}}`, `{{chk_exposures_unknown}}`

**Total Placeholders for Step 5**: 80+ fields

**Key Features**:
- Address prefill functionality
- Comprehensive dropdown options for construction materials
- Conditional field display based on Yes/No answers
- Owner-specific fields for vacancy tracking
- Table-based occupant entry
- Multiple checkbox pairs throughout

**Critical Data Mapping Notes**:
- Frontend stores data in `formData.location.*`
- Backend was initially looking at `form_data['premises']['location']` - **FIXED** to `form_data['location']`
- Field name mismatches fixed:
  - `address` → `physical_address`
  - `electrical_type` → `electrical`
  - `heating_fuel` → `fuel`
  - `square_footage` → `total_sq_ft`
  - `year_built` moved from `location` to `construction`

---

### Step 6: Additional Parties

**File**: `Step6AdditionalParties.vue`

**Status**: ✅ Completed - Updated to match Step 3 structure with inline editing

**Sections**:

#### 1. Lease Agreements
- Is the Insured a tenant? (Yes/No radio)
- Conditional: Has lease agreement been reviewed? (Yes/No radio)
- Placeholders: `{{chk_is_tenant_yes}}`, `{{chk_is_tenant_no}}`, `{{chk_lease_reviewed_yes}}`, `{{chk_lease_reviewed_no}}`

#### 2. Mortgagees (3 rows)
- Fixed 3-row table with inline editing
- Fields per row:
  - Name & Mailing Address (textarea, 2 rows)
  - Specify Interest In This Policy (text field)
- Placeholders: `{{mortgagee_name_address_1}}` to `{{mortgagee_name_address_3}}`, `{{mortgagee_interest_1}}` to `{{mortgagee_interest_3}}`

#### 3. Loss Payees (3 rows)
- Fixed 3-row table with inline editing
- Fields per row:
  - Name & Mailing Address (textarea, 2 rows)
  - Specify Interest in This Policy (text field)
- Placeholders: `{{loss_payee_name_address_1}}` to `{{loss_payee_name_address_3}}`, `{{loss_payee_interest_1}}` to `{{loss_payee_interest_3}}`

#### 4. Additional Insureds (Liability) (3 rows)
- Fixed 3-row table with inline editing
- Fields per row:
  - Additional Insured (Including Address) (textarea, 2 rows)
  - With Respect to: (text field)
- Placeholders: `{{additional_insured_name_address_1}}` to `{{additional_insured_name_address_3}}`, `{{additional_insured_with_respect_to_1}}` to `{{additional_insured_with_respect_to_3}}`

**Total Placeholders for Step 6**: 22 fields (4 checkboxes + 18 table fields)

**Key Features**:
- Matches Step 3 Insurance History UI structure
- Fixed 3-row tables (no add/delete functionality)
- Inline editing with v-text-field and v-textarea in plain variant
- Conditional display: Lease reviewed question only shows if tenant = Yes
- Clean, compact table layout

**Data Structure**:
```javascript
additional_parties: {
  is_tenant: 'Yes' | 'No',
  lease_reviewed: 'Yes' | 'No',
  mortgagees: [ // 3 rows
    { name_address: '', interest: '' }
  ],
  loss_payees: [ // 3 rows
    { name_address: '', interest: '' }
  ],
  additional_insureds: [ // 3 rows
    { name_address: '', with_respect_to: '' }
  ]
}
```

---

### Step 7: Coverage Schedule

**File**: `Step7Coverage.vue`

**Sections**:
1. **Property Coverage**
   - Building: deductible, coinsurance, limit
   - Contents: deductible, coinsurance, limit
   - EDP: deductible, limit
   - Sign floater limit

2. **Multi-Peril Coverage**
   - CEF: deductible, limit
   - Installation project: deductible, limit, transit limit, other limit

3. **Equipment Breakdown**
   - Deductible, limit

4. **Crime Coverage**
   - Sections 1-5: deductible, limit each
   - Social engineering: deductible, limit

5. **Liability Coverage**
   - CGL: deductible, limit
   - NOA limit, SEF94 limit
   - CPL: deductible, limit
   - Umbrella: SIR, limit

**Placeholders**: 38 fields

---

### Step 8: Review & Declarations

**File**: `Step8Review.vue`

**Sections**:
1. **Review Summary**
   - Read-only display of all collected data
   - Step-by-step accordion layout

2. **Declaration/Signature**
   - Applicant name, title
   - Signature date
   - Digital acknowledgment

**Placeholders**: 3 fields

---

## Data Structure

### Frontend (ApplicationWizard.vue)

```javascript
formData = {
  status: 'draft' | 'submitted',
  
  // Step 1
  broker_info: {
    broker_name, broker_branch, broker_phone, broker_email,
    known_since_month, known_since_year, new_to_office,
    has_website
  },
  insured_info: {
    arib_number, insured_name, operating_name,
    mailing_address, city, province, postal_code,
    phone, fax, email, website, years_in_business
  },
  policy_info: {
    effective_date, expiry_date
  },
  
  // Step 2
  operations: {
    revenue_breakdown: [ // 10 rows
      { operation, revenue }
    ],
    has_other_business_operations, other_business_details,
    subcontractors_hired, percentage_subcontracted,
    subcontractor_insurance_required, subcontractor_minimum_limit,
    subcontractor_work_type,
    years_in_business_under_current_name,
    years_experience_in_operations,
    operated_under_different_name, previous_business_names
  },
  employees: {
    full_time, part_time
  },
  
  // Step 3
  insurance_history: {
    policy: {
      policy_type, broker, insurer, expiry_date,
      expiring_premium, target_premium, renewal_offered
    },
    new_venture, without_insurance, other_explanation,
    insurance_cancelled, insurance_cancelled_explanation,
    other_policies: [ // 3 rows
      { coverage_type, other_insurer, policy_number, other_expiry_date }
    ],
    claims: [ // 6 rows
      { date, type, description, amount_paid, status }
    ]
  },
  
  // Step 4
  high_hazard_operations: {
    airport, alarm_system, asbestos, blasting, bridge_dam, caisson,
    cranes, demolition, dock, excavation, explosives, fire_restoration,
    gas_oil, hot_tarring, land_clearing, mould, pesticides, pile_driving,
    raising_moving, shoring, snow_removal, sprinkler_system, tunneling,
    underpinning, welding
  },
  has_usa_work, usa_work_description,
  has_foreign_work, foreign_work_descript,
  design_exposure: {
    is_registered_designer, is_registered_code_agent
  },
  xcu_exposure, xcu_details,
  performed_by_others, performed_by_others_details,
  
  // Step 5
  location: {
    physical_address, city, province, postal_code,
    
    broker_visited, broker_inside, broker_outside,
    broker_visit_date, broker_assessment,
    
    is_operational, not_operational_reason,
    
    renovations: {
      will_renovate, start_date, completion_date, description,
      structural_work, structural_details, renovation_value,
      occupied_during, occupied_explain, performed_by,
      insured_experience, contractors_have_cgl
    },
    
    construction: {
      stories, year_built, total_sq_ft,
      exterior_walls, floors, basement, roof_construction, roof_covering,
      plumbing_type, heating_type, fuel, electrical, breakers_or_fuses
    },
    
    updates: {
      electrical_year, electrical_extent,
      plumbing_year, plumbing_extent,
      heating_year, heating_extent,
      roof_year, roof_extent
    },
    
    fire_protection: {
      hydrants_distance, fire_dept_distance,
      portable_extinguishers, extinguishing_agent,
      has_sprinkler, sprinkler_percentage, sprinkler_design_occupancy,
      standpipe_and_hose, fire_alarm_type
    },
    
    crime_protection: {
      burglar_alarm_type, safe_type, safe_class, other_protection
    },
    
    occupancy: {
      sq_ft_by_insured, occupied_as, sq_ft_by_others,
      other_occupants: [ // 5 rows
        { occupant }
      ],
      portion_vacant, vacant_sq_ft, vacancy_reason, vacancy_duration
    },
    
    exposures: {
      left_distance, left_occupancy,
      right_distance, right_occupancy,
      behind_distance, behind_occupancy,
      front_distance, front_occupancy,
      clear_all_directions, exposures_unknown
    }
  },
  
  // Step 6
  additional_parties: {
    is_tenant, lease_reviewed,
    mortgagees: [ // 3 rows
      { name_address, interest }
    ],
    loss_payees: [ // 3 rows
      { name_address, interest }
    ],
    additional_insureds: [ // 3 rows
      { name_address, with_respect_to }
    ]
  },
  
  // Steps 7-8
  // ... (to be documented)
}
```

### Database (CommercialApplication model)

```python
class CommercialApplication(Base):
    id = Column(Integer, primary_key=True)
    client_id = Column(Integer, ForeignKey('customers.id'))
    status = Column(String(20))  # 'draft' or 'submitted'
    application_type = Column(String(50))
    form_data = Column(JSON)  # All wizard data
    created_at = Column(DateTime)
    updated_at = Column(DateTime)
    created_by = Column(Integer, ForeignKey('users.id'))
    modified_by = Column(Integer, ForeignKey('users.id'))
```

---

## API Endpoints

### Base URL
All endpoints are under `/api/` prefix with JWT authentication required.

### Commercial Application Endpoints

#### 1. GET /commercial-applications
**Purpose**: List all commercial applications with optional filters

**Query Parameters**:
- `client_code` (string): Filter by client customer code
- `status` (string): Filter by status (draft, completed, submitted, bound)
- `application_type` (string): Filter by type
- `limit` (integer): Number of results (default: 50)
- `offset` (integer): Pagination offset (default: 0)

**Response**:
```json
{
  "data": [
    {
      "id": 1,
      "client_customer_code": "C00001",
      "application_type": "contractor_with_location",
      "status": "draft",
      "created_at": "2026-01-21T10:00:00",
      "updated_at": "2026-01-21T10:30:00",
      "submitted_at": null
    }
  ],
  "total": 1,
  "limit": 50,
  "offset": 0
}
```

**Note**: form_data is NOT included in list responses for performance

---

#### 2. GET /commercial-applications/:id
**Purpose**: Get single application with full form data

**Response**:
```json
{
  "id": 1,
  "client_customer_code": "C00001",
  "application_type": "contractor_with_location",
  "status": "draft",
  "form_data": {
    "broker_info": { ... },
    "insured_info": { ... },
    "location": { ... }
  },
  "generated_document_id": null,
  "created_by": "user@example.com",
  "created_at": "2026-01-21T10:00:00",
  "updated_at": "2026-01-21T10:30:00",
  "submitted_at": null
}
```

---

#### 3. POST /commercial-applications
**Purpose**: Create new application

**Required Fields**:
- `client_customer_code` (string): Client identifier
- `application_type` (string): 'contractor_with_location' or 'contractor_no_location'

**Optional Fields**:
- `form_data` (object): Initial form data (default: {})
- `created_by` (string): User who created it
- `status` (string): Initial status (default: 'draft')

**Request Example**:
```json
{
  "client_customer_code": "C00001",
  "application_type": "contractor_with_location",
  "form_data": {
    "broker_info": {
      "broker_name": "John Smith"
    }
  }
}
```

**Response**: 201 Created with full application object including form_data

**Validation**:
- Client must exist in database
- application_type must be valid enum value

---

#### 4. PUT /commercial-applications/:id
**Purpose**: Update existing application

**Updateable Fields**:
- `form_data` (object): Merged with existing data (deep merge for nested objects)
- `status` (string): 'draft', 'completed', 'submitted', 'bound'
- `application_type` (string): Change application type

**Request Example**:
```json
{
  "form_data": {
    "location": {
      "physical_address": "123 Main St"
    }
  },
  "status": "draft"
}
```

**Merge Behavior**:
```python
# If existing form_data has:
{"broker_info": {"broker_name": "John"}, "status": "draft"}

# And you send:
{"location": {"physical_address": "123 Main St"}}

# Result will be:
{
  "broker_info": {"broker_name": "John"},
  "status": "draft",
  "location": {"physical_address": "123 Main St"}
}
```

**Important**: Uses `flag_modified()` to ensure SQLAlchemy detects JSON column changes

**Special Behavior**:
- When status changes to 'submitted', `submitted_at` timestamp is automatically set
- `updated_at` is automatically updated on every save

**Response**: 200 OK with full updated application object

---

#### 5. DELETE /commercial-applications/:id
**Purpose**: Delete application

**Restrictions**:
- Can only delete applications with status='draft'
- Submitted/completed applications cannot be deleted

**Response**: 204 No Content on success

**Error Response**:
```json
{
  "error": "Can only delete draft applications"
}
```

---

#### 6. POST /commercial-applications/:id/duplicate
**Purpose**: Create a copy of existing application

**Request Body** (optional):
```json
{
  "created_by": "user@example.com"
}
```

**Behavior**:
- Copies all form_data
- Sets status to 'draft'
- Creates new ID
- Resets created_at, updated_at, submitted_at

**Response**: 201 Created with new application object

**Use Case**: Start new application using previous one as template

---

#### 7. POST /commercial-applications/:id/generate
**Purpose**: Generate Word document from application data

**Process**:
1. Loads application from database
2. Calls `CommercialApplicationGenerator.generate()`
3. Creates filled Word document
4. Saves document to file system
5. Updates application with `generated_document_id`

**Response Success**:
```json
{
  "success": true,
  "document_path": "/path/to/generated/document.docx",
  "message": "Document generated successfully"
}
```

**Response Error**:
```json
{
  "success": false,
  "error": "Error message"
}
```
**Status**: 500 Internal Server Error

**Side Effects**:
- Updates `application.generated_document_id`
- Updates `application.updated_at`
- Commits to database

---

#### 8. GET /clients/:customer_code/commercial-applications
**Purpose**: Get all applications for specific client

**Response**:
```json
{
  "data": [
    {
      "id": 1,
      "client_customer_code": "C00001",
      "application_type": "contractor_with_location",
      "status": "draft",
      "created_at": "2026-01-21T10:00:00"
    }
  ],
  "total": 1
}
```

**Sort Order**: Most recent first (updated_at DESC)

---

## Frontend API Integration

### Service Setup

**File**: Frontend uses axios instance with JWT auth

```javascript
import api from '@/services/api'

// All requests include:
// - Authorization: Bearer <token>
// - Content-Type: application/json
```

### Save Flow (ApplicationWizard.vue)

```javascript
const saveApplication = async (silent = false) => {
  saving.value = true
  
  try {
    const payload = {
      client_customer_code: route.params.clientCode,
      application_type: applicationType.value,
      status: formData.value.status,
      form_data: formData.value
    }
    
    let response
    if (applicationId.value) {
      // Update existing - PUT /commercial-applications/:id
      response = await api.put(
        `/commercial-applications/${applicationId.value}`, 
        payload
      )
    } else {
      // Create new - POST /commercial-applications
      response = await api.post('/commercial-applications', payload)
      applicationId.value = response.data.id
      
      // Update URL to include new ID
      router.replace({
        params: { ...route.params, id: response.data.id }
      })
    }
    
    if (!silent) {
      showSnackbar('Application saved successfully', 'success')
    }
  } catch (error) {
    showSnackbar('Failed to save application', 'error')
    console.error('Error saving application:', error)
  } finally {
    saving.value = false
  }
}
```

### Save as Draft

```javascript
const saveAsDraft = () => {
  formData.value.status = 'draft'
  saveApplication(false)  // Show success message
}
```

**Trigger**: User clicks "Save Draft" button  
**Action**: Sets status to 'draft' and calls save  
**UI Feedback**: Success snackbar

### Submit Application

```javascript
const submitApplication = async () => {
  submitting.value = true
  
  try {
    formData.value.status = 'submitted'
    await saveApplication(false)
    
    showSnackbar('Application submitted successfully!', 'success')
    
    // Navigate back to client detail after 1.5 seconds
    setTimeout(() => {
      router.push(`/clients/${route.params.clientCode}`)
    }, 1500)
  } catch (error) {
    showSnackbar('Failed to submit application', 'error')
  } finally {
    submitting.value = false
  }
}
```

**Trigger**: User clicks "Submit" button on Step 8  
**Action**: Sets status to 'submitted', saves, redirects  
**Backend Effect**: Sets `submitted_at` timestamp

### Generate Document

```javascript
const generateDocument = async () => {
  generating.value = true
  
  try {
    // First save current state
    await saveApplication(true)  // Silent save
    
    // Then generate document
    const response = await api.post(
      `/commercial-applications/${applicationId.value}/generate`
    )
    
    if (response.data.success) {
      showSnackbar('Document generated successfully!', 'success')
      console.log('Generated document path:', response.data.document_path)
      
      // TODO: Add download endpoint
      showSnackbar(`Document saved to: ${response.data.document_path}`, 'info')
    } else {
      showSnackbar('Document generation failed', 'error')
    }
  } catch (error) {
    showSnackbar('Error generating document', 'error')
    console.error('Document generation error:', error)
  } finally {
    generating.value = false
  }
}
```

**Trigger**: User clicks "Generate Document" button  
**Process**: Auto-save → Generate → Show result  
**Note**: Currently logs path, download feature pending

### Load Existing Application

```javascript
onMounted(async () => {
  const appId = route.params.id
  
  if (appId) {
    loading.value = true
    try {
      // GET /commercial-applications/:id
      const response = await api.get(`/commercial-applications/${appId}`)
      
      applicationId.value = response.data.id
      applicationType.value = response.data.application_type
      
      // Populate formData with saved data
      formData.value = {
        ...formData.value,
        ...response.data.form_data,
        status: response.data.status
      }
    } catch (error) {
      showSnackbar('Failed to load application', 'error')
    } finally {
      loading.value = false
    }
  }
})
```

**Trigger**: User navigates to `/clients/:code/commercial-applications/:id`  
**Action**: Loads and populates wizard with saved data  
**Use Case**: Edit existing draft or view submitted application

---

## Database Schema

### Table: commercial_applications

```sql
CREATE TABLE commercial_applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_customer_code VARCHAR(6) NOT NULL,
    application_type VARCHAR(50) NOT NULL,
    status VARCHAR(20) DEFAULT 'draft',
    form_data JSON NOT NULL,
    generated_document_id INTEGER,
    created_by VARCHAR(100),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    submitted_at DATETIME,
    
    FOREIGN KEY (client_customer_code) REFERENCES client(customer_code),
    FOREIGN KEY (generated_document_id) REFERENCES documents(id)
);

CREATE INDEX idx_commercial_apps_client ON commercial_applications(client_customer_code);
CREATE INDEX idx_commercial_apps_type ON commercial_applications(application_type);
CREATE INDEX idx_commercial_apps_status ON commercial_applications(status);
CREATE INDEX idx_commercial_apps_created ON commercial_applications(created_at);
```

### Model: CommercialApplication

**File**: `models.py`

```python
class CommercialApplication(db.Model):
    __tablename__ = "commercial_applications"
    
    # Primary key
    id = db.Column(db.Integer, primary_key=True)
    
    # Foreign keys
    client_customer_code = db.Column(
        db.String(6), 
        db.ForeignKey("client.customer_code"), 
        nullable=False,
        index=True
    )
    generated_document_id = db.Column(
        db.Integer, 
        db.ForeignKey("documents.id"), 
        nullable=True
    )
    
    # Application data
    application_type = db.Column(db.String(50), nullable=False, index=True)
    # Valid types: 'contractor_no_location', 'contractor_with_location', 'business_services'
    
    status = db.Column(db.String(20), default='draft', index=True)
    # Valid statuses: 'draft', 'completed', 'submitted', 'bound'
    
    form_data = db.Column(db.JSON, nullable=False, default=dict)
    # Stores all 220+ wizard fields as nested JSON
    # Size: Typically 5-10KB per application
    
    # Audit fields
    created_by = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    submitted_at = db.Column(db.DateTime, nullable=True)
    # submitted_at is set when status changes to 'submitted'
    
    # Relationships
    client = db.relationship("Client", backref="commercial_applications")
    document = db.relationship("Document", foreign_keys=[generated_document_id])
    
    def to_dict(self, include_form_data=True):
        """Serialize for API responses."""
        data = {
            'id': self.id,
            'client_customer_code': self.client_customer_code,
            'application_type': self.application_type,
            'status': self.status,
            'generated_document_id': self.generated_document_id,
            'created_by': self.created_by,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'submitted_at': self.submitted_at.isoformat() if self.submitted_at else None,
        }
        
        if include_form_data:
            data['form_data'] = self.form_data or {}
        
        return data
```

### Data Flow

```
┌────────────────────────────────────────────────────────────┐
│ 1. User fills wizard (Vue)                                 │
│    formData.location.physical_address = "123 Main St"      │
└────────────────────────────────────────────────────────────┘
                            ↓
┌────────────────────────────────────────────────────────────┐
│ 2. User clicks "Save Draft"                                │
│    → saveAsDraft() → saveApplication()                     │
│    → PUT /commercial-applications/:id                      │
└────────────────────────────────────────────────────────────┘
                            ↓
┌────────────────────────────────────────────────────────────┐
│ 3. Backend API (Flask)                                     │
│    → update_commercial_application()                       │
│    → Deep merge form_data                                  │
│    → flag_modified(application, 'form_data')               │
│    → db.session.commit()                                   │
└────────────────────────────────────────────────────────────┘
                            ↓
┌────────────────────────────────────────────────────────────┐
│ 4. Database (SQLite)                                       │
│    → UPDATE commercial_applications                        │
│       SET form_data = {...nested JSON...},                 │
│           updated_at = CURRENT_TIMESTAMP                   │
│       WHERE id = :id                                       │
└────────────────────────────────────────────────────────────┘
                            ↓
┌────────────────────────────────────────────────────────────┐
│ 5. User clicks "Generate Document"                         │
│    → POST /commercial-applications/:id/generate            │
└────────────────────────────────────────────────────────────┘
                            ↓
┌────────────────────────────────────────────────────────────┐
│ 6. Document Generator Service                              │
│    → Load application.form_data                            │
│    → Build 220+ placeholder replacements                   │
│    → Load Word template                                    │
│    → Replace all placeholders (body + text boxes)          │
│    → Save to file system                                   │
└────────────────────────────────────────────────────────────┘
```

---

## Backend Validation

### API Level Validation

**Required Field Checks**:
```python
# POST /commercial-applications
if 'client_customer_code' not in data:
    return jsonify({'error': 'client_customer_code is required'}), 400

if 'application_type' not in data:
    return jsonify({'error': 'application_type is required'}), 400
```

**Enum Validation**:
```python
# Valid application types
valid_types = ['contractor_with_location', 'contractor_no_location']
if data['application_type'] not in valid_types:
    return jsonify({'error': f'Invalid application_type'}), 400

# Valid statuses
valid_statuses = ['draft', 'completed', 'submitted', 'bound']
if data['status'] not in valid_statuses:
    return jsonify({'error': f'Invalid status'}), 400
```

**Foreign Key Validation**:
```python
# Verify client exists
client = models.Client.query.get(data['client_customer_code'])
if not client:
    return jsonify({'error': f'Client not found'}), 404
```

**Business Rule Validation**:
```python
# Can only delete draft applications
if application.status != 'draft':
    return jsonify({'error': 'Can only delete draft applications'}), 400
```

### Frontend Validation

**Required Field Rules**:
```vue
<v-text-field
  v-model="formData.location.physical_address"
  label="Street Address *"
  :rules="[rules.required]"
/>

<script>
const rules = {
  required: (v) => !!v || 'This field is required'
}
</script>
```

**Step Navigation Blocking**:
```javascript
const canProceed = async () => {
  const { valid } = await form.value.validate()
  return valid
}

const next = async () => {
  if (await canProceed()) {
    currentStep.value++
  }
}
```

**Note**: Frontend validation is for UX only. Backend always validates on save.

---

## Error Handling

### API Error Responses

**Standard Error Format**:
```json
{
  "error": "Error message here"
}
```

**HTTP Status Codes**:
- 200: Success
- 201: Created
- 204: Deleted (no content)
- 400: Bad request (validation error)
- 404: Not found
- 500: Server error

### Frontend Error Handling

```javascript
try {
  const response = await api.post('/commercial-applications', payload)
  showSnackbar('Application saved successfully', 'success')
} catch (error) {
  // Error interceptor adds details to error object
  showSnackbar('Failed to save application', 'error')
  console.error('Error saving application:', error)
  
  // Error details available in:
  // error.response.data.error
  // error.response.status
}
```

### Common Error Scenarios

**1. Client Not Found**
- Cause: Invalid customer_code
- Status: 404
- Message: "Client {code} not found"

**2. Invalid Application Type**
- Cause: Wrong type value
- Status: 400
- Message: "Invalid application_type. Must be one of: contractor_with_location, contractor_no_location"

**3. Delete Non-Draft**
- Cause: Trying to delete submitted application
- Status: 400
- Message: "Can only delete draft applications"

**4. Document Generation Failure**
- Cause: Template missing, invalid data, file system error
- Status: 500
- Message: Error details from exception

---

## Document Generation

### Template File

**Location**: `docs/templates/APPLICATION - Contractors (With Business Location) TEMPLATE.docx`

**Format**: Microsoft Word .docx with Jinja2 placeholders

**Placeholder Types**:
1. **Simple text**: `{{field_name}}`
2. **Checkboxes**: `{{chk_field_yes}}`, `{{chk_field_no}}`
3. **Table rows**: `{{field_1}}` to `{{field_10}}`

**Checkbox Format**:
- Checked: ☑ (Unicode U+2611)
- Unchecked: ☐ (Unicode U+2610)

### Generator Service

**File**: `app/services/document_generator.py`

**Key Function**: `generate_commercial_application(application_id)`

**Process**:
1. Load application from database
2. Extract form_data JSON
3. Build replacements dictionary (220+ mappings)
4. Handle special cases:
   - Checkbox logic: Yes/No values → Unicode characters
   - Table rows: Loop through arrays, pad with empty strings
   - Nested objects: Flatten JSON paths
5. Load Word template using `python-docx`
6. Process text boxes with XPath for namespace handling
7. Replace all placeholders in document body and text boxes
8. Return generated document as BytesIO

**Critical Code Patterns**:

```python
# Checkbox formatting
def _format_checkbox(self, value):
    return '☑' if value else '☐'

# Yes/No checkbox pairs
broker_visited = location.get('broker_visited', 'No')
replacements['{{chk_broker_visited_yes}}'] = self._format_checkbox(broker_visited == 'Yes')
replacements['{{chk_broker_visited_no}}'] = self._format_checkbox(broker_visited == 'No')

# Table row mapping (10 operations)
revenue_breakdown = operations.get('revenue_breakdown', [])
for i in range(10):
    if i < len(revenue_breakdown):
        item = revenue_breakdown[i]
        replacements[f'{{{{operation_{i+1}}}}}'] = str(item.get('operation', ''))
        replacements[f'{{{{revenue_{i+1}}}}}'] = str(item.get('revenue', ''))
    else:
        replacements[f'{{{{operation_{i+1}}}}}'] = ''
        replacements[f'{{{{revenue_{i+1}}}}}'] = ''

# Text box processing (for fields inside text boxes)
for shape in doc.element.xpath('.//w:txbxContent', 
                               namespaces={'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}):
    for paragraph in shape.xpath('.//w:p', 
                                  namespaces={'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}):
        # Replace placeholders in text box content
```

**Data Path Corrections** (Recent fixes):
```python
# WRONG (original):
location = form_data.get('premises', {}).get('location', {})
replacements['{{premises_address}}'] = location.get('address', '')
replacements['{{electrical_type}}'] = construction.get('electrical_type', '')

# CORRECT (fixed):
location = form_data.get('location', {})
replacements['{{premises_address}}'] = location.get('physical_address', '')
replacements['{{electrical_type}}'] = construction.get('electrical', '')
```

---

## Known Issues & Gotchas

### 1. Checkbox Logic Must Match Frontend Values

**Problem**: Checkboxes render incorrectly if frontend sends different values than expected.

**Solution**: Backend checks for exact string matches:
```python
# Frontend must send 'Yes' or 'No' (case-sensitive)
portable_ext = fire_protection.get('portable_extinguishers', 'No')
replacements['{{chk_portable_extinguishers_yes}}'] = self._format_checkbox(portable_ext == 'Yes')
```

**Frontend confirmation**:
```vue
<v-radio label="Yes" value="Yes" />  <!-- Must be 'Yes' not 'yes' or true -->
<v-radio label="No" value="No" />
```

### 2. Data Structure Must Match Exact Paths

**Problem**: Frontend stores data in `formData.location` but backend initially looked for `formData.premises.location`.

**Solution**: Traced data flow from wizard → API → generator. Updated backend to match frontend structure.

**Verification**:
```javascript
// Frontend (ApplicationWizard.vue)
formData.value = {
  location: { ... }  // Direct property
}

// Backend (document_generator.py)
location = form_data.get('location', {})  // Match frontend structure
```

### 3. Field Name Mismatches Between Frontend and Backend

**Problem**: Frontend uses different field names than backend expects.

**Common mismatches**:
- Frontend: `physical_address` → Backend was: `address` ✓ FIXED
- Frontend: `electrical` → Backend was: `electrical_type` ✓ FIXED
- Frontend: `fuel` → Backend was: `heating_fuel` ✓ FIXED
- Frontend: `total_sq_ft` → Backend was: `square_footage` ✓ FIXED

**Solution**: Update backend `document_generator.py` to use exact frontend field names.

### 4. Text Box Fields Require Special XPath Processing

**Problem**: Placeholders inside Word text boxes don't get replaced with standard methods.

**Solution**: Use XPath with namespace to find and process text box content:
```python
namespace = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
for shape in doc.element.xpath('.//w:txbxContent', namespaces=namespace):
    for paragraph in shape.xpath('.//w:p', namespaces=namespace):
        for text_element in paragraph.xpath('.//w:t', namespaces=namespace):
            # Process text_element.text
```

### 5. Table Row Counts Are Fixed

**Problem**: Frontend tables have fixed row counts (operations=10, claims=6, occupants=5).

**Consideration**: Empty rows must be filled with empty strings, not None, to avoid Word errors.

**Implementation**:
```python
for i in range(5):  # 5 occupants
    if i < len(other_occupants):
        replacements[f'{{{{occupant_{i+1}}}}}'] = str(other_occupants[i].get('occupant', ''))
    else:
        replacements[f'{{{{occupant_{i+1}}}}}'] = ''  # Empty string, not None
```

### 6. Address Prefill Requires Parent Data Access

**Problem**: Step5Premises needs access to Step1Business data for address prefill.

**Solution**: Pass entire formData as modelValue to each step component:
```vue
<!-- ApplicationWizard.vue -->
<Step5Premises v-model="formData" />

<!-- Step5Premises.vue -->
const prefillBusinessAddress = (checked) => {
  if (checked && props.modelValue.insured_info) {
    localFormData.value.location.physical_address = 
      props.modelValue.insured_info.mailing_address || ''
  }
}
```

---

## Recent Changes Log

### January 21, 2026 - Step 6 Additional Parties Implementation

**UI Structure Update**:
- Redesigned to match Step 3 Insurance History structure
- Replaced dialog-based editing with inline table editing
- Changed from dynamic add/delete to fixed 3-row tables

**Lease Agreements Section**:
- Added "Is the Insured a tenant?" Yes/No radio group
- Added conditional "Has lease agreement been reviewed?" question
- Implemented checkbox placeholders: `{{chk_is_tenant_yes}}`, `{{chk_is_tenant_no}}`, `{{chk_lease_reviewed_yes}}`, `{{chk_lease_reviewed_no}}`

**Fixed 3-Row Tables** (replacing dynamic lists):
- **Mortgagees**: name_address (textarea) + interest (text field)
- **Loss Payees**: name_address (textarea) + interest (text field)
- **Additional Insureds**: name_address (textarea) + with_respect_to (text field)

**Backend Mappings Added**:
- Added Step 6 section to document_generator.py
- Implemented 3-row loops for each table type
- Added checkbox formatting for lease agreement questions
- Total 22 placeholders mapped (4 checkboxes + 18 table fields)

**Data Structure**:
- Changed from flat arrays to nested `additional_parties` object
- Field naming: Combined name+address into single `name_address` field to match Word template layout
- Frontend stores data at `formData.additional_parties.*`

**Documentation Updates**:
- Updated Commercial Application Placeholders.md with Step 6 fields
- Added comprehensive Step 6 section to wizard documentation
- Updated status from "To be documented" to "Completed"

### January 21, 2026 - Step 5 Comprehensive Updates

**Address Prefill Feature**:
- Added "Same as business address" checkbox
- Implemented prefillBusinessAddress() function
- Copies mailing_address, city, province, postal_code from Step 1

**Data Structure Fixes**:
- Fixed location path: `form_data['premises']['location']` → `form_data['location']`
- Fixed field names: `address` → `physical_address`, `electrical_type` → `electrical`, etc.
- Moved `year_built` and `square_footage` from `location` to `construction`

**Fire Protection Updates**:
- Changed hydrants_distance from text to dropdown (Unprotected, Within 150m, Within 300m, Over 300m)
- Changed fire_dept_distance from text to dropdown (Within 5k, Within 8k, Within 13k, Over 13k)
- Updated extinguishing agent types (Wet Chemical, Carbon Dioxide, Foam, Halon, Dry Chemical)

**Plumbing Types Expansion** (7 options):
- Copper, Lead, Plastic (PVS or CVS), Galvanized, Stainless Steel, Steel, Copper/plastic PVC mix

**Heating Types Expansion** (34 options):
- Added comprehensive list including furnace types, wood burning options, geothermal, etc.

**Fuel Types Expansion** (18 options):
- Butane, Coal, Electric, Electric/Oil, Electric/Wood, Kerosene, LPG, Naptha Gas, Natural Gas, Oil, Oil/Wood, Other Solid Fuel, Pellet, Propane, Solar, Steam, Wood, Combination

**Occupancy Section**:
- Changed other_occupants from single textarea to 5-row table
- Simplified to single text field per row (business/tenant name and type)
- Added missing `other_protection` placeholder for crime protection

**Bug Fixes**:
- Fixed checkbox logic (was reversed due to data path issues)
- Fixed Vue warning: Added `occupantHeaders` definition
- Removed orphaned HTML fragment causing Vue compilation error

### January 20, 2026 - Earlier Updates

**Wizard Structure**:
- Consolidated from 9 steps to 8 steps
- Removed redundant Step5SpecialExposures (merged into Step4)
- Renamed all step files to match wizard order

**Step 3 Insurance History**:
- Added insurance status checkboxes (new venture, without insurance, other explanation)
- Added cancellation checkboxes
- Fixed checkbox mappings

**Step 4 Other Exposures**:
- Renamed from "High Hazard Exposures"
- Updated to 25 operations matching Word template
- Added USA/foreign work sections
- Added design exposure checkboxes (registered designer, code agent)
- Added "performed by others" section

**Step 5 Premises**:
- Added broker visit checkboxes and assessment dropdown
- Added operational status checkboxes
- Added comprehensive renovation section (17 fields with multiple Yes/No pairs)
- Added fire protection checkboxes
- Added occupancy owner-conditional fields

---

## File Organization

```
frontend-new/src/views/commercial-applications/
├── ApplicationWizard.vue                    (Main orchestrator)
└── steps/
    ├── Step1Business.vue                    (Business info)
    ├── Step2Operations.vue                  (Operations & revenue)
    ├── Step3InsuranceHistory.vue            (Insurance & claims)
    ├── Step4OtherExposures.vue              (High hazard ops, USA/foreign work)
    ├── Step5Premises.vue                    (Location & premises) ⭐ MOST COMPLEX
    ├── Step6AdditionalParties.vue           (Additional parties)
    ├── Step7Coverage.vue                    (Coverage schedule)
    └── Step8Review.vue                      (Review & submit)

app/services/
└── document_generator.py                    (Word export logic)

docs/
├── Commercial Application Placeholders.md   (220+ placeholder documentation)
└── templates/
    └── APPLICATION - Contractors (With Business Location) TEMPLATE.docx
```

---

## Testing Checklist

### Data Flow Testing
- [ ] Each step saves data to formData correctly
- [ ] Navigation preserves data between steps
- [ ] Save as Draft stores all fields
- [ ] Edit existing application loads all fields

### Validation Testing
- [ ] Required fields block navigation
- [ ] Conditional fields show/hide correctly
- [ ] Dropdown options load properly
- [ ] Date fields accept valid dates only

### Checkbox Testing
- [ ] Yes/No checkboxes render correctly in Word
- [ ] All checkbox pairs tested (50+ pairs)
- [ ] Checkbox values saved as 'Yes'/'No' strings

### Table Testing
- [ ] Operations table (10 rows) exports correctly
- [ ] Claims table (6 rows) exports correctly
- [ ] Occupants table (5 rows) exports correctly
- [ ] Other policies table (3 rows) exports correctly
- [ ] Mortgagees table (3 rows) exports correctly
- [ ] Loss Payees table (3 rows) exports correctly
- [ ] Additional Insureds table (3 rows) exports correctly

### Special Feature Testing
- [ ] Address prefill checkbox works
- [ ] Fire protection conditional fields display correctly
- [ ] Occupancy owner-conditional section shows/hides
- [ ] Renovations conditional cascade works
- [ ] High hazard operations grid displays properly

### Document Export Testing
- [ ] All 220+ placeholders replaced
- [ ] Checkboxes render as ☑ / ☐
- [ ] Empty table rows show blank (not None or "null")
- [ ] Text boxes contain replaced values
- [ ] Special characters display correctly
- [ ] File downloads with proper name

### Browser Compatibility
- [ ] Chrome/Edge (Chromium)
- [ ] Firefox
- [ ] Safari (if applicable)

---

## Performance Considerations

### Frontend
- **Large Form Size**: 220+ fields across 8 steps
- **Optimization**: Lazy load step components, use v-show for conditional fields
- **Data Watchers**: Deep watch on formData may cause performance issues
- **Recommendation**: Consider debouncing auto-save

### Backend
- **Document Generation**: python-docx processing can be slow for large templates
- **Optimization**: Cache template loading, process in background for large batches
- **Database**: JSON column may grow large (5-10KB per application)
- **Recommendation**: Consider compression for archived applications

---

## Future Enhancements

### Planned Features
1. **Auto-save**: Automatic draft saving every 2 minutes
2. **Progress Indicator**: Visual progress through 8 steps
3. **Field Help Text**: Tooltips for complex insurance terms
4. **Validation Summary**: List all errors before submit
5. **PDF Export**: Alternative to Word document
6. **Email Integration**: Send completed application to broker
7. **Template Versioning**: Handle template updates without breaking old data
8. **Bulk Operations**: Generate multiple applications

### Technical Debt
1. **Step 6 Documentation**: Complete Additional Parties section
2. **Unit Tests**: Add comprehensive test coverage
3. **E2E Tests**: Automated wizard flow testing
4. **Error Handling**: Improve user feedback for API errors
5. **Accessibility**: WCAG 2.1 AA compliance review
6. **Mobile Responsiveness**: Optimize for tablet/mobile use

---

## Related Documentation

- [Template System](TEMPLATE_SYSTEM_SUMMARY.md) - General template/document generation
- [Commercial Application Placeholders](../../docs/Commercial%20Application%20Placeholders.md) - Complete placeholder reference
- [API Documentation](../api/commercial-applications.md) - API endpoints (to be created)
- [UI Standards](../UI_STANDARDS.md) - Vuetify component patterns

---

## Contact & Support

For questions about the commercial application wizard:
- Review this document first
- Check [Commercial Application Placeholders.md](../../docs/Commercial%20Application%20Placeholders.md)
- Verify data structure in `ApplicationWizard.vue`
- Trace placeholder mapping in `document_generator.py`

**Common support scenarios**:
- New field not exporting? Check field name match between frontend/backend
- Checkbox not rendering? Verify Yes/No value (case-sensitive)
- Field not displaying? Check conditional logic and parent field values
- Data not saving? Check JSON structure in browser dev tools

---

**Last Review**: January 21, 2026  
**Next Review**: When Step 6 or beyond is implemented  
**Maintainer**: Development Team
