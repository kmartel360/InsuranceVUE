# Tax Profile Implementation Summary

## Overview

Implemented a comprehensive tax profile persistence system for the Tax Estimator page. Users can now save and load their tax-related information across sessions and different tax years.

## Database Changes

### New Table: `tax_profile`

Created a new table to store user tax profile information:

```sql
CREATE TABLE tax_profile (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    year INTEGER NOT NULL,
    marital_status VARCHAR(32),
    spouse_income NUMERIC(12, 2),
    number_of_children INTEGER DEFAULT 0,
    children_under_7 INTEGER DEFAULT 0,
    vehicle_business_percent NUMERIC(5, 2),
    home_office_business_percent NUMERIC(5, 2),
    rrsp_contributions NUMERIC(12, 2),
    childcare_expenses NUMERIC(12, 2),
    medical_expenses NUMERIC(12, 2),
    tuition_fees NUMERIC(12, 2),
    other_income NUMERIC(12, 2),
    tax_installments_paid NUMERIC(12, 2),
    created_at DATE,
    updated_at DATE,
    FOREIGN KEY(user_id) REFERENCES users(id),
    UNIQUE(user_id, year)
);
```

**Key Features:**

- One profile per user per year (unique constraint)
- Stores all personal tax information
- Includes tax installments paid (new field)
- Indexes on user_id and year for performance

## Backend Implementation

### 1. Model (`models.py`)

Added `TaxProfile` model class:

- All database columns mapped to SQLAlchemy columns
- Relationship to User model via user_id foreign key
- String representation for debugging

### 2. API Endpoints (`app/api/tax_profile.py`)

#### GET `/api/tax-profiles?year=YYYY`

- Retrieves tax profile for specified year
- Returns empty profile structure if none exists
- Used for loading saved data

#### POST `/api/tax-profiles`

- Creates new profile or updates existing one
- Automatically handles create vs. update based on existence
- Returns saved profile with all fields

#### DELETE `/api/tax-profiles/<id>`

- Deletes a specific tax profile
- Validates user ownership before deletion

**Note:** Currently using user_id=1 as default (authentication not implemented in this app yet)

## Frontend Implementation

### Enhanced Tax Estimator (`frontend-new/src/views/pages/tax-estimator.vue`)

#### New Features:

1. **Tax Installments Paid Field**
   - Added input field for tracking installments paid throughout the year
   - Displays in the Personal Deductions & Credits section
   - Shows hint about total installments for tax year

2. **Balance Due / Refund Calculation**
   - Calculates balance due: Tax Payable - Installments Paid
   - Shows refund expected if installments exceed tax owing
   - Color-coded display (red for balance due, green for refund)

3. **Auto-Save Functionality**
   - Watches all important fields for changes
   - Automatically saves to backend when values change
   - Debounced to prevent excessive API calls

4. **Save Status Indicator**
   - Visual indicator in header showing save status
   - States: Saving (blue, rotating icon), Saved (green checkmark), Error (red)
   - Auto-dismisses after 2-3 seconds

5. **Manual Save Button**
   - Explicit "Save" button in header
   - Shows loading state while saving
   - Provides user control over when to persist data

6. **Load on Mount**
   - Automatically loads saved profile when page loads
   - Integrates with "Load from Budget" functionality
   - Preserves user percentages and personal info

#### UI Improvements:

**Header Section:**

```
[Calculator Icon] Tax Estimator  [Status Chip]  [Year Selector]  [Load from Budget]  [Save]
```

**Tax Installments Card (Enhanced):**

- Shows quarterly installment amount (if required)
- Displays installments paid year-to-date
- Calculates and shows balance due or refund expected
- Color-coded for easy visual understanding

**Personal Deductions Section (Enhanced):**

- Added Tax Installments Paid field
- Hint text explains it's for total year installments
- Integrated with other deduction fields

## Data Flow

1. **Page Load:**
   - Component mounts
   - Calls `loadBudgetData()`
   - Inside: Loads **commission earnings** (from fiscal year), budget items by tax category, and tax profile
   - Populates all form fields with saved data

2. **Commission/Revenue Loading:**
   - Calls `/api/analytics/earnings?fiscal_year=YYYY`
   - Uses `summary.total` (total commission for fiscal year)
   - Fiscal year Dec-Nov: e.g., FY 2025 = Dec 2024 - Nov 2025 statements
   - Commission paid in Jan-Dec 2025

3. **Budget Expense Loading:**
   - Fetches all budget items for selected year with `is_deductible=true`
   - Groups by tax_category from database
   - Maps to T2125 expense fields using comprehensive mapping:
     - Direct: `advertising`, `insurance`, `interest`, `professional`, `office`, `supplies`, `meals`, `telephone`, `utilities`, `travel`, `rent`, `other`
     - Vehicle: All `vehicle_*` categories aggregate to `vehicleExpenses`
     - Home: All `home_*` categories aggregate to `homeOfficeExpenses`
   - Calculates annual amounts based on frequency (weekly, bi-weekly, monthly, yearly)

