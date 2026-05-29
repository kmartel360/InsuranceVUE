"""
Script to remove console.log statements from Vue and JS files
Keeps console.error and console.warn (useful for production debugging)
"""

from pathlib import Path
import re

# Files to clean - top offenders first
VUE_JS_FILES = [
    r'frontend-new\src\views\pages\dashboard.vue',
    r'frontend-new\src\views\pages\tax-estimator.vue',
    r'frontend-new\src\views\pages\todos.vue',
    r'frontend-new\src\views\pages\clients\[customerCode].vue',
    r'frontend-new\src\views\pages\budget.vue',
    r'frontend-new\src\views\pages\admin\templates-unified.vue',
    r'frontend-new\src\views\pages\admin\UserManagement.vue',
    r'frontend-new\src\views\pages\commercial-applications\ApplicationWizard.vue',
]


def remove_console_logs(file_path: Path) -> int:
    """
    Remove console.log statements from a file
    Keeps console.error and console.warn
    Returns count of removed statements
    """
    print(f"\nProcessing: {file_path}")
    
    with open(file_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    new_lines = []
    removed_count = 0
    skip_next = False
    
    for i, line in enumerate(lines):
        # Skip lines that are part of a multi-line console.log
        if skip_next:
            if ')' in line or ';' in line:
                skip_next = False
            removed_count += 1
            continue
        
        # Check for console.log (but not console.error or console.warn)
        if 'console.log(' in line and 'console.error' not in line and 'console.warn' not in line:
            # Check if multi-line (doesn't have closing parenthesis)
            if ')' not in line:
                skip_next = True
                print(f"  Line {i+1}: Removed multi-line: {line.strip()[:60]}...")
            else:
                # Single line console.log
                removed_count += 1
                print(f"  Line {i+1}: Removed: {line.strip()[:60]}...")
            continue
        
        new_lines.append(line)
    
    # Write back
    with open(file_path, 'w', encoding='utf-8') as f:
        f.writelines(new_lines)
    
    print(f"  ✓ Removed {removed_count} console.log statement(s)")
    return removed_count


def main():
    """Main function"""
    print("=" * 80)
    print("REMOVING CONSOLE.LOG STATEMENTS FROM FRONTEND FILES")
    print("=" * 80)
    
    total_removed = 0
    base_path = Path.cwd()
    
    for file_path in VUE_JS_FILES:
        full_path = base_path / file_path
        if full_path.exists():
            count = remove_console_logs(full_path)
            total_removed += count
        else:
            print(f"\n⚠ File not found: {file_path}")
    
    print("\n" + "=" * 80)
    print(f"✓ COMPLETE - Removed {total_removed} console.log statements total")
    print("=" * 80)

if __name__ == '__main__':
    main()
