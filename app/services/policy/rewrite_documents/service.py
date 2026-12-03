"""Template management, one-off input validation and rendering for rewrite documents."""

import hashlib
import json
import logging
import re
import shutil
import tempfile
import unicodedata
import uuid
import zipfile
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from types import SimpleNamespace

import sqlalchemy as sa
from sqlalchemy.orm import joinedload
from docxtpl import DocxTemplate
from jinja2 import StrictUndefined
from jinja2.sandbox import SandboxedEnvironment
from pypdf import PdfReader
from pypdf.errors import PdfReadError

import models
from app.extensions import db
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.services.policy.rewrite_documents.context import (
    build_document_context,
    build_field_catalogue,
    coverage_form_version,
    document_adapter,
    validate_selection_type,
)
from app.services.policy.rewrite_documents.mapping import (
    mapping_paths,
    mapping_source,
    pdf_values,
    transform_value,
    validate_mapping_rule,
    value_key,
)
from app.utils.core.audit import create_audit_log, get_operator
from app.utils.core.settings_service import SettingsService, app_now
from app.utils.documents.document_service import DocumentService
from app.utils.documents.pdf_conversion import convert_docx_to_pdf
from app.utils.documents.pdf_forms import fill_pdf_form, inspect_pdf
from app.utils.uploads import secure_filename
from app.validation import DomainValidationError

logger = logging.getLogger(__name__)

_ENTITY_FIELDS = ("name", "address1", "address2", "city", "province", "postal_code")
_MAPPING_PATH = re.compile(r"[A-Za-z][A-Za-z0-9_]*(?:\[\d+\])?(?:\.[A-Za-z][A-Za-z0-9_]*(?:\[\d+\])?)*")
_CONTEXT_ROOTS = {
    "policy", "insureds", "addresses", "company", "line",
    "contract", "change", "cancellation", "input", "selected_vehicle", "selected_location",
}
_DOCX_EXTERNAL_RELS_RE = re.compile(rb'TargetMode\s*=\s*["\']External["\']', re.I)
_DOCX_DANGEROUS_FIELD_RE = re.compile(rb'\b(?:INCLUDETEXT|INCLUDEPICTURE|DDEAUTO|DDE)\b', re.I)
_MAX_DOCX_ZIP_ENTRIES = 2000
_MAX_PDF_TEMPLATE_PAGES = 200
_PDF_ACTIVE_CONTENT_KEYS = ("/JS", "/JavaScript", "/Launch", "/OpenAction")
# Keeps "<base>_<uuid12>.pdf" well inside the 255-character limit of the filename columns and filesystems.
_MAX_FILENAME_BASE = 120
_MAX_CATEGORY_FOLDER = 100
_NAME_ATTEMPTS = 5
# These namespaces exist only on the context of one kind of letter (see build_document_context),
# so a mapping into them could never resolve on any other purpose.
_LETTER_NAMESPACES = {
    "change": ("change_letter", "Change fields can only be mapped on change letter templates."),
    "cancellation": (
        "cancellation_letter", "Cancellation fields can only be mapped on cancellation letter templates.",
    ),
}


def _template_directory():
    root = Path(DocumentService.PROJECT_ROOT).resolve()
    configured = Path(SettingsService.get(
        "documents.template_storage_path", default="docs/document_templates",
    ))
    return (root / configured).resolve()


def _allowed_template_roots():
    root = Path(DocumentService.PROJECT_ROOT).resolve()
    return (
        _template_directory(),
        (root / "docs" / "document_templates").resolve(),
        (root / "instance" / "document_templates").resolve(),
    )


def _is_under_template_roots(path: Path) -> bool:
    return any(path.is_relative_to(allowed) for allowed in _allowed_template_roots())


def _template_path(template):
    root = Path(DocumentService.PROJECT_ROOT).resolve()
    raw = str(template.file_path or "").replace("\\", "/")
    path = (root / raw).resolve()
    if not _is_under_template_roots(path):
        raise PolicyRewriteQuoteError("The stored document template path is invalid.", 409)
    if path.is_file():
        return path

    # Seamless zero-downtime fallback while migrating from legacy
    # instance/document_templates(/policy_rewrite)/ -> docs/document_templates/
    legacy_prefixes = (
        "docs/document_templates/policy_rewrite/",
        "docs/document_templates/",
        "instance/document_templates/policy_rewrite/",
        "instance/document_templates/",
    )
    rel_tail = None
    for prefix in legacy_prefixes:
        if raw.startswith(prefix):
            rel_tail = raw[len(prefix):]
            break

    if rel_tail and ".." not in Path(rel_tail).parts:
        for candidate_prefix in (
            "docs/document_templates/",
            "instance/document_templates/policy_rewrite/",
            "docs/document_templates/policy_rewrite/",
            "instance/document_templates/",
        ):
            alt = (root / (candidate_prefix + rel_tail)).resolve()
            if _is_under_template_roots(alt) and alt.is_file():
                return alt
    return path


def _storage_reference(path):
    root = Path(DocumentService.PROJECT_ROOT).resolve()
    return str(path.relative_to(root) if path.is_relative_to(root) else path)


def _category_folder(category):
    """ASCII folder name for a document category; renaming the category later does not move files."""
    name = unicodedata.normalize("NFKD", category.name or "").encode("ascii", "ignore").decode("ascii")
    folder = re.sub(r"[^a-z0-9]+", "_", name.lower())[:_MAX_CATEGORY_FOLDER].strip("_")
    return folder or f"category_{category.id}"


def _reserve_template_path(category, original_filename):
    """Create an empty file named "<original name>_<8 hex>.<ext>" in the category's folder.

    The file is created exclusively and the name is checked against every stored template, so an
    upload never overwrites another file or reuses another template's name.
    """
    directory = _template_directory() / _category_folder(category)
    DocumentService.ensure_directory(directory)
    original = Path(original_filename)
    stem = original.stem[:_MAX_FILENAME_BASE].strip("._-") or "template"
    for _attempt in range(_NAME_ATTEMPTS):
        path = directory / f"{stem}_{uuid.uuid4().hex[:8]}{original.suffix.lower()}"
        if db.session.execute(
            sa.select(models.PolicyRewriteDocumentTemplate.id).where(
                models.PolicyRewriteDocumentTemplate.stored_filename == path.name
            )
        ).first() is not None:
            continue
        try:
            path.touch(exist_ok=False)
        except FileExistsError:
            continue
        return path
    raise RuntimeError("No unused file name could be reserved for the document template.")


def _discard_previous_file(path, template_id):
    # Files outside the managed template storage are never deleted.
    if not path.is_relative_to(_template_directory().resolve()):
        return
    try:
        path.unlink(missing_ok=True)
    except OSError:
        logger.warning("The previous file of rewrite document template %s could not be removed.", template_id)


