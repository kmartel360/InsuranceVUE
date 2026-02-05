from run import app
from models import SectionLibrary, ApplicationType
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
from pathlib import Path

app.app_context().push()

# Get Application Type 6
app_type = ApplicationType.query.get(6)
print(f"Processing Application Type: {app_type.name}")

# Extract section IDs from wizard_config
section_ids = []
for step in app_type.wizard_config.get('steps', []):
    section_ids.extend(step.get('components', []))

print(f"Found {len(section_ids)} sections")

# Load all sections
sections = SectionLibrary.query.filter(SectionLibrary.id.in_(section_ids)).all()
print(f"Loaded {len(sections)} sections from database")

# Create Word document
doc = Document()

# Add title
title = doc.add_paragraph()
title_run = title.add_run('Available Placeholders from Database')
title_run.font.size = Pt(16)
title_run.bold = True
title.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER

doc.add_paragraph(f'Application Type: {app_type.name}')
doc.add_paragraph(f'Generated: February 4, 2026')
doc.add_paragraph()

# Track all placeholders
all_placeholders = []
repeater_placeholders = []

# Process each section
for section in sections:
    doc.add_heading(section.name, level=2)
    doc.add_paragraph(f'Section Code: {section.code}')
    
    fields = section.field_schema.get('fields', [])
    
    # Check if repeater section
    is_repeater = section.section_type == 'repeater' or section.field_schema.get('type') == 'repeater'
    
    if is_repeater:
        max_rows = section.field_schema.get('max_rows', 10)
        doc.add_paragraph(f'Type: Repeater Section (max {max_rows} rows)')
        doc.add_paragraph()
        
        # Create table for repeater fields
        table = doc.add_table(rows=1, cols=3)
        table.style = 'Light Grid Accent 1'
        
        # Header row
        hdr_cells = table.rows[0].cells
        hdr_cells[0].text = 'Field Label'
        hdr_cells[1].text = 'Placeholders (Numbered)'
        hdr_cells[2].text = 'Type'
        
        for field in fields:
            field_name = field.get('name', '')
            if not field_name:
                continue
            
            clean_name = field_name.split('.')[-1]
            field_label = field.get('label', clean_name)
            field_type = field.get('type', 'text')
            
            # Generate numbered placeholders
            placeholder_list = []
            for i in range(1, min(max_rows + 1, 6)):  # Show first 5
                placeholder_list.append(f'{{{{{clean_name}_{i}}}}}')
            if max_rows > 5:
                placeholder_list.append(f'... {{{{{clean_name}_{max_rows}}}}}')
            
            row_cells = table.add_row().cells
            row_cells[0].text = field_label
            row_cells[1].text = ', '.join(placeholder_list)
            row_cells[2].text = field_type
            
            # Track for summary
            for i in range(1, max_rows + 1):
                repeater_placeholders.append(f'{clean_name}_{i}')
    
    else:
        # Regular section
        if not fields:
            doc.add_paragraph('(No fields defined)')
            continue
        
        # Create table
        table = doc.add_table(rows=1, cols=4)
        table.style = 'Light Grid Accent 1'
        
        # Header row
        hdr_cells = table.rows[0].cells
        hdr_cells[0].text = 'Field Label'
        hdr_cells[1].text = 'Database Field Name'
        hdr_cells[2].text = 'Placeholder(s)'
        hdr_cells[3].text = 'Type'
        
        for field in fields:
            field_name = field.get('name', '')
            if not field_name:
                continue
            
            clean_name = field_name.split('.')[-1]
            field_label = field.get('label', clean_name)
            field_type = field.get('type', 'text')
            
            # Generate placeholder(s) based on type
            placeholders = []
            if field_type == 'checkbox':
                placeholder = f'{{{{chk_{clean_name}}}}}'
                placeholders.append(placeholder)
                all_placeholders.append(f'chk_{clean_name}')
            elif field_type == 'radio':
                options = field.get('options', [])
                for option in options:
                    option_key = option.lower().replace(' ', '_').replace('-', '_')
                    placeholder = f'{{{{chk_{clean_name}_{option_key}}}}}'
                    placeholders.append(placeholder)
                    all_placeholders.append(f'chk_{clean_name}_{option_key}')
            else:
                placeholder = f'{{{{{clean_name}}}}}'
                placeholders.append(placeholder)
                all_placeholders.append(clean_name)
            
            row_cells = table.add_row().cells
            row_cells[0].text = field_label
            row_cells[1].text = field_name
            row_cells[2].text = '\n'.join(placeholders)
            row_cells[3].text = field_type
    
    doc.add_paragraph()

# Add summary section
doc.add_page_break()
doc.add_heading('Summary', level=1)
doc.add_paragraph(f'Total Regular Placeholders: {len(all_placeholders)}')
doc.add_paragraph(f'Total Repeater Placeholders: {len(repeater_placeholders)}')
doc.add_paragraph(f'Grand Total: {len(all_placeholders) + len(repeater_placeholders)}')

doc.add_heading('All Placeholders (Alphabetical)', level=2)
doc.add_paragraph('Regular Placeholders:')

# Sort and display all placeholders
for placeholder in sorted(set(all_placeholders)):
    doc.add_paragraph(f'{{{{{placeholder}}}}}', style='List Bullet')

if repeater_placeholders:
    doc.add_paragraph()
    doc.add_paragraph('Note: Repeater placeholders not listed individually (too many). See section tables above.')

# Save document
output_path = Path('D:/Insurance Client Management/instance/Database_Available_Placeholders.docx')
doc.save(str(output_path))

print(f"\n✅ Document saved to: {output_path}")
print(f"\n📊 Summary:")
print(f"   Regular placeholders: {len(all_placeholders)}")
print(f"   Repeater placeholders: {len(repeater_placeholders)}")
print(f"   Total: {len(all_placeholders) + len(repeater_placeholders)}")

# Also print as list for quick comparison
print(f"\n📋 All unique regular placeholders as Python list:")
print(sorted(set(all_placeholders)))
