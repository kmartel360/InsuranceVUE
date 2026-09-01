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
import shutil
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
        import tempfile
        from app.extensions import db
        from app.utils.documents.file_storage import FileStorageService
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

        # Convert in a temp dir, then move into the client's policy folder
        with tempfile.TemporaryDirectory(prefix="auto_change_") as tmp_work:
            tmp_work_path = Path(tmp_work)
            tmp_docx = tmp_work_path / f"{base_name}.docx"
            docx.save(str(tmp_docx))
            pdf_path = AutoChangeDocumentService._to_pdf(str(tmp_docx), tmp_work)

            # Resolve destination: docs/clientdocuments/{name}_{code}/{policy_folder}/
            customer_code = policy.client_customer_code or None
            client_name: str | None = None
            if customer_code:
                client_obj = models.Account.query.filter_by(customer_code=customer_code).first()
                client_name = client_obj.name if client_obj else None

            dest_dir = FileStorageService.build_client_directory_path(
                client_customer_code=customer_code or "unknown",
                client_name=client_name,
                policy_number=policy.policy_number,
            )
            dest_dir.mkdir(parents=True, exist_ok=True)

            final_pdf = dest_dir / f"{base_name}.pdf"
            shutil.move(pdf_path, str(final_pdf))

        relative_path = final_pdf.relative_to(BASE_DIR)
        file_size = os.path.getsize(str(final_pdf))

        doc_record = models.Document(
            document_type="client",
            client_customer_code=customer_code,
            policy_id=None,
            document_category_id=POLICY_CHANGE_CATEGORY_ID,
            filename=f"{base_name}.pdf",
            stored_filename=f"{base_name}.pdf",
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
        """Return first active DocumentTemplate whose category contains 'policy change' (case-insensitive)."""
        try:
            import models
            template = (
                models.DocumentTemplate.query
                .filter(
                    models.DocumentTemplate.is_active == True,  # noqa: E712
                    models.DocumentTemplate.category.ilike("%policy change%"),
                )
                .order_by(models.DocumentTemplate.id.desc())
                .first()
            )
            if template:
                log.info("Using DocumentTemplate id=%s category=%r for change letter", template.id, template.category)
            else:
                log.warning(
                    "No active DocumentTemplate with category matching 'policy change' found — "
                    "using programmatic fallback. Upload a .docx template via Template Management "
                    "and assign it a category containing 'Policy Change'."
                )
            return template
        except Exception:
            return None

    @staticmethod
    def _build_letter_from_template(log_record: Any, policy: Any, template_path: str):
        from docx import Document as DocxDoc
        import models

        # Resolve insurer name: AutoPolicy field → InsuranceCompany → linked Policy's insurer
        insurer_name = policy.insurer_name or ""
        if not insurer_name and policy.insurance_company_id:
            ic = models.InsuranceCompany.query.get(policy.insurance_company_id)
            insurer_name = ic.name if ic else ""

        # Resolve brokerage/branch from linked Policy → Branch → Brokerage
        broker_name = policy.broker_name or ""
        branch_name = policy.broker_branch or ""
        if policy.linked_policy_id:
            linked = models.Policy.query.get(policy.linked_policy_id)
            if linked:
                if not insurer_name and linked.insurance_company_rel:
                    insurer_name = linked.insurance_company_rel.name or ""
                if linked.branch_id:
                    branch = models.Branch.query.get(linked.branch_id)
                    if branch:
                        if not branch_name:
                            branch_name = branch.name or ""
                        if not broker_name and branch.brokerage_id:
                            brokerage = models.Brokerage.query.get(branch.brokerage_id)
                            broker_name = brokerage.name if brokerage else ""

        context = {
            "date":           datetime.now().strftime("%B %d, %Y"),
            "to_insurer":     insurer_name,
            "from_broker":    broker_name,
            "from_branch":    branch_name,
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
            p.paragraph_format.keep_together = False   # override template "Normal" keepLines
            p.paragraph_format.keep_with_next = False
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
            p = normal(title, bold=True, size=11, space_before=8, space_after=3)
            p.paragraph_format.keep_with_next = True
            return p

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
                p.paragraph_format.keep_with_next = True
                details = []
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
                if v.get("coverages"):
                    normal("    Coverages:", size=10, space_after=2, left_indent=0.3)
                    AutoChangeDocumentService._print_vehicle_coverages(doc, v, normal)
                normal(space_after=4)

        # ── Vehicles removed ──────────────────────────────────────────────────
        removed_vehicles = [before_v[u] for u in removed_vuuids]
        if removed_vehicles:
            section_header("VEHICLES REMOVED")
            for v in removed_vehicles:
                label = (f"{v['year']} {v['make']} {v['model']}"
                         + (f" {v['trim']}" if v.get("trim") else ""))
                p = normal(space_before=4, space_after=1, left_indent=0.3)
                add_run(p, label, bold=True)
                p.paragraph_format.keep_with_next = True
                info = []
                if v.get("vin"):   info.append(f"VIN: {v['vin']}")
                if v.get("plate"): info.append(f"Plate: {v['plate']}")
                if info:
                    normal("    " + "    ".join(info), size=10, space_after=1, left_indent=0.3)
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
            p.paragraph_format.keep_together = False
            p.paragraph_format.keep_with_next = False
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

        # Resolve insurer / brokerage / branch same way as template path
        import models as _m
        insurer_name = policy.insurer_name or ""
        if not insurer_name and policy.insurance_company_id:
            ic = _m.InsuranceCompany.query.get(policy.insurance_company_id)
            insurer_name = ic.name if ic else ""
        broker_name = policy.broker_name or ""
        branch_name = policy.broker_branch or ""
        if policy.linked_policy_id:
            linked = _m.Policy.query.get(policy.linked_policy_id)
            if linked:
                if not insurer_name and linked.insurance_company_rel:
                    insurer_name = linked.insurance_company_rel.name or ""
                if linked.branch_id:
                    branch = _m.Branch.query.get(linked.branch_id)
                    if branch:
                        if not branch_name:
                            branch_name = branch.name or ""
                        if not broker_name and branch.brokerage_id:
                            brokerage = _m.Brokerage.query.get(branch.brokerage_id)
                            broker_name = brokerage.name if brokerage else ""

        fields = [
            ("TO",             insurer_name or "\u2014 Insurer \u2014"),
            ("FROM",           (f"{broker_name}" + (f"  \u2014  {branch_name}" if branch_name else "")).strip(" \u2014")),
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
        if broker_name:
            normal(broker_name, bold=True, size=10.5, space_after=1)
        if branch_name:
            normal(branch_name, size=10, space_after=0)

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
    def _print_vehicle_coverages(doc, v: dict, normal_fn) -> None:
        """Emit a complete structured coverage block, showing 'Declined' for anything not selected."""
        import json

        cov_map = {c["coverage_code"]: c for c in v.get("coverages", []) if not c.get("is_waived")}

        def line(label, detail):
            normal_fn(f"        {label}: {detail}", size=10, space_after=1, left_indent=0.5)

        def ab_line(label, detail):
            normal_fn(f"            {label}: {detail}", size=9.5, space_after=1, left_indent=0.7)

        def ded(c):
            return f"${c['deductible']:,.0f} deductible" if c.get("deductible") else "Included"

        # TPL
        if "tpl" in cov_map:
            c = cov_map["tpl"]
            line("Third Party Liability", f"${c['limit_amount']:,.0f}" if c.get("limit_amount") else "Included")
        else:
            line("Third Party Liability", "Declined")

        # Accident Benefits
        if "accident_benefits" in cov_map:
            line("Accident Benefits", "Included")
            ab: dict = {}
            raw = cov_map["accident_benefits"].get("notes")
            if raw:
                try:
                    ab = json.loads(raw) if isinstance(raw, str) else raw
                except Exception:
                    pass

            ab_line("Med/Rehab Upgrade", {
                "none": "No Increase (Standard)",
                "130k": "$130,000 Non-Catastrophic",
                "1m":   "$1,000,000 All-Injuries",
            }.get(ab.get("med_rehab_upgrade", "none"), ab.get("med_rehab_upgrade", "none")))

            ab_line("Additional Catastrophic Impairment", "Included" if ab.get("med_rehab_catastrophic") else "Declined")

            ab_line("Income Replacement", {
                "none": "Declined", "400": "$400/week (Standard)",
                "600": "$600/week", "800": "$800/week", "1000": "$1,000/week",
            }.get(ab.get("income_replacement", "400"), ab.get("income_replacement", "")))

            ab_line("Non-Earner Benefit", "$185/week" if ab.get("non_earner") not in (None, "none") else "Declined")

            cg = ab.get("caregiver", "none")
            if cg == "none":
                ab_line("Caregiver", "Declined")
            else:
                cond = {"catastrophic_only": "Catastrophic Only", "impairment": "All Impairment"}.get(
                    ab.get("caregiver_condition") or "", "")
                ab_line("Caregiver", f"$250/week + $50/dependant" + (f" ({cond})" if cond else ""))

            ab_line("Lost Education", "$15,000" if ab.get("lost_education") not in (None, "none") else "Declined")
            ab_line("Visitors Expenses", "Included" if ab.get("visitors_expenses") else "Declined")

            hk = ab.get("housekeeping", "none")
            if hk == "none":
                ab_line("Housekeeping", "Declined")
            else:
                cond = {"catastrophic_only": "Catastrophic Only", "impairment": "All Impairment"}.get(
                    ab.get("housekeeping_condition") or "", "")
                ab_line("Housekeeping", f"$100/week" + (f" ({cond})" if cond else ""))

            ab_line("Personal Items", "Included" if ab.get("personal_items") else "Declined")

            ab_line("Death Benefit", {
                "none": "Declined", "20k_10k": "$20,000 / $10,000", "50k_10k": "$50,000 / $10,000",
            }.get(ab.get("death_benefit", "20k_10k"), ab.get("death_benefit", "")))

            ab_line("Funeral", {
                "none": "Declined", "6000": "$6,000", "8000": "$8,000",
            }.get(ab.get("funeral", "6000"), ab.get("funeral", "")))

            ab_line("Dependant Care", "$150/week" if ab.get("dependant_care") not in (None, "none") else "Declined")
            ab_line("Indexation Benefits", "Included" if ab.get("indexation") else "Declined")
            ab_line("OPCF 48 \u2013 Offset Tort Deductibles", "Included" if ab.get("opcf48") else "Declined")
        else:
            line("Accident Benefits", "Declined")

        # DCPD
        if "dcpd" in cov_map:
            line("Direct Compensation \u2013 Property Damage", ded(cov_map["dcpd"]))
        else:
            line("Direct Compensation \u2013 Property Damage", "Declined")

        # Uninsured
        line("Uninsured Automobile", "Included" if "uninsured" in cov_map else "Declined")

        # All Perils / Collision / Comprehensive / Specified Perils
        if "all_perils" in cov_map:
            line("All Perils", ded(cov_map["all_perils"]))
        else:
            line("Collision", ded(cov_map["collision"]) if "collision" in cov_map else "Declined")
            has_comp = "comprehensive" in cov_map
            line("Comprehensive", ded(cov_map["comprehensive"]) if has_comp else "Declined")
            if not has_comp:
                # Only show Specified Perils when comprehensive is not chosen
                line("Specified Perils", ded(cov_map["specified_perils"]) if "specified_perils" in cov_map else "Declined")

        # Optional coverages in display order
        for code, label, fmt in [
            ("loss_of_use",           "Loss of Use (OPCF 20)",                      "limit"),
            ("opcf27",                "OPCF 27 \u2013 Non-Owned Auto Liability",     "limit"),
            ("opcf_44",               "OPCF 44 \u2013 Family Protection",            "included"),
            ("opcf_5a",               "OPCF 5A \u2013 Permission to Rent or Lease",  "included"),
            ("opcf_43",               "OPCF 43 \u2013 Waiver of Depreciation",       "months"),
            ("conviction_protection", "Conviction Protection",                        "included"),
            ("accident_forgiveness",  "Accident Forgiveness",                         "included"),
        ]:
            if code in cov_map:
                c = cov_map[code]
                if fmt == "limit":
                    val = f"${c['limit_amount']:,.0f}" if c.get("limit_amount") else "Included"
                elif fmt == "months":
                    val = f"{int(c['limit_amount'])} months" if c.get("limit_amount") else "Included"
                else:
                    val = "Included"
            else:
                val = "Declined"
            line(label, val)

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