def _serialize_template(template):
    return {
        "id": template.id,
        "name": template.name,
        "description": template.description,
        "purpose": template.purpose,
        "contract_type": template.contract_type,
        "selection_type": template.selection_type,
        "form_id": template.form_id,
        "form_version": template.form_version,
        "form_name": template.form_source.name if template.form_source else None,
        "line_of_business_id": template.line_of_business_id,
        "line_of_business_name": template.line_of_business.name if template.line_of_business else None,
        "document_category_id": template.document_category_id,
        "document_category_name": template.category.name if template.category else None,
        "original_filename": template.original_filename,
        "file_type": template.file_type,
        "field_mappings": template.field_mappings or {},
        "input_fields": template.input_fields or [],
        "blank_fields": template.blank_fields or [],
        "is_builtin": template.is_builtin,
        "replaces_template_id": template.replaces_template_id,
        "is_active": template.is_active,
        "uploaded_by": template.uploaded_by,
        "created_at": template.created_at.isoformat() if template.created_at else None,
        "updated_at": template.updated_at.isoformat() if template.updated_at else None,
    }


def _validate_template_scope(data, *, replacement=None):
    validate_selection_type(data.get("selection_type", "policy"), data.get("contract_type"))
    category = db.session.get(models.DocumentCategory, data["document_category_id"])
    if not category or not category.is_active or category.category_type != "client_document":
        raise PolicyRewriteQuoteError("Select an active client-document category.", 422)

    line_id = data.get("line_of_business_id")
    if line_id is not None and db.session.get(models.LineOfBusiness, line_id) is None:
        raise PolicyRewriteQuoteError("The selected line of business was not found.", 404)
    if data.get("contract_type"):
        document_adapter(db.session.get(models.LineOfBusiness, line_id) if line_id else None, data["contract_type"])
    form_id, form_version = data.get("form_id"), data.get("form_version")
    if data.get("contract_type") == "form":
        if form_id is None or form_version is None:
            raise PolicyRewriteQuoteError("Choose a specific builder form and published version.", 422)
        if coverage_form_version(form_id, form_version) is None:
            raise PolicyRewriteQuoteError("The published form version was not found.", 404)
    elif form_id is not None or form_version is not None:
        raise PolicyRewriteQuoteError("Only Forms templates can select a published form version.", 422)

    if replacement is not None:
        if not replacement.is_builtin:
            raise PolicyRewriteQuoteError("Only a built-in template can be replaced.", 422)
        if (
            data["purpose"] != replacement.purpose
            or data.get("contract_type") != replacement.contract_type
            or data.get("line_of_business_id") != replacement.line_of_business_id
            or form_id != replacement.form_id
            or form_version != replacement.form_version
            or data.get("selection_type", "policy") != replacement.selection_type
        ):
            raise PolicyRewriteQuoteError(
                "A branded replacement must keep the built-in template's purpose and line.",
                422,
            )


def _input_paths(definitions):
    """Context paths the declared one-off inputs expose; entity inputs expose their contact fields."""
    paths = set()
    for definition in definitions or []:
        key = definition["key"]
        if definition["type"] == "entity":
            paths.update(f"input.{key}.{field}" for field in (*_ENTITY_FIELDS, "city_province"))
        else:
            paths.add(f"input.{key}")
    return paths


def _validate_mappings(mappings, file_type, purpose, input_fields=None):
    """Check mappings are well formed; pass ``input_fields`` to also require declared inputs."""
    input_paths = None if input_fields is None else _input_paths(input_fields)
    for target, mapping in mappings.items():
        if not isinstance(mapping, (str, dict)) or isinstance(mapping, dict) and file_type != "pdf_form":
            raise PolicyRewriteQuoteError("Structured mapping rules are only supported for PDF templates.", 422)
        if isinstance(mapping, dict):
            try:
                validate_mapping_rule(mapping)
            except DomainValidationError as error:
                raise PolicyRewriteQuoteError(f"Invalid PDF mapping rule for {target}: {error.details}", 422) from error
        for path in mapping_paths(mapping):
            root = path.split(".", 1)[0].split("[", 1)[0]
            if not _MAPPING_PATH.fullmatch(path) or root not in _CONTEXT_ROOTS:
                raise PolicyRewriteQuoteError("Document mappings must use a supported context field path.", 422)
            letter = _LETTER_NAMESPACES.get(root)
            if letter is not None and purpose != letter[0]:
                raise PolicyRewriteQuoteError(letter[1], 422)
            if root == "input" and input_paths is not None and _normalize_indexed_path(path) not in input_paths:
                raise PolicyRewriteQuoteError("Document mappings can only use declared one-off input fields.", 422)
        if file_type == "docx" and (
            not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", target) or target in _CONTEXT_ROOTS
        ):
            raise PolicyRewriteQuoteError("Word mapping names must be identifiers outside the reserved context namespaces.", 422)


def _validate_mapping_sources(data, mappings, inputs):
    if not mappings:
        return
    catalogue = build_field_catalogue(**{
        key: data.get(key) for key in ("contract_type", "line_of_business_id", "form_id", "form_version")
    }, selection_type=data.get("selection_type", "policy"))
    allowed = {field["path"] for field in catalogue["fields"]} | _input_paths(inputs)
    if any(_normalize_indexed_path(path) not in allowed for mapping in mappings.values() for path in mapping_paths(mapping)):
        raise PolicyRewriteQuoteError("A field mapping is unavailable for the selected document source.", 422)
    types = {field["path"]: field["type"] for field in catalogue["fields"]}
    types.update({f"input.{field['key']}": "boolean" for field in inputs if field["type"] == "checkbox"})
    for target, mapping in mappings.items():
        if not isinstance(mapping, dict):
            continue
        if "when" in mapping:
            kind = types.get(_normalize_indexed_path(mapping["when"]))
            if kind == "array" or "when_value" not in mapping and kind != "boolean":
                raise PolicyRewriteQuoteError(f"PDF field {target}: choose a boolean condition or configure its required saved value.", 422)
        if ("contains" in mapping or mapping.get("format") == "join") and types.get(
            _normalize_indexed_path(mapping["source"]),
        ) != "array":
            raise PolicyRewriteQuoteError(f"PDF field {target}: membership/join rules require a list source.", 422)


def _validate_blank_fields(blank_fields, mappings, file_type, path):
    if not blank_fields:
        return
    if len(blank_fields) != len(set(blank_fields)) or set(blank_fields) & set(mappings):
        raise PolicyRewriteQuoteError("A document field must be mapped or left blank, not both.", 422)
    if file_type != "pdf_form":
        raise PolicyRewriteQuoteError("Only PDF fields can be explicitly left blank.", 422)
    if set(blank_fields) - set(pdf_field_metadata(path)):
        raise PolicyRewriteQuoteError("Blank fields reference fields that are not in the uploaded form.", 422)