4. **Budget Expense Loading:**
   - Fetches all budget items for selected year with `is_deductible=true`
   - Groups by tax_category from database
   - Maps to T2125 expense fields using comprehensive mapping:
     - Direct: `advertising`, `insurance`, `interest`, `professional`, `office`, `supplies`, `meals`, `telephone`, `utilities`, `travel`, `rent`, `other`
     - Vehicle: All `vehicle_*` categories aggregate to `vehicleExpenses`
     - Home: All `home_*` categories aggregate to `homeOfficeExpenses`
   - Calculates annual amounts based on frequency (weekly, bi-weekly, monthly, yearly)

5. **User Edits Field:**
   - Vue watch triggers on field change
   - Calls `saveTaxProfile()` automatically
   - Updates save status indicator
   - Backend saves to database

6. **Manual Save:**
   - User clicks "Save" button
   - Calls `saveTaxProfile()` explicitly
   - Shows loading state and then success/error

7. **Year Change:**
   - Year selector changes
   - Triggers `loadBudgetData()`
   - Loads commission for new fiscal year
   - Loads budget for new year
   - Loads profile for new year
   - Shows that year's saved data

## Migration

**File:** `migrations/versions/add_tax_profile.py`

- Revision ID: `add_tax_profile`
- Parent: `b31ed67c4a6d`
- Creates tax_profile table with all columns
- Creates indexes for performance
- Creates unique constraint on (user_id, year)

**Run Migration:**

```bash
flask db upgrade
```

## Testing Checklist

- [x] Migration runs successfully
- [x] Backend server starts without errors
- [x] GET endpoint returns empty profile for new year
- [x] POST endpoint creates new profile
- [x] POST endpoint updates existing profile
- [x] Commission data loads correctly from fiscal year
- [x] Tax category mapping fixed (matches database values)
- [ ] Frontend loads saved profile on mount
- [ ] Frontend saves profile automatically on change
- [ ] Manual save button works
- [ ] Year change loads correct profile
- [ ] Tax installments field displays and saves
- [ ] Balance due/refund calculates correctly
- [ ] Save status indicator shows correct states
- [ ] Budget expenses aggregate correctly by tax category
- [ ] Vehicle expenses sum all vehicle_* categories
- [ ] Home office expenses sum all home_* categories

## Bug Fixes Applied

### Issue 1: Commission Not Loading

**Problem:** Tax estimator was trying to use `total_earnings` field which doesn't exist in earnings API response.

**Solution:** Changed to use `summary.total` which contains the total commission for the fiscal year.

**Code Change:**

```javascript
// Before
grossRevenue.value = Math.round(response.data.summary.total_earnings || 0);

// After
grossRevenue.value = Math.round(response.data.summary.total || 0);
```

### Issue 2: Budget Categories Not Mapping

**Problem:** Tax category mapping was using incorrect keys that don't match the database values. Database uses: `advertising`, `meals`, `insurance`, `interest`, `office`, `supplies`, `telephone`, `travel`, `utilities`, `professional`, `rent`, `other`, plus specific `vehicle_*` and `home_*` categories.

**Solution:** Updated mapping to match exact database tax_category values:

- Changed `interest_bank_charges` → `interest`
- Changed `professional_fees` → `professional`
- Changed `office_expenses` → `office`
- Changed `meals_entertainment` → `meals`
- Changed `telephone_utilities` → `telephone` (and added `utilities` as alias)
- Added all vehicle categories: `vehicle_fuel`, `vehicle_insurance`, `vehicle_license`, `vehicle_maintenance`, `vehicle_interest`, `vehicle_lease`
- Added all home office categories: `home_heat`, `home_electricity`, `home_insurance`, `home_maintenance`, `home_mortgage_interest`, `home_property_tax`, `home_rent`, `home_other`
- Removed invalid `salaries_wages` and `cca` (not in tax category seed data)

**Result:** Budget expenses now correctly aggregate by actual database categories and display in tax estimator.

## Future Enhancements

1. **User Authentication Integration**
   - Replace hardcoded user_id=1 with actual user authentication
   - Add proper user context to API calls
   - Implement token-based authentication

2. **Multi-Year Comparison**
   - Add page to compare tax profiles across years
   - Show year-over-year changes
   - Visualize tax trends

3. **Previous Year Auto-Copy**
   - Option to copy previous year's profile as starting point
   - Smart defaults for new year
   - Preserve percentages and recurring deductions

4. **Validation Rules**
   - Add client-side validation for numeric ranges
   - Validate percentage fields (0-100)
   - Required field enforcement

5. **Export Functionality**
   - Export tax profile as PDF
   - Generate tax summary report
   - Download for accountant sharing

## Files Modified/Created

### Created:

- `migrations/versions/add_tax_profile.py` - Database migration
- `app/api/tax_profile.py` - API endpoints
- `TAX_PROFILE_IMPLEMENTATION.md` - This documentation

### Modified:

- `models.py` - Added TaxProfile model
- `app/api/__init__.py` - Added tax_profile import
- `frontend-new/src/views/pages/tax-estimator.vue` - Enhanced UI and save/load

## Notes

- Database uses SQLite, no additional setup required
- Tax profile is user-specific but user system is simplified
- Auto-save uses Vue watchers with debouncing
- All monetary fields use Numeric(12,2) for precision
- Percentages stored as Numeric(5,2) for decimal precision
