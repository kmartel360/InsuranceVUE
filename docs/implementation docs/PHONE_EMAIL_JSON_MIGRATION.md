# Phone/Email JSON Migration Guide

**Date:** January 31, 2026  
**Status:** ✅ Data Migrated, Backend Ready, Frontend Components Created

## Overview

Migrated from single legacy `phone`/`email` fields to JSON arrays (`phones`/`emails`) to support multiple contact methods per client.

## Migration Status

### ✅ Completed

1. **Data Migration**
   - Script: `scripts/migration/migrate_phone_email_to_json.py`
   - Status: ✅ Run successfully
   - Results: 229 clients processed, 3 phones migrated, 3 emails migrated
   - Safe to re-run (idempotent)

2. **Model Updates** ([models.py](d:\Insurance Client Management\models.py))
   - ✅ Added helper properties: `primary_phone`, `primary_email`
   - ✅ Legacy fields preserved for backward compatibility
   - ✅ JSON fields functional: `phones`, `emails`

3. **Schema Updates** ([app/api/schemas.py](d:\Insurance Client Management\app\api\schemas.py))
   - ✅ ClientSchema includes both JSON and legacy fields
   - ✅ Helper properties exposed in API responses
   - ✅ Backward compatible during transition

4. **Frontend Components Created**
   - ✅ `PhoneEmailDisplay.vue` - Read-only display component
   - ✅ `PhoneEmailEditor.vue` - Edit/manage multiple contacts

### ⚠️ Pending (Gradual Rollout)

5. **Backend API Updates**
   - Files using legacy fields: 11 occurrences in `app/api/client.py`
   - **Strategy:** Keep using legacy fields OR add primary_phone/primary_email properties
   - **Benefit:** APIs return both formats, no breaking changes

6. **Frontend View Updates**
   - Files using legacy fields: 12 occurrences across 6 files
   - **Priority Files:**
     - `views/pages/clients/[customerCode].vue` (main client page)
     - `components/GlobalClientSearch.vue` (search display)
     - `views/pages/marketing/index.vue` (email campaigns)
     - `views/dashboard/dashboard.vue` (dashboard display)
     - `views/commercial-applications/steps/Step1Business.vue` (form prefill)

7. **Database Migration**
   - File: `migrations/versions/deprecate_legacy_contact_fields.py`
   - **Action:** DEFER - Drop legacy columns only after full transition confirmed

## Data Format

### Legacy Format (Single Values)

```python
client.phone = "555-1234"
client.email = "john@example.com"
```

### New Format (JSON Arrays)

```python
client.phones = [
    {"type": "primary", "number": "555-1234"},
    {"type": "mobile", "number": "555-5678"}
]

client.emails = [
    {"type": "primary", "email": "john@example.com"},
    {"type": "work", "email": "john@work.com"}
]
```

### Helper Properties (Read-Only)

```python
client.primary_phone  # Returns first primary or first phone
client.primary_email  # Returns first primary or first email
```

## Frontend Component Usage

### Display Component

```vue
<PhoneEmailDisplay
  :phones="client.phones"
  :emails="client.emails"
  :fallback-phone="client.phone"
  :fallback-email="client.email"
/>
```

### Editor Component

```vue
<PhoneEmailEditor
  v-model:phones="formData.phones"
  v-model:emails="formData.emails"
  :legacy-phone="client.phone"
  :legacy-email="client.email"
/>
```

## Migration Strategy: Gradual Rollout

### Phase 1: ✅ COMPLETE - Backend Preparation

- [x] Migrate data to JSON fields
- [x] Add helper properties to model
- [x] Update schema to expose both formats
- [x] Create frontend components

### Phase 2: Frontend View Updates (Current Phase)

**Option A: Use Helper Properties (Recommended - Minimal Changes)**

```vue
<!-- Before -->
<div>{{ client.phone }}</div>
<div>{{ client.email }}</div>

<!-- After - Use helper properties (backend provides) -->
<div>{{ client.primary_phone || client.phone }}</div>
<div>{{ client.primary_email || client.email }}</div>
```

**Option B: Use Display Component (Best UX - Supports Multiple)**

```vue
<!-- Replace inline displays with component -->
<PhoneEmailDisplay
  :phones="client.phones"
  :emails="client.emails"
  :fallback-phone="client.phone"
  :fallback-email="client.email"
/>
```

