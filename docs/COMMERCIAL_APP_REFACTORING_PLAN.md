# Commercial Application System - Comprehensive Refactoring Plan

**Date**: February 6, 2026  
**Status**: Planning Phase  
**Goal**: Clean up naming conventions, add table prefixes, maintain all functionality

---

## Current State Issues

### Naming Confusion

- `ApplicationComponent` sounds like a component but is actually a wizard step
- `SectionLibrary` unclear purpose - actually holds reusable form components
- `ComponentSection` - junction table with unclear naming
- No table prefixes - commercial app tables mixed with other tables
- Frontend/backend field name mismatches

### Current Table Structure

```
section_library              → Reusable form sections (56 records)
application_components       → Wizard steps (8 records)
component_sections          → Links steps to sections (37 records)
application_types           → Application configurations (1 record)
commercial_document_templates → Word templates (1 record)
coverage_types              → Insurance coverage definitions
```

---

## Target State

### New Naming Convention

| Current Name                 | New Model Name     | New Table Name               | Purpose                              |
| ---------------------------- | ------------------ | ---------------------------- | ------------------------------------ |
| `SectionLibrary`             | `FormComponent`    | `commapp_form_components`    | Reusable form sections with fields   |
| `ApplicationComponent`       | `WizardStep`       | `commapp_wizard_steps`       | Steps in application wizard          |
| `ComponentSection`           | `StepComponents`   | `commapp_step_components`    | Links steps to their form components |
| `ApplicationType`            | `ApplicationType`  | `commapp_application_types`  | Application configurations           |
| `CommercialDocumentTemplate` | `DocumentTemplate` | `commapp_document_templates` | Word template files                  |
| `CoverageType`               | `CoverageType`     | `commapp_coverage_types`     | Insurance coverage types             |

### Field Name Standardization

**ApplicationType fields** (all consistent now):

- `enabled_components` → List of WizardStep IDs
- `required_components` → Required WizardStep IDs
- `optional_components` → Optional WizardStep IDs
- `available_coverages` → Coverage codes
- `default_coverages` → Default coverage codes
- `step_order` → Display order array
- `wizard_config` → UI configuration

---

## Migration Strategy

### Phase 1: Database Migration (PostgreSQL)

Create Alembic migration to rename tables and maintain data integrity.

**Migration Steps**:

```sql
-- 1. Rename tables (cascading renames foreign keys automatically)
ALTER TABLE section_library RENAME TO commapp_form_components;
ALTER TABLE application_components RENAME TO commapp_wizard_steps;
ALTER TABLE component_sections RENAME TO commapp_step_components;
ALTER TABLE application_types RENAME TO commapp_application_types;
ALTER TABLE commercial_document_templates RENAME TO commapp_document_templates;
ALTER TABLE coverage_types RENAME TO commapp_coverage_types;

-- 2. Rename foreign key columns for clarity
ALTER TABLE commapp_step_components
  RENAME COLUMN component_id TO wizard_step_id;

ALTER TABLE commapp_step_components
  RENAME COLUMN section_id TO form_component_id;

ALTER TABLE commapp_application_types
  RENAME COLUMN enabled_components TO enabled_step_ids;

-- Note: enabled_step_ids contains wizard_step IDs (not form_component IDs)

-- 3. Update sequences
ALTER SEQUENCE section_library_id_seq RENAME TO commapp_form_components_id_seq;
ALTER SEQUENCE application_components_id_seq RENAME TO commapp_wizard_steps_id_seq;
ALTER SEQUENCE component_sections_id_seq RENAME TO commapp_step_components_id_seq;
ALTER SEQUENCE application_types_id_seq RENAME TO commapp_application_types_id_seq;
ALTER SEQUENCE commercial_document_templates_id_seq RENAME TO commapp_document_templates_id_seq;
ALTER SEQUENCE coverage_types_id_seq RENAME TO commapp_coverage_types_id_seq;

-- 4. Update indexes (they'll auto-rename but verify)
-- Alembic will handle this automatically

-- 5. Update foreign key constraint names
ALTER TABLE commapp_step_components
  DROP CONSTRAINT IF EXISTS component_sections_component_id_fkey,
  DROP CONSTRAINT IF EXISTS component_sections_section_id_fkey,
  ADD CONSTRAINT commapp_step_components_wizard_step_id_fkey
    FOREIGN KEY (wizard_step_id) REFERENCES commapp_wizard_steps(id) ON DELETE CASCADE,
  ADD CONSTRAINT commapp_step_components_form_component_id_fkey
    FOREIGN KEY (form_component_id) REFERENCES commapp_form_components(id) ON DELETE CASCADE;

ALTER TABLE commapp_application_types
  DROP CONSTRAINT IF EXISTS application_types_template_id_fkey,
  ADD CONSTRAINT commapp_application_types_template_id_fkey
    FOREIGN KEY (template_id) REFERENCES commapp_document_templates(id) ON DELETE SET NULL;
```

