"""Automatic change-letter generation when a policy change is issued."""

import logging
from time import monotonic

import sqlalchemy as sa

import models
from app.extensions import db
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.services.policy.rewrite_documents import service
from app.services.policy.rewrite_documents.context import build_document_context

logger = logging.getLogger(__name__)

# Generation runs inside the issue request. One Word conversion can take 60 seconds and the
# server stops a request after 120, so no new letter starts once this much time has passed.
TIME_BUDGET_SECONDS = 45
GENERIC_FAILURE = "The document could not be generated."


def _specificity(template):
    if template.form_id is not None:
        return 4 if template.line_of_business_id is not None else 3
    if template.line_of_business_id is not None:
        return 2
    return 1 if template.contract_type is not None else 0


def _most_specific_templates(quote, revision):
    context = build_document_context(quote, revision)
    candidates = service.list_templates(
        purpose="change_letter",
        contract_type=context["contract_type"],
        form_id=context["form_id"],
        form_version=context["form_version"],
        line_of_business_id=quote.line_of_business_id,
    )
    if not candidates:
        return []
    best = max(_specificity(template) for template in candidates)
    # Plain values, because a failed letter rolls the session back and expires ORM objects.
    return [
        {
            "template_id": template.id,
            "name": template.name,
            "needs_inputs": template.selection_type != "policy"
            or any(field.get("required") for field in template.input_fields or []),
        }
        for template in candidates
        if _specificity(template) == best
    ]


def _entry(template, **extra):
    template = template or {}
    return {"template_id": template.get("template_id"), "name": template.get("name"), **extra}


def _record_failure(result, quote_id, change_id, template, error):
    db.session.rollback()
    message = str(error) if isinstance(error, PolicyRewriteQuoteError) else GENERIC_FAILURE
    entry = _entry(template, message=message)
    # Identifiers and the exception type only: never values, messages or tracebacks.
    logger.error(
        "Automatic change letter failed (quote_id=%s, change_id=%s, template_id=%s, error_type=%s)",
        quote_id, change_id, entry["template_id"], type(error).__name__,
    )
    result["failed"].append(entry)


def generate_change_letters(quote, change):
    """Generate the change letters that apply to a change that has just been issued.

    The change is already committed, so this never raises: whatever goes wrong is reported
    in the result and the letter can still be generated from the policy's Documents.
    A letter is chosen from the most specific scope that has an active template (line of
    business, then contract type, then all policies); every template at that scope is used.
    Templates that need one-off details are skipped because nobody is present to enter them.
    """
    result = {"generated": [], "skipped": [], "failed": []}
    quote_id = change_id = None
    try:
        quote_id, change_id = quote.id, change.id
        revision = db.session.execute(
            sa.select(models.PolicyRewriteRevision)
            .where(
                models.PolicyRewriteRevision.quote_id == quote_id,
                models.PolicyRewriteRevision.change_id == change_id,
                models.PolicyRewriteRevision.revision_type == "change_issue",
            )
            .order_by(models.PolicyRewriteRevision.id.desc())
        ).scalars().first()
        if revision is None:
            raise LookupError("The issued change revision was not found.")
        started = monotonic()
        for template in _most_specific_templates(quote, revision):
            elapsed = monotonic() - started
            if template["needs_inputs"]:
                result["skipped"].append(_entry(template, reason="requires_inputs"))
            elif elapsed > TIME_BUDGET_SECONDS:
                result["skipped"].append(_entry(template, reason="time_limit"))
            else:
                try:
                    remaining_timeout = max(5, int(TIME_BUDGET_SECONDS - elapsed))
                    document = service.generate_document(
                        quote,
                        template["template_id"],
                        revision=revision,
                        inputs={},
                        automatic=True,
                        render_timeout=remaining_timeout,
                    )
                    result["generated"].append(_entry(template, document_id=document.id))
                except Exception as error:
                    _record_failure(result, quote_id, change_id, template, error)
    except Exception as error:
        _record_failure(result, quote_id, change_id, None, error)
    return result
