#!/usr/bin/env python
"""
Auto-merge migration heads and upgrade to latest revision.
Handles multiple heads gracefully for production deployments.
"""
import os
import sys

# Ensure we're in the app root directory
script_dir = os.path.dirname(os.path.abspath(__file__))
app_root = script_dir if os.path.exists(os.path.join(script_dir, 'run.py')) else os.path.dirname(script_dir)
os.chdir(app_root)
sys.path.insert(0, app_root)

print(f'Working directory: {os.getcwd()}')
print(f'Python path: {sys.path[:3]}')

try:
    from flask_migrate import merge, upgrade

    from app import create_app
except ImportError as e:
    print(f'✗ Import error: {e}')
    print(f'Current directory: {os.getcwd()}')
    print(f'Files in directory: {os.listdir(".")}')
    sys.exit(1)

def run_migrations():
    app = create_app()
    with app.app_context():
        try:
            print('Running database migrations...')
            # Try to upgrade directly first
            upgrade()
            print('✓ Migrations upgraded successfully')
            return 0
        except Exception as e:
            error_msg = str(e)
            if 'Multiple head revisions' in error_msg or 'Multiple heads' in error_msg:
                print('⚠ Multiple heads detected, attempting auto-merge...')
                try:
                    # Merge all heads
                    merge(message='auto_merge_production_heads', heads='heads')
                    print('✓ Heads merged successfully')
                    # Now upgrade
                    upgrade()
                    print('✓ Migrations upgraded successfully')
                    return 0
                except Exception as merge_error:
                    print(f'✗ Failed to merge heads: {merge_error}')
                    return 1
            else:
                print(f'✗ Migration error: {error_msg}')
                return 1

if __name__ == '__main__':
    sys.exit(run_migrations())