### Phase 2: Python Models (models.py)

Update model classes and table names.

**Files to Update**:

- `models.py` - Rename classes, update `__tablename__`, update relationships

**Changes**:

```python
# OLD → NEW
class SectionLibrary → class FormComponent
    __tablename__ = 'commapp_form_components'

class ApplicationComponent → class WizardStep
    __tablename__ = 'commapp_wizard_steps'

class ComponentSection → class StepComponents
    __tablename__ = 'commapp_step_components'
    component_id → wizard_step_id
    section_id → form_component_id

class ApplicationType → class ApplicationType (keep name)
    __tablename__ = 'commapp_application_types'
    enabled_components → enabled_step_ids

class CommercialDocumentTemplate → class DocumentTemplate
    __tablename__ = 'commapp_document_templates'

class CoverageType → class CoverageType (keep name)
    __tablename__ = 'commapp_coverage_types'
```

### Phase 3: API Schemas (app/api/schemas.py)

Update schema classes to match new model names.

**Changes**:

```python
# Rename schema classes
SectionLibrarySchema → FormComponentSchema
ApplicationComponentSchema → WizardStepSchema
ComponentSectionSchema → StepComponentsSchema
CommercialDocumentTemplateSchema → DocumentTemplateSchema

# Update field references in methods
get_section_details() → get_step_details()
  - Update query to use WizardStep model
  - Update field name enabled_components → enabled_step_ids

# Update nested field references
template = fields.Nested('DocumentTemplateSchema')
components = fields.Nested('WizardStepSchema')
form_components = fields.Nested('FormComponentSchema')
```

### Phase 4: API Endpoints (app/api/template_management.py)

Update imports and model references.

**Changes**:

- Import statements: Use new model names
- Query references: `models.WizardStep.query...`
- Schema instantiation: `WizardStepSchema()`
- Route responses: Update serialization

**Endpoints to Update**:

- `/sections` → `/form-components` (optional URL change)
- `/components` → `/wizard-steps` (optional URL change)
- All internal model references

### Phase 5: Frontend Services

Update API calls and data structures.

**Files**:

- `frontend-new/src/services/templateManagementService.js`

**Changes**:

- Update endpoint URLs if changed
- Update field names in request/response handling
- Ensure `enabled_step_ids` is sent correctly

### Phase 6: Frontend Components

Update component prop names and data handling.

**Files**:

- `ApplicationWizard.vue`
- `ApplicationBuilder.vue`
- `DynamicStep.vue`
- All admin template management views

**Changes**:

- Update variable names for clarity
- Update API response handling
- Update documentation/comments

### Phase 7: Migration Scripts

Update the commercial template migration scripts.

**Files**:

- `scripts/migration/export_commercial_templates.py`
- `scripts/migration/import_commercial_templates.py`

**Changes**:

- Update model imports
- Update table name references
- Test export/import with new names

---

## Implementation Order

### Step 1: Create Alembic Migration ✅ READY TO CREATE

```bash
cd "D:\Insurance Client Management"
python -m flask db revision -m "rename_commercial_app_tables_with_prefix"
# Edit the generated migration file
python -m flask db upgrade  # Run on development
```

### Step 2: Update Python Models ⏸ AFTER MIGRATION

- Update `models.py` with all new class names and table names
- Update relationship definitions
- Clear `__pycache__` directories

### Step 3: Update Schemas ⏸ AFTER MODELS

- Update `app/api/schemas.py`
- Update all schema classes
- Update method names and field references

