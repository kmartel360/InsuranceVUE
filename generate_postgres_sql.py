"""
Generate PostgreSQL SQL DDL from SQLAlchemy models
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy.schema import CreateTable
from sqlalchemy.dialects import postgresql
from app import create_app
from models import db

app = create_app()

with app.app_context():
    print("-- PostgreSQL DDL Commands")
    print("-- Generated from models.py\n")
    
    # Get all table objects
    for table in db.metadata.sorted_tables:
        create_sql = str(CreateTable(table).compile(dialect=postgresql.dialect()))
        print(f"{create_sql};\n")
    
    print("\n-- Alembic version table (if needed)")
    print("""
CREATE TABLE IF NOT EXISTS alembic_version (
    version_num VARCHAR(32) NOT NULL,
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);
""")
    
    print("\n-- To mark migrations as complete, run:")
    print("-- INSERT INTO alembic_version (version_num) VALUES ('head');")
