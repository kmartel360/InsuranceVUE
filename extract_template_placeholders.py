"""Extract all placeholders from Word template"""
import re
from docx import Document

template_path = r"D:\Insurance Client Management\instance\document_templates\APPLICATION_-_Contractors_With_Business_Location_TEMPLATE.docx"

doc = Document(template_path)

# Regular expression to find {{placeholder}} patterns
placeholder_pattern = re.compile(r'\{\{([^}]+)\}\}')

placeholders = set()

# Check paragraphs
for para in doc.paragraphs:
    matches = placeholder_pattern.findall(para.text)
    placeholders.update(matches)

# Check tables
for table in doc.tables:
    for row in table.rows:
        for cell in row.cells:
            for para in cell.paragraphs:
                matches = placeholder_pattern.findall(para.text)
                placeholders.update(matches)

# Check headers/footers
for section in doc.sections:
    # Header
    header = section.header
    for para in header.paragraphs:
        matches = placeholder_pattern.findall(para.text)
        placeholders.update(matches)
    
    # Footer
    footer = section.footer
    for para in footer.paragraphs:
        matches = placeholder_pattern.findall(para.text)
        placeholders.update(matches)

print("="*80)
print(f"FOUND {len(placeholders)} UNIQUE PLACEHOLDERS IN TEMPLATE")
print("="*80)

# Sort and display
for placeholder in sorted(placeholders):
    print(f"  {{{{{placeholder}}}}}")

print("\n" + "="*80)
print("SAMPLE PLACEHOLDERS (first 20)")
print("="*80)
for placeholder in sorted(placeholders)[:20]:
    print(f"  {placeholder}")
