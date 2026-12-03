"""Per-policy Certificate of Insurance (COI) tracking, renewal batch reissue, and delivery."""

from __future__ import annotations

import os
import re
import smtplib
from datetime import datetime
from email.errors import HeaderParseError
from email.utils import formataddr
from typing import Any

import sqlalchemy as sa
import structlog
from sqlalchemy.orm import Session, joinedload

import models
from app.db import utc_now
from app.extensions import db
from app.services.email.email_delivery_service import (
    EmailDeliveryError,
    build_eml_draft,
    build_mime_message,
    is_smtp_configured,
    load_authorized_documents,
    record_email_log_and_activity,
    resolve_brand_profile,
)
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.utils.core.audit import create_audit_log
from app.utils.core.settings_service import app_now
from app.utils.documents.document_service import DocumentService
from app.utils.documents.email_renderer import (
    build_broker_context,
    render_branded_email_html,
)

logger = structlog.get_logger(__name__)

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_VALID_MANUAL_STATUSES = frozenset({"active", "inactive"})


def _iso_dt(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _quote_insurer_name(session: Session, quote: Any) -> str | None:
    cb = quote.commission_basis if isinstance(quote.commission_basis, dict) else {}
    name = (cb.get("company") or {}).get("name")
    if name:
        return str(name)
    if quote.insurance_company_id:
        company = session.get(models.InsuranceCompany, quote.insurance_company_id)
        if company is not None:
            return company.name
    return None


def serialize_certificate(
    session: Session,
    cert: models.PolicyRewriteCertificate,
    *,
    quote: Any | None = None,
) -> dict[str, Any]:
    quote_obj = quote or cert.quote or session.get(models.PolicyRewriteQuote, cert.quote_id)
    doc = cert.document or (
        session.get(models.Document, cert.document_id) if cert.document_id else None
    )
    issued_by = cert.issued_by or (
        session.get(models.User, cert.issued_by_user_id) if cert.issued_by_user_id else None
    )
    sent_by = cert.sent_by or (
        session.get(models.User, cert.sent_by_user_id) if cert.sent_by_user_id else None
    )
    return {
        "id": cert.id,
        "client_customer_code": cert.client_customer_code,
        "quote_id": cert.quote_id,
        "document_id": cert.document_id,
        "document_filename": doc.filename if doc is not None else None,
        "download_url": f"/api/documents/{cert.document_id}/download" if cert.document_id else None,
        "certificate_kind": cert.certificate_kind,
        "status": cert.status,
        "certificate_holder_id": cert.certificate_holder_id,
        "certificate_holder": cert.certificate_holder_snapshot,
        "additional_insured_id": cert.additional_insured_id,
        "additional_insured_same_as_holder": bool(cert.additional_insured_same_as_holder),
        "additional_insured": cert.additional_insured_snapshot,
        "description_line1": cert.description_line1,
        "description_line2": cert.description_line2,
        "cancellation_notice_days": cert.cancellation_notice_days,
        "custom_coverages": list(cert.custom_coverages or []),
        "broker_fax": cert.broker_fax,
        "reissued_from_id": cert.reissued_from_id,
        "superseded_by_id": cert.superseded_by_id,
        "delivery_email": cert.delivery_email,
        "delivery_method": cert.delivery_method,
        "sent_at": _iso_dt(cert.sent_at),
        "sent_by_email": sent_by.email if sent_by is not None else None,
        "issued_at": _iso_dt(cert.issued_at),
        "issued_by_email": issued_by.email if issued_by is not None else None,
        "notes": cert.notes,
        "policy_number": quote_obj.policy_number if quote_obj is not None else None,
        "policy_start_date": (
            quote_obj.start_date.isoformat() if quote_obj and quote_obj.start_date else None
        ),
        "policy_expiry_date": (
            quote_obj.expiry_date.isoformat() if quote_obj and quote_obj.expiry_date else None
        ),
        "insurer_name": _quote_insurer_name(session, quote_obj) if quote_obj is not None else None,
    }


def record_commercial_liability_certificate(
    session: Session,
    *,
    quote: Any,
    document: Any,
    certificate_holder_id: int | None,
    certificate_holder_snapshot: dict[str, Any] | None,
    additional_insured_id: int | None,
    additional_insured_same_as_holder: bool,
    additional_insured_snapshot: dict[str, Any] | None,
    description_line1: str | None,
    description_line2: str | None,
    cancellation_notice_days: str | int | None,
    custom_coverages: list[dict[str, Any]] | None,
    broker_fax: str | None,
    actor: models.User | None = None,
    reissued_from_id: int | None = None,
    supersede_previous: bool = True,
    delivery_email: str | None = None,
    notes: str | None = None,
) -> models.PolicyRewriteCertificate:
    """Persist a tracked COI record alongside a newly generated PDF document."""
    source_cert: models.PolicyRewriteCertificate | None = None
    if reissued_from_id is not None:
        source_cert = session.execute(
            sa.select(models.PolicyRewriteCertificate)
            .where(
                models.PolicyRewriteCertificate.id == reissued_from_id,
                models.PolicyRewriteCertificate.client_customer_code == quote.client_customer_code,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        ).scalar_one_or_none()
        if source_cert is None:
            raise PolicyRewriteQuoteError(
                "The previous certificate selected for reissue was not found on this account.",
                404,
            )

    cleaned_notice = (
        str(cancellation_notice_days).strip()[:16]
        if cancellation_notice_days is not None and str(cancellation_notice_days).strip()
        else None
    )
    cleaned_email = (delivery_email or "").strip()[:255] or None
    if cleaned_email is not None and not _EMAIL_RE.match(cleaned_email):
        raise PolicyRewriteQuoteError("Enter a valid delivery email address.", 422)
    if cleaned_email is None and source_cert is not None and source_cert.delivery_email:
        cleaned_email = source_cert.delivery_email

    cert = models.PolicyRewriteCertificate(
        client_customer_code=quote.client_customer_code,
        quote_id=quote.id,
        document_id=document.id,
        certificate_kind="commercial_liability",
        status="active",
        certificate_holder_id=certificate_holder_id,
        certificate_holder_snapshot=certificate_holder_snapshot,
        additional_insured_id=(
            certificate_holder_id if additional_insured_same_as_holder else additional_insured_id
        ),
        additional_insured_same_as_holder=bool(additional_insured_same_as_holder),
        additional_insured_snapshot=additional_insured_snapshot,
        description_line1=(description_line1 or "").strip()[:500] or None,
        description_line2=(description_line2 or "").strip()[:500] or None,
        cancellation_notice_days=cleaned_notice,
        custom_coverages=list(custom_coverages or []),
        broker_fax=(broker_fax or "").strip()[:64] or None,
        reissued_from_id=source_cert.id if source_cert is not None else None,
        delivery_email=cleaned_email,
        issued_at=utc_now(),
        issued_by_user_id=actor.id if actor is not None else None,
        notes=(notes or "").strip() or None,
    )
    session.add(cert)
    session.flush()

    if source_cert is not None and supersede_previous and source_cert.status == "active":
        source_cert.status = "superseded"
        source_cert.superseded_by_id = cert.id
        source_cert.updated_at = utc_now()
        session.flush()

    return cert


def list_quote_certificates(
    session: Session,
    quote: Any,
) -> dict[str, Any]:
    """List COIs on ``quote`` plus eligible prior-term COIs if ``quote`` is a renewal."""
    status_order = sa.case(
        (models.PolicyRewriteCertificate.status == "active", 0),
        (models.PolicyRewriteCertificate.status == "inactive", 1),
        (models.PolicyRewriteCertificate.status == "superseded", 2),
        else_=3,
    )
    current_rows = list(
        session.execute(
            sa.select(models.PolicyRewriteCertificate)
            .options(
                joinedload(models.PolicyRewriteCertificate.document),
                joinedload(models.PolicyRewriteCertificate.issued_by),
                joinedload(models.PolicyRewriteCertificate.sent_by),
            )
            .where(models.PolicyRewriteCertificate.quote_id == quote.id)
            .order_by(status_order, models.PolicyRewriteCertificate.issued_at.desc(), models.PolicyRewriteCertificate.id.desc())
        )
        .scalars()
        .all()
    )

    reissued_source_ids = {
        row.reissued_from_id for row in current_rows if row.reissued_from_id is not None
    }

    prior_rows: list[models.PolicyRewriteCertificate] = []
    prior_quote = None
    if quote.renewal_of_id:
        prior_quote = session.get(models.PolicyRewriteQuote, quote.renewal_of_id)
        if prior_quote is not None and prior_quote.client_customer_code == quote.client_customer_code:
            candidates = list(
                session.execute(
                    sa.select(models.PolicyRewriteCertificate)
                    .options(
                        joinedload(models.PolicyRewriteCertificate.document),
                        joinedload(models.PolicyRewriteCertificate.issued_by),
                        joinedload(models.PolicyRewriteCertificate.sent_by),
                    )
                    .where(
                        models.PolicyRewriteCertificate.quote_id == prior_quote.id,
                        models.PolicyRewriteCertificate.status == "active",
                    )
                    .order_by(models.PolicyRewriteCertificate.issued_at.desc(), models.PolicyRewriteCertificate.id.desc())
                )
                .scalars()
                .all()
            )
            prior_rows = [row for row in candidates if row.id not in reissued_source_ids]

    return {
        "quote_id": quote.id,
        "renewal_of_id": quote.renewal_of_id,
        "smtp_configured": is_smtp_configured(),
        "certificates": [serialize_certificate(session, row, quote=quote) for row in current_rows],
        "prior_term_certificates": [
            serialize_certificate(session, row, quote=prior_quote) for row in prior_rows
        ],
    }


def list_account_certificates(
    session: Session,
    customer_code: str,
) -> list[dict[str, Any]]:
    """List all tracked COIs for a single scoped account."""
    rows = list(
        session.execute(
            sa.select(models.PolicyRewriteCertificate)
            .options(
                joinedload(models.PolicyRewriteCertificate.quote),
                joinedload(models.PolicyRewriteCertificate.document),
                joinedload(models.PolicyRewriteCertificate.issued_by),
                joinedload(models.PolicyRewriteCertificate.sent_by),
            )
            .where(models.PolicyRewriteCertificate.client_customer_code == customer_code)
            .order_by(models.PolicyRewriteCertificate.issued_at.desc(), models.PolicyRewriteCertificate.id.desc())
        )
        .scalars()
        .all()
    )
    return [serialize_certificate(session, row) for row in rows]


def list_active_certificates_for_quote(
    session: Session,
    quote_id: int,
) -> list[dict[str, Any]]:
    """Return compact active COI rows for cancellation E&O notice alerts.

    Also includes COIs that were early-superseded only by a renewal COI whose
    renewal term has not yet taken effect so cancellation alerts are never lost.
    """
    today_local = app_now().date()
    successor_cert = sa.orm.aliased(models.PolicyRewriteCertificate)
    successor_quote = sa.orm.aliased(models.PolicyRewriteQuote)
    early_renewal_superseded = (
        sa.exists(
            sa.select(1)
            .select_from(successor_cert)
            .join(successor_quote, successor_quote.id == successor_cert.quote_id)
            .where(
                successor_cert.id == models.PolicyRewriteCertificate.superseded_by_id,
                successor_cert.quote_id != models.PolicyRewriteCertificate.quote_id,
                successor_quote.start_date > today_local,
            )
        )
    )
    rows = list(
        session.execute(
            sa.select(models.PolicyRewriteCertificate)
            .where(
                models.PolicyRewriteCertificate.quote_id == quote_id,
                sa.or_(
                    models.PolicyRewriteCertificate.status == "active",
                    sa.and_(
                        models.PolicyRewriteCertificate.status == "superseded",
                        early_renewal_superseded,
                    ),
                ),
            )
            .order_by(models.PolicyRewriteCertificate.issued_at.desc(), models.PolicyRewriteCertificate.id.desc())
        )
        .scalars()
        .all()
    )
    items: list[dict[str, Any]] = []
    for row in rows:
        holder = row.certificate_holder_snapshot if isinstance(row.certificate_holder_snapshot, dict) else {}
        add_ins = row.additional_insured_snapshot if isinstance(row.additional_insured_snapshot, dict) else {}
        items.append(
            {
                "id": row.id,
                "holder_name": holder.get("name") or "General Proof (No Holder Named)",
                "additional_insured_name": add_ins.get("name") or None,
                "cancellation_notice_days": row.cancellation_notice_days,
                "description_line1": row.description_line1,
                "delivery_email": row.delivery_email,
                "sent_at": _iso_dt(row.sent_at),
                "issued_at": _iso_dt(row.issued_at),
            }
        )
    return items


def mark_quote_certificates_cancelled(session: Session, quote_id: int) -> int:
    """Mark all active COIs on a cancelled policy term as ``cancelled``."""
    rows = list(
        session.execute(
            sa.select(models.PolicyRewriteCertificate).where(
                models.PolicyRewriteCertificate.quote_id == quote_id,
                models.PolicyRewriteCertificate.status == "active",
            )
        )
        .scalars()
        .all()
    )
    now = utc_now()
    for row in rows:
        row.status = "cancelled"
        row.updated_at = now
    if rows:
        session.flush()
    return len(rows)


def restore_quote_certificates(session: Session, quote_id: int) -> int:
    """Restore ``cancelled`` COIs back to ``active`` when a cancellation is rescinded/reinstated,
    unless the underlying policy term has already expired."""
    quote = session.get(models.PolicyRewriteQuote, quote_id)
    if quote is not None and quote.expiry_date is not None:
        from datetime import time
        from app.services.policy.rewrite_change_service import TORONTO

        expiry_instant = datetime.combine(quote.expiry_date, time(0, 1), TORONTO)
        if datetime.now(TORONTO) >= expiry_instant:
            return 0
    rows = list(
        session.execute(
            sa.select(models.PolicyRewriteCertificate).where(
                models.PolicyRewriteCertificate.quote_id == quote_id,
                models.PolicyRewriteCertificate.status == "cancelled",
            )
        )
        .scalars()
        .all()
    )
    now = utc_now()
    for row in rows:
        row.status = "active"
        row.updated_at = now
    if rows:
        session.flush()
    return len(rows)


def batch_reissue_certificates(
    session: Session,
    quote: Any,
    actor: models.User,
    items: list[dict[str, Any]],
    *,
    revision: Any | None = None,
    saved_quote: bool = True,
    version: int | None = None,
) -> list[dict[str, Any]]:
    """Batch-reissue selected prior COIs onto ``quote`` (typically a renewed term)."""
    from app.services.policy.rewrite_documents.commercial_liability_cert import (
        generate_and_track_commercial_liability_cert,
    )

    if not items:
        raise PolicyRewriteQuoteError("Select at least one certificate to reissue.", 422)

    if saved_quote:
        locked_quote = session.execute(
            sa.select(models.PolicyRewriteQuote)
            .where(models.PolicyRewriteQuote.id == quote.id)
            .with_for_update(read=True)
            .execution_options(populate_existing=True)
        ).scalar_one_or_none()
        if locked_quote is None:
            raise PolicyRewriteQuoteError("Policy not found.", 404)
        quote = locked_quote
        if version is not None and version != quote.version:
            raise PolicyRewriteQuoteError(
                "The saved policy or quote changed. Reload the page and try again.", 409
            )

    source_ids = [int(item["source_certificate_id"]) for item in items]
    if len(source_ids) != len(set(source_ids)):
        raise PolicyRewriteQuoteError("Each source certificate can only be reissued once per batch.", 422)

    # Pre-validate & lock all source certificates in deterministic ID order before writing any files.
    locked_sources = {
        row.id: row
        for row in session.execute(
            sa.select(models.PolicyRewriteCertificate)
            .where(
                models.PolicyRewriteCertificate.id.in_(source_ids),
                models.PolicyRewriteCertificate.client_customer_code == quote.client_customer_code,
            )
            .order_by(models.PolicyRewriteCertificate.id.asc())
            .with_for_update()
            .execution_options(populate_existing=True)
        ).scalars().all()
    }
    for source_id in source_ids:
        if source_id not in locked_sources:
            raise PolicyRewriteQuoteError(
                f"Certificate #{source_id} was not found on this account.", 404
            )

    created_pairs: list[tuple[Any, models.PolicyRewriteCertificate]] = []
    written_paths: list[str] = []
    try:
        for item in items:
            source = locked_sources[int(item["source_certificate_id"])]

            desc1 = (
                item["description_line1"]
                if "description_line1" in item and item["description_line1"] is not None
                else source.description_line1
            )
            desc2 = (
                item["description_line2"]
                if "description_line2" in item and item["description_line2"] is not None
                else source.description_line2
            )
            notice_days = (
                item["cancellation_notice_days"]
                if "cancellation_notice_days" in item and item["cancellation_notice_days"] is not None
                else source.cancellation_notice_days
            )
            delivery_email = (
                item["delivery_email"]
                if "delivery_email" in item and item["delivery_email"] is not None
                else source.delivery_email
            )

            # Keep valid FK IDs when contacts still exist, otherwise fall back to frozen snapshots.
            holder_id = source.certificate_holder_id
            if holder_id is not None and session.get(models.AdditionalInterest, holder_id) is None:
                holder_id = None
            add_ins_id = source.additional_insured_id
            if add_ins_id is not None and session.get(models.AdditionalInterest, add_ins_id) is None:
                add_ins_id = None

            document, cert = generate_and_track_commercial_liability_cert(
                quote,
                certificate_holder_id=holder_id,
                additional_insured_id=None if source.additional_insured_same_as_holder else add_ins_id,
                additional_insured_same_as_holder=bool(source.additional_insured_same_as_holder),
                holder_snapshot_fallback=source.certificate_holder_snapshot,
                additional_insured_snapshot_fallback=source.additional_insured_snapshot,
                description_line1=desc1,
                description_line2=desc2,
                cancellation_notice_days=notice_days,
                custom_coverages=list(source.custom_coverages or []),
                broker_fax=source.broker_fax,
                revision=revision,
                saved_quote=saved_quote,
                version=quote.version if saved_quote else None,
                actor=actor,
                reissued_from_id=source.id,
                supersede_previous=bool(item.get("supersede_previous", True)),
                delivery_email=delivery_email,
                notes=item.get("notes") or source.notes,
                commit=False,
            )
            if document.file_path:
                written_paths.append(document.file_path)
            created_pairs.append((document, cert))

        session.commit()
    except Exception:
        session.rollback()
        for rel_path in written_paths:
            DocumentService.resolve_stored_path(rel_path).unlink(missing_ok=True)
        raise

    return [
        {
            "certificate": serialize_certificate(session, cert, quote=quote),
            "document": document.to_dict(),
            "download_url": f"/api/documents/{document.id}/download",
        }
        for document, cert in created_pairs
    ]


def update_certificate(
    session: Session,
    *,
    quote: Any,
    certificate_id: int,
    status_value: str | None = None,
    delivery_email: str | None = None,
    notes: str | None = None,
    fields_set: set[str] | None = None,
) -> dict[str, Any]:
    cert = session.execute(
        sa.select(models.PolicyRewriteCertificate)
        .where(
            models.PolicyRewriteCertificate.id == certificate_id,
            models.PolicyRewriteCertificate.quote_id == quote.id,
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if cert is None:
        raise PolicyRewriteQuoteError("Certificate of insurance not found.", 404)

    changes: dict[str, Any] = {}
    provided = fields_set if fields_set is not None else set()

    if status_value is not None:
        if status_value not in _VALID_MANUAL_STATUSES:
            raise PolicyRewriteQuoteError(
                "Certificate status can only be changed to active or inactive.", 422
            )
        if cert.status == "superseded":
            raise PolicyRewriteQuoteError(
                "Superseded certificates cannot be changed. Reissue a new certificate instead.",
                409,
            )
        if cert.status == "cancelled":
            raise PolicyRewriteQuoteError(
                "Cancelled certificates cannot be manually reactivated. Restore the policy cancellation or issue a new certificate.",
                409,
            )
        changes["status"] = {"before": cert.status, "after": status_value}
        cert.status = status_value

    if "delivery_email" in provided:
        cleaned = (delivery_email or "").strip()[:255] or None
        if cleaned is not None and not _EMAIL_RE.match(cleaned):
            raise PolicyRewriteQuoteError("Enter a valid delivery email address.", 422)
        changes["delivery_email"] = {"before": cert.delivery_email, "after": cleaned}
        cert.delivery_email = cleaned

    if "notes" in provided:
        cleaned_notes = (notes or "").strip() or None
        changes["notes"] = {"before": cert.notes, "after": cleaned_notes}
        cert.notes = cleaned_notes

    if changes:
        cert.updated_at = utc_now()
        session.flush()
        create_audit_log(
            db,
            operation="update",
            entity_type="policy_rewrite_certificate",
            entity_id=cert.id,
            changes={"quote_id": quote.id, **changes},
            note="Updated tracked Certificate of Insurance.",
        )
        session.commit()

    return serialize_certificate(session, cert, quote=quote)


def _clean_header_value(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.replace("\r", " ").replace("\n", " ").strip()
    return cleaned or None


def _send_smtp_email(
    *,
    to_email: str,
    subject: str,
    body: str,
    cc_emails: list[str] | None = None,
    reply_to: str | None = None,
    from_name: str | None = None,
    html_body: str | None = None,
    attachments: list[Any] | None = None,
) -> None:
    gmail_user = os.environ.get("GMAIL_USER", "").strip()
    gmail_password = os.environ.get("GMAIL_APP_PASSWORD", "").strip()
    if not gmail_user or not gmail_password:
        raise RuntimeError("SMTP is not configured")

    safe_from_name = _clean_header_value(from_name)
    from_header = formataddr((safe_from_name, gmail_user)) if safe_from_name else gmail_user
    msg, envelope_recipients = build_mime_message(
        to_email=to_email,
        subject=_clean_header_value(subject) or "Certificate of Insurance",
        body=body,
        from_header=from_header,
        cc_emails=cc_emails,
        reply_to=_clean_header_value(reply_to),
        html_body=html_body,
        attachments=attachments,
    )
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as server:
        server.login(gmail_user, gmail_password)
        server.sendmail(gmail_user, envelope_recipients, msg.as_string())


def deliver_certificate(
    session: Session,
    *,
    quote: Any,
    certificate_id: int,
    actor: models.User,
    method: str,
    to_email: str,
    cc_emails: list[str] | None = None,
    subject: str | None = None,
    body: str | None = None,
    use_branded_html: bool = True,
) -> dict[str, Any]:
    """Send or export a tracked COI PDF and record delivery metadata + activity log."""
    cert = session.execute(
        sa.select(models.PolicyRewriteCertificate)
        .where(
            models.PolicyRewriteCertificate.id == certificate_id,
            models.PolicyRewriteCertificate.quote_id == quote.id,
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()
    if cert is None:
        raise PolicyRewriteQuoteError("Certificate of insurance not found.", 404)

    cleaned_to = (to_email or "").strip()
    if not cleaned_to or not _EMAIL_RE.match(cleaned_to) or "\r" in cleaned_to or "\n" in cleaned_to:
        raise PolicyRewriteQuoteError("Enter a valid recipient email address.", 422)

    cleaned_cc: list[str] = []
    for raw_cc in cc_emails or []:
        if not isinstance(raw_cc, str) or any(ch in raw_cc for ch in ("\r", "\n", ",", ";")):
            raise PolicyRewriteQuoteError("Each CC recipient must be a valid email address.", 422)
        addr = raw_cc.strip()
        if not addr:
            continue
        if not _EMAIL_RE.match(addr):
            raise PolicyRewriteQuoteError(f"Invalid CC email address: {addr}", 422)
        cleaned_cc.append(addr)
    if len(cleaned_cc) > 10:
        raise PolicyRewriteQuoteError("At most 10 CC recipients are allowed.", 422)

    holder_name = (
        (cert.certificate_holder_snapshot or {}).get("name")
        if isinstance(cert.certificate_holder_snapshot, dict)
        else None
    )
    policy_label = quote.policy_number or f"Policy #{quote.id}"
    resolved_subject = _clean_header_value(subject) or (
        f"Certificate of Insurance — {holder_name} ({policy_label})"
        if holder_name
        else f"Certificate of Insurance ({policy_label})"
    )
    resolved_body = (body or "").strip() or (
        "Hello,\n\n"
        f"Please find attached the Certificate of Insurance for policy {policy_label}"
        + (f" ({quote.start_date.isoformat()} to {quote.expiry_date.isoformat()})" if quote.start_date and quote.expiry_date else "")
        + ".\n\nPlease let us know if you need any wording updates or additional copies.\n\nBest regards,"
    )

    attachments = []
    if cert.document_id is not None:
        try:
            attachments = load_authorized_documents(session, actor, [cert.document_id])
        except EmailDeliveryError as exc:
            raise PolicyRewriteQuoteError(str(exc), exc.status_code) from exc
    elif method in ("smtp", "outlook_eml"):
        raise PolicyRewriteQuoteError(
            "The generated PDF for this certificate is no longer available to attach.", 409
        )

    eml_bytes: bytes | None = None
    eml_filename: str | None = None

    if method == "smtp":
        broker = build_broker_context(session, actor)
        brand = resolve_brand_profile(session, actor)
        html_body = render_branded_email_html(
            resolved_subject,
            resolved_body,
            brand=brand,
            broker=broker,
            use_branded_wrapper=use_branded_html,
        )
        try:
            _send_smtp_email(
                to_email=cleaned_to,
                subject=resolved_subject,
                body=resolved_body,
                cc_emails=cleaned_cc,
                reply_to=broker.get("broker_email") or None,
                from_name=broker.get("broker_name") or broker.get("brokerage_name") or None,
                html_body=html_body,
                attachments=attachments,
            )
        except (HeaderParseError, ValueError) as exc:
            raise PolicyRewriteQuoteError("Invalid email header value in recipient or subject.", 422) from exc
        except RuntimeError as exc:
            raise PolicyRewriteQuoteError(
                "Direct email delivery (SMTP) is not configured. Use Download Outlook Draft (.eml) instead.",
                503,
            ) from exc
        except smtplib.SMTPException as exc:
            logger.exception("rewrite.certificate.smtp_error", certificate_id=cert.id, actor_id=actor.id)
            raise PolicyRewriteQuoteError("Failed to send the certificate email via SMTP.", 502) from exc
    elif method == "outlook_eml":
        try:
            eml_bytes, eml_filename = build_eml_draft(
                session=session,
                actor=actor,
                to_email=cleaned_to,
                subject=resolved_subject,
                body=resolved_body,
                cc_emails=cleaned_cc,
                attachments=attachments,
                use_branded_html=use_branded_html,
            )
        except (HeaderParseError, ValueError) as exc:
            raise PolicyRewriteQuoteError("Invalid email header value in recipient or subject.", 422) from exc
    elif method != "external":
        raise PolicyRewriteQuoteError("Unsupported certificate delivery method.", 422)

    now = utc_now()
    cert.delivery_email = cleaned_to[:255]
    cert.delivery_method = method
    cert.sent_at = now
    cert.sent_by_user_id = actor.id
    cert.updated_at = now

    log_status = "draft_exported" if method == "outlook_eml" else "sent"
    email_log, activity = record_email_log_and_activity(
        session,
        actor,
        delivery_method="outlook_eml" if method == "outlook_eml" else ("smtp" if method == "smtp" else "outlook_desktop"),
        to_email=cleaned_to,
        cc_emails=cleaned_cc,
        subject=resolved_subject,
        body=resolved_body,
        customer_code=quote.client_customer_code,
        policy_id=quote.id,
        template_key="certificate_of_insurance",
        attachments=attachments,
        status_value=log_status,
        log_activity=True,
    )

    create_audit_log(
        db,
        operation="deliver",
        entity_type="policy_rewrite_certificate",
        entity_id=cert.id,
        changes={
            "quote_id": quote.id,
            "method": method,
            "to_email": cleaned_to,
            "document_id": cert.document_id,
        },
        note=f"Certificate of Insurance delivered ({method}).",
    )
    session.commit()

    return {
        "certificate": serialize_certificate(session, cert, quote=quote),
        "email_log_id": email_log.id,
        "activity_id": activity.id if activity is not None else None,
        "eml_bytes": eml_bytes,
        "eml_filename": eml_filename,
    }
