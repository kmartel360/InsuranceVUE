"""
AutoChangeDocumentService — generates a formatted policy change request letter.

Builds the letter with python-docx, converts to PDF via LibreOffice, saves as a
Document record, and links it back to AutoChangeLog.change_document_id.
"""
import json
import logging
import os
import subprocess
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

BASE_DIR = Path(__file__).parent.parent.parent.parent  # project root

COVERAGE_LABELS = {
    "tpl":               "Third Party Liability",
    "accident_benefits": "Accident Benefits",
    "dcpd":              "Direct Compensation – Property Damage",
    "uninsured":         "Uninsured Automobile",
    "collision":         "Collision",
    "comprehensive":     "Comprehensive",
    "all_perils":        "All Perils",
    "specified_perils":  "Specified Perils",
    "loss_of_use":       "Loss of Use",
    "opcf27":            "Liability for Non-Owned Autos (OPCF 27)",
}

# Document category ID 18 = "POLICY CHANGE"
POLICY_CHANGE_CATEGORY_ID = 18


class AutoChangeDocumentService:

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
            log.error("AutoPolicy id=%s not found for change log %s", log_record.auto_policy_id, change_log_id)
            return

        output_dir = AutoChangeDocumentService._ensure_output_dir()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_policy_num = policy.policy_number.replace("/", "-").replace(" ", "_")
        base_name = f"AutoChange_{safe_policy_num}_{timestamp}_{uuid.uuid4().hex[:8]}"

        # Build and save temp docx
        from docx import Document as DocxDocument
        doc = AutoChangeDocumentService._build_letter(log_record, policy)
        tmp_docx = output_dir / f"{base_name}.docx"
        doc.save(str(tmp_docx))

        # Convert to PDF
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
            notes=f"Auto policy change letter — {policy.policy_number}",
            metadata_json=json.dumps({"auto_change_log_id": change_log_id}),
        )
        db.session.add(doc_record)
        db.session.flush()

        log_record.change_document_id = doc_record.id
        db.session.commit()
        log.info("Change letter generated for AutoChangeLog id=%s → Document id=%s", change_log_id, doc_record.id)

    # ── Internal helpers ──────────────────────────────────────────────────────

    @staticmethod
    def _ensure_output_dir() -> Path:
        out = BASE_DIR / "instance" / "generated_documents" / "auto_policy"
        out.mkdir(parents=True, exist_ok=True)
        return out

    @staticmethod
    def _to_pdf(docx_path: str, output_dir: str) -> str:
        result = subprocess.run(
            ["libreoffice", "--headless", "--convert-to", "pdf", "--outdir", output_dir, docx_path],
            capture_output=True, text=True, timeout=120,
        )
        if result.returncode != 0:
            raise RuntimeError(f"LibreOffice conversion failed: {result.stderr or result.stdout}")
        pdf_path = os.path.splitext(docx_path)[0] + ".pdf"
        if not os.path.exists(pdf_path):
            raise RuntimeError(f"LibreOffice did not produce expected PDF: {pdf_path}")
        return pdf_path

    @staticmethod
    def _build_letter(log_record: Any, policy: Any):
        from docx import Document as DocxDocument
        from docx.shared import Pt, Inches
        from docx.enum.text import WD_ALIGN_PARAGRAPH

        doc = DocxDocument()

        # Narrower margins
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
                run = p.add_run(text)
                run.bold = bold
                run.font.size = Pt(size)
            return p

        def run(p, text, bold=False, size=10.5):
            r = p.add_run(text)
            r.bold = bold
            r.font.size = Pt(size)
            return r

        def divider():
            p = doc.add_paragraph("─" * 72)
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(6)
            for r in p.runs:
                r.font.size = Pt(9)
                r.font.color.rgb = AutoChangeDocumentService._grey()

        def section_header(title):
            p = normal(title, bold=True, size=11, space_before=10, space_after=3)
            p.runs[0].font.color.rgb = AutoChangeDocumentService._dark()
            return p

        # ── Date line ────────────────────────────────────────────────────────
        p = doc.add_paragraph(datetime.now().strftime("%B %d, %Y"))
        p.paragraph_format.space_after = Pt(12)
        for r in p.runs:
            r.font.size = Pt(10.5)

        # ── Header block ─────────────────────────────────────────────────────
        fields = [
            ("TO",             policy.insurer_name or "— Insurer —"),
            ("FROM",           f"{policy.broker_name or ''}{'  —  ' + policy.broker_branch if policy.broker_branch else ''}".strip(" —")),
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

        # ── Parse change_summary into categorised sections ────────────────────
        summary = log_record.change_summary or []
        before = log_record.before_state or {}
        after = log_record.after_state or {}

        before_v = {v["vehicle_uuid"]: v for v in before.get("vehicles", [])}
        after_v  = {v["vehicle_uuid"]: v for v in after.get("vehicles", [])}
        before_d_ids = {d.get("id") for d in before.get("drivers", [])}
        after_d_ids  = {d.get("id") for d in after.get("drivers", [])}

        added_vuuids   = set(after_v) - set(before_v)
        removed_vuuids = set(before_v) - set(after_v)

        added_driver_ids   = after_d_ids - before_d_ids
        removed_driver_ids = before_d_ids - after_d_ids

        # Group coverage/detail changes per still-existing vehicle
        # key: vehicle label (e.g. "2022 Honda Civic")
        coverage_changes: dict[str, list[dict]] = {}
        vehicle_changes: dict[str, list[dict]] = {}
        driver_changes: dict[str, list[dict]] = {}

        for item in summary:
            sec = item["section"]
            field = item["field"]
            if sec.startswith("Driver:"):
                name = sec[7:].strip()
                if field == "Status":
                    continue
                driver_changes.setdefault(name, []).append(item)
            elif " — " in sec:
                # Coverage-level change: "2022 Honda Civic — Third Party Liability"
                veh_label = sec.split(" — ")[0]
                coverage_changes.setdefault(veh_label, []).append(item)
            else:
                # Vehicle-level field change or status
                if field == "Status":
                    continue
                vehicle_changes.setdefault(sec, []).append(item)

        # ── VEHICLES ADDED ────────────────────────────────────────────────────
        added_vehicles = [after_v[u] for u in added_vuuids]
        if added_vehicles:
            section_header("VEHICLES ADDED")
            for v in added_vehicles:
                label = f"{v['year']} {v['make']} {v['model']}{' ' + v['trim'] if v.get('trim') else ''}"
                p = normal(space_before=4, space_after=2, left_indent=0.3)
                run(p, label, bold=True)
                details = []
                if v.get("vin"):       details.append(f"VIN: {v['vin']}")
                if v.get("plate"):     details.append(f"Plate: {v['plate']}")
                if details:
                    normal("    " + "    ".join(details), size=10, space_after=1, left_indent=0.3)
                meta = []
                if v.get("use_code"):  meta.append(f"Use: {v['use_code'].capitalize()}")
                if v.get("annual_km"): meta.append(f"Annual KM: {v['annual_km']:,}")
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
                    normal("    Coverages:", size=10, bold=False, space_after=1, left_indent=0.3)
                    for c in active_covs:
                        cov_label = COVERAGE_LABELS.get(c["coverage_code"], c["coverage_code"])
                        parts = []
                        if c.get("limit_amount"):  parts.append(f"${c['limit_amount']:,.0f}")
                        if c.get("deductible"):    parts.append(f"${c['deductible']:,.0f} deductible")
                        detail = f": {', '.join(parts)}" if parts else ": Included"
                        normal(f"        {cov_label}{detail}", size=10, space_after=1, left_indent=0.6)
                        for e in c.get("endorsements") or []:
                            normal(f"          + {e['code']} {e.get('label', '')}", size=9.5, space_after=1, left_indent=0.6)
                normal(space_after=4)

        # ── VEHICLES REMOVED ──────────────────────────────────────────────────
        removed_vehicles = [before_v[u] for u in removed_vuuids]
        if removed_vehicles:
            section_header("VEHICLES REMOVED")
            for v in removed_vehicles:
                label = f"{v['year']} {v['make']} {v['model']}{' ' + v['trim'] if v.get('trim') else ''}"
                p = normal(space_before=4, space_after=2, left_indent=0.3)
                run(p, label, bold=True)
                extras = []
                if v.get("vin"):   extras.append(f"VIN: {v['vin']}")
                if v.get("plate"): extras.append(f"Plate: {v['plate']}")
                if extras:
                    normal("    " + "    ".join(extras), size=10, space_after=1, left_indent=0.3)
            normal(space_after=4)

        # ── COVERAGE CHANGES ──────────────────────────────────────────────────
        # Filter to vehicles that weren't added/removed
        changed_vehicle_labels = {
            f"{v['year']} {v['make']} {v['model']}" for v in added_vehicles + removed_vehicles
        }
        filtered_cov_changes = {
            k: v for k, v in coverage_changes.items() if k not in changed_vehicle_labels
        }
        filtered_veh_changes = {
            k: v for k, v in vehicle_changes.items() if k not in changed_vehicle_labels
        }

        if filtered_cov_changes or filtered_veh_changes:
            section_header("COVERAGE / VEHICLE CHANGES")
            all_affected = sorted(set(filtered_cov_changes) | set(filtered_veh_changes))
            for veh_label in all_affected:
                p = normal(space_before=4, space_after=2, left_indent=0.3)
                run(p, f"Vehicle: {veh_label}", bold=True)

                for item in filtered_veh_changes.get(veh_label, []):
                    normal(f"    {item['field']}:  {item['before']}  →  {item['after']}", size=10, space_after=1, left_indent=0.3)

                for item in filtered_cov_changes.get(veh_label, []):
                    cov_part = item["section"].split(" — ", 1)[1] if " — " in item["section"] else item["section"]
                    normal(f"    {cov_part} — {item['field']}:  {item['before']}  →  {item['after']}", size=10, space_after=1, left_indent=0.3)
            normal(space_after=4)

        # ── DRIVER CHANGES ────────────────────────────────────────────────────
        after_drivers_by_id = {d.get("id"): d for d in after.get("drivers", [])}
        before_drivers_by_id = {d.get("id"): d for d in before.get("drivers", [])}
        added_drivers   = [after_drivers_by_id[i] for i in added_driver_ids if i in after_drivers_by_id]
        removed_drivers = [before_drivers_by_id[i] for i in removed_driver_ids if i in before_drivers_by_id]

        if added_drivers or removed_drivers or driver_changes:
            section_header("DRIVER CHANGES")
            for d in added_drivers:
                full_name = f"{d['first_name']} {d['last_name']}"
                p = normal(space_before=4, space_after=1, left_indent=0.3)
                run(p, f"ADDED: {full_name}", bold=True)
                meta = []
                if d.get("date_of_birth"):   meta.append(f"DOB: {d['date_of_birth']}")
                if d.get("licence_number"):  meta.append(f"Licence: {d['licence_number']} ({d.get('licence_class', '?')})")
                if meta:
                    normal("    " + "    ".join(meta), size=10, space_after=1, left_indent=0.3)
                if d.get("role"):
                    normal(f"    Role: {d['role'].capitalize()}", size=10, space_after=1, left_indent=0.3)

            for d in removed_drivers:
                full_name = f"{d['first_name']} {d['last_name']}"
                p = normal(space_before=4, space_after=1, left_indent=0.3)
                run(p, f"REMOVED: {full_name}", bold=True)

            for name, items in driver_changes.items():
                p = normal(space_before=4, space_after=1, left_indent=0.3)
                run(p, f"CHANGED: {name}", bold=True)
                for item in items:
                    normal(f"    {item['field']}:  {item['before']}  →  {item['after']}", size=10, space_after=1, left_indent=0.3)
            normal(space_after=4)

        divider()

        # ── Notes ─────────────────────────────────────────────────────────────
        if log_record.notes:
            normal(f"Notes: {log_record.notes}", size=10, space_before=4, space_after=8)

        # ── Signature block ───────────────────────────────────────────────────
        normal(space_before=12, space_after=2)
        normal("_" * 40, size=10.5, space_after=1)
        if policy.broker_name:
            normal(policy.broker_name, bold=True, size=10.5, space_after=1)
        if policy.broker_branch:
            normal(policy.broker_branch, size=10, space_after=0)

        return doc

    @staticmethod
    def _grey():
        from docx.shared import RGBColor
        return RGBColor(0x88, 0x88, 0x88)

    @staticmethod
    def _dark():
        from docx.shared import RGBColor
        return RGBColor(0x1A, 0x1A, 0x2E)
