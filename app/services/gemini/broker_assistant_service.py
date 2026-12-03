"""Gemini-powered Ontario Broker AI Assistant (UW manuals + PII-redacted page context).

Reuses the existing Google AI Studio / Gemini credentials configured in
Account Settings (``User.gemini_api_key``) or server ``GEMINI_API_KEY``.

Privacy & security guarantees:
- Read-only: never mutates accounts, quotes, policies, or activities.
- RBAC fail-closed: only loads account/policy context when ``account_in_scope`` passes.
- Automatic PII & financial redaction: strips client/driver names, DOBs,
  Ontario driver's licence numbers, VINs, plate numbers, street addresses,
  postal codes, emails, phone numbers, banking details, and internal
  commission splits before sending context to Gemini.
"""

from __future__ import annotations

import json
import re
from datetime import date
from typing import Any

import sqlalchemy as sa
import structlog
from sqlalchemy.orm import Session

import models
from app.services.auth.rbac import account_in_scope
from app.services.gemini.social_generation_service import (
    GeminiIntegrationError,
    _generate_content,
    get_text_model,
    require_gemini_api_key,
    resolve_gemini_api_key,
)
from app.services.gemini.uw_manual_index import (
    LINE_CATEGORY_LABELS,
    ManualSearchHit,
    detect_carriers_in_query,
    list_uw_manuals,
    search_uw_manuals,
)
from app.services.gemini.uw_manual_service import load_manual_overrides
from app.services.policy import rewrite_lines

logger = structlog.get_logger(__name__)

_MAX_HISTORY_MESSAGES = 12
_MAX_CONTEXT_JSON_CHARS = 12_000
_MAX_EXCERPT_DISPLAY_CHARS = 420

# Keys whose values must NEVER be sent to Gemini.
_SENSITIVE_KEY_FRAGMENTS: tuple[str, ...] = (
    "first_name",
    "last_name",
    "full_name",
    "middle_name",
    "legal_name",
    "client_name",
    "driver_name",
    "owner_name",
    "insured_name",
    "contact_name",
    "company_name",
    "business_name",
    "named_insured",
    "licence_number",
    "license_number",
    "drivers_licence",
    "driver_licence",
    "driver_license",
    "dl_number",
    "dob",
    "date_of_birth",
    "birth_date",
    "birthdate",
    "vin",
    "serial_number",
    "plate",
    "license_plate",
    "licence_plate",
    "email",
    "phone",
    "mobile",
    "telephone",
    "fax",
    "address1",
    "address2",
    "street",
    "postal",
    "zip",
    "sin",
    "ssn",
    "bank",
    "transit",
    "institution_number",
    "account_number",
    "routing",
    "iban",
    "credit_card",
    "card_number",
    "cvv",
    "rin",
    "cvor",
    "mortgage_number",
    "loan_number",
    "commission",
    "brokerage_amount",
    "branch_amount",
    "agent_amount",
    "gross_commission",
    "insurer_rate",
    "password",
    "secret",
    "token",
    "api_key",
)

# Regex scrubbers applied to any free-text string sent to Gemini.
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?1[\s.\-]?)?\(?\d{3}\)?[\s.\-]?\d{3}[\s.\-]?\d{4}(?!\d)")
_ONTARIO_DL_RE = re.compile(r"\b[A-Za-z]\d{4}[\s\-]?\d{5}[\s\-]?\d{5}\b")
_SIN_RE = re.compile(r"\b\d{3}[\s\-]\d{3}[\s\-]\d{3}\b")
_VIN_RE = re.compile(r"\b[A-HJ-NPR-Z0-9]{17}\b")
_POSTAL_CA_RE = re.compile(r"\b[ABCEGHJ-NPRSTVXY]\d[ABCEGHJ-NPRSTV-Z][\s\-]?\d[ABCEGHJ-NPRSTV-Z]\d\b", re.IGNORECASE)

# Signals that a broker's question is likely about carrier underwriting rules / manuals.
_UW_INTENT_RE = re.compile(
    r"\b("
    r"underwrit\w*|manual|eligib\w*|declin\w*|ineligib\w*|refer(?:ral)?|"
    r"conviction|ticket|infraction|minor|major|serious|criminal|"
    r"at[\s\-]?fault|accident|claim|lapse|non[\s\-]?payment|nsf|cancel\w*|"
    r"discount|winter\s+tire|snow\s+tire|telematics|ubi|bundle|multi[\s\-]?vehicle|"
    r"opcf|endorsement|deductible|waiver|depreciation|loss\s+of\s+use|"
    r"young\s+driver|occasional|g1|g2|graduated|novice|student|"
    r"rideshare|uber|lyft|delivery|commercial|business\s+use|gvw|fleet|"
    r"modified|lifted|salvage|rebuilt|branded|right[\s\-]?hand|credit\s+score|"
    r"carrier|insurer|company|market|qualif\w*|rule|guideline|accept\w*|bind\w*|compare"
    r")\b",
    re.IGNORECASE,
)

