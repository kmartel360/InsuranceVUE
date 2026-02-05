"""More thorough search for broker_name in template"""
import re
from docx import Document

template_path = r"D:\Insurance Client Management\instance\document_templates\APPLICATION_-_Contractors_With_Business_Location_TEMPLATE.docx"
doc = Document(template_path)

print("="*80)
print("COMPREHENSIVE SEARCH FOR 'broker_name' IN TEMPLATE")
print("="*80)

found_count = 0

# 1. Check paragraphs
print("\n1. MAIN DOCUMENT PARAGRAPHS:")
for i, para in enumerate(doc.paragraphs):
    full_text = ''.join(run.text for run in para.runs)
    if 'broker_name' in full_text.lower():
        found_count += 1
        print(f"  ✓ Paragraph {i}: {full_text[:150]}")

# 2. Check tables
print("\n2. TABLES:")
for table_idx, table in enumerate(doc.tables):
    for row_idx, row in enumerate(table.rows):
        for cell_idx, cell in enumerate(row.cells):
            for para in cell.paragraphs:
                full_text = ''.join(run.text for run in para.runs)
                if 'broker_name' in full_text.lower():
                    found_count += 1
                    print(f"  ✓ Table {table_idx}, Row {row_idx}, Cell {cell_idx}: {full_text[:150]}")

# 3. Check headers
print("\n3. HEADERS:")
for section_idx, section in enumerate(doc.sections):
    header = section.header
    for para_idx, para in enumerate(header.paragraphs):
        full_text = ''.join(run.text for run in para.runs)
        if 'broker_name' in full_text.lower():
            found_count += 1
            print(f"  ✓ Section {section_idx} Header, Para {para_idx}: {full_text[:150]}")
    
    # Check header tables
    for table_idx, table in enumerate(header.tables):
        for row_idx, row in enumerate(table.rows):
            for cell_idx, cell in enumerate(row.cells):
                for para in cell.paragraphs:
                    full_text = ''.join(run.text for run in para.runs)
                    if 'broker_name' in full_text.lower():
                        found_count += 1
                        print(f"  ✓ Section {section_idx} Header Table {table_idx}, Row {row_idx}, Cell {cell_idx}: {full_text[:150]}")

# 4. Check footers
print("\n4. FOOTERS:")
for section_idx, section in enumerate(doc.sections):
    footer = section.footer
    for para_idx, para in enumerate(footer.paragraphs):
        full_text = ''.join(run.text for run in para.runs)
        if 'broker_name' in full_text.lower():
            found_count += 1
            print(f"  ✓ Section {section_idx} Footer, Para {para_idx}: {full_text[:150]}")
    
    # Check footer tables
    for table_idx, table in enumerate(footer.tables):
        for row_idx, row in enumerate(table.rows):
            for cell_idx, cell in enumerate(row.cells):
                for para in cell.paragraphs:
                    full_text = ''.join(run.text for run in para.runs)
                    if 'broker_name' in full_text.lower():
                        found_count += 1
                        print(f"  ✓ Section {section_idx} Footer Table {table_idx}, Row {row_idx}, Cell {cell_idx}: {full_text[:150]}")

print("\n" + "="*80)
print(f"TOTAL OCCURRENCES FOUND: {found_count}")
print("="*80)

if found_count > 0:
    print("\n✓ broker_name IS in the template!")
    print("Now checking exact format of first occurrence...")
    
    # Find first occurrence and show exact format
    for i, para in enumerate(doc.paragraphs):
        full_text = ''.join(run.text for run in para.runs)
        if 'broker_name' in full_text.lower():
            print(f"\nFirst occurrence in Paragraph {i}:")
            print(f"  Full text: {repr(full_text)}")
            print(f"  Number of runs: {len(para.runs)}")
            for j, run in enumerate(para.runs):
                print(f"    Run {j}: {repr(run.text)}")
            
            # Check if it matches our pattern
            if '{{broker_name}}' in full_text:
                print("  ✓ Exact match: {{broker_name}}")
            elif 'broker_name' in full_text:
                print("  ⚠ Contains 'broker_name' but not in {{}} format")
                # Find the context
                idx = full_text.lower().find('broker_name')
                context = full_text[max(0, idx-10):idx+20]
                print(f"  Context: {repr(context)}")
            break
    
    # Also check tables
    for table_idx, table in enumerate(doc.tables):
        for row_idx, row in enumerate(table.rows):
            for cell_idx, cell in enumerate(row.cells):
                for para in cell.paragraphs:
                    full_text = ''.join(run.text for run in para.runs)
                    if 'broker_name' in full_text.lower():
                        print(f"\nFirst occurrence in Table {table_idx}, Row {row_idx}, Cell {cell_idx}:")
                        print(f"  Full text: {repr(full_text)}")
                        if '{{broker_name}}' in full_text:
                            print("  ✓ Exact match: {{broker_name}}")
                        else:
                            idx = full_text.lower().find('broker_name')
                            context = full_text[max(0, idx-10):idx+20]
                            print(f"  Context: {repr(context)}")
                        break
else:
    print("\n✗ broker_name NOT found in template")
    print("\nShowing first 10 placeholders that ARE in the template:")
    
    pattern = re.compile(r'\{\{([^}]+)\}\}')
    all_placeholders = set()
    
    for para in doc.paragraphs:
        full_text = ''.join(run.text for run in para.runs)
        matches = pattern.findall(full_text)
        all_placeholders.update(matches)
    
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for para in cell.paragraphs:
                    full_text = ''.join(run.text for run in para.runs)
                    matches = pattern.findall(full_text)
                    all_placeholders.update(matches)
    
    for i, placeholder in enumerate(sorted(all_placeholders)[:10]):
        print(f"  - {{{{{placeholder}}}}}")
