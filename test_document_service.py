"""Direct test of DocumentService (bypassing HTTP/auth)"""
from run import app
from app.extensions import db
from app.utils.document_service import DocumentService
from models import Client, DocumentCategory, Document
from werkzeug.datastructures import FileStorage
from io import BytesIO
import os

app.app_context().push()

print("=" * 60)
print("TESTING DOCUMENT SERVICE")
print("=" * 60)

# Test 1: Get categories
print("\n1. Testing get_all_categories()")
categories = DocumentService.get_all_categories()
print(f"   ✓ Found {len(categories)} active categories")
print(f"   Sample: {[c.name for c in categories[:5]]}")

# Test 2: Get a test client
print("\n2. Finding test client...")
test_client = Client.query.first()
if not test_client:
    print("   ✗ No clients in database")
    exit(1)
print(f"   ✓ Using client: {test_client.customer_code} - {test_client.name}")

# Test 3: Create a test file
print("\n3. Creating test file...")
file_content = b"This is a test PDF content for testing the document management system."
file = FileStorage(
    stream=BytesIO(file_content),
    filename="test_license.pdf",
    content_type="application/pdf"
)
print(f"   ✓ Test file created: {file.filename} ({len(file_content)} bytes)")

# Test 4: Upload document
print("\n4. Testing save_client_document()")
license_cat = DocumentCategory.query.filter_by(name='LICENSE').first()
print(f"   Using category: {license_cat.name} (ID: {license_cat.id})")

try:
    document = DocumentService.save_client_document(
        file=file,
        client_customer_code=test_client.customer_code,
        document_category_id=license_cat.id,
        notes="Test upload - Driver's license scan",
        uploaded_by="test_script"
    )
    print(f"   ✓ Document uploaded successfully!")
    print(f"   Document ID: {document.id}")
    print(f"   Filename: {document.filename}")
    print(f"   Stored as: {document.stored_filename}")
    print(f"   File path: {document.file_path}")
    print(f"   File size: {document.file_size} bytes")
    print(f"   Category: {document.category.name}")
    
    # Verify file exists on disk
    if os.path.exists(document.file_path):
        print(f"   ✓ File exists on disk")
    else:
        print(f"   ✗ File NOT found on disk!")
    
    doc_id = document.id
    
    # Test 5: Get documents for client
    print("\n5. Testing get_client_documents()")
    documents = DocumentService.get_client_documents(
        client_customer_code=test_client.customer_code
    )
    print(f"   ✓ Found {len(documents)} document(s) for client")
    
    # Test 6: Get specific document
    print("\n6. Testing get_document()")
    retrieved_doc = DocumentService.get_document(doc_id)
    print(f"   ✓ Retrieved document: {retrieved_doc.filename}")
    
    # Test 7: Update document metadata
    print("\n7. Testing update_document_metadata()")
    updated_doc = DocumentService.update_document_metadata(
        document_id=doc_id,
        notes="Updated notes - License verified and approved"
    )
    print(f"   ✓ Document updated")
    print(f"   New notes: {updated_doc.notes}")
    
    # Test 8: Filter by category
    print("\n8. Testing category filtering")
    license_docs = DocumentService.get_client_documents(
        client_customer_code=test_client.customer_code,
        category_id=license_cat.id
    )
    print(f"   ✓ Found {len(license_docs)} LICENSE document(s)")
    
    # Test 9: Delete document
    print("\n9. Testing delete_document()")
    DocumentService.delete_document(doc_id)
    print(f"   ✓ Document deleted")
    
    # Verify file removed from disk
    if not os.path.exists(document.file_path):
        print(f"   ✓ File removed from disk")
    else:
        print(f"   ✗ File still exists on disk!")
    
    # Verify deleted from DB
    remaining_docs = DocumentService.get_client_documents(
        client_customer_code=test_client.customer_code
    )
    print(f"   Remaining documents: {len(remaining_docs)}")

except Exception as e:
    print(f"   ✗ Error: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 60)
print("DOCUMENT SERVICE TESTING COMPLETE")
print("=" * 60)
