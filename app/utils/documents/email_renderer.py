"""Email template rendering, variable catalog, broker signatures, and branded HTML output."""

from __future__ import annotations

import html
import re
from datetime import date, datetime
from types import SimpleNamespace
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import Session

import models

TEMPLATE_CATEGORIES: tuple[dict[str, str], ...] = (
    {"value": "general", "label": "General"},
    {"value": "renewal", "label": "Renewals"},
    {"value": "quote_proposal", "label": "Quote Proposals"},
    {"value": "prospect_xdate", "label": "Prospects & X-Dates"},
    {"value": "policy_servicing", "label": "Policy Servicing"},
    {"value": "cross_sell", "label": "Cross-Sell & Referrals"},
)

VALID_TEMPLATE_CATEGORIES: frozenset[str] = frozenset(c["value"] for c in TEMPLATE_CATEGORIES)

AVAILABLE_VARIABLES: dict[str, list[dict[str, str]]] = {
    "Client": [
        {"variable": "{first_name}", "field_name": "first_name", "description": "Primary contact first name", "type": "string"},
        {"variable": "{last_name}", "field_name": "last_name", "description": "Primary contact last name", "type": "string"},
        {"variable": "{client_name}", "field_name": "client_name", "description": "Full client / account name", "type": "string"},
        {"variable": "{company_name}", "field_name": "company_name", "description": "Company or business name", "type": "string"},
        {"variable": "{contact}", "field_name": "contact", "description": "Primary contact label", "type": "string"},
        {"variable": "{email}", "field_name": "email", "description": "Primary email address", "type": "string"},
        {"variable": "{phone}", "field_name": "phone", "description": "Primary phone number", "type": "string"},
        {"variable": "{customer_code}", "field_name": "customer_code", "description": "6-digit customer code", "type": "string"},
        {"variable": "{customer_type}", "field_name": "customer_type", "description": "Account type (personal / commercial)", "type": "string"},
        {"variable": "{address}", "field_name": "address", "description": "Full formatted mailing address", "type": "string"},
        {"variable": "{address1}", "field_name": "address1", "description": "Street address line 1", "type": "string"},
        {"variable": "{address2}", "field_name": "address2", "description": "Street address line 2", "type": "string"},
        {"variable": "{city}", "field_name": "city", "description": "City", "type": "string"},
        {"variable": "{province}", "field_name": "province", "description": "Province / State", "type": "string"},
        {"variable": "{postal_code}", "field_name": "postal_code", "description": "Postal / ZIP code", "type": "string"},
    ],
    "Policy": [
        {"variable": "{policy_number}", "field_name": "policy_number", "description": "Policy or quote number", "type": "string"},
        {"variable": "{line_of_business}", "field_name": "line_of_business", "description": "Line of business (e.g. Auto Insurance)", "type": "string"},
        {"variable": "{start_date}", "field_name": "start_date", "description": "Policy effective date", "type": "date"},
        {"variable": "{expiry_date}", "field_name": "expiry_date", "description": "Policy expiry / renewal date", "type": "date"},
        {"variable": "{premium}", "field_name": "premium", "description": "Term premium formatted as currency", "type": "currency"},
        {"variable": "{latest_premium}", "field_name": "latest_premium", "description": "Latest premium formatted as currency", "type": "currency"},
        {"variable": "{is_renewal}", "field_name": "is_renewal", "description": "Yes / No renewal indicator", "type": "boolean"},
        {"variable": "{is_active}", "field_name": "is_active", "description": "Yes / No active status", "type": "boolean"},
        {"variable": "{statement_month}", "field_name": "statement_month", "description": "Latest statement month", "type": "string"},
    ],
    "InsuranceCompany": [
        {"variable": "{insurance_company_name}", "field_name": "insurance_company_name", "description": "Insurer / carrier name", "type": "string"},
        {"variable": "{insurer_name}", "field_name": "insurer_name", "description": "Insurer / carrier name (short alias)", "type": "string"},
        {"variable": "{insurance_company_phone}", "field_name": "insurance_company_phone", "description": "Insurer phone number", "type": "string"},
        {"variable": "{insurance_company_address1}", "field_name": "insurance_company_address1", "description": "Insurer street address", "type": "string"},
        {"variable": "{insurance_company_city}", "field_name": "insurance_company_city", "description": "Insurer city", "type": "string"},
        {"variable": "{insurance_company_province}", "field_name": "insurance_company_province", "description": "Insurer province", "type": "string"},
        {"variable": "{insurance_company_postal_code}", "field_name": "insurance_company_postal_code", "description": "Insurer postal code", "type": "string"},
    ],
    "Prospect": [
        {"variable": "{current_insurer}", "field_name": "current_insurer", "description": "Prospect current insurer for X-Date line", "type": "string"},
        {"variable": "{xdate_line}", "field_name": "xdate_line", "description": "Prospect X-Date line of business", "type": "string"},
        {"variable": "{xdate_expiry}", "field_name": "xdate_expiry", "description": "Prospect upcoming renewal / X-Date", "type": "date"},
        {"variable": "{follow_up_date}", "field_name": "follow_up_date", "description": "Scheduled follow-up date", "type": "date"},
        {"variable": "{estimated_annual_premium}", "field_name": "estimated_annual_premium", "description": "Estimated annual premium", "type": "currency"},
    ],
    "Broker": [
        {"variable": "{broker_name}", "field_name": "broker_name", "description": "Signed-in broker full name", "type": "string"},
        {"variable": "{broker_first_name}", "field_name": "broker_first_name", "description": "Signed-in broker first name", "type": "string"},
        {"variable": "{broker_email}", "field_name": "broker_email", "description": "Broker email address", "type": "string"},
        {"variable": "{broker_phone}", "field_name": "broker_phone", "description": "Broker phone number", "type": "string"},
        {"variable": "{brokerage_name}", "field_name": "brokerage_name", "description": "Brokerage name", "type": "string"},
        {"variable": "{branch_name}", "field_name": "branch_name", "description": "Branch / office name", "type": "string"},
        {"variable": "{broker_signature}", "field_name": "broker_signature", "description": "Saved custom signature (or auto-built)", "type": "text"},
    ],
}

