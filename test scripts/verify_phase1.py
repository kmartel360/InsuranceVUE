"""Verify Phase 1 Modular System Data"""
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import create_app
from models import *

app = create_app()

with app.app_context():
    print("\n" + "="*60)
    print("PHASE 1 VERIFICATION - Database Records")
    print("="*60)
    
    # Count records
    print(f"\n📄 Templates: {CommercialDocumentTemplate.query.count()}")
    print(f"🧩 Components: {SectionLibrary.query.count()}")
    print(f"📋 Sections: {ApplicationComponent.query.count()}")
    print(f"🛡️  Coverages: {CoverageType.query.count()}")
    print(f"📱 App Types: {ApplicationType.query.count()}")
    print(f"🔗 Section-Component Links: {ComponentSection.query.count()}")
    
    # Show application types with their sections
    print("\n" + "="*60)
    print("APPLICATION TYPES")
    print("="*60)
    for app_type in ApplicationType.query.all():
        print(f"\n{app_type.name} ({app_type.code})")
        print(f"  Template: {app_type.template.name}")
        print(f"  Sections: {len(app_type.enabled_components)}")
        for section_code in app_type.enabled_components:
            section = ApplicationComponent.query.filter_by(code=section_code).first()
            if section:
                print(f"    ✓ {section.name}")
    
    # Show component reusability
    print("\n" + "="*60)
    print("COMPONENT REUSABILITY")
    print("="*60)
    addr = SectionLibrary.query.filter_by(code='address_form').first()
    if addr:
        links = ComponentSection.query.filter_by(component_id=addr.id).all()
        print(f"\n{addr.name} ({addr.code})")
        print(f"  Reused in {len(links)} sections:")
        for link in links:
            section = ApplicationComponent.query.get(link.section_id)
            print(f"    → {section.name} (position {link.order_position})")
    
    # Show section composition
    print("\n" + "="*60)
    print("SECTION COMPOSITION")
    print("="*60)
    for section in ApplicationComponent.query.order_by(ApplicationComponent.order_priority).all():
        links = ComponentSection.query.filter_by(section_id=section.id).order_by(ComponentSection.order_position).all()
        print(f"\n{section.name} ({section.code})")
        print(f"  Priority: {section.order_priority}")
        print(f"  Components: {len(links)}")
        for link in links:
            component = SectionLibrary.query.get(link.component_id)
            req = "required" if link.is_required else "optional"
            print(f"    {link.order_position}. {component.name} ({req})")
    
    print("\n" + "="*60)
    print("✓ PHASE 1 DATA VERIFICATION COMPLETE")
    print("="*60 + "\n")
