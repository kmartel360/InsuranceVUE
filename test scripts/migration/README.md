# Commercial Application Template Migration Guide

## Overview

This guide explains how to migrate your commercial application template data (sections, components, applications, etc.) from development to production.

## What Gets Migrated

The migration scripts handle these database tables:

1. **SectionLibrary** - Reusable form sections
2. **ApplicationComponent** - Wizard step components
3. **ComponentSection** - Links between components and sections
4. **ApplicationType** - Application type definitions
5. **CoverageType** - Coverage type definitions
6. **CommercialDocumentTemplate** - Word template metadata

## What Needs Manual Migration

- **Word template files** (`.docx`) in `instance/document_templates/`
- User data (clients, policies, etc.) - use separate backup/restore process

---

## Migration Steps

### Step 1: Export from Development

On your **development** machine:

```bash
# Activate your Python environment
& "D:\Insurance Client Management\.venv\Scripts\Activate.ps1"

# Run the export script
python scripts/migration/export_commercial_templates.py

# Output will be in: scripts/migration/exports/
```

**What this does:**

- Exports all template data to JSON files
- Creates a manifest with export metadata
- Does NOT export actual Word files (you'll copy those separately)

**Output files:**

```
scripts/migration/exports/
├── manifest.json                           # Export metadata
├── section_library.json                    # Form sections
├── application_components.json             # Wizard components
├── component_sections.json                 # Component-section links
├── application_types.json                  # Application types
├── coverage_types.json                     # Coverage types
└── commercial_document_templates.json      # Template metadata
```

### Step 2: Copy Files to Production

Transfer these files to your production server:

1. **JSON exports folder:**

   ```
   scripts/migration/exports/  →  [production]/scripts/migration/exports/
   ```

2. **Word template files:**

   ```
   instance/document_templates/*.docx  →  [production]/instance/document_templates/
   ```

   Specifically:
   - `APPLICATION - Contractors (With Business Location) TEMPLATE.docx`
   - `APPLICATION - Contractors (No Business Location).docx`
   - `APPLICATION - Business & Professional Services.docx`

3. **Any custom document templates** you've created in the Visual Builder

### Step 3: Import into Production

On your **production** server:

```bash
# Activate your Python environment
source venv/bin/activate  # Linux/Mac
# or
& "venv\Scripts\Activate.ps1"  # Windows

# First, run in DRY RUN mode to see what would be imported
python scripts/migration/import_commercial_templates.py --dry-run

# If everything looks good, run the actual import
python scripts/migration/import_commercial_templates.py

# Or specify custom input directory
python scripts/migration/import_commercial_templates.py /path/to/exports
```

**Import Options:**

- `--dry-run` - Show what would be imported without making changes (recommended first)
- `--skip-existing` - Skip records that already exist (default behavior)
- `--force` - Overwrite existing records with imported data

### Step 4: Verify in Production

1. **Check database:**

   ```bash
   # Count imported records
   python -c "
   from app import create_app, db
   from models import SectionLibrary, ApplicationComponent, ApplicationType

   app = create_app()
   with app.app_context():
       print(f'Sections: {SectionLibrary.query.count()}')
       print(f'Components: {ApplicationComponent.query.count()}')
       print(f'Application Types: {ApplicationType.query.count()}')
   "
   ```

2. **Test in UI:**
   - Navigate to Template Management → Application Builder
   - Verify all application types are listed
   - Create a test commercial application
   - Verify the wizard shows all steps correctly
   - Test the Visual Builder for sections/components

3. **Check template files:**
   - Navigate to Template Management → Document Templates
   - Verify Word templates are listed and accessible

---

## Troubleshooting

### Issue: "File not found" for template files

**Cause:** Template .docx files weren't copied to production

**Solution:**

```bash
# Copy template files from dev to production
scp -r instance/document_templates/*.docx user@production:/path/to/app/instance/document_templates/
```

### Issue: "Foreign key constraint" errors

**Cause:** Import order is wrong or related records are missing

**Solution:** The import script handles this automatically, but if you manually import:

1. Templates first (no dependencies)
2. Sections (no dependencies)
3. Components (no dependencies)
4. Component-Section links (needs sections & components)
5. Application types (needs templates & components)
6. Coverage types (no dependencies)

### Issue: IDs don't match between dev and production

**Cause:** Production already has some records, so auto-increment IDs are different

**Solution:** This is expected and OK. The scripts use `code` fields (not IDs) to match records. Just ensure all related records are imported together.

### Issue: Duplicate records

**Cause:** Import was run multiple times without `--skip-existing`

**Solution:**

```bash
# Re-import with skip-existing (default)
python scripts/migration/import_commercial_templates.py --skip-existing

# Or manually clean up duplicates in database
```

---

## Alternative Migration Methods

### Method A: PostgreSQL pg_dump (PostgreSQL only)

If both dev and production use PostgreSQL, you can use native pg_dump:

```bash
# Export specific tables from dev
pg_dump -h localhost -U your_user -d insurance_db \
  -t section_library \
  -t application_components \
  -t component_sections \
  -t application_types \
  -t coverage_types \
  -t commercial_document_templates \
  --data-only --column-inserts \
  -f migration_data.sql

# Import into production
psql -h production-host -U your_user -d insurance_db -f migration_data.sql
```

**Pros:** Native PostgreSQL, efficient, handles large datasets
**Cons:** PostgreSQL-only, IDs must not conflict, requires direct database access

### Method A2: Full Schema + Data Dump (PostgreSQL)

For a complete migration including table structure:

```bash
# Export schema + data for specific tables
pg_dump -h localhost -U your_user -d insurance_db \
  -t section_library \
  -t application_components \
  -t component_sections \
  -t application_types \
  -t coverage_types \
  -t commercial_document_templates \
  --column-inserts \
  -f migration_full.sql
```

**Pros:** Includes table structure, complete backup
**Cons:** May conflict with existing schema on production

### Method B: Database Seeding Scripts

Run your existing seed scripts on production:

```bash
python scripts/seed_commercial_wizard.py
python scripts/seed_modular_system.py
```

**Pros:** Reproducible, version-controlled
**Cons:** Overwrites any customizations made in dev UI

### Method C: Manual Re-creation

Use the Visual Builder UI to manually recreate sections/components.

**Pros:** Full control, validates data
**Cons:** Time-consuming, error-prone for large setups

---

## Recommended Approach

For most use cases, use the **Export/Import scripts** (Steps 1-4 above) because:

✅ Database-agnostic (works with PostgreSQL, MySQL, SQLite)
✅ Reviewable JSON files
✅ Idempotent (safe to run multiple times)
✅ Selective (only migrates template data, not user data)
✅ Handles foreign keys automatically
✅ Provides dry-run mode for safety
✅ Works even if dev and production use different databases

**Alternative:** If both dev and production use PostgreSQL and you're comfortable with SQL, `pg_dump` is faster for large datasets.

---

## Production Deployment Checklist

- [ ] Backup production database before import
- [ ] Export data from development (`export_commercial_templates.py`)
- [ ] Review exported JSON files in `scripts/migration/exports/`
- [ ] Copy JSON exports to production server
- [ ] Copy Word template files to production `instance/document_templates/`
- [ ] Run import with `--dry-run` first
- [ ] Run actual import (`import_commercial_templates.py`)
- [ ] Verify record counts match
- [ ] Test wizard in production UI
- [ ] Test document generation
- [ ] Monitor logs for errors

---

## Maintenance

### Keeping Dev and Production in Sync

**After making template changes in development:**

1. Export from dev: `python scripts/migration/export_commercial_templates.py`
2. Copy exports to production
3. Import to production: `python scripts/migration/import_commercial_templates.py --force`

**Schedule:** Run after major template changes, before each release

### Automated Sync (Optional)

Create a scheduled task to export/backup dev data:

```bash
# Add to crontab (Linux) or Task Scheduler (Windows)
# Daily backup of template data
0 2 * * * cd /path/to/app && python scripts/migration/export_commercial_templates.py scripts/migration/exports/$(date +\%Y\%m\%d)
```

---

## Support

If you encounter issues:

1. Check the error messages in the terminal output
2. Review the manifest.json to see what was exported
3. Use `--dry-run` mode to preview changes
4. Check file paths in the CommercialDocumentTemplate table
5. Verify all Word template files exist on production

For database-specific issues, check the Flask logs and SQLAlchemy errors.
