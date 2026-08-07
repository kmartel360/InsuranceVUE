"""PDF Extraction Service for Insurance Documents.

Extracts key information from insurance policy documents (declarations pages, 
coverage schedules, etc.) and structures them for auto-population.

Supports both:
- Text-based PDFs (direct text extraction)
- Scanned PDFs (OCR using Tesseract)
"""

import logging
import re
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from pypdf import PdfReader
import os

logger = logging.getLogger(__name__)


class InsurancePDFExtractor:
    """Extract insurance coverage details from PDF documents."""
    
    # Common patterns for insurance documents
    VIN_PATTERN = re.compile(r'\b[A-HJ-NPR-Z0-9]{17}\b', re.IGNORECASE)
    YEAR_PATTERN = re.compile(r'\b(19|20)\d{2}\b')
    LICENSE_PATTERN = re.compile(r'\b[A-Z]\d{4}-\d{5}-\d{5}\b|\b[A-Z0-9]{8,15}\b', re.IGNORECASE)
    DATE_PATTERNS = [
        re.compile(r'\b(\d{4})[/-](\d{2})[/-](\d{2})\b'),  # YYYY-MM-DD
        re.compile(r'\b(\d{2})[/-](\d{2})[/-](\d{4})\b'),  # MM-DD-YYYY or DD-MM-YYYY
        re.compile(r'\b(\w{3})\s+(\d{1,2}),?\s+(\d{4})\b', re.IGNORECASE),  # Jan 15, 2024
    ]
    
    # Coverage type keywords
    COVERAGE_KEYWORDS = {
        'liability': ['liability', 'third party liability', 'tpl', 'bodily injury', 'property damage'],
        'collision': ['collision', 'coll'],
        'comprehensive': ['comprehensive', 'comp', 'other than collision'],
        'accident_benefits': ['accident benefits', 'ab', 'accident benefit'],
        'uninsured_auto': ['uninsured automobile', 'opcf 44r', 'uninsured motorist'],
        'dcpd': ['direct compensation', 'dcpd', 'dc-pd'],
        'family_protection': ['family protection', 'sef 44', 'opcf 44r'],
    }
    
    # Common vehicle makes (for validation)
    VEHICLE_MAKES = [
        'TOYOTA', 'HONDA', 'FORD', 'CHEVROLET', 'GMC', 'DODGE', 'RAM', 'JEEP',
        'NISSAN', 'MAZDA', 'HYUNDAI', 'KIA', 'SUBARU', 'VOLKSWAGEN', 'BMW',
        'MERCEDES', 'AUDI', 'LEXUS', 'ACURA', 'INFINITI', 'TESLA', 'CADILLAC',
        'BUICK', 'CHRYSLER', 'LINCOLN', 'VOLVO', 'PORSCHE', 'JAGUAR', 'LAND ROVER'
    ]

    def __init__(self, pdf_path: str, use_ocr: bool = True):
        """
        Initialize extractor with PDF file path.
        
        Args:
            pdf_path: Path to PDF file
            use_ocr: If True, use OCR for scanned PDFs with no text layer (default: True)
        """
        self.pdf_path = pdf_path
        self.text_content = ""
        self.pages_text = []
        self.use_ocr = use_ocr
        self.used_ocr = False
        
    def extract_text(self) -> str:
        """
        Extract all text from PDF.
        
        First attempts direct text extraction. If no text is found and use_ocr=True,
        falls back to OCR extraction.
        
        Returns:
            Extracted text content
        """
        try:
            reader = PdfReader(self.pdf_path)
            self.pages_text = []
            
            # Try direct text extraction first
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    self.pages_text.append(page_text)
            
            self.text_content = "\n\n".join(self.pages_text)
            
            # If no text extracted and OCR is enabled, try OCR
            if not self.text_content.strip() and self.use_ocr:
                logger.info("No text found in PDF, attempting OCR...")
                self.text_content = self._extract_text_with_ocr()
                self.used_ocr = True
            
            return self.text_content
            
        except Exception as e:
            raise ValueError(f"Failed to extract PDF text: {str(e)}")
    
    def _extract_text_with_ocr(self) -> str:
        """
        Extract text from PDF using OCR (for scanned documents).
        
        Requires:
        - pdf2image: pip install pdf2image
        - pytesseract: pip install pytesseract
        - Tesseract OCR: System installation (https://github.com/tesseract-ocr/tesseract)
        
        Returns:
            OCR-extracted text
        """
        try:
            from pdf2image import convert_from_path
            import pytesseract
            
            # Check if Tesseract is installed
            tesseract_cmd = self._find_tesseract()
            if tesseract_cmd:
                pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
            
            # Convert PDF pages to images
            images = convert_from_path(self.pdf_path, dpi=300)
            
            # Extract text from each image
            ocr_text = []
            for i, image in enumerate(images):
                logger.debug("OCR processing page %d/%d...", i + 1, len(images))
                page_text = pytesseract.image_to_string(image, lang='eng')
                ocr_text.append(page_text)
                self.pages_text.append(page_text)
            
            combined_text = "\n\n".join(ocr_text)
            logger.info("OCR extracted %d characters", len(combined_text))
            
            return combined_text
            
        except ImportError as e:
            missing = str(e).split("'")[-2] if "'" in str(e) else "required package"
            raise ValueError(
                f"OCR dependencies not installed. Missing: {missing}\n"
                f"Install with: pip install pdf2image pytesseract\n"
                f"Also install Tesseract OCR: https://github.com/tesseract-ocr/tesseract"
            )
        except Exception as e:
            raise ValueError(f"OCR extraction failed: {str(e)}")
    
    def _find_tesseract(self) -> Optional[str]:
        """Find Tesseract OCR executable on system."""
        # Common Tesseract installation paths
        possible_paths = [
            r'C:\Program Files\Tesseract-OCR\tesseract.exe',
            r'C:\Program Files (x86)\Tesseract-OCR\tesseract.exe',
            '/usr/bin/tesseract',
            '/usr/local/bin/tesseract',
            '/opt/homebrew/bin/tesseract',  # macOS with Homebrew
        ]
        
        for path in possible_paths:
            if os.path.exists(path):
                return path
        
        # Try to find it in PATH
        import shutil
        tesseract_in_path = shutil.which('tesseract')
        if tesseract_in_path:
            return tesseract_in_path
        
        return None
    
    def extract_drivers(self) -> List[Dict]:
        """Extract driver information from PDF text."""
        drivers = []
        
        # Look for driver sections (common patterns)
        driver_sections = re.finditer(
            r'(?:driver|insured|named insured|operator)[\s:]*([^\n]+)',
            self.text_content,
            re.IGNORECASE
        )
        
        for match in driver_sections:
            driver_text = match.group(1).strip()
            
            # Extract name (typically first thing after "Driver" label)
            name_match = re.match(r'^([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)', driver_text, re.IGNORECASE)
            if name_match:
                name = name_match.group(1).strip()
                
                driver = {
                    'id': f'driver_{len(drivers) + 1}',
                    'name': name,
                    'is_principal': len(drivers) == 0,  # First driver is principal
                    'relationship': 'self' if len(drivers) == 0 else 'other',
                }
                
                # Try to find DOB near the name
                dob = self._find_date_near_text(name, driver_text)
                if dob:
                    driver['date_of_birth'] = dob
                
                # Try to find license number
                license_match = self.LICENSE_PATTERN.search(driver_text)
                if license_match:
                    driver['license_number'] = license_match.group(0)
                
                drivers.append(driver)
        
        return drivers if drivers else []
    
    def extract_vehicles(self) -> List[Dict]:
        """Extract vehicle information from PDF text."""
        vehicles = []
        
        # Find all VINs
        vins = self.VIN_PATTERN.findall(self.text_content)
        
        for vin in vins:
            # Get context around VIN (200 chars before and after)
            vin_pos = self.text_content.find(vin)
            context_start = max(0, vin_pos - 200)
            context_end = min(len(self.text_content), vin_pos + 200)
            context = self.text_content[context_start:context_end]
            
            vehicle = {
                'id': f'vehicle_{len(vehicles) + 1}',
                'vin': vin,
            }
            
            # Extract year (look for 4-digit year near VIN)
            years = self.YEAR_PATTERN.findall(context)
            if years:
                # Filter to realistic vehicle years
                current_year = datetime.now().year
                valid_years = [int(y) for y in years if 1990 <= int(y) <= current_year + 1]
                if valid_years:
                    vehicle['year'] = valid_years[0]
            
            # Extract make (look for known makes)
            for make in self.VEHICLE_MAKES:
                if re.search(r'\b' + make + r'\b', context, re.IGNORECASE):
                    vehicle['make'] = make.title()
                    
                    # Extract model (word after make)
                    make_match = re.search(
                        r'\b' + make + r'\s+([A-Z][A-Z0-9\-]+(?:\s+[A-Z0-9\-]+)?)\b',
                        context,
                        re.IGNORECASE
                    )
                    if make_match:
                        vehicle['model'] = make_match.group(1).strip()
                    break
            
            # Set defaults for required fields
            vehicle.setdefault('vehicle_type', 'private_passenger')
            vehicle.setdefault('usage', 'pleasure')
            vehicle.setdefault('ownership', 'owned')
            
            vehicles.append(vehicle)
        
        return vehicles
    
    def extract_coverages(self) -> Dict:
        """Extract coverage details from PDF text."""
        coverages = {}
        
        # Extract liability coverage
        liability_match = re.search(
            r'(?:third party\s+)?liability.*?[\$]?\s*([\d,]+)(?:,000)?',
            self.text_content,
            re.IGNORECASE
        )
        if liability_match:
            limit_str = liability_match.group(1).replace(',', '')
            limit = int(limit_str)
            # Normalize to full amount (1000 -> 1000000)
            if limit < 10000:
                limit *= 1000
            coverages['liability'] = {
                'limit': limit,
            }
        
        # Extract collision coverage
        collision_match = re.search(
            r'collision.*?deductible.*?[\$]?\s*(\d+)',
            self.text_content,
            re.IGNORECASE | re.DOTALL
        )
        if collision_match:
            if 'physical_damage_coverages' not in coverages:
                coverages['physical_damage_coverages'] = []
            coverages['physical_damage_coverages'].append({
                'code': 'COLL',
                'name': 'Collision',
                'included': True,
                'deductible': float(collision_match.group(1)),
            })
        
        # Extract comprehensive coverage
        comp_match = re.search(
            r'(?:comprehensive|comp|specified perils).*?deductible.*?[\$]?\s*(\d+)',
            self.text_content,
            re.IGNORECASE | re.DOTALL
        )
        if comp_match:
            if 'physical_damage_coverages' not in coverages:
                coverages['physical_damage_coverages'] = []
            coverages['physical_damage_coverages'].append({
                'code': 'COMP',
                'name': 'Comprehensive',
                'included': True,
                'deductible': float(comp_match.group(1)),
            })
        
        # Extract accident benefits
        if re.search(r'accident\s+benefits?', self.text_content, re.IGNORECASE):
            coverages['accident_benefits'] = {
                'type': 'standard',
                'included': True,
            }
        
        # Extract DCPD
        if re.search(r'direct\s+compensation|dcpd', self.text_content, re.IGNORECASE):
            coverages['dcpd'] = {
                'included': True,
            }
        
        # Extract uninsured auto
        uninsured_match = re.search(
            r'uninsured\s+(?:automobile|motorist).*?[\$]?\s*([\d,]+)(?:,000)?',
            self.text_content,
            re.IGNORECASE | re.DOTALL
        )
        if uninsured_match:
            limit_str = uninsured_match.group(1).replace(',', '')
            limit = int(limit_str)
            if limit < 10000:
                limit *= 1000
            coverages['uninsured_auto'] = {
                'included': True,
                'limit': float(limit),
            }
        
        return coverages
    
    def extract_endorsements(self) -> List[Dict]:
        """Extract endorsement information (OPCF forms)."""
        endorsements = []
        
        # Look for OPCF forms
        opcf_matches = re.finditer(
            r'(?:OPCF|SEF)\s*(\d+[A-Z]?)\s*[:\-]?\s*([^\n]{0,100})',
            self.text_content,
            re.IGNORECASE
        )
        
        for idx, match in enumerate(opcf_matches):
            code = match.group(1)
            description = match.group(2).strip()
            
            endorsements.append({
                'id': f'endorsement_{idx + 1}',
                'opcf_code': f'OPCF {code}',
                'name': description if description else f'OPCF {code}',
                'included': True,
            })
        
        return endorsements
    
    def extract_all(self) -> Dict:
        """Extract all information from PDF and return structured data."""
        if not self.text_content:
            self.extract_text()
        
        result = {
            'drivers': self.extract_drivers(),
            'vehicles': self.extract_vehicles(),
        }
        
        # Apply coverages to vehicles
        coverages = self.extract_coverages()
        endorsements = self.extract_endorsements()
        
        for vehicle in result['vehicles']:
            # Add coverages to each vehicle
            if 'physical_damage_coverages' in coverages:
                vehicle['physical_damage_coverages'] = coverages['physical_damage_coverages']
            if 'liability' in coverages:
                vehicle['liability'] = coverages['liability']
            if 'accident_benefits' in coverages:
                vehicle['accident_benefits'] = coverages['accident_benefits']
            if 'dcpd' in coverages:
                vehicle['dcpd'] = coverages['dcpd']
            if 'uninsured_auto' in coverages:
                vehicle['uninsured_auto'] = coverages['uninsured_auto']
            
            # Add endorsements to each vehicle
            if endorsements:
                vehicle['endorsements'] = endorsements
        
        # Add metadata
        result['metadata'] = {
            'extracted_at': datetime.now().isoformat(),
            'source': 'pdf_extraction',
            'extraction_method': 'ocr' if self.used_ocr else 'text',
            'confidence': 'low' if self.used_ocr else 'medium',  # OCR is less reliable
        }
        
        return result
    
    def _find_date_near_text(self, search_text: str, context: str, max_distance: int = 100) -> Optional[str]:
        """Find a date near the given text within context."""
        # Find position of search text
        pos = context.lower().find(search_text.lower())
        if pos == -1:
            return None
        
        # Look for dates near this position
        search_area = context[max(0, pos - max_distance):min(len(context), pos + len(search_text) + max_distance)]
        
        for pattern in self.DATE_PATTERNS:
            match = pattern.search(search_area)
            if match:
                # Parse date based on pattern
                try:
                    if len(match.groups()) == 3:
                        if match.group(1).isalpha():  # Month name format
                            date_str = f"{match.group(1)} {match.group(2)}, {match.group(3)}"
                            date_obj = datetime.strptime(date_str, '%b %d, %Y')
                        elif len(match.group(1)) == 4:  # YYYY-MM-DD
                            date_obj = datetime(int(match.group(1)), int(match.group(2)), int(match.group(3)))
                        else:  # MM-DD-YYYY or DD-MM-YYYY (assume MM-DD)
                            date_obj = datetime(int(match.group(3)), int(match.group(1)), int(match.group(2)))
                        
                        return date_obj.strftime('%Y-%m-%d')
                except (ValueError, AttributeError):
                    continue
        
        return None
