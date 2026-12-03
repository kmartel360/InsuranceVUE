"""Inbound Email Intake Service (.eml / .msg parsing, smart matching, contact enrichment, and filing).

Workflow:
- Parses dropped ``.eml`` (stdlib ``email``) or Classic Outlook ``.msg`` (``extract-msg``) files.
- Matches external senders, policy numbers, and display names against RBAC-scoped Accounts/Policies.
- Identifies missing client emails/phones so the broker can enrich an Account or Member in 1 click
  after auto-match or manual search-and-select.
- Archives the untouched original ``.eml``/``.msg`` under ``<ClientFolder>/_emails/`` for RIBO E&O
  proof (kept out of the main Documents table).
- Creates an ``EmailLog`` (``direction="inbound"``) + linked ``ClientActivity`` (default closed)
  and optionally files checked attachments into ``Documents`` via ``DocumentService``.
"""

from __future__ import annotations

import email
import email.policy
import email.utils
import hashlib
import html
import io
import re
import uuid
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import sqlalchemy as sa
import structlog
from rapidfuzz import fuzz
from sqlalchemy.orm import Session

import models
from app.db import utc_now
from app.extensions import db
from app.services.auth.rbac import account_in_scope, apply_account_visibility
from app.utils.core.audit import create_audit_log
from app.utils.documents.document_service import DocumentService
from app.utils.uploads import UploadedFile, secure_filename

logger = structlog.get_logger(__name__)

MAX_EMAIL_FILE_BYTES = 25 * 1024 * 1024  # 25 MB
_INLINE_SIGNATURE_MAX_BYTES = 15 * 1024  # 15 KB
_IMAGE_EXTS = frozenset({"png", "jpg", "jpeg", "gif", "bmp", "webp"})

# Generic consumer email domains excluded from company-domain fuzzy matching.
_GENERIC_EMAIL_DOMAINS: frozenset[str] = frozenset(
    {
        "gmail.com",
        "googlemail.com",
        "outlook.com",
        "hotmail.com",
        "hotmail.ca",
        "live.com",
        "live.ca",
        "msn.com",
        "yahoo.com",
        "yahoo.ca",
        "icloud.com",
        "me.com",
        "mac.com",
        "rogers.com",
        "bell.net",
        "sympatico.ca",
        "shaw.ca",
        "telus.net",
        "cogeco.ca",
        "eastlink.ca",
        "proton.me",
        "protonmail.com",
        "aol.com",
    }
)

# Common Canadian insurance carrier domains — never suggest saving these onto a client profile.
_CARRIER_EMAIL_DOMAINS: frozenset[str] = frozenset(
    {
        "intact.net",
        "intactinsurance.com",
        "aviva.com",
        "avivacanada.com",
        "wawanesa.com",
        "economical.com",
        "definityfinancial.com",
        "definity.com",
        "travelers.com",
        "chubb.com",
        "goremutual.ca",
        "pembridge.com",
        "pafco.ca",
        "coachmaninsurance.ca",
        "cna.com",
        "northbridgeinsurance.ca",
        "nbfc.com",
        "sgi.sk.ca",
        "sgicanada.ca",
        "cooperators.ca",
        "commonwellinsurance.ca",
        "maxinsurance.ca",
        "echeloninsurance.ca",
        "jimmypattison.com",
        "caa.ca",
        "portage.ca",
        "portagemutual.com",
        "unifund.ca",
        "rsa.ca",
        "rsagroup.ca",
        "chubb.ca",
        "forwardinsurance.ca",
        "optiominc.com",
        "palcanada.com",
        "premiergroup.ca",
        "burns-wilcox.ca",
        "swgins.com",
        "totteninsurance.com",
        "april.ca",
        "markel.com",
        "hiscox.com",
    }
)

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_SCRIPT_STYLE_RE = re.compile(r"<(script|style)\b[^>]*>.*?</\1>", re.IGNORECASE | re.DOTALL)
_BR_BLOCK_RE = re.compile(r"<(?:br\s*/?|/p|/div|/li|/tr|/h[1-6])>", re.IGNORECASE)
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?1[\s.\-]?)?\(?\d{3}\)?[\s.\-]?\d{3}[\s.\-]?\d{4}(?!\d)")
_POLICY_TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9\-/]{3,31}")


class EmailIntakeError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


@dataclass
class ParsedAttachment:
    index: int
    filename: str
    content_type: str
    size: int
    data: bytes
    is_inline_signature_image: bool
    allowed_for_documents: bool


@dataclass
class ParsedEmail:
    from_name: str
    from_email: str
    to_emails: list[str]
    cc_emails: list[str]
    subject: str
    sent_at: datetime | None
    body_text: str
    message_id: str | None
    content_hash: str
    signature_phones: list[str] = field(default_factory=list)
    attachments: list[ParsedAttachment] = field(default_factory=list)


def _strip_html(raw_html: str) -> str:
    cleaned = _SCRIPT_STYLE_RE.sub("", raw_html or "")
    cleaned = _BR_BLOCK_RE.sub("\n", cleaned)
    cleaned = _HTML_TAG_RE.sub("", cleaned)
    cleaned = html.unescape(cleaned)
    lines = [line.rstrip() for line in cleaned.splitlines()]
    # Collapse runs of >2 blank lines
    out: list[str] = []
    blank_run = 0
    for line in lines:
        if not line.strip():
            blank_run += 1
            if blank_run <= 2:
                out.append("")
        else:
            blank_run = 0
            out.append(line)
    return "\n".join(out).strip()


