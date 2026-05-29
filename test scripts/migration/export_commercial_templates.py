"""
Export commercial application template data from development database.

Exports:
- WizardStep (wizard steps)
- FormComponent (form components)
- StepComponents (step-component links)
- ApplicationType (application types)
- CommAppDocumentTemplate (Word templates)
- CoverageType (coverage types)

Usage:
    python scripts/migration/export_commercial_templates.py [output_dir]
    
    Default output: scripts/migration/exports/
"""

import os
import sys
import json
from pathlib import Path
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from app import create_app
from app.extensions import db
from models import (
    WizardStep, 
    FormComponent, 
    StepComponents, 
    ApplicationType,
    CommAppDocumentTemplate,
    CoverageType
)


def serialize_model(instance, exclude_fields=None):
    """Convert SQLAlchemy model to dict for JSON export."""
    if exclude_fields is None:
        exclude_fields = []
    
    data = {}
    for column in instance.__table__.columns:
        if column.name in exclude_fields:
            continue
            
        value = getattr(instance, column.name)
        
        # Handle datetime serialization
        if isinstance(value, datetime):
            value = value.isoformat()
        
        data[column.name] = value
    
    return data


def export_data(output_dir):
    """Export all commercial template data to JSON files."""
    
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    print(f"\n=== Exporting Commercial Template Data ===")
    print(f"Output directory: {output_path.absolute()}\n")
    
    # Track export stats
    stats = {}
    
    # 1. Export WizardStep
    print("Exporting WizardStep...")
    sections = WizardStep.query.order_by(WizardStep.id).all()
    sections_data = [serialize_model(s, exclude_fields=['created_at', 'updated_at']) for s in sections]
    
    with open(output_path / 'wizard_steps.json', 'w', encoding='utf-8') as f:
        json.dump(sections_data, f, indent=2, ensure_ascii=False)
    stats['sections'] = len(sections_data)
    print(f"  ✓ Exported {len(sections_data)} sections")
    
    # 2. Export FormComponent
    print("Exporting FormComponent...")
    components = FormComponent.query.order_by(FormComponent.id).all()
    components_data = [serialize_model(c, exclude_fields=['created_at', 'updated_at']) for c in components]
    
    with open(output_path / 'form_components.json', 'w', encoding='utf-8') as f:
        json.dump(components_data, f, indent=2, ensure_ascii=False)
    stats['components'] = len(components_data)
    print(f"  ✓ Exported {len(components_data)} components")
    
    # 3. Export StepComponents (links)
    print("Exporting StepComponents links...")
    links = StepComponents.query.order_by(StepComponents.wizard_step_id, StepComponents.form_component_id).all()
    links_data = [serialize_model(link) for link in links]
    
    with open(output_path / 'step_components.json', 'w', encoding='utf-8') as f:
        json.dump(links_data, f, indent=2, ensure_ascii=False)
    stats['component_sections'] = len(links_data)
    print(f"  ✓ Exported {len(links_data)} component-section links")
    
    # 4. Export ApplicationType
    print("Exporting ApplicationType...")
    app_types = ApplicationType.query.order_by(ApplicationType.id).all()
    app_types_data = [serialize_model(at, exclude_fields=['created_at', 'updated_at']) for at in app_types]
    
    with open(output_path / 'application_types.json', 'w', encoding='utf-8') as f:
        json.dump(app_types_data, f, indent=2, ensure_ascii=False)
    stats['application_types'] = len(app_types_data)
    print(f"  ✓ Exported {len(app_types_data)} application types")
    
    # 5. Export CoverageType
    print("Exporting CoverageType...")
    coverages = CoverageType.query.order_by(CoverageType.id).all()
    coverages_data = [serialize_model(c, exclude_fields=['created_at']) for c in coverages]
    
    with open(output_path / 'coverage_types.json', 'w', encoding='utf-8') as f:
        json.dump(coverages_data, f, indent=2, ensure_ascii=False)
    stats['coverage_types'] = len(coverages_data)
    print(f"  ✓ Exported {len(coverages_data)} coverage types")
    
    # 6. Export CommAppDocumentTemplate (metadata only - not the actual files)
    print("Exporting CommAppDocumentTemplate metadata...")
    templates = CommAppDocumentTemplate.query.order_by(CommAppDocumentTemplate.id).all()
    templates_data = [serialize_model(t, exclude_fields=['created_at', 'updated_at']) for t in templates]
    
    with open(output_path / 'commapp_document_templates.json', 'w', encoding='utf-8') as f:
        json.dump(templates_data, f, indent=2, ensure_ascii=False)
    stats['templates'] = len(templates_data)
    print(f"  ✓ Exported {len(templates_data)} document templates (metadata)")
    
    # 7. Create manifest file
    manifest = {
        'export_date': datetime.utcnow().isoformat(),
        'database_url': app.config.get('SQLALCHEMY_DATABASE_URI', '').replace(os.path.expanduser('~'), '~'),
        'stats': stats,
        'files': [
            'wizard_steps.json',
            'form_components.json',
            'step_components.json',
            'application_types.json',
            'coverage_types.json',
            'commapp_document_templates.json'
        ],
        'notes': [
            'Template files (.docx) must be manually copied to production instance/document_templates/',
            'Import order: templates → sections → components → component_sections → application_types → coverages'
        ]
    }
    
    with open(output_path / 'manifest.json', 'w', encoding='utf-8') as f:
        json.dump(manifest, f, indent=2)
    
    print("\n=== Export Summary ===")
    for key, count in stats.items():
        print(f"  {key}: {count} records")
    
    print(f"\n✓ Export complete! Files saved to: {output_path.absolute()}")
    print(f"\nℹ️  Next steps:")
    print(f"   1. Review the exported JSON files")
    print(f"   2. Copy instance/document_templates/*.docx files to production")
    print(f"   3. Run import script on production: python scripts/migration/import_commercial_templates.py")
    
    return stats


if __name__ == "__main__":
    app = create_app()
    
    with app.app_context():
        # Get output directory from command line or use default
        output_dir = sys.argv[1] if len(sys.argv) > 1 else 'scripts/migration/exports'
        
        try:
            stats = export_data(output_dir)
        except Exception as e:
            print(f"\n✗ Export failed: {e}")
            import traceback
            traceback.print_exc()
            sys.exit(1)
