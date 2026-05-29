"""
Backfill activities for existing documents that don't have corresponding activity records.

This script creates ClientActivity records for documents in the documents table
that don't already have an associated activity.
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from app.extensions import db
from models import Document, ClientActivity
from app import create_app

def backfill_document_activities():
    """Create activities for documents that don't have them"""
    
    app = create_app()
    
    with app.app_context():
        # Find all documents
        documents = Document.query.filter(
            Document.client_customer_code.isnot(None)
        ).all()
        
        print(f"Found {len(documents)} documents to check")
        
        created_count = 0
        skipped_count = 0
        
        for doc in documents:
            # Check if an activity already exists for this document
            existing_activity = ClientActivity.query.filter_by(
                related_document_id=doc.id
            ).first()
            
            if existing_activity:
                skipped_count += 1
                continue
            
            # Determine activity type based on template
            if doc.template_id:
                activity_type = 'document_generated'
                title = f'Document Generated: {doc.filename}'
            else:
                activity_type = 'document_uploaded'
                title = f'Document Uploaded: {doc.filename}'
            
            # Create activity
            activity = ClientActivity(
                activity_type=activity_type,
                source='system',
                title=title,
                description=f'Backfilled activity for existing document (ID: {doc.id})',
                status='closed',
                priority='low',
                client_customer_code=doc.client_customer_code,
                related_policy_id=doc.policy_id,
                related_document_id=doc.id,
                created_at=doc.created_at,
                updated_at=doc.updated_at
            )
            
            db.session.add(activity)
            created_count += 1
            
            if created_count % 50 == 0:
                print(f"Created {created_count} activities...")
                db.session.commit()
        
        # Final commit
        db.session.commit()
        
        print(f"\nBackfill complete!")
        print(f"Created: {created_count} new activities")
        print(f"Skipped: {skipped_count} documents (already had activities)")

if __name__ == '__main__':
    print("Starting document activities backfill...")
    print("This will create activity records for existing documents.")
    response = input("Continue? (y/n): ")
    
    if response.lower() == 'y':
        backfill_document_activities()
    else:
        print("Cancelled")
