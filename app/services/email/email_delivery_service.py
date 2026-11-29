"""Unified email delivery, Outlook .eml draft builder, attachments, logging, and Gemini assist."""

from __future__ import annotations

import json
import mimetypes
import os
import re
from dataclasses import dataclass
from email import charset as email_charset
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formatdate, make_msgid
from pathlib import Path
from typing import Any

import sqlalchemy as sa
import structlog
from sqlalchemy.orm import Session

import models
from app.db import utc_now
from app.services.auth.permissions import user_has_permission
from app.services.auth.rbac import account_in_scope
from app.services.gemini.social_generation_service import (
    GeminiIntegrationError,
    _generate_content,
    get_text_model,
    require_gemini_api_key,
)
from app.utils.documents.document_service import DocumentService
from app.utils.documents.email_renderer import (
    build_broker_context,
    render_branded_email_html,
)

logger = structlog.get_logger(__name__)

_PROJECT_ROOT = Path(__file__).resolve().parents[3]
MAX_SINGLE_ATTACHMENT_BYTES = 10 * 1024 * 1024
MAX_TOTAL_ATTACHMENTS_BYTES = 20 * 1024 * 1024

_EMAIL_AI_SYSTEM_INSTRUCTION = """
You assist a licensed Canadian insurance broker with drafting or polishing client emails.
Every draft is reviewed by the broker before sending.
Never invent coverage guarantees, insurer binding commitments, policy numbers, prices, discounts,
or legal advice that were not provided in the prompt.
Keep tone clear, warm, concise, and professional.
If template merge variables like {first_name}, {policy_number}, {expiry_date}, {insurer_name},
or {broker_signature} are present or requested, preserve their exact {variable_name} syntax.
Return only valid JSON matching the requested schema with subject and body fields.
""".strip()


class EmailDeliveryError(Exception):
    """Domain error for email attachment loading, rendering, or delivery."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass(slots=True)
class EmailAttachment:
    filename: str
    content: bytes
    content_type: str
    document_id: int | None = None
    source: str = "document"

    def to_metadata(self) -> dict[str, Any]:
        return {
            "filename": self.filename,
            "content_type": self.content_type,
            "size_bytes": len(self.content),
            "document_id": self.document_id,
            "source": self.source,
        }


def is_smtp_configured() -> bool:
    gmail_user = os.environ.get("GMAIL_USER", "").strip()
    gmail_password = os.environ.get("GMAIL_APP_PASSWORD", "").strip()
    return bool(gmail_user and gmail_password)


def resolve_brand_profile(session: Session, actor: models.User | None) -> dict[str, Any]:
    """Return user's saved brand settings (if configured in SocialBrandProfile)."""
    if actor is None or getattr(actor, "id", None) is None:
        return {}
    profile = session.get(models.SocialBrandProfile, actor.id)
    if profile is not None and isinstance(profile.settings, dict):
        return dict(profile.settings)
    return {}