# Prompts that are purely client-communication drafting (skip noisy UW citations in auto mode
# unless a carrier or explicit underwriting rule is also mentioned).
_PURE_DRAFT_RE = re.compile(
    r"\b(draft|write|compose)\b.{0,40}\b(email|letter|message|note|summary)\b",
    re.IGNORECASE,
)

_SYSTEM_INSTRUCTION = """
You are the internal AI Broker Assistant for an Ontario RIBO-licensed insurance brokerage.
You help licensed brokers with:
1. Searching and comparing Ontario insurer underwriting manuals (with exact carrier & page citations).
2. Reviewing the active account or policy on screen (PII-redacted) to spot underwriting gaps, missing endorsements, IRCA/CVS/Fleet flags, or coverage questions.
3. Explaining Ontario OAP 1, OPCF endorsements, habitational/commercial coverages, and drafting clear, professional client emails using placeholders like [Client Name] instead of personal data.

Strict rules you MUST follow:
- Ground carrier-specific underwriting answers ONLY in the provided Underwriting Manual Excerpts. Always cite the carrier and page number inline as `[Carrier, p. X]` (for example, `[Intact, p. 42]`).
- When answering questions about past client/underwriter communications or account history, ground answers in the provided Account Correspondence & Activity Excerpts and cite them inline as `[Inbound Email, YYYY-MM-DD]`, `[Outbound Email, YYYY-MM-DD]`, or `[Activity, YYYY-MM-DD]`.
- If the provided excerpts do not cover a specific carrier's rule or client communication, state clearly that it was not found in the retrieved excerpts rather than guessing or inventing details.
- Clearly distinguish between (a) facts from the retrieved carrier underwriting manuals, (b) details from the active redacted account/policy context and correspondence timeline, and (c) general Ontario insurance knowledge (OAP 1 / FSRA / RIBO).
- Never invent coverage limits, premiums, discounts, or binding authority. Remind the broker to confirm final eligibility/binding authority with the insurer's portal or underwriter when a risk is borderline.
- Never ask the broker to paste sensitive PII (driver's licence numbers, SINs, exact DOBs, banking info, or full street addresses). When drafting client emails, use clean placeholders such as `[Client Name]`, `[Policy Number]`, or `[Effective Date]`.
- Keep responses concise, structured with clear bullet points or short comparison tables, and directly actionable for a busy broker.
""".strip()


def scrub_pii_text(text: str) -> str:
    """Scrub obvious PII patterns from free-form strings."""
    if not text:
        return ""
    out = _EMAIL_RE.sub("[redacted-email]", text)
    out = _ONTARIO_DL_RE.sub("[redacted-licence]", out)
    out = _VIN_RE.sub("[redacted-vin]", out)
    out = _SIN_RE.sub("[redacted-id]", out)
    out = _PHONE_RE.sub("[redacted-phone]", out)
    out = _POSTAL_CA_RE.sub("[redacted-postal]", out)
    return out


def _is_sensitive_key(key: str) -> bool:
    lower = key.lower().strip()
    if lower in ("name", "contact", "address", "notes"):
        return True
    return any(frag in lower for frag in _SENSITIVE_KEY_FRAGMENTS)


def _years_since(raw_date: Any) -> int | None:
    if not raw_date:
        return None
    parsed: date | None = None
    if isinstance(raw_date, date):
        parsed = raw_date
    elif isinstance(raw_date, str):
        try:
            parsed = date.fromisoformat(raw_date[:10])
        except ValueError:
            return None
    if parsed is None:
        return None
    today = date.today()
    years = today.year - parsed.year - ((today.month, today.day) < (parsed.month, parsed.day))
    return max(0, years)


def _sanitize_value(value: Any, *, depth: int = 0) -> Any:
    if depth > 6:
        return "[truncated]"
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        cleaned = scrub_pii_text(value.strip())
        if len(cleaned) > 360:
            cleaned = cleaned[:360] + "…"
        return cleaned
    if isinstance(value, list):
        capped = value[:25]
        result = [_sanitize_value(item, depth=depth + 1) for item in capped]
        if len(value) > 25:
            result.append(f"... ({len(value) - 25} more items omitted)")
        return result
    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}
        for k, v in value.items():
            key_str = str(k)
            if _is_sensitive_key(key_str):
                # Convert DOB fields into safe age_years instead of dropping useful UW age info.
                if "dob" in key_str.lower() or "birth" in key_str.lower():
                    age = _years_since(v)
                    if age is not None:
                        sanitized["age_years"] = age
                continue
            if v in (None, "", [], {}):
                continue
            sanitized[key_str] = _sanitize_value(v, depth=depth + 1)
        return sanitized
    return scrub_pii_text(str(value))


