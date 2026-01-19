"""
Analyze commercial application Word documents to extract fields and structure
"""
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
import json

def analyze_document(filepath):
    """Extract all text, tables, and potential form fields from a Word document"""
    doc = Document(filepath)
    
    analysis = {
        'filename': filepath.split('/')[-1],
        'paragraphs': [],
        'tables': [],
        'potential_fields': []
    }
    
    # Extract paragraphs
    for i, para in enumerate(doc.paragraphs):
        if para.text.strip():
            analysis['paragraphs'].append({
                'index': i,
                'text': para.text[:200] + ('...' if len(para.text) > 200 else ''),
                'style': para.style.name if para.style else 'Normal'
            })
    
    # Extract tables
    for i, table in enumerate(doc.tables):
        table_data = {
            'index': i,
            'rows': len(table.rows),
            'columns': len(table.columns),
            'cells': []
        }
        
        # Get first few rows to understand structure
        for row_idx, row in enumerate(table.rows[:10]):  # Limit to first 10 rows
            row_data = []
            for cell in row.cells:
                cell_text = cell.text.strip()
                if cell_text:
                    row_data.append(cell_text[:100] + ('...' if len(cell_text) > 100 else ''))
            if row_data:
                table_data['cells'].append({
                    'row': row_idx,
                    'data': row_data
                })
        
        analysis['tables'].append(table_data)
    
    # Look for field patterns (text with underscores, checkboxes, etc.)
    for para in doc.paragraphs:
        text = para.text.strip()
        # Look for patterns like "Name: _____", "□ Yes □ No", etc.
        if ('___' in text or '□' in text or '☐' in text or 
            ':' in text and len(text) < 200):
            analysis['potential_fields'].append(text[:150])
    
    return analysis

# Analyze all three documents
files = [
    'docs/commercialapplication/APPLICATION - Contractors (No Business Location).docx',
    'docs/commercialapplication/APPLICATION - Contractors (With Business Location).docx',
    'docs/commercialapplication/APPLICATION - Business & Professional Services.docx'
]

results = {}
for filepath in files:
    print(f"\n{'='*80}")
    print(f"Analyzing: {filepath.split('/')[-1]}")
    print('='*80)
    
    analysis = analyze_document(filepath)
    results[filepath] = analysis
    
    print(f"\nTotal Paragraphs: {len(analysis['paragraphs'])}")
    print(f"Total Tables: {len(analysis['tables'])}")
    print(f"Potential Fields Identified: {len(analysis['potential_fields'])}")
    
    print("\n--- First 10 Paragraphs ---")
    for p in analysis['paragraphs'][:10]:
        print(f"[{p['index']}] {p['text']}")
    
    print("\n--- Table Structure ---")
    for t in analysis['tables']:
        print(f"\nTable {t['index']}: {t['rows']} rows × {t['columns']} columns")
        print("Sample rows:")
        for cell_row in t['cells'][:5]:
            print(f"  Row {cell_row['row']}: {cell_row['data']}")
    
    print("\n--- Sample Potential Fields (first 20) ---")
    for field in analysis['potential_fields'][:20]:
        print(f"  • {field}")

# Save detailed analysis to file
with open('docs/commercialapplication/analysis_report.json', 'w') as f:
    json.dump(results, f, indent=2)

print("\n\n" + "="*80)
print("Full analysis saved to: docs/commercialapplication/analysis_report.json")
print("="*80)