def _validate_input_choices(path, mappings, inputs):
    choices = {f"input.{field['key']}": field["options"] for field in inputs if field["type"] == "choice"}
    if not choices:
        return
    metadata = pdf_field_metadata(path)
    for target, mapping in mappings.items():
        options = choices.get(mapping_source(mapping), [])
        for option in options:
            rule = mapping if isinstance(mapping, dict) else {}
            pdf_values({target: transform_value(option["value"], rule, target)}, metadata)


def _validate_file(file):
    if file is None or not file.filename:
        raise PolicyRewriteQuoteError("Choose a Word or fillable PDF template.", 400)
    filename = secure_filename(file.filename)
    extension = Path(filename).suffix.lower()
    if not filename or extension not in {".docx", ".pdf"}:
        raise PolicyRewriteQuoteError("Only .docx and .pdf templates are supported.", 422)

    file.stream.seek(0, 2)
    size = file.stream.tell()
    file.stream.seek(0)
    if size <= 0 or size > DocumentService._get_max_file_size():
        raise PolicyRewriteQuoteError("The template is empty or exceeds the configured upload size limit.", 413)

    header = file.stream.read(8)
    file.stream.seek(0)
    if extension == ".pdf":
        if not header.startswith(b"%PDF-"):
            raise PolicyRewriteQuoteError("The uploaded file is not a valid PDF.", 422)
        try:
            reader = PdfReader(file.stream)
            if len(reader.pages) > _MAX_PDF_TEMPLATE_PAGES:
                raise PolicyRewriteQuoteError(
                    f"PDF templates cannot exceed {_MAX_PDF_TEMPLATE_PAGES} pages.", 422,
                )
            root_obj = reader.trailer.get("/Root")
            if hasattr(root_obj, "get_object"):
                root_obj = root_obj.get_object()
            if isinstance(root_obj, dict):
                for key in _PDF_ACTIVE_CONTENT_KEYS:
                    if key in root_obj:
                        raise PolicyRewriteQuoteError(
                            "PDF templates containing JavaScript or active launch actions are not allowed.", 422,
                        )
                names = root_obj.get("/Names")
                if hasattr(names, "get_object"):
                    names = names.get_object()
                if isinstance(names, dict) and "/JavaScript" in names:
                    raise PolicyRewriteQuoteError(
                        "PDF templates containing JavaScript are not allowed.", 422,
                    )
        except PolicyRewriteQuoteError:
            raise
        except Exception as error:
            raise PolicyRewriteQuoteError("The uploaded file is not a valid PDF.", 422) from error
        finally:
            file.stream.seek(0)
    if extension == ".docx":
        if not header.startswith(b"PK"):
            raise PolicyRewriteQuoteError("The uploaded file is not a valid Word document.", 422)
        try:
            with zipfile.ZipFile(file.stream) as archive:
                infos = archive.infolist()
                if len(infos) > _MAX_DOCX_ZIP_ENTRIES:
                    raise PolicyRewriteQuoteError("The Word template contains too many archive entries.", 422)
                names = {item.filename for item in infos}
                if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                    raise PolicyRewriteQuoteError("The uploaded file is not a valid Word document.", 422)
                if sum(item.file_size for item in infos) > 50 * 1024 * 1024:
                    raise PolicyRewriteQuoteError("The expanded Word template exceeds 50 MB.", 413)
                for item in infos:
                    if item.filename.endswith(".rels"):
                        rels_bytes = archive.read(item.filename)
                        if _DOCX_EXTERNAL_RELS_RE.search(rels_bytes):
                            raise PolicyRewriteQuoteError(
                                "Word templates cannot contain external linked resources.", 422,
                            )
                    elif item.filename.startswith("word/") and item.filename.endswith(".xml"):
                        xml_bytes = archive.read(item.filename)
                        if _DOCX_DANGEROUS_FIELD_RE.search(xml_bytes):
                            raise PolicyRewriteQuoteError(
                                "Word templates cannot contain dynamic include or DDE fields.", 422,
                            )
        except zipfile.BadZipFile as error:
            raise PolicyRewriteQuoteError("The uploaded file is not a valid Word document.", 422) from error
        finally:
            file.stream.seek(0)
    return filename, extension[1:], size


def _validate_pdf_targets(file_path, mappings):
    metadata = pdf_field_metadata(file_path)
    available = list(metadata)
    if not available:
        raise PolicyRewriteQuoteError(
            "The PDF has no readable AcroForm fields. Upload a fillable PDF.",
            422,
        )
    unknown = sorted(set(mappings) - set(available))
    if unknown:
        raise PolicyRewriteQuoteError(
            "PDF field mappings reference fields that are not in the uploaded form.",
            422,
        )
    for target, mapping in mappings.items():
        field = metadata[target]
        if field["type"] == "Signature":
            raise PolicyRewriteQuoteError(f"PDF field {target} is a signature field, not a fillable text field.", 422)
        if isinstance(mapping, dict) and field["type"] in {"Button", "Choice"}:
            allowed_options = set(field["options"])
            if field["type"] == "Button":
                allowed_options.add("Off")
            if any(option not in allowed_options for option in mapping.get("option_map", {}).values()):
                raise PolicyRewriteQuoteError(f"PDF field {target}: an output option is not in the uploaded PDF.", 422)
    return available


def pdf_field_metadata(path):
    try:
        return inspect_pdf(path)
    except (PdfReadError, ValueError) as error:
        raise PolicyRewriteQuoteError(f"The PDF form could not be inspected: {error}", 422) from error


def template_fields(template):
    path = _template_path(template)
    if not path.is_file():
        raise PolicyRewriteQuoteError("The template file is missing.", 404)
    if template.file_type == "pdf_form":
        return _validate_pdf_targets(path, {})
    return sorted(DocxTemplate(str(path)).get_undeclared_template_variables(
        jinja_env=SandboxedEnvironment(undefined=StrictUndefined),
    ))


