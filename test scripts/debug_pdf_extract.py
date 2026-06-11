"""
Run this to see exactly what pdfplumber extracts from your Applied Systems PDF.
Usage:
    python "test scripts/debug_pdf_extract.py" "path/to/your.pdf"
"""

import sys
import re

def main():
    if len(sys.argv) < 2:
        print("Usage: python debug_pdf_extract.py <path_to_pdf>")
        sys.exit(1)

    pdf_path = sys.argv[1]

    try:
        import pdfplumber
    except ImportError:
        print("pdfplumber not installed. Run: pip install pdfplumber")
        sys.exit(1)

    with pdfplumber.open(pdf_path) as pdf:
        for page_num, page in enumerate(pdf.pages, 1):
            text = page.extract_text(x_tolerance=3, y_tolerance=3) or ""
            print(f"\n{'='*70}")
            print(f"PAGE {page_num}  ({len(text)} chars)")
            print(f"{'='*70}")
            if not text:
                print("  [NO TEXT EXTRACTED]")
                continue

            # Print each line with its index so we can see the value-above-label structure
            lines = [l for l in text.splitlines() if l.strip()]
            for i, line in enumerate(lines):
                print(f"  [{i:02d}] {line}")

            # Flag interesting lines
            print()
            for pattern, label in [
                (r'Vehicle\s+\d+\s+of\s+\d+', 'VEHICLE HEADER'),
                (r'Driver\s+\d+\s+of\s+\d+', 'DRIVER HEADER'),
                (r'[A-HJ-NPR-Z0-9]{17}', 'VIN'),
                (r'\d{1,2}/\d{2}/\d{4}', 'DATE'),
                (r'Birth\s+Date', 'BIRTH DATE LABEL'),
                (r'Licence\s+Number', 'LICENCE NUMBER LABEL'),
                (r'Date\s+G\b', 'DATE G LABEL'),
                (r'Coverages', 'COVERAGES HEADING'),
            ]:
                for i, line in enumerate(lines):
                    if re.search(pattern, line, re.IGNORECASE):
                        prev = f'  [{i-1:02d}] {lines[i-1]}' if i > 0 else '  (no previous line)'
                        curr = f'  [{i:02d}] {line}'
                        nxt  = f'  [{i+1:02d}] {lines[i+1]}' if i < len(lines)-1 else '  (no next line)'
                        print(f"  >>> {label} found on line {i}:")
                        print(f"      prev: {prev.strip()}")
                        print(f"      curr: {curr.strip()}")
                        print(f"      next: {nxt.strip()}")
                        print()

if __name__ == '__main__':
    main()
