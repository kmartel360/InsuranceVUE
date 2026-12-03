"""FastAPI router for Email Templates, Unified Email Delivery, Outlook .eml Export, Signatures & AI Assist."""

from __future__ import annotations

import os
import smtplib
from typing import Any

import sqlalchemy as sa
import structlog
from fastapi import Depends, Query, status
from fastapi.responses import JSONResponse, Response
from sqlalchemy.orm import Session

import models
from app.extensions import db
from app.fastapi_deps import get_current_user, get_db, require_permission
from app.routers.base import create_router
from app.schemas.email_templates import (
    AvailableVariablesEnvelope,
    EmailAdHocRenderRequest,
    EmailAiAssistRequest,
    EmailAiAssistResponse,
    EmailDeliveryCapabilitiesResponse,
    EmailExportEmlRequest,
    EmailLogExternalRequest,
    EmailLogListResponse,
    EmailMessageResponse,
    EmailSendRequest,
    EmailSignatureResponse,
    EmailSignatureUpdateRequest,
    EmailTemplateCreateRequest,
    EmailTemplateListResponse,
    EmailTemplatePreviewRequest,
    EmailTemplatePreviewResponse,
    EmailTemplateResponse,
    EmailTemplateUpdateRequest,
)
from app.services.auth.rate_limit import rate_limit
from app.services.auth.rbac import account_in_scope, apply_account_visibility
from app.services.email.email_delivery_service import (
    EmailAttachment,
    EmailDeliveryError,
    build_eml_draft,
    build_mime_message,
    build_quote_proposal_attachment,
    draft_or_polish_email,
    is_smtp_configured,
    load_authorized_documents,
    record_email_log_and_activity,
    resolve_brand_profile,
)
from app.services.gemini.social_generation_service import (
    GeminiIntegrationError,
    resolve_gemini_api_key,
)
from app.utils.core.audit import create_audit_log
from app.utils.documents.email_renderer import (
    AVAILABLE_VARIABLES,
    TEMPLATE_CATEGORIES,
    VALID_TEMPLATE_CATEGORIES,
    build_broker_context,
    build_default_signature,
    find_unresolved_variables,
    get_preview_context,
    render_branded_email_html,
    render_email_template,
)

logger = structlog.get_logger(__name__)

router = create_router(prefix="/api/email-templates", tags=["email-templates"])