def create_template(data, file, uploaded_by):
    filename, file_type, size = _validate_file(file)
    replacement_id = data.get("replaces_template_id")
    replacement = db.session.get(models.PolicyRewriteDocumentTemplate, replacement_id) if replacement_id else None
    if replacement_id and replacement is None:
        raise PolicyRewriteQuoteError("The built-in template to replace was not found.", 404)
    _validate_template_scope(data, replacement=replacement)

    if replacement is not None and db.session.execute(
        sa.select(models.PolicyRewriteDocumentTemplate.id).where(
            models.PolicyRewriteDocumentTemplate.replaces_template_id == replacement.id,
            models.PolicyRewriteDocumentTemplate.is_active.is_(True),
        )
    ).scalar_one_or_none():
        raise PolicyRewriteQuoteError("An active branded replacement already exists.", 409)

    full_path = _reserve_template_path(
        db.session.get(models.DocumentCategory, data["document_category_id"]), filename,
    )
    try:
        file.save(str(full_path))
        DocumentService.set_file_permissions(full_path)
        if file_type == "pdf":
            file_type = "pdf_form"
            _validate_pdf_targets(full_path, data.get("field_mappings") or {})
        else:
            try:
                docx = DocxTemplate(str(full_path))
                docx.init_docx()
                docx.get_undeclared_template_variables(jinja_env=SandboxedEnvironment(undefined=StrictUndefined))
            except Exception as error:
                raise PolicyRewriteQuoteError("The uploaded Word template could not be opened.", 422) from error
        _validate_mappings(
            data.get("field_mappings") or {}, file_type, data["purpose"], data.get("input_fields") or [],
        )
        _validate_mapping_sources(data, data.get("field_mappings") or {}, data.get("input_fields") or [])
        _validate_blank_fields(data.get("blank_fields") or [], data.get("field_mappings") or {}, file_type, full_path)
        if file_type == "pdf_form":
            _validate_input_choices(full_path, data.get("field_mappings") or {}, data.get("input_fields") or [])

        template = models.PolicyRewriteDocumentTemplate(
            name=data["name"],
            description=data.get("description"),
            purpose=data["purpose"],
            contract_type=data.get("contract_type"),
            selection_type=data.get("selection_type", "policy"),
            form_id=data.get("form_id"),
            form_version=data.get("form_version"),
            line_of_business_id=data.get("line_of_business_id"),
            document_category_id=data["document_category_id"],
            original_filename=filename,
            stored_filename=full_path.name,
            file_path=_storage_reference(full_path),
            file_size=size,
            file_type=file_type,
            field_mappings=data.get("field_mappings") or {},
            input_fields=data.get("input_fields") or [],
            blank_fields=data.get("blank_fields") or [],
            replaces_template_id=replacement.id if replacement else None,
            uploaded_by=uploaded_by,
        )
        db.session.add(template)
        db.session.flush()
        create_audit_log(db, "create", "policy_rewrite_document_template", template.id)
        db.session.commit()
        return template
    except Exception:
        db.session.rollback()
        full_path.unlink(missing_ok=True)
        raise


def update_template(template, data):
    locked = db.session.execute(
        sa.select(models.PolicyRewriteDocumentTemplate)
        .where(models.PolicyRewriteDocumentTemplate.id == template.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if locked is None:
        raise PolicyRewriteQuoteError("Document template not found.", 404)
    template = locked

    merged = {
        "document_category_id": data.get("document_category_id", template.document_category_id),
        "purpose": data.get("purpose", template.purpose),
        "contract_type": data.get("contract_type", template.contract_type),
        "line_of_business_id": data.get("line_of_business_id", template.line_of_business_id),
        "form_id": data.get("form_id", template.form_id),
        "form_version": data.get("form_version", template.form_version),
        "selection_type": data.get("selection_type", template.selection_type),
    }
    if template.is_builtin and (
        merged["purpose"] != template.purpose
        or merged["contract_type"] != template.contract_type
        or merged["line_of_business_id"] != template.line_of_business_id
        or merged["form_id"] != template.form_id
        or merged["form_version"] != template.form_version
        or merged["selection_type"] != template.selection_type
    ):
        has_active_replacement = db.session.execute(
            sa.select(models.PolicyRewriteDocumentTemplate.id).where(
                models.PolicyRewriteDocumentTemplate.replaces_template_id == template.id,
                models.PolicyRewriteDocumentTemplate.is_active.is_(True),
            )
        ).first() is not None
        if has_active_replacement:
            raise PolicyRewriteQuoteError(
                "Deactivate the branded replacement before changing this built-in template's scope.", 409,
            )

    replacement = (
        db.session.get(models.PolicyRewriteDocumentTemplate, template.replaces_template_id)
        if template.replaces_template_id else None
    )
    _validate_template_scope(merged, replacement=replacement)
    # Declared inputs only matter when this update touches the mappings or the inputs themselves.
    inputs_changed = "field_mappings" in data or "input_fields" in data
    _validate_mappings(
        data.get("field_mappings", template.field_mappings) or {}, template.file_type, merged["purpose"],
        (data.get("input_fields", template.input_fields) or []) if inputs_changed else None,
    )
    if inputs_changed or any(key in data for key in ("contract_type", "line_of_business_id", "form_id", "form_version", "selection_type")):
        _validate_mapping_sources(
            merged, data.get("field_mappings", template.field_mappings) or {},
            data.get("input_fields", template.input_fields) or [],
        )
    if "field_mappings" in data and template.file_type == "pdf_form":
        _validate_pdf_targets(_template_path(template), data["field_mappings"])
    if "blank_fields" in data or "field_mappings" in data:
        _validate_blank_fields(
            data.get("blank_fields", template.blank_fields) or [],
            data.get("field_mappings", template.field_mappings) or {},
            template.file_type, _template_path(template),
        )
    if inputs_changed and template.file_type == "pdf_form":
        _validate_input_choices(
            _template_path(template), data.get("field_mappings", template.field_mappings) or {},
            data.get("input_fields", template.input_fields) or [],
        )

    # A new category moves the file into that category's folder. The file is copied so the stored
    # one stays valid until the change is committed; only then is the previous file removed.
    previous_path = moved_path = None
    if merged["document_category_id"] != template.document_category_id:
        previous_path = _template_path(template)
        if not previous_path.is_file():
            raise PolicyRewriteQuoteError("The template file is missing.", 404)
        moved_path = _reserve_template_path(
            db.session.get(models.DocumentCategory, merged["document_category_id"]), template.original_filename,
        )
    try:
        if moved_path is not None:
            shutil.copyfile(previous_path, moved_path)
            DocumentService.set_file_permissions(moved_path)
            template.stored_filename = moved_path.name
            template.file_path = _storage_reference(moved_path)
        for key, value in data.items():
            setattr(template, key, value)
        create_audit_log(db, "update", "policy_rewrite_document_template", template.id)
        db.session.commit()
    except Exception:
        db.session.rollback()
        if moved_path is not None:
            moved_path.unlink(missing_ok=True)
        raise
    if previous_path is not None:
        _discard_previous_file(previous_path, template.id)
    return template


def list_templates(*, purpose=None, contract_type=None, line_of_business_id=None,
                   form_id=None, form_version=None, active_only=True):
    if (form_id is None) != (form_version is None) or (
        form_id is not None and contract_type != "form"
    ):
        raise PolicyRewriteQuoteError("Form template filters require the Forms source and a form/version pair.", 422)
    stmt = sa.select(models.PolicyRewriteDocumentTemplate).options(
        joinedload(models.PolicyRewriteDocumentTemplate.form_source),
        joinedload(models.PolicyRewriteDocumentTemplate.line_of_business),
        joinedload(models.PolicyRewriteDocumentTemplate.category),
    )
    if active_only:
        stmt = stmt.where(models.PolicyRewriteDocumentTemplate.is_active.is_(True))
        # A built-in with an active branded replacement is generated from the replacement
        # (see effective_template), so offering both would list one document twice.
        replaced = sa.select(models.PolicyRewriteDocumentTemplate.replaces_template_id).where(
            models.PolicyRewriteDocumentTemplate.is_active.is_(True),
            models.PolicyRewriteDocumentTemplate.replaces_template_id.is_not(None),
        )
        stmt = stmt.where(models.PolicyRewriteDocumentTemplate.id.not_in(replaced))
    if purpose:
        stmt = stmt.where(models.PolicyRewriteDocumentTemplate.purpose == purpose)
    if contract_type:
        stmt = stmt.where(
            (models.PolicyRewriteDocumentTemplate.contract_type == contract_type)
            | models.PolicyRewriteDocumentTemplate.contract_type.is_(None)
        )
    if line_of_business_id:
        stmt = stmt.where(
            (models.PolicyRewriteDocumentTemplate.line_of_business_id == line_of_business_id)
            | (models.PolicyRewriteDocumentTemplate.line_of_business_id.is_(None))
        )
    if form_id is not None:
        stmt = stmt.where(
            models.PolicyRewriteDocumentTemplate.form_id.is_(None)
            | ((models.PolicyRewriteDocumentTemplate.form_id == form_id)
               & (models.PolicyRewriteDocumentTemplate.form_version == form_version))
        )
    elif contract_type == "form":
        stmt = stmt.where(models.PolicyRewriteDocumentTemplate.form_id.is_(None))
    return db.session.execute(
        stmt.order_by(
            models.PolicyRewriteDocumentTemplate.purpose,
            models.PolicyRewriteDocumentTemplate.name,
            models.PolicyRewriteDocumentTemplate.id,
        )
    ).scalars().all()


def effective_template(template_id):
    template = db.session.get(models.PolicyRewriteDocumentTemplate, template_id)
    if template is None or not template.is_active:
        raise PolicyRewriteQuoteError("The document template is not available.", 404)
    if template.is_builtin:
        replacement = db.session.execute(
            sa.select(models.PolicyRewriteDocumentTemplate).where(
                models.PolicyRewriteDocumentTemplate.replaces_template_id == template.id,
                models.PolicyRewriteDocumentTemplate.is_active.is_(True),
            )
        ).scalar_one_or_none()
        if replacement is not None:
            return replacement
    return template


def _parse_transient_number(value, definition):
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal, str)) or len(str(value)) > 100:
        raise ValueError("Must be a finite number of at most 24 digits.")
    try:
        number = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("Must be a finite number of at most 24 digits.") from exc
    if not number.is_finite() or len(number.as_tuple().digits) > 24 or abs(number.adjusted()) > 24:
        raise ValueError("Must be a finite number of at most 24 digits.")
    min_val = definition.get("min")
    max_val = definition.get("max")
    if min_val is not None and number < Decimal(str(min_val)):
        raise ValueError("Below minimum.")
    if max_val is not None and number > Decimal(str(max_val)):
        raise ValueError("Above maximum.")
    if definition.get("integer") and number != int(number):
        raise ValueError("Must be a whole number.")
    return number