_VAR_TOKEN_RE = re.compile(r"\{([a-zA-Z0-9_]+)\}")
_SAFE_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def format_date(value: Any) -> str:
    """Format a date/datetime or ISO string to a readable string."""
    if value is None or value == "":
        return ""
    if isinstance(value, (date, datetime)):
        return value.strftime("%B %d, %Y")
    if isinstance(value, str):
        stripped = value.strip()
        try:
            parsed = date.fromisoformat(stripped[:10])
            return parsed.strftime("%B %d, %Y")
        except ValueError:
            return stripped
    return str(value)


def format_currency(value: Any) -> str:
    """Format a numeric value as currency."""
    if value is None or value == "":
        return ""
    try:
        return f"${float(value):,.2f}"
    except (ValueError, TypeError):
        return str(value)


def _format_full_address(client: Any) -> str:
    parts = [
        str(getattr(client, "address1", None) or "").strip(),
        str(getattr(client, "address2", None) or "").strip(),
        str(getattr(client, "city", None) or "").strip(),
        str(getattr(client, "province", None) or "").strip(),
        str(getattr(client, "postal_code", None) or "").strip(),
    ]
    non_empty = [p for p in parts if p]
    if non_empty:
        return ", ".join(non_empty)
    return str(getattr(client, "address", None) or "").strip()


def _split_display_name(raw_name: str) -> tuple[str, str]:
    cleaned = raw_name.strip()
    if not cleaned:
        return "", ""
    # Handle "Last, First" or "First Last" or "First & Second Last"
    if "," in cleaned:
        last_part, first_part = [p.strip() for p in cleaned.split(",", 1)]
        first_token = first_part.split()[0] if first_part else ""
        return first_token, last_part
    tokens = cleaned.split()
    if len(tokens) == 1:
        return tokens[0], ""
    return tokens[0], tokens[-1]