def get_default_templates() -> dict[str, dict[str, str]]:
    """Default system email templates used by the reset endpoint."""
    return {
        "renewal": {
            "name": "Renewal Reminder",
            "category": "renewal",
            "subject": "Your {line_of_business} Renewal ({policy_number}) — Action Requested",
            "body": """Hi {first_name},

I hope you are doing well. I am reaching out ahead of your upcoming {line_of_business} renewal with {insurer_name} (Policy #{policy_number}), scheduled to renew on {expiry_date}.

I have been reviewing your account and would like to connect briefly to go over:
• Any changes to your household, vehicles, property, or coverage needs
• Available discounts or bundling opportunities
• Confirming your coverage limits and deductibles are still the right fit

Would a quick 10-minute call this week work for you? Simply reply to this email with a good time or give me a call directly.

Thank you for your continued trust.

Best regards,
{broker_signature}""",
        },
        "crossSellAuto": {
            "name": "Cross-Sell Auto Insurance",
            "category": "cross_sell",
            "subject": "Save by Bundling Your Auto Insurance",
            "body": """Hi {first_name},

Thank you for trusting us with your property coverage. Because you already insure your home with us, you may qualify for a multi-policy discount by bundling your auto insurance as well.

Benefits of bundling:
• Multi-policy savings on eligible home and auto policies
• One broker and single point of contact for all your coverage
• Coordinated renewal reviews so nothing slips through the cracks

I would be happy to put together a quick, no-obligation comparison quote whenever you are ready. Just reply to this email or give me a call.

Best regards,
{broker_signature}""",
        },
        "crossSellHome": {
            "name": "Cross-Sell Home Insurance",
            "category": "cross_sell",
            "subject": "Protect Your Home — Bundle Discount Opportunity",
            "body": """Hi {first_name},

Thank you for trusting us with your auto insurance. I wanted to let you know that bundling your home, condo, or tenant insurance with your auto policy can unlock multi-policy savings while keeping all of your protection under one roof.

I would be happy to prepare a no-obligation comparison tailored to your home and coverage needs. Reply to this email or give me a call if you would like to see some options.

Best regards,
{broker_signature}""",
        },
        "commercial": {
            "name": "Commercial Insurance Review",
            "category": "renewal",
            "subject": "Annual Commercial Insurance Review — {company_name}",
            "body": """Hi {first_name},

I hope business at {company_name} is going well. Ahead of your upcoming renewal ({expiry_date}), I would like to schedule a brief commercial coverage review to make sure your protection still matches your operations.

During our review we can check:
• Current coverage limits, locations, and revenue projections
• Any new equipment, vehicles, or contract requirements
• Opportunities to optimize deductibles or consolidate policies

Would Tuesday or Thursday work for a quick 15-minute call?

Best regards,
{broker_signature}""",
        },
        "referralRequest": {
            "name": "Referral Request",
            "category": "cross_sell",
            "subject": "Thank You — Know Anyone Looking for an Insurance Review?",
            "body": """Hi {first_name},

Thank you for being a valued client. My goal is always to make sure you feel well looked after and confident in your coverage.

If a friend, family member, or colleague ever mentions needing an insurance quote or second opinion, I would be grateful if you passed along my contact details — I promise to give them the same level of care and attention.

Thank you again for your trust and support!

Warm regards,
{broker_signature}""",
        },
        "quote_proposal_auto": {
            "name": "Auto Quote Proposal Cover",
            "category": "quote_proposal",
            "subject": "Your Auto Insurance Quote Proposal — {insurer_name}",
            "body": """Hi {first_name},

Thank you for the opportunity to quote your auto insurance. I have attached your quote proposal with {insurer_name} for your review.

Key details to review in the attached proposal:
• Vehicles, drivers, and usage details
• Liability, collision, and comprehensive deductibles
• Estimated term premium and payment options

Please let me know if you have any questions or would like to adjust deductibles or coverage options. Note that coverage is not bound until we confirm all underwriting details and complete the signed application.

Best regards,
{broker_signature}""",
        },
        "quote_proposal_home": {
            "name": "Home Quote Proposal Cover",
            "category": "quote_proposal",
            "subject": "Your Property Insurance Quote Proposal — {insurer_name}",
            "body": """Hi {first_name},

Thank you for the opportunity to quote your property insurance. Please find your attached quote proposal with {insurer_name}.

When reviewing the attached summary, please confirm:
• Property details, updates (roof, heating, plumbing, electrical), and occupancy
• Dwelling, contents, and liability limits
• Optional water coverages and deductibles

Reply to this email or call me whenever you would like to walk through the options. Coverage is not bound until confirmed in writing.

Best regards,
{broker_signature}""",
        },
        "policy_documents": {
            "name": "Policy Documents Attached",
            "category": "policy_servicing",
            "subject": "Your {line_of_business} Policy Documents — #{policy_number}",
            "body": """Hi {first_name},

Please find your updated {line_of_business} policy documents attached for Policy #{policy_number} with {insurer_name} (effective {start_date} to {expiry_date}).

Please review the attached documents carefully to confirm all names, addresses, coverage limits, and deductibles are accurate, and keep a copy for your records.

If anything needs to be updated or if you have any questions, just reply to this email or give me a call.

Best regards,
{broker_signature}""",
        },
        "pink_slip_delivery": {
            "name": "Auto Liability Card (Pink Slip)",
            "category": "policy_servicing",
            "subject": "Your Auto Insurance Pink Slip — Policy #{policy_number}",
            "body": """Hi {first_name},

Attached is your Motor Vehicle Liability Card (pink slip) for Policy #{policy_number} with {insurer_name}, valid from {start_date} to {expiry_date}.

Please print a copy for your glovebox or save the digital copy to your phone so you always have proof of insurance on hand.

Let me know if you need anything else!

Best regards,
{broker_signature}""",
        },
        "billing_payment_followup": {
            "name": "Billing / Payment Follow-Up",
            "category": "policy_servicing",
            "subject": "Action Needed: Billing Update for Policy #{policy_number}",
            "body": """Hi {first_name},

I am reaching out regarding a billing/payment notice on your {line_of_business} policy (#{policy_number}) with {insurer_name}.

To avoid any interruption in your coverage or late fees, please give me a call or reply to this email at your earliest convenience so we can get your payment details updated right away.

Thank you for taking care of this promptly.

Best regards,
{broker_signature}""",
        },
        "documents_needed": {
            "name": "Documents / Information Needed",
            "category": "general",
            "subject": "Quick Follow-Up: Documents Needed for Your {line_of_business} Policy",
            "body": """Hi {first_name},

To finalize your {line_of_business} file with {insurer_name}, could you please send over the following item(s) when you have a moment?

• [List required document, signed form, or photo here]

You can simply reply directly to this email with the files attached, or call me if you have any questions.

Thank you!

Best regards,
{broker_signature}""",
        },
    }


