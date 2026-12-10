"""FastAPI router for Google Contacts integration (Track C, Slice C2).

Replaces ``app/api/google_contacts.py`` with native FastAPI routes, Pydantic v2
validation, IAM RBAC (``clients.read`` / ``clients.write``), branch/member
visibility scoping, batch contact serialization (eliminating N+1 queries),
structured logging, and ``AuditLog`` entries.

Key bugs & security gaps fixed during migration:
- Added ``birthdays`` to Google People API ``personFields`` during ``POST /sync``
  so ``google_dob`` is actually populated instead of silently empty.
- Enforced IAM RBAC (``clients.read`` on reads, ``clients.write`` on mutations).
- Closed cross-branch IDOR on ``POST /{id}/link-member`` & ``GET /by-member/{id}``
  by verifying member accessibility within the actor's scope.
- Closed cross-user contact leak on ``GET /by-client/{customer_code}`` by
  scoping returned ``GoogleContact`` rows to ``user_id == actor.id``.
- Fixed ``DELETE /{id}``, ``POST /{id}/reject``, and ``POST /{id}/reset`` to
  clear ``AccountMember.google_contact_id`` and ``InsuranceCompany.google_contact_id``
  (plus ``matched_insurance_company_id``) cleanly before mutating/deleting.
- Cleared stale reverse-links on other ``GoogleContact`` rows when re-linking a
  member or insurance company.
- Replaced per-row N+1 queries in ``_contact_to_dict`` with batch account &
  insurance-company lookups.
"""

from __future__ import annotations

import contextlib
from datetime import UTC, date, datetime
from typing import Any

import sqlalchemy as sa
import structlog
from fastapi import Body, Depends, Query, status
from fastapi.responses import JSONResponse
from google.auth.exceptions import RefreshError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

import models
from app.extensions import db
from app.fastapi_deps import get_db, require_permission
from app.routers.base import create_router
from app.schemas.google_contacts import (
    ApproveContactRequest,
    ClientLinkedGoogleContactsResponse,
    ContactMatchesResponse,
    CreateAndLinkCompanyRequest,
    CreateAndLinkMemberRequest,
    GoogleContactDeleteResponse,
    GoogleContactEnvelopeResponse,
    GoogleContactOptionalEnvelopeResponse,
    GoogleContactsListResponse,
    GoogleContactsSyncResponse,
    LinkCompanyRequest,
    LinkMemberRequest,
    SyncUpdateRequest,
    SyncUpdateResponse,
)
from app.services import member_service
from app.services.auth.rbac import account_in_scope, apply_account_visibility, user_is_admin
from app.services.google import oauth_service
from app.services.google.oauth_service import GoogleReauthRequired
from app.utils.core.audit import create_audit_log
from app.utils.core.optimistic_locking import (
    VersionMismatchError,
    check_version,
    required_version,
)
from app.validation import DomainValidationError

logger = structlog.get_logger(__name__)

router = create_router(prefix="/api/google-contacts", tags=["google-contacts"])

_GoogleContactModel: Any = models.GoogleContact


def _utcnow_naive() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _reauth_response(message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_403_FORBIDDEN,
        content={"success": False, "error": "REAUTH_REQUIRED", "message": message},
    )


def _version_conflict_json(exc: VersionMismatchError) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "success": False,
            "error": "Version conflict",
            "message": "The record changed. Reload and review before retrying.",
            "current_version": exc.current_version,
            "provided_version": exc.provided_version,
        },
    )


def _stale_conflict_json() -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={
            "success": False,
            "error": "Version conflict",
            "message": "A record changed while this request was saving. Reload and review before retrying.",
        },
    )


def _member_accessible(session: Session, user: models.User, member: Any) -> bool:
    """Match Track A member scope: unscoped for admins/view-all or orphan members,
    otherwise at least one active linked account must be in the actor's scope."""
    if user_is_admin(user) or bool(getattr(user, "can_view_all_clients", False)):
        return True
    active_links = (
        session.execute(
            sa.select(models.AccountMemberLink).where(
                models.AccountMemberLink.member_id == member.id,
                models.AccountMemberLink.end_date.is_(None),
            )
        )
        .scalars()
        .all()
    )
    if not active_links:
        return True
    codes = {link.customer_code for link in active_links}
    accounts = (
        session.execute(
            sa.select(models.Account).where(models.Account.customer_code.in_(codes))
        )
        .scalars()
        .all()
    )
    return any(account_in_scope(user, account) for account in accounts)


def _normalize_phone(value: str) -> str:
    """Strip all non-digit characters and return last 10 digits."""
    digits = "".join(c for c in (value or "") if c.isdigit())
    return digits[-10:] if len(digits) >= 10 else digits


def _fuzzy_match_clients(
    session: Session,
    contact: Any,
    user: models.User,
    limit: int = 8,
) -> list[dict[str, Any]]:
    """Score active accounts in ``user``'s RBAC scope against the Google contact."""
    from rapidfuzz import fuzz

    contact_name = (
        contact.display_name
        or f"{contact.given_name or ''} {contact.family_name or ''}".strip()
    ).lower()
    contact_emails = {
        e.get("value", "").lower() for e in (contact.emails or []) if isinstance(e, dict) and e.get("value")
    }
    contact_phones = {
        _normalize_phone(p.get("value", ""))
        for p in (contact.phone_numbers or [])
        if isinstance(p, dict) and p.get("value")
    }
    contact_phones.discard("")

    clients_stmt = apply_account_visibility(
        sa.select(models.Account).where(models.Account.active.is_(True)),
        user,
    )
    clients = session.execute(clients_stmt).scalars().all()
    if not clients:
        return []

    links = session.execute(
        sa.select(models.AccountMemberLink, models.AccountMember)
        .join(
            models.AccountMember,
            models.AccountMember.id == models.AccountMemberLink.member_id,
        )
        .where(
            models.AccountMemberLink.customer_code.in_([c.customer_code for c in clients]),
            models.AccountMemberLink.end_date.is_(None),
        )
    ).all()

    member_emails: dict[str, set[str]] = {}
    member_phones: dict[str, set[str]] = {}
    member_names: dict[str, list[str]] = {}

    for link, member in links:
        code = link.customer_code
        for e in member.emails or []:
            if isinstance(e, dict) and e.get("email"):
                member_emails.setdefault(code, set()).add(str(e["email"]).lower())
        for p in member.phones or []:
            if isinstance(p, dict) and p.get("number"):
                normalised = _normalize_phone(str(p["number"]))
                if normalised:
                    member_phones.setdefault(code, set()).add(normalised)
        if link.member_type == "entity" and member.company_name:
            member_names.setdefault(code, []).append(str(member.company_name).lower())
        elif member.first_name or member.last_name:
            full = f"{member.first_name or ''} {member.last_name or ''}".strip().lower()
            if full:
                member_names.setdefault(code, []).append(full)

    candidates: list[dict[str, Any]] = []
    for client in clients:
        code = client.customer_code
        score = 0.0
        reasons: list[str] = []

        if contact_emails & member_emails.get(code, set()):
            score = 1.0
            reasons.append("Email match")

        if score < 0.90 and (contact_phones & member_phones.get(code, set())):
            score = max(score, 0.90)
            reasons.append("Phone match")

        if score < 0.90 and contact_name:
            best_name_score = 0.0
            for name_str in member_names.get(code, []):
                ratio = fuzz.token_sort_ratio(contact_name, name_str) / 100.0
                if ratio > best_name_score:
                    best_name_score = ratio
            if best_name_score >= 0.55:
                score = max(score, best_name_score)
                reasons.append(f"Name {int(best_name_score * 100)}%")

        if score >= 0.50:
            display_email = next(iter(member_emails.get(code, ())), None)
            display_phone = next(iter(member_phones.get(code, ())), None)
            candidates.append(
                {
                    "customer_code": code,
                    "name": client.name,
                    "company_name": client.name if client.customer_type == "commercial" else None,
                    "email": display_email,
                    "phone": display_phone,
                    "customer_type": client.customer_type,
                    "score": round(score, 3),
                    "reasons": reasons,
                }
            )

    candidates.sort(key=lambda item: float(item["score"]), reverse=True)
    return candidates[:limit]


