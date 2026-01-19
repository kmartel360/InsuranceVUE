# Commercial Application Analysis & Implementation Plan

## Document Analysis Summary

### Applications Analyzed
1. **Contractors (No Business Location)** - 41 tables, 59 paragraphs
2. **Contractors (With Business Location)** - 65 tables, 59 paragraphs  
3. **Business & Professional Services** - 67 tables, 61 paragraphs

### Key Findings

**Complexity Assessment:**
- **Estimated Field Count**: 150-200+ unique data fields per application
- **Form Structure**: Heavily table-based with nested conditional fields
- **Field Types**: Text, numbers, yes/no, checkboxes, multi-select, tables, revenue breakdowns
- **Conditional Logic**: Extensive (e.g., "If yes, provide details..." appears ~30 times)
- **Repeating Sections**: Loss history (5-8 rows), Equipment schedules, Additional insureds (multiple rows)

**Major Sections Identified:**

1. **Brokerage Information** (~10 fields)
   - Date, Branch, Broker name, Phone, Customer number

2. **Named Insured Information** (~15 fields)
   - Business name, Address, Phone, Email, Website
   - Effective/Expiry dates
   - Credit score consent

3. **Business Operations** (~20-30 fields)
   - Operations performed (multiple rows with revenue breakdown)
   - Subcontractor usage & certificates
   - Years in business, experience
   - Prior business names

4. **Insurance History** (~15-20 fields)
   - Expiring policies table (7 columns)
   - Other policies in force (5 columns)
   - Prior cancellations/declinations

5. **Loss History** (~10 fields + table)
   - 5-8 row table: Date, Type, Description, Amount, Status, Reserve
   - New venture checkbox option

6. **Premises Information** (25-40 fields) *[Contractors With Location / Business Services only]*
   - Building construction (walls, floors, roof, etc.)
   - Protection systems (fire alarm, burglar, sprinklers)
   - Hydrants, fire department distance
   - Square footage, occupancy
   - Neighboring exposures

7. **Additional Interests** (~15 fields)
   - Mortgagees (multiple rows, 2 columns)
   - Loss payees (multiple rows, 2 columns)
   - Additional insureds (multiple rows, 2 columns)

8. **Employees & Payroll** (~8 fields)
   - Full time, Part time counts
   - Annual payroll
   - WSIB coverage details

9. **High Hazard Operations** (~30 checkboxes)
   - Airport work, Asbestos, Blasting, Crane operation, etc.
   - Custom details for selected items

10. **Coverage Requirements** (~50-80 fields)
    - Property coverage (Building, Equipment, Stock)
    - Crime coverage (3D sections)
    - Liability coverage (CGL, Non-owned auto, etc.)
    - Business interruption
    - Equipment breakdown
    - Cyber/Privacy breach
    - Contractor's equipment floater
    - Each with Deductible, Co-Insurance %, Limits

11. **Special Questions** (~10-15 fields)
    - XCU exposure, USA operations, foreign operations
    - Professional liability needs
    - Renovations in progress

12. **Signatures** (~4 fields)
    - Date, Name, Signature type

---

## Recommended Implementation Approach

### **OPTION 1: Multi-Step Wizard Application System** ⭐ RECOMMENDED

This is the best approach for 150-200+ field forms with complex conditional logic.

#### Architecture Overview

```
commercial_applications/
├── backend/
│   ├── models.py (CommercialApplication model)
│   ├── api/commercial_application.py
│   └── services/application_generator.py
└── frontend/
    ├── views/commercial-applications/
    │   ├── ApplicationWizard.vue (main container)
    │   ├── steps/
    │   │   ├── Step1Business.vue
    │   │   ├── Step2Operations.vue
    │   │   ├── Step3History.vue
    │   │   ├── Step4Premises.vue (conditional)
    │   │   ├── Step5Coverage.vue
    │   │   ├── Step6Employees.vue
    │   │   └── Step7Review.vue
    │   └── components/
    │       ├── LossHistoryTable.vue
    │       ├── RevenueBreakdown.vue
    │       └── CoverageSelector.vue
```

#### Database Schema

```python
class CommercialApplication(db.Model):
    __tablename__ = 'commercial_applications'
    
    id = db.Column(db.Integer, primary_key=True)
    client_customer_code = db.Column(db.String(6), db.ForeignKey('client.customer_code'))
    
    # Application metadata
    application_type = db.Column(db.String(50))  # 'contractor_no_location', 'contractor_with_location', 'business_services'
    status = db.Column(db.String(20), default='draft')  # draft, completed, submitted, bound
    
    # Form data stored as JSON for flexibility
    form_data = db.Column(JSON)  # All 150-200 fields
    
    # Generated document
    generated_document_id = db.Column(db.Integer, db.ForeignKey('documents.id'), nullable=True)
    
    # Audit fields
    created_by = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    submitted_at = db.Column(db.DateTime, nullable=True)
    
    # Relationships
    client = db.relationship('Client', backref='commercial_applications')
    document = db.relationship('Document', foreign_keys=[generated_document_id])
```