def _validate_inputs(template, raw_inputs):
    definitions = template.input_fields or []
    if not isinstance(raw_inputs, dict):
        raise PolicyRewriteQuoteError("Document inputs must be an object.", 422)

    allowed_keys = {definition["key"] for definition in definitions}
    invalid_keys = [key for key in raw_inputs if key not in allowed_keys]
    values = {}

    for definition in definitions:
        key = definition["key"]
        kind = definition["type"]
        if kind not in {"text", "date", "number", "choice", "checkbox"} and not (
            kind == "entity" and definition.get("entity_type") == "additional_interest"
        ):
            raise PolicyRewriteQuoteError("The document template contains an unsupported input field.", 409)

        required = definition.get("required", False)
        if key not in raw_inputs:
            if required:
                invalid_keys.append(key)
            else:
                values[key] = None
            continue

        raw_val = raw_inputs[key]
        if raw_val is None:
            if required:
                invalid_keys.append(key)
            else:
                values[key] = None
            continue

        try:
            if kind == "text":
                if not isinstance(raw_val, str) or len(raw_val) > 4000:
                    raise ValueError("Invalid text.")
                if required and not raw_val.strip():
                    raise ValueError("Must not be blank.")
                values[key] = raw_val
            elif kind == "date":
                if not isinstance(raw_val, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw_val):
                    raise ValueError("Invalid date.")
                values[key] = date.fromisoformat(raw_val)
            elif kind == "number":
                values[key] = _parse_transient_number(raw_val, definition)
            elif kind == "choice":
                allowed_options = {option["value"] for option in definition["options"]}
                if not isinstance(raw_val, str) or raw_val not in allowed_options:
                    raise ValueError("Invalid choice.")
                values[key] = raw_val
            elif kind == "checkbox":
                if type(raw_val) is not bool:
                    raise ValueError("Must be true or false.")
                values[key] = raw_val
            else:
                if isinstance(raw_val, bool) or not isinstance(raw_val, int) or raw_val < 1:
                    raise ValueError("Invalid entity ID.")
                values[key] = raw_val
        except ValueError:
            invalid_keys.append(key)

    if invalid_keys:
        # Never include invalid values or renderer exceptions in a response or log.
        labels = {definition["key"]: definition["label"] for definition in definitions}
        names = ", ".join(labels.get(key, "Unrecognized input") for key in invalid_keys)
        raise PolicyRewriteQuoteError(f"Invalid or missing document inputs: {names}.", 422)

    for definition in definitions:
        key = definition["key"]
        value = values[key]
        if definition["type"] == "date" and value is not None:
            values[key] = value.isoformat()
        if definition["type"] == "entity":
            entity = db.session.get(models.AdditionalInterest, value) if value is not None else None
            if value is not None and entity is None:
                raise PolicyRewriteQuoteError(f"The selected contact for {definition['label']} was not found.", 422)
            values[key] = {
                field: getattr(entity, field) if entity is not None else None
                for field in _ENTITY_FIELDS
            }
            values[key]["city_province"] = ", ".join(
                part.strip() for part in (values[key]["city"], values[key]["province"])
                if part and part.strip()
            ) or None
    return values


