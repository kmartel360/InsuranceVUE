#!/usr/bin/env python3
"""
Script to remove debug print statements from backend API files
Keeps config/startup logging but removes debug print statements
"""

import re
import os
from pathlib import Path

# Files to clean
API_FILES = [
    r'app\api\commercial_application.py',
    r'app\api\document.py',
    r'app\api\policy.py',
    r'app\api\system_settings.py',
    r'app\api\user_management.py',
    r'app\api\client.py',
    r'app\api\analytics.py',
]

def should_keep_print(line):
    """Determine if a print statement should be kept (config/startup logging)"""
    # Keep if it's in __init__.py or run.py (startup logging)
    # Keep if it's printing config values
    # Remove everything else
    return False  # For API files, remove all prints

def remove_print_statements(file_path):
    """Remove print statements from a file"""
    print(f"\nProcessing: {file_path}")
    
    with open(file_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    new_lines = []
    removed_count = 0
    skip_next = False
    
    for i, line in enumerate(lines):
        # Check if this line contains a print statement
        if 'print(' in line and not line.strip().startswith('#'):
            # Check if it's a multi-line print
            if '(' in line and ')' not in line:
                # Multi-line print - skip until we find the closing paren
                skip_next = True
                removed_count += 1
                print(f"  Line {i+1}: Removed (multi-line): {line.strip()[:60]}...")
                continue
            else:
                # Single line print
                removed_count += 1
                print(f"  Line {i+1}: Removed: {line.strip()[:60]}...")
                continue
        
        # Skip lines that are part of a multi-line print
        if skip_next:
            if ')' in line:
                skip_next = False
            continue
        
        new_lines.append(line)
    
    # Write back
    with open(file_path, 'w', encoding='utf-8') as f:
        f.writelines(new_lines)
    
    print(f"  ✓ Removed {removed_count} print statement(s)")
    return removed_count

def main():
    """Main function"""
    print("=" * 80)
    print("REMOVING DEBUG PRINT STATEMENTS FROM API FILES")
    print("=" * 80)
    
    total_removed = 0
    base_path = Path.cwd()
    
    for file_path in API_FILES:
        full_path = base_path / file_path
        if full_path.exists():
            count = remove_print_statements(full_path)
            total_removed += count
        else:
            print(f"\n⚠ File not found: {file_path}")
    
    print("\n" + "=" * 80)
    print(f"✓ COMPLETE - Removed {total_removed} print statements total")
    print("=" * 80)

if __name__ == '__main__':
    main()
