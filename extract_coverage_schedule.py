from docx import Document

doc = Document('docs/APPLICATION - Contractors (With Business Location)-test.docx')

print("=" * 80)
print("DOCUMENT CONTENT - Schedule of Coverage")
print("=" * 80)

for paragraph in doc.paragraphs:
    if paragraph.text.strip():
        # Determine indentation level based on style
        style = paragraph.style.name
        text = paragraph.text.strip()
        
        if 'Heading' in style:
            print(f"\n{'='*60}")
            print(f"{text}")
            print(f"{'='*60}")
        else:
            print(text)

# Also extract tables
print("\n\n" + "="*80)
print("TABLES IN DOCUMENT")
print("="*80)

for i, table in enumerate(doc.tables):
    print(f"\n--- Table {i+1} ---")
    for row in table.rows:
        row_data = [cell.text.strip() for cell in row.cells]
        print(" | ".join(row_data))
