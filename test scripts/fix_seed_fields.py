"""Quick fix script to update field names in seed script"""
import re

# Read the file
with open('scripts/seed_commercial_wizard.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace all occurrences
replacements = [
    (r'"section_code":', '"code":'),
    (r'"component_code":', '"code":'),
    (r'\.section_code\.', '.code.'),
    (r'\.component_code\.', '.code.'),
    (r'section_data\[\'section_code\'\]', 'section_data[\'code\']'),
    (r'"order_position":', '"order_priority":'),
    (r'\.order_position', '.order_priority'),
]

for pattern, replacement in replacements:
    content = re.sub(pattern, replacement, content)

# Write back
with open('scripts/seed_commercial_wizard.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Fixed all field names!")