def _resolve_client_name_parts(client: Any, session: Session | None = None) -> tuple[str, str, str]:
    """Return ``(first_name, last_name, company_name)`` for an Account or sample stub."""
    first_name = str(getattr(client, "first_name", None) or "").strip()
    last_name = str(getattr(client, "last_name", None) or "").strip()
    company_name = str(getattr(client, "company_name", None) or "").strip()

    if session is not None and not (first_name and last_name):
        customer_code = getattr(client, "customer_code", None)
        if isinstance(customer_code, str) and len(customer_code) == 6:
            try:
                primary_link = session.execute(
                    sa.select(models.AccountMemberLink)
                    .where(
                        models.AccountMemberLink.customer_code == customer_code,
                        models.AccountMemberLink.end_date.is_(None),
                    )
                    .order_by(
                        models.AccountMemberLink.is_primary.desc(),
                        models.AccountMemberLink.id.asc(),
                    )
                    .limit(1)
                ).scalar_one_or_none()
                if primary_link is not None and primary_link.member is not None:
                    member = primary_link.member
                    if not first_name and getattr(member, "first_name", None):
                        first_name = str(member.first_name).strip()
                    if not last_name and getattr(member, "last_name", None):
                        last_name = str(member.last_name).strip()
                    if not company_name and getattr(member, "company_name", None):
                        company_name = str(member.company_name).strip()
            except Exception:
                pass

    customer_type = str(getattr(client, "customer_type", None) or "").strip().lower()
    raw_name = str(getattr(client, "name", None) or "").strip()
    raw_contact = str(getattr(client, "contact", None) or "").strip()

    if not company_name and customer_type == "commercial" and raw_name:
        company_name = raw_name

    if not first_name:
        source_for_split = raw_contact or raw_name
        derived_first, derived_last = _split_display_name(source_for_split)
        first_name = derived_first
        if not last_name:
            last_name = derived_last

    return first_name, last_name, company_name


def build_default_signature(broker: dict[str, str]) -> str:
    """Assemble a clean plain-text signature from broker metadata."""
    lines: list[str] = []
    if broker.get("broker_name"):
        lines.append(broker["broker_name"])
    org_parts = [p for p in (broker.get("brokerage_name"), broker.get("branch_name")) if p]
    if org_parts:
        lines.append(" — ".join(org_parts))
    contact_parts = [p for p in (broker.get("broker_phone"), broker.get("broker_email")) if p]
    if contact_parts:
        lines.append(" | ".join(contact_parts))
    return "\n".join(lines)


def build_broker_context(session: Session | None, actor: Any) -> dict[str, str]:
    """Resolve signed-in broker variables and custom/default signature."""
    if actor is None:
        return {
            "broker_name": "",
            "broker_first_name": "",
            "broker_email": "",
            "broker_phone": "",
            "brokerage_name": "",
            "branch_name": "",
            "broker_signature": "",
        }

    personal = getattr(actor, "personal_info", None)
    if personal is None and session is not None and getattr(actor, "id", None) is not None:
        personal = session.execute(
            sa.select(models.PersonalInfo).where(models.PersonalInfo.user_id == actor.id).limit(1)
        ).scalar_one_or_none()

    broker_name = ""
    broker_first_name = ""
    broker_phone = ""
    broker_email = str(getattr(actor, "email", None) or "").strip()
    brokerage_name = ""
    branch_name = ""

    if personal is not None:
        broker_name = str(getattr(personal, "full_name", None) or "").strip()
        broker_first_name = str(getattr(personal, "first_name", None) or "").strip()
        if getattr(personal, "email", None):
            broker_email = str(personal.email).strip()
        primary_type = getattr(personal, "primary_phone_type", None)
        if primary_type == "mobile" and getattr(personal, "mobile_phone", None):
            broker_phone = str(personal.mobile_phone).strip()
        elif primary_type == "office" and getattr(personal, "office_phone", None):
            broker_phone = str(personal.office_phone).strip()
        else:
            broker_phone = str(
                getattr(personal, "office_phone", None)
                or getattr(personal, "phone", None)
                or getattr(personal, "mobile_phone", None)
                or ""
            ).strip()
        if getattr(personal, "business_name", None):
            brokerage_name = str(personal.business_name).strip()

    if session is not None:
        brokerage_id = getattr(actor, "brokerage_id", None)
        if brokerage_id is not None:
            brokerage = session.get(models.Brokerage, brokerage_id)
            if brokerage is not None and getattr(brokerage, "name", None):
                brokerage_name = str(brokerage.name).strip()
        branch_id = getattr(actor, "branch_id", None)
        if branch_id is not None:
            branch = session.get(models.Branch, branch_id)
            if branch is not None:
                if getattr(branch, "name", None):
                    branch_name = str(branch.name).strip()
                if not broker_phone and getattr(branch, "phone", None):
                    broker_phone = str(branch.phone).strip()

        if not brokerage_name and getattr(actor, "id", None) is not None:
            brand = session.get(models.SocialBrandProfile, actor.id)
            if brand is not None and isinstance(brand.settings, dict):
                brand_biz = str(brand.settings.get("business_name") or "").strip()
                if brand_biz:
                    brokerage_name = brand_biz

    if not broker_name:
        username = str(getattr(actor, "username", None) or "").strip()
        if username:
            broker_name = username
        elif broker_email and "@" in broker_email:
            broker_name = broker_email.split("@", 1)[0].replace(".", " ").title()

    if not broker_first_name and broker_name:
        broker_first_name = broker_name.split()[0]

    broker_dict = {
        "broker_name": broker_name,
        "broker_first_name": broker_first_name,
        "broker_email": broker_email,
        "broker_phone": broker_phone,
        "brokerage_name": brokerage_name,
        "branch_name": branch_name,
    }
    saved_signature = str(getattr(actor, "email_signature", None) or "").strip()
    broker_dict["broker_signature"] = saved_signature or build_default_signature(broker_dict)
    return broker_dict