def _contact_search_score(contact: Any, query: str) -> float:
    """Fuzzy relevance score (0-1) of a contact against a free-text query."""
    from rapidfuzz import fuzz

    name = (
        contact.display_name
        or f"{contact.given_name or ''} {contact.family_name or ''}".strip()
    ).lower()
    org = (contact.organization or "").lower()
    emails = " ".join(
        e.get("value", "")
        for e in (contact.emails or [])
        if isinstance(e, dict) and e.get("value")
    ).lower()
    phones_digits = "".join(
        c
        for c in " ".join(
            p.get("value", "")
            for p in (contact.phone_numbers or [])
            if isinstance(p, dict)
        )
        if c.isdigit()
    )
    query_digits = "".join(c for c in query if c.isdigit())

    score = 0.0
    if query in name or query in org or query in emails:
        score = max(score, 0.95)
    if name:
        score = max(score, fuzz.partial_ratio(query, name) / 100.0)
        score = max(score, fuzz.token_sort_ratio(query, name) / 100.0)
    if org:
        score = max(score, (fuzz.partial_ratio(query, org) / 100.0) * 0.9)
    if query_digits and len(query_digits) >= 3 and query_digits in phones_digits:
        score = max(score, 0.9)

    return score


def _backfill_member_from_google(member: Any, gc: Any) -> None:
    """Fill in blank member contact fields from a linked Google contact."""
    if not (member.phones or []) and gc.phone_numbers:
        member.phones = [
            {"type": p.get("type") or "mobile", "number": p["value"]}
            for p in gc.phone_numbers
            if isinstance(p, dict) and p.get("value")
        ]
    if not (member.emails or []) and gc.emails:
        member.emails = [
            {"type": e.get("type") or "personal", "email": e["value"]}
            for e in gc.emails
            if isinstance(e, dict) and e.get("value")
        ]
    if not (member.addresses or []) and any(
        (gc.google_address1, gc.google_city, gc.google_province, gc.google_postal_code)
    ):
        member.addresses = [
            {
                "type": "mailing",
                "is_primary": True,
                "address1": gc.google_address1,
                "address2": None,
                "city": gc.google_city,
                "province": gc.google_province,
                "postal_code": gc.google_postal_code,
            }
        ]
    if not member.dob and gc.google_dob:
        member.dob = gc.google_dob


def _serialize_contacts(session: Session, contacts: list[Any]) -> list[dict[str, Any]]:
    """Batch-serialize ``GoogleContact`` rows without N+1 Account/Company queries."""
    if not contacts:
        return []

    account_codes: set[str] = set()
    company_ids: set[int] = set()
    for c in contacts:
        if c.matched_client_id:
            account_codes.add(c.matched_client_id)
        if c.best_candidate_id:
            account_codes.add(c.best_candidate_id)
        if c.matched_insurance_company_id:
            company_ids.add(int(c.matched_insurance_company_id))

    account_names: dict[str, str] = {}
    if account_codes:
        rows = session.execute(
            sa.select(models.Account.customer_code, models.Account.name).where(
                models.Account.customer_code.in_(account_codes)
            )
        ).all()
        account_names = {str(code): str(name) for code, name in rows}

    company_names: dict[int, str] = {}
    if company_ids:
        rows = session.execute(
            sa.select(models.InsuranceCompany.id, models.InsuranceCompany.name).where(
                models.InsuranceCompany.id.in_(company_ids)
            )
        ).all()
        company_names = {int(cid): str(name) for cid, name in rows}

    serialized: list[dict[str, Any]] = []
    for c in contacts:
        comp_id = int(c.matched_insurance_company_id) if c.matched_insurance_company_id else None
        serialized.append(
            {
                "id": c.id,
                "google_resource_name": c.google_resource_name,
                "display_name": c.display_name,
                "given_name": c.given_name,
                "family_name": c.family_name,
                "organization": c.organization,
                "photo_url": c.photo_url,
                "emails": c.emails or [],
                "phone_numbers": c.phone_numbers or [],
                "google_address1": c.google_address1,
                "google_city": c.google_city,
                "google_province": c.google_province,
                "google_postal_code": c.google_postal_code,
                "google_dob": c.google_dob.isoformat() if c.google_dob else None,
                "synced_at": c.synced_at.isoformat() if c.synced_at else None,
                "match_status": c.match_status,
                "match_score": c.match_score,
                "matched_client_id": c.matched_client_id,
                "matched_client_name": account_names.get(c.matched_client_id) if c.matched_client_id else None,
                "matched_member_id": c.matched_member_id,
                "best_candidate_id": c.best_candidate_id,
                "best_candidate_name": account_names.get(c.best_candidate_id) if c.best_candidate_id else None,
                "matched_insurance_company_id": comp_id if comp_id in company_names else None,
                "matched_insurance_company_name": company_names.get(comp_id) if comp_id else None,
            }
        )
    return serialized


def _serialize_contact(session: Session, contact: Any) -> dict[str, Any]:
    return _serialize_contacts(session, [contact])[0]


def _clear_contact_links(session: Session, contact_id: int) -> tuple[int, int]:
    """Clear reverse ``google_contact_id`` pointers on members and insurers."""
    member_result: Any = session.execute(
        sa.update(models.AccountMember)
        .where(models.AccountMember.google_contact_id == contact_id)
        .values(google_contact_id=None)
    )
    company_result: Any = session.execute(
        sa.update(models.InsuranceCompany)
        .where(models.InsuranceCompany.google_contact_id == contact_id)
        .values(google_contact_id=None)
    )
    return int(member_result.rowcount or 0), int(company_result.rowcount or 0)