### Step 4: Update API Endpoints ⏸ AFTER SCHEMAS

- Update `app/api/template_management.py`
- Update all imports and model references
- Test all endpoints

### Step 5: Update Frontend ⏸ AFTER API

- Update service layer
- Update components
- Rebuild frontend
- Test UI flows

### Step 6: Update Documentation ⏸ FINAL

- Update memory-bank docs
- Update README files
- Update migration scripts
- Update API documentation

---

## Testing Checklist

### Database Level

- [ ] All tables renamed correctly
- [ ] Foreign keys working
- [ ] Indexes present
- [ ] Sequences renamed
- [ ] Existing data intact (count records before/after)

### Backend Level

- [ ] Models import without errors
- [ ] Schemas serialize correctly
- [ ] API endpoints return valid data
- [ ] Foreign key relationships work
- [ ] Queries execute successfully

### Frontend Level

- [ ] Application list loads
- [ ] Can create new application type
- [ ] Can edit existing application type
- [ ] Wizard steps display correctly
- [ ] Form components render
- [ ] Can save application data

### Integration Testing

- [ ] Export script works with new names
- [ ] Import script works with new names
- [ ] Document generation still works
- [ ] Coverage schedule extraction works
- [ ] All admin pages functional

### Production Deployment

- [ ] Backup production database
- [ ] Run migration on production
- [ ] Deploy updated backend code
- [ ] Deploy updated frontend build
- [ ] Verify production functionality
- [ ] Monitor for errors

---

## Rollback Plan

If issues occur:

1. **Database**: Alembic downgrade

   ```bash
   python -m flask db downgrade -1
   ```

2. **Code**: Git revert

   ```bash
   git revert <commit-hash>
   ```

3. **Quick Fix**: Restore from backup
   ```bash
   # PostgreSQL restore
   pg_restore -d insurance_db backup.dump
   ```

---

## File Manifest

### Files to Create

- `migrations/versions/XXXX_rename_commercial_app_tables_with_prefix.py`

### Files to Modify

- `models.py` - Model class names and table names
- `app/api/schemas.py` - Schema class names
- `app/api/template_management.py` - Model references
- `frontend-new/src/services/templateManagementService.js` - API calls
- `frontend-new/src/views/admin/template-management/*.vue` - Components
- `scripts/migration/*.py` - Migration scripts

### Files to Review

- All memory-bank documentation
- README files
- API documentation
- Integration test files

---

## Timeline Estimate

- **Migration Creation**: 30 minutes
- **Model Updates**: 1 hour
- **Schema Updates**: 1 hour
- **API Updates**: 1 hour
- **Frontend Updates**: 2 hours
- **Testing**: 2 hours
- **Documentation**: 1 hour
- **Total**: ~8-10 hours

---

## Risk Assessment

**Low Risk**:

- Table renames (PostgreSQL handles well)
- Sequence renames
- Model class renames

**Medium Risk**:

- Foreign key column renames (need careful migration)
- Frontend field name changes (need thorough testing)

**High Risk**:

- Production deployment (needs backup and rollback plan)
- Data integrity during migration

**Mitigation**:

- Test thoroughly in development
- Backup before production migration
- Have rollback plan ready
- Deploy during low-traffic window

---

## Benefits After Refactoring

1. ✅ **Clear Naming**: `commapp_` prefix groups all related tables
2. ✅ **Intuitive Models**: `WizardStep`, `FormComponent` clearly describe purpose
3. ✅ **Consistent Fields**: All `enabled_step_ids`, `form_component_id` names match purpose
4. ✅ **Better Maintainability**: New developers understand system faster
5. ✅ **Easier Debugging**: Clear table/model names in stack traces
6. ✅ **Documentation**: System self-documents with clear names

---

## Next Steps

1. **Review this plan** - Confirm naming choices
2. **Create migration** - Generate Alembic migration file
3. **Test in development** - Run migration, verify data
4. **Update models** - Change Python code
5. **Test endpoints** - Verify API works
6. **Update frontend** - Change service calls
7. **Full testing** - End-to-end verification
8. **Deploy to production** - With backup and rollback plan

---

**Ready to proceed?** Start with Step 1: Create the Alembic migration.
