"""
Import commercial application template data into production database.

Imports:
- SectionLibrary (sections)
- ApplicationComponent (components)
- ComponentSection (section-component links)
- ApplicationType (application types)
- CommercialDocumentTemplate (Word templates)
- CoverageType (coverage types)

Usage:
    python scripts/migration/import_commercial_templates.py [input_dir]
    
    Default input: scripts/migration/exports/

Options:
    --dry-run    : Show what would be imported without making changes
    --skip-existing : Skip records that already exist (by code/name)
    --force      : Overwrite existing records
"""

import os
import sys
import json
from pathlib import Path
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, '/app')

from app import create_app
from app.extensions import db
from models import (
    SectionLibrary, 
    ApplicationComponent, 
    ComponentSection, 
    ApplicationType,
    CommercialDocumentTemplate,
    CoverageType
)


def import_section_library(data, skip_existing=True, dry_run=False):
    """Import SectionLibrary records and return ID mapping."""
    print("\nImporting SectionLibrary...")
    added = 0
    skipped = 0
    updated = 0
    id_mapping = {}  # old_id -> new_id
    
    for item in data:
        old_id = item.get('id')
        existing = SectionLibrary.query.filter_by(code=item['code']).first()
        
        if existing:
            # Track ID mapping for existing records
            if old_id:
                id_mapping[old_id] = existing.id
            
            if skip_existing:
                print(f"  ⊘ Skipping existing section: {item['code']} (ID: {old_id} → {existing.id})")
                skipped += 1
                # Still need to continue to next item, but ID is mapped
                continue
            else:
                # Update existing
                for key, value in item.items():
                    if key != 'id':  # Don't update ID
                        setattr(existing, key, value)
                existing.updated_at = datetime.utcnow()
                print(f"  ↻ Updating section: {item['code']} (ID: {old_id} → {existing.id})")
                updated += 1
                # ID mapping already captured above
        else:
            # Create new
            # Remove id if present (let DB auto-generate)
            item_copy = {k: v for k, v in item.items() if k != 'id'}
            section = SectionLibrary(**item_copy)
            if not dry_run:
                db.session.add(section)
                db.session.flush()  # Get the new ID
                if old_id:
                    id_mapping[old_id] = section.id
            print(f"  + Adding section: {item['code']} (ID: {old_id} → new)")
            added += 1
    
    if not dry_run:
        db.session.commit()
    
    print(f"  ✓ Added: {added}, Updated: {updated}, Skipped: {skipped}")
    print(f"  ✓ ID mappings created: {len(id_mapping)}")
    return added, updated, skipped, id_mapping


def import_application_components(data, skip_existing=True, dry_run=False):
    """Import ApplicationComponent records and return ID mapping."""
    print("\nImporting ApplicationComponent...")
    added = 0
    skipped = 0
    updated = 0
    id_mapping = {}  # old_id -> new_id
    
    for item in data:
        old_id = item.get('id')
        existing = ApplicationComponent.query.filter_by(code=item['code']).first()
        
        if existing:
            # Track ID mapping for existing records
            if old_id:
                id_mapping[old_id] = existing.id
            
            if skip_existing:
                print(f"  ⊘ Skipping existing component: {item['code']} (ID: {old_id} → {existing.id})")
                skipped += 1
                # Still need to continue to next item, but ID is mapped
                continue
            else:
                for key, value in item.items():
                    if key != 'id':
                        setattr(existing, key, value)
                existing.updated_at = datetime.utcnow()
                print(f"  ↻ Updating component: {item['code']} (ID: {old_id} → {existing.id})")
                updated += 1
                # ID mapping already captured above
        else:
            item_copy = {k: v for k, v in item.items() if k != 'id'}
            component = ApplicationComponent(**item_copy)
            if not dry_run:
                db.session.add(component)
                db.session.flush()  # Get the new ID
                if old_id:
                    id_mapping[old_id] = component.id
            print(f"  + Adding component: {item['code']} (ID: {old_id} → new)")
            added += 1
    
    if not dry_run:
        db.session.commit()
    
    print(f"  ✓ Added: {added}, Updated: {updated}, Skipped: {skipped}")
    print(f"  ✓ ID mappings created: {len(id_mapping)}")
    return added, updated, skipped, id_mapping


def import_component_sections(data, component_id_map, section_id_map, skip_existing=True, dry_run=False):
    """Import ComponentSection links using ID mappings."""
    print("\nImporting ComponentSection links...")
    added = 0
    skipped = 0
    errors = 0
    
    for item in data:
        old_component_id = item['component_id']
        old_section_id = item['section_id']
        
        # Map old IDs to new IDs
        new_component_id = component_id_map.get(old_component_id)
        new_section_id = section_id_map.get(old_section_id)
        
        if not new_component_id:
            print(f"  ✗ Error: Cannot map component_id {old_component_id} (not found)")
            errors += 1
            continue
        
        if not new_section_id:
            print(f"  ✗ Error: Cannot map section_id {old_section_id} (not found)")
            errors += 1
            continue
        
        # Check if link already exists
        existing = ComponentSection.query.filter_by(
            component_id=new_component_id,
            section_id=new_section_id
        ).first()
        
        if existing:
            print(f"  ⊘ Skipping existing link: component {old_component_id}→{new_component_id} × section {old_section_id}→{new_section_id}")
            skipped += 1
            continue
        
        item_copy = {k: v for k, v in item.items() if k not in ['id', 'component_id', 'section_id']}
        item_copy['component_id'] = new_component_id
        item_copy['section_id'] = new_section_id
        
        link = ComponentSection(**item_copy)
        if not dry_run:
            db.session.add(link)
        print(f"  + Adding link: component {old_component_id}→{new_component_id} × section {old_section_id}→{new_section_id}")
        added += 1
    
    if not dry_run:
        db.session.commit()
    
    print(f"  ✓ Added: {added}, Skipped: {skipped}, Errors: {errors}")
    return added, skipped


