# Auto Coverage API Documentation

## Overview

The Auto Coverage API manages Ontario auto insurance policy data including drivers, vehicles, coverages, and endorsements (OPCF forms).

**Base URL**: `/api`

**Model**: `AutoCoverage` - One-to-one relationship with `Policy`

---

## Data Structure

### Main Object

```typescript
{
  id: number                    // Auto-generated
  policy_id: number             // Required - Foreign key to Policy
  drivers: Driver[]             // List of drivers
  vehicles: Vehicle[]           // List of vehicles
  coverages: PolicyCoverages    // Policy-level coverages
  endorsements: Endorsement[]   // OPCF endorsements
  created_at: string           // Auto-generated (ISO date)
  updated_at: string           // Auto-generated (ISO date)
}
```

---

## Nested Structures

### Driver

Represents a person covered under the auto policy.

```typescript
{
  id: string                    // Optional - Client-generated UUID
  name: string                  // Required - Full legal name
  date_of_birth: string         // Required - Format: YYYY-MM-DD
  license_number: string        // Required - Ontario license number
  license_class: string         // Required - G, G2, G1, M, M2, M1, etc.
  years_licensed: number        // Required - 0-100
  is_principal: boolean         // Required - Primary driver flag
  relationship: string          // Optional - self, spouse, child, parent, sibling, other
  gender: string                // Optional - M, F, X, prefer_not_to_say
  marital_status: string        // Optional
  occupation: string            // Optional
  claims_history: ClaimConviction[]  // Optional
  notes: string                 // Optional
}
```

**Claim/Conviction History**:

```typescript
{
  date: string; // Required - YYYY-MM-DD
  type: string; // Required - "claim" or "conviction"
  description: string; // Required
  amount: number; // Optional - Claim amount
  at_fault_percentage: number; // Optional - 0-100
}
```

### Vehicle

Represents a vehicle covered under the policy.

```typescript
{
  id: string                    // Optional - Client-generated UUID
  vin: string                   // Required - 17 characters
  year: number                  // Required - 1900-2030
  make: string                  // Required - e.g., "Honda", "Ford"
  model: string                 // Required - e.g., "Civic", "F-150"
  trim: string                  // Optional - e.g., "EX", "Sport"
  vehicle_type: string          // Required - private_passenger, commercial, motorcycle, trailer, other
  usage: string                 // Required - pleasure, commute, business
  annual_kilometers: number     // Required - 0-200000
  commute_distance: number      // Optional - One-way km (0-1000)
  purchase_date: string         // Optional - YYYY-MM-DD
  purchase_price: number        // Optional
  current_value: number         // Optional
  ownership: string             // Required - owned, leased, financed
  lienholder_name: string       // Optional - If leased/financed
  primary_driver_id: string     // Optional - References Driver.id
  occasional_driver_ids: string[] // Optional - Array of Driver.id
  coverages: VehicleCoverage[]  // Required - List of coverages
  notes: string                 // Optional
}
```

**Vehicle Coverage**:

```typescript
{
  code: string; // Required - collision, comprehensive, etc.
  name: string; // Required - Display name
  included: boolean; // Required
  limit: number; // Optional - Coverage limit
  deductible: number; // Optional - Deductible amount
  premium: number; // Optional
  options: object; // Optional - Additional options
}
```

### Policy Coverages

Policy-level coverages that apply to all vehicles.

```typescript
{
  liability: {
    limit: number               // Required - 200000, 300000, 500000, 1000000, 2000000, 5000000
    premium: number             // Optional
  },
  accident_benefits: {
    type: string                // Required - standard, increased_medical, optional_enhanced
    medical_limit: number       // Required
    income_replacement: boolean // Required
    premium: number             // Optional
  },
  dcpd: {
    included: boolean           // Required - Direct Comp Property Damage
    deductible: number          // Optional
    premium: number             // Optional
  },
  uninsured_auto: {             // Optional
    included: boolean           // Required if present
    limit: number               // Optional
    premium: number             // Optional
  },
  family_protection: {          // Optional - SEF 44
    included: boolean           // Required if present
    limit: number               // Optional
    premium: number             // Optional
  },
  additional: [                 // Optional array
    {
      code: string              // Required
      name: string              // Required
      included: boolean         // Required
      limit: number             // Optional
      deductible: number        // Optional
      premium: number           // Optional
      description: string       // Optional
    }
  ]
}
```