**Files to Update (12 locations across 6 files):**

1. **`views/pages/clients/[customerCode].vue`** (2 locations) - PRIORITY
   - Lines 922, 928: Client details page display
   - Recommendation: Use PhoneEmailDisplay component

2. **`components/GlobalClientSearch.vue`** (2 locations)
   - Lines 206-207: Search results display
   - Recommendation: Use helper properties (space constrained)

3. **`views/pages/marketing/index.vue`** (4 locations)
   - Lines 278, 300-301, 307: Email campaign handling
   - Recommendation: Use primary_email helper property

4. **`views/dashboard/dashboard.vue`** (1 location)
   - Line 471: Recent activity display
   - Recommendation: Use helper property

5. **`pages/dashboard.vue`** (1 location)
   - Line 251: Dashboard display
   - Recommendation: Use helper property

6. **`views/commercial-applications/steps/Step1Business.vue`** (2 locations)
   - Lines 419-420: Form prefill from client data
   - Recommendation: Use helper properties

### Phase 3: Backend API Updates (Optional)

Current backend APIs return both formats due to updated schema, so this is optional. If you want to clean up backend code:

**Option A: Keep As-Is (Recommended)**

- Legacy fields still work
- Both formats returned in responses
- No breaking changes

**Option B: Gradual Migration**

- Replace `client.phone` with `client.primary_phone` in backend
- Replace `client.email` with `client.primary_email`
- Only needed for write operations or specific business logic

### Phase 4: Database Cleanup (Future)

**After confirming Phase 2 complete and tested:**

1. Review all frontend code to confirm no direct legacy field usage
2. Create Alembic migration to drop `phone` and `email` columns
3. Run migration on dev/staging first
4. Deploy to production after validation

## Benefits of New Format

1. **Multiple Contacts:** Clients can have multiple phones/emails
2. **Type Classification:** Distinguish mobile, home, work, personal
3. **Flexible UI:** Display all contacts or just primary
4. **Better UX:** Add/edit/remove contacts easily
5. **Future-Proof:** Can add more fields (e.g., is_verified, preferred)

## Rollback Plan

If issues arise:

1. **Frontend:** Components gracefully fall back to legacy fields
2. **Backend:** Legacy fields still populated and returned
3. **Data:** Original data preserved in legacy columns
4. **Risk:** Very low - both systems work simultaneously

## Testing Checklist

- [ ] Display clients with multiple phones/emails in client details page
- [ ] Edit client contacts using PhoneEmailEditor component
- [ ] Verify backward compatibility with clients having only legacy data
- [ ] Test GlobalClientSearch displays contacts correctly
- [ ] Test marketing email campaigns use correct email
- [ ] Test commercial applications prefill correctly
- [ ] Verify API responses include both phones/emails and primary_phone/primary_email

## Timeline

- **Week 1 (Current):** ✅ Backend migration complete, components created
- **Week 2:** Update 6 frontend files to use new components/properties
- **Week 3:** Testing and validation
- **Week 4:** Deploy to production
- **Month 2:** Monitor for issues, confirm migration successful
- **Month 3:** Drop legacy columns via Alembic migration

## Notes

- **Backward Compatible:** Both old and new systems work simultaneously
- **No Breaking Changes:** All existing code continues to function
- **Gradual Migration:** Update frontend files one at a time
- **Low Risk:** Fallback to legacy fields always available
- **Data Safe:** Original data preserved during entire transition

## Quick Reference

**Check if client has contacts:**

```javascript
// JavaScript/Vue
const hasPhone = client.phones?.length > 0 || client.phone;
const hasEmail = client.emails?.length > 0 || client.email;
```

**Get primary contact:**

```javascript
// Option 1: Use backend helper property (preferred)
const phone = client.primary_phone || client.phone || "N/A";
const email = client.primary_email || client.email || "N/A";

// Option 2: Manual extraction
const phone = client.phones?.[0]?.number || client.phone || "N/A";
const email = client.emails?.[0]?.email || client.email || "N/A";
```

**Save contacts:**

```javascript
// Save with JSON format
await api.put(`/clients/${code}`, {
  ...clientData,
  phones: [{ type: "mobile", number: "555-1234" }],
  emails: [{ type: "primary", email: "test@example.com" }],
});
```
