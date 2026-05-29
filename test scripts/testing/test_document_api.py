"""Test document API endpoints"""
from run import app
from app.extensions import db
from models import Client, DocumentCategory
from io import BytesIO
import json

app.app_context().push()

print("=" * 60)
print("TESTING DOCUMENT API ENDPOINTS")
print("=" * 60)

# Test 1: Get document categories
print("\n1. Testing GET /api/document-categories")
with app.test_client() as client:
    response = client.get('/api/document-categories')
    print(f"   Status: {response.status_code}")
    if response.status_code == 200:
        data = response.get_json()
        print(f"   ✓ Found {data['total']} categories")
        print(f"   First 3: {[c['name'] for c in data['data'][:3]]}")
    else:
        print(f"   ✗ Error: {response.get_json()}")

# Test 2: Get a test client
print("\n2. Finding test client...")
test_client = Client.query.first()
if not test_client:
    print("   ✗ No clients in database. Please add a client first.")
else:
    print(f"   ✓ Using client: {test_client.customer_code} - {test_client.name}")
    
    # Test 3: Upload a document
    print(f"\n3. Testing POST /api/clients/{test_client.customer_code}/documents")
    with app.test_client() as client:
        # Create a fake PDF file
        fake_file_content = b"This is a test PDF content for testing document upload"
        
        # Get LICENSE category
        license_cat = DocumentCategory.query.filter_by(name='LICENSE').first()
        
        response = client.post(
            f'/api/clients/{test_client.customer_code}/documents',
            data={
                'file': (BytesIO(fake_file_content), 'test_document.pdf'),
                'document_category_id': str(license_cat.id),
                'notes': 'Test upload from API test script'
            },
            content_type='multipart/form-data'
        )
        
        print(f"   Status: {response.status_code}")
        if response.status_code == 201:
            data = response.get_json()
            print(f"   ✓ Document uploaded successfully!")
            print(f"   Document ID: {data['document']['id']}")
            print(f"   Filename: {data['document']['filename']}")
            print(f"   Download URL: {data['download_url']}")
            
            doc_id = data['document']['id']
            
            # Test 4: Get documents for client
            print(f"\n4. Testing GET /api/clients/{test_client.customer_code}/documents")
            response = client.get(f'/api/clients/{test_client.customer_code}/documents')
            print(f"   Status: {response.status_code}")
            if response.status_code == 200:
                data = response.get_json()
                print(f"   ✓ Found {data['total']} documents for client")
            
            # Test 5: Get specific document
            print(f"\n5. Testing GET /api/documents/{doc_id}")
            response = client.get(f'/api/documents/{doc_id}')
            print(f"   Status: {response.status_code}")
            if response.status_code == 200:
                print(f"   ✓ Got document metadata")
            
            # Test 6: Download document
            print(f"\n6. Testing GET /api/documents/{doc_id}/download")
            response = client.get(f'/api/documents/{doc_id}/download')
            print(f"   Status: {response.status_code}")
            if response.status_code == 200:
                print(f"   ✓ Downloaded file ({len(response.data)} bytes)")
            
            # Test 7: Update document
            print(f"\n7. Testing PUT /api/documents/{doc_id}")
            response = client.put(
                f'/api/documents/{doc_id}',
                data=json.dumps({'notes': 'Updated notes from test'}),
                content_type='application/json'
            )
            print(f"   Status: {response.status_code}")
            if response.status_code == 200:
                print(f"   ✓ Document updated")
            
            # Test 8: Delete document
            print(f"\n8. Testing DELETE /api/documents/{doc_id}")
            response = client.delete(f'/api/documents/{doc_id}')
            print(f"   Status: {response.status_code}")
            if response.status_code == 200:
                print(f"   ✓ Document deleted")
            else:
                print(f"   ✗ Error: {response.get_json()}")
        else:
            print(f"   ✗ Upload failed: {response.get_json()}")

print("\n" + "=" * 60)
print("API TESTING COMPLETE")
print("=" * 60)
