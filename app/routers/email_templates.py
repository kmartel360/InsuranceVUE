"""FastAPI router for Email Templates & Client Email Delivery (Track C, Slice C1).

Replaces ``app/api/email_template.py`` with native FastAPI routes, Pydantic v2
validation, IAM RBAC (``settings.manage`` for template mutations, ``clients.read`` /
``clients.write`` for previews & email delivery), branch/account scoping on
``preview``, HTML-escaped SMTP email rendering, structlog, and AuditLog.
"""

from __future__ import annotations

import html
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any

import sqlalchemy as sa
import structlog
from fastapi import Depends, Query, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

import models
from app.extensions import db
from app.fastapi_deps import get_db, require_permission
from app.routers.base import create_router
from app.schemas.email_templates import (
    AvailableVariablesEnvelope,
    EmailMessageResponse,
    EmailSendRequest,
    EmailTemplateCreateRequest,
    EmailTemplateListResponse,
    EmailTemplatePreviewRequest,
    EmailTemplatePreviewResponse,
    EmailTemplateResponse,
    EmailTemplateUpdateRequest,
)
from app.services.auth.rate_limit import rate_limit
from app.services.auth.rbac import account_in_scope
from app.utils.core.audit import create_audit_log
from app.utils.documents.email_renderer import get_preview_context, render_email_template

logger = structlog.get_logger(__name__)

router = create_router(prefix="/api/email-templates", tags=["email-templates"])

_FIELD_DESCRIPTIONS: dict[str, str] = {
    "customer_code": "Client customer code (6 digits)",
    "customer_type": "Client type (personal or commercial)",
    "name": "Full name",
    "first_name": "First name",
    "last_name": "Last name",
    "first_name_2": "Second person first name (spouse)",
    "last_name_2": "Second person last name (spouse)",
    "company_name": "Company name (for commercial clients)",
    "contact": "Contact person",
    "phone": "Phone number",
    "email": "Email address",
    "address": "Full address",
    "address1": "Address line 1",
    "address2": "Address line 2",
    "city": "City",
    "province": "Province/State",
    "postal_code": "Postal/ZIP code",
    "active": "Active status",
    "created_at": "Date created",
    "updated_at": "Date updated",
    "policy_number": "Policy number",
    "line_of_business_id": "Line of business ID",
    "start_date": "Policy start date",
    "expiry_date": "Policy expiry date",
    "is_renewal": "Is renewal policy",
    "premium": "Original premium amount",
    "latest_premium": "Current premium amount",
    "is_active": "Policy active status",
    "commission_rate": "Commission rate",
    "statement_month": "Statement month",
    "actual_commission": "Actual commission amount",
    "insurance_company_name": "Insurance company name",
    "insurance_company_phone": "Insurance company phone",
    "insurance_company_address1": "Insurance company address line 1",
    "insurance_company_address2": "Insurance company address line 2",
    "insurance_company_city": "Insurance company city",
    "insurance_company_province": "Insurance company province",
    "insurance_company_postal_code": "Insurance company postal code",
}

_EXCLUDED_FIELDS: frozenset[str] = frozenset(
    {
        "id",
        "_version",
        "version",
        "events_json",
        "emails",
        "client_customer_code",
        "insurance_company_id",
    }
)