def _normalize_dt(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(UTC).replace(tzinfo=None)
    return dt


def _parse_address_list(values: list[str]) -> list[tuple[str, str]]:
    pairs = email.utils.getaddresses(values)
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for name, addr in pairs:
        addr_clean = (addr or "").strip().lower()
        if not addr_clean or "@" not in addr_clean or addr_clean in seen:
            continue
        seen.add(addr_clean)
        out.append(((name or "").strip(), addr_clean))
    return out


def _extract_signature_phones(body_text: str) -> list[str]:
    if not body_text:
        return []
    # Focus on first reply block (before quoted "On ... wrote:" or "From:") and tail lines
    split_match = re.search(
        r"(?im)^(?:from:\s|-----\s*original message|on .{10,120} wrote:\s*$)",
        body_text,
    )
    top_block = body_text[: split_match.start()] if split_match else body_text
    tail = top_block[-1200:]
    found: list[str] = []
    seen_digits: set[str] = set()
    for match in _PHONE_RE.finditer(tail):
        raw = match.group(0).strip()
        digits = re.sub(r"\D", "", raw)
        if len(digits) == 11 and digits.startswith("1"):
            digits = digits[1:]
        if len(digits) != 10 or digits in seen_digits:
            continue
        seen_digits.add(digits)
        found.append(f"({digits[:3]}) {digits[3:6]}-{digits[6:]}")
        if len(found) >= 3:
            break
    return found


def _attachment_allowed(filename: str) -> bool:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    return ext in DocumentService.ALLOWED_EXTENSIONS


def _is_inline_sig_image(filename: str, size: int, is_inline: bool) -> bool:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in _IMAGE_EXTS:
        return False
    lower = filename.lower()
    if is_inline and size <= _INLINE_SIGNATURE_MAX_BYTES * 3:
        return True
    if size <= _INLINE_SIGNATURE_MAX_BYTES and (
        lower.startswith(("image0", "outlook-", "logo", "sig", "icon")) or is_inline
    ):
        return True
    return False


def _compute_content_hash(
    from_email: str,
    subject: str,
    sent_at: datetime | None,
    body_text: str,
) -> str:
    payload = "|".join(
        [
            (from_email or "").strip().lower(),
            (subject or "").strip().lower(),
            sent_at.strftime("%Y-%m-%dT%H:%M") if sent_at else "",
            re.sub(r"\s+", " ", (body_text or "").strip())[:1500].lower(),
        ]
    )
    return hashlib.sha256(payload.encode("utf-8", errors="ignore")).hexdigest()


def parse_eml_bytes(raw_bytes: bytes) -> ParsedEmail:
    try:
        msg = email.message_from_bytes(raw_bytes, policy=email.policy.default)
    except Exception as exc:
        raise EmailIntakeError(f"Could not parse .eml file: {exc}", 400) from exc

    from_pairs = _parse_address_list(msg.get_all("from", []))
    from_name, from_email = from_pairs[0] if from_pairs else ("", "")
    to_emails = [addr for _n, addr in _parse_address_list(msg.get_all("to", []))]
    cc_emails = [addr for _n, addr in _parse_address_list(msg.get_all("cc", []))]
    subject = str(msg.get("subject") or "").strip() or "(No Subject)"

    sent_at: datetime | None = None
    raw_date = msg.get("date")
    if raw_date:
        try:
            sent_at = _normalize_dt(email.utils.parsedate_to_datetime(str(raw_date)))
        except Exception:
            sent_at = None

    message_id_raw = str(msg.get("message-id") or "").strip()
    message_id = message_id_raw[:512] if message_id_raw else None

    plain_parts: list[str] = []
    html_parts: list[str] = []
    attachments: list[ParsedAttachment] = []

    if msg.is_multipart():
        for part in msg.walk():
            if part.is_multipart():
                continue
            ctype = (part.get_content_type() or "application/octet-stream").lower()
            disp = (part.get_content_disposition() or "").lower()
            filename = part.get_filename()
            content_id = part.get("Content-ID")

            if filename or disp == "attachment":
                data = part.get_payload(decode=True) or b""
                safe_fn = (filename or f"attachment_{len(attachments) + 1}").strip()
                is_inline = disp == "inline" or bool(content_id)
                attachments.append(
                    ParsedAttachment(
                        index=len(attachments),
                        filename=safe_fn,
                        content_type=ctype,
                        size=len(data),
                        data=data,
                        is_inline_signature_image=_is_inline_sig_image(safe_fn, len(data), is_inline),
                        allowed_for_documents=_attachment_allowed(safe_fn),
                    )
                )
            elif ctype == "text/plain":
                try:
                    plain_parts.append(part.get_content())
                except Exception:
                    raw = part.get_payload(decode=True) or b""
                    plain_parts.append(raw.decode("utf-8", errors="replace"))
            elif ctype == "text/html":
                try:
                    html_parts.append(part.get_content())
                except Exception:
                    raw = part.get_payload(decode=True) or b""
                    html_parts.append(raw.decode("utf-8", errors="replace"))
    else:
        ctype = (msg.get_content_type() or "text/plain").lower()
        try:
            content = msg.get_content()
        except Exception:
            raw = msg.get_payload(decode=True) or b""
            content = raw.decode("utf-8", errors="replace")
        if ctype == "text/html":
            html_parts.append(str(content))
        else:
            plain_parts.append(str(content))

    body_text = "\n\n".join(p.strip() for p in plain_parts if str(p).strip()).strip()
    if not body_text and html_parts:
        body_text = _strip_html("\n\n".join(html_parts))

    content_hash = _compute_content_hash(from_email, subject, sent_at, body_text)
    return ParsedEmail(
        from_name=from_name,
        from_email=from_email,
        to_emails=to_emails,
        cc_emails=cc_emails,
        subject=subject[:500],
        sent_at=sent_at,
        body_text=body_text,
        message_id=message_id,
        content_hash=content_hash,
        signature_phones=_extract_signature_phones(body_text),
        attachments=attachments,
    )


def parse_msg_bytes(raw_bytes: bytes) -> ParsedEmail:
    try:
        import extract_msg
    except ImportError as exc:
        raise EmailIntakeError(
            "Outlook .msg parsing library (extract-msg) is not installed on the server.", 500
        ) from exc

    msg = None
    try:
        msg = extract_msg.Message(io.BytesIO(raw_bytes))
        sender_raw = str(msg.sender or "").strip()
        from_pairs = _parse_address_list([sender_raw]) if sender_raw else []
        if from_pairs:
            from_name, from_email = from_pairs[0]
        else:
            from_name = sender_raw
            from_email = ""
            # Try headers fallback for SMTP address (Exchange DN fallback)
            hdr_from = msg.header.get("From") if getattr(msg, "header", None) else None
            if hdr_from:
                hdr_pairs = _parse_address_list([str(hdr_from)])
                if hdr_pairs:
                    from_name, from_email = hdr_pairs[0]

        to_raw = [str(msg.to or "")]
        cc_raw = [str(msg.cc or "")]
        to_emails = [addr for _n, addr in _parse_address_list(to_raw)]
        cc_emails = [addr for _n, addr in _parse_address_list(cc_raw)]
        subject = str(msg.subject or "").strip() or "(No Subject)"

        sent_at: datetime | None = None
        raw_dt = getattr(msg, "date", None)
        if isinstance(raw_dt, datetime):
            sent_at = _normalize_dt(raw_dt)
        elif raw_dt:
            try:
                sent_at = _normalize_dt(email.utils.parsedate_to_datetime(str(raw_dt)))
            except Exception:
                sent_at = None

        message_id_raw = str(getattr(msg, "messageId", None) or "").strip()
        message_id = message_id_raw[:512] if message_id_raw else None

        body_text = str(msg.body or "").strip()
        if not body_text and getattr(msg, "htmlBody", None):
            html_body = msg.htmlBody
            if isinstance(html_body, bytes):
                html_body = html_body.decode("utf-8", errors="replace")
            body_text = _strip_html(str(html_body))

        attachments: list[ParsedAttachment] = []
        for att in getattr(msg, "attachments", []) or []:
            att_data = getattr(att, "data", None)
            if not isinstance(att_data, (bytes, bytearray)):
                continue
            data_bytes = bytes(att_data)
            att_name = (
                getattr(att, "longFilename", None)
                or getattr(att, "shortFilename", None)
                or f"attachment_{len(attachments) + 1}"
            )
            safe_fn = str(att_name).strip()
            ctype = str(getattr(att, "mimetype", None) or "application/octet-stream").lower()
            is_inline = bool(getattr(att, "cid", None))
            attachments.append(
                ParsedAttachment(
                    index=len(attachments),
                    filename=safe_fn,
                    content_type=ctype,
                    size=len(data_bytes),
                    data=data_bytes,
                    is_inline_signature_image=_is_inline_sig_image(safe_fn, len(data_bytes), is_inline),
                    allowed_for_documents=_attachment_allowed(safe_fn),
                )
            )
    except EmailIntakeError:
        raise
    except Exception as exc:
        raise EmailIntakeError(f"Could not parse Outlook .msg file: {exc}", 400) from exc
    finally:
        if msg is not None:
            try:
                msg.close()
            except Exception:
                pass

    content_hash = _compute_content_hash(from_email, subject, sent_at, body_text)
    return ParsedEmail(
        from_name=from_name,
        from_email=from_email,
        to_emails=to_emails,
        cc_emails=cc_emails,
        subject=subject[:500],
        sent_at=sent_at,
        body_text=body_text,
        message_id=message_id,
        content_hash=content_hash,
        signature_phones=_extract_signature_phones(body_text),
        attachments=attachments,
    )


def parse_email_bytes(raw_bytes: bytes, filename: str) -> ParsedEmail:
    if not raw_bytes:
        raise EmailIntakeError("Email file is empty.", 400)
    if len(raw_bytes) > MAX_EMAIL_FILE_BYTES:
        raise EmailIntakeError("Email file exceeds the 25 MB limit.", 413)
    ext = Path(filename or "").suffix.lower()
    if ext == ".eml":
        return parse_eml_bytes(raw_bytes)
    if ext == ".msg":
        return parse_msg_bytes(raw_bytes)
    raise EmailIntakeError("Only .eml and .msg email files are supported.", 400)


# ---------------------------------------------------------------------------
# Smart Matching & Contact Enrichment
# ---------------------------------------------------------------------------


def _internal_and_carrier_domains(session: Session, actor: models.User) -> tuple[set[str], set[str]]:
    """Return ``(internal_emails, skip_enrichment_domains)`` so we never suggest adding
    the broker's own email or a carrier/underwriter domain to a client's contact record."""
    internal_emails: set[str] = set()
    skip_domains: set[str] = set(_CARRIER_EMAIL_DOMAINS)

    actor_email = (getattr(actor, "email", None) or "").strip().lower()
    if actor_email and "@" in actor_email:
        internal_emails.add(actor_email)
        domain = actor_email.split("@", 1)[1]
        if domain not in _GENERIC_EMAIL_DOMAINS:
            skip_domains.add(domain)

    # Also include active internal app user emails (teammates/CSRs in the brokerage)
    user_emails = session.execute(
        sa.select(models.User.email).where(models.User.email.is_not(None))
    ).scalars().all()
    for ue in user_emails:
        cleaned = (ue or "").strip().lower()
        if cleaned and "@" in cleaned:
            internal_emails.add(cleaned)

    # Also derive carrier keyword tokens from InsuranceCompany table for heuristic filtering
    company_names = session.execute(sa.select(models.InsuranceCompany.name)).scalars().all()
    for cname in company_names:
        slug = re.sub(r"[^a-z0-9]", "", (cname or "").lower())
        if len(slug) >= 5:
            skip_domains.add(f"{slug}.com")
            skip_domains.add(f"{slug}.ca")

    return internal_emails, skip_domains


def _account_email_set(account: models.Account) -> set[str]:
    out: set[str] = set()
    for item in account.emails or []:
        if isinstance(item, dict):
            addr = (item.get("email") or "").strip().lower()
            if addr:
                out.add(addr)
    return out


def _member_email_set(member: models.AccountMember) -> set[str]:
    out: set[str] = set()
    for item in member.emails or []:
        if isinstance(item, dict):
            addr = (item.get("email") or "").strip().lower()
            if addr:
                out.add(addr)
    return out


def _normalize_phone_digits(raw: str | None) -> str:
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    return digits


def _account_phone_digits(account: models.Account, members: list[models.AccountMember]) -> set[str]:
    out: set[str] = set()
    for item in account.phones or []:
        if isinstance(item, dict):
            d = _normalize_phone_digits(item.get("number"))
            if d:
                out.add(d)
    for m in members:
        for item in m.phones or []:
            if isinstance(item, dict):
                d = _normalize_phone_digits(item.get("number"))
                if d:
                    out.add(d)
    return out


def _serialize_account_policies(session: Session, customer_code: str) -> list[dict[str, Any]]:
    quotes = (
        session.execute(
            sa.select(models.PolicyRewriteQuote)
            .where(
                models.PolicyRewriteQuote.client_customer_code == customer_code,
                models.PolicyRewriteQuote.status.in_(("quote", "issued")),
            )
            .order_by(models.PolicyRewriteQuote.id.desc())
        )
        .scalars()
        .all()
    )
    items: list[dict[str, Any]] = []
    for q in quotes:
        basis = q.commission_basis if isinstance(q.commission_basis, dict) else {}
        company_name = (basis.get("company") or {}).get("name") or ""
        lob_name = (basis.get("line_of_business") or {}).get("name") or ""
        label_parts = [q.policy_number or f"Quote #{q.id}"]
        if lob_name:
            label_parts.append(lob_name)
        if company_name:
            label_parts.append(company_name)
        items.append(
            {
                "id": q.id,
                "policy_number": q.policy_number,
                "status": q.status,
                "label": " — ".join(label_parts),
            }
        )
    return items


def _serialize_account_members(
    session: Session, customer_code: str
) -> tuple[list[models.AccountMember], list[dict[str, Any]]]:
    rows = session.execute(
        sa.select(models.AccountMember, models.AccountMemberLink)
        .join(
            models.AccountMemberLink,
            models.AccountMemberLink.member_id == models.AccountMember.id,
        )
        .where(
            models.AccountMemberLink.customer_code == customer_code,
            models.AccountMemberLink.end_date.is_(None),
        )
        .order_by(models.AccountMemberLink.is_primary.desc(), models.AccountMember.id.asc())
    ).all()
    members: list[models.AccountMember] = []
    serialized: list[dict[str, Any]] = []
    for member, link in rows:
        members.append(member)
        display_name = (
            member.company_name
            or f"{member.first_name or ''} {member.last_name or ''}".strip()
            or f"Member #{member.id}"
        )
        serialized.append(
            {
                "id": member.id,
                "name": display_name,
                "member_type": link.member_type,
                "is_primary": bool(link.is_primary),
                "emails": sorted(_member_email_set(member)),
            }
        )
    return members, serialized


def _find_duplicate_log(
    session: Session,
    customer_code: str,
    *,
    message_id: str | None,
    content_hash: str | None,
) -> models.EmailLog | None:
    conditions = []
    if message_id:
        conditions.append(models.EmailLog.message_id == message_id)
    if content_hash:
        conditions.append(models.EmailLog.content_hash == content_hash)
    if not conditions:
        return None
    return (
        session.execute(
            sa.select(models.EmailLog)
            .where(
                models.EmailLog.customer_code == customer_code,
                sa.or_(*conditions),
            )
            .order_by(models.EmailLog.id.desc())
            .limit(1)
        )
        .scalars()
        .first()
    )


def build_account_enrichment_context(
    session: Session,
    actor: models.User,
    *,
    customer_code: str,
    candidate_emails: list[str],
    candidate_phones: list[str],
    message_id: str | None = None,
    content_hash: str | None = None,
) -> dict[str, Any]:
    """Return policies, members, duplicate status, and missing emails/phones for a chosen account."""
    account = session.get(models.Account, customer_code)
    if account is None or not account_in_scope(actor, account):
        raise EmailIntakeError("Account not found.", 404)

    internal_emails, skip_domains = _internal_and_carrier_domains(session, actor)
    members, serialized_members = _serialize_account_members(session, customer_code)
    policies = _serialize_account_policies(session, customer_code)

    existing_emails = _account_email_set(account)
    for m in members:
        existing_emails.update(_member_email_set(m))

    missing_emails: list[str] = []
    for raw_addr in candidate_emails:
        addr = (raw_addr or "").strip().lower()
        if not addr or "@" not in addr:
            continue
        if addr in internal_emails or addr in existing_emails:
            continue
        domain = addr.split("@", 1)[1]
        if domain in skip_domains:
            continue
        if addr not in missing_emails:
            missing_emails.append(addr)

    existing_phones = _account_phone_digits(account, members)
    missing_phones: list[str] = []
    for raw_phone in candidate_phones:
        digits = _normalize_phone_digits(raw_phone)
        if len(digits) == 10 and digits not in existing_phones:
            formatted = f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
            if formatted not in missing_phones:
                missing_phones.append(formatted)

    dup = _find_duplicate_log(
        session, customer_code, message_id=message_id, content_hash=content_hash
    )
    return {
        "customer_code": account.customer_code,
        "account_name": account.name,
        "existing_emails": sorted(existing_emails),
        "policies": policies,
        "members": serialized_members,
        "missing_emails": missing_emails,
        "missing_phones": missing_phones,
        "duplicate_log_id": dup.id if dup is not None else None,
        "duplicate_logged_at": dup.created_at.isoformat() if dup and dup.created_at else None,
    }


def match_email_to_accounts(
    session: Session,
    actor: models.User,
    parsed: ParsedEmail,
    *,
    current_customer_code: str | None = None,
    current_quote_id: int | None = None,
) -> list[dict[str, Any]]:
    """Find and rank matching RBAC-scoped accounts & policies for a parsed email."""
    internal_emails, skip_domains = _internal_and_carrier_domains(session, actor)

    all_participants: list[str] = []
    for addr in [parsed.from_email, *parsed.to_emails, *parsed.cc_emails]:
        cleaned = (addr or "").strip().lower()
        if cleaned and "@" in cleaned and cleaned not in internal_emails and cleaned not in all_participants:
            all_participants.append(cleaned)

    external_client_emails = [
        addr for addr in all_participants if addr.split("@", 1)[1] not in skip_domains
    ]
    external_domains = [
        addr.split("@", 1)[1]
        for addr in external_client_emails
        if addr.split("@", 1)[1] not in _GENERIC_EMAIL_DOMAINS
    ]

    # Load in-scope active accounts (capped safely)
    accounts = list(
        session.execute(
            apply_account_visibility(
                sa.select(models.Account).where(models.Account.active.is_(True)), actor
            )
        )
        .scalars()
        .all()
    )
    account_by_code = {a.customer_code: a for a in accounts}
    if not account_by_code:
        return []

    visible_codes = list(account_by_code.keys())

    # Map active members -> account codes for email + name matching
    member_links = session.execute(
        sa.select(models.AccountMember, models.AccountMemberLink.customer_code)
        .join(
            models.AccountMemberLink,
            models.AccountMemberLink.member_id == models.AccountMember.id,
        )
        .where(
            models.AccountMemberLink.customer_code.in_(visible_codes),
            models.AccountMemberLink.end_date.is_(None),
        )
    ).all()

    member_emails_by_code: dict[str, set[str]] = {}
    member_names_by_code: dict[str, list[str]] = {}
    for member, code in member_links:
        member_emails_by_code.setdefault(code, set()).update(_member_email_set(member))
        m_name = member.company_name or f"{member.first_name or ''} {member.last_name or ''}".strip()
        if m_name:
            member_names_by_code.setdefault(code, []).append(m_name)

    # Policy number lookup in subject + top of body
    searchable_text = f"{parsed.subject}\n{parsed.body_text[:2500]}".upper()
    policy_tokens = {tok.upper() for tok in _POLICY_TOKEN_RE.findall(searchable_text)}
    matched_policy_by_code: dict[str, tuple[int, str]] = {}
    if policy_tokens:
        quotes = (
            session.execute(
                sa.select(models.PolicyRewriteQuote).where(
                    models.PolicyRewriteQuote.client_customer_code.in_(visible_codes),
                    models.PolicyRewriteQuote.policy_number.is_not(None),
                    models.PolicyRewriteQuote.status.in_(("quote", "issued")),
                )
            )
            .scalars()
            .all()
        )
        for q in quotes:
            pnum = (q.policy_number or "").strip()
            if len(pnum) >= 4 and pnum.upper() in policy_tokens:
                matched_policy_by_code[q.client_customer_code] = (q.id, pnum)

    # Score every candidate account
    scored: list[tuple[int, str, list[str], int | None, str | None]] = []
    sender_name_clean = parsed.from_name.strip()

    for code, account in account_by_code.items():
        score = 0
        reasons: list[str] = []
        matched_pid: int | None = None
        matched_pnum: str | None = None

        acct_emails = _account_email_set(account) | member_emails_by_code.get(code, set())
        exact_hits = [addr for addr in all_participants if addr in acct_emails]
        if exact_hits:
            score += 100
            reasons.append(f"Matched email ({exact_hits[0]})")

        if code in matched_policy_by_code:
            matched_pid, matched_pnum = matched_policy_by_code[code]
            score += 95
            reasons.append(f"Matched policy #{matched_pnum}")

        # Fuzzy name match against Account.name & linked Members
        if sender_name_clean and len(sender_name_clean) >= 3:
            names_to_check = [account.name, *member_names_by_code.get(code, [])]
            best_ratio = max(
                (fuzz.token_set_ratio(sender_name_clean.lower(), n.lower()) for n in names_to_check if n),
                default=0,
            )
            if best_ratio >= 82:
                score += int(best_ratio * 0.6)
                reasons.append(f"Sender name matches {account.name}")

        # Corporate email domain match against Account name (e.g. @eclipseroofing.ca -> Eclipse Roofing Ltd.)
        if external_domains and account.name:
            acct_slug = re.sub(r"[^a-z0-9]", "", account.name.lower())
            for dom in external_domains:
                dom_label = dom.split(".", 1)[0]
                if len(dom_label) >= 4 and dom_label in acct_slug:
                    score += 55
                    reasons.append(f"Domain @{dom} matches account")
                    break

        # Active page context boost/fallback
        if current_customer_code and code == current_customer_code:
            score += 35 if score == 0 else 15
            reasons.append("Active page context")
            if matched_pid is None and current_quote_id is not None:
                matched_pid = current_quote_id

        if score > 0:
            scored.append((score, code, reasons, matched_pid, matched_pnum))

    scored.sort(key=lambda item: (-item[0], item[1]))

    results: list[dict[str, Any]] = []
    for score, code, reasons, matched_pid, matched_pnum in scored[:5]:
        confidence = "high" if score >= 90 else ("medium" if score >= 50 else "context")
        enrichment = build_account_enrichment_context(
            session,
            actor,
            customer_code=code,
            candidate_emails=all_participants,
            candidate_phones=parsed.signature_phones,
            message_id=parsed.message_id,
            content_hash=parsed.content_hash,
        )
        results.append(
            {
                **enrichment,
                "confidence": confidence,
                "score": score,
                "match_reasons": reasons,
                "matched_policy_id": matched_pid,
                "matched_policy_number": matched_pnum,
            }
        )
    return results


# ---------------------------------------------------------------------------
# Contact Update & Atomic Ingest
# ---------------------------------------------------------------------------


def _apply_contact_enrichment(
    session: Session,
    actor: models.User,
    account: models.Account,
    contact_update: dict[str, Any],
) -> dict[str, Any]:
    """Append a missing email (and optional phone) to the Account or a linked Member."""
    from app.services.member_service import sync_account

    add_email = (contact_update.get("add_email") or "").strip().lower()
    email_type = (contact_update.get("email_type") or "personal").strip().lower()
    if email_type not in ("primary", "personal", "work", "other"):
        email_type = "personal"
    add_phone = (contact_update.get("add_phone") or "").strip()
    phone_type = (contact_update.get("phone_type") or "mobile").strip().lower()
    if phone_type not in ("primary", "mobile", "work", "home", "other"):
        phone_type = "mobile"
    target_member_id = contact_update.get("member_id")

    added_email: str | None = None
    added_phone: str | None = None
    target_label = f"Account {account.customer_code}"

    if target_member_id:
        link = (
            session.execute(
                sa.select(models.AccountMemberLink).where(
                    models.AccountMemberLink.customer_code == account.customer_code,
                    models.AccountMemberLink.member_id == int(target_member_id),
                    models.AccountMemberLink.end_date.is_(None),
                )
            )
            .scalars()
            .first()
        )
        if link is None:
            raise EmailIntakeError("Selected member is not actively linked to this account.", 404)
        member = session.get(models.AccountMember, int(target_member_id))
        if member is None:
            raise EmailIntakeError("Selected member was not found.", 404)

        target_label = (
            member.company_name
            or f"{member.first_name or ''} {member.last_name or ''}".strip()
            or f"Member #{member.id}"
        )

        if add_email and "@" in add_email:
            current_emails = list(member.emails or [])
            if add_email not in _member_email_set(member):
                current_emails.append({"type": email_type, "email": add_email})
                member.emails = current_emails
                added_email = add_email

        if add_phone:
            digits = _normalize_phone_digits(add_phone)
            current_phones = list(member.phones or [])
            existing_digits = {
                _normalize_phone_digits(p.get("number"))
                for p in current_phones
                if isinstance(p, dict)
            }
            if len(digits) == 10 and digits not in existing_digits:
                current_phones.append({"type": phone_type, "number": add_phone})
                member.phones = current_phones
                added_phone = add_phone

        if added_email or added_phone:
            session.flush()
            sync_account(account)
    else:
        if add_email and "@" in add_email:
            current_emails = list(account.emails or [])
            if add_email not in _account_email_set(account):
                current_emails.append({"type": email_type, "email": add_email})
                account.emails = current_emails
                added_email = add_email

        if add_phone:
            digits = _normalize_phone_digits(add_phone)
            current_phones = list(account.phones or [])
            existing_digits = {
                _normalize_phone_digits(p.get("number"))
                for p in current_phones
                if isinstance(p, dict)
            }
            if len(digits) == 10 and digits not in existing_digits:
                current_phones.append({"type": phone_type, "number": add_phone})
                account.phones = current_phones
                added_phone = add_phone

    if added_email or added_phone:
        create_audit_log(
            db,
            operation="update",
            entity_type="client",
            entity_id=account.customer_code,
            changes={
                "source": "email_intake_contact_enrichment",
                "target": target_label,
                "added_email": added_email,
                "added_phone": added_phone,
            },
            note=f"Added contact info from dropped email to {target_label}.",
        )

    return {
        "updated": bool(added_email or added_phone),
        "target": target_label,
        "added_email": added_email,
        "added_phone": added_phone,
    }


def _archive_raw_email(
    account: models.Account,
    *,
    raw_bytes: bytes,
    filename: str,
    subject: str,
) -> tuple[str, str]:
    """Save the untouched ``.eml``/``.msg`` file inside ``<ClientFolder>/_emails/``."""
    ext = Path(filename or "").suffix.lower() or ".eml"
    safe_base = secure_filename(subject or Path(filename).stem)[:60].strip("._-") or "email"
    stored_name = f"{safe_base}_{uuid.uuid4().hex[:12]}{ext}"

    client_root = DocumentService.build_client_root_path(
        client_customer_code=account.customer_code,
        client_name=account.name or account.customer_code,
    )
    emails_dir = client_root / "_emails"
    DocumentService.ensure_directory(emails_dir)

    out_path = emails_dir / stored_name
    out_path.write_bytes(raw_bytes)
    DocumentService.set_file_permissions(out_path)
    return DocumentService.to_stored_path(out_path), filename or stored_name


def ingest_email(
    session: Session,
    actor: models.User,
    *,
    customer_code: str,
    policy_id: int | None = None,
    raw_bytes: bytes | None = None,
    raw_filename: str | None = None,
    parsed: ParsedEmail | None = None,
    manual_from_email: str | None = None,
    manual_from_name: str | None = None,
    manual_to_email: str | None = None,
    manual_subject: str | None = None,
    manual_body_text: str | None = None,
    manual_sent_at: datetime | None = None,
    activity_title: str | None = None,
    activity_status: str = "closed",
    activity_priority: str = "medium",
    follow_up_date: date | None = None,
    broker_notes: str | None = None,
    selected_attachments: list[dict[str, Any]] | None = None,
    contact_update: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Persist an inbound email to ``EmailLog`` + ``ClientActivity``, archive raw file,
    optionally enrich customer contact info, and save checked attachments into ``Documents``."""
    account = session.get(models.Account, customer_code)
    if account is None or not account_in_scope(actor, account):
        raise EmailIntakeError("Account not found.", 404)

    if policy_id is not None:
        quote = session.get(models.PolicyRewriteQuote, policy_id)
        if quote is None or quote.client_customer_code != customer_code:
            raise EmailIntakeError("Selected policy was not found on this account.", 404)

    if parsed is None and raw_bytes is not None and raw_filename:
        parsed = parse_email_bytes(raw_bytes, raw_filename)

    if parsed is not None:
        from_email = parsed.from_email or (manual_from_email or "").strip().lower()
        from_name = parsed.from_name or (manual_from_name or "").strip()
        to_email = ", ".join(parsed.to_emails)[:256] or (manual_to_email or getattr(actor, "email", "") or "")
        cc_emails = parsed.cc_emails
        subject = (parsed.subject or manual_subject or "(No Subject)").strip()[:500]
        body_text = parsed.body_text
        sent_at = parsed.sent_at or manual_sent_at
        message_id = parsed.message_id
        content_hash = parsed.content_hash
        delivery_method = "msg_drop" if (raw_filename or "").lower().endswith(".msg") else "eml_drop"
    else:
        from_email = (manual_from_email or "").strip().lower()
        from_name = (manual_from_name or "").strip()
        to_email = (manual_to_email or getattr(actor, "email", "") or "(inbound)").strip()[:256]
        cc_emails = []
        subject = (manual_subject or "").strip()[:500] or "(No Subject)"
        body_text = (manual_body_text or "").strip()
        if not body_text and not subject:
            raise EmailIntakeError("Provide either an email file or email text.", 422)
        sent_at = _normalize_dt(manual_sent_at) or utc_now()
        message_id = None
        content_hash = _compute_content_hash(from_email, subject, sent_at, body_text)
        delivery_method = "manual_paste"

    # 1. Optional contact enrichment (add sender email / phone to Account or Member)
    enrichment_result: dict[str, Any] = {
        "updated": False,
        "target": None,
        "added_email": None,
        "added_phone": None,
    }
    if contact_update and (contact_update.get("add_email") or contact_update.get("add_phone")):
        enrichment_result = _apply_contact_enrichment(session, actor, account, contact_update)

    # 2. Archive untouched raw .eml/.msg under _emails/ for RIBO E&O proof
    raw_file_path: str | None = None
    stored_raw_filename: str | None = None
    if raw_bytes is not None and raw_filename:
        raw_file_path, stored_raw_filename = _archive_raw_email(
            account,
            raw_bytes=raw_bytes,
            filename=raw_filename,
            subject=subject,
        )

    # 3. Save any checked attachments into Documents via DocumentService
    saved_documents: list[dict[str, Any]] = []
    attachment_records: list[dict[str, Any]] = []
    if parsed is not None and selected_attachments:
        att_by_idx = {att.index: att for att in parsed.attachments}
        actor_label = actor.email or actor.username or "system"
        for sel in selected_attachments:
            idx = int(sel["index"])
            cat_id = int(sel["document_category_id"])
            att = att_by_idx.get(idx)
            if att is None:
                continue
            category = session.get(models.DocumentCategory, cat_id)
            if category is None:
                raise EmailIntakeError(f"Document category {cat_id} was not found.", 404)
            uploaded = UploadedFile(
                filename=att.filename,
                stream=io.BytesIO(att.data),
                content_type=att.content_type,
            )
            try:
                doc = DocumentService.save_client_document(
                    file=uploaded,
                    client_customer_code=customer_code,
                    document_category_id=cat_id,
                    policy_id=policy_id,
                    notes=f"Extracted from email: {subject[:180]}",
                    uploaded_by=actor_label,
                    session=session,
                )
            except ValueError as exc:
                raise EmailIntakeError(f"Attachment '{att.filename}': {exc}", 400) from exc
            saved_documents.append(doc.to_dict())
            attachment_records.append(
                {
                    "filename": att.filename,
                    "size": att.size,
                    "document_id": doc.id,
                    "saved_to_documents": True,
                }
            )
    elif parsed is not None:
        attachment_records = [
            {
                "filename": att.filename,
                "size": att.size,
                "document_id": None,
                "saved_to_documents": False,
            }
            for att in parsed.attachments
        ]

    # 4. Create ClientActivity (default Closed unless broker toggled Open)
    status_clean = "open" if (activity_status or "closed").lower() == "open" else "closed"
    priority_clean = (
        activity_priority if activity_priority in ("low", "medium", "high", "urgent") else "medium"
    )
    sender_display = f"{from_name} <{from_email}>" if (from_name and from_email) else (from_email or from_name or "Unknown sender")
    title = (activity_title or f"Email: {subject}").strip()[:256]
    snippet = re.sub(r"\s+", " ", body_text).strip()[:450]
    desc_lines = [f"From: {sender_display}"]
    if to_email:
        desc_lines.append(f"To: {to_email}")
    if sent_at:
        desc_lines.append(f"Sent: {sent_at.strftime('%Y-%m-%d %H:%M UTC')}")
    if saved_documents:
        desc_lines.append(f"Attachments saved to Documents: {len(saved_documents)}")
    if snippet:
        desc_lines.append("")
        desc_lines.append(snippet)

    now = utc_now()
    activity = models.ClientActivity(
        activity_type="email_received",
        source="manual",
        title=title,
        description="\n".join(desc_lines),
        notes=(broker_notes or "").strip() or None,
        status=status_clean,
        priority=priority_clean,
        client_customer_code=customer_code,
        related_policy_id=policy_id,
        related_document_id=saved_documents[0]["id"] if saved_documents else None,
        created_by_user_id=actor.id,
        closed_at=now if status_clean == "closed" else None,
        closed_by_user_id=actor.id if status_clean == "closed" else None,
        follow_up_date=follow_up_date if status_clean == "open" else None,
    )
    session.add(activity)
    session.flush()

    # 5. Create EmailLog (direction="inbound") linked to the Activity
    email_log = models.EmailLog(
        user_id=actor.id,
        customer_code=customer_code,
        policy_id=policy_id,
        activity_id=activity.id,
        direction="inbound",
        from_email=from_email[:256] if from_email else None,
        from_name=from_name[:256] if from_name else None,
        sent_at=sent_at,
        message_id=message_id,
        content_hash=content_hash,
        raw_file_path=raw_file_path,
        raw_filename=stored_raw_filename,
        delivery_method=delivery_method,
        status="received",
        to_email=to_email or "(inbound)",
        cc_emails=cc_emails,
        bcc_emails=[],
        subject=subject,
        body_text=body_text,
        attachments=attachment_records,
    )
    session.add(email_log)
    session.flush()

    create_audit_log(
        db,
        operation="create",
        entity_type="client_email_inbound",
        entity_id=str(email_log.id),
        changes={
            "customer_code": customer_code,
            "policy_id": policy_id,
            "activity_id": activity.id,
            "from_email": from_email,
            "subject": subject,
            "attachments_saved": len(saved_documents),
            "contact_enriched": enrichment_result["updated"],
        },
        note=f"Logged inbound email to {customer_code}: {subject[:120]}",
    )
    session.commit()

    logger.info(
        "email_intake.ingested",
        email_log_id=email_log.id,
        activity_id=activity.id,
        customer_code=customer_code,
        policy_id=policy_id,
        attachments_saved=len(saved_documents),
        contact_enriched=enrichment_result["updated"],
        actor_id=actor.id,
    )

    return {
        "email_log": email_log.to_dict(),
        "activity_id": activity.id,
        "saved_documents": saved_documents,
        "contact_enrichment": enrichment_result,
    }
