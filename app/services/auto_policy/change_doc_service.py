"""
AutoChangeDocumentService — generates a formatted policy change request letter.

Two paths:
  1. Template-based (preferred): opens the brokerage's uploaded DocumentTemplate
     (category='Auto Policy Change'), fills {{scalar}} placeholders, injects
     the dynamic changes content at the {{changes_body}} marker via XML insertion.
  2. Programmatic fallback: builds the letter entirely from code if no template
     is registered.

In both cases the PDF is saved as a Document record linked to AutoChangeLog.
"""
import copy
import json
import logging
import os
import subprocess
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable

log = logging.getLogger(__name__)

BASE_DIR = Path(__file__).parent.parent.parent.parent  # project root

COVERAGE_LABELS = {
    "tpl":                   "Third Party Liability",
    "accident_benefits":     "Accident Benefits",
    "dcpd":                  "Direct Compensation \u2013 Property Damage",
    "uninsured":             "Uninsured Automobile",
    "collision":             "Collision",
    "comprehensive":         "Comprehensive",
    "all_perils":            "All Perils",
    "specified_perils":      "Specified Perils",
    "loss_of_use":           "Loss of Use (OPCF 20)",
    "opcf27":                "OPCF 27 \u2013 Non-Owned Auto Liability",
    "opcf_44":               "OPCF 44 \u2013 Family Protection",
    "opcf_5a":               "OPCF 5A \u2013 Permission to Rent or Lease",
    "opcf_43":               "OPCF 43 \u2013 Waiver of Depreciation",
    "opcf_28a":              "OPCF 28A \u2013 Excluded Driver",
    "conviction_protection": "Conviction Protection",
    "accident_forgiveness":  "Accident Forgiveness",
}

TEMPLATE_CATEGORY = "Auto Policy Change"
CHANGES_BODY_MARKER = "{{changes_body}}"
POLICY_CHANGE_CATEGORY_ID = 18  # document_category id 18 = "POLICY CHANGE"