def _summarize_auto_contract(contract_data: dict[str, Any]) -> dict[str, Any]:
    summary: dict[str, Any] = {}

    raw_vehicles = contract_data.get("vehicles") or []
    if isinstance(raw_vehicles, list):
        summary["vehicle_count"] = len(raw_vehicles)
        vehicles_out: list[dict[str, Any]] = []
        for idx, veh in enumerate(raw_vehicles[:20], start=1):
            if not isinstance(veh, dict):
                continue
            entry = _sanitize_value(veh, depth=1)
            if isinstance(entry, dict):
                entry["vehicle_label"] = f"Vehicle {idx}"
                vehicles_out.append(entry)
        summary["vehicles"] = vehicles_out
        if len(raw_vehicles) > 20:
            summary["vehicles_omitted"] = len(raw_vehicles) - 20

    raw_drivers = contract_data.get("drivers") or []
    if isinstance(raw_drivers, list):
        summary["driver_count"] = len(raw_drivers)
        drivers_out: list[dict[str, Any]] = []
        for idx, drv in enumerate(raw_drivers[:20], start=1):
            if not isinstance(drv, dict):
                continue
            entry = _sanitize_value(drv, depth=1)
            if isinstance(entry, dict):
                entry["driver_label"] = f"Driver {idx}"
                drivers_out.append(entry)
        summary["drivers"] = drivers_out
        if len(raw_drivers) > 20:
            summary["drivers_omitted"] = len(raw_drivers) - 20

    for extra_key in (
        "commercial_vehicle_supplement",
        "fleet_schedule",
        "fleet_summary",
        "policy_coverages",
        "endorsements",
        "coverages",
        "application",
        "underwriting",
        "discounts",
        "remarks",
    ):
        val = contract_data.get(extra_key)
        if val not in (None, "", [], {}):
            summary[extra_key] = _sanitize_value(val, depth=1)

    return summary


def _summarize_quote_detail(session: Session, quote: Any) -> dict[str, Any]:
    line = session.get(models.LineOfBusiness, quote.line_of_business_id)
    commission_basis = quote.commission_basis if isinstance(quote.commission_basis, dict) else {}
    insurer_name = (commission_basis.get("company") or {}).get("name")
    if not insurer_name and quote.insurance_company_id:
        company = session.get(models.InsuranceCompany, quote.insurance_company_id)
        if company is not None:
            insurer_name = company.name
    lob_name = (commission_basis.get("line_of_business") or {}).get("name") or (
        line.name if line is not None else None
    )
    contract_type = rewrite_lines.contract_type(line, quote.contract_data)
    warnings = rewrite_lines.contract_warnings(line, quote.contract_data)
    contract_data = quote.contract_data if isinstance(quote.contract_data, dict) else {}

    detail: dict[str, Any] = {
        "quote_id": quote.id,
        "status": quote.status,
        "renewal_status": quote.renewal_status,
        "is_renewal": quote.renewal_of_id is not None,
        "contract_type": contract_type,
        "insurer": insurer_name,
        "line_of_business": lob_name,
        "line_segment": line.business_segment if line is not None else None,
        "start_date": quote.start_date.isoformat() if quote.start_date else None,
        "expiry_date": quote.expiry_date.isoformat() if quote.expiry_date else None,
        "premium": float(quote.premium) if quote.premium is not None else None,
        "named_insured_count": len(quote.named_insureds) if isinstance(quote.named_insureds, list) else 0,
        "assets_unrecorded": bool(quote.assets_unrecorded),
        "contract_warnings": warnings,
    }

    if isinstance(quote.policy_information, dict) and quote.policy_information:
        detail["policy_information"] = _sanitize_value(quote.policy_information, depth=1)

    if contract_type in ("auto", "garage_auto"):
        detail["contract_summary"] = _summarize_auto_contract(contract_data)
    elif contract_data:
        detail["contract_summary"] = _sanitize_value(contract_data, depth=1)

    return detail


