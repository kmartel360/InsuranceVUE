#!/usr/bin/env python3
"""
Rename script to update all code references from old to new terminology.

Old → New:
- ComponentLibrary → SectionLibrary
- ApplicationSection → ApplicationComponent  
- SectionComponent → ComponentSection
- component_library (table) → section_library
- application_sections (table) → application_components
- section_components (table) → component_sections
"""

import os
import re
from pathlib import Path

# Define replacements
REPLACEMENTS = [
    # Class names
    ('ComponentLibrary', 'SectionLibrary'),
    ('ApplicationSection', 'ApplicationComponent'),
    ('SectionComponent', 'ComponentSection'),
    
    # Schema names
    ('ComponentLibrarySchema', 'SectionLibrarySchema'),
    ('ApplicationSectionSchema', 'ApplicationComponentSchema'),
    ('SectionComponentSchema', 'ComponentSectionSchema'),
    ('ComponentLibraryListSchema', 'SectionLibraryListSchema'),
    ('ApplicationSectionListSchema', 'ApplicationComponentListSchema'),
    
    # Variable/field names (lowercase)
    ('component_library', 'section_library'),
    ('application_sections', 'application_components'),
    ('section_components', 'component_sections'),
    ('component_type', 'section_type'),
    ('used_in_sections', 'used_in_components'),
    ('depends_on_sections', 'depends_on_components'),
    ('component_ids', 'section_ids'),
    ('component_order', 'section_order'),
    ('enabled_sections', 'enabled_components'),
    ('required_sections', 'required_components'),
    ('optional_sections', 'optional_components'),
    
    # API endpoint patterns (need careful handling)
    ('/components', '/sections'),  # component library becomes section library  
    ('/sections', '/components'),  # application sections become application components
]

def rename_in_file(file_path):
    """Apply replacements to a single file."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        original_content = content
        modified = False
        
        for old, new in REPLACEMENTS:
            if old in content:
                content = content.replace(old, new)
                modified = True
        
        if modified and content != original_content:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            print(f"✓ Updated: {file_path}")
            return True
        return False
    except Exception as e:
        print(f"✗ Error processing {file_path}: {e}")
        return False

def main():
    """Run renaming across all Python files."""
    base_dir = Path(__file__).parent.parent
    
    # Files to update
    targets = [
        base_dir / 'app' / 'api' / 'schemas.py',
        base_dir / 'app' / 'api' / 'template_management.py',
        base_dir / 'app' / 'services' / 'template_engine.py',
        base_dir / 'app' / 'services' / 'section_processor.py',
        base_dir / 'scripts' / 'seed_modular_system.py',
        base_dir / 'scripts' / 'test_phase1_schemas.py',
        base_dir / 'scripts' / 'test_phase2_services.py',
        base_dir / 'scripts' / 'verify_phase1.py',
    ]
    
    updated_count = 0
    for target in targets:
        if target.exists():
            if rename_in_file(target):
                updated_count += 1
        else:
            print(f"⚠ File not found: {target}")
    
    print(f"\n✓ Updated {updated_count} files")
    print("\nIMPORTANT: Run the database migration next:")
    print("  flask db upgrade")

if __name__ == '__main__':
    main()