def _serialize_template(template: Any) -> dict[str, Any]:
    return {
        "id": template.id,
        "key": template.key,
        "name": template.name,
        "category": getattr(template, "category", None) or "general",
        "subject": template.subject or "",
        "body": template.body or "",
        "is_system": bool(template.is_system),
        "created_at": template.created_at.isoformat() if template.created_at else None,
        "updated_at": template.updated_at.isoformat() if template.updated_at else None,
    }


def _send_client_email(
    to_email: str,
    subject: str,
    body: str,
    *,
    cc_emails: list[str] | None = None,
    bcc_emails: list[str] | None = None,
    reply_to: str | None = None,
    from_name: str | None = None,
    html_body: str | None = None,
    attachments: list[EmailAttachment] | None = None,
) -> None:
    """Send a plain-text + escaped-HTML email (with optional attachments) via SMTP."""
    gmail_user = os.environ.get("GMAIL_USER", "").strip()
    gmail_password = os.environ.get("GMAIL_APP_PASSWORD", "").strip()

    if not gmail_user or not gmail_password:
        raise RuntimeError(
            "SMTP email delivery is not configured. Set GMAIL_USER and GMAIL_APP_PASSWORD environment variables."
        )

    display_from = f"{from_name} <{gmail_user}>" if from_name else f"InsureManager <{gmail_user}>"
    msg, recipients = build_mime_message(
        to_email=to_email,
        subject=subject,
        body=body,
        from_header=display_from,
        cc_emails=cc_emails,
        bcc_emails=bcc_emails,
        reply_to=reply_to if (reply_to and reply_to.lower() != gmail_user.lower()) else None,
        html_body=html_body,
        attachments=attachments,
        for_eml_draft=False,
    )

    smtp_host = os.environ.get("SMTP_HOST", "smtp.gmail.com").strip() or "smtp.gmail.com"
    smtp_port = int(os.environ.get("SMTP_PORT", "587") or "587")

    with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(gmail_user, gmail_password)
        server.sendmail(gmail_user, recipients, msg.as_string())


def _load_scoped_context(
    session: Session,
    actor: models.User,
    *,
    customer_code: str | None = None,
    policy_id: int | None = None,
) -> tuple[Any, Any, Any, JSONResponse | None]:
    """Load branch-scoped ``(client, policy, insurance_company)`` or return a 404 response."""
    client: Any = None
    policy: Any = None
    insurance_company: Any = None

    if customer_code:
        loaded_client = session.get(models.Account, customer_code)
        if loaded_client is None or not account_in_scope(actor, loaded_client):
            return None, None, None, JSONResponse(status_code=404, content={"error": "Account not found"})
        client = loaded_client

    if policy_id is not None:
        loaded_policy = session.get(models.PolicyRewriteQuote, policy_id)
        if loaded_policy is None:
            return None, None, None, JSONResponse(status_code=404, content={"error": "Policy not found"})
        policy_account = session.get(models.Account, loaded_policy.client_customer_code)
        if policy_account is None or not account_in_scope(actor, policy_account):
            return None, None, None, JSONResponse(status_code=404, content={"error": "Policy not found"})
        policy = loaded_policy
        if client is None:
            client = policy_account
        if loaded_policy.insurance_company_id is not None:
            insurance_company = session.get(
                models.InsuranceCompany, loaded_policy.insurance_company_id
            )

    return client, policy, insurance_company, None


def _collect_attachments(
    session: Session,
    actor: models.User,
    *,
    document_ids: list[int],
    quote_proposal: Any | None,
) -> list[EmailAttachment]:
    attachments: list[EmailAttachment] = []
    if quote_proposal is not None:
        attachments.append(build_quote_proposal_attachment(session, actor, quote_proposal))
    if document_ids:
        attachments.extend(load_authorized_documents(session, actor, document_ids))
    return attachments