def build_redacted_page_context(
    session: Session,
    user: Any,
    *,
    customer_code: str | None = None,
    quote_id: int | None = None,
    route_name: str | None = None,
    route_path: str | None = None,
) -> tuple[dict[str, Any] | None, dict[str, Any] | None, str | None]:
    """Build a strictly RBAC-scoped, PII-redacted page context for Gemini.

    Returns ``(context_payload, metadata_summary, active_insurer_name)``.
    Fails closed (returns ``None``) if ``customer_code`` is missing or out of scope.
    """
    code = (customer_code or "").strip()
    if not code:
        return None, None, None

    account = session.get(models.Account, code)
    if account is None or not account_in_scope(user, account):
        return None, None, None

    # Active linked members (anonymized: role, relationship, age only — zero names/contact PII).
    link_rows = session.execute(
        sa.select(models.AccountMemberLink, models.AccountMember)
        .join(models.AccountMember, models.AccountMemberLink.member_id == models.AccountMember.id)
        .where(
            models.AccountMemberLink.customer_code == account.customer_code,
            models.AccountMemberLink.end_date.is_(None),
        )
        .order_by(models.AccountMemberLink.is_primary.desc(), models.AccountMemberLink.id.asc())
    ).all()

    members_summary: list[dict[str, Any]] = []
    for idx, (link, member) in enumerate(link_rows[:20], start=1):
        entry: dict[str, Any] = {
            "member_label": f"Member {idx}",
            "member_type": link.member_type,
            "is_primary": bool(link.is_primary),
        }
        if link.relationship or member.relationship:
            entry["relationship"] = link.relationship or member.relationship
        age = _years_since(member.dob)
        if age is not None:
            entry["age_years"] = age
        members_summary.append(entry)

    # Account quotes/policies overview (no commission splits or raw named insureds).
    quotes = session.execute(
        sa.select(models.PolicyRewriteQuote)
        .where(models.PolicyRewriteQuote.client_customer_code == account.customer_code)
        .order_by(models.PolicyRewriteQuote.start_date.desc(), models.PolicyRewriteQuote.id.desc())
        .limit(12)
    ).scalars().all()

    policies_overview: list[dict[str, Any]] = []
    for q in quotes:
        cb = q.commission_basis if isinstance(q.commission_basis, dict) else {}
        policies_overview.append(
            {
                "quote_id": q.id,
                "status": q.status,
                "renewal_status": q.renewal_status,
                "insurer": (cb.get("company") or {}).get("name"),
                "line_of_business": (cb.get("line_of_business") or {}).get("name"),
                "start_date": q.start_date.isoformat() if q.start_date else None,
                "expiry_date": q.expiry_date.isoformat() if q.expiry_date else None,
                "premium": float(q.premium) if q.premium is not None else None,
            }
        )

    # Recent open activities (scrubbed titles/status/follow-up date only).
    open_activities = session.execute(
        sa.select(models.ClientActivity)
        .where(
            models.ClientActivity.client_customer_code == account.customer_code,
            models.ClientActivity.status == "open",
        )
        .order_by(models.ClientActivity.follow_up_date.asc().nullslast(), models.ClientActivity.id.desc())
        .limit(8)
    ).scalars().all()

    activities_summary = [
        {
            "title": scrub_pii_text(act.title or "")[:120],
            "activity_type": act.activity_type,
            "status": act.status,
            "priority": act.priority,
            "follow_up_date": act.follow_up_date.isoformat() if act.follow_up_date else None,
        }
        for act in open_activities
    ]

    context_payload: dict[str, Any] = {
        "page": {
            "route_name": route_name,
            "route_path": route_path,
        },
        "account": {
            "customer_code": account.customer_code,
            "customer_type": account.customer_type,
            "lifecycle_status": account.lifecycle_status,
            "is_prospect": bool(account.is_prospect),
            "active": bool(account.active),
            "city": account.city,
            "province": account.province,
            "member_count": len(link_rows),
            "members": members_summary,
            "policies_overview": policies_overview,
            "open_activities": activities_summary,
        },
    }

    active_insurer: str | None = None
    active_quote_label: str | None = None
    active_quote_id: int | None = None

    if quote_id is not None:
        quote = session.execute(
            sa.select(models.PolicyRewriteQuote).where(
                models.PolicyRewriteQuote.id == quote_id,
                models.PolicyRewriteQuote.client_customer_code == account.customer_code,
            )
        ).scalar_one_or_none()
        if quote is not None:
            detail = _summarize_quote_detail(session, quote)
            context_payload["active_policy"] = detail
            active_insurer = detail.get("insurer")
            active_quote_id = quote.id
            lob = detail.get("line_of_business") or detail.get("contract_type") or "Policy"
            active_quote_label = (
                f"{active_insurer} {lob}".strip() if active_insurer else str(lob)
            )

    metadata_summary: dict[str, Any] = {
        "customer_code": account.customer_code,
        "customer_type": account.customer_type,
        "quote_id": active_quote_id,
        "active_policy_label": active_quote_label,
        "active_insurer": active_insurer,
        "pii_redacted": True,
    }
    return context_payload, metadata_summary, active_insurer


def _should_search_uw_manuals(
    latest_user_text: str,
    *,
    mode: str,
    carriers: list[str] | None,
) -> bool:
    if mode == "underwriting":
        return True
    if carriers:
        return True
    if mode in ("page_context", "general"):
        return False
    # mode == "auto"
    if detect_carriers_in_query(latest_user_text):
        return True
    if _UW_INTENT_RE.search(latest_user_text):
        return True
    if _PURE_DRAFT_RE.search(latest_user_text):
        return False
    return True


def _infer_active_line_category(detail: dict[str, Any] | None) -> str | None:
    if not isinstance(detail, dict):
        return None
    ctype = str(detail.get("contract_type") or "").lower()
    segment = str(detail.get("line_segment") or "").lower()
    if ctype == "home":
        return "property"
    if ctype == "garage_auto":
        return "commercial_auto"
    if ctype == "auto":
        return "commercial_auto" if segment == "commercial" else "personal_auto"
    if ctype == "commercial":
        return "commercial_property"
    return None


