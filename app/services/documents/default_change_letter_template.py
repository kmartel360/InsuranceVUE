"""
Default (system) Policy Change Letter template.

Auto-registered the first time a change letter is generated with no admin-
uploaded template configured for Template Purpose = 'policy_change_letter'.
An admin can override it at any time by uploading their own styled template
with the same Template Purpose — the newest active one always wins, since
lookups query `order_by(DocumentTemplate.id.desc()).first()`.
"""
import io
import logging
import os
import uuid
from pathlib import Path

log = logging.getLogger(__name__)

TEMPLATE_PURPOSE = "policy_change_letter"
DEFAULT_TEMPLATE_NAME = "Policy Change Letter (System Default)"


def ensure_default_policy_change_template():
    """Return the active DocumentTemplate for policy change letters, auto-creating
    a plain system default the first time none is configured."""
    import models

    existing = (
        models.DocumentTemplate.query
        .filter(
            models.DocumentTemplate.is_active == True,  # noqa: E712
            models.DocumentTemplate.template_purpose == TEMPLATE_PURPOSE,
        )
        .order_by(models.DocumentTemplate.id.desc())
        .first()
    )
    if existing:
        return existing

    return _create_default_template()


def _create_default_template():
    from app.extensions import db
    from app.utils.document_service import DocumentService
    from app.utils.documents.template_service import TemplateService
    import models

    # Name is unique — if an inactive/renamed leftover exists from a previous
    # run, just reuse it instead of failing on a duplicate-name constraint.
    reusable = models.DocumentTemplate.query.filter_by(name=DEFAULT_TEMPLATE_NAME).first()
    if reusable:
        reusable.is_active = True
        reusable.template_purpose = TEMPLATE_PURPOSE
        db.session.commit()
        return reusable

    category_folder = TemplateService._category_folder_name("Policy Change")
    storage_path = Path(TemplateService._get_storage_path()) / category_folder
    DocumentService.ensure_directory(storage_path)

    stored_filename = f"policy_change_letter_default_{uuid.uuid4().hex[:8]}.docx"
    file_path = os.path.join(str(storage_path), stored_filename)
    with open(file_path, "wb") as f:
        f.write(_build_default_docx_bytes())
    DocumentService.set_file_permissions(Path(file_path))

    variables = TemplateService.extract_variables(file_path)

    template = models.DocumentTemplate(
        name=DEFAULT_TEMPLATE_NAME,
        description="Plain system default used until a custom policy change "
                     "letter template is uploaded and activated.",
        category="Policy Change",
        template_filename=stored_filename,
        template_path=file_path,
        file_size=os.path.getsize(file_path),
        field_mappings={"database_fields": [], "custom_fields": [], "extracted_variables": variables},
        template_purpose=TEMPLATE_PURPOSE,
        is_active=True,
        requires_policy=True,
        template_type="docx",
        version=1,
    )
    db.session.add(template)
    db.session.commit()
    log.info("Auto-created default policy change letter template id=%s", template.id)
    return template


def _build_default_docx_bytes() -> bytes:
    """Plain, professional change-letter layout — no setup instructions, since
    this file is used directly for generation rather than downloaded for editing."""
    from docx import Document as DocxDoc
    from docx.shared import Pt, Inches, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    doc = DocxDoc()
    for section in doc.sections:
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        section.left_margin = Inches(1.15)
        section.right_margin = Inches(1.15)

    grey = RGBColor(0x99, 0x99, 0x99)
    dark = RGBColor(0x1A, 0x1A, 0x2E)
    blue = RGBColor(0x1F, 0x5E, 0xA8)

    def para(text="", bold=False, italic=False, size=11, color=None,
             space_before=0, space_after=6, align=None):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.space_after = Pt(space_after)
        if align:
            p.alignment = align
        if text:
            r = p.add_run(text)
            r.bold = bold
            r.italic = italic
            r.font.size = Pt(size)
            if color:
                r.font.color.rgb = color
        return p

    def divider_line():
        p = doc.add_paragraph("\u2500" * 80)
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        for r in p.runs:
            r.font.size = Pt(9)
            r.font.color.rgb = grey

    para("[ Brokerage letterhead ]", italic=True, size=10.5, color=grey,
         space_after=18, align=WD_ALIGN_PARAGRAPH.CENTER)
    para("{{date}}", size=10.5, space_after=14)

    tbl = doc.add_table(rows=6, cols=2)
    tbl.style = "Table Grid"
    rows_data = [
        ("TO", "{{to_insurer}}"),
        ("FROM", "{{from_broker}} \u2014 {{from_branch}}"),
        ("RE", "Policy Change Request"),
        ("Policy Number", "{{policy_number}}"),
        ("Named Insured", "{{named_insured}}"),
        ("Effective Date", "{{effective_date}}"),
    ]
    for i, (lbl, val) in enumerate(rows_data):
        lc, vc = tbl.rows[i].cells[0], tbl.rows[i].cells[1]
        lc.width = Inches(1.4)
        r = lc.paragraphs[0].add_run(lbl)
        r.bold = True
        r.font.size = Pt(10.5)
        vr = vc.paragraphs[0].add_run(val)
        vr.font.size = Pt(10.5)
        if lbl == "RE":
            vr.bold = True
            vr.font.color.rgb = dark

    para(space_after=10)
    para("Please process the following changes to the above noted policy:",
         size=10.5, space_after=10)
    divider_line()

    p = doc.add_paragraph("{{p changes_body }}")
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(6)
    for r in p.runs:
        r.font.size = Pt(10.5)
        r.font.color.rgb = blue

    p = doc.add_paragraph("Notes: {{notes}}")
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(20)
    for r in p.runs:
        r.font.size = Pt(10)

    para("Please confirm receipt and advise of any additional requirements. Thank you.",
         size=10.5, space_after=20)
    para("[ Signature block: name, title, brokerage, licence # ]",
         italic=True, size=10, color=grey, space_after=0)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
