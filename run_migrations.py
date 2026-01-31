#!/usr/bin/env python
"""
Auto-merge migration heads and upgrade to latest revision.
Handles multiple heads gracefully for production deployments.
"""
from flask_migrate import upgrade, merge
from run import app
import sys

def run_migrations():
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