def import_application_types(data, template_id_map, skip_existing=True, dry_run=False):
    """Import ApplicationType records using template ID mapping."""
    print("\nImporting ApplicationType...")
    added = 0
    skipped = 0
    updated = 0
    
    for item in data:
        # Map template_id if present
        old_template_id = item.get('template_id')
        if old_template_id:
            new_template_id = template_id_map.get(old_template_id)
            if new_template_id:
                item['template_id'] = new_template_id
                print(f"  → Mapped template_id {old_template_id} → {new_template_id}")
            elif skip_existing:
                # Template doesn't exist, set to NULL
                print(f"  ⚠ Warning: Template ID {old_template_id} not found, setting to NULL")
                item['template_id'] = None
        
        existing = ApplicationType.query.filter_by(code=item['code']).first()
        
        if existing:
            if skip_existing:
                print(f"  ⊘ Skipping existing application type: {item['code']}")
                skipped += 1
                continue
            else:
                for key, value in item.items():
                    if key != 'id':
                        setattr(existing, key, value)
                existing.updated_at = datetime.utcnow()
                print(f"  ↻ Updating application type: {item['code']}")
                updated += 1
        else:
            item_copy = {k: v for k, v in item.items() if k != 'id'}
            app_type = ApplicationType(**item_copy)
            if not dry_run:
                db.session.add(app_type)
            print(f"  + Adding application type: {item['code']}")
            added += 1
    
    if not dry_run:
        db.session.commit()
    
    print(f"  ✓ Added: {added}, Updated: {updated}, Skipped: {skipped}")
    return added, updated, skipped


def import_coverage_types(data, skip_existing=True, dry_run=False):
    """Import CoverageType records."""
    print("\nImporting CoverageType...")
    added = 0
    skipped = 0
    updated = 0
    
    for item in data:
        existing = CoverageType.query.filter_by(code=item['code']).first()
        
        if existing:
            if skip_existing:
                print(f"  ⊘ Skipping existing coverage type: {item['code']}")
                skipped += 1
                continue
            else:
                for key, value in item.items():
                    if key != 'id':
                        setattr(existing, key, value)
                print(f"  ↻ Updating coverage type: {item['code']}")
                updated += 1
        else:
            item_copy = {k: v for k, v in item.items() if k != 'id'}
            coverage = CoverageType(**item_copy)
            if not dry_run:
                db.session.add(coverage)
            print(f"  + Adding coverage type: {item['code']}")
            added += 1
    
    if not dry_run:
        db.session.commit()
    
    print(f"  ✓ Added: {added}, Updated: {updated}, Skipped: {skipped}")
    return added, updated, skipped


def import_commercial_document_templates(data, skip_existing=True, dry_run=False):
    """Import CommercialDocumentTemplate records (metadata only)."""
    print("\nImporting CommercialDocumentTemplate metadata...")
    added = 0
    skipped = 0
    updated = 0
    warnings = []
    id_mapping = {}  # old_id -> new_id
    
    for item in data:
        old_id = item.get('id')
        existing = CommercialDocumentTemplate.query.filter_by(name=item['name']).first()
        
        # Check if file exists
        file_path = item.get('file_path', '')
        if file_path and not os.path.exists(file_path):
            warnings.append(f"⚠ Warning: Template file not found: {file_path}")
        
        if existing:
            # Track ID mapping for existing records
            if old_id:
                id_mapping[old_id] = existing.id
            
            if skip_existing:
                print(f"  ⊘ Skipping existing template: {item['name']} (ID: {old_id} → {existing.id})")
                skipped += 1
                continue
            else:
                for key, value in item.items():
                    if key != 'id':
                        setattr(existing, key, value)
                existing.updated_at = datetime.utcnow()
                print(f"  ↻ Updating template: {item['name']} (ID: {old_id} → {existing.id})")
                updated += 1
                # ID mapping already captured above
        else:
            item_copy = {k: v for k, v in item.items() if k != 'id'}
            template = CommercialDocumentTemplate(**item_copy)
            if not dry_run:
                db.session.add(template)
                db.session.flush()  # Get the new ID
                if old_id:
                    id_mapping[old_id] = template.id
            print(f"  + Adding template: {item['name']} (ID: {old_id} → new)")
            added += 1
    
    if not dry_run:
        db.session.commit()
    
    print(f"  ✓ Added: {added}, Updated: {updated}, Skipped: {skipped}")
    
    if warnings:
        print("\n  Warnings:")
        for warning in warnings:
            print(f"    {warning}")
    
    print(f"  ✓ ID mappings created: {len(id_mapping)}")
    return added, updated, skipped, id_mapping


