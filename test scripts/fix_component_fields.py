"""Fix component structures to match model"""
import re

# Read the file
with open('scripts/seed_commercial_wizard.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Remove is_required lines from components section
content = re.sub(r'\n\s+"is_required": (True|False),', '', content)

# Remove help_text lines from components section  
content = re.sub(r'\n\s+"help_text": "[^"]+",', '', content)

# Write back
with open('scripts/seed_commercial_wizard.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Removed invalid component fields!")