def _build_account_pii_scrubber(session: Session, account: models.Account):
    """Build a dynamic per-account PII scrubber for free-text emails & activity notes.

    Redacts the active account's name, linked member names/company names, street
    addresses, and stored contact values BEFORE applying general regex scrubbing.
    """
    name_terms: set[str] = set()
    address_terms: set[str] = set()

    for raw in (account.name, account.contact):
        cleaned = (raw or "").strip()
        if len(cleaned) >= 3:
            name_terms.add(cleaned)
    for raw in (account.address1, account.address2):
        cleaned = (raw or "").strip()
        if len(cleaned) >= 5:
            address_terms.add(cleaned)

    member_rows = (
        session.execute(
            sa.select(models.AccountMember)
            .join(
                models.AccountMemberLink,
                models.AccountMemberLink.member_id == models.AccountMember.id,
            )
            .where(models.AccountMemberLink.customer_code == account.customer_code)
        )
        .scalars()
        .all()
    )
    for member in member_rows:
        full_name = f"{member.first_name or ''} {member.last_name or ''}".strip()
        for raw in (member.company_name, full_name, member.first_name, member.last_name):
            cleaned = (raw or "").strip()
            if len(cleaned) >= 3:
                name_terms.add(cleaned)
        for addr in member.addresses or []:
            if isinstance(addr, dict):
                for key in ("address1", "address2"):
                    cleaned = (addr.get(key) or "").strip()
                    if len(cleaned) >= 5:
                        address_terms.add(cleaned)

    # Sort longest-first so full names/addresses match before partial tokens.
    name_pattern = (
        re.compile(
            "|".join(rf"\b{re.escape(term)}\b" for term in sorted(name_terms, key=len, reverse=True)),
            re.IGNORECASE,
        )
        if name_terms
        else None
    )
    addr_pattern = (
        re.compile(
            "|".join(re.escape(term) for term in sorted(address_terms, key=len, reverse=True)),
            re.IGNORECASE,
        )
        if address_terms
        else None
    )

    def _scrub(text: str) -> str:
        if not text:
            return ""
        out = text
        if addr_pattern is not None:
            out = addr_pattern.sub("[redacted-address]", out)
        if name_pattern is not None:
            out = name_pattern.sub("[Client]", out)
        return scrub_pii_text(out)

    return _scrub


