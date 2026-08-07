"""
Commercial Application Document Generator

Creates filled commercial application documents from wizard data using database-driven field mappings
"""
from docx import Document as DocxDocument
from docx.text.paragraph import Paragraph
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from datetime import datetime, date
import os
import uuid
from pathlib import Path
from models import db, Document, DocumentCategory, ApplicationType, FormComponent
import json


class CommercialApplicationGenerator:
    """Generate filled commercial application documents using database-driven field mappings"""
    
    # Field name mapping: old template names -> new schema names
    FIELD_NAME_MAPPING = {
        'applicant_name': 'applicant_name_position',
        'applicant_title': 'applicant_name_position',  # Combined field
        'broker_name': 'broker_name',
        'broker_phone': 'broker_phone', 
        'broker_branch': 'broker_branch',
        'broker_email': 'broker_email',
        # Add more mappings as needed
    }
    
    def __init__(self):
        self.base_dir = Path(__file__).parent.parent.parent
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
    
    def _build_replacements_from_database(self, application_type_id, form_data):
        """
        Build template replacements dynamically from FormComponent fields in database.
        
        Args:
            application_type_id: ID of the ApplicationType
            form_data: Dictionary with form data (nested structure by section)
            
        Returns:
            Dictionary mapping placeholder variables to values
        """
        replacements = {}
        
        # Get the application type with wizard configuration
        app_type = ApplicationType.query.get(application_type_id)
        if not app_type or not app_type.wizard_config:
            print(f"Warning: No wizard_config found for ApplicationType {application_type_id}")
            return replacements
        
        wizard_config = app_type.wizard_config
        steps = wizard_config.get('steps', [])
        print(f"DEBUG: Found {len(steps)} steps in wizard_config")
        
        # Collect all section IDs from all steps
        section_ids = []
        for step in steps:
            components = step.get('components', [])
            section_ids.extend(components)
        print(f"DEBUG: Collected section IDs: {section_ids}")
        
        # Load all sections and their fields
        sections = FormComponent.query.filter(FormComponent.id.in_(section_ids)).all()
        print(f"DEBUG: Loaded {len(sections)} sections from database")
        
        for section in sections:
            if not section.field_schema:
                continue
            
            section_code = section.code
            print(f"DEBUG: Processing section '{section.name}' (code: {section_code})")
            
            # Handle both field_schema formats:
            # 1. Dict with 'fields' key: {"fields": [...], "type": "form_group", "version": "1.0"}
            # 2. List directly: [{"name": "...", "type": "..."}]
            if isinstance(section.field_schema, dict):
                fields = section.field_schema.get('fields', [])
            elif isinstance(section.field_schema, list):
                fields = section.field_schema
            else:
                print(f"Warning: Unknown field_schema format for section {section_code}")
                continue
            
            print(f"DEBUG: Section {section_code} has {len(fields)} fields")
            
            # Get the section data from form_data
            # Handle both old (flat) and new (nested) structures:
            # Old: form_data['broker_branch'] = 'value'
            # New: form_data['broker_info']['broker_branch'] = 'value'
            section_data = form_data.get(section_code, {})
            print(f"DEBUG: section_data for {section_code}: {type(section_data)} - {section_data if isinstance(section_data, dict) and len(str(section_data)) < 200 else '(too long to display)'}")
            
            # Check if this is a repeater section FIRST (before fallback logic)
            is_repeater = section.section_type == 'repeater' or (isinstance(section.field_schema, dict) and section.field_schema.get('type') == 'repeater')
            
            # Handle repeater sections differently
            if is_repeater:
                # Repeater data should be an array of row objects
                # Example: form_data['commercial_revenue_breakdown_table'] = [{"operation": "Plumbing", "revenue": 50000}, ...]
                repeater_rows = section_data if isinstance(section_data, list) else []
                print(f"DEBUG: Found repeater section with {len(repeater_rows)} rows")
                
                # Always generate placeholders for rows 1-10 (even if empty)
                # This prevents Word template tags from being left unreplaced
                MAX_REPEATER_ROWS = 10
                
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
                        
                        replacements[placeholder] = str(value) if value else ''
                        if i <= len(repeater_rows) and value:
                            print(f"  Added repeater: {placeholder} → {str(value)[:50]}")
                
                continue  # Skip normal field processing for repeaters
            
            # If section_data is not a dict OR is an empty dict (flat structure), use form_data root
            if not isinstance(section_data, dict) or not section_data:
                print(f"DEBUG: Using form_data root for section {section_code} (fallback triggered)")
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
                
                # Handle checkbox fields - convert to checkbox symbols
                if field_type == 'checkbox':
                    # For checkbox fields, create chk_ prefix with clean name
                    chk_placeholder = f'{{{{chk_{clean_field_name}}}}}'
                    replacements[chk_placeholder] = self._format_checkbox(value)
                elif field_type == 'switch':
                    # Switch fields are boolean but need Yes/No text AND checkbox symbols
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
                    elif isinstance(value, (list, dict)):
                        # Handle complex types - convert to JSON string or empty
                        replacements[placeholder] = json.dumps(value) if value else ''
                    else:
                        replacements[placeholder] = str(value)
        
        # STEP 2: Add reverse mappings for unmapped data fields
        # If form_data has fields not yet processed, try to add them with their own names
        print(f"\nDEBUG: Adding reverse mappings for unmapped fields...")
        for data_key, data_value in form_data.items():
            # Skip nested objects and special keys
            if isinstance(data_value, (dict, list)) or data_key in ['status', 'basic_info', 'business_info', 'claims', 'coverage', 'premises', 'protection', 'additional_interests']:
                continue
            
            # Create placeholder from data key
            placeholder = f'{{{{{data_key}}}}}'
            
            # Only add if not already in replacements
            if placeholder not in replacements:
                replacements[placeholder] = str(data_value) if data_value else ''
                print(f"  Added: {placeholder} → {str(data_value)[:50]}")
        
        print(f"\nBuilt {len(replacements)} total replacements")
        
        # DEBUG: Show first 20 replacements built
        print("\nDEBUG: Sample of replacements built:")
        for i, (placeholder, value) in enumerate(list(replacements.items())[:20]):
            display_value = value[:50] if len(str(value)) > 50 else value
            print(f"  {placeholder} → {display_value}")
        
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
        
        print(f"\nDEBUG - Starting replacements. Total placeholders: {len(replacements)}")
        replaced_count = 0
        
        # Replace text in paragraphs
        for paragraph in doc.paragraphs:
            # Build full text from all runs to catch split placeholders
            full_text = ''.join(run.text for run in paragraph.runs)
            for key, value in replacements.items():
                if key in full_text:
                    if self._replace_text_in_paragraph(paragraph, key, str(value)):
                        replaced_count += 1
                        print(f"  Replaced '{key}' with '{value}' in paragraph")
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
                                    print(f"  Replaced '{key}' with '{value}' in table")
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
                            print(f"  Replaced '{key}' in header")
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
                            print(f"  Replaced '{key}' in footer")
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
        print(f"DEBUG - Processing text boxes/shapes...")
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
                                    print(f"  Replaced '{key}' with '{value}' in text box")
                                    # Rebuild full_text after replacement
                                    full_text = ''.join(run.text for run in paragraph.runs)
                    except Exception as e:
                        print(f"  Warning: Could not process text box paragraph: {e}")
            print(f"DEBUG - Finished processing text boxes")
        except Exception as e:
            print(f"  Warning: Could not process text boxes: {e}")
        
        print(f"DEBUG - Total replacements made: {replaced_count}")
        return replaced_count
    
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
        app_type = ApplicationType.query.get(application.application_type_id)
        if not app_type:
            raise ValueError(f"ApplicationType {application.application_type_id} not found")
        
        # Get the template from application type
        if not app_type.template:
            raise ValueError(f"No template configured for ApplicationType '{app_type.name}'")
        
        template = app_type.template
        readable_type = app_type.name
        
        # Use the template file path from the database
        template_path = Path(template.file_path)
        
        if not template_path.exists():
            # Try relative to base_dir if not absolute
            template_path = self.base_dir / template.file_path
            
        if not template_path.exists():
            raise FileNotFoundError(f"Template file not found: {template.file_path}")
        
        # Build replacements dynamically from database fields
        replacements = self._build_replacements_from_database(application.application_type_id, form_data)

        # ── PDF AcroForm path ─────────────────────────────────────────────────
        is_pdf = getattr(template, 'template_type', 'docx') == 'pdf_form'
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
            return str(output_path), document

        # ── DOCX path (original) ──────────────────────────────────────────────
        # Open the template document
        doc = DocxDocument(str(template_path))

        # Replace all placeholders in the document
        self._replace_placeholders_in_document(doc, replacements)
        
        # Generate output filename with client name
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        client_code = application.client_customer_code
        
        # Get client name for filename
        from models import Client
        from app.utils.document_service import DocumentService
        
        client_name = None
        client = Client.query.filter_by(customer_code=client_code).first()
        if client:
                # Use client.name field directly
                client_name = client.name or client.customer_code
        # Build filename parts (use sanitized name)
        sanitized_client_name = DocumentService.sanitize_client_name(client_name) if client_name else None
        filename_parts = ['CommercialApp']
        if sanitized_client_name:
            filename_parts.append(sanitized_client_name)
        filename_parts.append(client_code)
        filename_parts.append(timestamp)
        
        # Add short UUID suffix to prevent collisions
        unique_suffix = str(uuid.uuid4())[:8]
        filename_parts.append(unique_suffix)
        
        output_filename = '_'.join(filename_parts) + '.docx'
        # Use same filename for both - makes file recognizable in filesystem
        stored_filename = output_filename
        
        # Use centralized path building and directory creation
        output_dir = DocumentService.build_client_directory_path(
            client_customer_code=client_code,
            client_name=client_name,
            policy_number=None  # Commercial apps go to general folder
        )
        DocumentService.ensure_directory(output_dir)
        output_path = output_dir / stored_filename
        
        # Save document to filesystem
        doc.save(str(output_path))
        DocumentService.set_file_permissions(output_path)

        # Get file size
        file_size = os.path.getsize(str(output_path))
        
        # Get or create document category
        category = self._get_or_create_document_category()
        
        # Create relative path from project root
        relative_path = output_path.relative_to(self.base_dir)
        
        # Get insured name from form data for filename
        insured_name = form_data.get('insured_info', {}).get('name', client_code)
        
        # Create metadata
        metadata = {
            'application_id': application.id,
            'application_type': readable_type,
            'generated_from': 'commercial_application_wizard',
            'template_used': template.name
        }
        
        # Create Document record
        document = Document(
            document_type='client',
            client_customer_code=application.client_customer_code,
            policy_id=None,  # No policy yet, this is an application
            document_category_id=category.id,
            filename=output_filename,
            stored_filename=stored_filename,
            file_path=str(relative_path),
            file_size=file_size,
            mime_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            uploaded_by=uploaded_by,
            uploaded_at=date.today(),
            notes=f'Generated from {readable_type} application',
            metadata_json=json.dumps(metadata)
        )
        
        db.session.add(document)
        db.session.commit()
        
        # Create activity for document generation
        print("=" * 80)
        print("DEBUG: Starting activity creation for document generation")
        print(f"Document ID: {document.id}")
        print(f"Client Customer Code: {application.client_customer_code}")
        
        from models import ClientActivity
        from app.auth import get_current_user
        
        current_user = None
        try:
            current_user = get_current_user()
            print(f"Current User: {current_user.id if current_user else 'None'}")
        except Exception as e:
            print(f"Error getting current user: {e}")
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
                created_by_user_id=current_user.id if current_user else None
            )
            print(f"Activity object created: {activity}")
            db.session.add(activity)
            print("Activity added to session")
            db.session.commit()
            print(f"Activity committed successfully! Activity ID: {activity.id}")
        except Exception:
            import logging
            logging.getLogger(__name__).exception("ERROR creating activity after document generation")
            # Don't fail the document generation if activity creation fails
            db.session.rollback()
        
        print("=" * 80)
        
        # Update application with generated document ID
        application.generated_document_id = document.id
        db.session.commit()
        
        return str(output_path), document
    
    
    def _fill_contractor_with_location_template(self, doc, form_data, application):
        """Fill the Contractors WITH Business Location template with data"""
        
        # Create a mapping of placeholder text to actual values
        replacements = {}
        
        # Step 1: Business Information
        broker_info = form_data.get('broker_info', {})
        replacements['{{broker_name}}'] = broker_info.get('name', '')
        replacements['{{broker_branch}}'] = broker_info.get('all_risks_branch', '')
        replacements['{{known_since_month}}'] = str(broker_info.get('known_since_month', ''))
        replacements['{{known_since_year}}'] = str(broker_info.get('known_since_year', ''))
        replacements['{{broker_phone}}'] = broker_info.get('phone', '')
        replacements['{{broker_email}}'] = broker_info.get('email', '')
        replacements['{{new_to_office}}'] = broker_info.get('new_to_office', '')
        
        # Debug logging
        print(f"DEBUG - Broker info mappings:")
        print(f"  broker_name: '{replacements['{{broker_name}}']}'")
        print(f"  broker_branch: '{replacements['{{broker_branch}}']}'")
        print(f"  broker_phone: '{replacements['{{broker_phone}}']}'")
        
        # Website review checkboxes
        reviewed_website = broker_info.get('reviewed_website', 'No')
        replacements['{{chk_website_yes}}'] = self._format_checkbox(reviewed_website == 'Yes')
        replacements['{{chk_website_no}}'] = self._format_checkbox(reviewed_website == 'No')
        
        insured_info = form_data.get('insured_info', {})
        replacements['{{arib_number}}'] = insured_info.get('arib_number', '')
        replacements['{{insured_name}}'] = insured_info.get('name', '')
        replacements['{{operating_name}}'] = insured_info.get('operating_name', '')
        
        # Debug logging
        print(f"DEBUG - Insured info mappings:")
        print(f"  arib_number: '{replacements['{{arib_number}}']}'")
        print(f"  insured_name: '{replacements['{{insured_name}}']}'")
        
        replacements['{{business_type}}'] = insured_info.get('business_type', '')
        replacements['{{year_established}}'] = str(insured_info.get('year_established', ''))
        replacements['{{cra_number}}'] = insured_info.get('cra_business_number', '')
        replacements['{{mailing_address}}'] = insured_info.get('mailing_address', '')
        replacements['{{city}}'] = insured_info.get('city', '')
        replacements['{{province}}'] = insured_info.get('province', '')
        replacements['{{postal_code}}'] = insured_info.get('postal_code', '')
        replacements['{{country}}'] = insured_info.get('country', '')
        replacements['{{phone}}'] = insured_info.get('phone', '')
        replacements['{{fax}}'] = insured_info.get('fax', '')
        replacements['{{email}}'] = insured_info.get('email', '')
        replacements['{{website}}'] = insured_info.get('website', '')
        replacements['{{credit_consent}}'] = 'Yes' if insured_info.get('credit_score_consent') else 'No'
        
        policy_info = form_data.get('policy_info', {})
        replacements['{{effective_date}}'] = policy_info.get('effective_date', '')
        replacements['{{expiry_date}}'] = policy_info.get('expiry_date', '')
        
        # Debug logging
        print(f"DEBUG - Policy info mappings:")
        print(f"  effective_date: '{replacements['{{effective_date}}']}'")
        print(f"  expiry_date: '{replacements['{{expiry_date}}']}'")
        
        # Step 2: Operations
        operations = form_data.get('operations', {})
        replacements['{{operations_description}}'] = operations.get('description', '')
        replacements['{{percentage_new}}'] = str(operations.get('percentage_new_work', ''))
        replacements['{{percentage_repair}}'] = str(operations.get('percentage_repair', ''))
        replacements['{{percentage_subcontracted}}'] = str(operations.get('percentage_subcontracted', ''))
        replacements['{{certificates_obtained}}'] = operations.get('subcontractors_certificates', '')
        
        # Revenue breakdown (map array to individual placeholders)
        revenue_breakdown = operations.get('revenue_breakdown', [])
        for i in range(1, 7):
            if i <= len(revenue_breakdown) and revenue_breakdown[i-1]:
                replacements[f'{{{{operation_{i}}}}}'] = revenue_breakdown[i-1].get('operation', '')
                amount = revenue_breakdown[i-1].get('amount')
                replacements[f'{{{{revenue_{i}}}}}'] = str(amount) if amount is not None else ''
            else:
                replacements[f'{{{{operation_{i}}}}}'] = ''
                replacements[f'{{{{revenue_{i}}}}}'] = ''
        
        # Subcontractor details
        replacements['{{subcontractor_min_limit}}'] = str(operations.get('subcontractor_minimum_limit', '') or '')
        replacements['{{subcontractor_work_type}}'] = operations.get('subcontractor_work_type', '')
        replacements['{{subcontractor_revenue}}'] = str(operations.get('subcontractor_revenue_amount', '') or '')
        
        # Years of experience
        replacements['{{years_in_business}}'] = str(operations.get('years_in_business_under_current_name', ''))
        replacements['{{years_experience}}'] = str(operations.get('years_experience_in_operations', ''))
        
        # Operations Yes/No checkboxes
        has_other_ops = operations.get('has_other_business_operations', 'No')
        replacements['{{chk_other_operations_yes}}'] = self._format_checkbox(has_other_ops == 'Yes')
        replacements['{{chk_other_operations_no}}'] = self._format_checkbox(has_other_ops == 'No')
        
        subcontractors_hired = operations.get('subcontractors_hired', 'No')
        replacements['{{chk_subcontractors_hired_yes}}'] = self._format_checkbox(subcontractors_hired == 'Yes')
        replacements['{{chk_subcontractors_hired_no}}'] = self._format_checkbox(subcontractors_hired == 'No')
        
        subcontractor_insurance = operations.get('subcontractor_insurance_required', 'No')
        replacements['{{chk_subcontractor_insurance_yes}}'] = self._format_checkbox(subcontractor_insurance == 'Yes')
        replacements['{{chk_subcontractor_insurance_no}}'] = self._format_checkbox(subcontractor_insurance == 'No')
        
        different_name = operations.get('operated_under_different_name', 'No')
        replacements['{{chk_different_name_yes}}'] = self._format_checkbox(different_name == 'Yes')
        replacements['{{chk_different_name_no}}'] = self._format_checkbox(different_name == 'No')
        
        # Step 5: Location & Premises
        location = form_data.get('location', {})
        construction = location.get('construction', {})
        
        replacements['{{premises_address}}'] = location.get('physical_address', '')
        replacements['{{premises_city}}'] = location.get('city', '')
        replacements['{{premises_province}}'] = location.get('province', '')
        replacements['{{premises_postal}}'] = location.get('postal_code', '')
        replacements['{{year_built}}'] = str(construction.get('year_built', ''))
        replacements['{{square_footage}}'] = str(construction.get('total_sq_ft', ''))
        replacements['{{stories}}'] = str(construction.get('stories', ''))
        replacements['{{construction_walls}}'] = construction.get('exterior_walls', '')
        replacements['{{construction_floors}}'] = construction.get('floors', '')
        replacements['{{construction_basement}}'] = construction.get('basement', '')
        replacements['{{construction_roof}}'] = construction.get('roof_construction', '')
        replacements['{{roof_covering}}'] = construction.get('roof_covering', '')
        replacements['{{electrical_type}}'] = construction.get('electrical', '')
        replacements['{{plumbing_type}}'] = construction.get('plumbing_type', '')
        replacements['{{heating_type}}'] = construction.get('heating_type', '')
        replacements['{{heating_fuel}}'] = construction.get('fuel', '')
        
        # Building updates
        updates = location.get('updates', {})
        replacements['{{electrical_year}}'] = str(updates.get('electrical_year', '') or '')
        replacements['{{electrical_extent}}'] = updates.get('electrical_extent', '')
        replacements['{{plumbing_year}}'] = str(updates.get('plumbing_year', '') or '')
        replacements['{{plumbing_extent}}'] = updates.get('plumbing_extent', '')
        replacements['{{heating_year}}'] = str(updates.get('heating_year', '') or '')
        replacements['{{heating_extent}}'] = updates.get('heating_extent', '')
        replacements['{{roof_year}}'] = str(updates.get('roof_year', '') or '')
        replacements['{{roof_extent}}'] = updates.get('roof_extent', '')
        
        # Fire protection
        fire_protection = location.get('fire_protection', {})
        replacements['{{distance_to_hydrant}}'] = fire_protection.get('hydrants_distance', '')
        replacements['{{distance_to_fire_hall}}'] = fire_protection.get('fire_dept_distance', '')
        
        portable_ext = fire_protection.get('portable_extinguishers', 'No')
        replacements['{{chk_portable_extinguishers_yes}}'] = self._format_checkbox(portable_ext == 'Yes')
        replacements['{{chk_portable_extinguishers_no}}'] = self._format_checkbox(portable_ext == 'No')
        replacements['{{extinguishing_agent}}'] = fire_protection.get('extinguishing_agent', '')
        
        has_sprinkler = fire_protection.get('has_sprinkler', 'No')
        replacements['{{chk_sprinkler_yes}}'] = self._format_checkbox(has_sprinkler == 'Yes')
        replacements['{{chk_sprinkler_no}}'] = self._format_checkbox(has_sprinkler == 'No')
        replacements['{{sprinkler_percentage}}'] = str(fire_protection.get('sprinkler_percentage', '') or '')
        replacements['{{sprinkler_design_occupancy}}'] = fire_protection.get('sprinkler_design_occupancy', '')
        
        standpipe = fire_protection.get('standpipe_and_hose', 'No')
        replacements['{{chk_standpipe_yes}}'] = self._format_checkbox(standpipe == 'Yes')
        replacements['{{chk_standpipe_no}}'] = self._format_checkbox(standpipe == 'No')
        
        replacements['{{fire_alarm_type}}'] = fire_protection.get('fire_alarm_type', '')
        
        # Crime Protection
        crime_protection = location.get('crime_protection', {})
        replacements['{{burglar_alarm_type}}'] = crime_protection.get('burglar_alarm_type', '')
        replacements['{{safe_type}}'] = crime_protection.get('safe_type', '')
        replacements['{{safe_class}}'] = crime_protection.get('safe_class', '')
        replacements['{{other_protection}}'] = crime_protection.get('other_protection', '')
        
        # Occupancy
        occupancy = location.get('occupancy', {})
        replacements['{{sq_ft_by_insured}}'] = str(occupancy.get('sq_ft_by_insured', '') or '')
        replacements['{{occupied_as}}'] = occupancy.get('occupied_as', '')
        replacements['{{sq_ft_by_others}}'] = str(occupancy.get('sq_ft_by_others', '') or '')
        
        # Other occupants table (5 rows)
        other_occupants = occupancy.get('other_occupants', [])
        for i in range(5):
            if i < len(other_occupants):
                occupant = other_occupants[i]
                replacements[f'{{{{occupant_{i+1}}}}}'] = str(occupant.get('occupant', ''))
            else:
                replacements[f'{{{{occupant_{i+1}}}}}'] = ''
        
        portion_vacant = occupancy.get('portion_vacant', 'No')
        replacements['{{chk_portion_vacant_yes}}'] = self._format_checkbox(portion_vacant == 'Yes')
        replacements['{{chk_portion_vacant_no}}'] = self._format_checkbox(portion_vacant == 'No')
        replacements['{{vacant_sq_ft}}'] = str(occupancy.get('vacant_sq_ft', '') or '')
        replacements['{{vacancy_reason}}'] = occupancy.get('vacancy_reason', '')
        replacements['{{vacancy_duration}}'] = occupancy.get('vacancy_duration', '')
        
        # Exposures (Surrounding Buildings)
        exposures = location.get('exposures', {})
        replacements['{{left_distance}}'] = str(exposures.get('left_distance', '') or '')
        replacements['{{left_occupancy}}'] = exposures.get('left_occupancy', '')
        replacements['{{right_distance}}'] = str(exposures.get('right_distance', '') or '')
        replacements['{{right_occupancy}}'] = exposures.get('right_occupancy', '')
        replacements['{{behind_distance}}'] = str(exposures.get('behind_distance', '') or '')
        replacements['{{behind_occupancy}}'] = exposures.get('behind_occupancy', '')
        replacements['{{front_distance}}'] = str(exposures.get('front_distance', '') or '')
        replacements['{{front_occupancy}}'] = exposures.get('front_occupancy', '')
        
        clear_all = exposures.get('clear_all_directions', False)
        replacements['{{chk_clear_all_directions}}'] = self._format_checkbox(clear_all)
        
        unknown = exposures.get('exposures_unknown', False)
        replacements['{{chk_exposures_unknown}}'] = self._format_checkbox(unknown)
        
        # Operational on effective date (two checkboxes)
        operational_status = location.get('is_operational', 'Yes')
        replacements['{{chk_operational_yes}}'] = self._format_checkbox(operational_status == 'Yes')
        replacements['{{chk_operational_no}}'] = self._format_checkbox(operational_status == 'No')
        replacements['{{not_operational_reason}}'] = location.get('not_operational_reason', '')
        
        # Broker visited
        broker_visited = location.get('broker_visited', 'No')
        replacements['{{chk_broker_visited_yes}}'] = self._format_checkbox(broker_visited == 'Yes')
        replacements['{{chk_broker_visited_no}}'] = self._format_checkbox(broker_visited == 'No')
        replacements['{{broker_visited}}'] = broker_visited
        replacements['{{chk_broker_inside}}'] = self._format_checkbox(location.get('broker_inside', False))
        replacements['{{chk_broker_outside}}'] = self._format_checkbox(location.get('broker_outside', False))
        replacements['{{broker_visit_date}}'] = location.get('broker_visit_date', '')
        replacements['{{broker_assessment}}'] = location.get('broker_assessment', '')
        
        # Renovations
        renovations = location.get('renovations', {})
        will_renovate = renovations.get('will_renovate', 'No')
        replacements['{{chk_renovations_yes}}'] = self._format_checkbox(will_renovate == 'Yes')
        replacements['{{chk_renovations_no}}'] = self._format_checkbox(will_renovate == 'No')
        replacements['{{renovation_start_date}}'] = renovations.get('start_date', '')
        replacements['{{renovation_completion_date}}'] = renovations.get('completion_date', '')
        replacements['{{renovation_description}}'] = renovations.get('description', '')
        
        structural_work = renovations.get('structural_work', 'No')
        replacements['{{chk_structural_work_yes}}'] = self._format_checkbox(structural_work == 'Yes')
        replacements['{{chk_structural_work_no}}'] = self._format_checkbox(structural_work == 'No')
        replacements['{{structural_details}}'] = renovations.get('structural_details', '')
        
        replacements['{{renovation_value}}'] = str(renovations.get('renovation_value', '') or '')
        
        occupied_during = renovations.get('occupied_during', 'No')
        replacements['{{chk_occupied_during_yes}}'] = self._format_checkbox(occupied_during == 'Yes')
        replacements['{{chk_occupied_during_no}}'] = self._format_checkbox(occupied_during == 'No')
        replacements['{{occupied_explain}}'] = renovations.get('occupied_explain', '')
        
        performed_by = renovations.get('performed_by', '')
        replacements['{{chk_renovations_insured}}'] = self._format_checkbox(performed_by == 'Insured')
        replacements['{{chk_renovations_contractors}}'] = self._format_checkbox(performed_by == 'Contractors')
        replacements['{{insured_experience}}'] = renovations.get('insured_experience', '')
        
        contractors_cgl = renovations.get('contractors_have_cgl', 'No')
        replacements['{{chk_contractors_cgl_yes}}'] = self._format_checkbox(contractors_cgl == 'Yes')
        replacements['{{chk_contractors_cgl_no}}'] = self._format_checkbox(contractors_cgl == 'No')
        
        # Step 5: Employees
        employees = form_data.get('employees', {})
        replacements['{{full_time}}'] = str(employees.get('full_time', '') or '')
        replacements['{{part_time}}'] = str(employees.get('part_time', '') or '')
        replacements['{{seasonal}}'] = str(employees.get('seasonal', '') or '')
        replacements['{{wcb_account}}'] = employees.get('wsib_account_number', '')
        
        # Step 2: Operations & Revenue Breakdown
        operations = form_data.get('operations', {})
        revenue_breakdown = operations.get('revenue_breakdown', [])
        
        # Map revenue breakdown items (up to 10 rows)
        for i in range(10):
            if i < len(revenue_breakdown):
                item = revenue_breakdown[i]
                replacements[f'{{{{operation_{i+1}}}}}'] = str(item.get('operation', ''))
                replacements[f'{{{{revenue_{i+1}}}}}'] = str(item.get('revenue', ''))
            else:
                # Empty placeholders for unused rows
                replacements[f'{{{{operation_{i+1}}}}}'] = ''
                replacements[f'{{{{revenue_{i+1}}}}}'] = ''
        
        # Operations additional fields
        replacements['{{has_other_business_operations}}'] = operations.get('has_other_business_operations', 'No')
        replacements['{{other_business_details}}'] = operations.get('other_business_details', '')
        replacements['{{subcontractors_hired}}'] = operations.get('subcontractors_hired', 'No')
        replacements['{{percentage_subcontracted}}'] = str(operations.get('percentage_subcontracted', '') or '')
        replacements['{{subcontractor_insurance_required}}'] = operations.get('subcontractor_insurance_required', 'No')
        replacements['{{subcontractor_minimum_limit}}'] = str(operations.get('subcontractor_minimum_limit', '') or '')
        replacements['{{subcontractor_work_type}}'] = operations.get('subcontractor_work_type', '')
        replacements['{{years_in_business_under_current_name}}'] = operations.get('years_in_business_under_current_name', '')
        replacements['{{years_experience_in_operations}}'] = operations.get('years_experience_in_operations', '')
        replacements['{{operated_under_different_name}}'] = operations.get('operated_under_different_name', 'No')
        replacements['{{previous_business_names}}'] = operations.get('previous_business_names', '')
        
        # Step 3: Insurance History
        insurance_history = form_data.get('insurance_history', {})
        
        # Debug logging for insurance history
        print(f"\nDEBUG - Insurance History Data:")
        print(f"  Raw insurance_history: {insurance_history}")
        
        # Current/Most Recent Policy
        policy = insurance_history.get('policy', {})
        print(f"  Policy data: {policy}")
        replacements['{{policy_type}}'] = policy.get('policy_type', '')
        replacements['{{policy_broker}}'] = policy.get('broker', '')
        replacements['{{policy_insurer}}'] = policy.get('insurer', '')
        replacements['{{policy_expiry_date}}'] = policy.get('expiry_date', '')
        replacements['{{expiring_premium}}'] = str(policy.get('expiring_premium', '') or '')
        replacements['{{target_premium}}'] = str(policy.get('target_premium', '') or '')
        replacements['{{renewal_offered}}'] = policy.get('renewal_offered', 'N/A')
        print(f"  Mapped placeholders:")
        print(f"    {{{{policy_type}}}}: '{replacements['{{policy_type}}']}'")
        print(f"    {{{{policy_broker}}}}: '{replacements['{{policy_broker}}']}'")
        print(f"    {{{{policy_insurer}}}}: '{replacements['{{policy_insurer}}']}'")
        
        # Other Policies (3 rows)
        other_policies = insurance_history.get('other_policies', [])
        for i in range(3):
            if i < len(other_policies):
                pol = other_policies[i]
                replacements[f'{{{{coverage_type_{i+1}}}}}'] = pol.get('coverage_type', '')
                replacements[f'{{{{other_insurer_{i+1}}}}}'] = pol.get('insurer', '')
                replacements[f'{{{{policy_number_{i+1}}}}}'] = pol.get('policy_number', '')
                replacements[f'{{{{other_expiry_date_{i+1}}}}}'] = pol.get('expiry_date', '')
            else:
                replacements[f'{{{{coverage_type_{i+1}}}}}'] = ''
                replacements[f'{{{{other_insurer_{i+1}}}}}'] = ''
                replacements[f'{{{{policy_number_{i+1}}}}}'] = ''
                replacements[f'{{{{other_expiry_date_{i+1}}}}}'] = ''
        
        # Claims History (6 rows)
        claims = insurance_history.get('claims', [])
        for i in range(6):
            if i < len(claims):
                claim = claims[i]
                replacements[f'{{{{claim_date_{i+1}}}}}'] = claim.get('date', '')
                replacements[f'{{{{claim_type_{i+1}}}}}'] = claim.get('type', '')
                replacements[f'{{{{claim_description_{i+1}}}}}'] = claim.get('description', '')
                replacements[f'{{{{claim_amount_{i+1}}}}}'] = str(claim.get('amount_paid', '') or '')
                replacements[f'{{{{claim_status_{i+1}}}}}'] = claim.get('status', '')
            else:
                replacements[f'{{{{claim_date_{i+1}}}}}'] = ''
                replacements[f'{{{{claim_type_{i+1}}}}}'] = ''
                replacements[f'{{{{claim_description_{i+1}}}}}'] = ''
                replacements[f'{{{{claim_amount_{i+1}}}}}'] = ''
                replacements[f'{{{{claim_status_{i+1}}}}}'] = ''
        
        # Insurance status checkboxes
        replacements['{{is_new_venture}}'] = 'Yes' if insurance_history.get('is_new_venture') else 'No'
        replacements['{{chk_new_venture}}'] = self._format_checkbox(insurance_history.get('is_new_venture', False))
        replacements['{{currently_without_insurance}}'] = 'Yes' if insurance_history.get('currently_without_insurance') else 'No'
        replacements['{{chk_without_insurance}}'] = self._format_checkbox(insurance_history.get('currently_without_insurance', False))
        replacements['{{has_other_explanation}}'] = 'Yes' if insurance_history.get('has_other_explanation') else 'No'
        replacements['{{chk_other_explanation}}'] = self._format_checkbox(insurance_history.get('has_other_explanation', False))
        replacements['{{other_explanation}}'] = insurance_history.get('other_explanation', '')
        
        # Insurance cancellation
        replacements['{{insurance_cancelled}}'] = insurance_history.get('insurance_cancelled', 'No')
        replacements['{{insurance_cancelled_explanation}}'] = insurance_history.get('insurance_cancelled_explanation', '')
        
        # Step 8: High Hazard Operations
        high_hazard = form_data.get('high_hazard', {})
        replacements['{{performed_by_others}}'] = high_hazard.get('performed_by_others', 'No')
        replacements['{{performed_by_others_details}}'] = high_hazard.get('performed_by_others_details', '')
        
        # High Hazard Operations checkboxes (matching Word template placeholders exactly)
        hazard_ops = high_hazard.get('operations', {})
        replacements['{{chk_hazard_airport}}'] = self._format_checkbox(hazard_ops.get('airport', False))
        replacements['{{chk_hazard_alarm_system}}'] = self._format_checkbox(hazard_ops.get('alarm_system', False))
        replacements['{{chk_hazard_asbestos}}'] = self._format_checkbox(hazard_ops.get('asbestos', False))
        replacements['{{chk_hazard_blasting}}'] = self._format_checkbox(hazard_ops.get('blasting', False))
        replacements['{{chk_hazard_bridge_dam}}'] = self._format_checkbox(hazard_ops.get('bridge_dam', False))
        replacements['{{chk_hazard_caisson}}'] = self._format_checkbox(hazard_ops.get('caisson', False))
        replacements['{{chk_hazard_cranes}}'] = self._format_checkbox(hazard_ops.get('cranes', False))
        replacements['{{chk_hazard_demolition}}'] = self._format_checkbox(hazard_ops.get('demolition', False))
        replacements['{{chk_hazard_dock}}'] = self._format_checkbox(hazard_ops.get('dock', False))
        replacements['{{chk_hazard_excavation}}'] = self._format_checkbox(hazard_ops.get('excavation', False))
        replacements['{{chk_hazard_explosives}}'] = self._format_checkbox(hazard_ops.get('explosives', False))
        replacements['{{chk_hazard_fire_restoration}}'] = self._format_checkbox(hazard_ops.get('fire_restoration', False))
        replacements['{{chk_hazard_gas_oil}}'] = self._format_checkbox(hazard_ops.get('gas_oil', False))
        replacements['{{chk_hazard_hot_tarring}}'] = self._format_checkbox(hazard_ops.get('hot_tarring', False))
        replacements['{{chk_hazard_land_clearing}}'] = self._format_checkbox(hazard_ops.get('land_clearing', False))
        replacements['{{chk_hazard_mould}}'] = self._format_checkbox(hazard_ops.get('mould', False))
        replacements['{{chk_hazard_pesticides}}'] = self._format_checkbox(hazard_ops.get('pesticides', False))
        replacements['{{chk_hazard_pile_driving}}'] = self._format_checkbox(hazard_ops.get('pile_driving', False))
        replacements['{{chk_hazard_raising_moving}}'] = self._format_checkbox(hazard_ops.get('raising_moving', False))
        replacements['{{chk_hazard_shoring}}'] = self._format_checkbox(hazard_ops.get('shoring', False))
        replacements['{{chk_hazard_snow_removal}}'] = self._format_checkbox(hazard_ops.get('snow_removal', False))
        replacements['{{chk_hazard_sprinkler_system}}'] = self._format_checkbox(hazard_ops.get('sprinkler_system', False))
        replacements['{{chk_hazard_tunneling}}'] = self._format_checkbox(hazard_ops.get('tunneling', False))
        replacements['{{chk_hazard_underpinning}}'] = self._format_checkbox(hazard_ops.get('underpinning', False))
        replacements['{{chk_hazard_welding}}'] = self._format_checkbox(hazard_ops.get('welding', False))
        
        # Operations in USA
        replacements['{{has_usa_work}}'] = high_hazard.get('has_usa_work', 'No')
        replacements['{{usa_work_description}}'] = high_hazard.get('usa_work_description', '')
        
        # Operations in Foreign Countries (other than USA)
        replacements['{{has_foreign_work}}'] = high_hazard.get('has_foreign_work', 'No')
        replacements['{{foreign_work_descript}}'] = high_hazard.get('foreign_work_descript', '')
        
        # Design Exposure - using checkboxes for Yes/No
        is_designer = high_hazard.get('is_registered_designer', 'No')
        replacements['{{chk_designer_yes}}'] = self._format_checkbox(is_designer == 'Yes')
        replacements['{{chk_designer_no}}'] = self._format_checkbox(is_designer == 'No')
        
        is_code_agent = high_hazard.get('is_registered_code_agent', 'No')
        replacements['{{chk_code_agent_yes}}'] = self._format_checkbox(is_code_agent == 'Yes')
        replacements['{{chk_code_agent_no}}'] = self._format_checkbox(is_code_agent == 'No')
        
        # Performed by Others - using checkboxes for Yes/No
        performed_by_others = high_hazard.get('performed_by_others', 'No')
        replacements['{{chk_performed_others_yes}}'] = self._format_checkbox(performed_by_others == 'Yes')
        replacements['{{chk_performed_others_no}}'] = self._format_checkbox(performed_by_others == 'No')
        replacements['{{performed_by_others}}'] = performed_by_others
        replacements['{{performed_by_others_details}}'] = high_hazard.get('performed_by_others_details', '')
        
        # Design Services
        design_exposure = form_data.get('design_exposure', {})
        replacements['{{provides_design_services}}'] = design_exposure.get('provides_design_services', 'No')
        
        # XCU (now part of high_hazard in Step 9)
        replacements['{{xcu_exposure}}'] = high_hazard.get('xcu_exposure', 'No')
        replacements['{{xcu_details}}'] = high_hazard.get('xcu_details', '')
        
        # Step 4: Coverage (Schedule of Coverage)
        coverage = form_data.get('coverage', {})
        
        # Property Coverage
        property_cov = coverage.get('property', {})
        
        # Property Coverage Options - Checkboxes
        replacements['{{chk_broad_form_all_risk}}'] = self._format_checkbox(property_cov.get('broad_form_all_risk', False))
        replacements['{{chk_named_perils}}'] = self._format_checkbox(property_cov.get('named_perils', False))
        replacements['{{chk_actual_cash_value}}'] = self._format_checkbox(property_cov.get('actual_cash_value', False))
        replacements['{{chk_replacement_cost}}'] = self._format_checkbox(property_cov.get('replacement_cost', False))
        replacements['{{chk_delete_same_site_clause}}'] = self._format_checkbox(property_cov.get('delete_same_site_clause', False))
        replacements['{{chk_sewer_backup}}'] = self._format_checkbox(property_cov.get('sewer_backup', False))
        replacements['{{chk_flood}}'] = self._format_checkbox(property_cov.get('flood', False))
        replacements['{{chk_earthquake}}'] = self._format_checkbox(property_cov.get('earthquake', False))
        replacements['{{chk_blanket_coverage}}'] = self._format_checkbox(property_cov.get('blanket_coverage', False))
        replacements['{{chk_stated_amount_waiver}}'] = self._format_checkbox(property_cov.get('stated_amount_waiver', False))
        replacements['{{chk_bylaws}}'] = self._format_checkbox(property_cov.get('bylaws', False))
        replacements['{{chk_extension_endorsement}}'] = self._format_checkbox(property_cov.get('extension_endorsement', False))
        
        # Building Coverage
        replacements['{{chk_building_coverage}}'] = self._format_checkbox(property_cov.get('building_coverage', False))
        replacements['{{building_deductible}}'] = str(property_cov.get('building_deductible', '') or '')
        replacements['{{building_coinsurance}}'] = str(property_cov.get('building_coinsurance', '') or '')
        replacements['{{building_limit}}'] = str(property_cov.get('building_limit', '') or '')
        
        # Contents Coverage
        replacements['{{chk_contents_coverage}}'] = self._format_checkbox(property_cov.get('contents_coverage', False))
        replacements['{{contents_deductible}}'] = str(property_cov.get('contents_deductible', '') or '')
        replacements['{{equipment_limit}}'] = str(property_cov.get('equipment_limit', '') or '')
        replacements['{{tenants_improvements_limit}}'] = str(property_cov.get('tenants_improvements_limit', '') or '')
        replacements['{{stock_acv_limit}}'] = str(property_cov.get('stock_acv_limit', '') or '')
        replacements['{{customers_goods_limit}}'] = str(property_cov.get('customers_goods_limit', '') or '')
        replacements['{{contents_total}}'] = str(property_cov.get('contents_total', '') or '')
        
        # Commercial Condominium Unit Owners
        replacements['{{chk_condo_coverage}}'] = self._format_checkbox(property_cov.get('condo_coverage', False))
        replacements['{{condo_a_deductible}}'] = str(property_cov.get('condo_a_deductible', '') or '')
        replacements['{{condo_a_limit}}'] = str(property_cov.get('condo_a_limit', '') or '')
        replacements['{{condo_b_deductible}}'] = str(property_cov.get('condo_b_deductible', '') or '')
        replacements['{{condo_b_limit}}'] = str(property_cov.get('condo_b_limit', '') or '')
        replacements['{{condo_c_deductible}}'] = str(property_cov.get('condo_c_deductible', '') or '')
        replacements['{{condo_c_limit}}'] = str(property_cov.get('condo_c_limit', '') or '')
        
        # Electronic Data Processing Systems
        replacements['{{chk_edp_coverage}}'] = self._format_checkbox(property_cov.get('edp_coverage', False))
        replacements['{{edp_deductible}}'] = str(property_cov.get('edp_deductible', '') or '')
        replacements['{{edp_limit}}'] = str(property_cov.get('edp_limit', '') or '')
        replacements['{{chk_off_premises_laptops}}'] = self._format_checkbox(property_cov.get('off_premises_laptops', False))
        replacements['{{number_of_laptops}}'] = str(property_cov.get('number_of_laptops', '') or '')
        replacements['{{laptop_value}}'] = str(property_cov.get('laptop_value', '') or '')
        
        # Sign Floater
        replacements['{{chk_sign_floater}}'] = self._format_checkbox(property_cov.get('sign_floater', False))
        replacements['{{sign_floater_deductible}}'] = str(property_cov.get('sign_floater_deductible', '') or '')
        replacements['{{sign_floater_limit}}'] = str(property_cov.get('sign_floater_limit', '') or '')
        
        # Multi-Peril Coverage
        multi_peril = coverage.get('multi_peril', {})
        
        # Contractor's Equipment Floater
        replacements['{{chk_cef_coverage}}'] = self._format_checkbox(multi_peril.get('cef_coverage', False))
        replacements['{{chk_cef_rc}}'] = self._format_checkbox(multi_peril.get('cef_rc', False))
        replacements['{{cef_deductible}}'] = str(multi_peril.get('cef_deductible', '') or '')
        replacements['{{cef_limit}}'] = str(multi_peril.get('cef_limit', '') or '')
        replacements['{{cef_rc_deductible}}'] = str(multi_peril.get('cef_rc_deductible', '') or '')
        replacements['{{cef_rc_limit}}'] = str(multi_peril.get('cef_rc_limit', '') or '')
        
        # CEF Extensions
        replacements['{{chk_rented_borrowed_equipment}}'] = self._format_checkbox(multi_peril.get('rented_borrowed_equipment', False))
        replacements['{{rented_borrowed_equipment_limit}}'] = str(multi_peril.get('rented_borrowed_equipment_limit', '') or '')
        replacements['{{chk_rental_charge_reimbursement}}'] = self._format_checkbox(multi_peril.get('rental_charge_reimbursement', False))
        replacements['{{rental_charge_reimbursement_limit}}'] = str(multi_peril.get('rental_charge_reimbursement_limit', '') or '')
        replacements['{{chk_contractors_loss_income}}'] = self._format_checkbox(multi_peril.get('contractors_loss_income', False))
        replacements['{{contractors_loss_income_limit}}'] = str(multi_peril.get('contractors_loss_income_limit', '') or '')
        replacements['{{chk_permission_rent_loan}}'] = self._format_checkbox(multi_peril.get('permission_rent_loan', False))
        
        # Tool Floater
        replacements['{{chk_tool_floater}}'] = self._format_checkbox(multi_peril.get('tool_floater', False))
        replacements['{{tf_under_deductible}}'] = str(multi_peril.get('tf_under_deductible', '') or '')
        replacements['{{tf_under_limit}}'] = str(multi_peril.get('tf_under_limit', '') or '')
        replacements['{{tf_over_deductible}}'] = str(multi_peril.get('tf_over_deductible', '') or '')
        replacements['{{tf_over_limit}}'] = str(multi_peril.get('tf_over_limit', '') or '')
        
        # Installation Floater
        replacements['{{chk_installation_floater}}'] = self._format_checkbox(multi_peril.get('installation_floater', False))
        replacements['{{installation_project_deductible}}'] = str(multi_peril.get('installation_project_deductible', '') or '')
        replacements['{{installation_project_limit}}'] = str(multi_peril.get('installation_project_limit', '') or '')
        replacements['{{installation_transit_limit}}'] = str(multi_peril.get('installation_transit_limit', '') or '')
        replacements['{{installation_other_limit}}'] = str(multi_peril.get('installation_other_limit', '') or '')
        
        # Business Interruption
        business_interruption = coverage.get('business_interruption', {})
        
        # ALS (Actual Loss Sustained)
        replacements['{{chk_als_profits}}'] = self._format_checkbox(business_interruption.get('als_profits', False))
        replacements['{{chk_als_12_months}}'] = self._format_checkbox(business_interruption.get('als_12_months', False))
        replacements['{{chk_als_18_months}}'] = self._format_checkbox(business_interruption.get('als_18_months', False))
        replacements['{{chk_als_24_months}}'] = self._format_checkbox(business_interruption.get('als_24_months', False))
        replacements['{{chk_als_include_ordinary_payroll}}'] = self._format_checkbox(business_interruption.get('als_include_ordinary_payroll', False))
        replacements['{{chk_als_payroll_90_days}}'] = self._format_checkbox(business_interruption.get('als_payroll_90_days', False))
        replacements['{{chk_als_payroll_180_days}}'] = self._format_checkbox(business_interruption.get('als_payroll_180_days', False))
        replacements['{{chk_als_off_premises_utilities}}'] = self._format_checkbox(business_interruption.get('als_off_premises_utilities', False))
        replacements['{{als_off_premises_utilities_limit}}'] = str(business_interruption.get('als_off_premises_utilities_limit', '') or '')
        replacements['{{chk_als_contingent_recipient}}'] = self._format_checkbox(business_interruption.get('als_contingent_recipient', False))
        replacements['{{als_contingent_recipient_limit}}'] = str(business_interruption.get('als_contingent_recipient_limit', '') or '')
        replacements['{{chk_als_contingent_contributing}}'] = self._format_checkbox(business_interruption.get('als_contingent_contributing', False))
        replacements['{{als_contingent_contributing_limit}}'] = str(business_interruption.get('als_contingent_contributing_limit', '') or '')
        
        # Profits - Specified Limit
        replacements['{{chk_specified_profits}}'] = self._format_checkbox(business_interruption.get('specified_profits', False))
        replacements['{{chk_specified_12_months}}'] = self._format_checkbox(business_interruption.get('specified_12_months', False))
        replacements['{{chk_specified_18_months}}'] = self._format_checkbox(business_interruption.get('specified_18_months', False))
        replacements['{{chk_specified_24_months}}'] = self._format_checkbox(business_interruption.get('specified_24_months', False))
        replacements['{{specified_limit}}'] = str(business_interruption.get('specified_limit', '') or '')
        replacements['{{chk_specified_include_ordinary_payroll}}'] = self._format_checkbox(business_interruption.get('specified_include_ordinary_payroll', False))
        replacements['{{chk_specified_payroll_90_days}}'] = self._format_checkbox(business_interruption.get('specified_payroll_90_days', False))
        replacements['{{specified_payroll_90_days_limit}}'] = str(business_interruption.get('specified_payroll_90_days_limit', '') or '')
        replacements['{{chk_specified_payroll_180_days}}'] = self._format_checkbox(business_interruption.get('specified_payroll_180_days', False))
        replacements['{{specified_payroll_180_days_limit}}'] = str(business_interruption.get('specified_payroll_180_days_limit', '') or '')
        replacements['{{chk_specified_off_premises_utilities}}'] = self._format_checkbox(business_interruption.get('specified_off_premises_utilities', False))
        replacements['{{specified_off_premises_utilities_limit}}'] = str(business_interruption.get('specified_off_premises_utilities_limit', '') or '')
        replacements['{{chk_specified_contingent_contributing}}'] = self._format_checkbox(business_interruption.get('specified_contingent_contributing', False))
        replacements['{{specified_contingent_contributing_limit}}'] = str(business_interruption.get('specified_contingent_contributing_limit', '') or '')
        replacements['{{chk_specified_gross_rent}}'] = self._format_checkbox(business_interruption.get('specified_gross_rent', False))
        replacements['{{specified_gross_rent_limit}}'] = str(business_interruption.get('specified_gross_rent_limit', '') or '')
        replacements['{{chk_specified_extra_expense}}'] = self._format_checkbox(business_interruption.get('specified_extra_expense', False))
        replacements['{{specified_extra_expense_limit}}'] = str(business_interruption.get('specified_extra_expense_limit', '') or '')
        
        # Additional BI Coverages
        replacements['{{gross_rent_limit}}'] = str(business_interruption.get('gross_rent_limit', '') or '')
        replacements['{{extra_expense_limit}}'] = str(business_interruption.get('extra_expense_limit', '') or '')
        
        # Equipment Breakdown
        equip_breakdown = coverage.get('equipment_breakdown', {})
        replacements['{{chk_equipment_breakdown_quote_broadest}}'] = self._format_checkbox(equip_breakdown.get('quote_broadest_coverage', False))
        replacements['{{chk_equipment_breakdown_production_machinery}}'] = self._format_checkbox(equip_breakdown.get('include_production_machinery', False))
        replacements['{{chk_equipment_breakdown_bi_follow_forms}}'] = self._format_checkbox(equip_breakdown.get('bi_follow_forms', False))
        replacements['{{equipment_breakdown_deductible}}'] = str(equip_breakdown.get('deductible', '') or '')
        replacements['{{equipment_breakdown_limit}}'] = str(equip_breakdown.get('limit', '') or '')
        
        # Crime Coverage
        crime = coverage.get('crime', {})
        replacements['{{chk_crime_comprehensive_3d}}'] = self._format_checkbox(crime.get('comprehensive_3d', False))
        replacements['{{chk_crime_form_a}}'] = self._format_checkbox(crime.get('form_a', False))
        replacements['{{chk_crime_form_b}}'] = self._format_checkbox(crime.get('form_b', False))
        replacements['{{chk_crime_third_party_client}}'] = self._format_checkbox(crime.get('third_party_client_extension', False))
        replacements['{{employee_dishonesty_form}}'] = str(crime.get('employee_dishonesty_form', '') or '')
        replacements['{{crime_section1_deductible}}'] = str(crime.get('section_1_deductible', '') or '')
        replacements['{{crime_section1_limit}}'] = str(crime.get('section_1_employee_dishonesty', '') or '')
        replacements['{{crime_section2_deductible}}'] = str(crime.get('section_2_deductible', '') or '')
        replacements['{{crime_section2_limit}}'] = str(crime.get('section_2_loss_inside', '') or '')
        replacements['{{crime_section3_deductible}}'] = str(crime.get('section_3_deductible', '') or '')
        replacements['{{crime_section3_limit}}'] = str(crime.get('section_3_loss_outside', '') or '')
        replacements['{{crime_section4_deductible}}'] = str(crime.get('section_4_deductible', '') or '')
        replacements['{{crime_section4_limit}}'] = str(crime.get('section_4_money_orders', '') or '')
        replacements['{{crime_section5_deductible}}'] = str(crime.get('section_5_deductible', '') or '')
        replacements['{{crime_section5_limit}}'] = str(crime.get('section_5_depositors_forgery', '') or '')
        replacements['{{social_engineering_deductible}}'] = str(crime.get('social_engineering_deductible', '') or '')
        replacements['{{social_engineering_limit}}'] = str(crime.get('social_engineering_fraud', '') or '')
        
        # Liability Coverage
        liability = coverage.get('liability', {})
        replacements['{{chk_cgl_occurrence_form}}'] = self._format_checkbox(liability.get('cgl_occurrence_form', False))
        replacements['{{chk_property_damage_only}}'] = self._format_checkbox(liability.get('property_damage_only', False))
        replacements['{{chk_combined_pd_bi}}'] = self._format_checkbox(liability.get('combined_pd_bi', False))
        replacements['{{cgl_deductible}}'] = str(liability.get('cgl_deductible', '') or '')
        replacements['{{cgl_limit}}'] = str(liability.get('cgl_limit', '') or '')
        replacements['{{tenants_legal_sq_footage}}'] = str(liability.get('tenants_legal_sq_footage', '') or '')
        replacements['{{tenants_legal_deductible}}'] = str(liability.get('tenants_legal_deductible', '') or '')
        replacements['{{tenants_legal_limit}}'] = str(liability.get('tenants_legal_limit', '') or '')
        replacements['{{chk_notice_30_days}}'] = self._format_checkbox(liability.get('notice_30_days', False))
        replacements['{{chk_notice_60_days}}'] = self._format_checkbox(liability.get('notice_60_days', False))
        replacements['{{chk_hold_harmless_clause}}'] = self._format_checkbox(liability.get('hold_harmless_clause', False))
        replacements['{{hold_harmless_in_favour_of}}'] = str(liability.get('hold_harmless_in_favour_of', '') or '')
        replacements['{{chk_waiver_of_subrogation}}'] = self._format_checkbox(liability.get('waiver_of_subrogation', False))
        replacements['{{waiver_subrogation_in_favour_of}}'] = str(liability.get('waiver_subrogation_in_favour_of', '') or '')
        replacements['{{chk_employers_bodily_injury}}'] = self._format_checkbox(liability.get('employers_bodily_injury', False))
        replacements['{{chk_voluntary_compensation}}'] = self._format_checkbox(liability.get('voluntary_compensation', False))
        replacements['{{chk_employee_benefits_eo}}'] = self._format_checkbox(liability.get('employee_benefits_eo', False))
        replacements['{{chk_crane_hoist_liability}}'] = self._format_checkbox(liability.get('crane_hoist_liability', False))
        replacements['{{crane_expected_jobs}}'] = str(liability.get('crane_expected_jobs', '') or '')
        replacements['{{crane_average_lift}}'] = str(liability.get('crane_average_lift', '') or '')
        replacements['{{crane_maximum_lift}}'] = str(liability.get('crane_maximum_lift', '') or '')
        replacements['{{crane_required_limit}}'] = str(liability.get('crane_required_limit', '') or '')
        replacements['{{chk_xcu_removal}}'] = self._format_checkbox(liability.get('xcu_removal', False))
        replacements['{{xcu_removal_deductible}}'] = str(liability.get('xcu_removal_deductible', '') or '')
        replacements['{{xcu_removal_limit}}'] = str(liability.get('xcu_removal_limit', '') or '')
        replacements['{{chk_rip_and_tear}}'] = self._format_checkbox(liability.get('rip_and_tear', False))
        replacements['{{chk_broad_form_completed_ops}}'] = self._format_checkbox(liability.get('broad_form_completed_ops', False))
        replacements['{{chk_limited_pollution}}'] = self._format_checkbox(liability.get('limited_pollution', False))
        replacements['{{chk_non_owned_auto}}'] = self._format_checkbox(liability.get('non_owned_auto', False))
        replacements['{{noa_deductible}}'] = str(liability.get('noa_deductible', '') or '')
        replacements['{{noa_limit}}'] = str(liability.get('noa_limit', '') or '')
        replacements['{{chk_sef94}}'] = self._format_checkbox(liability.get('sef94', False))
        replacements['{{sef94_deductible}}'] = str(liability.get('sef94_deductible', '') or '')
        replacements['{{sef94_limit}}'] = str(liability.get('sef94_limit', '') or '')
        replacements['{{chk_contractors_pollution}}'] = self._format_checkbox(liability.get('contractors_pollution', False))
        replacements['{{cpl_deductible}}'] = str(liability.get('cpl_deductible', '') or '')
        replacements['{{cpl_limit}}'] = str(liability.get('cpl_limit', '') or '')
        replacements['{{chk_umbrella_liability}}'] = self._format_checkbox(liability.get('umbrella_liability', False))
        replacements['{{umbrella_sir}}'] = str(liability.get('umbrella_sir', '') or '')
        replacements['{{umbrella_limit}}'] = str(liability.get('umbrella_limit', '') or '')
        replacements['{{umbrella_underlying_cgl}}'] = str(liability.get('umbrella_underlying_cgl', '') or '')
        replacements['{{umbrella_underlying_noa}}'] = str(liability.get('umbrella_underlying_noa', '') or '')
        replacements['{{umbrella_underlying_auto}}'] = str(liability.get('umbrella_underlying_auto', '') or '')
        
        # Cyber/Privacy Breach Coverage
        cyber = coverage.get('cyber', {})
        replacements['{{chk_cyber_quote_requested}}'] = self._format_checkbox(cyber.get('quote_requested', False))
        replacements['{{cyber_requirements}}'] = str(cyber.get('requirements', '') or '')
        
        # Legal Advice & Legal Expense Coverage
        legal = coverage.get('legal', {})
        replacements['{{chk_legal_advice}}'] = self._format_checkbox(legal.get('legal_advice', False))
        replacements['{{chk_legal_expense}}'] = self._format_checkbox(legal.get('legal_expense', False))
        replacements['{{legal_requirements}}'] = str(legal.get('requirements', '') or '')
        
        # Step 6: Additional Parties
        additional_parties = form_data.get('additional_parties', {})
        
        # Lease Agreements - using checkboxes for Yes/No
        is_tenant = additional_parties.get('is_tenant', 'No')
        replacements['{{chk_is_tenant_yes}}'] = self._format_checkbox(is_tenant == 'Yes')
        replacements['{{chk_is_tenant_no}}'] = self._format_checkbox(is_tenant == 'No')
        
        lease_reviewed = additional_parties.get('lease_reviewed', 'No')
        replacements['{{chk_lease_reviewed_yes}}'] = self._format_checkbox(lease_reviewed == 'Yes')
        replacements['{{chk_lease_reviewed_no}}'] = self._format_checkbox(lease_reviewed == 'No')
        
        # Mortgagees (3 rows)
        mortgagees = additional_parties.get('mortgagees', [])
        for i in range(3):
            if i < len(mortgagees):
                item = mortgagees[i]
                replacements[f'{{{{mortgagee_name_address_{i+1}}}}}'] = str(item.get('name_address', ''))
                replacements[f'{{{{mortgagee_interest_{i+1}}}}}'] = str(item.get('interest', ''))
            else:
                replacements[f'{{{{mortgagee_name_address_{i+1}}}}}'] = ''
                replacements[f'{{{{mortgagee_interest_{i+1}}}}}'] = ''
        
        # Loss Payees (3 rows)
        loss_payees = additional_parties.get('loss_payees', [])
        for i in range(3):
            if i < len(loss_payees):
                item = loss_payees[i]
                replacements[f'{{{{loss_payee_name_address_{i+1}}}}}'] = str(item.get('name_address', ''))
                replacements[f'{{{{loss_payee_interest_{i+1}}}}}'] = str(item.get('interest', ''))
            else:
                replacements[f'{{{{loss_payee_name_address_{i+1}}}}}'] = ''
                replacements[f'{{{{loss_payee_interest_{i+1}}}}}'] = ''
        
        # Additional Insureds (Liability) (3 rows)
        additional_insureds = additional_parties.get('additional_insureds', [])
        for i in range(3):
            if i < len(additional_insureds):
                item = additional_insureds[i]
                replacements[f'{{{{additional_insured_name_address_{i+1}}}}}'] = str(item.get('name_address', ''))
                replacements[f'{{{{additional_insured_with_respect_to_{i+1}}}}}'] = str(item.get('with_respect_to', ''))
            else:
                replacements[f'{{{{additional_insured_name_address_{i+1}}}}}'] = ''
                replacements[f'{{{{additional_insured_with_respect_to_{i+1}}}}}'] = ''
        
        # Step 8: Declarations
        declarations = form_data.get('declarations', {})
        replacements['{{applicant_name_position}}'] = str(declarations.get('applicant_name_position', ''))
        
        recommend = declarations.get('recommend_risk', 'No')
        replacements['{{chk_recommend_risk_yes}}'] = self._format_checkbox(recommend == 'Yes')
        replacements['{{chk_recommend_risk_no}}'] = self._format_checkbox(recommend == 'No')
        
        # Current date for application signature
        from datetime import datetime
        replacements['{{date}}'] = datetime.now().strftime('%B %d, %Y')
        
        # Replace text in document using run-level replacement to preserve formatting
        print(f"\nDEBUG - Starting replacements. Total placeholders: {len(replacements)}")
        print(f"DEBUG - Insurance history placeholders in replacements dict:")
        for key in replacements:
            if 'policy' in key or 'claim' in key or 'coverage' in key or 'insurance' in key or 'venture' in key:
                print(f"  {key}: '{replacements[key]}'")
        replaced_count = 0
        
        # Replace text in paragraphs
        for paragraph in doc.paragraphs:
            # Build full text from all runs to catch split placeholders
            full_text = ''.join(run.text for run in paragraph.runs)
            for key, value in replacements.items():
                if key in full_text:
                    if self._replace_text_in_paragraph(paragraph, key, str(value)):
                        replaced_count += 1
                        print(f"  Replaced '{key}' with '{value}' in paragraph")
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
                                    print(f"  Replaced '{key}' with '{value}' in table")
                                    # Rebuild full_text after replacement
                                    full_text = ''.join(run.text for run in paragraph.runs)
        
        # Replace text in text boxes (shapes)
        print(f"DEBUG - Processing text boxes/shapes...")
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
                                    print(f"  Replaced '{key}' with '{value}' in text box")
                                    # Rebuild full_text after replacement
                                    full_text = ''.join(run.text for run in paragraph.runs)
                    except Exception as e:
                        print(f"  Warning: Could not process text box paragraph: {e}")
            print(f"DEBUG - Finished processing text boxes")
        except Exception as e:
            print(f"  Warning: Could not process text boxes: {e}")
        
        print(f"DEBUG - Total replacements made: {replaced_count}")
    
    def _replace_text_in_paragraph(self, paragraph, search_text, replace_text):
        """Replace text in a paragraph while preserving formatting, handling text split across runs"""
        # Build the full text from all runs
        full_text = ''.join(run.text for run in paragraph.runs)
        
        if search_text not in full_text:
            return False
        
        # Find all occurrences
        new_text = full_text.replace(search_text, replace_text)
        
        # Clear all runs except the first
        if not paragraph.runs:
            paragraph.add_run(new_text)
            return True
        
        # Keep the first run's formatting, clear others
        paragraph.runs[0].text = new_text
        for i in range(len(paragraph.runs) - 1, 0, -1):
            paragraph._element.remove(paragraph.runs[i]._element)
        
        return True
    
    
    def _fill_contractor_no_location_template(self, doc, form_data, application):
        """Fill the Contractors NO Business Location template with data"""
        # Similar implementation to above
        self._fill_contractor_with_location_template(doc, form_data, application)
    
    
    def _fill_business_services_template(self, doc, form_data, application):
        """Fill the Business & Professional Services template with data"""
        # Similar implementation to above
        self._fill_contractor_with_location_template(doc, form_data, application)
    
    
    def _build_contractor_with_location_doc(self, doc, form_data, application):
        """Build document for Contractors WITH Business Location"""
        
        # Title
        title = doc.add_heading('COMMERCIAL INSURANCE APPLICATION', 0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        
        subtitle = doc.add_heading('CONTRACTORS (WITH BUSINESS LOCATION)', level=2)
        subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
        
        doc.add_paragraph(f"Generated: {datetime.now().strftime('%B %d, %Y at %I:%M %p')}")
        doc.add_paragraph()
        
        # === STEP 1: BROKER & CUSTOMER INFORMATION ===
        self._add_section_heading(doc, "BROKERAGE INFORMATION")
        broker = form_data.get('broker_info', {})
        self._add_field(doc, "All-Risks Branch", broker.get('all_risks_branch'))
        self._add_field(doc, "Broker Name", broker.get('name'))
        self._add_field(doc, "Date", broker.get('date'))
        self._add_field(doc, "Broker Phone", broker.get('phone'))
        self._add_field(doc, "Broker Email", broker.get('email'))
        self._add_field(doc, "New to Office", broker.get('new_to_office'))
        self._add_field(doc, "Reviewed Website", broker.get('reviewed_website'))
        
        doc.add_paragraph()
        self._add_section_heading(doc, "CUSTOMER INFORMATION")
        insured = form_data.get('insured_info', {})
        self._add_field(doc, "Customer Number in SIG", insured.get('customer_number_in_sig'))
        self._add_field(doc, "ARIB Number", insured.get('arib_number'))
        self._add_field(doc, "Name of Insured", insured.get('name'))
        self._add_field(doc, "Operating Name (if different)", insured.get('operating_name'))
        self._add_field(doc, "CRA Business Number", insured.get('cra_business_number'))
        self._add_field(doc, "Business Type", insured.get('business_type'))
        self._add_field(doc, "Year Established", insured.get('year_established'))
        
        doc.add_paragraph()
        self._add_section_heading(doc, "MAILING ADDRESS")
        self._add_field(doc, "Street Address", insured.get('mailing_address'))
        self._add_field(doc, "City", insured.get('city'))
        self._add_field(doc, "Province", insured.get('province'))
        self._add_field(doc, "Postal Code", insured.get('postal_code'))
        self._add_field(doc, "Country", insured.get('country'))
        self._add_field(doc, "Phone", insured.get('phone'))
        self._add_field(doc, "Email", insured.get('email'))
        
        doc.add_paragraph()
        self._add_section_heading(doc, "CREDIT SCORE CONSENT")
        self._add_field(doc, "Credit Score Consent", "Yes" if insured.get('credit_score_consent') else "No")
        
        doc.add_paragraph()
        self._add_section_heading(doc, "POLICY INFORMATION")
        policy = form_data.get('policy_info', {})
        self._add_field(doc, "Effective Date", policy.get('effective_date'))
        self._add_field(doc, "Expiry Date", policy.get('expiry_date'))
        self._add_field(doc, "Website", insured.get('website'))
        
        # === STEP 2: OPERATIONS ===
        doc.add_page_break()
        self._add_section_heading(doc, "OPERATIONS & REVENUE")
        operations = form_data.get('operations', {})
        self._add_field(doc, "Operations Description", operations.get('description'))
        
        # Revenue breakdown table
        revenue_breakdown = operations.get('revenue_breakdown', [])
        if revenue_breakdown:
            doc.add_paragraph()
            doc.add_paragraph("Revenue Breakdown:", style='Heading 3')
            table = doc.add_table(rows=1, cols=2)
            table.style = 'Light Grid Accent 1'
            header_cells = table.rows[0].cells
            header_cells[0].text = 'Operation'
            header_cells[1].text = 'Gross Annual Revenue'
            
            for item in revenue_breakdown:
                row_cells = table.add_row().cells
                row_cells[0].text = item.get('operation', '')
                row_cells[1].text = f"${item.get('revenue', 0):,.2f}" if item.get('revenue') else ''
        
        doc.add_paragraph()
        self._add_section_heading(doc, "WORK SUB-CONTRACTED TO OTHERS", level=3)
        subcontracting = operations.get('subcontracting', {})
        self._add_field(doc, "Percentage Subcontracted", f"{subcontracting.get('percentage', 0)}%")
        self._add_field(doc, "Certificates Required", "Yes" if subcontracting.get('certificates_required') else "No")
        self._add_field(doc, "Policy Limits Verified", "Yes" if subcontracting.get('policy_limits_verified') else "No")
        self._add_field(doc, "Trades/Operations Subcontracted", subcontracting.get('trades_subcontracted'))
        self._add_field(doc, "Additional Notes", subcontracting.get('notes'))
        
        doc.add_paragraph()
        self._add_section_heading(doc, "EXPERIENCE", level=3)
        experience = operations.get('experience', {})
        self._add_field(doc, "Years in Business", experience.get('years_in_business'))
        self._add_field(doc, "Years Under Current Management", experience.get('years_current_management'))
        self._add_field(doc, "Management Background", experience.get('management_background'))
        
        # === STEP 3: LOCATION & PREMISES ===
        doc.add_page_break()
        self._add_section_heading(doc, "BUSINESS LOCATION")
        premises = form_data.get('premises', {})
        
        self._add_field(doc, "Has Business Location", premises.get('has_business_location'))
        
        if premises.get('has_business_location') == 'yes':
            self._add_field(doc, "Physical Address", premises.get('address'))
            self._add_field(doc, "City", premises.get('city'))
            self._add_field(doc, "Province", premises.get('province'))
            self._add_field(doc, "Postal Code", premises.get('postal_code'))
            self._add_field(doc, "Country", premises.get('country'))
            
            doc.add_paragraph()
            self._add_section_heading(doc, "PREMISES DETAILS", level=3)
            self._add_field(doc, "Ownership", premises.get('ownership'))
            if premises.get('ownership') == 'Rented':
                self._add_field(doc, "Landlord Name", premises.get('landlord_name'))
                self._add_field(doc, "Landlord Address", premises.get('landlord_address'))
            
            self._add_field(doc, "Building Type", premises.get('building_type'))
            self._add_field(doc, "Year Built", premises.get('year_built'))
            self._add_field(doc, "Square Footage", premises.get('square_footage'))
            self._add_field(doc, "Number of Stories", premises.get('number_of_stories'))
            self._add_field(doc, "Construction Type", premises.get('construction_type'))
            self._add_field(doc, "Roof Type", premises.get('roof_type'))
            self._add_field(doc, "Wiring Type", premises.get('wiring_type'))
            self._add_field(doc, "Heating Type", premises.get('heating_type'))
            
            doc.add_paragraph()
            self._add_section_heading(doc, "BUILDING UPDATES", level=3)
            self._add_field(doc, "Roof Year", premises.get('roof_year'))
            self._add_field(doc, "Heating Year", premises.get('heating_year'))
            self._add_field(doc, "Electrical Year", premises.get('electrical_year'))
            self._add_field(doc, "Plumbing Year", premises.get('plumbing_year'))
            
            doc.add_paragraph()
            self._add_section_heading(doc, "PROTECTION", level=3)
            self._add_field(doc, "Fire Alarm Type", premises.get('fire_alarm_type'))
            self._add_field(doc, "Burglar Alarm Type", premises.get('burglar_alarm_type'))
            self._add_field(doc, "Sprinkler System", premises.get('sprinkler_system'))
            self._add_field(doc, "Distance to Fire Hydrant (m)", premises.get('distance_to_hydrant'))
            self._add_field(doc, "Distance to Fire Hall (km)", premises.get('distance_to_fire_hall'))
        
        # === STEP 4: COVERAGE SCHEDULE ===
        doc.add_page_break()
        self._add_section_heading(doc, "COVERAGE SCHEDULE")
        coverage = form_data.get('coverage', {})
        
        # Property Coverage
        doc.add_paragraph()
        doc.add_paragraph("Property Coverage:", style='Heading 3')
        property_cov = coverage.get('property', {})
        self._add_field(doc, "Building Limit", f"${property_cov.get('building_limit', 0):,.2f}")
        self._add_field(doc, "Equipment Limit", f"${property_cov.get('equipment_limit', 0):,.2f}")
        self._add_field(doc, "Stock Limit", f"${property_cov.get('stock_limit', 0):,.2f}")
        self._add_field(doc, "Property Deductible", f"${property_cov.get('deductible', 0):,.2f}")
        self._add_field(doc, "Perils Coverage", property_cov.get('perils'))
        
        # Multi-Peril Coverage
        doc.add_paragraph()
        doc.add_paragraph("Multi-Peril Coverage:", style='Heading 3')
        multi_peril = coverage.get('multi_peril', {})
        cef = multi_peril.get('cef', {})
        self._add_field(doc, "CEF Required", "Yes" if cef.get('required') else "No")
        if cef.get('required'):
            self._add_field(doc, "CEF Limit", f"${cef.get('limit', 0):,.2f}")
        
        tool_floater = multi_peril.get('tool_floater', {})
        self._add_field(doc, "Tool Floater Required", "Yes" if tool_floater.get('required') else "No")
        if tool_floater.get('required'):
            self._add_field(doc, "Tool Floater Limit", f"${tool_floater.get('limit', 0):,.2f}")
        
        installation = multi_peril.get('installation', {})
        self._add_field(doc, "Installation Floater Required", "Yes" if installation.get('required') else "No")
        if installation.get('required'):
            self._add_field(doc, "Installation Limit", f"${installation.get('limit', 0):,.2f}")
        
        # Business Interruption
        doc.add_paragraph()
        doc.add_paragraph("Business Interruption:", style='Heading 3')
        bi = coverage.get('business_interruption', {})
        self._add_field(doc, "Business Interruption Required", "Yes" if bi.get('required') else "No")
        if bi.get('required'):
            self._add_field(doc, "Indemnity Period", f"{bi.get('indemnity_period')} months")
            self._add_field(doc, "Gross Profit", f"${bi.get('gross_profit', 0):,.2f}")
        
        # Equipment Breakdown
        doc.add_paragraph()
        doc.add_paragraph("Equipment Breakdown:", style='Heading 3')
        eb = coverage.get('equipment_breakdown', {})
        self._add_field(doc, "Equipment Breakdown Required", "Yes" if eb.get('required') else "No")
        if eb.get('required'):
            self._add_field(doc, "EB Limit", f"${eb.get('limit', 0):,.2f}")
        
        # Crime Coverage
        doc.add_paragraph()
        doc.add_paragraph("Crime Coverage:", style='Heading 3')
        crime_cov = coverage.get('crime', {})
        comprehensive_3d = crime_cov.get('comprehensive_3d', {})
        self._add_field(doc, "Comprehensive 3D Required", "Yes" if comprehensive_3d.get('required') else "No")
        if comprehensive_3d.get('required'):
            self._add_field(doc, "3D Limit", f"${comprehensive_3d.get('limit', 0):,.2f}")
        
        social_eng = crime_cov.get('social_engineering', {})
        self._add_field(doc, "Social Engineering Required", "Yes" if social_eng.get('required') else "No")
        if social_eng.get('required'):
            self._add_field(doc, "Social Engineering Limit", f"${social_eng.get('limit', 0):,.2f}")
        
        # Cyber Coverage
        doc.add_paragraph()
        doc.add_paragraph("Cyber Coverage:", style='Heading 3')
        cyber = coverage.get('cyber', {})
        self._add_field(doc, "Cyber Coverage Required", "Yes" if cyber.get('required') else "No")
        if cyber.get('required'):
            self._add_field(doc, "Cyber Limit", f"${cyber.get('limit', 0):,.2f}")
        
        # Legal Coverage
        doc.add_paragraph()
        doc.add_paragraph("Legal Expense Coverage:", style='Heading 3')
        legal = coverage.get('legal', {})
        self._add_field(doc, "Legal Expense Required", "Yes" if legal.get('required') else "No")
        if legal.get('required'):
            self._add_field(doc, "Legal Limit", f"${legal.get('limit', 0):,.2f}")
        
        # Liability Coverage
        doc.add_paragraph()
        doc.add_paragraph("Liability Coverage:", style='Heading 3')
        liability = coverage.get('liability', {})
        self._add_field(doc, "CGL Limit", f"${liability.get('cgl_limit', 0):,.2f}")
        self._add_field(doc, "CGL Deductible", "Yes" if liability.get('cgl_deductible') else "No")
        if liability.get('cgl_deductible'):
            self._add_field(doc, "CGL Deductible Amount", f"${liability.get('cgl_deductible_amount', 0):,.2f}")
        self._add_field(doc, "Products/Completed Ops Aggregate", f"${liability.get('products_completed_ops_aggregate', 0):,.2f}")
        self._add_field(doc, "Tenant's Legal Liability", f"${liability.get('tenants_legal_liability', 0):,.2f}")
        self._add_field(doc, "Non-Owned Auto Required", "Yes" if liability.get('non_owned_auto') else "No")
        self._add_field(doc, "SEF #94 Required", "Yes" if liability.get('sef_94') else "No")
        self._add_field(doc, "Employers Liability Required", "Yes" if liability.get('employers_liability') else "No")
        self._add_field(doc, "CPL Required", "Yes" if liability.get('cpl_required') else "No")
        if liability.get('cpl_required'):
            self._add_field(doc, "CPL Limit", f"${liability.get('cpl_limit', 0):,.2f}")
        self._add_field(doc, "Umbrella Required", "Yes" if liability.get('umbrella_required') else "No")
        if liability.get('umbrella_required'):
            self._add_field(doc, "Umbrella Limit", f"${liability.get('umbrella_limit', 0):,.2f}")
        
        # === STEP 5: EMPLOYEES ===
        doc.add_page_break()
        self._add_section_heading(doc, "EMPLOYEES")
        employees = form_data.get('employees', {})
        self._add_field(doc, "Full-Time Employees", employees.get('fulltime', 0))
        self._add_field(doc, "Part-Time Employees", employees.get('parttime', 0))
        self._add_field(doc, "Seasonal Employees", employees.get('seasonal', 0))
        self._add_field(doc, "Family Members", employees.get('family_members', 0))
        self._add_field(doc, "Total Employees", employees.get('total', 0))
        
        doc.add_paragraph()
        doc.add_paragraph("Payroll Breakdown:", style='Heading 3')
        payroll = employees.get('payroll', {})
        self._add_field(doc, "Office Payroll", f"${payroll.get('office', 0):,.2f}")
        self._add_field(doc, "Onsite Payroll", f"${payroll.get('onsite', 0):,.2f}")
        
        doc.add_paragraph()
        doc.add_paragraph("WSIB Information:", style='Heading 3')
        wsib = employees.get('wsib', {})
        self._add_field(doc, "WSIB Number", wsib.get('number'))
        self._add_field(doc, "WSIB Account Type", wsib.get('account_type'))
        self._add_field(doc, "WSIB Clearance Certificate", "Yes" if wsib.get('has_clearance') else "No")
        
        doc.add_paragraph()
        doc.add_paragraph("Workers Compensation Claims:", style='Heading 3')
        claims = employees.get('workers_comp_claims', {})
        self._add_field(doc, "Claims in Past 5 Years", "Yes" if claims.get('has_claims') else "No")
        if claims.get('has_claims'):
            self._add_field(doc, "Number of Claims", claims.get('number_of_claims'))
            self._add_field(doc, "Claims Details", claims.get('details'))
        
        doc.add_paragraph()
        doc.add_paragraph("Safety Program:", style='Heading 3')
        safety = employees.get('safety_program', {})
        self._add_field(doc, "Formal Safety Program", "Yes" if safety.get('has_program') else "No")
        if safety.get('has_program'):
            self._add_field(doc, "Program Description", safety.get('description'))
            self._add_field(doc, "COR Certified", "Yes" if safety.get('cor_certified') else "No")
        
        # === STEP 6: INSURANCE HISTORY ===
        doc.add_page_break()
        self._add_section_heading(doc, "CURRENT OR MOST RECENT POLICY FOR THIS PARTICULAR RISK")
        insurance_history = form_data.get('insurance_history', {})
        
        current_policies = insurance_history.get('current_policies', [])
        if current_policies:
            table = doc.add_table(rows=1, cols=7)
            table.style = 'Light Grid Accent 1'
            header_cells = table.rows[0].cells
            headers = ['Policy Type', 'Broker', 'Insurer', 'Policy Number', 'Effective Date', 'Expiry Date', 'Premium']
            for idx, header in enumerate(headers):
                header_cells[idx].text = header
            
            for policy in current_policies:
                row_cells = table.add_row().cells
                row_cells[0].text = policy.get('policy_type', '')
                row_cells[1].text = policy.get('broker', '')
                row_cells[2].text = policy.get('insurer', '')
                row_cells[3].text = policy.get('policy_number', '')
                row_cells[4].text = policy.get('effective_date', '')
                row_cells[5].text = policy.get('expiry_date', '')
                row_cells[6].text = f"${policy.get('premium', 0):,.2f}"
        
        doc.add_paragraph()
        self._add_section_heading(doc, "LIST OTHER POLICIES HELD BY INSURED")
        other_policies = insurance_history.get('other_policies', [])
        if other_policies:
            table = doc.add_table(rows=1, cols=5)
            table.style = 'Light Grid Accent 1'
            header_cells = table.rows[0].cells
            headers = ['Policy Type', 'Broker', 'Insurer', 'Policy Number', 'Premium']
            for idx, header in enumerate(headers):
                header_cells[idx].text = header
            
            for policy in other_policies:
                row_cells = table.add_row().cells
                row_cells[0].text = policy.get('policy_type', '')
                row_cells[1].text = policy.get('broker', '')
                row_cells[2].text = policy.get('insurer', '')
                row_cells[3].text = policy.get('policy_number', '')
                row_cells[4].text = f"${policy.get('premium', 0):,.2f}"
        
        doc.add_paragraph()
        self._add_section_heading(doc, "CLAIMS INFORMATION (5 YEARS)")
        claims = insurance_history.get('claims', [])
        if claims:
            table = doc.add_table(rows=1, cols=5)
            table.style = 'Light Grid Accent 1'
            header_cells = table.rows[0].cells
            headers = ['Date', 'Type', 'Description', 'Amount Paid', 'Status']
            for idx, header in enumerate(headers):
                header_cells[idx].text = header
            
            for claim in claims:
                row_cells = table.add_row().cells
                row_cells[0].text = claim.get('date', '')
                row_cells[1].text = claim.get('type', '')
                row_cells[2].text = claim.get('description', '')
                row_cells[3].text = f"${claim.get('amount', 0):,.2f}"
                row_cells[4].text = claim.get('status', '')
        
        doc.add_paragraph()
        doc.add_paragraph("Commercial Insurance History:", style='Heading 3')
        history = insurance_history.get('commercial_history', {})
        self._add_field(doc, "Ever Declined/Cancelled/Non-Renewed", "Yes" if history.get('declined_cancelled') else "No")
        if history.get('declined_cancelled'):
            self._add_field(doc, "Details", history.get('details'))
        
        doc.add_paragraph()
        doc.add_paragraph("Lease Agreements:", style='Heading 3')
        lease = insurance_history.get('lease_agreement', {})
        self._add_field(doc, "Has Lease Agreement", "Yes" if lease.get('has_lease') else "No")
        if lease.get('has_lease'):
            self._add_field(doc, "Lease Requirements Met", "Yes" if lease.get('requirements_met') else "No")
            self._add_field(doc, "Lease Requirements", lease.get('requirements'))
        
        # === STEP 7: ADDITIONAL PARTIES ===
        doc.add_page_break()
        self._add_section_heading(doc, "MORTGAGEES")
        mortgagees = form_data.get('mortgagees', [])
        if mortgagees:
            for idx, party in enumerate(mortgagees, 1):
                doc.add_paragraph(f"Mortgagee #{idx}:", style='Heading 3')
                self._add_field(doc, "Name", party.get('name'))
                self._add_field(doc, "Address", party.get('address'))
                self._add_field(doc, "Contact", party.get('contact'))
                doc.add_paragraph()
        else:
            doc.add_paragraph("None listed")
        
        doc.add_paragraph()
        self._add_section_heading(doc, "LOSS PAYEES")
        loss_payees = form_data.get('loss_payees', [])
        if loss_payees:
            for idx, party in enumerate(loss_payees, 1):
                doc.add_paragraph(f"Loss Payee #{idx}:", style='Heading 3')
                self._add_field(doc, "Name", party.get('name'))
                self._add_field(doc, "Address", party.get('address'))
                self._add_field(doc, "Contact", party.get('contact'))
                doc.add_paragraph()
        else:
            doc.add_paragraph("None listed")
        
        doc.add_paragraph()
        self._add_section_heading(doc, "ADDITIONAL INSUREDS (LIABILITY)")
        additional_insureds = form_data.get('additional_insureds', [])
        if additional_insureds:
            for idx, party in enumerate(additional_insureds, 1):
                doc.add_paragraph(f"Additional Insured #{idx}:", style='Heading 3')
                self._add_field(doc, "Name", party.get('name'))
                self._add_field(doc, "Address", party.get('address'))
                self._add_field(doc, "Contact", party.get('contact'))
                self._add_field(doc, "Relationship", party.get('relationship'))
                doc.add_paragraph()
        else:
            doc.add_paragraph("None listed")
        
        # === STEP 8: HIGH HAZARD OPERATIONS ===
        doc.add_page_break()
        self._add_section_heading(doc, "HIGH HAZARD OPERATIONS")
        high_hazard = form_data.get('high_hazard', {})
        
        hazard_operations = [
            'asbestos_removal', 'blasting', 'bridges', 'chimney', 'concrete_cutting',
            'demolition', 'diving', 'docks_wharves', 'drilling', 'excavation',
            'fumigation', 'gunite', 'high_rise', 'lead_removal', 'marine',
            'mold_removal', 'painting_sandblasting', 'piledriving', 'pressure_washing',
            'railway', 'refrigeration', 'roofing_flat', 'roofing_steep', 'scaffolding',
            'snow_removal', 'steeplejack', 'structural_steel', 'tree_work', 'tunnel',
            'waterproofing'
        ]
        
        doc.add_paragraph("Check if any of the following operations are performed:")
        for operation in hazard_operations:
            checked = "☑" if high_hazard.get(operation) else "☐"
            doc.add_paragraph(f"{checked} {operation.replace('_', ' ').title()}")
        
        doc.add_paragraph()
        self._add_field(doc, "High Hazard Operations by Others", "Yes" if high_hazard.get('by_others') else "No")
        if high_hazard.get('by_others'):
            self._add_field(doc, "Details", high_hazard.get('by_others_details'))
        
        # === STEP 9: XCU AND SPECIAL EXPOSURES ===
        doc.add_page_break()
        self._add_section_heading(doc, "DESIGN EXPOSURE")
        xcu = form_data.get('xcu', {})
        design = xcu.get('design', {})
        self._add_field(doc, "Design, Planning, Survey Services", "Yes" if design.get('provides_design') else "No")
        if design.get('provides_design'):
            self._add_field(doc, "Description", design.get('description'))
            self._add_field(doc, "E&O Policy", "Yes" if design.get('has_eo_policy') else "No")
            if design.get('has_eo_policy'):
                self._add_field(doc, "E&O Limit", f"${design.get('eo_limit', 0):,.2f}")
                self._add_field(doc, "E&O Insurer", design.get('eo_insurer'))
        
        doc.add_paragraph()
        self._add_section_heading(doc, "XCU (EXPLOSION, COLLAPSE, UNDERGROUND)")
        xcu_exposure = xcu.get('xcu_exposure', {})
        self._add_field(doc, "XCU Operations Performed", "Yes" if xcu_exposure.get('performs_xcu') else "No")
        if xcu_exposure.get('performs_xcu'):
            self._add_field(doc, "Description", xcu_exposure.get('description'))
        
        doc.add_paragraph()
        self._add_section_heading(doc, "OPERATIONS IN USA")
        usa = xcu.get('usa_operations', {})
        self._add_field(doc, "USA Operations", "Yes" if usa.get('has_usa_operations') else "No")
        if usa.get('has_usa_operations'):
            self._add_field(doc, "Percentage of Revenue", f"{usa.get('percentage_revenue')}%")
            self._add_field(doc, "States", usa.get('states'))
            self._add_field(doc, "Description", usa.get('description'))
        
        doc.add_paragraph()
        self._add_section_heading(doc, "OPERATIONS IN FOREIGN COUNTRIES (OTHER THAN USA)")
        foreign = xcu.get('foreign_operations', {})
        self._add_field(doc, "Foreign Operations", "Yes" if foreign.get('has_foreign_operations') else "No")
        if foreign.get('has_foreign_operations'):
            self._add_field(doc, "Countries", foreign.get('countries'))
            self._add_field(doc, "Description", foreign.get('description'))
        
        # === BROKER RECOMMENDATION ===
        doc.add_page_break()
        self._add_section_heading(doc, "BROKER RECOMMENDATION")
        broker_rec = form_data.get('broker_recommendation', {})
        self._add_field(doc, "Recommend This Risk", "Yes" if broker_rec.get('recommends') else "No")
        if not broker_rec.get('recommends'):
            self._add_field(doc, "Reason for Not Recommending", broker_rec.get('reason'))
        self._add_field(doc, "Additional Comments", broker_rec.get('comments'))
        
        # Application metadata
        doc.add_paragraph()
        doc.add_paragraph()
        doc.add_paragraph(f"Application Status: {application.status.upper()}")
        doc.add_paragraph(f"Created: {application.created_at.strftime('%B %d, %Y at %I:%M %p')}")
        if application.submitted_at:
            doc.add_paragraph(f"Submitted: {application.submitted_at.strftime('%B %d, %Y at %I:%M %p')}")
    
    def _build_contractor_no_location_doc(self, doc, form_data, application):
        """Build document for Contractors WITHOUT Business Location"""
        # Similar to with_location, but skip the location/premises section
        # Implementation would be similar to _build_contractor_with_location_doc
        # but without Step 3 (Location & Premises)
        pass
    
    def _build_business_services_doc(self, doc, form_data, application):
        """Build document for Business Services"""
        # Implementation for Business Services application type
        pass
    
    def _add_section_heading(self, doc, text, level=2):
        """Add a formatted section heading"""
        heading = doc.add_heading(text, level=level)
        heading.style.font.bold = True
        return heading
    
    def _add_field(self, doc, label, value):
        """Add a labeled field to the document"""
        if value is None or value == '':
            value = '[Not Provided]'
        
        para = doc.add_paragraph()
        run_label = para.add_run(f"{label}: ")
        run_label.bold = True
        para.add_run(str(value))

