"""
AutoChangeDocumentService — generates a formatted policy change request letter.

Thin wrapper around TemplateService.generate_document(): resolves the shared,
LOB-agnostic DocumentTemplate (template_purpose='policy_change_letter'), builds
the letterhead scalars + a docxtpl subdoc for the dynamic "what changed" content
(inserted at a {{p changes_body }} tag), and delegates storage/PDF conversion/
Document record/audit-log creation to TemplateService — same as every other
template-based document in the system.
"""
import logging
from typing import Any

from app.utils.core.settings_service import app_now

log = logging.getLogger(__name__)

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
    "opcf48":               "OPCF 48 \u2013 Offset Tort Deductibles",
}

TEMPLATE_PURPOSE = "policy_change_letter"
POLICY_CHANGE_CATEGORY_ID = 18  # document_category id 18 = "POLICY CHANGE"


class AutoChangeDocumentService:

    # ── Public entry point ────────────────────────────────────────────────────

    @staticmethod
    def generate(change_log_id: int) -> None:
        from app.extensions import db
        from app.utils.documents.template_service import TemplateService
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

        template_rec = AutoChangeDocumentService._find_template()

        # Resolve insurer name: AutoPolicy field → InsuranceCompany → linked Policy's insurer
        insurer_name = policy.insurer_name or ""
        if not insurer_name and policy.insurance_company_id:
            ic = models.InsuranceCompany.query.get(policy.insurance_company_id)
            insurer_name = ic.name if ic else ""

        # Resolve brokerage/branch from linked Policy → Branch → Brokerage
        broker_name = policy.broker_name or ""
        branch_name = policy.broker_branch or ""
        if policy.linked_policy_id:
            linked = models.PolicyTerm.query.get(policy.linked_policy_id)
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

        scalar_context = {
            "date":           app_now().strftime("%B %d, %Y"),
            "to_insurer":     insurer_name,
            "from_broker":    broker_name,
            "from_branch":    branch_name,
            "policy_number":  policy.policy_number,
            "named_insured":  policy.insured_name,
            "effective_date": str(log_record.effective_date),
            "notes":          log_record.notes or "",
        }

        def build_extra_context(docxtpl_instance) -> dict:
            subdoc = docxtpl_instance.new_subdoc()
            for p in list(subdoc.paragraphs):
                p._element.getparent().remove(p._element)
            AutoChangeDocumentService._build_changes_content(subdoc, log_record, policy)
            return {**scalar_context, "changes_body": subdoc}

        old_document_id = log_record.change_document_id

        document = TemplateService.generate_document(
            template_id=template_rec.id,
            client_code=policy.client_customer_code,
            policy_id=policy.linked_policy_id,
            custom_values={},
            generated_by=log_record.requested_by or "System",
            extra_context_builder=build_extra_context,
        )

        log_record.change_document_id = document.id
        db.session.commit()
        log.info("Change letter generated for AutoChangeLog id=%s \u2192 Document id=%s",
                 change_log_id, document.id)

        # Regenerating replaces the letter in place — remove the previous one
        # so repeated clicks don't pile up identical duplicate Documents.
        if old_document_id and old_document_id != document.id:
            from app.utils.documents.document_service import DocumentService
            try:
                DocumentService.delete_document(old_document_id)
            except ValueError:
                pass  # already deleted/missing — nothing to clean up

    # ── Template lookup ───────────────────────────────────────────────────────

    @staticmethod
    def _find_template():
        """Return the active DocumentTemplate for policy change letters, auto-creating
        a plain system default the first time an admin hasn't uploaded one yet."""
        from app.services.documents.default_change_letter_template import ensure_default_policy_change_template
        return ensure_default_policy_change_template()

    # ── Shared changes-body builder (used by both paths) ─────────────────────

    @staticmethod
    def _build_changes_content(doc, log_record: Any, policy: Any) -> None:
        from docx.shared import Pt, Inches

        # The template's page margins are 0 (the header table/logo float to the
        # page edge via horzAnchor="page"), and the header table itself is
        # positioned at tblpX=1417 twips (~0.98in) from the page edge. All
        # generated paragraphs need this same base offset, otherwise they render
        # flush against the physical page edge instead of lining up with the
        # rest of the letter.
        BASE_INDENT = 1417 / 1440  # twips -> inches, matches header table position

        def normal(text="", bold=False, size=10.5, space_before=0,
                   space_after=4, left_indent=0):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(space_before)
            p.paragraph_format.space_after = Pt(space_after)
            p.paragraph_format.keep_together = False   # override template "Normal" keepLines
            p.paragraph_format.keep_with_next = False
            p.paragraph_format.left_indent = Inches(BASE_INDENT + left_indent)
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

        def detail_line(pairs, size=10, left_indent=0.3, space_after=1, prefix="    "):
            """One paragraph of 'Label: value' pairs (label bold), space-separated."""
            pairs = [(label, value) for label, value in pairs if value not in (None, "")]
            if not pairs:
                return None
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(space_after)
            p.paragraph_format.keep_together = False
            p.paragraph_format.keep_with_next = False
            p.paragraph_format.left_indent = Inches(BASE_INDENT + left_indent)
            if prefix:
                add_run(p, prefix, size=size)
            for i, (label, value) in enumerate(pairs):
                if i > 0:
                    add_run(p, "    ", size=size)
                add_run(p, f"{label}: ", bold=True, size=size)
                add_run(p, str(value), size=size)
            return p

        def divider():
            p = doc.add_paragraph("\u2500" * 72)
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.left_indent = Inches(BASE_INDENT)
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
                detail_line([
                    ("VIN", v.get("vin")),
                    ("Plate", v.get("plate")),
                ])
                detail_line([
                    ("Use", v["use_code"].capitalize() if v.get("use_code") else None),
                    ("Ownership", v["ownership"].capitalize() if v.get("ownership") else None),
                    ("Annual KM", (
                        f"{v['annual_km']:,}" if v.get("annual_km") is not None else None
                    )),
                    ("KM One-Way", v.get("km_one_way")),
                    ("Business KM (Annual)", (
                        f"{v['business_km']:,}" if v.get("business_km") is not None else None
                    )),
                    ("Purchase Price", f"${v['purchase_price']:,.0f}" if v.get("purchase_price") else None),
                ])
                if v.get("is_commercial"):
                    detail_line([
                        ("Use Class", f"Class {v['use_class']}" if v.get("use_class") else None),
                        ("Pleasure Use", f"{v['pleasure_pct']}%" if v.get("pleasure_pct") is not None else None),
                        ("Business Use", f"{v['business_pct']}%" if v.get("business_pct") is not None else None),
                        ("Normal Radius", f"{v['normal_radius']} km" if v.get("normal_radius") else None),
                        ("Max Radius", f"{v['max_radius']} km" if v.get("max_radius") else None),
                        ("GVW", f"{v['gvw']:,} kg" if v.get("gvw") else None),
                    ])
                if v.get("lienholder_name"):
                    lh = v["lienholder_name"]
                    if v.get("lienholder_address"): lh += f", {v['lienholder_address']}"
                    if v.get("lienholder_postal"):  lh += f"  {v['lienholder_postal']}"
                    detail_line([("Lienholder", lh)])
                if v.get("coverages"):
                    normal("    Coverages:", size=10, space_after=2, left_indent=0.3)
                    AutoChangeDocumentService._print_vehicle_coverages(doc, v)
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
                detail_line([
                    ("VIN", v.get("vin")),
                    ("Plate", v.get("plate")),
                ])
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
                    detail_line([(item["field"], f"{item['before']}  \u2192  {item['after']}")])
                for item in filtered_cov.get(veh_label, []):
                    sep = next(
                        (s for s in [" \u2014 ", " \u2013 ", " - "] if s in item["section"]),
                        " - "
                    )
                    cov_part = item["section"].split(sep, 1)[1] if sep in item["section"] else item["section"]
                    detail_line([(f"{cov_part} \u2014 {item['field']}", f"{item['before']}  \u2192  {item['after']}")])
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
                p.paragraph_format.keep_with_next = True
                AutoChangeDocumentService._print_driver_details(detail_line, d)
            for d in removed_drivers:
                p = normal(space_before=4, space_after=1, left_indent=0.3)
                add_run(p, f"REMOVED: {d['first_name']} {d['last_name']}", bold=True)
            for name, items in driver_changes.items():
                p = normal(space_before=4, space_after=1, left_indent=0.3)
                add_run(p, f"CHANGED: {name}", bold=True)
                for item in items:
                    detail_line([(item["field"], f"{item['before']}  \u2192  {item['after']}")])
            normal(space_after=4)

        divider()

    @staticmethod
    def _print_driver_details(detail_line, d: dict) -> None:
        """Emit every captured field for a newly-added driver, grouped like the
        on-screen driver card (identity, licence, insurance history, background)."""
        detail_line([
            ("DOB", d.get("date_of_birth")),
            ("Gender", d.get("gender")),
            ("Marital Status", d.get("marital_status")),
            ("Relationship", d.get("relationship")),
        ])
        detail_line([
            ("Occupation", d.get("occupation")),
            ("Retired", "Yes" if d.get("retired") else None),
        ])
        detail_line([
            ("Licence #", d.get("licence_number")),
            ("Province", d.get("licence_province")),
            ("Class", d.get("licence_class")),
            ("Role", d["role"].capitalize() if d.get("role") else None),
        ])
        detail_line([
            ("G1 Date", d.get("g1_date")),
            ("G2 Date", d.get("g2_date")),
            ("G Date", d.get("g_date")),
            ("Years Licensed", d.get("years_licensed")),
            ("Driver Training", "Yes" if d.get("drivers_training") else None),
        ])
        detail_line([
            ("Current Carrier", d.get("current_carrier")),
            ("Continuously Insured Since", d.get("continuously_insured_since")),
            ("With Current Co. Since", d.get("current_company_since")),
        ])
        for c in d.get("convictions") or []:
            detail_line([
                ("Conviction", c.get("conviction_type")),
                ("Date", c.get("date")),
                ("Severity", c.get("severity")),
            ])
        for c in d.get("claims") or []:
            detail_line([
                ("Claim", c.get("description")),
                ("Date", c.get("date")),
                ("At Fault", "Yes" if c.get("at_fault") else "No"),
            ])
        for l in d.get("lapses") or []:
            detail_line([
                ("Lapse", l.get("description")),
                ("Date", l.get("date")),
                ("Duration", f"{l['duration_months']} months" if l.get("duration_months") else None),
                ("Reinstated", l.get("reinstate_date")),
            ])
        for suspension in d.get("suspensions") or []:
            duration = suspension.get("duration_months")
            detail_line([
                ("Licence Suspension", suspension.get("description")),
                ("Date", suspension.get("date")),
                ("Duration", f"{duration} months" if duration is not None else None),
                ("Reinstated", suspension.get("reinstate_date")),
            ])
        for assignment in d.get("vehicle_assignments") or []:
            detail_line([("Vehicle", assignment["vehicle_key"]), ("Driver Role", assignment["role"])])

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
            "3. Do NOT rename or remove {{p changes_body }} — the system injects the change sections there.",
            "4. Save as .docx, upload via Document Templates, set Template Purpose = \"Policy Change Letter\".",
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

        # ── Changes body (docxtpl subdoc tag) ──────────────────────────────────
        p = doc.add_paragraph("{{p changes_body }}")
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
    def _print_vehicle_coverages(doc, v: dict) -> None:
        """Emit a complete structured coverage block, showing 'Declined' for anything not selected."""
        import json
        from docx.shared import Pt, Inches

        cov_map = {c["coverage_code"]: c for c in v.get("coverages", []) if not c.get("is_waived")}

        # Matches the BASE_INDENT offset in _build_changes_content (template has
        # 0 page margins; header table/content is positioned ~0.98in from the edge).
        BASE_INDENT = 1417 / 1440

        def _bold_line(label, detail, size, left_indent, prefix=""):
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.left_indent = Inches(BASE_INDENT + left_indent)
            if prefix:
                r = p.add_run(prefix)
                r.font.size = Pt(size)
            r = p.add_run(f"{label}: ")
            r.bold = True
            r.font.size = Pt(size)
            r = p.add_run(str(detail))
            r.font.size = Pt(size)
            return p

        def line(label, detail):
            _bold_line(label, detail, size=10, left_indent=0.5, prefix="        ")

        def ab_line(label, detail):
            _bold_line(label, detail, size=9.5, left_indent=0.7, prefix="            ")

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
                "25k_10k": "$25,000 / $10,000", "50k_20k": "$50,000 / $20,000",
            }.get(ab.get("death_benefit", "20k_10k"), ab.get("death_benefit", "")))

            ab_line("Funeral", {
                "none": "Declined", "6000": "$6,000", "8000": "$8,000",
            }.get(ab.get("funeral", "6000"), ab.get("funeral", "")))

            ab_line("Dependant Care", "$75 first + $25 additional dependant (up to $150/week)" if ab.get("dependant_care") not in (None, "none") else "Declined")
            ab_line("Indexation Benefits", "Included" if ab.get("indexation") else "Declined")
            if not any(c["coverage_code"] == "opcf48" for c in v.get("coverages", [])):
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
        if any(c["coverage_code"] == "opcf48" for c in v.get("coverages", [])):
            line("OPCF 48 \u2013 Offset Tort Deductibles", "Included" if "opcf48" in cov_map else "Declined")
        for code, label, fmt in [
            ("loss_of_use",           "Loss of Use (OPCF 20)",                      "limit"),
            ("opcf27",                "OPCF 27 \u2013 Non-Owned Auto Liability",     "limit"),
            ("opcf_44",               "OPCF 44 \u2013 Family Protection",            "limit"),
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
