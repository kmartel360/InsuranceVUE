# Scripts Directory

This directory contains development, testing, and maintenance scripts that are not part of the core application.

**⚠️ This directory is excluded from version control (.gitignore)**

## Directory Structure

### `/database`

Database-related scripts for initialization, verification, and maintenance:

- `check_db_tables.py` - Verify database table structure
- `check_data.py` - Validate database data
- `check_schema.py` - Check database schema
- `check_all_sequences.py` - Verify PostgreSQL sequences
- `check_contacts_table.py` - Verify contacts table
- `check_postgres_migration.py` - Check PostgreSQL migration status
- `drop_all_tables.py` - Drop all database tables (⚠️ DESTRUCTIVE)
- `drop_data.py` - Drop all data (⚠️ DESTRUCTIVE)
- `init_db.sql` - Database initialization SQL
- `init_postgres.py` - Initialize PostgreSQL database
- `reinit_sqlite.py` - Reinitialize SQLite database
- `recover_database.py` - Database recovery utilities
- `verify_data.py` - Data verification scripts
- `show_storage_paths.py` - Display storage paths

### `/migration`

Migration scripts for database schema changes and data imports:

- `add_category_type.py` - Add category type field
- `add_columns.py` - Add columns to tables
- `fix_columns.py` - Fix column definitions
- `fix_contacts_sequence.py` - Fix contacts sequence
- `fix_sequences.py` - Fix all sequences
- `fix_migration_heads.py` - Fix migration head conflicts
- `fix_postgres_direct.py` - Direct PostgreSQL fixes
- `fix_postgres_migrations.sql` - SQL migration fixes
- `fix_document_paths.py` - Fix document storage paths
- `fix_statement_month_format.py` - Fix statement month format
- `generate_postgres_sql.py` - Generate PostgreSQL DDL
- `import_data.py` - Import data from various sources
- `import_postgres_data.ps1` - PowerShell script to import PostgreSQL data
- `import_postgres_data.sql` - SQL import script
- `import_postgres_to_sqlite.py` - Import PostgreSQL data to SQLite
- `migrate_data.py` - General data migration utilities
- `migrate_templates.py` - Migrate document templates
- `migrate_templates_fixed.py` - Fixed template migration (Unicode-free)
- `init_template_settings.py` - Initialize template system settings
- `insert_email_templates_postgres.sql` - Insert email templates
- `postgres_data.sql` - PostgreSQL data dump
- `postgres_schema.sql` - PostgreSQL schema DDL

### `/testing`

Testing and verification scripts:

- `audit_backend_auth.py` - Audit backend authentication
- `audit_frontend_auth.py` - Audit frontend authentication
- `test_certificate_refactoring.py` - Test certificate generation
- `test_document_api.py` - Test document API endpoints
- `test_document_service.py` - Test document service
- `test_phase2.py` - Phase 2 implementation tests
- `test_settings_caching.py` - Test settings caching
- `test_system_settings.py` - Test system settings
- `test_system_settings_api.py` - Test settings API
- `test_template_generation.py` - Test template generation
- `test_user_management_api.py` - Test user management API
- `verify_document_system.py` - Verify document system
- `verify_system_settings_db.py` - Verify settings in database
- `verify_templates.py` - Verify template system

### `/utilities`

General utility scripts:

- `check_doc_path.py` - Check document paths
- `check_password_hash.py` - Verify password hashes
- `check_statement_month_type.py` - Check statement month types
- `check_unassigned.py` - Find unassigned records
- `copy_budget_2026_to_2025.py` - Copy budget data between years
- `create_stepper.py` - Create stepper components
- `reset_production_password.py` - Reset production passwords
- `update_expired_policies.py` - Update expired policies
- `update_password.py` - Update user passwords
- `verify_password.py` - Verify password functionality
- `backup.json` - Database backup
- `data_backup.json` - Data backup file
- `auth_test_output.txt` - Authentication test output

### `/docs`

Historical documentation and implementation summaries:

- `auth_audit_plan.py` - Authentication audit plan
- `AUTH_AUDIT_SUMMARY.md` - Authentication audit summary
- `CERTIFICATE_SETUP.md` - Certificate setup guide
- `CONFIGURATION_MANAGEMENT_PLAN.md` - Configuration management plan
- `DEPLOYMENT.md` - Deployment documentation
- `DEPLOYMENT_CHECKLIST.md` - Deployment checklist
- `DEPLOYMENT_PLAN_FINAL.md` - Final deployment plan
- `DOCUMENTS_IMPLEMENTATION.md` - Document system implementation
- `DOCUMENT_MANAGEMENT_PLAN.md` - Document management plan
- `FRONTEND_BUILD.md` - Frontend build documentation
- `PHASE2_IMPLEMENTATION_SUMMARY.md` - Phase 2 summary
- `PHASE3_IMPLEMENTATION_SUMMARY.md` - Phase 3 summary
- `PHASE4_IMPLEMENTATION_SUMMARY.md` - Phase 4 summary
- `PHASE_2_SUMMARY.md` - Phase 2 summary (alternate)
- `PHASE_3_SUMMARY.md` - Phase 3 summary (alternate)
- `PHASE_4_USER_MANAGEMENT_SUMMARY.md` - Phase 4 user management summary
- `PRODUCTION_MIGRATION.md` - Production migration guide
- `QUICK_DEPLOY.md` - Quick deployment guide
- `TAX_PROFILE_IMPLEMENTATION.md` - Tax profile implementation
- `TEMPLATE_SYSTEM_MIGRATION.md` - Template system migration
- `TEMPLATE_SYSTEM_TODO.md` - Template system TODO
- `TESTING_GUIDE.md` - Testing guide
- `UNRAID_DEPLOYMENT.md` - Unraid deployment guide

### `/capture_contract_examples.py`

Contract example capture utility

## Usage Notes

- **⚠️ Warning**: Many scripts in the `database` and `migration` directories can modify or delete data. Use with caution!
- Scripts are intended for development and maintenance purposes only
- Production environments should not run these scripts without proper testing
- Always backup your database before running migration or fix scripts

## Environment Setup

Most scripts require the virtual environment to be activated:

```bash
.\.venv\Scripts\Activate.ps1  # Windows PowerShell
source .venv/bin/activate      # Linux/Mac
```

Some scripts may require additional configuration or environment variables.