def render_email_template(
    template_text: str | None,
    client: Any = None,
    policy: Any = None,
    insurance_company: Any = None,
    *,
    broker: dict[str, Any] | None = None,
    extra_context: dict[str, Any] | None = None,
    session: Session | None = None,
) -> str:
    """Render an email template by substituting ``{variable_name}`` tokens."""
    if not template_text:
        return ""

    context: dict[str, str] = {}

    if client is not None:
        first_name, last_name, company_name = _resolve_client_name_parts(client, session=session)
        phone = getattr(client, "primary_phone", None) or getattr(client, "phone", None) or ""
        email = getattr(client, "primary_email", None) or getattr(client, "email", None) or ""
        full_address = _format_full_address(client)
        context.update(
            {
                "customer_code": str(getattr(client, "customer_code", None) or ""),
                "customer_type": str(getattr(client, "customer_type", None) or ""),
                "name": str(getattr(client, "name", None) or ""),
                "client_name": str(getattr(client, "name", None) or ""),
                "first_name": first_name,
                "last_name": last_name,
                "company_name": company_name,
                "contact": str(getattr(client, "contact", None) or ""),
                "phone": str(phone),
                "email": str(email),
                "address": full_address,
                "address1": str(getattr(client, "address1", None) or ""),
                "address2": str(getattr(client, "address2", None) or ""),
                "city": str(getattr(client, "city", None) or ""),
                "province": str(getattr(client, "province", None) or ""),
                "postal_code": str(getattr(client, "postal_code", None) or ""),
                "active": "Yes" if getattr(client, "active", True) else "No",
                "created_at": format_date(getattr(client, "created_at", None)),
                "updated_at": format_date(getattr(client, "updated_at", None)),
                "follow_up_date": format_date(getattr(client, "follow_up_date", None)),
                "estimated_annual_premium": format_currency(
                    getattr(client, "estimated_annual_premium", None)
                ),
            }
        )

    if policy is not None:
        is_renewal = bool(
            getattr(policy, "renewal_of_id", None) is not None
            or getattr(policy, "is_renewal", False)
        )
        premium = getattr(policy, "premium", None)
        latest_premium = getattr(policy, "latest_premium", None)
        if latest_premium is None:
            latest_premium = premium
        status = getattr(policy, "status", None)
        is_active = (
            (status == "issued") if status is not None else bool(getattr(policy, "is_active", False))
        )
        commission_rate = getattr(policy, "commission_rate", None)
        statement_month = getattr(policy, "statement_month", None) or format_date(
            getattr(policy, "last_statement_date", None)
        )
        context.update(
            {
                "policy_number": str(getattr(policy, "policy_number", None) or ""),
                "start_date": format_date(getattr(policy, "start_date", None)),
                "expiry_date": format_date(getattr(policy, "expiry_date", None)),
                "is_renewal": "Yes" if is_renewal else "No",
                "premium": format_currency(premium),
                "latest_premium": format_currency(latest_premium),
                "is_active": "Yes" if is_active else "No",
                "commission_rate": (
                    f"{float(commission_rate) * 100:.2f}%" if commission_rate else ""
                ),
                "statement_month": format_date(statement_month)
                if isinstance(statement_month, (date, datetime))
                else str(statement_month or ""),
                "actual_commission": format_currency(getattr(policy, "actual_commission", None)),
            }
        )
        lob = getattr(policy, "line_of_business_rel", None) or getattr(
            policy, "line_of_business", None
        )
        if lob is not None:
            lob_name = getattr(lob, "name", None) if not isinstance(lob, str) else lob
            context["line_of_business"] = str(lob_name or "")

    if insurance_company is not None:
        insurer_name = str(getattr(insurance_company, "name", None) or "")
        context.update(
            {
                "insurance_company_name": insurer_name,
                "insurer_name": insurer_name,
                "insurance_company_phone": str(getattr(insurance_company, "phone", None) or ""),
                "insurance_company_address1": str(
                    getattr(insurance_company, "address1", None) or ""
                ),
                "insurance_company_address2": str(
                    getattr(insurance_company, "address2", None) or ""
                ),
                "insurance_company_city": str(getattr(insurance_company, "city", None) or ""),
                "insurance_company_province": str(
                    getattr(insurance_company, "province", None) or ""
                ),
                "insurance_company_postal_code": str(
                    getattr(insurance_company, "postal_code", None) or ""
                ),
            }
        )

    if broker:
        for key, value in broker.items():
            if value is not None:
                context[key] = str(value)

    if extra_context:
        for key, value in extra_context.items():
            if value is None:
                continue
            if key in ("xdate_expiry", "follow_up_date", "start_date", "expiry_date"):
                context[key] = format_date(value)
            elif key in ("estimated_annual_premium", "premium", "latest_premium"):
                context[key] = (
                    str(value)
                    if isinstance(value, str) and value.strip().startswith("$")
                    else format_currency(value)
                )
            else:
                context[key] = str(value)

    def replace_variable(match: re.Match[str]) -> str:
        var_name = match.group(1)
        if var_name in context:
            return context[var_name]
        return match.group(0)

    return _VAR_TOKEN_RE.sub(replace_variable, template_text)