def _path_is_under(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def _allowed_storage_bases(document: Any) -> list[Path]:
    upload_base = DocumentService._get_upload_dir().resolve()
    bases: list[Path] = [upload_base]
    docs_dir = (_PROJECT_ROOT / "docs").resolve()
    if docs_dir not in bases:
        bases.append(docs_dir)
    if not getattr(document, "policy_rewrite_quote_id", None):
        instance_dir = (_PROJECT_ROOT / "instance").resolve()
        if instance_dir not in bases:
            bases.append(instance_dir)
    return bases


def _document_in_scope(session: Session, actor: models.User, document: Any) -> bool:
    if document.document_type == "business":
        return bool(document.user_id is not None and document.user_id == actor.id)
    if document.client_customer_code:
        account = session.get(models.Account, document.client_customer_code)
        return account_in_scope(actor, account)
    return bool(document.user_id == actor.id)


def load_authorized_documents(
    session: Session,
    actor: models.User,
    document_ids: list[int],
) -> list[EmailAttachment]:
    """Load bytes for authorized ``Document`` rows with path-traversal and size checks."""
    if not document_ids:
        return []

    unique_ids = list(dict.fromkeys(document_ids))
    attachments: list[EmailAttachment] = []
    total_bytes = 0

    for doc_id in unique_ids:
        document = session.get(models.Document, doc_id)
        if document is None:
            raise EmailDeliveryError(f"Attachment document #{doc_id} was not found.", 404)

        required_perm = (
            "finance.personal" if document.document_type == "business" else "documents.read"
        )
        if not user_has_permission(actor, required_perm):
            raise EmailDeliveryError(f"Missing required permission: {required_perm}", 403)
        if not _document_in_scope(session, actor, document):
            raise EmailDeliveryError(f"Attachment document #{doc_id} was not found.", 404)

        raw_path = str(document.file_path or "").strip()
        if not raw_path:
            raise EmailDeliveryError(f"Document #{doc_id} has no stored file.", 404)

        candidate = Path(raw_path)
        resolved = candidate.resolve() if candidate.is_absolute() else (_PROJECT_ROOT / candidate).resolve()
        if not any(_path_is_under(resolved, base) for base in _allowed_storage_bases(document)):
            logger.warning("email.attachment_path_blocked", doc_id=doc_id, actor_id=actor.id)
            raise EmailDeliveryError(f"Document #{doc_id} file path is not accessible.", 403)
        if not resolved.is_file():
            raise EmailDeliveryError(f"Document #{doc_id} file is missing on disk.", 404)

        size = resolved.stat().st_size
        if size > MAX_SINGLE_ATTACHMENT_BYTES:
            raise EmailDeliveryError(
                f"Attachment '{document.filename or resolved.name}' exceeds the 10 MB limit.",
                422,
            )
        total_bytes += size
        if total_bytes > MAX_TOTAL_ATTACHMENTS_BYTES:
            raise EmailDeliveryError("Combined email attachments exceed the 20 MB limit.", 422)

        filename = (document.filename or resolved.name or f"document-{doc_id}").strip()
        mime_type = (
            document.mime_type
            or mimetypes.guess_type(filename)[0]
            or "application/octet-stream"
        )
        attachments.append(
            EmailAttachment(
                filename=filename,
                content=resolved.read_bytes(),
                content_type=mime_type,
                document_id=document.id,
                source="document",
            )
        )

    return attachments


def build_quote_proposal_attachment(
    session: Session,
    actor: models.User,
    quote_proposal: Any,
) -> EmailAttachment:
    """Render an Auto or Home quote proposal PDF into an in-memory attachment."""
    from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
    from app.services.policy.rewrite_documents.auto_quote_proposal import print_auto_quote_proposal
    from app.services.policy.rewrite_documents.home_quote_proposal import print_home_quote_proposal

    quote_id = getattr(quote_proposal, "quote_id", None)
    quote = session.get(models.PolicyRewriteQuote, quote_id)
    if quote is None:
        raise EmailDeliveryError("Quote not found for proposal attachment.", 404)
    account = session.get(models.Account, quote.client_customer_code)
    if account is None or not account_in_scope(actor, account):
        raise EmailDeliveryError("Quote not found for proposal attachment.", 404)

    revision = None
    revision_id = getattr(quote_proposal, "revision_id", None)
    if revision_id is not None:
        revision = session.get(models.PolicyRewriteRevision, revision_id)
        if revision is None or revision.quote_id != quote.id:
            raise EmailDeliveryError("Quote revision not found.", 404)

    line = session.get(models.LineOfBusiness, quote.line_of_business_id)
    coverage_type = getattr(line, "coverage_type", None) if line is not None else None
    requested_kind = getattr(quote_proposal, "kind", None)
    kind = requested_kind or coverage_type

    saved_quote = bool(getattr(quote_proposal, "saved_quote", True))
    version = getattr(quote_proposal, "version", None)

    try:
        if kind == "home":
            pdf_stream, filename = print_home_quote_proposal(
                quote, revision=revision, saved_quote=saved_quote, version=version
            )
        elif kind == "auto":
            pdf_stream, filename = print_auto_quote_proposal(
                quote, revision=revision, saved_quote=saved_quote, version=version
            )
        else:
            raise EmailDeliveryError(
                "Quote proposal PDFs are supported for Auto and Home quotes only.",
                422,
            )
    except PolicyRewriteQuoteError as exc:
        raise EmailDeliveryError(str(exc), exc.status_code) from exc

    pdf_bytes = pdf_stream.getvalue()
    if len(pdf_bytes) > MAX_SINGLE_ATTACHMENT_BYTES:
        raise EmailDeliveryError("Generated quote proposal PDF exceeds attachment size limit.", 422)

    return EmailAttachment(
        filename=filename or f"Quote_Proposal_{quote.id}.pdf",
        content=pdf_bytes,
        content_type="application/pdf",
        document_id=None,
        source=f"{kind}_quote_proposal",
    )


def _normalize_email_list(emails: list[str] | None) -> list[str]:
    if not emails:
        return []
    result: list[str] = []
    seen: set[str] = set()
    for raw in emails:
        for piece in str(raw or "").replace(";", ",").split(","):
            cleaned = piece.strip()
            if cleaned and cleaned.lower() not in seen:
                seen.add(cleaned.lower())
                result.append(cleaned)
    return result


def _make_mime_text(content: str, subtype: str) -> MIMEText:
    """Create a MIMEText part using 7-bit for ASCII and quoted-printable UTF-8 otherwise."""
    text = content or ""
    try:
        text.encode("ascii")
        return MIMEText(text, subtype)
    except UnicodeEncodeError:
        cs = email_charset.Charset("utf-8")
        cs.body_encoding = email_charset.QP
        part = MIMEText("", subtype)
        part.set_payload(text, cs)
        return part


def build_mime_message(
    *,
    to_email: str,
    subject: str,
    body: str,
    from_header: str,
    cc_emails: list[str] | None = None,
    bcc_emails: list[str] | None = None,
    reply_to: str | None = None,
    html_body: str | None = None,
    attachments: list[EmailAttachment] | None = None,
    for_eml_draft: bool = False,
) -> tuple[MIMEMultipart, list[str]]:
    """Build a standards-compliant MIME message (with optional HTML & binary attachments)."""
    to_list = _normalize_email_list([to_email])
    cc_list = _normalize_email_list(cc_emails)
    bcc_list = _normalize_email_list(bcc_emails)
    attachments = attachments or []

    alternative = MIMEMultipart("alternative")
    alternative.attach(_make_mime_text(body or "", "plain"))
    rendered_html = html_body or render_branded_email_html(
        subject, body, use_branded_wrapper=False
    )
    alternative.attach(_make_mime_text(rendered_html, "html"))

    if attachments:
        root: MIMEMultipart = MIMEMultipart("mixed")
        root.attach(alternative)
        for att in attachments:
            maintype, _, subtype = att.content_type.partition("/")
            if not maintype or not subtype:
                maintype, subtype = "application", "octet-stream"
            part = MIMEBase(maintype, subtype)
            part.set_payload(att.content)
            encoders.encode_base64(part)
            safe_name = re.sub(r'[\r\n"]+', "_", att.filename or "attachment")
            part.add_header("Content-Disposition", "attachment", filename=safe_name)
            root.attach(part)
    else:
        root = alternative

    root["Subject"] = subject
    if from_header:
        root["From"] = from_header
    if to_list:
        root["To"] = ", ".join(to_list)
    if cc_list:
        root["Cc"] = ", ".join(cc_list)
    if bcc_list and for_eml_draft:
        root["Bcc"] = ", ".join(bcc_list)
    if reply_to:
        root["Reply-To"] = reply_to
    root["Date"] = formatdate(localtime=True)
    root["Message-ID"] = make_msgid()
    if for_eml_draft:
        # Classic Outlook, Apple Mail, and Thunderbird open X-Unsent: 1 .eml files
        # directly in Compose mode with formatting & attachments ready to send.
        root["X-Unsent"] = "1"

    envelope_recipients = list(dict.fromkeys(to_list + cc_list + bcc_list))
    return root, envelope_recipients


def build_eml_draft(
    *,
    session: Session,
    actor: models.User,
    to_email: str,
    subject: str,
    body: str,
    cc_emails: list[str] | None = None,
    bcc_emails: list[str] | None = None,
    attachments: list[EmailAttachment] | None = None,
    use_branded_html: bool = True,
) -> tuple[bytes, str]:
    """Build an Outlook-ready ``.eml`` draft (``X-Unsent: 1``) and safe download filename."""
    broker = build_broker_context(session, actor)
    brand = resolve_brand_profile(session, actor)
    html_body = render_branded_email_html(
        subject,
        body,
        brand=brand,
        broker=broker,
        use_branded_wrapper=use_branded_html,
    )
    from_name = broker.get("broker_name") or ""
    from_email = broker.get("broker_email") or getattr(actor, "email", "") or ""
    from_header = f"{from_name} <{from_email}>" if (from_name and from_email) else from_email

    msg, _ = build_mime_message(
        to_email=to_email,
        subject=subject,
        body=body,
        from_header=from_header,
        cc_emails=cc_emails,
        bcc_emails=bcc_emails,
        html_body=html_body,
        attachments=attachments,
        for_eml_draft=True,
    )

    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", (subject or "email_draft").strip()).strip("_")[:64]
    filename = f"{slug or 'email_draft'}.eml"
    return msg.as_bytes(), filename


def record_email_log_and_activity(
    session: Session,
    actor: models.User,
    *,
    delivery_method: str,
    to_email: str,
    subject: str,
    body: str,
    cc_emails: list[str] | None = None,
    bcc_emails: list[str] | None = None,
    customer_code: str | None = None,
    policy_id: int | None = None,
    template_key: str | None = None,
    attachments: list[EmailAttachment] | list[dict[str, Any]] | None = None,
    status_value: str = "sent",
    error_message: str | None = None,
    log_activity: bool = True,
) -> tuple[models.EmailLog, models.ClientActivity | None]:
    """Persist an ``EmailLog`` row and optionally a linked ``ClientActivity`` timeline item."""
    cc_list = _normalize_email_list(cc_emails)
    bcc_list = _normalize_email_list(bcc_emails)

    attachment_meta: list[dict[str, Any]] = []
    first_doc_id: int | None = None
    for item in attachments or []:
        if isinstance(item, EmailAttachment):
            meta = item.to_metadata()
            if first_doc_id is None and item.document_id is not None:
                first_doc_id = item.document_id
            attachment_meta.append(meta)
        elif isinstance(item, dict):
            attachment_meta.append(dict(item))
            if first_doc_id is None and isinstance(item.get("document_id"), int):
                first_doc_id = item["document_id"]

    activity: models.ClientActivity | None = None
    if log_activity and customer_code and status_value != "failed":
        method_labels = {
            "smtp": "Sent via InsureManager",
            "outlook_eml": "Exported Outlook Draft (.eml)",
            "outlook_web": "Opened in Outlook Web",
            "outlook_desktop": "Opened in Outlook Desktop",
            "mailto": "Opened in Mail App",
            "copied": "Copied Email Draft",
        }
        method_label = method_labels.get(delivery_method, delivery_method)
        recipient_line = f"To: {to_email}"
        if cc_list:
            recipient_line += f" | CC: {', '.join(cc_list)}"
        att_names = [a.get("filename") for a in attachment_meta if a.get("filename")]
        att_line = f"\nAttachments: {', '.join(att_names)}" if att_names else ""
        excerpt = (body or "").strip()
        if len(excerpt) > 800:
            excerpt = excerpt[:797].rstrip() + "..."
        now = utc_now()

        activity = models.ClientActivity(
            activity_type="email_sent",
            source="system",
            title=f"Email: {subject[:240]}",
            description=f"{method_label}\n{recipient_line}{att_line}\n\n{excerpt}",
            status="closed",
            priority="low",
            client_customer_code=customer_code,
            related_policy_id=policy_id,
            related_document_id=first_doc_id,
            created_by_user_id=actor.id,
            closed_at=now,
            closed_by_user_id=actor.id,
        )
        session.add(activity)
        session.flush()

    email_log = models.EmailLog(
        user_id=actor.id,
        customer_code=customer_code,
        policy_id=policy_id,
        activity_id=activity.id if activity is not None else None,
        template_key=template_key,
        delivery_method=delivery_method,
        status=status_value,
        to_email=to_email,
        cc_emails=cc_list,
        bcc_emails=bcc_list,
        subject=subject[:500],
        body_text=body or "",
        attachments=attachment_meta,
        error_message=error_message[:1000] if error_message else None,
    )
    session.add(email_log)
    session.flush()
    return email_log, activity


def draft_or_polish_email(
    actor: models.User,
    *,
    mode: str,
    instruction: str = "",
    subject: str = "",
    body: str = "",
    category: str = "general",
    tone: str = "professional",
    context_summary: str = "",
    preserve_variables: bool = False,
) -> dict[str, str]:
    """Use Google Gemini to draft, polish, shorten, or soften a broker email."""
    api_key = require_gemini_api_key(actor)

    mode_directives = {
        "draft": "Write a complete, ready-to-review client email (subject and body) from the broker's notes.",
        "polish": "Polish and clarify the existing email subject and body while keeping every factual detail intact.",
        "shorten": "Make the existing email noticeably shorter and crisper while preserving the key call to action.",
        "friendlier": "Warm up the tone to be approachable and reassuring while staying clear and brokerage-appropriate.",
        "template": (
            "Write a reusable email template using merge variables like {first_name}, {client_name}, "
            "{policy_number}, {expiry_date}, {insurer_name}, {line_of_business}, and end with {broker_signature}."
        ),
    }
    directive = mode_directives.get(mode, mode_directives["polish"])

    prompt_lines = [
        f"Task: {directive}",
        f"Email category: {category}",
        f"Requested tone: {tone}",
    ]
    if preserve_variables or mode == "template":
        prompt_lines.append(
            "IMPORTANT: Preserve any {variable_name} placeholders verbatim and use {broker_signature} for the sign-off."
        )
    if context_summary.strip():
        prompt_lines.append(f"Context (facts you may reference): {context_summary.strip()}")
    if instruction.strip():
        prompt_lines.append(f"Broker instruction: {instruction.strip()}")
    if subject.strip():
        prompt_lines.append(f"Current subject: {subject.strip()}")
    if body.strip():
        prompt_lines.append(f"Current body:\n{body.strip()}")

    payload: dict[str, Any] = {
        "systemInstruction": {"parts": [{"text": _EMAIL_AI_SYSTEM_INSTRUCTION}]},
        "contents": [{"role": "user", "parts": [{"text": "\n\n".join(prompt_lines)}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": {
                "type": "OBJECT",
                "properties": {
                    "subject": {"type": "STRING"},
                    "body": {"type": "STRING"},
                },
                "required": ["subject", "body"],
            },
            "temperature": 0.55 if mode in ("polish", "shorten") else 0.7,
        },
    }

    response_body = _generate_content(api_key, get_text_model(), payload, timeout=(10, 40))
    candidates = response_body.get("candidates") or []
    chunks: list[str] = []
    if isinstance(candidates, list) and candidates:
        parts = (candidates[0].get("content") or {}).get("parts") or []
        for part in parts:
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                chunks.append(part["text"])

    raw_text = "".join(chunks).strip()
    if not raw_text:
        raise GeminiIntegrationError("Google Gemini returned an empty email draft.", status_code=503)

    try:
        parsed = json.loads(raw_text)
    except (json.JSONDecodeError, TypeError) as exc:
        raise GeminiIntegrationError(
            "Google Gemini returned an invalid email response.", status_code=503
        ) from exc

    if not isinstance(parsed, dict):
        raise GeminiIntegrationError(
            "Google Gemini returned an invalid email response.", status_code=503
        )

    out_subject = str(parsed.get("subject") or subject or "").strip()[:500]
    out_body = str(parsed.get("body") or body or "").strip()
    if not out_body:
        raise GeminiIntegrationError("Google Gemini returned an empty email body.", status_code=503)

    return {"subject": out_subject, "body": out_body}