def _valid_paths(context, template):
    return {field["path"] for field in context["fields"]} | _input_paths(template.input_fields)


def _normalize_indexed_path(path):
    return re.sub(r"\[\d+\]", "[]", path)


def _resolve_path(data, path, *, blank_if_missing=False):
    if not _MAPPING_PATH.fullmatch(path):
        raise PolicyRewriteQuoteError("The template has an invalid field path.", 409)
    current = data
    for part in re.findall(r"[^.\[\]]+|\[\d+\]", path):
        if part.startswith("["):
            index = int(part[1:-1])
            if isinstance(current, list) and index >= len(current) and blank_if_missing:
                return None
            if current is None and blank_if_missing:
                return None
            if not isinstance(current, list) or index >= len(current):
                raise PolicyRewriteQuoteError("A document mapping references a missing list item.", 422)
            current = current[index]
        else:
            if (current is None or (isinstance(current, dict) and part not in current)) and blank_if_missing:
                return None
            if not isinstance(current, dict) or part not in current:
                raise PolicyRewriteQuoteError("A document mapping references an unavailable field.", 422)
            current = current[part]
    return current


def _pdf_context(template, context):
    mappings = template.field_mappings or {}
    valid_paths = _valid_paths(context, template)
    result = {target: None for target in getattr(template, "blank_fields", []) or []}
    for target, mapping in mappings.items():
        path = mapping_source(mapping)
        if any(_normalize_indexed_path(part) not in valid_paths for part in mapping_paths(mapping)):
            raise PolicyRewriteQuoteError("The template has an invalid field mapping.", 409)
        rule = mapping if isinstance(mapping, dict) else {}
        if "when" in rule:
            condition = _resolve_path(context["data"], rule["when"], blank_if_missing=rule.get("blank_if_missing", False))
            if "when_value" in rule:
                if isinstance(condition, (list, dict)):
                    raise PolicyRewriteQuoteError(f"PDF field {target}: a condition must use an individual saved value.", 422)
                enabled = condition is not None and value_key(condition) == rule["when_value"]
            else:
                if condition is not None and not isinstance(condition, bool):
                    raise PolicyRewriteQuoteError(f"PDF field {target}: the display condition must be a boolean field.", 422)
                enabled = condition is True
            if not enabled:
                result[target] = None
                continue
        value = _resolve_path(context["data"], path, blank_if_missing=rule.get("blank_if_missing", False))
        result[target] = transform_value(value, rule, target)
        if isinstance(result[target], dict) or (
            isinstance(result[target], list) and template.file_type != "pdf_form"
        ):
            raise PolicyRewriteQuoteError("PDF fields must map to individual values, not lists or objects.", 422)
    return result


def _word_environment():
    # Snapshots and optional inputs use None for "not provided"; Word output must be blank, not the text "None".
    return SandboxedEnvironment(
        undefined=StrictUndefined,
        finalize=lambda value: "" if value is None else value,
    )


def _render_pdf(template, context, output_path, *, timeout: int | None = None):
    if template.file_type == "pdf_form":
        if not template.field_mappings:
            raise PolicyRewriteQuoteError("Map at least one PDF field before generating this document.", 422)
        metadata = pdf_field_metadata(_template_path(template))
        _validate_pdf_targets(_template_path(template), template.field_mappings)
        values = pdf_values(_pdf_context(template, context), metadata)
        fill_pdf_form(str(_template_path(template)), values, str(output_path))
        if not output_path.is_file():
            raise RuntimeError("The PDF form renderer did not produce an output file.")
        return

    source_path = output_path.with_suffix(".source.docx")
    try:
        docx = DocxTemplate(str(_template_path(template)))
        data = dict(context["data"])
        data.update(_pdf_context(template, context))
        docx.render(
            data,
            jinja_env=_word_environment(),
            autoescape=True,
        )
        docx.save(str(source_path))
        converted = (
            convert_docx_to_pdf(source_path, output_path, timeout=timeout)
            if timeout is not None
            else convert_docx_to_pdf(source_path, output_path)
        )
        if not converted or not output_path.is_file():
            raise RuntimeError("The Word template could not be rendered to PDF.")
    finally:
        source_path.unlink(missing_ok=True)


def _document_category(template):
    category = db.session.get(models.DocumentCategory, template.document_category_id)
    if category is None or not category.is_active or category.category_type != "client_document":
        raise PolicyRewriteQuoteError("The template's document category is not available.", 409)
    return category


def _check_template_for_policy(template, context, quote, *, cancellation, allow_quote_preview=False):
    if template.line_of_business_id not in (None, quote.line_of_business_id):
        raise PolicyRewriteQuoteError("This template is not available for the policy's line of business.", 422)
    if template.contract_type not in (None, context["contract_type"]):
        raise PolicyRewriteQuoteError("This template is not available for the policy's contract type.", 422)
    if template.contract_type == "form" and (
        template.form_id != context["form_id"] or template.form_version != context["form_version"]
    ):
        raise PolicyRewriteQuoteError("This template requires a different published form version.", 422)
    if context["revision_type"] == "quote":
        roots = {path.split(".", 1)[0] for mapping in (template.field_mappings or {}).values() for path in mapping_paths(mapping)}
        if template.file_type == "docx":
            roots.update(template_fields(template))
        missing = roots.intersection({"change", "cancellation"}) - context["data"].keys()
        if missing:
            raise PolicyRewriteQuoteError(
                "This template uses event fields. Select the corresponding saved change or cancellation source.", 422,
            )
        return
    if template.purpose == "cancellation_letter" and not cancellation:
        raise PolicyRewriteQuoteError("A cancellation letter requires a cancellation snapshot.", 422)
    if cancellation and template.purpose != "cancellation_letter":
        raise PolicyRewriteQuoteError("Only cancellation letters can use a cancellation snapshot.", 422)
    if template.purpose == "change_letter" and context["revision_type"] != "change_issue":
        raise PolicyRewriteQuoteError("A change letter requires an issued policy-change revision.", 422)


class DocumentRowOverflow(PolicyRewriteQuoteError):
    def __init__(self, rows, token):
        super().__init__("The PDF has fewer repeating-row slots than the saved application. Confirm before continuing.", 409)
        self.details = {"rows": rows, "confirmation_token": token}