def _handle_people_api_error(
    session: Session,
    user: models.User,
    exc: Exception,
    *,
    action: str,
    check_scope: bool = False,
) -> JSONResponse:
    session.rollback()
    if isinstance(exc, RefreshError):
        try:
            oauth_service.handle_refresh_error(user, exc)
        except GoogleReauthRequired as reauth_exc:
            return _reauth_response(str(reauth_exc))
    logger.exception("google_contacts.people_api_error", action=action, user_id=user.id)
    err_str = str(exc)
    if "invalid_grant" in err_str or "Token has been expired or revoked" in err_str:
        oauth_service.clear_tokens(user)
        return _reauth_response(
            "Your Google account connection has expired or been revoked. "
            "Please go to Account Settings, disconnect your Google account, then reconnect it."
        )
    if check_scope and any(
        kw in err_str for kw in ("403", "PERMISSION_DENIED", "insufficient", "forbidden")
    ):
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={
                "success": False,
                "error": "INSUFFICIENT_SCOPE",
                "message": (
                    "Google account needs re-authorization with contacts write permission. "
                    "Please disconnect and reconnect your Google account."
                ),
            },
        )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"success": False, "error": f"Google Contacts {action} failed"},
    )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.post("/sync", response_model=GoogleContactsSyncResponse)
def sync_contacts(
    user: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    """Pull all contacts from Google People API and upsert into ``google_contact``."""
    if not user.google_calendar_refresh_token:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"success": False, "error": "Google account not connected"},
        )

    try:
        creds = oauth_service.get_credentials(user)
    except GoogleReauthRequired as exc:
        return _reauth_response(str(exc))

    if not creds:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"success": False, "error": "Google token expired — please reconnect"},
        )

    now = _utcnow_naive()
    page_token: str | None = None
    try:
        from googleapiclient.discovery import build

        service = build("people", "v1", credentials=creds)
        created = 0
        updated = 0
        seen_resource_names: set[str] = set()

        while True:
            kwargs: dict[str, Any] = {
                "resourceName": "people/me",
                "pageSize": 1000,
                "personFields": "names,emailAddresses,phoneNumbers,organizations,photos,addresses,birthdays",
            }
            if page_token:
                kwargs["pageToken"] = page_token

            resp = service.people().connections().list(**kwargs).execute()
            connections = resp.get("connections", [])

            for person in connections:
                resource_name = person.get("resourceName", "")
                if not resource_name:
                    continue
                seen_resource_names.add(resource_name)

                names = person.get("names", [])
                display_name = names[0].get("displayName") if names else None
                given_name = names[0].get("givenName") if names else None
                family_name = names[0].get("familyName") if names else None

                orgs = person.get("organizations", [])
                organization = orgs[0].get("name") if orgs else None

                photos = person.get("photos", [])
                photo_url = photos[0].get("url") if photos else None

                addrs = person.get("addresses", [])
                addr0 = addrs[0] if addrs else {}
                google_address1 = (
                    (addr0.get("streetAddress") or addr0.get("formattedValue") or "")
                    .split("\n")[0]
                    .strip()
                    or None
                )
                google_city = addr0.get("city") or None
                google_province = addr0.get("region") or None
                google_postal_code = addr0.get("postalCode") or None

                google_dob: date | None = None
                birthdays = person.get("birthdays", [])
                if birthdays:
                    bday = birthdays[0].get("date", {})
                    y, m_val, d_val = bday.get("year"), bday.get("month"), bday.get("day")
                    if y and m_val and d_val:
                        with contextlib.suppress(ValueError, TypeError):
                            google_dob = date(int(y), int(m_val), int(d_val))

                emails = [
                    {"value": e.get("value", ""), "type": e.get("type", "")}
                    for e in person.get("emailAddresses", [])
                ]
                phones = [
                    {"value": p.get("value", ""), "type": p.get("type", "")}
                    for p in person.get("phoneNumbers", [])
                ]

                existing = session.execute(
                    sa.select(models.GoogleContact).where(
                        models.GoogleContact.user_id == user.id,
                        models.GoogleContact.google_resource_name == resource_name,
                    )
                ).scalar_one_or_none()

                if existing is not None:
                    existing.display_name = display_name
                    existing.given_name = given_name
                    existing.family_name = family_name
                    existing.organization = organization
                    existing.photo_url = photo_url
                    existing.emails = emails
                    existing.phone_numbers = phones
                    existing.google_address1 = google_address1
                    existing.google_city = google_city
                    existing.google_province = google_province
                    existing.google_postal_code = google_postal_code
                    existing.google_dob = google_dob
                    existing.synced_at = now
                    existing.updated_at = now
                    updated += 1
                    if existing.matched_member_id:
                        linked_member = session.get(models.AccountMember, existing.matched_member_id)
                        if linked_member is not None:
                            _backfill_member_from_google(linked_member, existing)
                else:
                    contact: Any = _GoogleContactModel()
                    contact.user_id = user.id
                    contact.google_resource_name = resource_name
                    contact.display_name = display_name
                    contact.given_name = given_name
                    contact.family_name = family_name
                    contact.organization = organization
                    contact.photo_url = photo_url
                    contact.emails = emails
                    contact.phone_numbers = phones
                    contact.google_address1 = google_address1
                    contact.google_city = google_city
                    contact.google_province = google_province
                    contact.google_postal_code = google_postal_code
                    contact.google_dob = google_dob
                    contact.synced_at = now
                    contact.match_status = "pending"
                    contact.created_at = now
                    contact.updated_at = now
                    session.add(contact)
                    created += 1

            page_token = resp.get("nextPageToken")
            if not page_token:
                break

        stale_stmt = sa.select(models.GoogleContact).where(
            models.GoogleContact.user_id == user.id
        )
        if seen_resource_names:
            stale_stmt = stale_stmt.where(
                models.GoogleContact.google_resource_name.notin_(seen_resource_names)
            )
        stale = session.execute(stale_stmt).scalars().all()
        deleted = len(stale)
        unlinked_members = 0
        for stale_contact in stale:
            unlinked, _ = _clear_contact_links(session, stale_contact.id)
            unlinked_members += unlinked
            session.delete(stale_contact)

        session.commit()
        logger.info(
            "google_contacts.sync.succeeded",
            user_id=user.id,
            created=created,
            updated=updated,
            deleted=deleted,
            unlinked_members=unlinked_members,
        )

        return {
            "success": True,
            "data": {
                "created": created,
                "updated": updated,
                "deleted": deleted,
                "unlinked_members": unlinked_members,
                "total": created + updated,
            },
        }
    except Exception as exc:
        return _handle_people_api_error(session, user, exc, action="sync")