def get_default_templates() -> dict[str, dict[str, str]]:
    """Default system email templates used by the reset endpoint."""
    return {
        "renewal": {
            "name": "Renewal Reminder",
            "subject": "Your Policy Renewal - Action Required",
            "body": """Dear {client_name},

I hope this message finds you well. I wanted to reach out to you regarding your upcoming policy renewal.

Your policy is scheduled to expire soon, and I want to ensure you have continuous coverage without any gaps. I've been reviewing your account and would like to discuss:

• Your current coverage and any changes in your needs
• Potential discounts or savings opportunities
• Updates to your policy details if needed

Could we schedule a brief call this week to go over your renewal? I'm available at your convenience and want to make sure you have the best coverage at the best rate.

Please reply to this email or give me a call at your earliest convenience.

Thank you for your continued trust in our services.

Best regards,
[Your Name]
[Your Company]
[Your Phone Number]""",
        },
        "crossSellAuto": {
            "name": "Cross-Sell Auto Insurance",
            "subject": "Save More by Bundling Your Auto Insurance",
            "body": """Dear {client_name},

I hope you're enjoying your current home insurance coverage with us. I wanted to reach out with an opportunity that could save you money.

Did you know that by bundling your auto insurance with your existing home policy, you could save up to 20% on your premiums?

Benefits of bundling with us:
• Multi-policy discount (typically 15-20% savings)
• Single renewal date for easier management
• One point of contact for all your insurance needs
• Streamlined claims process

I'd love to provide you with a no-obligation quote to show you exactly how much you could save. It only takes a few minutes, and there's no pressure to switch.

Would you be interested in a quick quote comparison? Just reply to this email or give me a call.

Thank you for being a valued client!

Best regards,
[Your Name]
[Your Company]
[Your Phone Number]""",
        },
        "crossSellHome": {
            "name": "Cross-Sell Home Insurance",
            "subject": "Protect Your Home - Special Bundle Discount Available",
            "body": """Dear {client_name},

Thank you for trusting us with your auto insurance. I wanted to reach out about an important coverage opportunity for your home.

As one of our valued auto insurance clients, you're eligible for a special bundle discount on home insurance:

• Save up to 20% when you add home insurance
• Comprehensive coverage for your most valuable asset
• One convenient payment and renewal date
• Priority service for bundled clients

Home insurance protects you from:
✓ Fire, theft, and natural disasters
✓ Liability claims from injuries on your property
✓ Additional living expenses if your home becomes uninhabitable
✓ Personal property coverage

I'd be happy to prepare a personalized quote based on your specific needs. There's no obligation, and it typically takes just 10 minutes.

Would you like me to put together some options for you?

Best regards,
[Your Name]
[Your Company]
[Your Phone Number]""",
        },
        "commercial": {
            "name": "Commercial Insurance Review",
            "subject": "Time for Your Annual Commercial Insurance Review",
            "body": """Dear {client_name},

I hope your business at {company_name} is thriving. As we approach your policy renewal period, I'd like to schedule a comprehensive review of your commercial insurance coverage.

Business needs change, and it's important to ensure your coverage keeps pace:

What we'll review:
• Current coverage adequacy for your business operations
• Any new assets or equipment that need protection
• Changes in your business activities or locations
• Risk management strategies
• Potential cost-saving opportunities

I've reserved some time this week for policy reviews. A brief 15-20 minute conversation can help ensure your business is properly protected and you're getting the best value.

Would Tuesday or Thursday work better for a quick call?

Thank you for trusting us with your business insurance needs.

Best regards,
[Your Name]
[Your Company]
[Your Phone Number]""",
        },
        "referralRequest": {
            "name": "Referral Request",
            "subject": "Could You Help Someone You Know?",
            "body": """Dear {client_name},

I hope you're happy with the service and coverage we've provided for your insurance needs. Your satisfaction means everything to us.

If you know someone who might benefit from the same level of service and competitive rates you receive, I would truly appreciate the opportunity to help them as well.

Many of my best client relationships started with referrals from satisfied clients like you. Whether it's:
• A friend or family member
• A colleague or business associate
• Someone who mentioned needing better insurance coverage

I promise to provide them with the same attention and care that you receive.

If someone comes to mind, you can:
• Reply to this email with their contact information
• Have them mention your name when they reach out
• Forward this email to them directly

As a thank you, I'd like to offer you [gift card/discount/other incentive] for each referral that results in a policy.

Thank you for your continued trust and support!

Best regards,
[Your Name]
[Your Company]
[Your Phone Number]""",
        },
    }


def _serialize_template(template: Any) -> dict[str, Any]:
    return {
        "id": template.id,
        "key": template.key,
        "name": template.name,
        "subject": template.subject or "",
        "body": template.body or "",
        "is_system": bool(template.is_system),
        "created_at": template.created_at.isoformat() if template.created_at else None,
        "updated_at": template.updated_at.isoformat() if template.updated_at else None,
    }


