"""Check document paths."""
from app import create_app
from models import Document
from pathlib import Path

app = create_app()
with app.app_context():
    doc = Document.query.first()
    if doc:
        print(f"ID: {doc.id}")
        print(f"Filename: {doc.filename}")
        print(f"Path in DB: {doc.file_path}")
        print(f"Is absolute: {Path(doc.file_path).is_absolute()}")
        
        # Check if file exists at various locations
        project_root = Path(__file__).parent
        
        # Try as-is
        path1 = Path(doc.file_path)
        print(f"\nAs-is exists: {path1.exists()} - {path1}")
        
        # Try from project root
        path2 = project_root / doc.file_path
        print(f"From project root exists: {path2.exists()} - {path2}")
    else:
        print("No documents found")