def _list_contacts_impl(
    session: Session,
    user: models.User,
    *,
    status_filter: str,
    search: str,
    sort: str,
    order: str | None,
    page: int,
    per_page: int,
) -> dict[str, Any]:
    effective_order = order or ("asc" if sort == "name" else "desc")
    clean_search = search.strip().lower()
    clamped_page = max(1, page)
    clamped_per_page = min(1000, max(1, per_page))

    stmt = sa.select(models.GoogleContact).where(models.GoogleContact.user_id == user.id)
    if status_filter != "all":
        stmt = stmt.where(models.GoogleContact.match_status == status_filter)

    if not clean_search:
        if sort == "match_score":
            score_col: Any = models.GoogleContact.match_score
            stmt = stmt.order_by(
                score_col.desc().nullslast()
                if effective_order == "desc"
                else score_col.asc().nullsfirst()
            )
        else:
            stmt = stmt.order_by(models.GoogleContact.display_name)

    contacts = list(session.execute(stmt).scalars().all())

    if clean_search:
        scored = [(c, _contact_search_score(c, clean_search)) for c in contacts]
        contacts = [
            c
            for c, score in sorted(scored, key=lambda pair: pair[1], reverse=True)
            if score >= 0.55
        ]

    total = len(contacts)
    start_idx = (clamped_page - 1) * clamped_per_page
    page_contacts = contacts[start_idx : start_idx + clamped_per_page]

    return {
        "success": True,
        "data": {
            "contacts": _serialize_contacts(session, page_contacts),
            "total": total,
            "page": clamped_page,
            "per_page": clamped_per_page,
        },
    }


@router.get("/", response_model=GoogleContactsListResponse)
def list_contacts(
    status_filter: str = Query(default="all", alias="status"),
    search: str = Query(default=""),
    sort: str = Query(default="name"),
    order: str | None = Query(default=None),
    page: int = Query(default=1),
    per_page: int = Query(default=50),
    user: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    """List synced Google contacts for the current user."""
    return _list_contacts_impl(
        session,
        user,
        status_filter=status_filter,
        search=search,
        sort=sort,
        order=order,
        page=page,
        per_page=per_page,
    )


@router.get("", response_model=GoogleContactsListResponse, include_in_schema=False)
def list_contacts_no_slash(
    status_filter: str = Query(default="all", alias="status"),
    search: str = Query(default=""),
    sort: str = Query(default="name"),
    order: str | None = Query(default=None),
    page: int = Query(default=1),
    per_page: int = Query(default=50),
    user: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    return _list_contacts_impl(
        session,
        user,
        status_filter=status_filter,
        search=search,
        sort=sort,
        order=order,
        page=page,
        per_page=per_page,
    )


@router.get("/by-member/{member_id}", response_model=GoogleContactOptionalEnvelopeResponse)
def get_contact_for_member(
    member_id: int,
    user: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    """Return the current user's GoogleContact linked to this Member, or null."""
    member = session.get(models.AccountMember, member_id)
    if member is not None and not _member_accessible(session, user, member):
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Member not found"},
        )

    contact = session.execute(
        sa.select(models.GoogleContact).where(
            models.GoogleContact.user_id == user.id,
            models.GoogleContact.matched_member_id == member_id,
        )
    ).scalar_one_or_none()
    return {"success": True, "data": _serialize_contact(session, contact) if contact else None}


@router.get("/by-company/{company_id}", response_model=GoogleContactOptionalEnvelopeResponse)
def get_contact_for_company(
    company_id: int,
    user: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    """Return the current user's GoogleContact linked to this InsuranceCompany, or null."""
    contact = session.execute(
        sa.select(models.GoogleContact).where(
            models.GoogleContact.user_id == user.id,
            models.GoogleContact.matched_insurance_company_id == company_id,
        )
    ).scalar_one_or_none()
    return {"success": True, "data": _serialize_contact(session, contact) if contact else None}


@router.get("/by-client/{customer_code}", response_model=ClientLinkedGoogleContactsResponse)
def get_contacts_for_client(
    customer_code: str,
    user: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    """Return the current user's GoogleContacts linked to active members of this client."""
    client = session.get(models.Account, customer_code)
    if client is None or not account_in_scope(user, client):
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Client not found"},
        )

    links = session.execute(
        sa.select(models.AccountMemberLink, models.AccountMember)
        .join(
            models.AccountMember,
            models.AccountMember.id == models.AccountMemberLink.member_id,
        )
        .where(
            models.AccountMemberLink.customer_code == customer_code,
            models.AccountMemberLink.end_date.is_(None),
            models.AccountMember.google_contact_id.is_not(None),
        )
    ).all()

    members = [m for _link, m in links]
    link_type_by_gc_id = {m.google_contact_id: link.member_type for link, m in links}
    gc_ids = [m.google_contact_id for m in members if m.google_contact_id is not None]

    contacts = (
        list(
            session.execute(
                sa.select(models.GoogleContact)
                .where(
                    models.GoogleContact.id.in_(gc_ids),
                    models.GoogleContact.user_id == user.id,
                )
                .order_by(models.GoogleContact.display_name)
            )
            .scalars()
            .all()
        )
        if gc_ids
        else []
    )

    member_map = {m.google_contact_id: m for m in members}
    serialized = _serialize_contacts(session, contacts)
    result: list[dict[str, Any]] = []
    for contact, item in zip(contacts, serialized, strict=True):
        member = member_map.get(contact.id)
        item["linked_member_id"] = member.id if member else None
        if member is not None:
            if link_type_by_gc_id.get(contact.id) == "entity":
                item["linked_member_name"] = member.company_name or ""
            else:
                first = (member.first_name or "").strip()
                last = (member.last_name or "").strip()
                item["linked_member_name"] = f"{first}{' ' + last if last else ''}".strip()
        else:
            item["linked_member_name"] = None
        result.append(item)

    return {"success": True, "data": result}


@router.post("/create-and-link", response_model=GoogleContactEnvelopeResponse)
def create_and_link(
    payload: CreateAndLinkMemberRequest = Body(default_factory=CreateAndLinkMemberRequest),
    user: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    """Create a Google Contact via People API and link it to an AccountMember."""
    if not payload.member_id:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "member_id is required"},
        )

    member = session.get(models.AccountMember, payload.member_id)
    if member is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Member not found"},
        )

    active_links = (
        session.execute(
            sa.select(models.AccountMemberLink)
            .where(
                models.AccountMemberLink.member_id == payload.member_id,
                models.AccountMemberLink.end_date.is_(None),
            )
            .order_by(
                models.AccountMemberLink.is_primary.desc(),
                models.AccountMemberLink.created_at,
            )
        )
        .scalars()
        .all()
    )
    if not active_links:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Member is not linked to any account"},
        )

    scoped_client: models.Account | None = None
    for active_link in active_links:
        candidate = session.get(models.Account, active_link.customer_code)
        if candidate is not None and account_in_scope(user, candidate):
            scoped_client = candidate
            break
    if scoped_client is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Client not found"},
        )

    try:
        creds = oauth_service.get_credentials(user)
    except GoogleReauthRequired as exc:
        return _reauth_response(str(exc))

    if not creds:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"success": False, "error": "Google account not connected or token expired"},
        )

    given_name = (payload.given_name or "").strip() or None
    family_name = (payload.family_name or "").strip() or None
    display_name = " ".join(part for part in (given_name, family_name) if part).strip()

    try:
        from googleapiclient.discovery import build

        service = build("people", "v1", credentials=creds)
        person_body: dict[str, Any] = {}
        if given_name or family_name:
            person_body["names"] = [
                {
                    "givenName": given_name or "",
                    "familyName": family_name or "",
                    "displayName": display_name,
                }
            ]
        if payload.phones:
            person_body["phoneNumbers"] = [
                {"value": p.value, "type": p.type or "mobile"} for p in payload.phones if p.value
            ]
        if payload.emails:
            person_body["emailAddresses"] = [
                {"value": e.value, "type": e.type or "personal"} for e in payload.emails if e.value
            ]

        created_person = service.people().createContact(body=person_body).execute()
        resource_name = str(created_person.get("resourceName", ""))

        stored_phones = [{"value": p.value, "type": p.type} for p in payload.phones if p.value]
        stored_emails = [{"value": e.value, "type": e.type} for e in payload.emails if e.value]
        now = _utcnow_naive()

        gc: Any = session.execute(
            sa.select(models.GoogleContact).where(
                models.GoogleContact.google_resource_name == resource_name,
                models.GoogleContact.user_id == user.id,
            )
        ).scalar_one_or_none()
        if gc is None:
            gc = _GoogleContactModel()
            gc.google_resource_name = resource_name
            gc.user_id = user.id
            gc.created_at = now
            session.add(gc)

        gc.display_name = display_name or None
        gc.given_name = given_name
        gc.family_name = family_name
        gc.phone_numbers = stored_phones
        gc.emails = stored_emails
        gc.synced_at = now
        gc.updated_at = now
        gc.match_status = "approved"
        gc.match_score = 1.0
        gc.matched_client_id = scoped_client.customer_code
        gc.matched_member_id = member.id
        gc.best_candidate_id = scoped_client.customer_code
        session.flush()

        session.execute(
            sa.update(models.GoogleContact)
            .where(
                models.GoogleContact.user_id == user.id,
                models.GoogleContact.matched_member_id == member.id,
                models.GoogleContact.id != gc.id,
            )
            .values(matched_member_id=None)
        )
        session.execute(
            sa.update(models.AccountMember)
            .where(
                models.AccountMember.google_contact_id == gc.id,
                models.AccountMember.id != member.id,
            )
            .values(google_contact_id=None)
        )
        member.google_contact_id = gc.id
        _backfill_member_from_google(member, gc)

        create_audit_log(
            db,
            operation="create",
            entity_type="google_contact",
            entity_id=gc.id,
            changes={
                "google_resource_name": resource_name,
                "matched_member_id": member.id,
                "matched_client_id": scoped_client.customer_code,
            },
            note="Created Google Contact and linked to AccountMember",
        )
        session.commit()
        logger.info(
            "google_contacts.create_and_link.succeeded",
            user_id=user.id,
            contact_id=gc.id,
            member_id=member.id,
            customer_code=scoped_client.customer_code,
        )
        return {"success": True, "data": _serialize_contact(session, gc)}
    except Exception as exc:
        return _handle_people_api_error(session, user, exc, action="create_and_link")