def import_data(input_dir, skip_existing=True, dry_run=False):
    """Import all commercial template data from JSON files."""
    
    input_path = Path(input_dir)
    
    if not input_path.exists():
        print(f"✗ Error: Input directory not found: {input_path.absolute()}")
        return False
    
    print(f"\n=== Importing Commercial Template Data ===")
    print(f"Input directory: {input_path.absolute()}")
    print(f"Skip existing: {skip_existing}")
    print(f"Dry run: {dry_run}\n")
    
    if dry_run:
        print("🔍 DRY RUN MODE - No changes will be made\n")
    
    # Load manifest
    manifest_path = input_path / 'manifest.json'
    if manifest_path.exists():
        with open(manifest_path, 'r') as f:
            manifest = json.load(f)
        print(f"Manifest:")
        print(f"  Export date: {manifest.get('export_date')}")
        print(f"  Source DB: {manifest.get('database_url')}")
        print(f"  Records: {manifest.get('stats')}")
        print()
    
    stats = {}
    section_id_map = {}
    component_id_map = {}
    template_id_map = {}
    
    # Import in correct order (respecting foreign keys)
    
    # 1. Templates (no dependencies)
    file_path = input_path / 'commercial_document_templates.json'
    if file_path.exists():
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        result = import_commercial_document_templates(data, skip_existing, dry_run)
        stats['templates'] = {'added': result[0], 'updated': result[1], 'skipped': result[2]}
        template_id_map = result[3]  # Get ID mapping
    if file_path.exists():
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        result = import_commercial_document_templates(data, skip_existing, dry_run)
        stats['templates'] = {'added': result[0], 'updated': result[1], 'skipped': result[2]}
    
    # 2. Sections (no dependencies)
    file_path = input_path / 'section_library.json'
    if file_path.exists():
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        result = import_section_library(data, skip_existing, dry_run)
        stats['sections'] = {'added': result[0], 'updated': result[1], 'skipped': result[2]}
        section_id_map = result[3]  # Get ID mapping
    
    # 3. Components (no dependencies on sections yet)
    file_path = input_path / 'application_components.json'
    if file_path.exists():
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        result = import_application_components(data, skip_existing, dry_run)
        stats['components'] = {'added': result[0], 'updated': result[1], 'skipped': result[2]}
        component_id_map = result[3]  # Get ID mapping
    
    # 4. Component-Section links (depends on sections and components)
    file_path = input_path / 'component_sections.json'
    if file_path.exists():
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        result = import_component_sections(data, component_id_map, section_id_map, skip_existing, dry_run)
        stats['component_sections'] = {'added': result[0], 'skipped': result[1]}
    
    # 5. Application types (depends on templates and components)
    file_path = input_path / 'application_types.json'
    if file_path.exists():
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        result = import_application_types(data, template_id_map, skip_existing, dry_run)
        stats['application_types'] = {'added': result[0], 'updated': result[1], 'skipped': result[2]}
    
    # 6. Coverage types (no dependencies)
    file_path = input_path / 'coverage_types.json'
    if file_path.exists():
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        result = import_coverage_types(data, skip_existing, dry_run)
        stats['coverage_types'] = {'added': result[0], 'updated': result[1], 'skipped': result[2]}
    
    print("\n=== Import Summary ===")
    for key, counts in stats.items():
        print(f"  {key}:")
        for action, count in counts.items():
            print(f"    {action}: {count}")
    
    if dry_run:
        print(f"\n🔍 DRY RUN COMPLETE - No changes were made")
        print(f"   Run without --dry-run to apply changes")
    else:
        print(f"\n✓ Import complete!")
    
    print(f"\nℹ️  Don't forget to:")
    print(f"   1. Manually copy template files (.docx) to production instance/document_templates/")
    print(f"   2. Verify template file paths in CommercialDocumentTemplate table")
    print(f"   3. Test the wizard in production UI")
    
    return True


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Import commercial template data')
    parser.add_argument('input_dir', nargs='?', default='scripts/migration/exports',
                        help='Input directory containing JSON files (default: scripts/migration/exports)')
    parser.add_argument('--dry-run', action='store_true',
                        help='Show what would be imported without making changes')
    parser.add_argument('--skip-existing', action='store_true', default=True,
                        help='Skip records that already exist (default: True)')
    parser.add_argument('--force', action='store_true',
                        help='Overwrite existing records')
    
    args = parser.parse_args()
    
    skip_existing = not args.force  # If force, don't skip existing
    
    app = create_app()
    
    with app.app_context():
        try:
            success = import_data(args.input_dir, skip_existing=skip_existing, dry_run=args.dry_run)
            sys.exit(0 if success else 1)
        except Exception as e:
            print(f"\n✗ Import failed: {e}")
            import traceback
            traceback.print_exc()
            sys.exit(1)
