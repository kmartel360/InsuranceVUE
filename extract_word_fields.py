"""
Extract all form fields from Word documents for Commercial Applications
"""
from docx import Document
from docx.oxml import parse_xml
from docx.oxml.ns import qn
import json
import sys

def extract_form_fields(docx_path):
    """Extract all form fields and their surrounding context from a Word document"""
    doc = Document(docx_path)
    fields = []
    
    # Extract from paragraphs
    for para_idx, para in enumerate(doc.paragraphs):
        # Get the paragraph text for context
        para_text = para.text.strip()
        
        # Check for form fields in the paragraph XML
        for run in para.runs:
            # Look for field codes
            for elem in run._element.iter():
                if elem.tag == qn('w:instrText'):
                    field_code = elem.text
                    if field_code and ('FORMTEXT' in field_code or 'FORMCHECKBOX' in field_code or 'FORMDROPDOWN' in field_code):
                        field_type = 'text' if 'FORMTEXT' in field_code else ('checkbox' if 'FORMCHECKBOX' in field_code else 'dropdown')
                        fields.append({
                            'paragraph_index': para_idx,
                            'context': para_text,
                            'field_type': field_type,
                            'field_code': field_code.strip()
                        })
    
    # Extract from tables
    for table_idx, table in enumerate(doc.tables):
        for row_idx, row in enumerate(table.rows):
            for cell_idx, cell in enumerate(row.cells):
                cell_text = cell.text.strip()
                for para in cell.paragraphs:
                    for run in para.runs:
                        for elem in run._element.iter():
                            if elem.tag == qn('w:instrText'):
                                field_code = elem.text
                                if field_code and ('FORMTEXT' in field_code or 'FORMCHECKBOX' in field_code or 'FORMDROPDOWN' in field_code):
                                    field_type = 'text' if 'FORMTEXT' in field_code else ('checkbox' if 'FORMCHECKBOX' in field_code else 'dropdown')
                                    fields.append({
                                        'table_index': table_idx,
                                        'row': row_idx,
                                        'column': cell_idx,
                                        'context': cell_text,
                                        'field_type': field_type,
                                        'field_code': field_code.strip()
                                    })
    
    return fields

def analyze_document_structure(docx_path):
    """Analyze the overall structure of the document"""
    doc = Document(docx_path)
    
    structure = {
        'filename': docx_path.split('\\')[-1],
        'total_paragraphs': len(doc.paragraphs),
        'total_tables': len(doc.tables),
        'sections': [],
        'form_fields': []
    }
    
    # Extract headings/sections
    current_section = None
    for para in doc.paragraphs:
        text = para.text.strip()
        if text and para.style.name.startswith('Heading'):
            current_section = {
                'title': text,
                'level': para.style.name,
                'content': []
            }
            structure['sections'].append(current_section)
        elif text and current_section:
            current_section['content'].append(text[:100])  # First 100 chars
    
    # Extract form fields
    structure['form_fields'] = extract_form_fields(docx_path)
    
    return structure

if __name__ == '__main__':
    docs_dir = 'd:\\Insurance Client Management\\docs\\commercialapplication'
    
    documents = [
        'APPLICATION - Contractors (No Business Location).docx',
        'APPLICATION - Contractors (With Business Location).docx',
        'APPLICATION - Business Services.docx'
    ]
    
    all_analysis = {}
    
    for doc_name in documents:
        doc_path = f'{docs_dir}\\{doc_name}'
        print(f'\nAnalyzing: {doc_name}')
        try:
            analysis = analyze_document_structure(doc_path)
            all_analysis[doc_name] = analysis
            
            print(f'  Sections: {len(analysis["sections"])}')
            print(f'  Form Fields: {len(analysis["form_fields"])}')
            print(f'  Tables: {analysis["total_tables"]}')
            
            # Show first few sections
            for section in analysis['sections'][:5]:
                print(f'    - {section["title"]}')
        except Exception as e:
            print(f'  Error: {e}')
    
    # Save to JSON
    output_file = f'{docs_dir}\\field_analysis.json'
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(all_analysis, f, indent=2, ensure_ascii=False)
    
    print(f'\nAnalysis saved to: {output_file}')
