# Commercial Application Table Name Updates

## Overview

The commercial application template system tables were renamed with the `commapp_` prefix for better organization and clarity.

## Model Name Changes

| Old Model Name               | New Model Name            | Table Name                                |
| ---------------------------- | ------------------------- | ----------------------------------------- |
| `SectionLibrary`             | `WizardStep`              | `commapp_wizard_steps`                    |
| `ApplicationComponent`       | `FormComponent`           | `commapp_form_components`                 |
| `ComponentSection`           | `StepComponents`          | `commapp_step_components`                 |
| `CommercialDocumentTemplate` | `CommAppDocumentTemplate` | `commapp_document_templates`              |
| `ApplicationType`            | `ApplicationType`         | `commapp_application_types` _(unchanged)_ |
| `CoverageType`               | `CoverageType`            | `commapp_coverage_types` _(unchanged)_    |

## Column Name Changes in StepComponents

The junction table `StepComponents` uses fully qualified column names:

- `wizard_step_id` (not `step_id`)
- `form_component_id` (not `component_id`)

The import script handles both old and new column names for backward compatibility.

## Export/Import Scripts Updated

### Export Script: `export_commercial_templates.py`

**Changes:**

- Updated model imports to use new class names
- Updated all query references (`WizardStep.query`, `FormComponent.query`, etc.)
- Changed output filenames:
  - `section_library.json` → `wizard_steps.json`
  - `application_components.json` → `form_components.json`
  - `component_sections.json` → `step_components.json`
  - `commercial_document_templates.json` → `commapp_document_templates.json`
- Updated manifest file list
- Updated docstring and comments

### Import Script: `import_commercial_templates.py`

**Changes:**

- Updated model imports to use new class names
- Renamed functions:
  - `import_section_library()` → `import_wizard_steps()`
  - `import_application_components()` → `import_form_components()`
  - `import_component_sections()` → `import_step_components()`
  - `import_commercial_document_templates()` → `import_commapp_document_templates()`
- Updated all model references in queries
- Changed input filenames to match new export names
- Updated parameter names (e.g., `section_id_map` → `step_id_map`)
- Updated docstring and comments

## Usage

### Export Data

```bash
python scripts/migration/export_commercial_templates.py [output_dir]
```

Default output: `scripts/migration/exports/`

### Import Data

```bash
# Preview what will be imported
python scripts/migration/import_commercial_templates.py --dry-run

# Import with skip existing (default)
python scripts/migration/import_commercial_templates.py

# Force overwrite existing records
python scripts/migration/import_commercial_templates.py --force
```

## Migration Notes

1. **Backward Compatibility**: Old JSON files with the old filenames will NOT work with the updated import script. You must re-export using the new export script.

2. **ID Mapping**: Both scripts maintain ID mappings to handle foreign key relationships correctly when IDs change during import.

3. **Import Order**: The import script respects foreign key dependencies:
   - Templates (no dependencies)
   - Wizard Steps (no dependencies)
   - Form Components (no dependencies)
   - Step-Component links (depends on steps and components)
   - Application types (depends on templates)
   - Coverage types (no dependencies)

4. **File Operations**: The scripts only handle database metadata. Template files (.docx) must be manually copied to `instance/document_templates/`.

## Testing Export/Import

```bash
# 1. Export from development
cd "d:\Insurance Client Management"
python scripts/migration/export_commercial_templates.py scripts/migration/test_exports

# 2. Verify exported files
ls scripts/migration/test_exports/

# Expected files:
# - wizard_steps.json
# - form_components.json
# - step_components.json
# - application_types.json
# - coverage_types.json
# - commapp_document_templates.json
# - manifest.json

# 3. Test import in dry-run mode
python scripts/migration/import_commercial_templates.py scripts/migration/test_exports --dry-run

# 4. If dry-run looks good, do actual import
python scripts/migration/import_commercial_templates.py scripts/migration/test_exports
```

## Verification Queries

After import, verify the data:

```sql
-- Check wizard steps
SELECT id, code, name FROM commapp_wizard_steps ORDER BY order_priority;

-- Check form components
SELECT id, code, name FROM commapp_form_components;

-- Check step-component links
SELECT sc.id, ws.name as step_name, fc.name as component_name
FROM commapp_step_components sc
JOIN commapp_wizard_steps ws ON sc.step_id = ws.id
JOIN commapp_form_components fc ON sc.component_id = fc.id;

-- Check templates
SELECT id, name, file_path FROM commapp_document_templates;
```

## Related Files

- **Models**: `models.py` (contains all model definitions)
- **Frontend**: `frontend-new/src/views/admin/template-management/`
  - `ApplicationBuilder.vue`
  - `VisualBuilder.vue`
- **API**: `app/api/template_management.py`
- **Memory Bank**: `memory-bank/TEMPLATE_SYSTEM_SUMMARY.md`

---

**Last Updated**: January 2025  
**Author**: GitHub Copilot  
**Status**: ✅ Migration Scripts Updated and Verified