class AutoChangeDocumentService:

    # ── Public entry point ────────────────────────────────────────────────────

    @staticmethod
    def generate(change_log_id: int) -> None:
        from app.extensions import db
        import models

        log_record = models.AutoChangeLog.query.get(change_log_id)
        if not log_record:
            log.error("AutoChangeLog id=%s not found", change_log_id)
            return

        policy = models.AutoPolicy.query.get(log_record.auto_policy_id)
        if not policy:
            log.error("AutoPolicy id=%s not found for change log %s",
                      log_record.auto_policy_id, change_log_id)
            return

        output_dir = AutoChangeDocumentService._ensure_output_dir()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_num = policy.policy_number.replace("/", "-").replace(" ", "_")
        base_name = f"AutoChange_{safe_num}_{timestamp}_{uuid.uuid4().hex[:8]}"

        template_rec = AutoChangeDocumentService._find_template()
        if template_rec and os.path.exists(template_rec.template_path):
            docx = AutoChangeDocumentService._build_letter_from_template(
                log_record, policy, template_rec.template_path
            )
        else:
            if template_rec:
                log.warning(
                    "DocumentTemplate id=%s file not found at %s \u2014 using programmatic fallback",
                    template_rec.id, template_rec.template_path,
                )
            docx = AutoChangeDocumentService._build_letter_programmatic(log_record, policy)

        tmp_docx = output_dir / f"{base_name}.docx"
        docx.save(str(tmp_docx))

        try:
            pdf_path = AutoChangeDocumentService._to_pdf(str(tmp_docx), str(output_dir))
        finally:
            try:
                tmp_docx.unlink()
            except OSError:
                pass

        final_pdf = output_dir / f"{base_name}.pdf"
        if str(pdf_path) != str(final_pdf):
            os.replace(pdf_path, str(final_pdf))

        relative_path = final_pdf.relative_to(BASE_DIR)
        file_size = os.path.getsize(str(final_pdf))

        doc_record = models.Document(
            document_type="client",
            client_customer_code=policy.client_customer_code or None,
            policy_id=None,
            document_category_id=POLICY_CHANGE_CATEGORY_ID,
            filename=final_pdf.name,
            stored_filename=final_pdf.name,
            file_path=str(relative_path),
            file_size=file_size,
            mime_type="application/pdf",
            uploaded_by=log_record.requested_by or "System",
            uploaded_at=date.today(),
            notes=f"Auto policy change letter \u2014 {policy.policy_number}",
            metadata_json=json.dumps({"auto_change_log_id": change_log_id}),
        )
        db.session.add(doc_record)
        db.session.flush()

        log_record.change_document_id = doc_record.id
        db.session.commit()
        log.info("Change letter generated for AutoChangeLog id=%s \u2192 Document id=%s",
                 change_log_id, doc_record.id)

    # ── Template path ─────────────────────────────────────────────────────────

    @staticmethod
    def _find_template():
        """Return first active DocumentTemplate in the Auto Policy Change category."""
        try:
            import models
            return (
                models.DocumentTemplate.query
                .filter_by(category=TEMPLATE_CATEGORY, is_active=True)
                .first()
            )
        except Exception:
            return None

    @staticmethod
    def _build_letter_from_template(log_record: Any, policy: Any, template_path: str):
        from docx import Document as DocxDoc

        context = {
            "date":           datetime.now().strftime("%B %d, %Y"),
            "to_insurer":     policy.insurer_name or "",
            "from_broker":    policy.broker_name or "",
            "from_branch":    policy.broker_branch or "",
            "policy_number":  policy.policy_number,
            "named_insured":  policy.insured_name,
            "effective_date": str(log_record.effective_date),
            "notes":          log_record.notes or "",
        }

        doc = DocxDoc(template_path)
        AutoChangeDocumentService._replace_scalar_placeholders(doc, context)

        found = AutoChangeDocumentService._inject_changes_body(
            doc,
            lambda tmp: AutoChangeDocumentService._build_changes_content(tmp, log_record, policy),
        )
        if not found:
            log.warning("{{changes_body}} marker not found in template \u2014 appending to end")
            AutoChangeDocumentService._build_changes_content(doc, log_record, policy)

        return doc

    @staticmethod
    def _replace_scalar_placeholders(doc, context: dict) -> None:
        def replace_in_para(para):
            if "{{" not in para.text:
                return
            combined = "".join(r.text for r in para.runs)
            replaced = combined
            for key, val in context.items():
                replaced = replaced.replace("{{" + key + "}}", str(val) if val else "")
            if replaced == combined:
                return
            if para.runs:
                para.runs[0].text = replaced
                for r in para.runs[1:]:
                    r.text = ""

        for para in doc.paragraphs:
            replace_in_para(para)
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    for para in cell.paragraphs:
                        replace_in_para(para)
        for section in doc.sections:
            for para in section.header.paragraphs:
                replace_in_para(para)
            for para in section.footer.paragraphs:
                replace_in_para(para)

    @staticmethod
    def _inject_changes_body(doc, build_fn: Callable) -> bool:
        """
        Find the {{changes_body}} paragraph, remove it, and inject the content
        produced by build_fn(tmp_doc) at that position.
        """
        from docx import Document as DocxDoc

        marker_elem = None
        for para in doc.paragraphs:
            if CHANGES_BODY_MARKER in para.text:
                marker_elem = para._element
                break
        if marker_elem is None:
            return False

        tmp = DocxDoc()
        for p in list(tmp.paragraphs):
            p._element.getparent().remove(p._element)
        build_fn(tmp)

        content_elems = [
            e for e in tmp.element.body
            if not e.tag.endswith("}sectPr")
        ]

        parent = marker_elem.getparent()
        idx = list(parent).index(marker_elem)
        parent.remove(marker_elem)
        for elem in reversed(content_elems):
            parent.insert(idx, copy.deepcopy(elem))

        return True

    # ── Shared changes-body builder (used by both paths) ─────────────────────

    @staticmethod
    def _build_changes_content(doc, log_record: Any, policy: Any) -> None:
        from docx.shared import Pt, Inches

        def normal(text="", bold=False, size=10.5, space_before=0,
                   space_after=4, left_indent=0):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(space_before)
            p.paragraph_format.space_after = Pt(space_after)
            if left_indent:
                p.paragraph_format.left_indent = Inches(left_indent)
            if text:
                r = p.add_run(text)
                r.bold = bold
                r.font.size = Pt(size)
            return p

        def add_run(p, text, bold=False, size=10.5):
            r = p.add_run(text)
            r.bold = bold
            r.font.size = Pt(size)
            return r

        def divider():
            p = doc.add_paragraph("\u2500" * 72)
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(4)
            for r in p.runs:
                r.font.size = Pt(9)

        def section_header(title):
            return normal(title, bold=True, size=11, space_before=8, space_after=3)

        def fmt_cov_limit(code, amount):
            if amount is None:
                return "Included"
            if code == "opcf_43":
                return f"{int(amount)} months"
            return f"${amount:,.0f}"

        summary  = log_record.change_summary or []
        before   = log_record.before_state or {}
        after    = log_record.after_state  or {}

        before_v = {v["vehicle_uuid"]: v for v in before.get("vehicles", [])}
        after_v  = {v["vehicle_uuid"]: v for v in after.get("vehicles",  [])}

        added_vuuids   = set(after_v) - set(before_v)
        removed_vuuids = set(before_v) - set(after_v)

        before_d_ids = {d.get("id") for d in before.get("drivers", [])}
        after_d_ids  = {d.get("id") for d in after.get("drivers",  [])}
        added_driver_ids   = after_d_ids  - before_d_ids
        removed_driver_ids = before_d_ids - after_d_ids

        coverage_changes: dict = {}
        vehicle_changes:  dict = {}
        driver_changes:   dict = {}

        for item in summary:
            sec, field = item["section"], item["field"]
            if sec.startswith("Driver:"):
                name = sec[7:].strip()
                if field != "Status":
                    driver_changes.setdefault(name, []).append(item)
            elif " \u2014 " in sec or " \u2013 " in sec or " - " in sec:
                sep = next(s for s in [" \u2014 ", " \u2013 ", " - "] if s in sec)
                veh_label = sec.split(sep)[0]
                coverage_changes.setdefault(veh_label, []).append(item)
            else:
                if field != "Status":
                    vehicle_changes.setdefault(sec, []).append(item)

        # ── Vehicles added ────────────────────────────────────────────────────
        added_vehicles = [after_v[u] for u in added_vuuids]
        if added_vehicles:
            section_header("VEHICLES ADDED")
            for v in added_vehicles:
                label = (f"{v['year']} {v['make']} {v['model']}"
                         + (f" {v['trim']}" if v.get("trim") else ""))
                p = normal(space_before=4, space_after=2, left_indent=0.3)
                add_run(p, label, bold=True)
                details = []
                if v.get("vin"):   details.append(f"VIN: {v['vin']}")
                if v.get("plate"): details.append(f"Plate: {v['plate']}")
                if details:
                    normal("    " + "    ".join(details), size=10, space_after=1, left_indent=0.3)
                meta = []
                if v.get("use_code"):    meta.append(f"Use: {v['use_code'].capitalize()}")
                if v.get("ownership"):   meta.append(f"Ownership: {v['ownership'].capitalize()}")
                if v.get("annual_km"):   meta.append(f"Annual KM: {v['annual_km']:,}")
                if v.get("km_one_way"):  meta.append(f"KM One-Way: {v['km_one_way']}")
                if v.get("purchase_price"): meta.append(f"Purchase Price: ${v['purchase_price']:,.0f}")
                if meta:
                    normal("    " + "    ".join(meta), size=10, space_after=1, left_indent=0.3)
                if v.get("lienholder_name"):
                    lh = v["lienholder_name"]
                    if v.get("lienholder_address"): lh += f", {v['lienholder_address']}"
                    if v.get("lienholder_postal"):  lh += f"  {v['lienholder_postal']}"
                    normal(f"    Lienholder: {lh}", size=10, space_after=1, left_indent=0.3)
                active_covs = [c for c in v.get("coverages", []) if not c.get("is_waived")]
                if active_covs:
                    normal("    Coverages:", size=10, space_after=1, left_indent=0.3)
                    for c in active_covs:
                        cov_label = COVERAGE_LABELS.get(c["coverage_code"], c["coverage_code"])
                        parts = []
                        if c.get("limit_amount") is not None:
                            parts.append(fmt_cov_limit(c["coverage_code"], c["limit_amount"]))
                        if c.get("deductible"):
                            parts.append(f"${c['deductible']:,.0f} deductible")
                        detail = (": " + ", ".join(parts)) if parts else ": Included"
                        normal(f"        {cov_label}{detail}", size=10, space_after=1, left_indent=0.6)
                        for e in c.get("endorsements") or []:
                            normal(f"          + {e.get('label', e['code'])}", size=9.5,
                                   space_after=1, left_indent=0.6)
                normal(space_after=4)

        # ── Vehicles removed ──────────────────────────────────────────────────
        removed_vehicles = [before_v[u] for u in removed_vuuids]
        if removed_vehicles:
            section_header("VEHICLES REMOVED")
            for v in removed_vehicles:
                label = (f"{v['year']} {v['make']} {v['model']}"
                         + (f" {v['trim']}" if v.get("trim") else ""))
                p = normal(space_before=4, space_after=2, left_indent=0.3)
                add_run(p, label, bold=True)
                extras = []
                if v.get("vin"):   extras.append(f"VIN: {v['vin']}")
                if v.get("plate"): extras.append(f"Plate: {v['plate']}")
                if extras:
                    normal("    " + "    ".join(extras), size=10, space_after=1, left_indent=0.3)
            normal(space_after=4)

        # ── Coverage / vehicle field changes ──────────────────────────────────
        changed_labels = {
            f"{v['year']} {v['make']} {v['model']}"
            for v in added_vehicles + removed_vehicles
        }
        filtered_cov = {k: v for k, v in coverage_changes.items() if k not in changed_labels}
        filtered_veh = {k: v for k, v in vehicle_changes.items()  if k not in changed_labels}

        if filtered_cov or filtered_veh:
            section_header("COVERAGE / VEHICLE CHANGES")
            for veh_label in sorted(set(filtered_cov) | set(filtered_veh)):
                p = normal(space_before=4, space_after=2, left_indent=0.3)
                add_run(p, f"Vehicle: {veh_label}", bold=True)
                for item in filtered_veh.get(veh_label, []):
                    normal(f"    {item['field']}:  {item['before']}  \u2192  {item['after']}",
                           size=10, space_after=1, left_indent=0.3)
                for item in filtered_cov.get(veh_label, []):
                    sep = next(
                        (s for s in [" \u2014 ", " \u2013 ", " - "] if s in item["section"]),
                        " - "
                    )
                    cov_part = item["section"].split(sep, 1)[1] if sep in item["section"] else item["section"]
                    normal(f"    {cov_part} \u2014 {item['field']}:  {item['before']}  \u2192  {item['after']}",
                           size=10, space_after=1, left_indent=0.3)
            normal(space_after=4)

        # ── Driver changes ────────────────────────────────────────────────────
        after_d_by_id  = {d.get("id"): d for d in after.get("drivers",  [])}
        before_d_by_id = {d.get("id"): d for d in before.get("drivers", [])}
        added_drivers   = [after_d_by_id[i]  for i in added_driver_ids   if i in after_d_by_id]
        removed_drivers = [before_d_by_id[i] for i in removed_driver_ids if i in before_d_by_id]

        if added_drivers or removed_drivers or driver_changes:
            section_header("DRIVER CHANGES")
            for d in added_drivers:
                p = normal(space_before=4, space_after=1, left_indent=0.3)
                add_run(p, f"ADDED: {d['first_name']} {d['last_name']}", bold=True)
                meta = []
                if d.get("date_of_birth"):  meta.append(f"DOB: {d['date_of_birth']}")
                if d.get("licence_number"): meta.append(f"Licence: {d['licence_number']} ({d.get('licence_class', '?')})")
                if meta:
                    normal("    " + "    ".join(meta), size=10, space_after=1, left_indent=0.3)
                if d.get("role"):
                    normal(f"    Role: {d['role'].capitalize()}", size=10, space_after=1, left_indent=0.3)
            for d in removed_drivers:
                p = normal(space_before=4, space_after=1, left_indent=0.3)
                add_run(p, f"REMOVED: {d['first_name']} {d['last_name']}", bold=True)
            for name, items in driver_changes.items():
                p = normal(space_before=4, space_after=1, left_indent=0.3)
                add_run(p, f"CHANGED: {name}", bold=True)
                for item in items:
                    normal(f"    {item['field']}:  {item['before']}  \u2192  {item['after']}",
                           size=10, space_after=1, left_indent=0.3)
            normal(space_after=4)

        divider()

    # ── Programmatic fallback ─────────────────────────────────────────────────

    @staticmethod
    def _build_letter_programmatic(log_record: Any, policy: Any):
        from docx import Document as DocxDoc
        from docx.shared import Pt, Inches

        doc = DocxDoc()
        for section in doc.sections:
            section.top_margin = Inches(0.9)
            section.bottom_margin = Inches(0.9)
            section.left_margin = Inches(1.1)
            section.right_margin = Inches(1.1)

        def normal(text="", bold=False, size=10.5, space_before=0, space_after=4, left_indent=0):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(space_before)
            p.paragraph_format.space_after = Pt(space_after)
            if left_indent:
                p.paragraph_format.left_indent = Inches(left_indent)
            if text:
                r = p.add_run(text)
                r.bold = bold
                r.font.size = Pt(size)
            return p

        def run(p, text, bold=False, size=10.5):
            r = p.add_run(text)
            r.bold = bold
            r.font.size = Pt(size)
            return r

        def divider():
            p = doc.add_paragraph("\u2500" * 72)
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(6)
            for r in p.runs:
                r.font.size = Pt(9)

        p = doc.add_paragraph(datetime.now().strftime("%B %d, %Y"))
        p.paragraph_format.space_after = Pt(12)
        for r in p.runs:
            r.font.size = Pt(10.5)

        fields = [
            ("TO",             policy.insurer_name or "\u2014 Insurer \u2014"),
            ("FROM",           (f"{policy.broker_name or ''}"
                                + (f"  \u2014  {policy.broker_branch}" if policy.broker_branch else "")).strip(" \u2014")),
            ("RE",             "Policy Change Request"),
            ("Policy Number",  policy.policy_number),
            ("Named Insured",  policy.insured_name),
            ("Effective Date", str(log_record.effective_date)),
        ]
        for label, value in fields:
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(2)
            run(p, f"{label:<18}", bold=True, size=10.5)
            run(p, value, size=10.5)

        normal(space_before=6, space_after=4)
        p = doc.add_paragraph("Please process the following changes to the above noted policy:")
        p.paragraph_format.space_after = Pt(8)
        for r in p.runs:
            r.font.size = Pt(10.5)

        divider()

        AutoChangeDocumentService._build_changes_content(doc, log_record, policy)

        if log_record.notes:
            normal(f"Notes: {log_record.notes}", size=10, space_before=4, space_after=8)

        normal(space_before=12, space_after=2)
        normal("_" * 40, size=10.5, space_after=1)
        if policy.broker_name:
            normal(policy.broker_name, bold=True, size=10.5, space_after=1)
        if policy.broker_branch:
            normal(policy.broker_branch, size=10, space_after=0)

        return doc

    # ── Starter template builder ──────────────────────────────────────────────

    @staticmethod
    def build_starter_template() -> bytes:
        """Return bytes of a starter .docx template for the brokerage to customise."""
        import io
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
        warn = RGBColor(0xCC, 0x44, 0x00)

        def para(text="", bold=False, italic=False, size=11,
                 color=None, space_before=0, space_after=6, align=None):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(space_before)
            p.paragraph_format.space_after  = Pt(space_after)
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
            p.paragraph_format.space_after  = Pt(3)
            for r in p.runs:
                r.font.size = Pt(9)
                r.font.color.rgb = grey

        # ── Setup instructions ────────────────────────────────────────────────
        p = para("\u26a0  SETUP INSTRUCTIONS \u2014 delete this section before uploading  \u26a0",
                 bold=True, size=10, color=warn, space_after=4)
        for line in [
            "1. Add your brokerage letterhead ABOVE the {{date}} line (logo, name, address, phone).",
            "2. Keep all {{placeholder}} tokens exactly as written \u2014 the system replaces them.",
            "3. Do NOT rename or remove {{changes_body}} \u2014 the system injects the change sections there.",
            "4. Save as .docx, upload via Template Management, set Category = \"Auto Policy Change\".",
            "",
            "Placeholders: {{date}}  {{to_insurer}}  {{from_broker}}  {{from_branch}}",
            "              {{policy_number}}  {{named_insured}}  {{effective_date}}  {{notes}}",
        ]:
            p = doc.add_paragraph(line)
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after  = Pt(2)
            for r in p.runs:
                r.font.size = Pt(9)
                r.italic = True
                r.font.color.rgb = RGBColor(0x55, 0x55, 0x55)

        divider_line()
        para(space_after=14)

        # ── Letterhead area ───────────────────────────────────────────────────
        para("[ Brokerage letterhead: logo, name, address, phone, fax ]",
             italic=True, size=10.5, color=grey, space_after=18,
             align=WD_ALIGN_PARAGRAPH.CENTER)

        # ── Date ─────────────────────────────────────────────────────────────
        para("{{date}}", size=10.5, space_after=14)

        # ── Header table ─────────────────────────────────────────────────────
        tbl = doc.add_table(rows=6, cols=2)
        tbl.style = "Table Grid"
        rows_data = [
            ("TO",             "{{to_insurer}}"),
            ("FROM",           "{{from_broker}} \u2014 {{from_branch}}"),
            ("RE",             "Policy Change Request"),
            ("Policy Number",  "{{policy_number}}"),
            ("Named Insured",  "{{named_insured}}"),
            ("Effective Date", "{{effective_date}}"),
        ]
        for i, (lbl, val) in enumerate(rows_data):
            lc = tbl.rows[i].cells[0]
            vc = tbl.rows[i].cells[1]
            lc.width = Inches(1.4)
            lp = lc.paragraphs[0]
            r = lp.add_run(lbl)
            r.bold = True
            r.font.size = Pt(10.5)
            vp = vc.paragraphs[0]
            vr = vp.add_run(val)
            vr.font.size = Pt(10.5)
            if lbl == "RE":
                vr.bold = True
                vr.font.color.rgb = dark

        para(space_after=10)
        p = para("Please process the following changes to the above noted policy:",
                 size=10.5, space_after=10)

        divider_line()

        # ── Changes body marker ───────────────────────────────────────────────
        p = doc.add_paragraph(CHANGES_BODY_MARKER)
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after  = Pt(6)
        for r in p.runs:
            r.font.size = Pt(10.5)
            r.font.color.rgb = blue

        # ── Notes ─────────────────────────────────────────────────────────────
        p = doc.add_paragraph("Notes: {{notes}}")
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after  = Pt(20)
        for r in p.runs:
            r.font.size = Pt(10)

        # ── Signature area ─────────────────────────────────────────────────────
        para("[ Signature block: name, title, brokerage, licence # ]",
             italic=True, size=10, color=grey, space_after=0)

        buf = io.BytesIO()
        doc.save(buf)
        return buf.getvalue()

    # ── Shared utilities ──────────────────────────────────────────────────────

    @staticmethod
    def _ensure_output_dir() -> Path:
        out = BASE_DIR / "instance" / "generated_documents" / "auto_policy"
        out.mkdir(parents=True, exist_ok=True)
        return out

    @staticmethod
    def _to_pdf(docx_path: str, output_dir: str) -> str:
        import tempfile
        # Each call gets its own profile dir — avoids lock conflicts when run from a worker
        with tempfile.TemporaryDirectory(prefix="lo_profile_") as profile_dir:
            result = subprocess.run(
                [
                    "soffice",
                    "--headless",
                    "--norestore",
                    "--nofirststartwizard",
                    f"-env:UserInstallation=file://{profile_dir}",
                    "--convert-to", "pdf",
                    "--outdir", output_dir,
                    docx_path,
                ],
                capture_output=True, text=True, timeout=120,
            )
        if result.returncode != 0:
            raise RuntimeError(
                f"LibreOffice conversion failed: {result.stderr or result.stdout}"
            )
        pdf_path = os.path.splitext(docx_path)[0] + ".pdf"
        if not os.path.exists(pdf_path):
            raise RuntimeError(
                f"LibreOffice did not produce expected PDF: {pdf_path}"
            )
        return pdf_path