### Endorsement

OPCF (Ontario Policy Change Form) endorsements.

```typescript
{
  opcf_code: string             // Required - e.g., "OPCF 20", "OPCF 43"
  name: string                  // Required - Full endorsement name
  description: string           // Optional
  applies_to: string | string[] // Required - "all" or array of Vehicle.id
  premium: number               // Optional
  limit: number                 // Optional
  active: boolean               // Required
  details: object               // Optional - Additional details
}
```

---

## Example Payloads

### Complete Auto Coverage Example

```json
{
  "policy_id": 123,
  "drivers": [
    {
      "id": "driver-1",
      "name": "John Smith",
      "date_of_birth": "1985-06-15",
      "license_number": "S1234-56789-12345",
      "license_class": "G",
      "years_licensed": 18,
      "is_principal": true,
      "relationship": "self",
      "gender": "M",
      "marital_status": "Married",
      "occupation": "Software Engineer",
      "claims_history": [
        {
          "date": "2023-03-10",
          "type": "claim",
          "description": "Minor rear-end collision",
          "amount": 3500,
          "at_fault_percentage": 25
        }
      ],
      "notes": "Clean driving record otherwise"
    },
    {
      "id": "driver-2",
      "name": "Jane Smith",
      "date_of_birth": "1987-09-22",
      "license_number": "S9876-54321-09876",
      "license_class": "G",
      "years_licensed": 16,
      "is_principal": false,
      "relationship": "spouse",
      "gender": "F",
      "marital_status": "Married",
      "occupation": "Teacher",
      "claims_history": [],
      "notes": null
    }
  ],
  "vehicles": [
    {
      "id": "vehicle-1",
      "vin": "1HGBH41JXMN109186",
      "year": 2022,
      "make": "Honda",
      "model": "Civic",
      "trim": "Sport",
      "vehicle_type": "private_passenger",
      "usage": "commute",
      "annual_kilometers": 15000,
      "commute_distance": 25,
      "purchase_date": "2022-04-15",
      "purchase_price": 28500,
      "current_value": 26000,
      "ownership": "financed",
      "lienholder_name": "TD Auto Finance",
      "primary_driver_id": "driver-1",
      "occasional_driver_ids": ["driver-2"],
      "coverages": [
        {
          "code": "collision",
          "name": "Collision",
          "included": true,
          "limit": 26000,
          "deductible": 500,
          "premium": 850.0
        },
        {
          "code": "comprehensive",
          "name": "Comprehensive",
          "included": true,
          "limit": 26000,
          "deductible": 300,
          "premium": 425.0
        },
        {
          "code": "specified_perils",
          "name": "Specified Perils",
          "included": false,
          "limit": null,
          "deductible": null,
          "premium": null
        }
      ],
      "notes": "Financed through TD, 4 years remaining"
    },
    {
      "id": "vehicle-2",
      "vin": "2T1BURHE3JC123456",
      "year": 2018,
      "make": "Toyota",
      "model": "Corolla",
      "trim": "LE",
      "vehicle_type": "private_passenger",
      "usage": "pleasure",
      "annual_kilometers": 8000,
      "commute_distance": null,
      "purchase_date": "2018-08-20",
      "purchase_price": 22000,
      "current_value": 14000,
      "ownership": "owned",
      "lienholder_name": null,
      "primary_driver_id": "driver-2",
      "occasional_driver_ids": ["driver-1"],
      "coverages": [
        {
          "code": "collision",
          "name": "Collision",
          "included": true,
          "limit": 14000,
          "deductible": 1000,
          "premium": 450.0
        },
        {
          "code": "comprehensive",
          "name": "Comprehensive",
          "included": true,
          "limit": 14000,
          "deductible": 500,
          "premium": 275.0
        }
      ],
      "notes": "Second vehicle, primarily for local errands"
    }
  ],
  "coverages": {
    "liability": {
      "limit": 2000000,
      "premium": 1200.0
    },
    "accident_benefits": {
      "type": "increased_medical",
      "medical_limit": 130000,
      "income_replacement": true,
      "premium": 450.0
    },
    "dcpd": {
      "included": true,
      "deductible": 0,
      "premium": 0
    },
    "uninsured_auto": {
      "included": true,
      "limit": 2000000,
      "premium": 75.0
    },
    "family_protection": {
      "included": true,
      "limit": 2000000,
      "premium": 50.0
    },
    "additional": []
  },
  "endorsements": [
    {
      "opcf_code": "OPCF 20",
      "name": "Loss or Damage to Newly Acquired Automobiles",
      "description": "Automatic coverage for newly purchased vehicles for 14 days",
      "applies_to": "all",
      "premium": 0,
      "limit": null,
      "active": true,
      "details": {}
    },
    {
      "opcf_code": "OPCF 43",
      "name": "Removal of Depreciation Deduction",
      "description": "Waiver of depreciation on replacement parts",
      "applies_to": ["vehicle-1"],
      "premium": 125.0,
      "limit": null,
      "active": true,
      "details": {
        "coverage_period": "First 3 years or 60,000 km"
      }
    },
    {
      "opcf_code": "OPCF 27",
      "name": "Legal Liability for Damage to Non-Owned Automobiles",
      "description": "Coverage when driving vehicles you don't own",
      "applies_to": "all",
      "premium": 35.0,
      "limit": 50000,
      "active": true,
      "details": {}
    }
  ]
}
```