def check_row_overflow(template, context, quote, confirmation, selection_key=None):
    capacities = {}
    for mapping in (template.field_mappings or {}).values():
        path = mapping_source(mapping)
        for match in re.finditer(r"\[(\d+)\]", path):
            prefix = path[:match.start()]
            capacities[prefix] = max(capacities.get(prefix, 0), int(match[1]) + 1)
    rows = []
    for path, capacity in sorted(capacities.items()):
        items = _resolve_path(context["data"], path, blank_if_missing=True)
        if isinstance(items, list) and len(items) > capacity:
            rows.append({"source": path, "saved_rows": len(items), "pdf_slots": capacity})
    if not rows:
        return
    token = hashlib.sha256(json.dumps({
        "template_id": template.id, "mappings": template.field_mappings, "rows": rows,
        "quote_id": quote.id, "quote_version": quote.version,
        "revision_id": context["revision_id"], "cancellation_id": context["cancellation_id"],
        "selection_key": selection_key,
    }, sort_keys=True).encode()).hexdigest()
    if confirmation != token:
        raise DocumentRowOverflow(rows, token)


def generate_document(quote, template_id, *, revision=None, cancellation=None, inputs=None, automatic=False,
                      saved_quote=False, selection_key=None, overflow_confirmation=None,
                      render_timeout: int = 60):
    if cancellation is not None and cancellation.restored_at is not None:
        raise PolicyRewriteQuoteError(
            "This cancellation has been reversed, so a cancellation letter can no longer be generated.", 409,
        )
    template = effective_template(template_id)
    _validate_mappings(template.field_mappings or {}, template.file_type, template.purpose)
    context = build_document_context(
        quote, revision, cancellation=cancellation, saved_quote=saved_quote,
        selection_type=template.selection_type, selection_key=selection_key,
    )
    _check_template_for_policy(template, context, quote, cancellation=cancellation is not None)
    runtime_inputs = _validate_inputs(template, {} if inputs is None else inputs)
    context["data"]["input"] = runtime_inputs
    valid_paths = _valid_paths(context, template)
    if template.file_type == "pdf_form":
        for mapping in (template.field_mappings or {}).values():
            if any(_normalize_indexed_path(path) not in valid_paths for path in mapping_paths(mapping)):
                raise PolicyRewriteQuoteError("The template has an invalid field mapping.", 409)
        check_row_overflow(template, context, quote, overflow_confirmation, selection_key)

    def _render_output(output_path):
        if render_timeout is not None:
            try:
                return _render_pdf(template, context, output_path, timeout=render_timeout)
            except TypeError as exc:
                if "timeout" not in str(exc):
                    raise
        return _render_pdf(template, context, output_path)

    return store_document(
        quote, context, name=template.name, category=_document_category(template),
        template_id=template.id,
        render=_render_output,
        audit_changes={
            **({"selection_type": template.selection_type, "selection_key": selection_key}
               if selection_key is not None else {}),
            "contact_ids": {
                field["key"]: inputs[field["key"]]
                for field in template.input_fields or []
                if field["type"] == "entity" and inputs and inputs.get(field["key"]) is not None
            },
            **({"automatic": True} if automatic else {}),
            **({"row_overflow_confirmed": True} if overflow_confirmation is not None else {}),
        },
    )


def store_document(
    quote,
    context,
    *,
    name,
    category,
    render,
    template_id=None,
    audit_changes=None,
    commit: bool = True,
):
    """Persist one rewrite PDF and its source audit, removing the file on failure."""
    account = db.session.get(models.Account, quote.client_customer_code)
    if account is None:
        raise PolicyRewriteQuoteError("The policy account was not found.", 404)
    policy_number = context["data"]["policy"].get("policy_number") or f"rewrite-{quote.id}"
    directory = DocumentService.build_client_directory_path(
        client_customer_code=quote.client_customer_code,
        client_name=account.name or quote.client_customer_code,
        policy_number=context["data"]["policy"].get("policy_number"),
        quote_id=quote.id,
    )
    DocumentService.ensure_directory(directory)
    base_name = (
        secure_filename(f"{name}_{policy_number}")[:_MAX_FILENAME_BASE].strip("._-")
        or f"rewrite-{quote.id}"
    )
    stored_filename = f"{base_name}_{uuid.uuid4().hex[:12]}.pdf"
    output_path = directory / stored_filename
    try:
        render(output_path)
        DocumentService.set_file_permissions(output_path)
        document = models.Document(
            client_customer_code=quote.client_customer_code,
            policy_rewrite_quote_id=quote.id,
            policy_rewrite_revision_id=context["revision_id"],
            policy_rewrite_cancellation_id=context["cancellation_id"],
            policy_rewrite_document_template_id=template_id,
            document_category_id=category.id,
            document_type="client",
            filename=stored_filename,
            stored_filename=stored_filename,
            file_path=DocumentService.to_stored_path(output_path),
            file_size=output_path.stat().st_size,
            mime_type="application/pdf",
            uploaded_by=get_operator(),
            uploaded_at=app_now().date(),
        )
        db.session.add(document)
        db.session.flush()
        create_audit_log(
            db,
            operation="create",
            entity_type="policy_rewrite_document",
            entity_id=document.id,
            changes={
                "quote_id": quote.id,
                "revision_id": context["revision_id"],
                "cancellation_id": context["cancellation_id"],
                "template_id": template_id,
                **({"saved_quote": True, "quote_version": quote.version}
                   if context["revision_type"] == "quote" else {}),
                **(audit_changes or {}),
            },
        )
        if commit:
            db.session.commit()
        return document
    except Exception:
        if commit:
            db.session.rollback()
        output_path.unlink(missing_ok=True)
        raise


def list_generated_documents(quote):
    return db.session.execute(
        sa.select(models.Document)
        .options(joinedload(models.Document.category))
        .where(
            models.Document.document_type == "client",
            models.Document.policy_rewrite_quote_id == quote.id,
        )
        .order_by(models.Document.uploaded_at.desc(), models.Document.id.desc())
    ).scalars().all()