@router.post("/create-and-link-company", response_model=GoogleContactEnvelopeResponse)
def create_and_link_company(
    payload: CreateAndLinkCompanyRequest = Body(default_factory=CreateAndLinkCompanyRequest),
    user: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    """Create a Google Contact via People API for an InsuranceCompany and link it."""
    if not payload.company_id:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "company_id is required"},
        )

    company = session.get(models.InsuranceCompany, payload.company_id)
    if company is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Insurance company not found"},
        )

    try:
        creds = oauth_service.get_credentials(user)
    except GoogleReauthRequired as exc:
        return _reauth_response(str(exc))

    if not creds:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"success": False, "error": "Google account not connected or token expired"},
        )

    try:
        from googleapiclient.discovery import build

        service = build("people", "v1", credentials=creds)
        person_body: dict[str, Any] = {"organizations": [{"name": company.name}]}
        if payload.phones:
            person_body["phoneNumbers"] = [
                {"value": p.value, "type": p.type or "work"} for p in payload.phones if p.value
            ]
        if payload.emails:
            person_body["emailAddresses"] = [
                {"value": e.value, "type": e.type or "work"} for e in payload.emails if e.value
            ]

        created_person = service.people().createContact(body=person_body).execute()
        resource_name = str(created_person.get("resourceName", ""))

        stored_phones = [{"value": p.value, "type": p.type} for p in payload.phones if p.value]
        stored_emails = [{"value": e.value, "type": e.type} for e in payload.emails if e.value]
        now = _utcnow_naive()

        gc: Any = _GoogleContactModel()
        gc.google_resource_name = resource_name
        gc.user_id = user.id
        gc.display_name = company.name
        gc.organization = company.name
        gc.phone_numbers = stored_phones
        gc.emails = stored_emails
        gc.synced_at = now
        gc.created_at = now
        gc.updated_at = now
        gc.match_status = "approved"
        gc.match_score = 1.0
        session.add(gc)
        session.flush()

        session.execute(
            sa.update(models.GoogleContact)
            .where(
                models.GoogleContact.user_id == user.id,
                models.GoogleContact.matched_insurance_company_id == company.id,
                models.GoogleContact.id != gc.id,
            )
            .values(matched_insurance_company_id=None)
        )
        company.google_contact_id = gc.id
        gc.matched_insurance_company_id = company.id

        create_audit_log(
            db,
            operation="create",
            entity_type="google_contact",
            entity_id=gc.id,
            changes={
                "google_resource_name": resource_name,
                "matched_insurance_company_id": company.id,
            },
            note="Created Google Contact and linked to InsuranceCompany",
        )
        session.commit()
        logger.info(
            "google_contacts.create_and_link_company.succeeded",
            user_id=user.id,
            contact_id=gc.id,
            company_id=company.id,
        )
        return {"success": True, "data": _serialize_contact(session, gc)}
    except Exception as exc:
        return _handle_people_api_error(session, user, exc, action="create_and_link_company")


@router.get("/{contact_id}/matches", response_model=ContactMatchesResponse)
def get_matches(
    contact_id: int,
    user: models.User = Depends(require_permission("clients.read")),
    session: Session = Depends(get_db),
) -> Any:
    """Return fuzzy-match client candidates for a single Google contact."""
    contact = session.execute(
        sa.select(models.GoogleContact).where(
            models.GoogleContact.id == contact_id,
            models.GoogleContact.user_id == user.id,
        )
    ).scalar_one_or_none()
    if contact is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Contact not found"},
        )

    candidates = _fuzzy_match_clients(session, contact, user)
    if candidates:
        best = candidates[0]
        changed = False
        if contact.match_score != best["score"]:
            contact.match_score = best["score"]
            changed = True
        if contact.best_candidate_id != best["customer_code"]:
            contact.best_candidate_id = best["customer_code"]
            changed = True
        if changed:
            session.commit()

    return {"success": True, "data": candidates}


