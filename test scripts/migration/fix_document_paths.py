"""Fix existing document file paths to be relative to project root."""
import os
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# Must set up Flask app context
from app import create_app
from app.extensions import db
from models import Document

def fix_document_paths():
    """Update all document file_path entries to be relative to project root."""
    app = create_app()
    
    with app.app_context():
        documents = Document.query.all()
        fixed_count = 0
        error_count = 0
        
        print(f"Found {len(documents)} documents to check...")
        
        for doc in documents:
            try:
                current_path = Path(doc.file_path)
                
                # Check if path is absolute or contains 'app' directory incorrectly
                if current_path.is_absolute() or 'app' in str(current_path):
                    print(f"\nDocument ID {doc.id}: {doc.filename}")
                    print(f"  Old path: {doc.file_path}")
                    
                    # Try to find the actual file
                    # The file should be at: project_root/docs/clientdocuments/...
                    
                    # Extract the relevant parts after 'clientdocuments'
                    path_str = str(current_path)
                    if 'clientdocuments' in path_str:
                        # Find the part after clientdocuments
                        parts = path_str.split('clientdocuments')
                        if len(parts) > 1:
                            relative_part = parts[1].lstrip('\\').lstrip('/')
                            new_path = f"docs\\clientdocuments\\{relative_part}"
                            
                            # Verify the file exists at this location
                            full_path = project_root / new_path
                            if full_path.exists():
                                doc.file_path = new_path
                                print(f"  New path: {new_path}")
                                print(f"  ✓ File exists at: {full_path}")
                                fixed_count += 1
                            else:
                                print(f"  ✗ File not found at: {full_path}")
                                error_count += 1
                    else:
                        print(f"  ✗ Could not parse path - 'clientdocuments' not found")
                        error_count += 1
                
            except Exception as e:
                print(f"  ✗ Error processing document {doc.id}: {e}")
                error_count += 1
        
        if fixed_count > 0:
            try:
                db.session.commit()
                print(f"\n✓ Successfully updated {fixed_count} document path(s)")
            except Exception as e:
                db.session.rollback()
                print(f"\n✗ Error committing changes: {e}")
        else:
            print("\nNo documents needed updating")
        
        if error_count > 0:
            print(f"✗ {error_count} document(s) had errors")

if __name__ == '__main__':
    print("=" * 60)
    print("Document Path Fix Utility")
    print("=" * 60)
    fix_document_paths()
    print("=" * 60)
