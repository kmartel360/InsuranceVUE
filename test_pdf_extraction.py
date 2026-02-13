"""Test PDF extraction with Blake Petel - test.pdf"""

from app.services.pdf_extractor import InsurancePDFExtractor
import json

pdf_path = 'docs/Blake Petel - test.pdf'

print("=" * 80)
print("Testing PDF Extraction")
print("=" * 80)

try:
    extractor = InsurancePDFExtractor(pdf_path)
    
    # Extract text
    print("\n1. Extracting text from PDF...")
    text = extractor.extract_text()
    print(f"   ✓ Extracted {len(text)} characters from {len(extractor.pages_text)} page(s)")
    
    # Show first 500 chars of text
    print("\n2. First 500 characters of extracted text:")
    print("-" * 80)
    print(text[:500])
    print("-" * 80)
    
    # Extract all data
    print("\n3. Extracting structured data...")
    data = extractor.extract_all()
    
    print(f"\n   ✓ Found {len(data.get('drivers', []))} driver(s)")
    print(f"   ✓ Found {len(data.get('vehicles', []))} vehicle(s)")
    
    # Show results
    print("\n4. Extracted Data (JSON):")
    print("=" * 80)
    print(json.dumps(data, indent=2, default=str))
    print("=" * 80)
    
    # Detailed breakdown
    print("\n5. Detailed Breakdown:")
    print("-" * 80)
    
    if data.get('drivers'):
        print("\nDRIVERS:")
        for driver in data['drivers']:
            print(f"  • {driver.get('name', 'Unknown')}")
            print(f"    - Principal: {driver.get('is_principal', False)}")
            if 'date_of_birth' in driver:
                print(f"    - DOB: {driver['date_of_birth']}")
            if 'license_number' in driver:
                print(f"    - License: {driver['license_number']}")
    
    if data.get('vehicles'):
        print("\nVEHICLES:")
        for vehicle in data['vehicles']:
            print(f"  • {vehicle.get('year', '')} {vehicle.get('make', '')} {vehicle.get('model', '')}")
            print(f"    - VIN: {vehicle.get('vin', 'N/A')}")
            
            if vehicle.get('physical_damage_coverages'):
                print(f"    - Physical Damage Coverages: {len(vehicle['physical_damage_coverages'])}")
                for cov in vehicle['physical_damage_coverages']:
                    print(f"      • {cov.get('name')}: ${cov.get('deductible', 'N/A')} deductible")
            
            if vehicle.get('liability'):
                print(f"    - Liability Limit: ${vehicle['liability'].get('limit', 'N/A'):,}")
            
            if vehicle.get('endorsements'):
                print(f"    - Endorsements: {len(vehicle['endorsements'])}")
                for end in vehicle['endorsements'][:3]:  # Show first 3
                    print(f"      • {end.get('opcf_code', 'N/A')}: {end.get('name', 'N/A')}")
    
    print("\n" + "=" * 80)
    print("Extraction complete!")
    print("=" * 80)

except Exception as e:
    print(f"\n❌ Error: {e}")
    import traceback
    traceback.print_exc()