### Minimal Valid Example

Minimum required fields for a valid auto coverage:

```json
{
  "policy_id": 123,
  "drivers": [
    {
      "name": "John Doe",
      "date_of_birth": "1990-01-01",
      "license_number": "D1234-56789-12345",
      "license_class": "G",
      "years_licensed": 10,
      "is_principal": true
    }
  ],
  "vehicles": [
    {
      "vin": "1HGBH41JXMN109186",
      "year": 2020,
      "make": "Honda",
      "model": "Accord",
      "vehicle_type": "private_passenger",
      "usage": "pleasure",
      "annual_kilometers": 12000,
      "ownership": "owned",
      "coverages": []
    }
  ],
  "coverages": {
    "liability": {
      "limit": 1000000
    },
    "accident_benefits": {
      "type": "standard",
      "medical_limit": 65000,
      "income_replacement": true
    },
    "dcpd": {
      "included": true
    }
  },
  "endorsements": []
}
```

---

## API Endpoints

### Get Auto Coverage by ID

```http
GET /api/auto-coverages/{id}
```

**Response**: Single AutoCoverage object

---

### Get Auto Coverage for a Policy

```http
GET /api/policies/{policy_id}/auto-coverage
```

**Response**: Single AutoCoverage object or empty object `{}`

---

### Create or Update Auto Coverage

```http
POST /api/policies/{policy_id}/auto-coverage
PUT /api/policies/{policy_id}/auto-coverage
```

**Request Body**: Complete AutoCoverage object (see examples above)

**Response**: Created/updated AutoCoverage object

**Validation Errors**:

```json
{
  "error": "Validation error",
  "details": {
    "drivers.0.license_number": ["Required field"],
    "vehicles.0.vin": ["Must be exactly 17 characters"],
    "coverages.liability.limit": [
      "Must be one of: 200000, 300000, 500000, 1000000, 2000000, 5000000"
    ]
  }
}
```

---

### Delete Auto Coverage

```http
DELETE /api/policies/{policy_id}/auto-coverage
```

**Response**:

```json
{
  "message": "Coverage deleted successfully",
  "policy_id": 123
}
```

---

### List All Auto Coverages

```http
GET /api/auto-coverages?policy_id={policy_id}&page={page}&limit={limit}
```

**Query Parameters**:

- `policy_id` (optional) - Filter by policy
- `page` (optional) - Page number for pagination
- `limit` (optional) - Items per page

**Response**:

```json
{
  "data": [/* array of AutoCoverage objects */],
  "total": 150,
  "page": 1,
  "pages": 15,
  "per_page": 10
}
```

---

## Common OPCF Endorsements

