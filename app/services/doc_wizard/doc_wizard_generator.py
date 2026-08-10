"""Self-contained doc wizard generator — no imports from other app services."""
import os
import re
import uuid
from datetime import datetime
from pathlib import Path


def extract_placeholders(docx_path: str) -> list[str]:
    """Return sorted list of {{key}} placeholder names found in a docx file."""
    try:
        from docxtpl import DocxTemplate
        doc = DocxTemplate(docx_path)
        return sorted(doc.get_undeclared_template_variables())
    except Exception:
        # Fallback: scan raw XML inside the zip
        import zipfile
        found: set[str] = set()
        with zipfile.ZipFile(docx_path, "r") as z:
            for entry in z.namelist():
                if entry.endswith(".xml"):
                    text = z.read(entry).decode("utf-8", errors="ignore")
                    found.update(re.findall(r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\}\}", text))
        return sorted(found)


def generate_document(template_path: str, form_data: dict, output_dir: str) -> str:
    """
    Copy template, fill all {{key}} placeholders from form_data, save to output_dir.
    Returns the absolute output file path.
    """
    from docx import Document

    replacements = _build_replacements(form_data)
    doc = Document(template_path)
    _replace_all(doc, replacements)

    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, f"generated_{uuid.uuid4().hex[:10]}.docx")
    doc.save(output_path)
    return output_path


# ─── Internal helpers ─────────────────────────────────────────────────────────

def _build_replacements(form_data: dict) -> dict[str, str]:
    replacements: dict[str, str] = {}
    for key, value in form_data.items():
        if value is None:
            value = ""
        replacements[f"{{{{{key}}}}}"] = str(value)
    now = datetime.now()
    replacements["{{current_date}}"] = now.strftime("%B %d, %Y")
    replacements["{{current_year}}"] = str(now.year)
    replacements["{{today}}"] = now.strftime("%Y-%m-%d")
    return replacements


def _replace_all(doc, replacements: dict[str, str]) -> None:
    for para in doc.paragraphs:
        _replace_paragraph(para, replacements)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for para in cell.paragraphs:
                    _replace_paragraph(para, replacements)
    for section in doc.sections:
        for part in (section.header, section.footer):
            for para in part.paragraphs:
                _replace_paragraph(para, replacements)
            for table in part.tables:
                for row in table.rows:
                    for cell in row.cells:
                        for para in cell.paragraphs:
                            _replace_paragraph(para, replacements)


def _replace_paragraph(paragraph, replacements: dict[str, str]) -> None:
    full = "".join(r.text for r in paragraph.runs)
    replaced = full
    for token, value in replacements.items():
        replaced = replaced.replace(token, value)
    if replaced != full:
        for i, run in enumerate(paragraph.runs):
            run.text = replaced if i == 0 else ""