#### form_data JSON Structure Example

```json
{
  "broker_info": {
    "date": "2026-01-19",
    "branch": "Toronto",
    "broker_name": "John Smith",
    "phone": "416-555-1234",
    "customer_number": "123456"
  },
  "insured_info": {
    "name": "ABC Construction Inc.",
    "address": "123 Main St",
    "city": "Toronto",
    "province": "ON",
    "postal_code": "M1M 1M1",
    "phone": "416-555-5678",
    "email": "info@abcconstruction.com",
    "website": "www.abcconstruction.com",
    "effective_date": "2026-02-01",
    "expiry_date": "2027-02-01"
  },
  "operations": {
    "breakdown": [
      {"operation": "Residential Construction", "revenue": 500000},
      {"operation": "Commercial Renovation", "revenue": 300000},
      {"operation": "Concrete Work", "revenue": 200000}
    ],
    "subcontractors": {
      "hired": true,
      "percentage": 25,
      "require_insurance": true,
      "minimum_limit": 2000000,
      "work_types": "Electrical, Plumbing"
    },
    "years_in_business": 15,
    "years_experience": 20,
    "prior_names": null
  },
  "insurance_history": {
    "expiring_policies": [
      {
        "policy_type": "CGL",
        "broker": "Previous Broker",
        "insurer": "ABC Insurance",
        "expiry_date": "2026-02-01",
        "expiring_premium": 5000,
        "target_premium": 4500,
        "renewal_offered": true
      }
    ],
    "cancelled_declined": false
  },
  "loss_history": {
    "new_venture": false,
    "no_losses": false,
    "losses": [
      {
        "date": "2024-06-15",
        "type": "Property Damage",
        "description": "Water damage from roof leak",
        "amount_paid": 15000,
        "status": "Closed",
        "reserve": 0
      }
    ]
  },
  "premises": {
    "has_location": true,
    "address": "456 Industrial Rd",
    "inspection": {
      "conducted": true,
      "type": "Inside",
      "date": "2026-01-15",
      "assessment": "Excellent"
    },
    "building": {
      "stories": 1,
      "year_built": 2010,
      "square_feet": 5000,
      "exterior_walls": "Frame w/ brick veneer",
      "floors": "Poured concrete",
      "roof_construction": "Frame on steel joists",
      "roof_covering": "Tar and gravel"
    },
    "protection": {
      "fire_alarm": "Central Station",
      "burglar_alarm": "Central Station",
      "sprinklers": false,
      "extinguishers": true,
      "hydrant_distance": "Within 150m",
      "fire_dept_distance": "Within 5k"
    }
  },
  "employees": {
    "full_time": 10,
    "part_time": 2,
    "annual_payroll": 750000,
    "wsib_covered": true
  },
  "high_hazard": {
    "operations": ["Crane Operation", "Excavation"],
    "details": "Crane used for commercial projects, excavation for foundations"
  },
  "coverage": {
    "property": {
      "building": {"deductible": 1000, "coinsurance": 90, "limit": 500000},
      "equipment": {"deductible": 1000, "coinsurance": 90, "limit": 100000},
      "stock": null
    },
    "liability": {
      "cgl": {"deductible": 0, "limit": 2000000},
      "non_owned_auto": {"deductible": 0, "limit": 2000000}
    },
    "crime": null,
    "cyber": {"requested": false}
  },
  "additional_interests": {
    "mortgagees": [
      {"name": "TD Bank", "address": "123 Bank St, Toronto", "interest": "Mortgagee"}
    ],
    "additional_insureds": [
      {"name": "General Contractor Corp", "address": "789 Main St", "respect_to": "Subcontract work"}
    ]
  }
}
```

#### Frontend Wizard Flow

**Step 1: Business Information**
- Broker details (pre-filled from user session)
- Named insured (pre-filled from client record)
- Application type selector
- Effective/expiry dates

**Step 2: Operations & Revenue**
- Revenue breakdown table (dynamic rows)
- Subcontractor information (conditional)
- Business experience

**Step 3: Insurance & Loss History**
- Expiring policies table
- Other policies table
- Loss history table
- Prior cancellations

**Step 4: Premises Information** (conditional - only for "With Location" types)
- Building address
- Inspection details
- Construction details
- Protection systems
- Occupancy