| Code     | Name                                                | Description                                     |
| -------- | --------------------------------------------------- | ----------------------------------------------- |
| OPCF 5   | Vehicle Rental                                      | Coverage for rental vehicles                    |
| OPCF 13  | Excluded Driver                                     | Exclude a specific driver from coverage         |
| OPCF 16  | Loss of Use                                         | Rental car reimbursement after a claim          |
| OPCF 19  | Liability for Damage to Non-Owned Automobiles       | Additional coverage for borrowed vehicles       |
| OPCF 20  | Loss or Damage to Newly Acquired Automobiles        | Automatic coverage for new purchases            |
| OPCF 23A | Family Protection Coverage                          | Enhanced underinsured motorist coverage         |
| OPCF 27  | Legal Liability for Damage to Non-Owned Automobiles | Coverage when driving non-owned vehicles        |
| OPCF 28A | Described Automobile(s) Physical Damage Coverage    | Alternative to standard collision/comprehensive |
| OPCF 43  | Removal of Depreciation Deduction                   | Waiver of depreciation on parts                 |
| OPCF 44  | Family Protection Coverage - Enhanced               | Highest level of underinsured protection        |

---

## Coverage Codes

### Vehicle Coverages

- `collision` - Collision coverage
- `comprehensive` - Comprehensive coverage
- `specified_perils` - Specified Perils
- `all_perils` - All Perils
- `theft` - Theft only
- `fire` - Fire only

### Liability Limits

Valid values: `200000`, `300000`, `500000`, `1000000`, `2000000`, `5000000`

Minimum required in Ontario: **$200,000**

---

## Validation Rules

### VIN (Vehicle Identification Number)

- Must be exactly 17 characters
- Alphanumeric characters only
- No I, O, or Q (to avoid confusion with 1, 0)

### License Number

- Required format varies by province
- Ontario: SNNNN-NNNNN-NNNNN (S=letter, N=number)

### License Class (Ontario)

- **G**: Full car license
- **G2**: Novice car license (level 2)
- **G1**: Learner car license (level 1)
- **M**: Full motorcycle license
- **M2**: Novice motorcycle license
- **M1**: Learner motorcycle license

### Dates

- Format: ISO 8601 (`YYYY-MM-DD`)
- Examples: `2023-01-15`, `1985-06-22`

---

## Best Practices

1. **Always validate VINs** - Use VIN decoder to verify vehicle details
2. **Check license validity** - Verify license class matches vehicle type
3. **Calculate premiums** - Ensure all premium fields are populated for accurate totals
4. **Link drivers to vehicles** - Always specify primary and occasional drivers
5. **Required coverages** - Ontario requires: Liability, Accident Benefits, DCPD
6. **Endorsement conflicts** - Check that endorsements don't conflict with base coverage
7. **Update timestamps** - Backend automatically updates `updated_at` on changes

---

## Frontend Integration Guide

### Import Types

```typescript
import type { AutoCoverage, Driver, Vehicle, Endorsement } from "@/types/auto-coverage";
```

### API Service Example

```typescript
// Load auto coverage for a policy
const autoCoverage = await axios.get(`/api/policies/${policyId}/auto-coverage`);

// Create/update auto coverage
const updatedCoverage = await axios.post(
  `/api/policies/${policyId}/auto-coverage`,
  autoCoverageData,
);

// Delete auto coverage
await axios.delete(`/api/policies/${policyId}/auto-coverage`);
```

---

## Testing Checklist

- [ ] Create coverage with minimum required fields
- [ ] Create coverage with all optional fields
- [ ] Validate VIN format (must be 17 chars)
- [ ] Validate license class options
- [ ] Validate liability limit values
- [ ] Test with multiple drivers
- [ ] Test with multiple vehicles
- [ ] Test vehicle-specific coverages
- [ ] Test policy-level coverages
- [ ] Test endorsements with "all" and specific vehicle IDs
- [ ] Test claims history on drivers
- [ ] Test update existing coverage
- [ ] Test delete coverage
- [ ] Test validation errors return proper messages
- [ ] Test foreign key constraint (valid policy_id)

---

## Migration Notes

**Migration**: `a8b2b7c38e4c_add_auto_coverage.py`

**Tables Created**:

- `auto_coverage` with JSON columns for structured data

**Relationships**:

- One-to-one with `policy` table
- Cascade delete on policy deletion

**Indexes**:

- Index on `policy_id` for fast lookups