@router.post("/{contact_id}/link-member", response_model=GoogleContactEnvelopeResponse)
def link_member(
    contact_id: int,
    payload: LinkMemberRequest = Body(default_factory=LinkMemberRequest),
    user: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    """Link a Google contact directly to an in-scope AccountMember."""
    contact = session.execute(
        sa.select(models.GoogleContact).where(
            models.GoogleContact.id == contact_id,
            models.GoogleContact.user_id == user.id,
        )
    ).scalar_one_or_none()
    if contact is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Contact not found"},
        )

    if not payload.member_id:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"error": "member_id is required"},
        )

    member = session.get(models.AccountMember, payload.member_id)
    if member is None or not _member_accessible(session, user, member):
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Member not found"},
        )

    session.execute(
        sa.update(models.AccountMember)
        .where(
            models.AccountMember.google_contact_id == contact.id,
            models.AccountMember.id != member.id,
        )
        .values(google_contact_id=None)
    )
    session.execute(
        sa.update(models.GoogleContact)
        .where(
            models.GoogleContact.user_id == user.id,
            models.GoogleContact.matched_member_id == member.id,
            models.GoogleContact.id != contact.id,
        )
        .values(matched_member_id=None)
    )

    member.google_contact_id = contact.id
    contact.matched_member_id = member.id
    contact.match_status = "approved"
    _backfill_member_from_google(member, contact)

    # Best-effort: populate matched_client_id from an in-scope active account link only.
    active_links = (
        session.execute(
            sa.select(models.AccountMemberLink)
            .where(
                models.AccountMemberLink.member_id == member.id,
                models.AccountMemberLink.end_date.is_(None),
            )
            .order_by(
                models.AccountMemberLink.is_primary.desc(),
                models.AccountMemberLink.id,
            )
        )
        .scalars()
        .all()
    )
    for active_link in active_links:
        acct = session.get(models.Account, active_link.customer_code)
        if acct is not None and account_in_scope(user, acct):
            contact.matched_client_id = active_link.customer_code
            break

    contact.updated_at = _utcnow_naive()
    create_audit_log(
        db,
        operation="update",
        entity_type="google_contact",
        entity_id=contact.id,
        changes={"matched_member_id": member.id, "matched_client_id": contact.matched_client_id},
        note="Linked Google Contact directly to AccountMember",
    )
    session.commit()
    logger.info(
        "google_contacts.link_member.succeeded",
        user_id=user.id,
        contact_id=contact.id,
        member_id=member.id,
    )
    return {"success": True, "data": _serialize_contact(session, contact)}


@router.post("/{contact_id}/link-company", response_model=GoogleContactEnvelopeResponse)
def link_company(
    contact_id: int,
    payload: LinkCompanyRequest = Body(default_factory=LinkCompanyRequest),
    user: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    """Link a Google contact directly to an InsuranceCompany."""
    contact = session.execute(
        sa.select(models.GoogleContact).where(
            models.GoogleContact.id == contact_id,
            models.GoogleContact.user_id == user.id,
        )
    ).scalar_one_or_none()
    if contact is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Contact not found"},
        )

    if not payload.company_id:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"error": "company_id is required"},
        )

    company = session.get(models.InsuranceCompany, payload.company_id)
    if company is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Insurance company not found"},
        )

    session.execute(
        sa.update(models.InsuranceCompany)
        .where(
            models.InsuranceCompany.google_contact_id == contact.id,
            models.InsuranceCompany.id != company.id,
        )
        .values(google_contact_id=None)
    )
    session.execute(
        sa.update(models.GoogleContact)
        .where(
            models.GoogleContact.user_id == user.id,
            models.GoogleContact.matched_insurance_company_id == company.id,
            models.GoogleContact.id != contact.id,
        )
        .values(matched_insurance_company_id=None)
    )

    company.google_contact_id = contact.id
    contact.matched_insurance_company_id = company.id
    contact.match_status = "approved"
    contact.updated_at = _utcnow_naive()

    create_audit_log(
        db,
        operation="update",
        entity_type="google_contact",
        entity_id=contact.id,
        changes={"matched_insurance_company_id": company.id},
        note="Linked Google Contact directly to InsuranceCompany",
    )
    session.commit()
    logger.info(
        "google_contacts.link_company.succeeded",
        user_id=user.id,
        contact_id=contact.id,
        company_id=company.id,
    )
    return {"success": True, "data": _serialize_contact(session, contact)}


@router.post("/{contact_id}/approve", response_model=GoogleContactEnvelopeResponse)
def approve_match(
    contact_id: int,
    payload: ApproveContactRequest = Body(default_factory=ApproveContactRequest),
    user: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    """Approve a match between a Google contact and an in-scope Client."""
    contact = session.execute(
        sa.select(models.GoogleContact).where(
            models.GoogleContact.id == contact_id,
            models.GoogleContact.user_id == user.id,
        )
    ).scalar_one_or_none()
    if contact is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Contact not found"},
        )

    customer_code = (payload.customer_code or "").strip()
    if not customer_code:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"error": "customer_code is required"},
        )

    client = session.get(models.Account, customer_code)
    if client is None or not account_in_scope(user, client):
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Client not found"},
        )

    member: Any = None
    if payload.member_id:
        active_link = session.execute(
            sa.select(models.AccountMemberLink).where(
                models.AccountMemberLink.customer_code == customer_code,
                models.AccountMemberLink.member_id == payload.member_id,
                models.AccountMemberLink.end_date.is_(None),
            )
        ).scalar_one_or_none()
        if active_link is not None:
            member = session.get(models.AccountMember, payload.member_id)

    if member is None:
        primary_link = session.execute(
            sa.select(models.AccountMemberLink)
            .where(
                models.AccountMemberLink.customer_code == customer_code,
                models.AccountMemberLink.is_primary.is_(True),
                models.AccountMemberLink.end_date.is_(None),
            )
            .order_by(models.AccountMemberLink.id)
        ).scalars().first()
        if primary_link is None:
            primary_link = session.execute(
                sa.select(models.AccountMemberLink)
                .where(
                    models.AccountMemberLink.customer_code == customer_code,
                    models.AccountMemberLink.end_date.is_(None),
                )
                .order_by(models.AccountMemberLink.id)
            ).scalars().first()
        if primary_link is not None:
            member = session.get(models.AccountMember, primary_link.member_id)

    if member is not None:
        session.execute(
            sa.update(models.AccountMember)
            .where(
                models.AccountMember.google_contact_id == contact.id,
                models.AccountMember.id != member.id,
            )
            .values(google_contact_id=None)
        )
        session.execute(
            sa.update(models.GoogleContact)
            .where(
                models.GoogleContact.user_id == user.id,
                models.GoogleContact.matched_member_id == member.id,
                models.GoogleContact.id != contact.id,
            )
            .values(matched_member_id=None)
        )
        member.google_contact_id = contact.id
        contact.matched_member_id = member.id
        _backfill_member_from_google(member, contact)

    contact.matched_client_id = customer_code
    contact.match_status = "approved"
    contact.updated_at = _utcnow_naive()

    create_audit_log(
        db,
        operation="update",
        entity_type="google_contact",
        entity_id=contact.id,
        changes={
            "match_status": "approved",
            "matched_client_id": customer_code,
            "matched_member_id": member.id if member is not None else None,
        },
        note="Approved Google Contact match to Client",
    )
    session.commit()
    logger.info(
        "google_contacts.approve.succeeded",
        user_id=user.id,
        contact_id=contact.id,
        customer_code=customer_code,
        member_id=member.id if member is not None else None,
    )
    return {"success": True, "data": _serialize_contact(session, contact)}


