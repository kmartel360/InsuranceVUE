"""
Template Service for Document Generation

Handles Word template processing using docxtpl library.
Provides methods for extracting variables, saving templates, and generating documents.
"""

import contextlib
import json
import logging
import os
import re
import uuid
from collections.abc import Callable
from datetime import datetime
from typing import Any

import sqlalchemy as sa
from docxtpl import DocxTemplate
from jinja2.sandbox import SandboxedEnvironment

from app.db import utc_now
from app.extensions import db
from app.utils.documents.document_service import DocumentService
from app.utils.documents.pdf_conversion import convert_docx_to_pdf
from app.utils.uploads import UploadedFile, secure_filename
from models import Document, DocumentCategory, DocumentGenerationLog, DocumentTemplate

logger = logging.getLogger(__name__)


class TemplateService:
    """Service for managing document templates and generation."""
    
    TEMPLATE_STORAGE_PATH = "instance/document_templates"  # fallback default
    ALLOWED_EXTENSIONS = {'docx', 'pdf'}
    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB fallback default

    @classmethod
    def _get_storage_path(cls) -> str:
        """Return the template storage path from SystemSettings (with fallback).

        Handles both absolute and relative stored values.
        """
        try:
            from app.utils.core.settings_service import SettingsService
            val = SettingsService.get('documents.template_storage_path',
                                       default=cls.TEMPLATE_STORAGE_PATH)
            from pathlib import Path as _Path
            p = _Path(val)
            if p.is_absolute():
                return str(p)
            # Resolve relative to project root (documents/ -> utils/ -> app/ -> repo root)
            project_root = _Path(__file__).parent.parent.parent.parent
            return str(project_root / p)
        except Exception:
            return cls.TEMPLATE_STORAGE_PATH

    @classmethod
    def _get_max_file_size(cls) -> int:
        """Return the max upload size in bytes from SystemSettings (with fallback)."""
        try:
            from app.utils.core.settings_service import SettingsService
            mb = SettingsService.get('documents.max_upload_size_mb', default=10)
            return int(mb) * 1024 * 1024
        except Exception:
            return cls.MAX_FILE_SIZE

    @staticmethod
    def _category_folder_name(category: str | None) -> str:
        """Filesystem-safe subfolder name for a template category (falls back to 'uncategorized')."""
        import re
        if not category or not category.strip():
            return "uncategorized"
        slug = re.sub(r'[^a-z0-9]+', '_', category.strip().lower()).strip('_')
        return slug or "uncategorized"

    @staticmethod
    def extract_pdf_fields(pdf_path: str) -> list[str]:
        """
        Extract AcroForm field names from a PDF using pdftk.

        Returns field names in document order — the order pdftk's AcroForm field
        tree reports them in, which tracks the PDF's page/field order — not
        alphabetical, so the field-mapping UI's "Document order" vs "A-Z" toggle
        actually differs for PDF form templates (same contract as extract_variables()
        for .docx templates).
        Returns an empty list if pdftk is unavailable or the PDF has no form fields.
        """
        return list(TemplateService._get_pdf_field_info(pdf_path).keys())

    @staticmethod
    def _get_pdf_field_info(pdf_path: str) -> dict[str, dict]:
        """
        Parse full AcroForm field metadata from a PDF via pdftk dump_data_fields_utf8.

        Returns a dict keyed by field name::

            {
              'FieldName': {
                'type':          'Text' | 'Button' | 'Choice' | 'Signature',
                'state_options': ['Off', 'Yes'],   # only for Button fields
                'value':         'Off',             # current value in the PDF
              },
              ...
            }
        """
        import subprocess
        info: dict[str, dict] = {}
        try:
            result = subprocess.run(
                ['pdftk', pdf_path, 'dump_data_fields_utf8'],
                capture_output=True, text=True, timeout=30
            )
            current: dict = {}
            for line in result.stdout.splitlines():
                if line.startswith('---'):
                    if current.get('name'):
                        info[current['name']] = {
                            'type':          current.get('type', 'Text'),
                            'state_options': current.get('state_options', []),
                            'value':         current.get('value', ''),
                        }
                    current = {}
                elif line.startswith('FieldType:'):
                    current['type'] = line.split(':', 1)[1].strip()
                elif line.startswith('FieldName:'):
                    current['name'] = line.split(':', 1)[1].strip()
                elif line.startswith('FieldValue:'):
                    current['value'] = line.split(':', 1)[1].strip()
                elif line.startswith('FieldStateOption:'):
                    current.setdefault('state_options', []).append(
                        line.split(':', 1)[1].strip()
                    )
            # flush last block
            if current.get('name'):
                info[current['name']] = {
                    'type':          current.get('type', 'Text'),
                    'state_options': current.get('state_options', []),
                    'value':         current.get('value', ''),
                }
        except (FileNotFoundError, subprocess.TimeoutExpired, Exception) as exc:
            logger.warning("pdftk unavailable or failed — no fields extracted: %s", exc)
        return info

    @staticmethod
    def _order_variables_by_document_position(doc: 'DocxTemplate', variables: set) -> list[str]:
        """Order a set of Jinja2 variable names by where each first appears in the
        template's merged XML ({{ }} / {% %} tags), falling back to the end of the
        list (alphabetically among themselves) for any name the regex can't locate
        (e.g. only reachable through a nested expression the scanner doesn't parse).

        docxtpl's own get_xml() only works post-render, so the merged body +
        header/footer XML is rebuilt here the same way
        DocxTemplate.get_undeclared_template_variables() does it internally.
        """
        try:
            from docx import Document as _Document
            from docx.oxml import parse_xml as _parse_xml

            temp_doc = _Document(doc.template_file)
            xml = doc.xml_to_string(temp_doc._element.body)
            xml = doc.patch_xml(xml)
            for uri in (doc.HEADER_URI, doc.FOOTER_URI):
                for _rel_key, val in temp_doc._part.rels.items():
                    if val.reltype == uri and val.target_part.blob:
                        _xml = doc.xml_to_string(_parse_xml(val.target_part.blob))
                        xml += doc.patch_xml(_xml)
        except Exception:
            return sorted(variables)

        token_re = re.compile(r'[a-zA-Z_][a-zA-Z0-9_]*')
        positions: dict[str, int] = {}
        for tag_match in re.finditer(r'\{[{%].*?[%}]\}', xml, re.DOTALL):
            tag_start = tag_match.start()
            for tok_match in token_re.finditer(tag_match.group(0)):
                name = tok_match.group(0)
                if name in variables and name not in positions:
                    positions[name] = tag_start + tok_match.start()

        unresolved = sorted(v for v in variables if v not in positions)
        ordered = sorted(positions, key=lambda v: positions[v])
        return ordered + unresolved

    @staticmethod
    @staticmethod
    def _sandboxed_jinja_env() -> SandboxedEnvironment:
        """Return a hardened Jinja2 SandboxedEnvironment for docxtpl parsing & rendering."""
        env = SandboxedEnvironment(
            finalize=lambda value: "" if value is None else value,
        )
        for unsafe_global in ("lipsum", "cycler", "joiner", "namespace"):
            env.globals.pop(unsafe_global, None)
        return env

    @staticmethod
    def extract_variables(docx_path: str) -> list[str]:
        """
        Extract Jinja2 template variables from a .docx file.
        
        Args:
            docx_path: Absolute path to the .docx template file
            
        Returns:
            List of variable names in document order (first appearance) — the
            field-mapping UI can re-sort alphabetically client-side if preferred.
            
        Raises:
            FileNotFoundError: If template file doesn't exist
            ValueError: If file is not a valid .docx
        """
        if not os.path.exists(docx_path):
            raise FileNotFoundError(f"Template file not found: {docx_path}")
        
        try:
            doc = DocxTemplate(docx_path)
            # Get undeclared template variables (Jinja2 variables used in template).
            # This is a set — Jinja2 gives no ordering — so re-order it to match the
            # position each name first appears in the document instead of A-Z.
            variables = doc.get_undeclared_template_variables(
                jinja_env=TemplateService._sandboxed_jinja_env(),
            )
            return TemplateService._order_variables_by_document_position(doc, variables)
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
    def validate_file(file: UploadedFile) -> tuple[bool, str | None]:
        """
        Validate uploaded template file.
        
        Args:
            file: UploadedFile object from Flask request
            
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
        
        if size > TemplateService._get_max_file_size():
            return False, f"File too large. Maximum size: {TemplateService._get_max_file_size() / (1024*1024):.0f}MB"
        
        if size == 0:
            return False, "File is empty"

        # Verify magic bytes match the claimed extension
        header = file.read(8)
        file.seek(0)
        if ext == "docx" and not header.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")):
            return False, "Invalid DOCX file signature"
        if ext == "pdf" and not header.startswith(b"%PDF-"):
            return False, "Invalid PDF file signature"
        
        return True, None
    
    @staticmethod
    def save_template(file: UploadedFile, metadata: dict[str, Any]) -> DocumentTemplate:
        """
        Save uploaded template to disk and database.
        
        Args:
            file: UploadedFile object with .docx file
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
        existing = db.session.execute(
            sa.select(DocumentTemplate).where(DocumentTemplate.name == metadata['name'])
        ).scalar_one_or_none()
        if existing:
            raise ValueError(f"Template with name '{metadata['name']}' already exists")
        
        # Ensure storage directory exists — templates are sorted into a per-category
        # subfolder (falls back to 'uncategorized') rather than one flat directory.
        from pathlib import Path
        category_folder = TemplateService._category_folder_name(metadata.get('category'))
        storage_path = Path(TemplateService._get_storage_path()) / category_folder
        DocumentService.ensure_directory(storage_path)

        # Use original filename with short UUID suffix to prevent collisions
        file_ext = file.filename.rsplit('.', 1)[-1].lower()
        original_filename = secure_filename(file.filename)
        name_without_ext = original_filename.rsplit('.', 1)[0] if '.' in original_filename else original_filename
        unique_suffix = str(uuid.uuid4())[:8]
        stored_filename = f"{name_without_ext}_{unique_suffix}.{file_ext}"
        file_path = os.path.join(str(storage_path), stored_filename)
        file.save(file_path)
        DocumentService.set_file_permissions(Path(file_path))

        try:
            is_pdf = file_ext == 'pdf'
            if is_pdf:
                # PDF AcroForm: extract field names instead of Jinja2 variables
                variables = TemplateService.extract_pdf_fields(file_path)
                template_type = 'pdf_form'
            else:
                # Word template: extract Jinja2 {{variables}}
                variables = TemplateService.extract_variables(file_path)
                template_type = 'docx'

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
                uploaded_at=utc_now(),
                uploaded_by=metadata.get('uploaded_by'),
                field_mappings={"database_fields": [], "custom_fields": [], "extracted_variables": variables},
                template_purpose=metadata.get('template_purpose'),
                is_active=metadata.get('is_active', True),
                requires_policy=metadata.get('requires_policy', False),
                show_coverages=metadata.get('show_coverages', False),
                show_certificate_holder=metadata.get('show_certificate_holder', False),
                show_named_insured=metadata.get('show_named_insured', False),
                template_type=template_type,
                version=1,
                coverage_template_id=metadata.get('coverage_template_id'),
            )

            db.session.add(template)
            db.session.flush()

            return template

        except Exception as e:
            # Clean up file if database operation fails
            if os.path.exists(file_path):
                os.remove(file_path)
            raise ValueError(f"Failed to save template: {str(e)}")
    
    @staticmethod
    def audit_snapshot(template: DocumentTemplate,
                       context: dict[str, Any],
                       custom_values: dict[str, Any] | None) -> str:
        """Return the generation-log snapshot: mapped database fields only.

        Values typed into the generate dialog (e.g. banking details) are one-off
        and must never be persisted, so custom fields are excluded.
        """
        mappings = template.field_mappings or {}
        database_names = {
            m.get('variable_name') for m in mappings.get('database_fields', []) or []
        }
        typed_names = {f.get('name') for f in mappings.get('custom_fields', []) or []}
        typed_names.update((custom_values or {}).keys())
        snapshot = {
            key: value for key, value in context.items()
            if key in database_names and key not in typed_names
        }
        return json.dumps(snapshot, default=str)

    @staticmethod
    def build_context(template: DocumentTemplate, 
                     client_code: str | None,
                     policy_id: int | None,
                     custom_values: dict[str, Any],
                     certificate_holder_id: int | None = None,
                     named_insured_id: int | None = None,
                     selected_vehicle_indices: list[int] | None = None,
                     is_pdf_form: bool = False) -> dict[str, Any]:
        """
        Build rendering context from field mappings and custom values.
        
        Args:
            template: DocumentTemplate instance with field_mappings
            client_code: Client customer code (optional)
            policy_id: Policy ID (optional)
            custom_values: Dictionary of custom field values from user
            certificate_holder_id: Contact ID for certificate holder (optional)
            named_insured_id: Contact ID for named insured (optional)
            selected_vehicle_indices: Ordered list of 0-based vehicle indices for
                auto_vehicle_selected_N source tables (optional)
            
        Returns:
            Dictionary with all variables for template rendering
            
        Raises:
            ValueError: If required fields are missing or invalid
        """
        from app.utils.documents.field_resolver import FieldResolver
        
        context = {}
        
        mappings = template.field_mappings or {}
        database_fields = mappings.get('database_fields', [])
        
        # Resolve database fields
        for field_mapping in database_fields:
            var_name = field_mapping.get('variable_name')
            source_table = field_mapping.get('source_table')
            source_field = field_mapping.get('source_field')
            
            if not all([var_name, source_table, source_field]):
                continue  # Skip incomplete mappings
            
            try:
                # Backward-compat: if a field is mapped to the generic 'contact' table
                # but its variable name starts with 'named_insured', route it to the
                # named insured contact so both contacts resolve independently.
                effective_cert_id = certificate_holder_id
                if source_table == 'contact' and var_name.startswith('named_insured'):
                    effective_cert_id = named_insured_id

                value = FieldResolver.resolve(
                    source_table, 
                    source_field, 
                    client_code, 
                    policy_id,
                    certificate_holder_id=effective_cert_id,
                    named_insured_id=named_insured_id,
                    selected_vehicle_indices=selected_vehicle_indices
                )
                
                # For docx: convert chk_* booleans to Unicode checkbox symbols.
                # For PDF AcroForms: keep raw value — fill_pdf_form handles type-aware normalisation.
                if not is_pdf_form and var_name.startswith('chk_') and isinstance(value, bool):
                    context[var_name] = '\u2612' if value else '\u2610'
                else:
                    context[var_name] = value
            except Exception as e:
                # Log but continue — templates may have optional fields
                logger.warning("Failed to resolve field '%s': %s", var_name, e)
                context[var_name] = ""
        
        # Process custom field values with proper type handling
        try:
            custom_fields_list = mappings.get('custom_fields', [])
            
            for field_def in custom_fields_list:
                field_name = field_def.get('name')
                field_type = field_def.get('field_type', 'text')
                
                if field_name in custom_values:
                    value = custom_values[field_name]
                    
                    # For docx: convert checkbox fields to Unicode symbols.
                    # For PDF AcroForms: keep raw value — fill_pdf_form handles it.
                    if field_type == 'checkbox' and not is_pdf_form:
                        if value is True or str(value).lower() == 'true':
                            context[field_name] = '\u2612'
                        else:
                            context[field_name] = '\u2610'
                    else:
                        context[field_name] = value
                elif field_def.get('default_value') is not None:
                    # Use default value if provided
                    default_value = field_def.get('default_value')
                    if field_type == 'checkbox' and not is_pdf_form:
                        context[field_name] = '\u2612' if default_value else '\u2610'
                    else:
                        context[field_name] = default_value
                else:
                    context[field_name] = ''
        except Exception as e:
            # If custom fields parsing fails, fall back to direct values
            logger.warning("Failed to process custom fields: %s", e)
            context.update(custom_values)

        # Add automatic system fields
        from app.utils.core.settings_service import app_now
        now = app_now()
        context['current_date'] = now.strftime('%Y-%m-%d')
        context['current_datetime'] = now.strftime('%Y-%m-%d %H:%M:%S')
        context['current_year'] = now.year
        context['today'] = now.strftime('%Y-%m-%d')  # Alias for current_date
        
        return context

    # Values that should be treated as "checked" when filling a Button (checkbox/radio) field.
    _PDF_TRUTHY = frozenset({'yes', 'true', '1', 'on', '\u2612'})

    @staticmethod
    def fill_pdf_form(template_path: str, context: dict[str, Any], output_path: str, *, flatten: bool = True) -> None:
        """
        Fill a PDF AcroForm using pdftk + fdfgen and write the flattened PDF.

        Field-type handling:
          - Button (checkbox / radio): truthy values → the field's checked export value
            (usually 'Yes' or 'On'); falsy → 'Off'.
          - Choice (listbox / combo): value must exactly match one of the export options;
            unrecognised values are passed through so pdftk can reject/ignore them.
          - Text / Signature: value is stringified as-is.

        Args:
            template_path: Absolute path to the source PDF form.
            context: Dict mapping AcroForm field names to their intended values.
            output_path: Destination path for the flattened, filled PDF.

        Raises:
            RuntimeError: If pdftk is unavailable or returns a non-zero exit code.
        """
        import subprocess
        try:
            from fdfgen import forge_fdf
        except ImportError as exc:
            raise RuntimeError("fdfgen is not installed. Add 'fdfgen' to requirements.txt.") from exc

        # Gather field metadata (type + allowed state options) from the template PDF.
        field_info = TemplateService._get_pdf_field_info(template_path)

        # Build FDF data: list of (field_name, value) tuples with type-aware normalisation.
        fields = []
        for name, value in context.items():
            info = field_info.get(name, {})
            field_type = info.get('type', 'Text')   # Text | Button | Choice | Signature
            state_options = info.get('state_options', [])

            if field_type == 'Button':
                val_str = str(value).strip() if value is not None else ''

                # Case 1: value directly names a state option (radio group, or a PDF
                # checkbox whose export value isn't 'Yes'/'On').
                # Match case-insensitively; never treat 'Off' as a valid selection.
                matching_option = next(
                    (s for s in state_options
                     if s.lower() == val_str.lower() and s.lower() != 'off'),
                    None
                )
                if matching_option:
                    fields.append((name, matching_option))

                else:
                    # Case 2: simple boolean checkbox — truthy → checked export value,
                    # falsy → 'Off'.
                    checked_val = next(
                        (s for s in state_options if s.lower() != 'off'),
                        'Yes'
                    )
                    is_truthy = (value is True) or (val_str.lower() in TemplateService._PDF_TRUTHY)
                    fields.append((name, checked_val if is_truthy else 'Off'))

            elif value is None:
                fields.append((name, ''))
            elif isinstance(value, bool):
                # Fallback for raw booleans on non-Button fields (shouldn't normally occur)
                fields.append((name, str(value)))
            else:
                fields.append((name, str(value)))

        fdf_data = forge_fdf('', fields, [], [], [])

        # Write FDF to a temp file adjacent to the output
        import tempfile
        with tempfile.NamedTemporaryFile(suffix='.fdf', delete=False) as fdf_file:
            fdf_path = fdf_file.name
            fdf_file.write(fdf_data)

        try:
            result = subprocess.run(
                ['pdftk', template_path, 'fill_form', fdf_path,
                 'output', output_path, *(['flatten'] if flatten else [])],
                capture_output=True, text=True, timeout=60
            )
            if result.returncode != 0:
                raise RuntimeError(
                    f"pdftk failed (exit {result.returncode}): {result.stderr.strip()}"
                )
        except FileNotFoundError as exc:
            raise RuntimeError(
                "pdftk is not installed or not on PATH. "
                "Install pdftk-java on the server (Dockerfile already includes it)."
            ) from exc
        finally:
            import os as _os
            if _os.path.exists(fdf_path):
                _os.remove(fdf_path)

    @staticmethod
    def generate_document(template_id: int,
                         client_code: str | None,
                         policy_id: int | None,
                         custom_values: dict[str, Any],
                         certificate_holder_id: int | None = None,
                         named_insured_id: int | None = None,
                         generated_by: str | None = None,
                         activity_params: dict[str, Any] | None = None,
                         selected_vehicle_indices: list[int] | None = None,
                         extra_context_builder: Callable[[Any], dict[str, Any]] | None = None,
                         generated_by_user_id: int | None = None) -> Document:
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
            extra_context_builder: Optional callback invoked with the live DocxTemplate instance
                (docx path only) right before render() — lets callers build docxtpl subdocs
                (via doc.new_subdoc()) for rich, code-generated content and merge them into the
                render context. Returned dict is merged into context, overriding any colliding keys.
            
        Returns:
            Document instance with generated file
            
        Raises:
            ValueError: If template not found or generation fails
        """
        # Get template
        template = db.session.get(DocumentTemplate, template_id)
        if not template:
            raise ValueError(f"Template {template_id} not found")
        
        if not template.is_active:
            raise ValueError(f"Template '{template.name}' is inactive")
        
        # Check requirements
        if template.requires_policy and not policy_id:
            raise ValueError("This template requires a policy_id")
        
        generation_log = None
        try:
            is_pdf_form = getattr(template, 'template_type', 'docx') == 'pdf_form'

            # Build context (same field resolver for both docx and pdf_form;
            # is_pdf_form prevents Unicode checkbox conversion for AcroForms)
            context = TemplateService.build_context(
                template, 
                client_code, 
                policy_id, 
                custom_values,
                certificate_holder_id,
                named_insured_id,
                selected_vehicle_indices=selected_vehicle_indices,
                is_pdf_form=is_pdf_form
            )

            # Build filename components (shared by both paths) — strip path traversal tokens
            template_name_clean = secure_filename(template.name) or f"template_{template.id}"
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

            client_name = None
            if client_code:
                from models import Client
                client = db.session.execute(
                    sa.select(Client).where(Client.customer_code == client_code)
                ).scalar_one_or_none()
                if client:
                    client_name = client.name or client.customer_code
                    client_name = DocumentService.sanitize_client_name(client_name)

            policy_number = None
            if policy_id:
                from models import PolicyRewriteQuote
                quote = db.session.get(PolicyRewriteQuote, policy_id)
                if quote and quote.policy_number:
                    policy_number = secure_filename(quote.policy_number) or None

            filename_parts = [template_name_clean]
            if client_name:
                filename_parts.append(client_name)
            if policy_number:
                filename_parts.append(policy_number)
            filename_parts.append(timestamp)

            output_filename = '_'.join(filename_parts) + '.pdf'

            # Determine output directory
            if client_code:
                from pathlib import Path
                output_dir_path = DocumentService.build_client_directory_path(
                    client_customer_code=client_code,
                    client_name=client_name,
                    policy_number=policy_number
                )
                DocumentService.ensure_directory(output_dir_path)
                output_dir = str(output_dir_path)
            else:
                # No client: use generated_output_path setting
                template_folder = template_name_clean[:50] or f"template_{template.id}"
                try:
                    from app.utils.core.settings_service import SettingsService
                    output_base = SettingsService.get('documents.generated_output_path',
                                                      default='docs/templates')
                    from pathlib import Path as _PPath
                    _ob = _PPath(output_base)
                    if not _ob.is_absolute():
                        _project_root = _PPath(__file__).parent.parent.parent.parent
                        _ob = _project_root / _ob
                    output_dir = str(_ob / template_folder)
                except Exception:
                    from pathlib import Path as _PPath
                    _project_root = _PPath(__file__).parent.parent.parent.parent
                    output_dir = str(_project_root / 'docs' / 'templates' / template_folder)
                from pathlib import Path
                DocumentService.ensure_directory(Path(output_dir))

            name_without_ext = output_filename.rsplit('.', 1)[0]
            unique_suffix = str(uuid.uuid4())[:8]
            stored_filename = f"{name_without_ext}_{unique_suffix}.pdf"
            output_path = os.path.join(output_dir, stored_filename)
            if not Path(output_path).resolve().is_relative_to(Path(output_dir).resolve()):
                raise ValueError("Invalid generated document output path")

            if is_pdf_form:
                # ── PDF AcroForm path: fdfgen + pdftk flatten ───────────────────────
                # For PDF forms, context keys ARE the AcroForm field names.
                # The variable_name in each field_mapping IS the PDF field name.
                TemplateService.fill_pdf_form(template.template_path, context, output_path)
                DocumentService.set_file_permissions(Path(output_path))
                file_ext = 'pdf'
            else:
                # ── Word/Jinja2 path: docxtpl → LibreOffice PDF ────────────────────
                doc = DocxTemplate(template.template_path)
                if extra_context_builder:
                    context.update(extra_context_builder(doc))
                doc.render(
                    context,
                    jinja_env=TemplateService._sandboxed_jinja_env(),
                    autoescape=True,
                )

                temp_docx_path = output_path.replace('.pdf', '.docx')
                doc.save(temp_docx_path)
                DocumentService.set_file_permissions(Path(temp_docx_path))

                conversion_success = convert_docx_to_pdf(temp_docx_path, output_path)

                if conversion_success:
                    if os.path.exists(temp_docx_path):
                        with contextlib.suppress(OSError):
                            os.remove(temp_docx_path)
                    file_ext = 'pdf'
                else:
                    logger.warning("PDF conversion failed for template '%s'; falling back to .docx", template.name)
                    output_path = temp_docx_path
                    stored_filename = stored_filename.replace('.pdf', '.docx')
                    output_filename = output_filename.replace('.pdf', '.docx')
                    file_ext = 'docx'
                    DocumentService.set_file_permissions(Path(output_path))
            
            # Find document category based on template's category name
            # (case-insensitive — template.category is free-text and may not
            # match the DocumentCategory.name casing exactly)
            doc_category = None
            if template.category:
                doc_category = db.session.execute(
                    sa.select(DocumentCategory).where(
                        DocumentCategory.name.ilike(template.category),
                        DocumentCategory.is_active.is_(True),
                    )
                ).scalars().first()
            
            # Fallback to CERTIFICATE category or any client_document category
            if not doc_category:
                doc_category = db.session.execute(
                    sa.select(DocumentCategory).where(DocumentCategory.name == 'CERTIFICATE')
                ).scalars().first()
            if not doc_category:
                doc_category = db.session.execute(
                    sa.select(DocumentCategory).where(DocumentCategory.category_type == 'client_document')
                ).scalars().first()
            
            # Last resort: use first active category
            if not doc_category:
                doc_category = db.session.execute(
                    sa.select(DocumentCategory).where(DocumentCategory.is_active.is_(True))
                ).scalars().first()
            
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
                    'generation_timestamp': utc_now().isoformat(),
                    'output_format': file_ext
                })
            )
            
            db.session.add(document)
            db.session.flush()  # Get document.id
            
            # Create activity for document generation
            if client_code:  # Only create activity if there's a client
                from models import ClientActivity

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
                    created_by_user_id=generated_by_user_id,
                )
                db.session.add(activity)
            
            # Create generation log (success)
            # default=str covers rich-content values (e.g. docxtpl Subdoc from
            # extra_context_builder) that aren't natively JSON-serializable.
            generation_log = DocumentGenerationLog(
                template_id=template_id,
                document_id=document.id,
                client_customer_code=client_code,
                policy_id=policy_id,
                generated_by=generated_by,
                generated_at=utc_now(),
                field_values_snapshot=TemplateService.audit_snapshot(template, context, custom_values),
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
                generated_at=utc_now(),
                field_values_snapshot=None,
                success=False,
                error_message=str(e)
            )
            
            db.session.add(generation_log)
            db.session.commit()
            
            raise ValueError(f"Document generation failed: {str(e)}")
