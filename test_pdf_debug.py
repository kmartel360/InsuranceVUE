"""Debug PDF structure"""

from PyPDF2 import PdfReader

pdf_path = 'docs/Blake Petel - test.pdf'

print("=" * 80)
print("PDF Debug Info")
print("=" * 80)

try:
    reader = PdfReader(pdf_path)
    
    print(f"\nNumber of pages: {len(reader.pages)}")
    print(f"Is encrypted: {reader.is_encrypted}")
    
    if hasattr(reader, 'metadata') and reader.metadata:
        print("\nMetadata:")
        for key, value in reader.metadata.items():
            print(f"  {key}: {value}")
    
    print("\n" + "-" * 80)
    print("Attempting text extraction page by page:")
    print("-" * 80)
    
    for i, page in enumerate(reader.pages):
        print(f"\nPage {i + 1}:")
        text = page.extract_text()
        print(f"  - Extracted {len(text)} characters")
        
        if text.strip():
            print(f"  - First 200 chars: {text[:200]}")
        else:
            print("  - No extractable text (likely scanned image)")
            
        # Check if page has images
        if '/XObject' in page['/Resources']:
            xobjects = page['/Resources']['/XObject'].get_object()
            image_count = sum(1 for obj in xobjects.values() 
                            if hasattr(obj, 'get') and obj.get('/Subtype') == '/Image')
            print(f"  - Contains {image_count} image(s)")

except Exception as e:
    print(f"\nError: {e}")
    import traceback
    traceback.print_exc()
