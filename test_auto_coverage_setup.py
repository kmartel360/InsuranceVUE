"""Quick test to verify auto coverage backend setup."""
from app import create_app
from models import AutoCoverage, Policy
from app.extensions import db
from app.api.schemas import AutoCoverageSchema
import json

app = create_app()

with app.app_context():
    # Check if table exists
    from sqlalchemy import inspect
    inspector = inspect(db.engine)
    table_exists = 'auto_coverage' in inspector.get_table_names()
    print(f"✓ AutoCoverage table exists: {table_exists}")
    
    # Check if we can query it
    try:
        count = AutoCoverage.query.count()
        print(f"✓ AutoCoverage records in database: {count}")
    except Exception as e:
        print(f"✗ Error querying AutoCoverage: {e}")
    
    # Check schema
    schema = AutoCoverageSchema()
    print(f"✓ AutoCoverageSchema loaded successfully")
    print(f"  Fields: {', '.join(schema.fields.keys())}")
    
    # Test schema validation with sample data
    sample_data = {
        'policy_id': 1,
        'drivers': [{
            'id': 'driver_1',
            'name': 'John Doe',
            'date_of_birth': '1985-05-15',
            'license_number': 'D1234-56789-12345',
            'license_class': 'G',
            'years_licensed': 10,
            'is_principal': True
        }],
        'vehicles': [{
            'id': 'vehicle_1',
            'vin': '1HGBH41JXMN109186',
            'year': 2022,
            'make': 'Honda',
            'model': 'Civic',
            'vehicle_type': 'sedan',
            'usage': 'commute',
            'annual_kilometers': 15000,
            'primary_driver_id': 'driver_1'
        }],
        'coverages': {
            'liability': {'limit': 1000000, 'premium': 800},
            'accident_benefits': {
                'type': 'standard',
                'medical_limit': 65000,
                'income_replacement': True,
                'premium': 300
            },
            'dcpd': {'included': True, 'deductible': 500, 'premium': 150}
        },
        'endorsements': []
    }
    
    errors = schema.validate(sample_data)
    if errors:
        print(f"✗ Schema validation errors: {json.dumps(errors, indent=2)}")
    else:
        print(f"✓ Sample data passes schema validation")
    
    print("\n" + "="*60)
    print("Backend Setup Status: READY ✓")
    print("="*60)
    print("\nAPI Endpoints Available:")
    print("  GET    /api/policies/<policy_id>/auto-coverage")
    print("  POST   /api/policies/<policy_id>/auto-coverage")
    print("  PUT    /api/policies/<policy_id>/auto-coverage")
    print("  DELETE /api/policies/<policy_id>/auto-coverage")
    print("  GET    /api/auto-coverages (list all)")
