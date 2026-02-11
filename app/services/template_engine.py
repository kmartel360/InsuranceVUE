"""
Template Engine for Modular Commercial Document System
Phase 2 - Backend Services

This module provides dynamic template processing:
1. Extracts {{placeholders}} from Word documents
2. Maps form data to placeholder paths (e.g., 'broker_info.name')
3. Fills templates with validated data
4. Generates final documents

Reference: docs/MODULAR_DOCUMENT_SYSTEM_DESIGN.md (lines 757-835)
"""

import re
import os
from typing import Dict, List, Any, Optional, Tuple
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
import models
from app.extensions import db


class TemplateEngine:
    """
    Core template processing engine for document generation.
    
    Handles:
    - Placeholder extraction from Word templates
    - Nested data mapping (e.g., broker_info.name -> form_data['broker_info']['name'])
    - Document filling with validation
    - Support for arrays (e.g., operations.revenue_breakdown.0.operation)
    """
    
    def __init__(self, template_id: Optional[int] = None, template: Optional[models.CommAppDocumentTemplate] = None):
        """
        Initialize template engine.
        
        Args:
            template_id: ID of template from database
            template: CommAppDocumentTemplate instance (alternative to template_id)
        """
        if template:
            self.template = template
        elif template_id:
            self.template = models.CommAppDocumentTemplate.query.get(template_id)
            if not self.template:
                raise ValueError(f"Template with ID {template_id} not found")
        else:
            raise ValueError("Either template_id or template must be provided")
        
        self.placeholders = self.template.placeholders or []
        self.placeholder_count = self.template.placeholder_count or 0
    
    def extract_placeholders(self, doc_path: Optional[str] = None) -> List[str]:
        """
        Scan Word document and extract all {{placeholder}} tags.
        
        Searches:
        - Paragraph text
        - Table cell text
        - Headers/footers
        
        Args:
            doc_path: Path to Word document (defaults to template.file_path)
        
        Returns:
            Sorted list of unique placeholder names (without {{ }})
        
        Example:
            >>> engine = TemplateEngine(template_id=1)
            >>> placeholders = engine.extract_placeholders()
            >>> print(placeholders)
            ['broker_info.name', 'broker_info.phone', 'insured_info.address', ...]
        """
        if doc_path is None:
            doc_path = self.template.file_path
        
        if not os.path.exists(doc_path):
            raise FileNotFoundError(f"Template file not found: {doc_path}")
        
        doc = Document(doc_path)
        placeholders = set()
        
        # Pattern: {{anything_with_letters_numbers_dots_underscores}}
        pattern = r'\{\{([a-zA-Z0-9_\.]+)\}\}'
        
        # Scan paragraphs
        for para in doc.paragraphs:
            matches = re.findall(pattern, para.text)
            placeholders.update(matches)
        
        # Scan tables
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    for para in cell.paragraphs:
                        matches = re.findall(pattern, para.text)
                        placeholders.update(matches)
        
        # Scan headers/footers
        for section in doc.sections:
            # Header
            header = section.header
            for para in header.paragraphs:
                matches = re.findall(pattern, para.text)
                placeholders.update(matches)
            
            # Footer
            footer = section.footer
            for para in footer.paragraphs:
                matches = re.findall(pattern, para.text)
                placeholders.update(matches)
        
        return sorted(placeholders)
    
    def update_template_placeholders(self, doc_path: Optional[str] = None) -> Tuple[int, List[str]]:
        """
        Extract placeholders and update template record in database.
        
        Args:
            doc_path: Path to Word document
        
        Returns:
            Tuple of (placeholder_count, placeholder_list)
        """
        placeholders = self.extract_placeholders(doc_path)
        
        self.template.placeholders = placeholders
        self.template.placeholder_count = len(placeholders)
        
        db.session.commit()
        
        self.placeholders = placeholders
        self.placeholder_count = len(placeholders)
        
        return len(placeholders), placeholders
    
    def map_data_to_placeholders(self, form_data: Dict[str, Any], strict: bool = False) -> Dict[str, Any]:
        """
        Map form data to template placeholders using dot notation.
        
        Supports:
        - Nested dicts: 'broker_info.name' -> form_data['broker_info']['name']
        - Arrays: 'operations.revenue_breakdown.0.operation' -> form_data['operations']['revenue_breakdown'][0]['operation']
        - Missing data: Returns '[Not Provided]' or None based on strict mode
        
        Args:
            form_data: Dictionary of form data (typically from CommercialApplication.form_data)
            strict: If True, raises KeyError for missing placeholders. If False, uses '[Not Provided]'
        
        Returns:
            Dictionary mapping placeholder names to values
        
        Example:
            >>> form_data = {
            ...     'broker_info': {'name': 'John Smith', 'phone': '555-1234'},
            ...     'operations': {'revenue_breakdown': [{'operation': 'Roofing', 'revenue': 500000}]}
            ... }
            >>> engine = TemplateEngine(template_id=1)
            >>> mapped = engine.map_data_to_placeholders(form_data)
            >>> print(mapped['broker_info.name'])
            'John Smith'
            >>> print(mapped['operations.revenue_breakdown.0.operation'])
            'Roofing'
        """
        mapped = {}
        missing_placeholders = []
        
        for placeholder in self.placeholders:
            try:
                value = self._get_nested_value(form_data, placeholder)
                
                if value is None:
                    if strict:
                        missing_placeholders.append(placeholder)
                    else:
                        mapped[placeholder] = '[Not Provided]'
                else:
                    # Format value appropriately
                    mapped[placeholder] = self._format_value(value)
            
            except (KeyError, IndexError, TypeError) as e:
                if strict:
                    missing_placeholders.append(placeholder)
                else:
                    mapped[placeholder] = '[Not Provided]'
        
        if strict and missing_placeholders:
            raise ValueError(
                f"Missing data for placeholders: {', '.join(missing_placeholders)}"
            )
        
        return mapped
    
    def _get_nested_value(self, data: Dict[str, Any], path: str) -> Any:
        """
        Get value from nested dict/list using dot notation.
        
        Args:
            data: Source dictionary
            path: Dot-separated path (e.g., 'broker_info.name' or 'operations.revenue.0.value')
        
        Returns:
            Value at path, or None if not found
        """
        keys = path.split('.')
        value = data
        
        for key in keys:
            if value is None:
                return None
            
            # Handle array index (e.g., '0', '1', '2')
            if isinstance(value, list):
                try:
                    index = int(key)
                    value = value[index] if index < len(value) else None
                except (ValueError, IndexError):
                    return None
            
            # Handle dict key
            elif isinstance(value, dict):
                value = value.get(key)
            
            else:
                return None
        
        return value
    
    def _format_value(self, value: Any) -> str:
        """
        Format value for insertion into Word document.
        
        Args:
            value: Value to format
        
        Returns:
            String representation suitable for Word document
        """
        if value is None:
            return ''
        
        # Boolean values
        if isinstance(value, bool):
            return 'Yes' if value else 'No'
        
        # Numbers - preserve formatting
        if isinstance(value, (int, float)):
            return str(value)
        
        # Already a string
        if isinstance(value, str):
            return value
        
        # Lists/dicts - convert to string (shouldn't happen in well-formed data)
        return str(value)
    
    def fill_template(
        self, 
        form_data: Dict[str, Any], 
        output_path: str,
        strict: bool = False,
        preserve_formatting: bool = True
    ) -> str:
        """
        Generate document by filling template with form data.
        
        Args:
            form_data: Dictionary of form data
            output_path: Path where generated document should be saved
            strict: If True, raises error for missing placeholders
            preserve_formatting: If True, attempts to preserve text formatting
        
        Returns:
            Path to generated document
        
        Raises:
            FileNotFoundError: If template file doesn't exist
            ValueError: If strict=True and placeholders are missing
        
        Example:
            >>> engine = TemplateEngine(template_id=1)
            >>> form_data = {'broker_info': {'name': 'John Smith'}, ...}
            >>> output = engine.fill_template(form_data, '/path/to/output.docx')
            >>> print(f"Document generated: {output}")
        """
        if not os.path.exists(self.template.file_path):
            raise FileNotFoundError(f"Template file not found: {self.template.file_path}")
        
        # Load template document
        doc = Document(self.template.file_path)
        
        # Map data to placeholders
        mapping = self.map_data_to_placeholders(form_data, strict=strict)
        
        # Replace in paragraphs
        for para in doc.paragraphs:
            self._replace_in_paragraph(para, mapping, preserve_formatting)
        
        # Replace in tables
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    for para in cell.paragraphs:
                        self._replace_in_paragraph(para, mapping, preserve_formatting)
        
        # Replace in headers/footers
        for section in doc.sections:
            # Header
            for para in section.header.paragraphs:
                self._replace_in_paragraph(para, mapping, preserve_formatting)
            
            # Footer
            for para in section.footer.paragraphs:
                self._replace_in_paragraph(para, mapping, preserve_formatting)
        
        # Save generated document
        from pathlib import Path\n        from app.utils.document_service import DocumentService\n        output_dir = Path(output_path).parent\n        DocumentService.ensure_directory(output_dir)\n        doc.save(output_path)
        
        return output_path
    
    def _replace_in_paragraph(
        self, 
        para, 
        mapping: Dict[str, str],
        preserve_formatting: bool = True
    ):
        """
        Replace placeholders in a paragraph while preserving formatting.
        
        Args:
            para: python-docx Paragraph object
            mapping: Dict mapping placeholder names to values
            preserve_formatting: Whether to preserve text formatting
        """
        # Simple replacement (breaks formatting but works reliably)
        if not preserve_formatting:
            for placeholder, value in mapping.items():
                placeholder_text = f'{{{{{placeholder}}}}}'
                if placeholder_text in para.text:
                    para.text = para.text.replace(placeholder_text, str(value))
            return
        
        # Advanced replacement (preserves formatting)
        # This iterates through runs to maintain formatting
        full_text = para.text
        
        for placeholder, value in mapping.items():
            placeholder_text = f'{{{{{placeholder}}}}}'
            
            if placeholder_text in full_text:
                # Find placeholder in runs
                runs = para.runs
                for i, run in enumerate(runs):
                    if placeholder_text in run.text:
                        # Replace in this run
                        run.text = run.text.replace(placeholder_text, str(value))
                    elif placeholder_text in full_text:
                        # Placeholder might span multiple runs
                        # Rebuild paragraph text and replace
                        new_text = full_text.replace(placeholder_text, str(value))
                        
                        # Clear existing runs
                        for run in runs:
                            run.text = ''
                        
                        # Add new text to first run
                        if runs:
                            runs[0].text = new_text
                        else:
                            para.add_run(new_text)
                        
                        break
                
                # Update full text for next iteration
                full_text = para.text
    
    def validate_form_data(self, form_data: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        Validate that form data contains all required placeholders.
        
        Args:
            form_data: Dictionary of form data
        
        Returns:
            Tuple of (is_valid, missing_placeholders)
        
        Example:
            >>> engine = TemplateEngine(template_id=1)
            >>> is_valid, missing = engine.validate_form_data(form_data)
            >>> if not is_valid:
            ...     print(f"Missing: {', '.join(missing)}")
        """
        missing = []
        
        for placeholder in self.placeholders:
            value = self._get_nested_value(form_data, placeholder)
            if value is None or value == '':
                missing.append(placeholder)
        
        return len(missing) == 0, missing
    
    def get_placeholder_info(self) -> Dict[str, Any]:
        """
        Get information about template placeholders.
        
        Returns:
            Dictionary with placeholder statistics and groupings
        
        Example:
            >>> engine = TemplateEngine(template_id=1)
            >>> info = engine.get_placeholder_info()
            >>> print(f"Total placeholders: {info['total']}")
            >>> print(f"Sections: {', '.join(info['sections'])}")
        """
        # Group placeholders by section (first part before first dot)
        sections = {}
        for placeholder in self.placeholders:
            parts = placeholder.split('.')
            section = parts[0] if parts else 'root'
            
            if section not in sections:
                sections[section] = []
            sections[section].append(placeholder)
        
        return {
            'total': self.placeholder_count,
            'placeholders': self.placeholders,
            'sections': list(sections.keys()),
            'by_section': sections,
            'template_name': self.template.name,
            'template_id': self.template.id
        }


def extract_placeholders_from_file(file_path: str) -> List[str]:
    """
    Utility function to extract placeholders from a Word file without a template record.
    
    Args:
        file_path: Path to Word document
    
    Returns:
        List of placeholder names
    
    Example:
        >>> placeholders = extract_placeholders_from_file('/path/to/template.docx')
        >>> print(f"Found {len(placeholders)} placeholders")
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")
    
    doc = Document(file_path)
    placeholders = set()
    pattern = r'\{\{([a-zA-Z0-9_\.]+)\}\}'
    
    # Scan all text locations
    for para in doc.paragraphs:
        matches = re.findall(pattern, para.text)
        placeholders.update(matches)
    
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for para in cell.paragraphs:
                    matches = re.findall(pattern, para.text)
                    placeholders.update(matches)
    
    for section in doc.sections:
        for para in section.header.paragraphs:
            matches = re.findall(pattern, para.text)
            placeholders.update(matches)
        for para in section.footer.paragraphs:
            matches = re.findall(pattern, para.text)
            placeholders.update(matches)
    
    return sorted(placeholders)