@router.post("/{contact_id}/reject", response_model=GoogleContactEnvelopeResponse)
def reject_match(
    contact_id: int,
    user: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    """Mark a Google contact as rejected and clear any existing links."""
    contact = session.execute(
        sa.select(models.GoogleContact).where(
            models.GoogleContact.id == contact_id,
            models.GoogleContact.user_id == user.id,
        )
    ).scalar_one_or_none()
    if contact is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Contact not found"},
        )

    contact.match_status = "rejected"
    contact.matched_client_id = None
    contact.matched_member_id = None
    contact.matched_insurance_company_id = None
    contact.updated_at = _utcnow_naive()
    _clear_contact_links(session, contact.id)

    create_audit_log(
        db,
        operation="update",
        entity_type="google_contact",
        entity_id=contact.id,
        changes={"match_status": "rejected"},
        note="Rejected Google Contact match",
    )
    session.commit()
    return {"success": True, "data": _serialize_contact(session, contact)}


@router.post("/{contact_id}/reset", response_model=GoogleContactEnvelopeResponse)
def reset_match(
    contact_id: int,
    user: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    """Reset a contact back to pending (undo reject or unlink an approved match)."""
    contact = session.execute(
        sa.select(models.GoogleContact).where(
            models.GoogleContact.id == contact_id,
            models.GoogleContact.user_id == user.id,
        )
    ).scalar_one_or_none()
    if contact is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Contact not found"},
        )

    contact.match_status = "pending"
    contact.matched_client_id = None
    contact.matched_member_id = None
    contact.matched_insurance_company_id = None
    contact.updated_at = _utcnow_naive()
    _clear_contact_links(session, contact.id)

    create_audit_log(
        db,
        operation="update",
        entity_type="google_contact",
        entity_id=contact.id,
        changes={"match_status": "pending"},
        note="Reset Google Contact match to pending",
    )
    session.commit()
    return {"success": True, "data": _serialize_contact(session, contact)}


@router.post("/{contact_id}/unlink", response_model=GoogleContactEnvelopeResponse)
def unlink_member(
    contact_id: int,
    user: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    """Unlink a Google contact from its matched AccountMember or InsuranceCompany."""
    contact = session.execute(
        sa.select(models.GoogleContact).where(
            models.GoogleContact.id == contact_id,
            models.GoogleContact.user_id == user.id,
        )
    ).scalar_one_or_none()
    if contact is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Contact not found"},
        )

    _clear_contact_links(session, contact.id)
    contact.matched_client_id = None
    contact.matched_member_id = None
    contact.matched_insurance_company_id = None
    contact.match_status = "pending"
    contact.updated_at = _utcnow_naive()

    create_audit_log(
        db,
        operation="update",
        entity_type="google_contact",
        entity_id=contact.id,
        changes={"match_status": "pending", "unlinked": True},
        note="Unlinked Google Contact from member/company",
    )
    session.commit()
    return {"success": True, "data": _serialize_contact(session, contact)}


@router.delete("/{contact_id}", response_model=GoogleContactDeleteResponse)
def delete_contact(
    contact_id: int,
    user: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    """Remove a synced Google contact record after clearing any linked pointers."""
    contact = session.execute(
        sa.select(models.GoogleContact).where(
            models.GoogleContact.id == contact_id,
            models.GoogleContact.user_id == user.id,
        )
    ).scalar_one_or_none()
    if contact is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Contact not found"},
        )

    resource_name = contact.google_resource_name
    _clear_contact_links(session, contact.id)
    session.delete(contact)
    create_audit_log(
        db,
        operation="delete",
        entity_type="google_contact",
        entity_id=contact_id,
        changes={"google_resource_name": resource_name},
        note="Deleted synced Google Contact record",
    )
    session.commit()
    return {"success": True}


