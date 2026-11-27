"""Read-only account and member values for Coverage Builder Rewrite locked fields."""

import re

import sqlalchemy as sa

import models
from app.extensions import db
from app.schemas.coverage_builder_rewrite_definitions import PROVINCES
from app.services import member_service

_PROVINCE_ALIASES = {
    "alberta": "AB",
    "british columbia": "BC",
    "manitoba": "MB",
    "new brunswick": "NB",
    "newfoundland": "NL",
    "newfoundland and labrador": "NL",
    "nf": "NL",
    "nova scotia": "NS",
    "northwest territories": "NT",
    "nunavut": "NU",
    "ontario": "ON",
    "prince edward island": "PE",
    "quebec": "QC",
    "québec": "QC",
    "pq": "QC",
    "saskatchewan": "SK",
    "yukon": "YT",
    "yukon territory": "YT",
}
_POSTAL = re.compile(r"^([A-Z]\d[A-Z])(\d[A-Z]\d)$")
_MEMBER_TYPE_ORDER = {"entity": 0, "insured": 1, "contact": 2}
_ADDRESS_PARTS = ("address1", "address2", "city", "province", "postal_code")


def _text(value):
    if not isinstance(value, str):
        return None
    return value.strip() or None


def normalize_province(value):
    """Return a two-letter province code, or None when the value isn't a Canadian province."""
    text = _text(value)
    if text is None:
        return None
    if text.upper() in PROVINCES:
        return text.upper()
    return _PROVINCE_ALIASES.get(" ".join(text.lower().replace(".", "").split()))


def normalize_postal_code(value):
    """Format Canadian postal codes as ``A1A 1A1``; keep anything else as entered."""
    text = _text(value)
    if text is None:
        return None
    compact = "".join(text.upper().split())
    match = _POSTAL.fullmatch(compact)
    return f"{match.group(1)} {match.group(2)}" if match else text.upper()


def _address(entry):
    if not isinstance(entry, dict):
        return None
    return {
        "address1": _text(entry.get("address1")),
        "address2": _text(entry.get("address2")),
        "city": _text(entry.get("city")),
        "province": normalize_province(entry.get("province")),
        "postal_code": normalize_postal_code(entry.get("postal_code")),
    }


def _entries(value):
    return [entry for entry in value if isinstance(entry, dict)] if isinstance(value, list) else []


def _primary_contact(entries, value_key):
    """Prefer the entry flagged primary, then one typed 'primary', then the first usable one."""
    usable = [entry for entry in _entries(entries) if _text(entry.get(value_key))]
    chosen = (
        next((entry for entry in usable if entry.get("is_primary")), None)
        or next((entry for entry in usable if entry.get("type") == "primary"), None)
        or (usable[0] if usable else None)
    )
    return _text(chosen.get(value_key)) if chosen else None


def _member_addresses(member):
    entries = _entries(member.addresses)
    primary = next((entry for entry in entries if entry.get("is_primary")), entries[0] if entries else None)
    addresses = {"primary": _address(primary)}
    for address_type in ("mailing", "home", "billing"):
        typed = [entry for entry in entries if entry.get("type") == address_type]
        chosen = next((entry for entry in typed if entry.get("is_primary")), typed[0] if typed else None)
        addresses[address_type] = _address(chosen)
    return addresses


def _member_name(member, member_type):
    person = " ".join(part for part in (_text(member.first_name), _text(member.last_name)) if part)
    company = _text(member.company_name)
    return (company or person or None) if member_type == "entity" else (person or company or None)


def build_source_context(customer_code):
    """Return the values locked fields may read for one account, or None when it doesn't exist."""
    if not isinstance(customer_code, str) or not re.fullmatch(r"\d{6}", customer_code):
        return None
    account = db.session.get(models.Account, customer_code)
    if account is None:
        return None
    links = list(
        db.session.execute(
            sa.select(models.AccountMemberLink)
            .where(
                models.AccountMemberLink.customer_code == customer_code,
                models.AccountMemberLink.end_date.is_(None),
            )
            .order_by(models.AccountMemberLink.is_primary.desc(), models.AccountMemberLink.id)
        )
        .scalars()
        .all()
    )
    links.sort(key=lambda link: _MEMBER_TYPE_ORDER.get(link.member_type, 3))
    member_ids = [link.member_id for link in links]
    members = (
        {
            member.id: member
            for member in db.session.execute(
                sa.select(models.AccountMember).where(models.AccountMember.id.in_(member_ids))
            )
            .scalars()
            .all()
        }
        if member_ids
        else {}
    )
    relationship_labels = {
        row.code: row.label
        for row in db.session.execute(sa.select(models.MemberRelationshipType)).scalars().all()
    }

    serialized = []
    seen = set()
    for link in links:
        member = members.get(link.member_id)
        if member is None or member.id in seen:
            continue
        seen.add(member.id)
        relationship = _text(link.relationship) or _text(member.relationship)
        serialized.append({
            "id": member.id,
            "name": _member_name(member, link.member_type),
            "first_name": _text(member.first_name),
            "last_name": _text(member.last_name),
            "company_name": _text(member.company_name),
            "date_of_birth": member.dob.isoformat() if member.dob else None,
            "relationship": relationship_labels.get(relationship, relationship) if relationship else None,
            "member_type": link.member_type,
            "is_primary": bool(link.is_primary),
            "phone": _primary_contact(member.phones, "number"),
            "email": _primary_contact(member.emails, "email"),
            "addresses": _member_addresses(member),
        })

    defining = member_service.defining_links(account)
    primary_link = member_service.address_source_link(account, defining) or (defining[0] if defining else None)
    return {
        "account": {
            "customer_code": account.customer_code,
            "name": _text(account.name),
            "phone": _primary_contact(account.phones, "number"),
            "email": _primary_contact(account.emails, "email"),
            "address": _address({part: getattr(account, part) for part in _ADDRESS_PARTS}),
        },
        "members": serialized,
        "primary_insured_id": primary_link.member_id if primary_link else None,
    }