def find_unresolved_variables(*texts: str | None) -> list[str]:
    """Return deduplicated list of remaining ``{variable}`` tokens across texts."""
    found: list[str] = []
    seen: set[str] = set()
    for text in texts:
        if not text:
            continue
        for match in _VAR_TOKEN_RE.finditer(text):
            token = match.group(0)
            if token not in seen:
                seen.add(token)
                found.append(token)
    return found


def render_branded_email_html(
    subject: str,
    body: str,
    *,
    brand: dict[str, Any] | None = None,
    broker: dict[str, str] | None = None,
    use_branded_wrapper: bool = True,
) -> str:
    """Render an HTML-escaped email body with an optional clean brokerage frame."""
    safe_body = html.escape(body or "")
    paragraphs = [p for p in re.split(r"\r?\n\r?\n", safe_body) if p.strip() != ""]
    if paragraphs:
        body_html = "".join(
            f'<p style="margin:0 0 14px 0;line-height:1.6;">{p.replace(chr(10), "<br>")}</p>'
            for p in paragraphs
        )
    else:
        body_html = f'<p style="margin:0;line-height:1.6;">{safe_body.replace(chr(10), "<br>")}</p>'

    if not use_branded_wrapper:
        return (
            '<!DOCTYPE html><html><body style="font-family:-apple-system,BlinkMacSystemFont,'
            "'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#1e293b;font-size:14px;"
            'line-height:1.6;max-width:640px;">'
            f"{body_html}</body></html>"
        )

    brand = brand or {}
    broker = broker or {}
    raw_primary = str(brand.get("primary_color") or "").strip()
    accent = raw_primary if _SAFE_HEX_COLOR_RE.match(raw_primary) else "#0F4C81"
    header_title = (
        str(brand.get("business_name") or "").strip()
        or broker.get("brokerage_name")
        or "Insurance Brokerage"
    )
    tagline = str(brand.get("tagline") or "").strip()
    footer_parts = [
        p
        for p in (
            broker.get("branch_name"),
            str(brand.get("phone") or "").strip() or broker.get("broker_phone"),
            str(brand.get("website") or "").strip(),
        )
        if p
    ]
    footer_line = " &middot; ".join(html.escape(p) for p in footer_parts)
    safe_title = html.escape(header_title)
    safe_tagline = html.escape(tagline)
    safe_subject = html.escape(subject or "")

    tagline_html = (
        f'<div style="font-size:12px;color:#64748b;margin-top:2px;">{safe_tagline}</div>'
        if safe_tagline
        else ""
    )
    footer_html = (
        f'<tr><td style="padding:14px 28px;background-color:#f8fafc;border-top:1px solid #e2e8f0;'
        f'font-size:12px;color:#64748b;">{footer_line}</td></tr>'
        if footer_line
        else ""
    )

    return (
        "<!DOCTYPE html><html><head>"
        f'<meta charset="utf-8"><title>{safe_subject}</title></head>'
        '<body style="margin:0;padding:24px 12px;background-color:#f4f6f9;'
        "font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;"
        'color:#1e293b;font-size:14px;">'
        '<table role="presentation" width="100%" cellspacing="0" cellpadding="0" '
        'style="max-width:640px;margin:0 auto;background-color:#ffffff;'
        'border:1px solid #e2e8f0;border-radius:4px;overflow:hidden;">'
        f'<tr><td style="height:4px;background-color:{accent};line-height:4px;font-size:0;">&nbsp;</td></tr>'
        '<tr><td style="padding:18px 28px 14px 28px;border-bottom:1px solid #e2e8f0;">'
        f'<div style="font-size:15px;font-weight:700;color:#0f172a;letter-spacing:-0.01em;">{safe_title}</div>'
        f"{tagline_html}"
        "</td></tr>"
        f'<tr><td style="padding:24px 28px 14px 28px;color:#1e293b;font-size:14px;">{body_html}</td></tr>'
        f"{footer_html}"
        "</table></body></html>"
    )


