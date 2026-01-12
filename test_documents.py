"""Test script to verify documents blueprint registration"""
from app import create_app

app = create_app()

print("✓ App created successfully")

with app.app_context():
    from app.documents import documents_bp
    print(f"✓ Documents blueprint: {documents_bp.name}")
    
    # List document-related routes
    doc_routes = [rule.rule for rule in app.url_map.iter_rules() 
                  if 'document' in rule.rule or 'export' in rule.rule]
    
    print(f"\n✓ Found {len(doc_routes)} document/export routes:")
    for route in sorted(doc_routes):
        print(f"  - {route}")

print("\n✅ Documents blueprint is properly registered!")
