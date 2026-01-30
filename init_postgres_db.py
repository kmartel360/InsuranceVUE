"""
Initialize PostgreSQL database for development.
Runs migrations to create all tables.
"""
import os
from pathlib import Path
from dotenv import load_dotenv
from app import create_app, db
from flask_migrate import upgrade

# Load environment variables from .env file BEFORE importing app
env_path = Path(__file__).parent / '.env'
if env_path.exists():
    load_dotenv(env_path)
    print(f"Loaded .env from {env_path}")
else:
    print(f"Warning: .env file not found at {env_path}")

def init_db():
    """Initialize the database with all tables."""
    app = create_app()
    
    with app.app_context():
        print("Creating database tables...")
        
        # Run all migrations to create tables
        try:
            upgrade()
            print("✓ Database tables created successfully!")
            print(f"✓ Connected to: {app.config['SQLALCHEMY_DATABASE_URI']}")
        except Exception as e:
            print(f"✗ Error running migrations: {e}")
            print("\nTrying to create tables directly...")
            try:
                db.create_all()
                print("✓ Database tables created successfully!")
            except Exception as e2:
                print(f"✗ Error creating tables: {e2}")
                return False
        
        return True

if __name__ == '__main__':
    init_db()