def get_preview_context(broker: dict[str, str] | None = None) -> dict[str, Any]:
    """Return realistic sample data covering every variable in ``AVAILABLE_VARIABLES``."""
    sample_client = SimpleNamespace(
        customer_code="123456",
        customer_type="personal",
        name="John Smith",
        first_name="John",
        last_name="Smith",
        company_name="Smith Contracting Ltd.",
        contact="John Smith",
        phone="(555) 123-4567",
        primary_phone="(555) 123-4567",
        email="john.smith@example.com",
        primary_email="john.smith@example.com",
        address="123 Main Street, Apt 4B, Anytown, ON, K1A 0B1",
        address1="123 Main Street",
        address2="Apt 4B",
        city="Anytown",
        province="ON",
        postal_code="K1A 0B1",
        active=True,
        created_at=date(2020, 1, 1),
        updated_at=date(2026, 1, 1),
        follow_up_date=date(2026, 12, 15),
        estimated_annual_premium=2450.00,
    )

    sample_policy_type = SimpleNamespace(name="Auto Insurance")

    sample_policy = SimpleNamespace(
        policy_number="POL-2026-001",
        start_date=date(2026, 1, 1),
        expiry_date=date(2027, 1, 1),
        is_renewal=False,
        premium=1500.00,
        latest_premium=1500.00,
        is_active=True,
        commission_rate=0.15,
        statement_month=date(2026, 1, 1),
        actual_commission=225.00,
        line_of_business_rel=sample_policy_type,
    )

    sample_insurance_company = SimpleNamespace(
        name="Intact Insurance",
        phone="(800) 555-0100",
        address1="456 Insurance Blvd",
        address2="Suite 200",
        city="Toronto",
        province="ON",
        postal_code="M5H 2N2",
    )

    sample_broker = broker or {
        "broker_name": "Alex Morgan",
        "broker_first_name": "Alex",
        "broker_email": "alex.morgan@brokerage.ca",
        "broker_phone": "(555) 987-6543",
        "brokerage_name": "Northstar Insurance Brokers",
        "branch_name": "Downtown Office",
        "broker_signature": (
            "Alex Morgan\nNorthstar Insurance Brokers — Downtown Office\n"
            "(555) 987-6543 | alex.morgan@brokerage.ca"
        ),
    }

    sample_extra = {
        "current_insurer": "Aviva Canada",
        "xdate_line": "Personal Auto",
        "xdate_expiry": date(2027, 1, 15),
    }

    return {
        "client": sample_client,
        "policy": sample_policy,
        "insurance_company": sample_insurance_company,
        "broker": sample_broker,
        "extra_context": sample_extra,
    }
