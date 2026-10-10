"""
CommercialCoverageChangeDocumentService — generates a formatted coverage change request letter.

Thin wrapper around TemplateService.generate_document(): reuses the same shared,
LOB-agnostic DocumentTemplate (template_purpose='policy_change_letter') that
AutoChangeDocumentService uses, builds the letterhead scalars + a docxtpl subdoc
for the dynamic "what changed" content (inserted at a {{p changes_body }} tag),
and delegates storage/PDF conversion/Document record/audit-log creation to
TemplateService — same as every other template-based document in the system.
"""
import logging
from datetime import datetime
from typing import Any

log = logging.getLogger(__name__)

TEMPLATE_PURPOSE = "policy_change_letter"
POLICY_CHANGE_CATEGORY_ID = 18  # document_category id 18 = "POLICY CHANGE"

LOCATION_LABEL_FIELD = "address_line1"


class CommercialCoverageChangeDocumentService:

    # ── Public entry point ────────────────────────────────────────────────────

    @staticmethod
    def generate(change_log_id: int) -> None:
        from app.extensions import db
        from app.utils.documents.template_service import TemplateService
        import models

        log_record = models.CommercialCoverageChangeLog.query.get(change_log_id)
        if not log_record:
            log.error("CommercialCoverageChangeLog id=%s not found", change_log_id)
            return

        coverage = models.CommercialPolicyCoverage.query.get(log_record.coverage_id)
        if not coverage:
            log.error("CommercialPolicyCoverage id=%s not found for change log %s",
                      log_record.coverage_id, change_log_id)
            return

        template_rec = CommercialCoverageChangeDocumentService._find_template()
        if not template_rec:
            raise ValueError(
                "No active document template is configured with "
                f"Template Purpose = '{TEMPLATE_PURPOSE}'. Upload one in "
                "Admin \u2192 Document Templates (the Auto change-letter starter "
                "template works here too) and set its Template Purpose accordingly."
            )

        # Resolve insurer name: coverage FK → linked Policy's insurer
        insurer_name = coverage.insurance_company_rel.name if coverage.insurance_company_rel else ""
        policy = models.Policy.query.get(coverage.policy_id) if coverage.policy_id else None
        if not insurer_name and policy and policy.insurance_company_rel:
            insurer_name = policy.insurance_company_rel.name or ""

        # Resolve brokerage/branch from linked Policy → Branch → Brokerage
        broker_name = ""
        branch_name = ""
        if policy and policy.branch_id:
            branch = models.Branch.query.get(policy.branch_id)
            if branch:
                branch_name = branch.name or ""
                if branch.brokerage_id:
                    brokerage = models.Brokerage.query.get(branch.brokerage_id)
                    broker_name = brokerage.name if brokerage else ""

        # Resolve named insured from the account behind the coverage/policy
        named_insured = ""
        client_code = coverage.client_customer_code or (policy.client_customer_code if policy else None)
        if client_code:
            account = models.Account.query.get(client_code)
            named_insured = account.name if account else ""

        scalar_context = {
            "date":           datetime.now().strftime("%B %d, %Y"),
            "to_insurer":     insurer_name,
            "from_broker":    broker_name,
            "from_branch":    branch_name,
            "policy_number":  policy.policy_number if policy else "",
            "named_insured":  named_insured,
            "effective_date": str(log_record.effective_date),
            "notes":          log_record.notes or "",
        }

        def build_extra_context(docxtpl_instance) -> dict:
            subdoc = docxtpl_instance.new_subdoc()
            for p in list(subdoc.paragraphs):
                p._element.getparent().remove(p._element)
            CommercialCoverageChangeDocumentService._build_changes_content(subdoc, log_record)
            return {**scalar_context, "changes_body": subdoc}

        document = TemplateService.generate_document(
            template_id=template_rec.id,
            client_code=client_code,
            policy_id=coverage.policy_id,
            custom_values={},
            generated_by=log_record.requested_by or "System",
            extra_context_builder=build_extra_context,
        )

        log_record.change_document_id = document.id
        db.session.commit()
        log.info("Change letter generated for CommercialCoverageChangeLog id=%s \u2192 Document id=%s",
                 change_log_id, document.id)

    # ── Template lookup ───────────────────────────────────────────────────────

    @staticmethod
    def _find_template():
        """Return the active DocumentTemplate registered for policy change letters."""
        import models
        return (
            models.DocumentTemplate.query
            .filter(
                models.DocumentTemplate.is_active == True,  # noqa: E712
                models.DocumentTemplate.template_purpose == TEMPLATE_PURPOSE,
            )
            .order_by(models.DocumentTemplate.id.desc())
            .first()
        )

    # ── Changes-body builder ─────────────────────────────────────────────────

    @staticmethod
    def _build_changes_content(doc, log_record: Any) -> None:
        from docx.shared import Pt, Inches

        def normal(text="", bold=False, size=10.5, space_before=0,
                   space_after=4, left_indent=0):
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

        def section_header(title):
            p = normal(title, bold=True, size=11, space_before=8, space_after=3)
            p.paragraph_format.keep_with_next = True
            return p

        def divider():
            p = doc.add_paragraph("\u2500" * 72)
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(4)
            for r in p.runs:
                r.font.size = Pt(9)

        summary = log_record.change_summary or []

        # Partition the flat diff list: location add/remove status rows, location
        # field changes, business profile changes, everything else (coverage categories).
        location_added, location_removed = [], []
        location_field_changes: dict = {}
        profile_changes: list = []
        category_changes: dict = {}

        for item in summary:
            section, field = item["section"], item["field"]
            if field == "Status" and item["after"] == "Added":
                location_added.append(section)
            elif field == "Status" and item["after"] == "Removed":
                location_removed.append(section)
            elif section == "Business Profile":
                profile_changes.append(item)
            elif section in (
                "Liability", "Automobile Liability", "Multi Peril", "Business Interruption",
                "Equipment Breakdown", "Crime", "Cyber", "Legal", "Additional", "Custom",
            ):
                category_changes.setdefault(section, []).append(item)
            else:
                # Any other section label is a location (its free-text address/name)
                location_field_changes.setdefault(section, []).append(item)

        # ── Locations added / removed ─────────────────────────────────────────
        if location_added:
            section_header("LOCATIONS ADDED")
            for label in location_added:
                normal(label, bold=True, space_before=2, space_after=1, left_indent=0.3)
            normal(space_after=4)

        if location_removed:
            section_header("LOCATIONS REMOVED")
            for label in location_removed:
                normal(label, bold=True, space_before=2, space_after=1, left_indent=0.3)
            normal(space_after=4)

        # ── Location field changes ────────────────────────────────────────────
        if location_field_changes:
            section_header("LOCATION CHANGES")
            for label, items in location_field_changes.items():
                p = normal(space_before=4, space_after=2, left_indent=0.3)
                r = p.add_run(label)
                r.bold = True
                r.font.size = Pt(10.5)
                for item in items:
                    normal(f"    {item['field']}:  {item['before']}  \u2192  {item['after']}",
                           size=10, space_after=1, left_indent=0.3)
            normal(space_after=4)

        # ── Business profile changes ──────────────────────────────────────────
        if profile_changes:
            section_header("BUSINESS PROFILE CHANGES")
            for item in profile_changes:
                normal(f"{item['field']}:  {item['before']}  \u2192  {item['after']}",
                       size=10, space_after=1, left_indent=0.3)
            normal(space_after=4)

        # ── Coverage category changes ─────────────────────────────────────────
        if category_changes:
            section_header("COVERAGE CHANGES")
            for cat_label, items in category_changes.items():
                p = normal(space_before=4, space_after=2, left_indent=0.3)
                r = p.add_run(cat_label)
                r.bold = True
                r.font.size = Pt(10.5)
                for item in items:
                    normal(f"    {item['field']}:  {item['before']}  \u2192  {item['after']}",
                           size=10, space_after=1, left_indent=0.3)
            normal(space_after=4)

        divider()