def _send_client_email(to_email: str, subject: str, body: str) -> None:
    """Send a plain-text + escaped-HTML email via Gmail SMTP."""
    gmail_user = os.environ.get("GMAIL_USER", "").strip()
    gmail_password = os.environ.get("GMAIL_APP_PASSWORD", "").strip()

    if not gmail_user or not gmail_password:
        raise RuntimeError(
            "Gmail is not configured. Set GMAIL_USER and GMAIL_APP_PASSWORD environment variables."
        )

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"InsureManager <{gmail_user}>"
    msg["To"] = to_email

    msg.attach(MIMEText(body, "plain"))
    escaped_html = html.escape(body).replace("\n", "<br>")
    html_body = (
        '<html><body style="font-family:sans-serif;color:#333;max-width:600px;line-height:1.6">'
        + escaped_html
        + "</body></html>"
    )
    msg.attach(MIMEText(html_body, "html"))

    with smtplib.SMTP("smtp.gmail.com", 587, timeout=15) as server:
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(gmail_user, gmail_password)
        server.sendmail(gmail_user, [to_email], msg.as_string())


@router.get("", response_model=EmailTemplateListResponse)
def list_email_templates_route(
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=25, ge=1, le=500),
    _actor: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    total = int(
        session.execute(sa.select(sa.func.count()).select_from(models.EmailTemplate)).scalar_one()
    )
    rows = list(
        session.execute(
            sa.select(models.EmailTemplate)
            .order_by(models.EmailTemplate.is_system.desc(), models.EmailTemplate.name)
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
    def _model_fields(model: Any, model_name: str) -> list[dict[str, str]]:
        inspector = sa.inspect(model)
        assert inspector is not None
        items: list[dict[str, str]] = []
        for column in inspector.columns:
            if column.name in _EXCLUDED_FIELDS:
                continue
            field_name = (
                f"insurance_company_{column.name}"
                if model_name == "InsuranceCompany"
                else column.name
            )
            items.append(
                {
                    "variable": f"{{{field_name}}}",
                    "field_name": field_name,
                    "description": _FIELD_DESCRIPTIONS.get(
                        field_name, field_name.replace("_", " ").title()
                    ),
                    "type": str(column.type),
                }
            )
        return items

    return {
        "data": {
            "Client": _model_fields(models.Account, "Client"),
            "Policy": _model_fields(models.PolicyRewriteQuote, "Policy"),
            "InsuranceCompany": _model_fields(models.InsuranceCompany, "InsuranceCompany"),
        }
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
    if payload.customer_code:
        account = session.get(models.Account, payload.customer_code)
        if account is None or not account_in_scope(actor, account):
            return JSONResponse(status_code=404, content={"error": "Account not found"})

    try:
        _send_client_email(payload.to_email, payload.subject, payload.body)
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

    create_audit_log(
        db,
        operation="create",
        entity_type="client_email",
        entity_id=payload.customer_code or payload.to_email,
        changes={"to_email": payload.to_email, "subject": payload.subject},
        note="Client email sent.",
    )
    session.commit()
    logger.info(
        "email_template.sent",
        actor_id=actor.id,
        customer_code=payload.customer_code,
    )
    return {"message": f"Email sent to {payload.to_email}"}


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
        changes={"name": template.name},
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
    client: Any = None
    policy: Any = None
    insurance_company: Any = None

    if body.customer_code:
        loaded_client = session.get(models.Account, body.customer_code)
        if loaded_client is None or not account_in_scope(actor, loaded_client):
            return JSONResponse(status_code=404, content={"error": "Account not found"})
        client = loaded_client

    if body.policy_id is not None:
        loaded_policy = session.get(models.PolicyRewriteQuote, body.policy_id)
        if loaded_policy is not None:
            policy_account = session.get(models.Account, loaded_policy.client_customer_code)
            if policy_account is None or not account_in_scope(actor, policy_account):
                return JSONResponse(status_code=404, content={"error": "Policy not found"})
            policy = loaded_policy
            if loaded_policy.insurance_company_id is not None:
                insurance_company = session.get(
                    models.InsuranceCompany, loaded_policy.insurance_company_id
                )

    if body.use_sample_data and not (client or policy or insurance_company):
        preview_context = get_preview_context()
        client = preview_context["client"]
        policy = preview_context["policy"]
        insurance_company = preview_context["insurance_company"]

    rendered_subject = render_email_template(template.subject, client, policy, insurance_company)
    rendered_body = render_email_template(template.body, client, policy, insurance_company)
    return {
        "subject": rendered_subject,
        "body": rendered_body,
        "using_sample_data": body.use_sample_data and not (body.customer_code or body.policy_id),
    }