**Step 5: Coverage Requirements**
- Property coverages (grouped)
- Liability coverages (grouped)
- Crime, Cyber, etc.
- Dynamic limit/deductible inputs

**Step 6: Employees & Additional Interests**
- Employee counts & payroll
- WSIB information
- Mortgagees table
- Additional insureds table
- High hazard operations checklist

**Step 7: Review & Generate**
- Summary of all sections
- Edit buttons to go back to any step
- Generate document button
- Save as draft option

#### Key Features

1. **Auto-save Progress**: Save to database every 30 seconds or on step change
2. **Pre-population**: Load client data, policy data automatically
3. **Validation**: Step-by-step validation before proceeding
4. **Conditional Rendering**: Show/hide sections based on application type
5. **Table Components**: Reusable components for repeating sections
6. **Document Generation**: Generate Word document on completion using docxtpl
7. **Draft Management**: List, edit, delete draft applications
8. **History**: View all applications submitted for a client

#### API Endpoints

```python
# Application CRUD
POST   /api/commercial-applications          # Create new application
GET    /api/commercial-applications          # List all (with filters)
GET    /api/commercial-applications/:id      # Get one application
PUT    /api/commercial-applications/:id      # Update application
DELETE /api/commercial-applications/:id      # Delete application

# Actions
POST   /api/commercial-applications/:id/generate    # Generate Word document
POST   /api/commercial-applications/:id/submit      # Mark as submitted
POST   /api/commercial-applications/:id/duplicate   # Create copy

# Client-specific
GET    /api/clients/:code/commercial-applications   # List client applications
```

---

### **OPTION 2: Enhanced Template System** (Not Recommended for This Use Case)

While we could enhance the existing template system, it would require:
- Complex nested field groups (12+ sections)
- Table field types with dynamic rows
- Heavy conditional logic engine
- Complex validation rules
- Significantly more development time

**Verdict**: For 150-200 fields with this much complexity, a dedicated wizard is far superior.

---

## Implementation Phases

### Phase 1: Database & Backend (Week 1)
- [ ] Create `CommercialApplication` model
- [ ] Create API endpoints (CRUD + actions)
- [ ] Create Word document generator service using docxtpl
- [ ] Add unit tests

### Phase 2: Frontend Foundation (Week 2)
- [ ] Create wizard container component
- [ ] Build step navigation system
- [ ] Implement auto-save functionality
- [ ] Create reusable table components (Loss History, Revenue Breakdown, etc.)

### Phase 3: Wizard Steps - Part 1 (Week 3)
- [ ] Step 1: Business Information
- [ ] Step 2: Operations & Revenue
- [ ] Step 3: Insurance & Loss History
- [ ] Connect to backend API

### Phase 4: Wizard Steps - Part 2 (Week 4)
- [ ] Step 4: Premises Information (conditional)
- [ ] Step 5: Coverage Requirements
- [ ] Step 6: Employees & Additional Interests
- [ ] Step 7: Review & Generate

### Phase 5: Document Generation (Week 5)
- [ ] Create Word template with field mappings
- [ ] Test document generation with sample data
- [ ] Handle checkboxes, tables, conditional sections
- [ ] PDF conversion option

### Phase 6: Polish & Testing (Week 6)
- [ ] Comprehensive validation
- [ ] Error handling & user feedback
- [ ] Mobile responsiveness (if needed)
- [ ] User acceptance testing
- [ ] Documentation

---

## Estimated Effort

**Total Development Time**: 6-8 weeks

- Backend: 1.5 weeks
- Frontend Wizard: 3-4 weeks
- Document Generation: 1 week
- Testing & Polish: 0.5-1 week

**Team**: 1 full-stack developer

---

## Alternative Quick Win

If you need something faster, consider:

1. **PDF Form Filling**: Convert .doc to fillable PDF, use pypdf to fill programmatically
2. **Partial Implementation**: Start with just "Contractors (No Business Location)" (fewer fields)
3. **Manual Entry**: Use existing template system for now, add wizard later

---

## Next Steps

**Recommended Path Forward:**

1. **Review & Approve Plan** - Discuss this approach with stakeholders
2. **Prioritize Application Type** - Which application do you need first?
   - Contractors (No Business Location) - Simplest
   - Contractors (With Business Location) - Most complex
   - Business & Professional Services - Medium complexity
3. **Create Detailed Field Mapping** - I can generate a spreadsheet with all 150-200 fields
4. **Build MVP** - Start with core fields, add advanced sections later
5. **Iterate** - Get user feedback after Phase 3, adjust before completing

**Would you like me to:**
- A) Start building the wizard (which application type first)?
- B) Create a detailed field inventory spreadsheet?
- C) Build a simpler proof-of-concept with just 1-2 sections first?
- D) Explore the PDF form filling approach instead?
