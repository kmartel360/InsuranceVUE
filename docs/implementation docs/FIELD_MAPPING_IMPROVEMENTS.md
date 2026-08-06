# Field Mapping Dialog Improvements

## Changes Made

### 1. Fixed Field Mappings JSON Parsing

**Problem**: Field mappings were stored as JSON strings in the database but the dialog was treating them as objects, causing loading errors.

**Solution**: Added proper JSON parsing with type checking:

```javascript
let mappings = { database_fields: [], custom_fields: [], extracted_variables: [] };
if (templateData.field_mappings) {
  try {
    mappings =
      typeof templateData.field_mappings === "string"
        ? JSON.parse(templateData.field_mappings)
        : templateData.field_mappings;
  } catch (e) {
    console.error("Failed to parse field mappings:", e);
  }
}
```

### 2. Unmapped Variables Display

**Problem**: Users couldn't see which variables from their template still needed to be mapped.

**Solution**: Added prominent alert showing unmapped variables:

- Displays count of unmapped variables
- Shows each variable as a chip
- Provides quick-map functionality (click X on chip to add mapping)
- Updates dynamically as variables are mapped

### 3. Enhanced Logging

Added comprehensive console logging to debug save issues:

- Logs template ID and field counts before save
- Shows full mappings JSON being sent
- Logs success/error messages
- Helps diagnose API communication issues

### 4. Quick Map Feature

**New Feature**: Click the X icon on any unmapped variable chip to:

- Automatically add it to database fields list
- Pre-populate the variable name
- Remove it from unmapped variables
- Makes mapping process faster and more intuitive

### 5. Icon Standardization

Changed all MDI icons to Remix icons:

- `mdi-close` → `ri-close-line`
- `mdi-file-document` → `ri-file-text-line`
- `mdi-database` → `ri-database-2-line`
- `mdi-pencil` → `ri-pencil-line`
- `mdi-plus` → `ri-add-line`
- `mdi-delete` → `ri-delete-bin-line`

## Testing Instructions

### Test 1: Field Mapping Persistence

1. Upload a template with variables (e.g., AVIVA PAC FORM.docx)
2. Open Field Mapping dialog
3. Check that unmapped variables are shown
4. Map at least one variable to a database field
5. Save the mappings
6. Check browser console for save logs
7. Close and reopen the dialog
8. **Expected**: Mappings should still be there

### Test 2: Quick Map Feature

1. Open Field Mapping dialog for template with unmapped variables
2. Click the X icon on an unmapped variable chip
3. **Expected**: Variable appears in database fields list with name pre-filled
4. Select table and field
5. Save
6. **Expected**: Variable no longer in unmapped list

### Test 3: JSON Parsing

1. Check database for existing field_mappings:
   ```sql
   SELECT id, name, field_mappings FROM document_templates WHERE id=1;
   ```
2. Open dialog
3. **Expected**: No errors in console
4. **Expected**: Existing mappings display correctly

## Debugging

If mappings still don't save, check:

1. **Browser Console**: Look for "Saving field mappings:" log
   - Should show the full mappings object being sent

2. **Flask Terminal**: Look for "UPDATE FIELD MAPPINGS" logs
   - Should show received data
   - Should show database field count
   - Should show version increment

3. **Database**: Query after save

   ```sql
   SELECT field_mappings FROM document_templates WHERE id=1;
   ```
   - Should show database_fields array populated

4. **Network Tab**: Check API call
   - POST to `/api/document-templates/{id}/field-mappings`
   - Should return 200 with updated data

## Known Issues

### Issue: Mappings Save But Don't Display

**Symptoms**:

- Console shows successful save
- Database has empty database_fields array
- Unmapped variables still populated

**Possible Causes**:

1. Frontend not sending data correctly (check browser console log)
2. Backend not receiving data (check Flask logs)
3. Backend not saving to database (check SQL after commit)
4. Validation failing silently (check for error responses)

**Debug Steps**:

1. Add mapping for "client_name"
2. Before clicking Save, open browser console
3. Click Save and check console output
4. Look for: "Saving field mappings: { ... databaseFieldsCount: 1 ... }"
5. Check Flask terminal for: "Received data: {'database_fields': [...]}"
6. Query database immediately after

### Issue: Dialog Doesn't Refresh After Save

**Symptoms**: Save succeeds but need to close/reopen to see changes

**Workaround**: Close and reopen dialog after save

**Future Fix**: Add auto-refresh after successful save

## Future Enhancements

### Wizard Mode

User requested: "can we maybe have a wizard run through document template creation?"

**Proposed Flow**:

1. **Step 1: Upload** - Upload .docx and extract variables
2. **Step 2: Categorize** - For each variable, choose type:
   - Database Field (auto-populate)
   - Custom Field (manual entry)
   - System Field (dates, etc.)
   - Ignore
3. **Step 3: Settings** - Name, category, description
4. **Step 4: Test** - Preview with sample data

**Implementation**:

- Create TemplateCreationWizard.vue
- Use Vuetify VStepper component
- Integrate existing APIs
- Provide visual feedback at each step

### Smart Field Suggestions

Analyze variable names and suggest likely database mappings:

- `client_name` → client.first_name + client.last_name
- `policy_number` → policy.policy_number
- `effective_date` → policy.effective_date
- etc.

### Validation Preview

Before saving, show:

- Which variables will auto-populate
- Which variables need manual entry
- Sample output with test data

## Related Files

- `frontend-new/src/components/FieldMappingDialog.vue` - Dialog component
- `frontend-new/src/services/templateApi.js` - API client
- `app/api/template.py` - Backend endpoint
- `app/utils/template_service.py` - Field resolution logic
- `memory-bank/UI_STANDARDS.md` - Icon standards
