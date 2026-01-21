"""
Analyze Word document structure and add placeholder fields
"""
from docx import Document
from pathlib import Path
import re

# Open the exported document
doc_path = Path('docs/APPLICATION - Contractors (With Business Location)exported.docx')
doc = Document(doc_path)

print("=" * 80)
print("DOCUMENT STRUCTURE ANALYSIS")
print("=" * 80)

# Analyze paragraphs
print("\n\nPARAGRAPHS:")
print("-" * 80)
for i, para in enumerate(doc.paragraphs):
    if para.text.strip():
        print(f"\nPara {i}: {para.text[:100]}")

# Analyze tables
print("\n\n" + "=" * 80)
print("TABLES:")
print("=" * 80)
for table_idx, table in enumerate(doc.tables):
    print(f"\n\nTABLE {table_idx}:")
    print("-" * 80)
    for row_idx, row in enumerate(table.rows):
        print(f"Row {row_idx}:")
        for cell_idx, cell in enumerate(row.cells):
            cell_text = cell.text.strip()
            if cell_text:
                print(f"  Cell {cell_idx}: {cell_text[:80]}")

print("\n" + "=" * 80)
print(f"Total Paragraphs: {len(doc.paragraphs)}")
print(f"Total Tables: {len(doc.tables)}")