def search_account_correspondence(
    session: Session,
    user: Any,
    *,
    customer_code: str,
    query: str,
    quote_id: int | None = None,
    top_k: int = 6,
) -> list[dict[str, Any]]:
    """Retrieve RBAC-scoped, PII-redacted email & activity excerpts for the active account.

    Uses PostgreSQL full-text ranking (``websearch_to_tsquery``) with a recency
    fallback so both targeted questions and broad summaries work reliably.
    """
    account = session.get(models.Account, customer_code)
    if account is None or not account_in_scope(user, account):
        return []

    scrub = _build_account_pii_scrubber(session, account)
    cleaned_query = (query or "").strip()

    hits: list[dict[str, Any]] = []
    linked_activity_ids: set[int] = set()
    seen_keys: set[tuple[str, int]] = set()

    # 1. PostgreSQL full-text search across EmailLog for this account
    if cleaned_query:
        try:
            ts_vec = sa.func.to_tsvector(
                "english",
                sa.func.coalesce(models.EmailLog.subject, "")
                + sa.literal(" ")
                + sa.func.coalesce(models.EmailLog.body_text, ""),
            )
            ts_q = sa.func.websearch_to_tsquery("english", cleaned_query)
            rank_col = sa.func.ts_rank_cd(ts_vec, ts_q).label("rank")
            email_rows = session.execute(
                sa.select(models.EmailLog, rank_col)
                .where(
                    models.EmailLog.customer_code == customer_code,
                    ts_vec.op("@@")(ts_q),
                )
                .order_by(rank_col.desc(), models.EmailLog.created_at.desc())
                .limit(top_k)
            ).all()
            for log, rank in email_rows:
                kind = "inbound_email" if (log.direction or "outbound") == "inbound" else "outbound_email"
                score = float(rank or 0.0) + (0.25 if quote_id and log.policy_id == quote_id else 0.0)
                dt = log.sent_at or log.created_at
                raw_excerpt = (log.body_text or "").strip()
                redacted_body = scrub(raw_excerpt)[:900]
                redacted_title = scrub(log.subject or "(No Subject)")[:180]
                hits.append(
                    {
                        "kind": kind,
                        "id": log.id,
                        "activity_id": log.activity_id,
                        "date": dt.strftime("%Y-%m-%d") if dt else None,
                        "title": redacted_title,
                        "excerpt": redacted_body,
                        "score": round(score, 4),
                    }
                )
                seen_keys.add(("email", log.id))
                if log.activity_id:
                    linked_activity_ids.add(log.activity_id)
        except Exception:
            logger.warning("broker_assistant.email_fts_failed", exc_info=True)

        # 2. PostgreSQL full-text search across ClientActivity for this account
        try:
            act_vec = sa.func.to_tsvector(
                "english",
                sa.func.coalesce(models.ClientActivity.title, "")
                + sa.literal(" ")
                + sa.func.coalesce(models.ClientActivity.description, "")
                + sa.literal(" ")
                + sa.func.coalesce(models.ClientActivity.notes, ""),
            )
            ts_q = sa.func.websearch_to_tsquery("english", cleaned_query)
            rank_col = sa.func.ts_rank_cd(act_vec, ts_q).label("rank")
            act_stmt = (
                sa.select(models.ClientActivity, rank_col)
                .where(
                    models.ClientActivity.client_customer_code == customer_code,
                    act_vec.op("@@")(ts_q),
                )
                .order_by(rank_col.desc(), models.ClientActivity.created_at.desc())
                .limit(top_k)
            )
            if linked_activity_ids:
                act_stmt = act_stmt.where(models.ClientActivity.id.notin_(linked_activity_ids))
            act_rows = session.execute(act_stmt).all()
            for act, rank in act_rows:
                score = float(rank or 0.0) + (
                    0.25 if quote_id and act.related_policy_id == quote_id else 0.0
                )
                body_parts = [p for p in (act.description, act.notes) if p and p.strip()]
                redacted_body = scrub("\n".join(body_parts))[:700]
                redacted_title = scrub(act.title or "Activity")[:180]
                hits.append(
                    {
                        "kind": "activity",
                        "id": act.id,
                        "activity_id": act.id,
                        "date": act.created_at.strftime("%Y-%m-%d") if act.created_at else None,
                        "title": redacted_title,
                        "excerpt": redacted_body,
                        "score": round(score, 4),
                    }
                )
                seen_keys.add(("activity", act.id))
        except Exception:
            logger.warning("broker_assistant.activity_fts_failed", exc_info=True)

    # 3. Recency fallback if FTS returned fewer than 4 items (supports broad summaries)
    if len(hits) < 4:
        recent_emails = (
            session.execute(
                sa.select(models.EmailLog)
                .where(models.EmailLog.customer_code == customer_code)
                .order_by(
                    sa.func.coalesce(models.EmailLog.sent_at, models.EmailLog.created_at).desc(),
                    models.EmailLog.id.desc(),
                )
                .limit(4)
            )
            .scalars()
            .all()
        )
        for log in recent_emails:
            if ("email", log.id) in seen_keys:
                continue
            kind = "inbound_email" if (log.direction or "outbound") == "inbound" else "outbound_email"
            dt = log.sent_at or log.created_at
            hits.append(
                {
                    "kind": kind,
                    "id": log.id,
                    "activity_id": log.activity_id,
                    "date": dt.strftime("%Y-%m-%d") if dt else None,
                    "title": scrub(log.subject or "(No Subject)")[:180],
                    "excerpt": scrub((log.body_text or "").strip())[:900],
                    "score": 0.1 if (quote_id and log.policy_id == quote_id) else 0.05,
                }
            )
            seen_keys.add(("email", log.id))
            if log.activity_id:
                linked_activity_ids.add(log.activity_id)

        recent_acts_stmt = (
            sa.select(models.ClientActivity)
            .where(models.ClientActivity.client_customer_code == customer_code)
            .order_by(models.ClientActivity.created_at.desc(), models.ClientActivity.id.desc())
            .limit(4)
        )
        if linked_activity_ids:
            recent_acts_stmt = recent_acts_stmt.where(
                models.ClientActivity.id.notin_(linked_activity_ids)
            )
        for act in session.execute(recent_acts_stmt).scalars().all():
            if ("activity", act.id) in seen_keys:
                continue
            body_parts = [p for p in (act.description, act.notes) if p and p.strip()]
            hits.append(
                {
                    "kind": "activity",
                    "id": act.id,
                    "activity_id": act.id,
                    "date": act.created_at.strftime("%Y-%m-%d") if act.created_at else None,
                    "title": scrub(act.title or "Activity")[:180],
                    "excerpt": scrub("\n".join(body_parts))[:700],
                    "score": 0.08 if (quote_id and act.related_policy_id == quote_id) else 0.03,
                }
            )
            seen_keys.add(("activity", act.id))

    hits.sort(key=lambda item: (-float(item["score"]), item["date"] or ""), reverse=False)
    return hits[:top_k]