def list_test_sources(
    template,
    *,
    user,
    q=None,
    contract_type=None,
    line_of_business_id=None,
    form_id=None,
    form_version=None,
    use_draft_scope=False,
    limit=25,
):
    """Return recent saved quotes/policies compatible with a template for read-only test previews."""
    from app.services.auth.rbac import account_in_scope, apply_account_visibility
    from app.services.policy import rewrite_lines

    target_contract_type = contract_type if use_draft_scope else template.contract_type
    target_line_id = line_of_business_id if use_draft_scope else template.line_of_business_id
    target_form_id = form_id if use_draft_scope else template.form_id
    target_form_version = form_version if use_draft_scope else template.form_version

    stmt = (
        sa.select(models.PolicyRewriteQuote, models.Account, models.LineOfBusiness)
        .join(
            models.Account,
            models.Account.customer_code == models.PolicyRewriteQuote.client_customer_code,
        )
        .join(
            models.LineOfBusiness,
            models.LineOfBusiness.id == models.PolicyRewriteQuote.line_of_business_id,
        )
        .where(
            models.PolicyRewriteQuote.status != "withdrawn",
            models.PolicyRewriteQuote.is_historical_stub.is_(False),
        )
        .order_by(models.PolicyRewriteQuote.updated_at.desc(), models.PolicyRewriteQuote.id.desc())
    )
    stmt = apply_account_visibility(stmt, user)
    if target_line_id is not None:
        stmt = stmt.where(models.PolicyRewriteQuote.line_of_business_id == target_line_id)
    if q and q.strip():
        escaped = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        stmt = stmt.where(
            sa.or_(
                models.Account.name.ilike(pattern, escape="\\"),
                models.Account.customer_code.ilike(pattern, escape="\\"),
                models.PolicyRewriteQuote.policy_number.ilike(pattern, escape="\\"),
                models.LineOfBusiness.name.ilike(pattern, escape="\\"),
            )
        )

    candidates = db.session.execute(stmt.limit(max(limit * 6, 120))).all()
    matched = []
    for quote, account, line in candidates:
        if not account_in_scope(user, account):
            continue
        contract = quote.contract_data if isinstance(quote.contract_data, dict) else {}
        try:
            adapter = rewrite_lines.adapter_for(line, require_active=False, contract=contract)
        except Exception:
            continue
        if target_contract_type is not None and adapter.key != target_contract_type:
            continue
        if target_contract_type == "form" and (
            contract.get("form_id") != target_form_id
            or contract.get("form_version") != target_form_version
        ):
            continue
        matched.append((quote, account, line, adapter.key))
        if len(matched) >= limit:
            break

    if not matched:
        return []

    quote_ids = [quote.id for quote, _account, _line, _ct in matched]
    latest_changes = {}
    for rev_quote_id, rev_id in db.session.execute(
        sa.select(
            models.PolicyRewriteRevision.quote_id,
            sa.func.max(models.PolicyRewriteRevision.id),
        )
        .where(
            models.PolicyRewriteRevision.quote_id.in_(quote_ids),
            models.PolicyRewriteRevision.revision_type == "change_issue",
        )
        .group_by(models.PolicyRewriteRevision.quote_id)
    ).all():
        latest_changes[rev_quote_id] = rev_id

    active_cancellations = {}
    for cancel_quote_id, cancel_id in db.session.execute(
        sa.select(
            models.PolicyRewriteCancellation.quote_id,
            models.PolicyRewriteCancellation.id,
        ).where(
            models.PolicyRewriteCancellation.quote_id.in_(quote_ids),
            models.PolicyRewriteCancellation.restored_at.is_(None),
        )
    ).all():
        active_cancellations[cancel_quote_id] = cancel_id

    return [
        {
            "quote_id": quote.id,
            "customer_code": quote.client_customer_code,
            "account_name": account.name or quote.client_customer_code,
            "policy_number": quote.policy_number,
            "status": quote.status,
            "line_of_business_name": line.name,
            "contract_type": resolved_contract_type,
            "start_date": quote.start_date.isoformat(),
            "expiry_date": quote.expiry_date.isoformat(),
            "latest_change_revision_id": latest_changes.get(quote.id),
            "active_cancellation_id": active_cancellations.get(quote.id),
        }
        for quote, account, line, resolved_contract_type in matched
    ]


def render_test_preview(
    template,
    quote,
    *,
    revision=None,
    cancellation=None,
    saved_quote=True,
    inputs=None,
    selection_key=None,
    draft_overrides=None,
):
    """Render a read-only test PDF in a temporary directory without saving documents or audit rows."""
    if cancellation is not None and cancellation.restored_at is not None:
        raise PolicyRewriteQuoteError(
            "This cancellation has been reversed, so a cancellation letter cannot be previewed from it.",
            409,
        )

    overrides = draft_overrides or {}
    preview_template = SimpleNamespace(
        id=template.id,
        name=template.name,
        file_type=template.file_type,
        file_path=template.file_path,
        purpose=overrides.get("purpose", template.purpose),
        selection_type=overrides.get("selection_type", template.selection_type),
        contract_type=overrides.get("contract_type", template.contract_type),
        line_of_business_id=overrides.get("line_of_business_id", template.line_of_business_id),
        form_id=overrides.get("form_id", template.form_id),
        form_version=overrides.get("form_version", template.form_version),
        field_mappings=overrides.get("field_mappings", template.field_mappings or {}),
        input_fields=overrides.get("input_fields", template.input_fields or []),
        blank_fields=overrides.get("blank_fields", template.blank_fields or []),
    )

    path = _template_path(preview_template)
    if not path.is_file():
        raise PolicyRewriteQuoteError("The template file is missing.", 404)

    _validate_mappings(
        preview_template.field_mappings,
        preview_template.file_type,
        preview_template.purpose,
        preview_template.input_fields,
    )
    _validate_mapping_sources(
        {
            "contract_type": preview_template.contract_type,
            "line_of_business_id": preview_template.line_of_business_id,
            "form_id": preview_template.form_id,
            "form_version": preview_template.form_version,
            "selection_type": preview_template.selection_type,
        },
        preview_template.field_mappings,
        preview_template.input_fields,
    )
    _validate_blank_fields(
        preview_template.blank_fields,
        preview_template.field_mappings,
        preview_template.file_type,
        path,
    )
    if preview_template.file_type == "pdf_form":
        _validate_pdf_targets(path, preview_template.field_mappings)
        _validate_input_choices(path, preview_template.field_mappings, preview_template.input_fields)

    context = build_document_context(
        quote,
        revision,
        cancellation=cancellation,
        saved_quote=saved_quote,
        selection_type=preview_template.selection_type,
        selection_key=selection_key,
    )
    _check_template_for_policy(
        preview_template,
        context,
        quote,
        cancellation=cancellation is not None,
        allow_quote_preview=True,
    )
    runtime_inputs = _validate_inputs(preview_template, {} if inputs is None else inputs)
    context["data"]["input"] = runtime_inputs
    valid_paths = _valid_paths(context, preview_template)
    if preview_template.file_type == "pdf_form":
        for mapping in preview_template.field_mappings.values():
            if any(_normalize_indexed_path(part) not in valid_paths for part in mapping_paths(mapping)):
                raise PolicyRewriteQuoteError("The template has an invalid field mapping.", 409)

    policy_number = context["data"]["policy"].get("policy_number") or f"quote-{quote.id}"
    base_name = (
        secure_filename(f"TEST_{preview_template.name}_{policy_number}")[:_MAX_FILENAME_BASE].strip("._-")
        or f"test-preview-{template.id}"
    )
    filename = f"{base_name}.pdf"

    with tempfile.TemporaryDirectory(prefix="rewrite_doc_preview_") as temp_dir:
        output_path = Path(temp_dir) / "preview.pdf"
        _render_pdf(preview_template, context, output_path)
        return output_path.read_bytes(), filename
