from docx import Document
import re
from pathlib import Path

# Path to current template
template_path = Path(r"D:\Insurance Client Management\instance\document_templates\APPLICATION_-_Contractors_With_Business_Location_TEMPLATE.docx")

if not template_path.exists():
    print(f"❌ Template not found: {template_path}")
    exit(1)

print(f"📄 Analyzing template: {template_path.name}\n")

doc = Document(str(template_path))

# Find all {{placeholder}} patterns
placeholder_pattern = re.compile(r'\{\{([^}]+)\}\}')
placeholders = []

# Search in main document paragraphs
for paragraph in doc.paragraphs:
    matches = placeholder_pattern.findall(paragraph.text)
    for match in matches:
        placeholders.append(('Main Document', match))

# Search in tables
for table_idx, table in enumerate(doc.tables):
    for row_idx, row in enumerate(table.rows):
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                matches = placeholder_pattern.findall(paragraph.text)
                for match in matches:
                    placeholders.append((f'Table {table_idx+1}', match))

# Search in headers
for section_idx, section in enumerate(doc.sections):
    header = section.header
    for paragraph in header.paragraphs:
        matches = placeholder_pattern.findall(paragraph.text)
        for match in matches:
            placeholders.append((f'Header {section_idx+1}', match))
    
    # Header tables
    for table_idx, table in enumerate(header.tables):
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    matches = placeholder_pattern.findall(paragraph.text)
                    for match in matches:
                        placeholders.append((f'Header {section_idx+1} Table {table_idx+1}', match))

# Search in footers
for section_idx, section in enumerate(doc.sections):
    footer = section.footer
    for paragraph in footer.paragraphs:
        matches = placeholder_pattern.findall(paragraph.text)
        for match in matches:
            placeholders.append((f'Footer {section_idx+1}', match))
    
    # Footer tables
    for table_idx, table in enumerate(footer.tables):
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    matches = placeholder_pattern.findall(paragraph.text)
                    for match in matches:
                        placeholders.append((f'Footer {section_idx+1} Table {table_idx+1}', match))

# Get unique placeholders
unique_placeholders = sorted(set([p[1] for p in placeholders]))

print("=" * 80)
print(f"FOUND {len(unique_placeholders)} UNIQUE PLACEHOLDERS IN CURRENT TEMPLATE")
print("=" * 80)

# Group by location
print("\n📍 Placeholders by Location:")
print("-" * 80)
location_groups = {}
for location, placeholder in placeholders:
    if location not in location_groups:
        location_groups[location] = []
    if placeholder not in location_groups[location]:
        location_groups[location].append(placeholder)

for location, phs in sorted(location_groups.items()):
    print(f"\n{location} ({len(phs)} unique):")
    for ph in sorted(phs)[:5]:
        print(f"  {{{{{ph}}}}}")
    if len(phs) > 5:
        print(f"  ... and {len(phs) - 5} more")

print("\n" + "=" * 80)
print("📋 All Unique Placeholders (sorted):")
print("=" * 80)
for p in unique_placeholders:
    print(f"  {{{{{p}}}}}")

print("\n" + "=" * 80)
print("📊 As Python List (for comparison):")
print("=" * 80)
print(unique_placeholders)

print("\n" + "=" * 80)
print(f"✅ Total: {len(unique_placeholders)} unique placeholders")
print("=" * 80)