def _format_context_block(
    page_context: dict[str, Any] | None,
    uw_hits: list[ManualSearchHit],
    correspondence_hits: list[dict[str, Any]] | None = None,
) -> str:
    sections: list[str] = []

    if page_context is not None:
        serialized = json.dumps(page_context, indent=2, default=str)
        if len(serialized) > _MAX_CONTEXT_JSON_CHARS:
            serialized = serialized[:_MAX_CONTEXT_JSON_CHARS] + "\n... [context truncated for length]"
        sections.append(
            "### ACTIVE PAGE CONTEXT (RBAC-Scoped, PII Redacted)\n"
            "```json\n"
            f"{serialized}\n"
            "```"
        )

    if correspondence_hits:
        kind_labels = {
            "inbound_email": "Inbound Email",
            "outbound_email": "Outbound Email",
            "activity": "Activity",
        }
        c_lines = [
            "### ACCOUNT CORRESPONDENCE & ACTIVITY EXCERPTS (RBAC-Scoped, PII Redacted)",
            "Use these redacted emails and activity notes to answer questions about client/underwriter communications and cite `[Inbound Email, YYYY-MM-DD]`, `[Outbound Email, YYYY-MM-DD]`, or `[Activity, YYYY-MM-DD]`:",
        ]
        for idx, item in enumerate(correspondence_hits, start=1):
            label = kind_labels.get(item["kind"], "Activity")
            dt_label = item.get("date") or "undated"
            c_lines.append(
                f"\n[Timeline {idx}: {label}, {dt_label} — {item['title']}]\n"
                f"{item['excerpt']}"
            )
        sections.append("\n".join(c_lines))

    if uw_hits:
        lines = [
            "### ONTARIO UNDERWRITING MANUAL EXCERPTS",
            "Use these exact excerpts to answer carrier underwriting questions and cite `[Carrier, p. X]` (noting Auto vs Property when multiple lines appear):",
        ]
        for idx, hit in enumerate(uw_hits, start=1):
            line_label = LINE_CATEGORY_LABELS.get(hit.line_category, hit.line_category)
            lines.append(
                f"\n[Source {idx}: {hit.carrier} ({line_label}) — {hit.title or hit.filename}, Page {hit.page}]\n"
                f"{hit.excerpt}"
            )
        sections.append("\n".join(lines))

    return "\n\n".join(sections)


def get_assistant_status(user: Any, session: Session | None = None) -> dict[str, Any]:
    """Return Gemini connection status, active model, and indexed UW manual catalog."""
    api_key, key_source = resolve_gemini_api_key(user)
    overrides = load_manual_overrides(session) if session is not None else None
    manuals = list_uw_manuals(overrides=overrides)
    return {
        "configured": bool(api_key),
        "key_source": key_source,
        "model": get_text_model(),
        "manuals": [
            {
                "manual_id": m.manual_id,
                "carrier": m.carrier,
                "line_category": m.line_category,
                "line_category_label": LINE_CATEGORY_LABELS.get(m.line_category, m.line_category),
                "title": m.title or m.filename,
                "edition": m.edition,
                "filename": m.filename,
                "page_count": m.page_count,
            }
            for m in manuals
        ],
    }


