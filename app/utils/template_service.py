"""
Template Service for Document Generation

Handles Word template processing using docxtpl library.
Provides methods for extracting variables, saving templates, and generating documents.
"""

import os
import sys
import uuid
import json
import subprocess
import platform
from datetime import datetime
from typing import Dict, List, Optional, Any
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename
from docxtpl import DocxTemplate
from docx import Document as DocxDocument

from app.extensions import db
from models import DocumentTemplate, DocumentGenerationLog, Document, DocumentCategory


class TemplateService:
    """Service for managing document templates and generation."""
    
    TEMPLATE_STORAGE_PATH = "instance/document_templates"
    ALLOWED_EXTENSIONS = {'docx'}
    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
    
    @staticmethod
    def convert_docx_to_pdf(docx_path: str, pdf_path: str) -> bool:
        """
        Convert DOCX to PDF using platform-appropriate method.
        
        Args:
            docx_path: Path to source .docx file
            pdf_path: Path to output .pdf file
            
        Returns:
            True if conversion succeeded, False otherwise
        """
        try:
            # Detect platform
            is_windows = platform.system() == 'Windows'
            
            if is_windows:
                # Windows: Use docx2pdf (requires Microsoft Word)
                try:
                    from docx2pdf import convert
                    convert(docx_path, pdf_path)
                    # Set file permissions and ownership for Docker/Unraid compatibility
                    try:
                        os.chmod(pdf_path, 0o666)
                        puid = os.environ.get('PUID')
                        pgid = os.environ.get('PGID')
                        if puid and pgid:
                            os.chown(pdf_path, int(puid), int(pgid))
                    except Exception:
                        pass
                    return True
                except Exception as e:
                    print(f"docx2pdf conversion failed: {e}")
                    return False
            else:
                # Linux/Docker: Use LibreOffice
                try:
                    # Try soffice command (LibreOffice)
                    # --headless: run without GUI
                    # --convert-to pdf: output format
                    # --outdir: output directory
                    output_dir = os.path.dirname(pdf_path)
                    result = subprocess.run(
                        [
                            'soffice',
                            '--headless',
                            '--convert-to', 'pdf',
                            '--outdir', output_dir,
                            docx_path
                        ],
                        capture_output=True,
                        text=True,
                        timeout=60
                    )
                    
                    if result.returncode == 0:
                        # LibreOffice outputs with same basename, need to rename
                        base_name = os.path.basename(docx_path).replace('.docx', '.pdf')
                        temp_pdf = os.path.join(output_dir, base_name)
                        if os.path.exists(temp_pdf) and temp_pdf != pdf_path:
                            os.rename(temp_pdf, pdf_path)
                        # Set file permissions and ownership for Docker/Unraid compatibility
                        if os.path.exists(pdf_path):
                            try:
                                os.chmod(pdf_path, 0o666)
                                puid = os.environ.get('PUID')
                                pgid = os.environ.get('PGID')
                                if puid and pgid:
                                    os.chown(pdf_path, int(puid), int(pgid))
                            except Exception:
                                pass
                        return os.path.exists(pdf_path)
                    else:
                        print(f"LibreOffice conversion failed: {result.stderr}")
                        return False
                except FileNotFoundError:
                    print("LibreOffice not found. Install with: apt-get install libreoffice-writer")
                    return False
                except subprocess.TimeoutExpired:
                    print("PDF conversion timed out")
                    return False
                except Exception as e:
                    print(f"LibreOffice conversion error: {e}")
                    return False
        except Exception as e:
            print(f"PDF conversion error: {e}")
            return False
    
    @staticmethod
    def extract_variables(docx_path: str) -> List[str]:
        """
        Extract Jinja2 template variables from a .docx file.
        
        Args:
            docx_path: Absolute path to the .docx template file
            
        Returns:
            List of variable names found in the template
            
        Raises:
            FileNotFoundError: If template file doesn't exist
            ValueError: If file is not a valid .docx
        """
        if not os.path.exists(docx_path):
            raise FileNotFoundError(f"Template file not found: {docx_path}")
        
        try:
            doc = DocxTemplate(docx_path)
            # Get undeclared template variables (Jinja2 variables used in template)
            variables = doc.get_undeclared_template_variables()
            return sorted(list(variables))
        except Exception as e:
            error_msg = str(e)
            # Provide more helpful error messages for common Jinja2 syntax errors
            if "expected token" in error_msg:
                raise ValueError(f"Invalid Jinja2 syntax in template. {error_msg}. Check your template for malformed variables like {{{{ {{{{ or incomplete {{% %}} tags.")
            elif "unexpected" in error_msg:
                raise ValueError(f"Jinja2 syntax error in template. {error_msg}. Verify all {{{{ }}}} and {{% %}} tags are properly closed.")
            else:
                raise ValueError(f"Error parsing template: {error_msg}")
    
    @staticmethod
    def validate_file(file: FileStorage) -> tuple[bool, Optional[str]]:
        """
        Validate uploaded template file.
        
        Args:
            file: FileStorage object from Flask request
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        if not file:
            return False, "No file provided"
        
        if not file.filename:
            return False, "Empty filename"
        
        # Check extension
        ext = file.filename.rsplit('.', 1)[-1].lower() if '.' in file.filename else ''
        if ext not in TemplateService.ALLOWED_EXTENSIONS:
            return False, f"Invalid file type. Allowed: {', '.join(TemplateService.ALLOWED_EXTENSIONS)}"
        
        # Check file size (read first bytes to avoid loading entire file)
        file.seek(0, os.SEEK_END)
        size = file.tell()
        file.seek(0)  # Reset to beginning
        
        if size > TemplateService.MAX_FILE_SIZE:
            return False, f"File too large. Maximum size: {TemplateService.MAX_FILE_SIZE / (1024*1024):.1f}MB"
        
        if size == 0:
            return False, "File is empty"
        
        return True, None
    
    @staticmethod
    def save_template(file: FileStorage, metadata: Dict[str, Any]) -> DocumentTemplate:
        """
        Save uploaded template to disk and database.
        
        Args:
            file: FileStorage object with .docx file
            metadata: Dictionary with name, description, category, uploaded_by
            
        Returns:
            DocumentTemplate instance
            
        Raises:
            ValueError: If validation fails or template name exists
        """
        # Validate file
        is_valid, error = TemplateService.validate_file(file)
        if not is_valid:
            raise ValueError(error)
        
        # Check if template name already exists
        existing = DocumentTemplate.query.filter_by(name=metadata['name']).first()
        if existing:
            raise ValueError(f"Template with name '{metadata['name']}' already exists")
        
        # Ensure storage directory exists
        os.makedirs(TemplateService.TEMPLATE_STORAGE_PATH, exist_ok=True)
        
        # Set permissions and ownership for Docker/Unraid compatibility (umask=000)
        try:
            os.chmod(TemplateService.TEMPLATE_STORAGE_PATH, 0o777)
            puid = os.environ.get('PUID')
            pgid = os.environ.get('PGID')
            if puid and pgid:
                os.chown(TemplateService.TEMPLATE_STORAGE_PATH, int(puid), int(pgid))
        except Exception:
            pass  # Continue even if chmod/chown fails
        
        # Use original filename with short UUID suffix to prevent collisions
        file_ext = file.filename.rsplit('.', 1)[-1].lower()
        original_filename = secure_filename(file.filename)
        name_without_ext = original_filename.rsplit('.', 1)[0] if '.' in original_filename else original_filename
        unique_suffix = str(uuid.uuid4())[:8]
        stored_filename = f"{name_without_ext}_{unique_suffix}.{file_ext}"
        file_path = os.path.join(TemplateService.TEMPLATE_STORAGE_PATH, stored_filename)
        
        # Save file to disk
        file.save(file_path)
        
        # Set file permissions and ownership for Docker/Unraid compatibility (umask=000)
        try:
            os.chmod(file_path, 0o666)
            puid = os.environ.get('PUID')
            pgid = os.environ.get('PGID')
            if puid and pgid:
                os.chown(file_path, int(puid), int(pgid))
        except Exception:
            pass  # Continue even if chmod/chown fails
        
        try:
            # Extract variables from template
            variables = TemplateService.extract_variables(file_path)
            
            # Get file size
            file_size = os.path.getsize(file_path)
            
            # Create database record
            template = DocumentTemplate(
                name=metadata['name'],
                description=metadata.get('description'),
                category=metadata.get('category'),
                template_filename=file.filename,
                template_path=file_path,
                file_size=file_size,
                uploaded_at=datetime.utcnow(),
                uploaded_by=metadata.get('uploaded_by'),
                field_mappings=json.dumps({"database_fields": [], "extracted_variables": variables}),
                custom_fields=json.dumps({"fields": []}),
                is_active=metadata.get('is_active', True),
                requires_policy=metadata.get('requires_policy', False),
                show_coverages=metadata.get('show_coverages', False),
                show_certificate_holder=metadata.get('show_certificate_holder', False),
                show_named_insured=metadata.get('show_named_insured', False),
                version=1
            )
            
            db.session.add(template)
            db.session.commit()
            
            return template
            
        except Exception as e:
            # Clean up file if database operation fails
            if os.path.exists(file_path):
                os.remove(file_path)
            raise ValueError(f"Failed to save template: {str(e)}")
    
    @staticmethod
    def build_context(template: DocumentTemplate, 
                     client_code: Optional[str],
                     policy_id: Optional[int],
                     custom_values: Dict[str, Any],
                     certificate_holder_id: Optional[int] = None,
                     named_insured_id: Optional[int] = None) -> Dict[str, Any]:
        """
        Build rendering context from field mappings and custom values.
        
        Args:
            template: DocumentTemplate instance with field_mappings
            client_code: Client customer code (optional)
            policy_id: Policy ID (optional)
            custom_values: Dictionary of custom field values from user
            certificate_holder_id: Contact ID for certificate holder (optional)
            named_insured_id: Contact ID for named insured (optional)
            
        Returns:
            Dictionary with all variables for template rendering
            
        Raises:
            ValueError: If required fields are missing or invalid
        """
        from app.utils.field_resolver import FieldResolver
        
        context = {}
        
        # Parse field mappings
        try:
            mappings = json.loads(template.field_mappings)
            database_fields = mappings.get('database_fields', [])
        except json.JSONDecodeError:
            raise ValueError("Invalid field mappings JSON")
        
        # Resolve database fields
        for field_mapping in database_fields:
            var_name = field_mapping.get('variable_name')
            source_table = field_mapping.get('source_table')
            source_field = field_mapping.get('source_field')
            
            if not all([var_name, source_table, source_field]):
                continue  # Skip incomplete mappings
            
            try:
                value = FieldResolver.resolve(
                    source_table, 
                    source_field, 
                    client_code, 
                    policy_id,
                    certificate_holder_id=certificate_holder_id,
                    named_insured_id=named_insured_id
                )
                
                # Handle checkbox fields (naming convention: starts with 'chk_')
                # Convert boolean to checkbox symbols: ☒ (checked) or ☐ (unchecked)
                if var_name.startswith('chk_') and isinstance(value, bool):
                    context[var_name] = '\u2612' if value else '\u2610'
                else:
                    context[var_name] = value
            except Exception as e:
                # Log error but continue (template may have optional fields)
                print(f"Warning: Failed to resolve {var_name}: {e}")
                context[var_name] = ""
        
        # Process custom field values with proper type handling
        try:
            custom_fields_data = json.loads(template.custom_fields) if template.custom_fields else {}
            custom_fields_list = custom_fields_data.get('fields', [])
            
            for field_def in custom_fields_list:
                field_name = field_def.get('name')
                field_type = field_def.get('field_type', 'text')
                
                if field_name in custom_values:
                    value = custom_values[field_name]
                    
                    # Handle checkbox fields - convert to checkbox symbols: ☒ (checked) or ☐ (unchecked)
                    if field_type == 'checkbox':
                        if value is True or str(value).lower() == 'true':
                            context[field_name] = '\u2612'
                        else:
                            context[field_name] = '\u2610'
                    else:
                        context[field_name] = value
                elif field_def.get('default_value') is not None:
                    # Use default value if provided
                    default_value = field_def.get('default_value')
                    if field_type == 'checkbox':
                        context[field_name] = '\u2612' if default_value else '\u2610'
                    else:
                        context[field_name] = default_value
                else:
                    context[field_name] = ''
        except Exception as e:
            # If custom fields parsing fails, fall back to direct values
            print(f"Warning: Failed to process custom fields: {e}")
            context.update(custom_values)
        
        # Add automatic system fields
        from datetime import datetime
        context['current_date'] = datetime.now().strftime('%Y-%m-%d')
        context['current_datetime'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        context['current_year'] = datetime.now().year
        context['today'] = datetime.now().strftime('%Y-%m-%d')  # Alias for current_date
        
        return context
    
    @staticmethod
    def generate_document(template_id: int,
                         client_code: Optional[str],
                         policy_id: Optional[int],
                         custom_values: Dict[str, Any],
                         certificate_holder_id: Optional[int] = None,
                         named_insured_id: Optional[int] = None,
                         generated_by: Optional[str] = None,
                         activity_params: Optional[Dict[str, Any]] = None) -> Document:
        """
        Generate a document from template.
        
        Args:
            template_id: ID of DocumentTemplate to use
            client_code: Client customer code (optional)
            policy_id: Policy ID (optional)
            custom_values: Dictionary of custom field values
            certificate_holder_id: Contact ID for certificate holder (optional)
            named_insured_id: Contact ID for named insured (optional)
            generated_by: Username/email of generator
            activity_params: Activity tracking parameters (status, priority, description, follow_up_date)
            
        Returns:
            Document instance with generated file
            
        Raises:
            ValueError: If template not found or generation fails
        """
        # Get template
        template = DocumentTemplate.query.get(template_id)
        if not template:
            raise ValueError(f"Template {template_id} not found")
        
        if not template.is_active:
            raise ValueError(f"Template '{template.name}' is inactive")
        
        # Check requirements
        if template.requires_policy and not policy_id:
            raise ValueError("This template requires a policy_id")
        
        generation_log = None
        try:
            # Build context
            context = TemplateService.build_context(
                template, 
                client_code, 
                policy_id, 
                custom_values,
                certificate_holder_id,
                named_insured_id
            )
            
            # Load template
            doc = DocxTemplate(template.template_path)
            
            # Render with context
            doc.render(context)
            
            # Build meaningful filename components
            template_name_clean = template.name.replace(' ', '_').replace('/', '_')
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # Get client name if available
            client_name = None
            if client_code:
                from models import Client
                client = Client.query.filter_by(customer_code=client_code).first()
                if client:
                    if client.company_name:
                        client_name = client.company_name
                    else:
                        client_name = f"{client.first_name} {client.last_name}"
                    
                    # Sanitize for Windows filesystem: remove/replace problematic characters
                    client_name = (
                        client_name
                        .replace('/', '_')
                        .replace('\\', '_')
                        .replace(':', '_')
                        .replace('*', '_')
                        .replace('?', '_')
                        .replace('"', '_')
                        .replace('<', '_')
                        .replace('>', '_')
                        .replace('|', '_')
                        .replace('.', '')  # Remove periods entirely
                        .replace(' ', '_')  # Replace spaces last
                        .strip('_')  # Remove leading/trailing underscores
                    )
                    # Limit length and ensure it doesn't end with a space or period
                    client_name = client_name[:50].rstrip('._')
            
            # Get policy number if available
            policy_number = None
            if policy_id:
                from models import Policy
                policy = Policy.query.get(policy_id)
                if policy and policy.policy_number:
                    policy_number = policy.policy_number.replace(' ', '_').replace('/', '_')
            
            # Build filename: TemplateName_ClientName_PolicyNumber_Timestamp.pdf
            filename_parts = [template_name_clean]
            if client_name:
                filename_parts.append(client_name)
            if policy_number:
                filename_parts.append(policy_number)
            filename_parts.append(timestamp)
            
            output_filename = '_'.join(filename_parts) + '.pdf'
            
            # Build directory name with client name
            if client_name:
                dir_name = f"{client_code}_{client_name}"
            else:
                dir_name = client_code
            
            # Determine storage path based on what data is available
            if client_code:
                if policy_number:
                    # Client + Policy: docs/clientdocuments/CLIENTCODE_ClientName/POLICYNUMBER/
                    policy_folder = policy_number.replace('/', '_').replace('\\', '_')
                    output_dir = f"docs/clientdocuments/{dir_name}/{policy_folder}"
                else:
                    # Client only: docs/clientdocuments/CLIENTCODE_ClientName/general/
                    output_dir = f"docs/clientdocuments/{dir_name}/general"
            else:
                # No client: docs/templates/TEMPLATENAME/
                template_folder = template_name_clean[:50]  # Limit length
                output_dir = f"docs/templates/{template_folder}"
            
            os.makedirs(output_dir, exist_ok=True)
            
            # Set permissions and ownership for Docker/Unraid compatibility (umask=000)
            try:
                os.chmod(output_dir, 0o777)
                # Also set permissions on parent directories
                parent_dir = os.path.dirname(output_dir)
                if os.path.exists(parent_dir):
                    os.chmod(parent_dir, 0o777)
                
                # Set ownership
                puid = os.environ.get('PUID')
                pgid = os.environ.get('PGID')
                if puid and pgid:
                    uid = int(puid)
                    gid = int(pgid)
                    os.chown(output_dir, uid, gid)
                    if os.path.exists(parent_dir):
                        os.chown(parent_dir, uid, gid)
            except Exception:
                pass  # Continue even if chmod/chown fails
            
            # Add short UUID suffix to prevent collisions while keeping name recognizable
            name_without_ext = output_filename.rsplit('.', 1)[0] if '.' in output_filename else output_filename
            file_ext = output_filename.rsplit('.', 1)[-1] if '.' in output_filename else 'pdf'
            unique_suffix = str(uuid.uuid4())[:8]
            stored_filename = f"{name_without_ext}_{unique_suffix}.{file_ext}"
            output_path = os.path.join(output_dir, stored_filename)
            
            # Save as temporary .docx first
            temp_docx_path = output_path.replace('.pdf', '.docx')
            doc.save(temp_docx_path)
            
            # Set file permissions and ownership for Docker/Unraid compatibility (umask=000)
            try:
                os.chmod(temp_docx_path, 0o666)
                puid = os.environ.get('PUID')
                pgid = os.environ.get('PGID')
                if puid and pgid:
                    os.chown(temp_docx_path, int(puid), int(pgid))
            except Exception:
                pass  # Continue even if chmod/chown fails
            
            # Convert to PDF using platform-appropriate method
            conversion_success = TemplateService.convert_docx_to_pdf(temp_docx_path, output_path)
            
            if conversion_success:
                # Delete temporary .docx file after successful conversion
                if os.path.exists(temp_docx_path):
                    try:
                        os.remove(temp_docx_path)
                    except:
                        pass  # Ignore cleanup errors
            else:
                # If PDF conversion fails, fall back to keeping the .docx
                print(f"Warning: PDF conversion failed. Using .docx format instead.")
                output_path = temp_docx_path
                stored_filename = stored_filename.replace('.pdf', '.docx')
                output_filename = output_filename.replace('.pdf', '.docx')
                file_ext = 'docx'
            
            # Find document category based on template's category name
            doc_category = None
            if template.category:
                doc_category = DocumentCategory.query.filter_by(
                    name=template.category,
                    is_active=True
                ).first()
            
            # Fallback to CERTIFICATE category or any client_document category
            if not doc_category:
                doc_category = DocumentCategory.query.filter_by(name='CERTIFICATE').first()
            if not doc_category:
                doc_category = DocumentCategory.query.filter_by(category_type='client_document').first()
            
            # Last resort: use first active category
            if not doc_category:
                doc_category = DocumentCategory.query.filter_by(is_active=True).first()
            
            if not doc_category:
                raise ValueError("No document category found. Please configure document categories.")
            
            # Create Document record
            # Determine MIME type based on file extension
            if file_ext == 'pdf':
                mime_type = 'application/pdf'
            else:
                mime_type = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
            
            document = Document(
                client_customer_code=client_code,
                policy_id=policy_id,
                template_id=template_id,
                document_category_id=doc_category.id if doc_category else 1,
                document_type='client',
                filename=output_filename,
                stored_filename=stored_filename,
                file_path=output_path,
                file_size=os.path.getsize(output_path),
                mime_type=mime_type,
                uploaded_by=generated_by,
                uploaded_at=datetime.now().date(),
                metadata_json=json.dumps({
                    'generated_from_template': template.name,
                    'template_version': template.version,
                    'generation_timestamp': datetime.utcnow().isoformat(),
                    'output_format': file_ext
                })
            )
            
            db.session.add(document)
            db.session.flush()  # Get document.id
            
            # Create activity for document generation
            if client_code:  # Only create activity if there's a client
                from models import ClientActivity
                from flask import g
                
                # Use provided activity params or defaults
                if activity_params:
                    status = activity_params.get('status', 'closed')
                    priority = activity_params.get('priority', 'low')
                    # Use provided description, or fallback to default if empty/None
                    user_description = activity_params.get('description')
                    description = user_description if user_description else template.name
                    follow_up_date = activity_params.get('follow_up_date')
                else:
                    status = 'closed'
                    priority = 'low'
                    description = template.name
                    follow_up_date = None
                
                activity = ClientActivity(
                    activity_type='document_generated',
                    source='system',
                    title=f'Document Generated: {template.name}',
                    description=description,
                    status=status,
                    priority=priority,
                    follow_up_date=follow_up_date,
                    client_customer_code=client_code,
                    related_policy_id=policy_id,
                    related_document_id=document.id,
                    created_by_user_id=g.current_user.id if hasattr(g, 'current_user') and g.current_user else None
                )
                db.session.add(activity)
            
            # Create generation log (success)
            generation_log = DocumentGenerationLog(
                template_id=template_id,
                document_id=document.id,
                client_customer_code=client_code,
                policy_id=policy_id,
                generated_by=generated_by,
                generated_at=datetime.utcnow(),
                field_values_snapshot=json.dumps(context),
                success=True
            )
            
            db.session.add(generation_log)
            db.session.commit()
            
            return document
            
        except Exception as e:
            db.session.rollback()
            
            # Create generation log (failure)
            generation_log = DocumentGenerationLog(
                template_id=template_id,
                client_customer_code=client_code,
                policy_id=policy_id,
                generated_by=generated_by,
                generated_at=datetime.utcnow(),
                field_values_snapshot=json.dumps(custom_values),
                success=False,
                error_message=str(e)
            )
            
            db.session.add(generation_log)
            db.session.commit()
            
            raise ValueError(f"Document generation failed: {str(e)}")
