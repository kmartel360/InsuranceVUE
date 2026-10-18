"""
HomeChangeDocumentService — generates a formatted policy change request letter.

Mirrors AutoChangeDocumentService exactly: thin wrapper around
TemplateService.generate_document(), resolving the same shared, LOB-agnostic
DocumentTemplate (template_purpose='policy_change_letter'), building the
letterhead scalars + a docxtpl subdoc for the dynamic "what changed" content
(inserted at a {{p changes_body }} tag). Home has a single flat HomePolicyDetail
row (no vehicle/driver child collections), so the changes body is simpler —
just scalar field changes + endorsement add/remove/change.
"""
import logging
from typing import Any

from app.utils.core.settings_service import app_now

log = logging.getLogger(__name__)

TEMPLATE_PURPOSE = "policy_change_letter"
POLICY_CHANGE_CATEGORY_ID = 18  # document_category id 18 = "POLICY CHANGE"


class HomeChangeDocumentService:

    # ── Public entry point ────────────────────────────────────────────────────

    @staticmethod
    def generate(change_log_id: int) -> None:
        from app.extensions import db
        from app.utils.documents.template_service import TemplateService
        import models

        log_record = models.HomePolicyChangeLog.query.get(change_log_id)
        if not log_record:
            log.error("HomePolicyChangeLog id=%s not found", change_log_id)
            return

        policy = models.HomePolicy.query.get(log_record.home_policy_id)
        if not policy:
            log.error("HomePolicy id=%s not found for change log %s",
                      log_record.home_policy_id, change_log_id)
            return

        template_rec = HomeChangeDocumentService._find_template()

        # Resolve insurer name: HomePolicy field → InsuranceCompany → linked Policy's insurer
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
            HomeChangeDocumentService._build_changes_content(subdoc, log_record)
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
        log.info("Change letter generated for HomePolicyChangeLog id=%s \u2192 Document id=%s",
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
        a plain system default the first time an admin hasn't uploaded one yet.
        Shared/LOB-agnostic template — same one AutoChangeDocumentService uses."""
        from app.services.documents.default_change_letter_template import ensure_default_policy_change_template
        return ensure_default_policy_change_template()

    # ── Shared changes-body builder ───────────────────────────────────────────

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

        def add_run(p, text, bold=False, size=10.5):
            r = p.add_run(text)
            r.bold = bold
            r.font.size = Pt(size)
            return r

        def detail_line(pairs, size=10, left_indent=0.3, space_after=1, prefix="    "):
            pairs = [(label, value) for label, value in pairs if value not in (None, "")]
            if not pairs:
                return None
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(space_after)
            p.paragraph_format.keep_together = False
            p.paragraph_format.keep_with_next = False
            if left_indent:
                p.paragraph_format.left_indent = Inches(left_indent)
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
            for r in p.runs:
                r.font.size = Pt(9)

        def section_header(title):
            p = normal(title, bold=True, size=11, space_before=8, space_after=3)
            p.paragraph_format.keep_with_next = True
            return p

        summary = log_record.change_summary or []

        field_changes = [item for item in summary if not item["field"].startswith("Endorsement:")]
        endorsement_changes = [item for item in summary if item["field"].startswith("Endorsement:")]

        if field_changes:
            section_header("COVERAGE CHANGES")
            for item in field_changes:
                detail_line([(item["field"], f"{item['before']}  \u2192  {item['after']}")])
            normal(space_after=4)

        if endorsement_changes:
            section_header("ENDORSEMENT CHANGES")
            for item in endorsement_changes:
                label = item["field"][len("Endorsement: "):]
                detail_line([(label, f"{item['before']}  \u2192  {item['after']}")])
            normal(space_after=4)

        if not field_changes and not endorsement_changes:
            normal("No tracked changes.")

        divider()

    # ── Starter template builder ──────────────────────────────────────────────

    @staticmethod
    def build_starter_template() -> bytes:
        """Return bytes of a starter .docx template for the brokerage to customise.
        Identical shape to AutoChangeDocumentService.build_starter_template()."""
        from app.services.auto_policy.change_doc_service import AutoChangeDocumentService
        return AutoChangeDocumentService.build_starter_template()