def run_broker_assistant_chat(
    session: Session,
    user: Any,
    *,
    messages: list[dict[str, str]],
    mode: str = "auto",
    carriers: list[str] | None = None,
    line_categories: list[str] | None = None,
    include_page_context: bool = True,
    include_correspondence: bool = True,
    page_context_input: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run one broker assistant turn with UW manual retrieval + PII-safe page context."""
    api_key = require_gemini_api_key(user)
    _key, key_source = resolve_gemini_api_key(user)
    model = get_text_model()

    trimmed_messages = [
        {"role": m["role"], "content": m["content"].strip()}
        for m in messages[-_MAX_HISTORY_MESSAGES:]
        if m.get("content") and m["content"].strip()
    ]
    if not trimmed_messages or trimmed_messages[-1]["role"] != "user":
        raise GeminiIntegrationError("Enter a question for the assistant.", status_code=422)

    latest_user_text = trimmed_messages[-1]["content"]

    page_ctx_payload: dict[str, Any] | None = None
    page_ctx_summary: dict[str, Any] | None = None
    active_insurer: str | None = None
    active_line_category: str | None = None

    if include_page_context and isinstance(page_context_input, dict):
        page_ctx_payload, page_ctx_summary, active_insurer = build_redacted_page_context(
            session,
            user,
            customer_code=page_context_input.get("customer_code"),
            quote_id=page_context_input.get("quote_id"),
            route_name=page_context_input.get("route_name"),
            route_path=page_context_input.get("route_path"),
        )
        if page_ctx_payload is not None:
            active_line_category = _infer_active_line_category(page_ctx_payload.get("active_policy"))

    uw_hits: list[ManualSearchHit] = []
    manuals_searched = False
    should_search = bool(line_categories) or _should_search_uw_manuals(
        latest_user_text, mode=mode, carriers=carriers
    )
    if should_search:
        manuals_searched = True
        search_query = latest_user_text
        if len(search_query.split()) <= 5 and len(trimmed_messages) >= 3:
            prev_user = next(
                (m["content"] for m in reversed(trimmed_messages[:-1]) if m["role"] == "user"),
                "",
            )
            if prev_user:
                search_query = f"{prev_user[:160]} {search_query}"

        overrides = load_manual_overrides(session)
        raw_hits = search_uw_manuals(
            search_query,
            carriers=carriers,
            line_categories=line_categories,
            boost_carrier=active_insurer,
            boost_line_category=active_line_category,
            top_k=8,
            overrides=overrides,
        )
        if (
            mode == "auto"
            and not carriers
            and not line_categories
            and not detect_carriers_in_query(latest_user_text)
        ):
            uw_hits = [h for h in raw_hits if h.score >= 2.5]
        else:
            uw_hits = raw_hits

    correspondence_hits: list[dict[str, Any]] = []
    correspondence_searched = False
    active_customer_code = (
        page_context_input.get("customer_code")
        if isinstance(page_context_input, dict)
        else None
    )
    active_quote_id = (
        page_context_input.get("quote_id")
        if isinstance(page_context_input, dict)
        else None
    )
    if include_page_context and include_correspondence and active_customer_code:
        correspondence_searched = True
        correspondence_hits = search_account_correspondence(
            session,
            user,
            customer_code=str(active_customer_code),
            query=latest_user_text,
            quote_id=active_quote_id,
            top_k=6,
        )

    context_block = _format_context_block(page_ctx_payload, uw_hits, correspondence_hits)

    gemini_contents: list[dict[str, Any]] = []
    for idx, msg in enumerate(trimmed_messages):
        gemini_role = "model" if msg["role"] == "assistant" else "user"
        text = msg["content"]
        if idx == len(trimmed_messages) - 1 and context_block:
            text = f"{context_block}\n\n### BROKER QUESTION\n{text}"
        gemini_contents.append({"role": gemini_role, "parts": [{"text": text}]})

    payload: dict[str, Any] = {
        "systemInstruction": {"parts": [{"text": _SYSTEM_INSTRUCTION}]},
        "contents": gemini_contents,
        "generationConfig": {
            "temperature": 0.25 if uw_hits else 0.4,
            "maxOutputTokens": 2048,
        },
    }

    body = _generate_content(api_key, model, payload, timeout=(10, 55))

    candidates = body.get("candidates") or []
    text_chunks: list[str] = []
    if isinstance(candidates, list) and candidates:
        parts = (candidates[0].get("content") or {}).get("parts") or []
        for part in parts:
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                text_chunks.append(part["text"])

    reply = "".join(text_chunks).strip()
    if not reply:
        raise GeminiIntegrationError(
            "Google Gemini returned an empty response. Please try rephrasing your question.",
            status_code=503,
        )

    usage_meta = body.get("usageMetadata") if isinstance(body.get("usageMetadata"), dict) else {}
    usage = {
        "prompt_tokens": usage_meta.get("promptTokenCount"),
        "output_tokens": usage_meta.get("candidatesTokenCount"),
        "total_tokens": usage_meta.get("totalTokenCount"),
    }

    citations = [
        {
            "manual_id": hit.manual_id,
            "carrier": hit.carrier,
            "line_category": hit.line_category,
            "line_category_label": LINE_CATEGORY_LABELS.get(hit.line_category, hit.line_category),
            "title": hit.title or hit.filename,
            "filename": hit.filename,
            "page": hit.page,
            "excerpt": (
                hit.excerpt[:_MAX_EXCERPT_DISPLAY_CHARS].rstrip() + "…"
                if len(hit.excerpt) > _MAX_EXCERPT_DISPLAY_CHARS
                else hit.excerpt
            ),
            "score": hit.score,
        }
        for hit in uw_hits
    ]

    correspondence_citations = [
        {
            "kind": item["kind"],
            "id": item["id"],
            "activity_id": item["activity_id"],
            "date": item["date"],
            "title": item["title"],
            "excerpt": (
                item["excerpt"][:_MAX_EXCERPT_DISPLAY_CHARS].rstrip() + "…"
                if len(item["excerpt"]) > _MAX_EXCERPT_DISPLAY_CHARS
                else item["excerpt"]
            ),
            "score": item["score"],
        }
        for item in correspondence_hits
    ]

    logger.info(
        "broker_assistant.chat_completed",
        user_id=getattr(user, "id", None),
        model=model,
        key_source=key_source,
        mode=mode,
        manuals_searched=manuals_searched,
        citation_count=len(citations),
        correspondence_searched=correspondence_searched,
        correspondence_citation_count=len(correspondence_citations),
        has_page_context=page_ctx_summary is not None,
    )

    return {
        "reply": reply,
        "model": model,
        "key_source": key_source,
        "citations": citations,
        "correspondence_citations": correspondence_citations,
        "correspondence_searched": correspondence_searched,
        "page_context_used": page_ctx_summary,
        "manuals_searched": manuals_searched,
        "usage": usage,
    }
