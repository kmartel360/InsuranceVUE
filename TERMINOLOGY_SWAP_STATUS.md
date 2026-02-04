# Terminology Swap Implementation Status

## Completed ✅

### Backend Models (models.py)
- ✅ `ComponentLibrary` → `SectionLibrary` (table: section_library)
- ✅ `ApplicationSection` → `ApplicationComponent` (table: application_components)  
- ✅ `SectionComponent` → `ComponentSection` (table: component_sections)
- ✅ Updated all field references in ApplicationType, CommercialApplication, CoverageType

### Backend Files Updated by Script
- ✅ app/api/schemas.py - All schema classes renamed
- ✅ app/api/template_management.py - All model references updated
- ✅ app/services/section_processor.py - Model references updated
- ✅ scripts/seed_modular_system.py - Seed data updated
- ✅ scripts/test_phase1_schemas.py - Test imports updated
- ✅ scripts/test_phase2_services.py - Test imports updated
- ✅ scripts/verify_phase1.py - Verification script updated

### Database Migration
- ✅ Created migration file: migrations/versions/rename_components_sections.py

### Design Documentation
- ✅ Updated MODULAR_DOCUMENT_SYSTEM_DESIGN.md with correct terminology

## Remaining Work 🔧

### Database
1. Run the migration to actually rename tables and columns:
   ```bash
   flask db upgrade
   ```

2. Update seed data values (the data inside the JSON fields like enabled_sections → enabled_components)

### Backend API Endpoints
The rename script updated model references, but API endpoint URLS need manual verification:
- `/template-management/components` should serve ApplicationComponent (wizard steps)
- `/template-management/section-library` should serve SectionLibrary (form sections)
- Check app/api/template_management.py routes are correct

### Frontend
1. **Service Layer** (templateManagementService.js):
   - Already uses `/components` and `/sections` endpoints
   - Verify comments match new terminology

2. **Admin Pages** - Need to swap files or rename them:
   - Current `components.vue` → Should be `sections.vue` (manages section library)
   - Current `sections.vue` → Should be `components.vue` (manages wizard components)
   
   OR update their content to match correct terminology

3. **Router** (routes.js):
   - Verify routes point to correct pages with correct terminology

4. **Dashboard** (index.vue):
   - Update card titles and navigation to match new terminology

## Testing Checklist

After completing remaining work:

- [ ] Run migration successfully
- [ ] Backend: Can create/edit SectionLibrary items
- [ ] Backend: Can create/edit ApplicationComponent items
- [ ] Backend: Can link sections to components
- [ ] Frontend: Section library page loads and works
- [ ] Frontend: Component manager page loads and works
- [ ] Frontend: Can create application type and select components
- [ ] End-to-end: Create section → Link to component → Add to app type → Generate document

## Quick Reference

**NEW CORRECT TERMINOLOGY:**

```
Application Type
  └─ Components (Wizard Steps)
      ├─ Business Information (component/step)
      ├─ Operations (component/step)
      └─ Coverage (component/step)
          └─ Sections (Reusable Form Pieces)
              ├─ Revenue Table (section)
              ├─ Address Form (section)
              └─ Coverage Selector (section)
```

**Database Tables:**
- `application_types` - Top level configurations
- `application_components` - Wizard steps (Business Info, Operations, etc.)
- `section_library` - Reusable form sections (Revenue Table, Address Form, etc.)
- `component_sections` - Junction table linking components to sections
- `commercial_applications` - Actual application instances

**API Endpoints:**
- `/api/template-management/components` - Wizard components (steps)
- `/api/template-management/section-library` - Reusable sections
- `/api/template-management/application-types` - Application type configs