@router.get("", response_model=EmailTemplateListResponse)
def list_email_templates_route(
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=100, ge=1, le=500),
    category: str | None = Query(default=None),
    _actor: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    stmt = sa.select(models.EmailTemplate)
    count_stmt = sa.select(sa.func.count()).select_from(models.EmailTemplate)

    if category and category in VALID_TEMPLATE_CATEGORIES:
        stmt = stmt.where(models.EmailTemplate.category == category)
        count_stmt = count_stmt.where(models.EmailTemplate.category == category)

    total = int(session.execute(count_stmt).scalar_one())
    rows = list(
        session.execute(
            stmt.order_by(models.EmailTemplate.is_system.desc(), models.EmailTemplate.name)
            .limit(per_page)
            .offset((page - 1) * per_page)
        )
        .scalars()
        .all()
    )
    return {
        "data": [_serialize_template(t) for t in rows],
        "total": total,
        "page": page,
        "per_page": per_page,
    }


@router.get("/available-variables", response_model=AvailableVariablesEnvelope)
def get_available_variables_route(
    _actor: models.User = Depends(require_permission("clients.read")),
) -> Any:
    return {"data": AVAILABLE_VARIABLES}


@router.get("/delivery-capabilities", response_model=EmailDeliveryCapabilitiesResponse)
def get_delivery_capabilities_route(
    actor: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    broker = build_broker_context(session, actor)
    gemini_key, _source = resolve_gemini_api_key(actor)
    return {
        "smtp_configured": is_smtp_configured(),
        "gemini_connected": bool(gemini_key),
        "broker_name": broker.get("broker_name") or "",
        "broker_email": broker.get("broker_email") or "",
        "brokerage_name": broker.get("brokerage_name") or "",
        "has_custom_signature": bool((actor.email_signature or "").strip()),
        "categories": list(TEMPLATE_CATEGORIES),
    }


@router.get("/signature", response_model=EmailSignatureResponse)
def get_email_signature_route(
    actor: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    broker = build_broker_context(session, actor)
    default_sig = build_default_signature(broker)
    custom_sig = (actor.email_signature or "").strip()
    return {
        "signature": custom_sig or default_sig,
        "is_custom": bool(custom_sig),
        "default_signature": default_sig,
        "broker_name": broker.get("broker_name") or "",
        "broker_email": broker.get("broker_email") or "",
    }


@router.put("/signature", response_model=EmailSignatureResponse)
def update_email_signature_route(
    payload: EmailSignatureUpdateRequest,
    actor: models.User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Any:
    cleaned = (payload.signature or "").strip()
    actor.email_signature = cleaned or None
    create_audit_log(
        db,
        operation="update",
        entity_type="user_email_signature",
        entity_id=str(actor.id),
        changes={"has_custom_signature": bool(cleaned)},
        note="Updated personal email signature.",
    )
    session.commit()
    broker = build_broker_context(session, actor)
    default_sig = build_default_signature(broker)
    return {
        "signature": cleaned or default_sig,
        "is_custom": bool(cleaned),
        "default_signature": default_sig,
        "broker_name": broker.get("broker_name") or "",
        "broker_email": broker.get("broker_email") or "",
    }


@router.post("/render-ad-hoc", response_model=EmailTemplatePreviewResponse)
def render_ad_hoc_email_route(
    payload: EmailAdHocRenderRequest,
    actor: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    client, policy, insurance_company, err = _load_scoped_context(
        session, actor, customer_code=payload.customer_code, policy_id=payload.policy_id
    )
    if err is not None:
        return err

    broker = build_broker_context(session, actor)
    extra_context = dict(payload.extra_context or {})
    using_sample = False

    if payload.use_sample_data and not (client or policy or insurance_company):
        sample = get_preview_context(broker=broker)
        client = sample["client"]
        policy = sample["policy"]
        insurance_company = sample["insurance_company"]
        merged_extra = dict(sample["extra_context"])
        merged_extra.update(extra_context)
        extra_context = merged_extra
        using_sample = True

    rendered_subject = render_email_template(
        payload.subject,
        client,
        policy,
        insurance_company,
        broker=broker,
        extra_context=extra_context,
        session=session if not using_sample else None,
    )
    rendered_body = render_email_template(
        payload.body,
        client,
        policy,
        insurance_company,
        broker=broker,
        extra_context=extra_context,
        session=session if not using_sample else None,
    )
    brand = resolve_brand_profile(session, actor)
    html_body = render_branded_email_html(
        rendered_subject,
        rendered_body,
        brand=brand,
        broker=broker,
        use_branded_wrapper=payload.use_branded_html,
    )
    unresolved = find_unresolved_variables(rendered_subject, rendered_body)
    return {
        "subject": rendered_subject,
        "body": rendered_body,
        "html_body": html_body,
        "unresolved_variables": unresolved,
        "using_sample_data": using_sample,
    }


@router.post(
    "/send",
    response_model=EmailMessageResponse,
    dependencies=[Depends(rate_limit("email_templates.send", limits=((20, 60), (100, 3600))))],
)
def send_email_route(
    payload: EmailSendRequest,
    actor: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    client, policy, _insurer, err = _load_scoped_context(
        session, actor, customer_code=payload.customer_code, policy_id=payload.policy_id
    )
    if err is not None:
        return err
    if client is not None and client.is_prospect and client.do_not_solicit:
        return JSONResponse(
            status_code=403,
            content={
                "error": "This prospect is marked Do Not Solicit (CASL). Outreach emails are blocked."
            },
        )

    try:
        attachments = _collect_attachments(
            session,
            actor,
            document_ids=payload.document_ids,
            quote_proposal=payload.quote_proposal,
        )
    except EmailDeliveryError as exc:
        return JSONResponse(status_code=exc.status_code, content={"error": str(exc)})

    broker = build_broker_context(session, actor)
    brand = resolve_brand_profile(session, actor)
    html_body = render_branded_email_html(
        payload.subject,
        payload.body,
        brand=brand,
        broker=broker,
        use_branded_wrapper=payload.use_branded_html,
    )

    try:
        _send_client_email(
            payload.to_email,
            payload.subject,
            payload.body,
            cc_emails=payload.cc_emails,
            bcc_emails=payload.bcc_emails,
            reply_to=broker.get("broker_email") or None,
            from_name=broker.get("broker_name") or broker.get("brokerage_name") or None,
            html_body=html_body,
            attachments=attachments,
        )
    except RuntimeError:
        return JSONResponse(status_code=503, content={"error": "Email delivery is not configured"})
    except smtplib.SMTPException:
        logger.exception("email_template.send.smtp_error", actor_id=actor.id)
        return JSONResponse(
            status_code=502,
            content={"error": "Failed to send email"},
        )
    except Exception:
        logger.exception("email_template.send.failed", actor_id=actor.id)
        return JSONResponse(
            status_code=500,
            content={"error": "Unexpected error while sending email"},
        )

    effective_customer_code = (
        payload.customer_code or (client.customer_code if client is not None else None)
    )
    email_log, activity = record_email_log_and_activity(
        session,
        actor,
        delivery_method="smtp",
        to_email=payload.to_email,
        cc_emails=payload.cc_emails,
        bcc_emails=payload.bcc_emails,
        subject=payload.subject,
        body=payload.body,
        customer_code=effective_customer_code,
        policy_id=policy.id if policy is not None else payload.policy_id,
        template_key=payload.template_key,
        attachments=attachments,
        status_value="sent",
        log_activity=payload.log_activity,
    )

    create_audit_log(
        db,
        operation="create",
        entity_type="client_email",
        entity_id=effective_customer_code or payload.to_email,
        changes={
            "to_email": payload.to_email,
            "subject": payload.subject,
            "attachment_count": len(attachments),
            "delivery_method": "smtp",
        },
        note="Client email sent.",
    )
    session.commit()
    logger.info(
        "email_template.sent",
        actor_id=actor.id,
        customer_code=effective_customer_code,
        email_log_id=email_log.id,
        attachment_count=len(attachments),
    )
    return {
        "message": f"Email sent to {payload.to_email}",
        "email_log_id": email_log.id,
        "activity_id": activity.id if activity is not None else None,
    }


@router.post("/export-eml")
def export_eml_draft_route(
    payload: EmailExportEmlRequest,
    actor: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    client, policy, _insurer, err = _load_scoped_context(
        session, actor, customer_code=payload.customer_code, policy_id=payload.policy_id
    )
    if err is not None:
        return err
    if client is not None and client.is_prospect and client.do_not_solicit:
        return JSONResponse(
            status_code=403,
            content={
                "error": "This prospect is marked Do Not Solicit (CASL). Outreach emails are blocked."
            },
        )

    try:
        attachments = _collect_attachments(
            session,
            actor,
            document_ids=payload.document_ids,
            quote_proposal=payload.quote_proposal,
        )
    except EmailDeliveryError as exc:
        return JSONResponse(status_code=exc.status_code, content={"error": str(exc)})

    eml_bytes, filename = build_eml_draft(
        session=session,
        actor=actor,
        to_email=payload.to_email,
        subject=payload.subject,
        body=payload.body,
        cc_emails=payload.cc_emails,
        bcc_emails=payload.bcc_emails,
        attachments=attachments,
        use_branded_html=payload.use_branded_html,
    )

    effective_customer_code = (
        payload.customer_code or (client.customer_code if client is not None else None)
    )
    if payload.log_activity:
        record_email_log_and_activity(
            session,
            actor,
            delivery_method="outlook_eml",
            to_email=payload.to_email or "(draft)",
            cc_emails=payload.cc_emails,
            bcc_emails=payload.bcc_emails,
            subject=payload.subject,
            body=payload.body,
            customer_code=effective_customer_code,
            policy_id=policy.id if policy is not None else payload.policy_id,
            template_key=payload.template_key,
            attachments=attachments,
            status_value="exported",
            log_activity=True,
        )
        session.commit()

    return Response(
        content=eml_bytes,
        media_type="message/rfc822",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.post("/log-external", response_model=EmailMessageResponse)
def log_external_email_route(
    payload: EmailLogExternalRequest,
    actor: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    client, policy, _insurer, err = _load_scoped_context(
        session, actor, customer_code=payload.customer_code, policy_id=payload.policy_id
    )
    if err is not None:
        return err
    if client is not None and client.is_prospect and client.do_not_solicit:
        return JSONResponse(
            status_code=403,
            content={
                "error": "This prospect is marked Do Not Solicit (CASL). Outreach emails are blocked."
            },
        )

    effective_customer_code = (
        payload.customer_code or (client.customer_code if client is not None else None)
    )
    email_log, activity = record_email_log_and_activity(
        session,
        actor,
        delivery_method=payload.delivery_method,
        to_email=payload.to_email or "(external)",
        cc_emails=payload.cc_emails,
        bcc_emails=payload.bcc_emails,
        subject=payload.subject,
        body=payload.body,
        customer_code=effective_customer_code,
        policy_id=policy.id if policy is not None else payload.policy_id,
        template_key=payload.template_key,
        attachments=payload.attachments,
        status_value="logged",
        log_activity=payload.log_activity,
    )
    create_audit_log(
        db,
        operation="create",
        entity_type="client_email",
        entity_id=effective_customer_code or payload.to_email or str(email_log.id),
        changes={
            "to_email": payload.to_email,
            "subject": payload.subject,
            "delivery_method": payload.delivery_method,
        },
        note=f"External email logged ({payload.delivery_method}).",
    )
    session.commit()
    return {
        "message": "Email logged to history",
        "email_log_id": email_log.id,
        "activity_id": activity.id if activity is not None else None,
    }


@router.get("/history", response_model=EmailLogListResponse)
def list_email_history_route(
    customer_code: str | None = Query(default=None),
    policy_id: int | None = Query(default=None, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    actor: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    if customer_code:
        account = session.get(models.Account, customer_code)
        if account is None or not account_in_scope(actor, account):
            return JSONResponse(status_code=404, content={"error": "Account not found"})

    stmt = sa.select(models.EmailLog)
    if customer_code:
        stmt = stmt.where(models.EmailLog.customer_code == customer_code)
    else:
        # Restrict non-admin users to their own logs or logs belonging to visible accounts.
        visible_codes = apply_account_visibility(
            sa.select(models.Account.customer_code), actor
        )
        stmt = stmt.where(
            sa.or_(
                models.EmailLog.user_id == actor.id,
                models.EmailLog.customer_code.in_(visible_codes),
            )
        )
    if policy_id is not None:
        stmt = stmt.where(models.EmailLog.policy_id == policy_id)

    rows = list(
        session.execute(
            stmt.order_by(models.EmailLog.created_at.desc(), models.EmailLog.id.desc()).limit(limit)
        )
        .scalars()
        .all()
    )
    return {"data": [row.to_dict() for row in rows], "total": len(rows)}


@router.post(
    "/ai-assist",
    response_model=EmailAiAssistResponse,
    dependencies=[Depends(rate_limit("email_templates.ai_assist", limits=((15, 60), (60, 3600))))],
)
def email_ai_assist_route(
    payload: EmailAiAssistRequest,
    actor: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    client, policy, insurance_company, err = _load_scoped_context(
        session, actor, customer_code=payload.customer_code, policy_id=payload.policy_id
    )
    if err is not None:
        return err

    context_bits: list[str] = []
    if client is not None:
        context_bits.append(f"Client: {client.name} ({client.customer_type or 'personal'})")
    if policy is not None:
        if getattr(policy, "policy_number", None):
            context_bits.append(f"Policy #: {policy.policy_number}")
        if getattr(policy, "expiry_date", None):
            context_bits.append(f"Expiry Date: {policy.expiry_date}")
    if insurance_company is not None and getattr(insurance_company, "name", None):
        context_bits.append(f"Insurer: {insurance_company.name}")

    try:
        result = draft_or_polish_email(
            actor,
            mode=payload.mode,
            instruction=payload.instruction,
            subject=payload.subject,
            body=payload.body,
            category=payload.category,
            tone=payload.tone,
            context_summary="; ".join(context_bits),
            preserve_variables=payload.preserve_variables,
        )
    except GeminiIntegrationError as exc:
        return JSONResponse(status_code=exc.status_code, content={"error": str(exc)})

    return result


@router.get("/{key}", response_model=EmailTemplateResponse)
def get_email_template_route(
    key: str,
    _actor: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    template = session.execute(
        sa.select(models.EmailTemplate).where(models.EmailTemplate.key == key)
    ).scalar_one_or_none()
    if template is None:
        return JSONResponse(status_code=404, content={"error": "Template not found"})
    return _serialize_template(template)


@router.post("", response_model=EmailTemplateResponse, status_code=status.HTTP_201_CREATED)
def create_email_template_route(
    payload: EmailTemplateCreateRequest,
    actor: models.User = Depends(require_permission("settings.manage")),
    session: Session = Depends(get_db),
) -> Any:
    existing = session.execute(
        sa.select(models.EmailTemplate).where(models.EmailTemplate.key == payload.key)
    ).scalar_one_or_none()
    if existing is not None:
        return JSONResponse(
            status_code=400,
            content={"error": "A template with this key already exists"},
        )

    template: Any = models.EmailTemplate()
    template.key = payload.key
    template.name = payload.name
    template.category = payload.category
    template.subject = payload.subject
    template.body = payload.body
    template.is_system = False
    session.add(template)
    session.flush()
    create_audit_log(
        db,
        operation="create",
        entity_type="email_template",
        entity_id=template.key,
        changes={"name": template.name, "category": template.category},
        note="Email template created.",
    )
    session.commit()
    logger.info("email_template.created", key=template.key, actor_id=actor.id)
    return _serialize_template(template)


@router.put("/{key}", response_model=EmailTemplateResponse)
def update_email_template_route(
    key: str,
    payload: EmailTemplateUpdateRequest,
    actor: models.User = Depends(require_permission("settings.manage")),
    session: Session = Depends(get_db),
) -> Any:
    template = session.execute(
        sa.select(models.EmailTemplate).where(models.EmailTemplate.key == key)
    ).scalar_one_or_none()
    if template is None:
        return JSONResponse(status_code=404, content={"error": "Template not found"})

    changed: list[str] = []
    if payload.name is not None and payload.name != template.name:
        template.name = payload.name
        changed.append("name")
    if payload.category is not None and payload.category != template.category:
        template.category = payload.category
        changed.append("category")
    if payload.subject is not None and payload.subject != template.subject:
        template.subject = payload.subject
        changed.append("subject")
    if payload.body is not None and payload.body != template.body:
        template.body = payload.body
        changed.append("body")

    create_audit_log(
        db,
        operation="update",
        entity_type="email_template",
        entity_id=template.key,
        changes={"changed_fields": changed},
        note="Email template updated.",
    )
    session.commit()
    logger.info("email_template.updated", key=template.key, actor_id=actor.id)
    return _serialize_template(template)


@router.delete("/{key}", response_model=EmailMessageResponse)
def delete_email_template_route(
    key: str,
    actor: models.User = Depends(require_permission("settings.manage")),
    session: Session = Depends(get_db),
) -> Any:
    template = session.execute(
        sa.select(models.EmailTemplate).where(models.EmailTemplate.key == key)
    ).scalar_one_or_none()
    if template is None:
        return JSONResponse(status_code=404, content={"error": "Template not found"})
    if template.is_system:
        return JSONResponse(status_code=403, content={"error": "Cannot delete system templates"})

    create_audit_log(
        db,
        operation="delete",
        entity_type="email_template",
        entity_id=template.key,
        changes={"name": template.name},
        note="Email template deleted.",
    )
    session.delete(template)
    session.commit()
    logger.info("email_template.deleted", key=key, actor_id=actor.id)
    return {"message": "Template deleted successfully"}


@router.post("/{key}/reset", response_model=EmailTemplateResponse)
def reset_email_template_route(
    key: str,
    actor: models.User = Depends(require_permission("settings.manage")),
    session: Session = Depends(get_db),
) -> Any:
    template = session.execute(
        sa.select(models.EmailTemplate).where(models.EmailTemplate.key == key)
    ).scalar_one_or_none()
    if template is None:
        return JSONResponse(status_code=404, content={"error": "Template not found"})
    if not template.is_system:
        return JSONResponse(status_code=400, content={"error": "Only system templates can be reset"})

    defaults = get_default_templates()
    if key not in defaults:
        return JSONResponse(status_code=404, content={"error": "No default template found"})

    default = defaults[key]
    template.name = default["name"]
    template.category = default.get("category", "general")
    template.subject = default["subject"]
    template.body = default["body"]
    create_audit_log(
        db,
        operation="update",
        entity_type="email_template",
        entity_id=template.key,
        changes={"reset_to_default": True},
        note="System email template reset to defaults.",
    )
    session.commit()
    logger.info("email_template.reset", key=template.key, actor_id=actor.id)
    return _serialize_template(template)


@router.post("/{key}/preview", response_model=EmailTemplatePreviewResponse)
def preview_email_template_route(
    key: str,
    payload: EmailTemplatePreviewRequest | None = None,
    actor: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    template = session.execute(
        sa.select(models.EmailTemplate).where(models.EmailTemplate.key == key)
    ).scalar_one_or_none()
    if template is None:
        return JSONResponse(status_code=404, content={"error": "Template not found"})

    body = payload or EmailTemplatePreviewRequest()
    client, policy, insurance_company, err = _load_scoped_context(
        session, actor, customer_code=body.customer_code, policy_id=body.policy_id
    )
    if err is not None:
        return err

    broker = build_broker_context(session, actor)
    extra_context = dict(body.extra_context or {})
    using_sample = False

    if body.use_sample_data and not (client or policy or insurance_company):
        sample = get_preview_context(broker=broker)
        client = sample["client"]
        policy = sample["policy"]
        insurance_company = sample["insurance_company"]
        merged_extra = dict(sample["extra_context"])
        merged_extra.update(extra_context)
        extra_context = merged_extra
        using_sample = True

    rendered_subject = render_email_template(
        template.subject,
        client,
        policy,
        insurance_company,
        broker=broker,
        extra_context=extra_context,
        session=session if not using_sample else None,
    )
    rendered_body = render_email_template(
        template.body,
        client,
        policy,
        insurance_company,
        broker=broker,
        extra_context=extra_context,
        session=session if not using_sample else None,
    )
    brand = resolve_brand_profile(session, actor)
    html_body = render_branded_email_html(
        rendered_subject,
        rendered_body,
        brand=brand,
        broker=broker,
        use_branded_wrapper=body.use_branded_html,
    )
    unresolved = find_unresolved_variables(rendered_subject, rendered_body)

    return {
        "subject": rendered_subject,
        "body": rendered_body,
        "html_body": html_body,
        "unresolved_variables": unresolved,
        "using_sample_data": using_sample,
    }
