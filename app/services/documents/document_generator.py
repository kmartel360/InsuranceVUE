"""
Commercial Application Document Generator

Creates filled commercial application documents from wizard data using database-driven field mappings
"""
from docx import Document as DocxDocument
from docx.text.paragraph import Paragraph
from datetime import datetime, date
import logging
import os
import uuid
from pathlib import Path
from models import db, Document, DocumentCategory, CoverageTemplate, FormComponent
import json

log = logging.getLogger(__name__)

class CommercialApplicationGenerator:
    """Generate filled commercial application documents using database-driven field mappings"""
    
    def __init__(self):
        self.base_dir = Path(__file__).parent.parent.parent.parent  # project root (4 levels up from app/services/documents/)
        self.template_dir = self.base_dir / 'docs' / 'commercialapplication'
        # Documents are saved to client-specific folders, not a global generated_documents folder
        self.client_docs_base = self.base_dir / 'docs' / 'clientdocuments'
    
    def _get_or_create_document_category(self):
        """Get or create the Commercial Application document category"""
        category = DocumentCategory.query.filter_by(
            name='Commercial Application'
        ).first()
        
        if not category:
            category = DocumentCategory(
                name='Commercial Application',
                description='Generated commercial insurance application documents',
                category_type='client_document',
                requires_policy=False,
                sort_order=10,
                is_active=True
            )
            db.session.add(category)
            db.session.commit()
        
        return category
    
    def _format_checkbox(self, value):
        """Convert boolean to checkbox symbol"""
        if isinstance(value, bool):
            return '\u2612' if value else '\u2610'  
        if isinstance(value, str):
            return '\u2612' if value.lower() in ['true', 'yes', '1'] else '\u2610'
        return '\u2610'  # Default to unchecked

    def _format_date(self, value):
        """Format an ISO date string to a human-readable date for documents"""
        if not value:
            return ''
        try:
            s = str(value).rstrip('Z').split('+')[0]  # strip timezone suffix
            dt = datetime.fromisoformat(s) if 'T' in s else datetime.strptime(s, '%Y-%m-%d')
            return dt.strftime('%B %d, %Y')
        except (ValueError, AttributeError):
            return str(value)
    
    def _build_replacements_from_database(self, application_type_id, form_data):
        """
        Build template replacements dynamically from FormComponent fields in database.
        
        Args:
            application_type_id: ID of the CoverageTemplate
            form_data: Dictionary with form data (nested structure by section)
            
        Returns:
            Dictionary mapping placeholder variables to values
        """
        replacements = {}
        
        # Get the application type with wizard configuration
        app_type = CoverageTemplate.query.get(application_type_id)
        if not app_type or not app_type.section_config:
            import logging
            logging.getLogger(__name__).warning("No section_config found for CoverageTemplate %s", application_type_id)
            return replacements
        
        log.debug("[docgen] form_data keys: %s", list(form_data.keys()))
        
        section_config = app_type.section_config
        steps = section_config.get('steps', [])
        
        # Collect all section IDs from all steps
        section_ids = []
        for step in steps:
            components = step.get('components', [])
            section_ids.extend(components)
        
        # Load all sections and their fields
        sections = FormComponent.query.filter(FormComponent.id.in_(section_ids)).all()
        
        for section in sections:
            if not section.field_schema:
                log.debug("[docgen] section %s (%s): no field_schema — skipped", section.code, section.section_type)
                continue
            
            section_code = section.code
            
            # Handle both field_schema formats:
            # 1. Dict with 'fields' key: {"fields": [...], "type": "form_group", "version": "1.0"}
            # 2. List directly: [{"name": "...", "type": "..."}]
            if isinstance(section.field_schema, dict):
                fields = section.field_schema.get('fields', [])
            elif isinstance(section.field_schema, list):
                fields = section.field_schema
            else:
                pass  # unknown field_schema format — skip
                continue
            
            log.debug("[docgen] section %s (%s): %d fields, form_data key present: %s",
                      section_code, section.section_type, len(fields), section_code in form_data)
            
            # Get the section data from form_data
            # Handle both old (flat) and new (nested) structures:
            # Old: form_data['broker_branch'] = 'value'
            # New: form_data['broker_info']['broker_branch'] = 'value'
            section_data = form_data.get(section_code, {})
            
            # Check if this is a repeater section FIRST (before fallback logic)
            is_repeater = section.section_type == 'repeater' or (isinstance(section.field_schema, dict) and section.field_schema.get('type') == 'repeater')
            
            # Handle repeater sections differently
            if is_repeater:
                # Repeater data should be an array of row objects
                # Example: form_data['commercial_revenue_breakdown_table'] = [{"operation": "Plumbing", "revenue": 50000}, ...]
                repeater_rows = section_data if isinstance(section_data, list) else []

                # Generate placeholders for rows 1..max_rows (even if empty) so
                # Word template tags are never left unreplaced. max_rows comes
                # from the section's own field_schema — falls back to 10 for
                # sections that don't specify one.
                schema_max_rows = section.field_schema.get('max_rows') if isinstance(section.field_schema, dict) else None
                MAX_REPEATER_ROWS = schema_max_rows or 10
                
                # Generate numbered placeholders for each field
                for field in fields:
                    field_name = field.get('name')
                    if not field_name:
                        continue
                    
                    # Strip any prefix from field name
                    clean_field_name = field_name.split('.')[-1] if '.' in field_name else field_name
                    
                    # Create placeholders for rows 1-10
                    for i in range(1, MAX_REPEATER_ROWS + 1):
                        placeholder = f'{{{{{clean_field_name}_{i}}}}}'
                        
                        # Get value from row if it exists, otherwise empty string
                        value = ''
                        if i <= len(repeater_rows):
                            row = repeater_rows[i - 1]
                            # Try both prefixed and clean field names in row data
                            value = row.get(field_name, '') if isinstance(row, dict) else ''
                            if not value and isinstance(row, dict):
                                value = row.get(clean_field_name, '')
                        
                        if field.get('type') == 'date':
                            replacements[placeholder] = self._format_date(value)
                        else:
                            replacements[placeholder] = str(value) if value else ''

                continue  # Skip normal field processing for repeaters
            
            # If section_data is not a dict OR is an empty dict (flat structure), use form_data root
            if not isinstance(section_data, dict) or not section_data:
                section_data = form_data
            
            # Normal (non-repeater) field processing
            for field in fields:
                # Use correct field names from schema ('name' not 'field_name', 'type' not 'field_type')
                field_name = field.get('name')
                field_type = field.get('type')
                
                if not field_name:
                    continue
                
                # Skip label fields - they're just for UI display, no data/placeholders
                if field_type == 'label':
                    continue
                
                # Strip any prefix from field name (e.g., "location.city" -> "city")
                # Some sections have prefixes like "location.", "coverage.", etc.
                clean_field_name = field_name.split('.')[-1] if '.' in field_name else field_name
                
                # Simple rule: field name = Word placeholder
                # Example: field 'broker_branch' -> {{broker_branch}}
                # Example: field 'location.city' -> {{city}}
                placeholder = f'{{{{{clean_field_name}}}}}'
                
                # Get value from nested form_data structure, or fall back to top-level
                # Try both the original field_name (with prefix) and clean name (without prefix)
                value = section_data.get(field_name, '')
                if not value:
                    value = section_data.get(clean_field_name, '')
                if not value and section_data != form_data:
                    # Try top-level for old format compatibility
                    value = form_data.get(field_name, '')
                    if not value:
                        value = form_data.get(clean_field_name, '')
                
                log.debug("[docgen]   field %s (%s) -> placeholder %s -> value %r", field_name, field_type, placeholder, value)
                
                # Handle checkbox fields - convert to checkbox symbols
                if field_type == 'checkbox':
                    # For checkbox fields, create chk_ prefix with clean name
                    chk_placeholder = f'{{{{chk_{clean_field_name}}}}}'
                    replacements[chk_placeholder] = self._format_checkbox(value)
                elif field_type == 'switch':
                    # Add text placeholder (for {{field_name}})
                    replacements[placeholder] = 'Yes' if value else 'No'
                    # Also add checkbox placeholders for yes/no options
                    replacements[f'{{{{chk_{clean_field_name}_yes}}}}'] = self._format_checkbox(value is True)
                    replacements[f'{{{{chk_{clean_field_name}_no}}}}'] = self._format_checkbox(value is False)
                elif field_type == 'radio':
                    # Handle radio fields - generate text AND checkbox placeholders (like switch)
                    # Add text placeholder showing the selected value
                    replacements[placeholder] = str(value) if value else ''
                    
                    # Also generate separate checkbox placeholders for each option
                    options = field.get('options', [])
                    # Use clean field name (without prefix)
                    base_name = clean_field_name.replace('chk_', '') if clean_field_name.startswith('chk_') else clean_field_name
                    
                    for option in options:
                        # Options may be plain strings or {label, value} dicts (from VisualBuilder)
                        if isinstance(option, dict):
                            option_str = str(option.get('value', option.get('label', '')))
                        else:
                            option_str = str(option)
                        # Normalize option to match placeholder format
                        option_normalized = option_str.lower().replace(' ', '_').replace('-', '_')
                        option_placeholder = f'chk_{base_name}_{option_normalized}'
                        # Check if this option matches the selected value
                        is_selected = str(value).lower() == option_str.lower() if value else False
                        replacements[f'{{{{{option_placeholder}}}}}'] = self._format_checkbox(is_selected)
                elif field_type == 'select' and clean_field_name.endswith('_yes_no'):
                    # Handle Yes/No fields with separate checkboxes
                    base_name = clean_field_name.replace('_yes_no', '')
                    replacements[f'{{{{chk_{base_name}_yes}}}}'] = self._format_checkbox(value == 'Yes')
                    replacements[f'{{{{chk_{base_name}_no}}}}'] = self._format_checkbox(value == 'No')
                else:
                    # Regular field - convert to string
                    if value is None:
                        replacements[placeholder] = ''
                    elif field_type == 'date':
                        replacements[placeholder] = self._format_date(value)
                    elif isinstance(value, (list, dict)):
                        # Handle complex types - convert to JSON string or empty
                        replacements[placeholder] = json.dumps(value) if value else ''
                    else:
                        replacements[placeholder] = str(value)
        
        # STEP 2: Add reverse mappings for unmapped data fields
        # If form_data has fields not yet processed, try to add them with their own names
        for data_key, data_value in form_data.items():
            # Skip nested objects and special keys
            if isinstance(data_value, (dict, list)) or data_key in ['status', 'basic_info', 'business_info', 'claims', 'coverage', 'premises', 'protection', 'additional_interests']:
                continue
            
            # Create placeholder from data key
            placeholder = f'{{{{{data_key}}}}}'
            
            # Only add if not already in replacements
            if placeholder not in replacements:
                replacements[placeholder] = str(data_value) if data_value else ''
        
        log.debug("[docgen] total replacements built: %d", len(replacements))
        return replacements
    
    def _replace_placeholders_in_document(self, doc, replacements):
        """
        Replace all placeholders in document with values.
        Searches paragraphs, tables, headers, footers, text boxes, and shapes.
        
        Args:
            doc: DocxDocument instance
            replacements: Dictionary mapping placeholder to value
        """
        from docx.text.paragraph import Paragraph
        
        replaced_count = 0
        
        # Replace text in paragraphs
        for paragraph in doc.paragraphs:
            # Build full text from all runs to catch split placeholders
            full_text = ''.join(run.text for run in paragraph.runs)
            for key, value in replacements.items():
                if key in full_text:
                    if self._replace_text_in_paragraph(paragraph, key, str(value)):
                        replaced_count += 1
                        # Rebuild full_text after replacement
                        full_text = ''.join(run.text for run in paragraph.runs)
        
        # Replace text in tables
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    for paragraph in cell.paragraphs:
                        # Build full text from all runs
                        full_text = ''.join(run.text for run in paragraph.runs)
                        for key, value in replacements.items():
                            if key in full_text:
                                if self._replace_text_in_paragraph(paragraph, key, str(value)):
                                    replaced_count += 1
                                    # Rebuild full_text after replacement
                                    full_text = ''.join(run.text for run in paragraph.runs)
        
        # Replace text in headers and footers
        for section in doc.sections:
            # Header
            for paragraph in section.header.paragraphs:
                full_text = ''.join(run.text for run in paragraph.runs)
                for key, value in replacements.items():
                    if key in full_text:
                        if self._replace_text_in_paragraph(paragraph, key, str(value)):
                            replaced_count += 1
                            full_text = ''.join(run.text for run in paragraph.runs)
            
            # Header tables
            for table in section.header.tables:
                for row in table.rows:
                    for cell in row.cells:
                        for paragraph in cell.paragraphs:
                            full_text = ''.join(run.text for run in paragraph.runs)
                            for key, value in replacements.items():
                                if key in full_text:
                                    if self._replace_text_in_paragraph(paragraph, key, str(value)):
                                        replaced_count += 1
                                        full_text = ''.join(run.text for run in paragraph.runs)
            
            # Footer
            for paragraph in section.footer.paragraphs:
                full_text = ''.join(run.text for run in paragraph.runs)
                for key, value in replacements.items():
                    if key in full_text:
                        if self._replace_text_in_paragraph(paragraph, key, str(value)):
                            replaced_count += 1
                            full_text = ''.join(run.text for run in paragraph.runs)
            
            # Footer tables
            for table in section.footer.tables:
                for row in table.rows:
                    for cell in row.cells:
                        for paragraph in cell.paragraphs:
                            full_text = ''.join(run.text for run in paragraph.runs)
                            for key, value in replacements.items():
                                if key in full_text:
                                    if self._replace_text_in_paragraph(paragraph, key, str(value)):
                                        replaced_count += 1
                                        full_text = ''.join(run.text for run in paragraph.runs)
        
        # Replace text in text boxes (shapes)
        try:
            # Use findall with proper namespace handling
            w_ns = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
            
            # Find all text box content elements
            for shape in doc.element.body.findall(f'.//{w_ns}txbxContent'):
                # Find all paragraphs within the text box
                for p_element in shape.findall(f'.//{w_ns}p'):
                    try:
                        # Create a paragraph object from the element
                        paragraph = Paragraph(p_element, None)
                        
                        # Build full text from all runs
                        full_text = ''.join(run.text for run in paragraph.runs)
                        for key, value in replacements.items():
                            if key in full_text:
                                if self._replace_text_in_paragraph(paragraph, key, str(value)):
                                    replaced_count += 1
                                    full_text = ''.join(run.text for run in paragraph.runs)
                    except Exception:
                        pass  # skip unprocessable text boxes
        except Exception:
            pass

        return replaced_count

    def _replace_text_in_paragraph(self, paragraph, placeholder: str, value: str) -> bool:
        """Replace a placeholder that may be split across multiple runs in a paragraph.

        Consolidates all run text, replaces the placeholder, then redistributes the
        result back into the runs preserving the formatting of the first matching run.
        Returns True if a replacement was made.
        """
        full_text = ''.join(run.text for run in paragraph.runs)
        if placeholder not in full_text:
            return False

        new_text = full_text.replace(placeholder, value)

        # Clear all runs and put the entire replaced text into the first run
        for i, run in enumerate(paragraph.runs):
            run.text = new_text if i == 0 else ''

        return True

    def generate(self, application, uploaded_by='system'):
        """
        Generate a filled Word document from application data by filling template
        
        Args:
            application: CommercialApplication model instance
            uploaded_by: Username of person generating the document
            
        Returns:
            tuple: (output_path: str, document: Document) - Path to file and Document record
        """
        # Get form data
        form_data = application.form_data or {}
        
        # Get application type from database to access template info
        app_type = CoverageTemplate.query.get(application.application_type_id)
        if not app_type:
            raise ValueError(f"CoverageTemplate {application.application_type_id} not found")
        
        # Get the template from application type
        if not app_type.template:
            raise ValueError(f"No template configured for CoverageTemplate '{app_type.name}'")
        
        template = app_type.template
        readable_type = app_type.name
        
        # Use the template file path from the database
        template_path = Path(template.file_path)
        if not template_path.is_absolute():
            template_path = self.base_dir / template.file_path

        if not template_path.exists():
            # Fallback: if stored as absolute path from another host, try relative to base_dir
            fallback = self.base_dir / Path(template.file_path).name
            fallback2 = self.base_dir / 'instance' / 'document_templates' / Path(template.file_path).name
            if fallback.exists():
                template_path = fallback
            elif fallback2.exists():
                template_path = fallback2
            else:
                import logging
                logger = logging.getLogger(__name__)
                # List the template directory to help diagnose filename mismatches
                template_dir = self.base_dir / 'instance' / 'document_templates'
                dir_contents = sorted(str(p.name) for p in template_dir.iterdir()) if template_dir.exists() else ['<directory missing>']
                logger.error(
                    "Template not found. stored=%r resolved=%r base_dir=%r dir=%r contents=%r",
                    template.file_path, str(template_path), str(self.base_dir), str(template_dir), dir_contents,
                )
                raise FileNotFoundError(
                    f"Template file not found: {template_path.name!r}. "
                    f"base_dir={self.base_dir}. "
                    f"Files in template dir: {dir_contents}"
                )

        template_path = template_path.resolve()  # absolute path required by pdftk subprocess
        
        # Build replacements dynamically from database fields
        replacements = self._build_replacements_from_database(application.application_type_id, form_data)

        # Detect file type from extension — more reliable than a DB column that may not be set
        is_pdf = template_path.suffix.lower() == '.pdf'
        if is_pdf:
            from app.utils.documents.template_service import TemplateService

            # Strip {{...}} wrappers → bare AcroForm field names
            context = {
                k[2:-2]: v
                for k, v in replacements.items()
                if k.startswith('{{') and k.endswith('}}')
            }

            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            client_code = application.client_customer_code

            from models import Client
            from app.utils.document_service import DocumentService

            client_name = None
            client = Client.query.filter_by(customer_code=client_code).first()
            if client:
                client_name = client.name or client_code

            sanitized_client_name = DocumentService.sanitize_client_name(client_name) if client_name else None
            filename_parts = ['CommercialApp']
            if sanitized_client_name:
                filename_parts.append(sanitized_client_name)
            filename_parts.append(client_code)
            filename_parts.append(timestamp)
            filename_parts.append(str(uuid.uuid4())[:8])

            output_filename = '_'.join(filename_parts) + '.pdf'
            output_dir = DocumentService.build_client_directory_path(
                client_customer_code=client_code,
                client_name=client_name,
                policy_number=None,
            )
            DocumentService.ensure_directory(output_dir)
            output_path = output_dir / output_filename

            TemplateService.fill_pdf_form(str(template_path), context, str(output_path))

            # Merge PDF sign-offs onto the generated PDF
            signoff_ids = form_data.get('selected_signoffs') or []
            if signoff_ids:
                self._append_pdf_signoffs(str(output_path), signoff_ids)

            DocumentService.set_file_permissions(output_path)

            file_size = os.path.getsize(str(output_path))
            category = self._get_or_create_document_category()
            relative_path = output_path.relative_to(self.base_dir)

            metadata = {
                'application_id': application.id,
                'application_type': readable_type,
                'generated_from': 'commercial_application_wizard',
                'template_used': template.name,
            }
            document = Document(
                document_type='client',
                client_customer_code=client_code,
                policy_id=None,
                document_category_id=category.id,
                filename=output_filename,
                stored_filename=output_filename,
                file_path=str(relative_path),
                file_size=file_size,
                mime_type='application/pdf',
                uploaded_by=uploaded_by,
                uploaded_at=date.today(),
                notes=f'Generated from {readable_type} application',
                metadata_json=json.dumps(metadata),
            )
            db.session.add(document)
            db.session.commit()
            self._record_activity(application, document, readable_type, template)
            application.generated_document_id = document.id
            db.session.commit()
            return str(output_path), document

        # ── DOCX path (original) ──────────────────────────────────────────────
        # Open the template document
        doc = DocxDocument(str(template_path))

        # Replace all placeholders in the document
        self._replace_placeholders_in_document(doc, replacements)

        signoff_ids = form_data.get('selected_signoffs') or []

        # Generate output filename with client name
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        client_code = application.client_customer_code

        from models import Client
        from app.utils.document_service import DocumentService

        client_name = None
        client = Client.query.filter_by(customer_code=client_code).first()
        if client:
            client_name = client.name or client.customer_code

        sanitized_client_name = DocumentService.sanitize_client_name(client_name) if client_name else None
        filename_parts = ['CommercialApp']
        if sanitized_client_name:
            filename_parts.append(sanitized_client_name)
        filename_parts.append(client_code)
        filename_parts.append(timestamp)
        filename_parts.append(str(uuid.uuid4())[:8])

        output_dir = DocumentService.build_client_directory_path(
            client_customer_code=client_code,
            client_name=client_name,
            policy_number=None,
        )
        DocumentService.ensure_directory(output_dir)

        # Always convert to PDF via LibreOffice — consistent output regardless of template format.
        tmp_docx = output_dir / ('_tmp_' + '_'.join(filename_parts) + '.docx')
        doc.save(str(tmp_docx))
        try:
            pdf_path = self._convert_docx_to_pdf(str(tmp_docx), str(output_dir))
        finally:
            try:
                tmp_docx.unlink()
            except OSError:
                pass
        output_filename = '_'.join(filename_parts) + '.pdf'
        output_path = output_dir / output_filename
        if str(pdf_path) != str(output_path):
            os.replace(pdf_path, str(output_path))
        if signoff_ids:
            self._append_pdf_signoffs(str(output_path), signoff_ids)
        mime_type = 'application/pdf'

        DocumentService.set_file_permissions(output_path)

        file_size = os.path.getsize(str(output_path))
        category = self._get_or_create_document_category()
        relative_path = output_path.relative_to(self.base_dir)

        metadata = {
            'application_id': application.id,
            'application_type': readable_type,
            'generated_from': 'commercial_application_wizard',
            'template_used': template.name,
        }

        document = Document(
            document_type='client',
            client_customer_code=application.client_customer_code,
            policy_id=None,
            document_category_id=category.id,
            filename=output_filename,
            stored_filename=output_filename,
            file_path=str(relative_path),
            file_size=file_size,
            mime_type=mime_type,
            uploaded_by=uploaded_by,
            uploaded_at=date.today(),
            notes=f'Generated from {readable_type} application',
            metadata_json=json.dumps(metadata),
        )

        db.session.add(document)
        db.session.commit()

        self._record_activity(application, document, readable_type, template)

        application.generated_document_id = document.id
        db.session.commit()

        return str(output_path), document

    def _convert_docx_to_pdf(self, docx_path: str, output_dir: str) -> str:
        """Convert a docx file to PDF using LibreOffice headless. Returns the pdf path."""
        import subprocess
        result = subprocess.run(
            ['libreoffice', '--headless', '--convert-to', 'pdf', '--outdir', output_dir, docx_path],
            capture_output=True, text=True, timeout=120,
        )
        if result.returncode != 0:
            raise RuntimeError(f"LibreOffice conversion failed: {result.stderr or result.stdout}")
        pdf_path = os.path.splitext(docx_path)[0] + '.pdf'
        if not os.path.exists(pdf_path):
            raise RuntimeError(f"LibreOffice did not produce expected output: {pdf_path}")
        return pdf_path

    def _append_pdf_signoffs(self, output_path: str, signoff_ids: list) -> None:
        """Merge PDF sign-off files onto an existing PDF in-place using pypdf."""
        try:
            from pypdf import PdfWriter, PdfReader
            from models import CommAppSignOff
        except ImportError as e:
            log.warning("pypdf not available, PDF sign-offs skipped: %s", e)
            return

        writer = PdfWriter()
        with open(output_path, 'rb') as f:
            reader = PdfReader(f)
            for page in reader.pages:
                writer.add_page(page)

        appended = 0
        for sid in signoff_ids:
            try:
                signoff = CommAppSignOff.query.get(sid)
                if not signoff or not os.path.exists(signoff.stored_path):
                    log.warning("Sign-off ID %s not found or file missing, skipping", sid)
                    continue
                if not signoff.stored_path.lower().endswith('.pdf'):
                    log.warning("Sign-off ID %s is not a PDF (%s), cannot merge into PDF output", sid, signoff.stored_path)
                    continue
                with open(signoff.stored_path, 'rb') as f:
                    reader = PdfReader(f)
                    for page in reader.pages:
                        writer.add_page(page)
                appended += 1
            except Exception as e:
                log.warning("Failed to append PDF sign-off %s: %s", sid, e)

        if appended:
            tmp = output_path + '.tmp'
            with open(tmp, 'wb') as f:
                writer.write(f)
            os.replace(tmp, output_path)

    def _append_signoffs(self, master_doc, signoff_ids: list, replacements: dict) -> None:
        """Merge selected sign-off docxs into master_doc in-place using docxcompose."""
        try:
            from docxcompose.composer import Composer
            from models import CommAppSignOff
        except ImportError as e:
            log.warning("docxcompose not available, sign-offs skipped: %s", e)
            return

        composer = Composer(master_doc)
        for sid in signoff_ids:
            try:
                signoff = CommAppSignOff.query.get(sid)
                if not signoff or not os.path.exists(signoff.stored_path):
                    log.warning("Sign-off ID %s not found or file missing, skipping", sid)
                    continue
                so_doc = DocxDocument(signoff.stored_path)
                self._replace_placeholders_in_document(so_doc, replacements)
                composer.append(so_doc)
            except Exception as e:
                log.warning("Failed to append sign-off %s: %s", sid, e)

    def _record_activity(self, application, document, readable_type, template):
        """Create a ClientActivity record for document generation; failures are non-fatal."""
        import logging
        from models import ClientActivity
        from app.auth import get_current_user

        current_user = None
        try:
            current_user = get_current_user()
        except Exception:
            pass

        try:
            activity = ClientActivity(
                activity_type='document_generated',
                source='system',
                title=f'Application Generated: {readable_type}',
                description=f'Generated from template: {template.name}',
                status='closed',
                priority='low',
                client_customer_code=application.client_customer_code,
                related_document_id=document.id,
                created_by_user_id=current_user.id if current_user else None,
            )
            db.session.add(activity)
            db.session.commit()
        except Exception:
            logging.getLogger(__name__).exception("Failed to create activity for document generation")
            db.session.rollback()
    