@router.put("/{contact_id}/sync-update", response_model=SyncUpdateResponse)
def sync_update(
    contact_id: int,
    payload: SyncUpdateRequest = Body(default_factory=SyncUpdateRequest),
    user: models.User = Depends(require_permission("clients.write")),
    session: Session = Depends(get_db),
) -> Any:
    """Update the matched app Client/Member record and/or the linked Google contact."""
    contact = session.execute(
        sa.select(models.GoogleContact).where(
            models.GoogleContact.id == contact_id,
            models.GoogleContact.user_id == user.id,
        )
    ).scalar_one_or_none()
    if contact is None:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Contact not found"},
        )

    if contact.match_status != "approved" or not contact.matched_client_id:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "Contact is not linked to a client"},
        )

    client = session.get(models.Account, contact.matched_client_id)
    if client is None or not account_in_scope(user, client):
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "Linked client not found"},
        )

    member: Any = (
        session.get(models.AccountMember, contact.matched_member_id)
        if contact.matched_member_id
        else None
    )
    if member is None:
        member = member_service.account_source_member(client)

    app_updated = False
    google_updated = False
    app_data = payload.app
    google_data = payload.google

    # ── Update app client / member ───────────────────────────────────────────
    if payload.update_app and app_data:
        from app.schemas.crm_internal import validate_account_update

        folder_changes: dict = {}
        try:
            if member is not None:
                member_version = required_version(app_data, "member_version")
                member_service.lock_context([member.id])
                profile: dict[str, Any] = {
                    field: app_data[field]
                    for field in member_service.PROFILE_FIELDS
                    if field in app_data
                }
                if any(field in app_data for field in member_service.ADDRESS_FIELDS):
                    stored = member.addresses if member.addresses is not None else []
                    if not isinstance(stored, list) or any(
                        not isinstance(entry, dict) for entry in stored
                    ):
                        raise DomainValidationError(
                            {"addresses": ["Stored Member addresses must be a list of objects."]}
                        )
                    existing = list(stored)
                    primary_idx = next(
                        (i for i, entry in enumerate(existing) if entry.get("is_primary")),
                        0,
                    )
                    entry = (
                        dict(existing[primary_idx])
                        if existing
                        else {"type": "mailing", "is_primary": True}
                    )
                    for field in member_service.ADDRESS_FIELDS:
                        if field in app_data:
                            entry[field] = app_data[field]
                    if existing:
                        existing[primary_idx] = entry
                    else:
                        existing.append(entry)
                    profile["addresses"] = existing
                member = member_service.update_profile(
                    member.id,
                    profile,
                    member_version=member_version,
                    folder_changes=folder_changes,
                )
            else:
                member_service.lock_context(account_codes=[client.customer_code])
                account_version = required_version(app_data, "account_version")
                check_version(client, account_version)
                data: dict[str, Any] = validate_account_update(
                    {
                        field: app_data[field]
                        for field in (
                            "name",
                            "contact",
                            "phones",
                            "emails",
                            *member_service.ADDRESS_FIELDS,
                        )
                        if field in app_data
                    }
                )
                member_service.validate_account_edit(client, data)
                changes = {
                    field: {"old": getattr(client, field), "new": value}
                    for field, value in data.items()
                    if getattr(client, field) != value
                }
                for field, value in data.items():
                    setattr(client, field, value)
                if changes:
                    if "name" in changes:
                        folder_changes[client.customer_code] = (
                            changes["name"]["old"], changes["name"]["new"],
                        )
                    client._version = (client._version or 1) + 1
                    member_service.audit_changes(
                        "update", "account", client.customer_code, changes
                    )
            session.commit()
        except DomainValidationError as exc:
            session.rollback()
            return JSONResponse(
                status_code=exc.status_code,
                content={
                    "success": False,
                    "error": "Validation failed",
                    "details": exc.details,
                },
            )
        except VersionMismatchError as exc:
            session.rollback()
            return _version_conflict_json(exc)
        except StaleDataError:
            session.rollback()
            return _stale_conflict_json()
        except Exception:
            session.rollback()
            logger.exception("google_contacts.sync_update.app_failed", contact_id=contact_id)
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={
                    "success": False,
                    "error": "App update failed",
                    "message": "No app changes were saved.",
                },
            )

        try:
            member_service.sync_account_directories(session, folder_changes)
        except member_service.AccountDirectorySyncError as exc:
            return JSONResponse(
                status_code=500,
                content={
                    "success": False,
                    "error": "Folder synchronization failed",
                    "message": str(exc),
                },
            )

        app_updated = True
        logger.info(
            "google_contacts.sync_update.app_succeeded",
            customer_code=client.customer_code,
            user_id=user.id,
        )

    # ── Update Google contact ────────────────────────────────────────────────
    if payload.update_google and google_data:
        try:
            creds = oauth_service.get_credentials(user)
        except GoogleReauthRequired as exc:
            return _reauth_response(str(exc))

        if not creds:
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"success": False, "error": "Google token expired — please reconnect"},
            )

        try:
            from googleapiclient.discovery import build

            service = build("people", "v1", credentials=creds)
            resource_name = contact.google_resource_name

            person = (
                service.people()
                .get(
                    resourceName=resource_name,
                    personFields="metadata,names,emailAddresses,phoneNumbers,organizations,addresses",
                )
                .execute()
            )
            etag = person.get("etag", "")

            update_body: dict[str, Any] = {"etag": etag, "resourceName": resource_name}
            update_fields: list[str] = []

            if "given_name" in google_data or "family_name" in google_data:
                given = (google_data.get("given_name") or "").strip()
                family = (google_data.get("family_name") or "").strip()
                display = f"{given} {family}".strip() or google_data.get("organization", "") or ""
                update_body["names"] = [
                    {"givenName": given, "familyName": family, "displayName": display}
                ]
                update_fields.append("names")

            if "organization" in google_data:
                org = (google_data.get("organization") or "").strip()
                update_body["organizations"] = [{"name": org, "type": "work"}]
                update_fields.append("organizations")

            if "emails" in google_data:
                update_body["emailAddresses"] = [
                    {"value": e.get("value", ""), "type": e.get("type", "other")}
                    for e in (google_data["emails"] or [])
                    if isinstance(e, dict) and e.get("value")
                ]
                update_fields.append("emailAddresses")

            if "phones" in google_data:
                update_body["phoneNumbers"] = [
                    {"value": p.get("value", ""), "type": p.get("type", "other")}
                    for p in (google_data["phones"] or [])
                    if isinstance(p, dict) and p.get("value")
                ]
                update_fields.append("phoneNumbers")

            if any(k in google_data for k in ("address1", "city", "province", "postal_code")):
                street = (google_data.get("address1") or "").strip()
                city = (google_data.get("city") or "").strip()
                region = (google_data.get("province") or "").strip()
                postal = (google_data.get("postal_code") or "").strip()
                update_body["addresses"] = [
                    {
                        "streetAddress": street,
                        "city": city,
                        "region": region,
                        "postalCode": postal,
                        "type": "home",
                        "formattedValue": ", ".join(p for p in (street, city, region, postal) if p),
                    }
                ]
                update_fields.append("addresses")

            if update_fields:
                service.people().updateContact(
                    resourceName=resource_name,
                    updatePersonFields=",".join(update_fields),
                    body=update_body,
                ).execute()

                if "names" in update_body:
                    n = update_body["names"][0]
                    contact.given_name = n.get("givenName", "")
                    contact.family_name = n.get("familyName", "")
                    contact.display_name = n.get("displayName", "")
                if "organizations" in update_body:
                    contact.organization = update_body["organizations"][0].get("name", "")
                if "emailAddresses" in update_body:
                    contact.emails = [
                        {"value": e["value"], "type": e.get("type", "")}
                        for e in update_body["emailAddresses"]
                    ]
                if "phoneNumbers" in update_body:
                    contact.phone_numbers = [
                        {"value": p["value"], "type": p.get("type", "")}
                        for p in update_body["phoneNumbers"]
                    ]
                if "addresses" in update_body:
                    a = update_body["addresses"][0]
                    contact.google_address1 = a.get("streetAddress") or None
                    contact.google_city = a.get("city") or None
                    contact.google_province = a.get("region") or None
                    contact.google_postal_code = a.get("postalCode") or None
                contact.updated_at = _utcnow_naive()
                create_audit_log(
                    db,
                    operation="update",
                    entity_type="google_contact",
                    entity_id=contact.id,
                    changes={"updated_google_fields": update_fields},
                    note="Pushed profile updates to Google Contacts",
                )
                session.commit()

            google_updated = True
            logger.info(
                "google_contacts.sync_update.google_succeeded",
                contact_id=contact.id,
                user_id=user.id,
            )
        except Exception as exc:
            return _handle_people_api_error(
                session, user, exc, action="sync_update", check_scope=True
            )

    return {
        "success": True,
        "data": {
            "app_updated": app_updated,
            "google_updated": google_updated,
            "contact": _serialize_contact(session, contact),
        },
    }
