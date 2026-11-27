"""Account-scoped Field Resolver for General Document Templates.

Resolves account, member, and contact database fields for general account
document templates (policy document templates use the Policy Rewrite
document catalogue in ``app.services.policy.rewrite_documents``).
"""

from __future__ import annotations

import json
import re
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import class_mapper

from app.extensions import db
from models import AccountMember, AccountMemberLink, AdditionalInterest, Client

_ORM_FIELD_BLOCKLIST: frozenset[str] = frozenset(
    {
        "id",
        "version",
        "created_at",
        "updated_at",
        "deleted_at",
        "last_login",
        "last_seen",
        "last_activity",
        "password_hash",
        "password",
        "token",
        "api_key",
        "session_token",
        "reset_token",
        "refresh_token",
    }
)

_INTERNAL_ONLY_FIELDS: dict[str, frozenset[str]] = {
    "client": frozenset(
        {
            "_version",
            "is_prospect",
            "do_not_solicit",
            "lifecycle_status",
            "prospect_stage",
            "source",
            "follow_up_date",
            "estimated_annual_premium",
        }
    ),
}

_ACCOUNT_MEMBER_VIRTUAL_FIELDS: list[dict[str, Any]] = [
    {"name": "full_name", "label": "Full Name", "type": "String", "nullable": True, "is_json": False},
    {"name": "mailing_address", "label": "Mailing Address", "type": "String", "nullable": True, "is_json": False},
    {"name": "city", "label": "City", "type": "String", "nullable": True, "is_json": False},
    {"name": "province", "label": "Province", "type": "String", "nullable": True, "is_json": False},
    {"name": "postal_code", "label": "Postal Code", "type": "String", "nullable": True, "is_json": False},
    {"name": "address2", "label": "Address 2", "type": "String", "nullable": True, "is_json": False},
]

_FIELD_SYNONYMS: dict[str, frozenset[str]] = {
    "cert_holder": frozenset({"contact"}),
    "certificate_holder": frozenset({"contact"}),
    "holder": frozenset({"contact"}),
    "insured": frozenset({"account_member", "client"}),
    "named_insured": frozenset({"account_member"}),
    "dob": frozenset({"date_of_birth"}),
    "birthdate": frozenset({"date_of_birth"}),
    "phone_no": frozenset({"phone"}),
    "tel": frozenset({"phone"}),
    "postal": frozenset({"postal_code"}),
    "zip": frozenset({"postal_code"}),
    "prov": frozenset({"province"}),
    "addr": frozenset({"address"}),
    "dba": frozenset({"company_name"}),
    "recipient": frozenset({"account_member", "client", "contact"}),
}


def _is_orm_field_visible(col_name: str) -> bool:
    if col_name in _ORM_FIELD_BLOCKLIST:
        return False
    return not col_name.endswith("_id")


def _tokenize_field_name(name: str) -> frozenset[str]:
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name or "")
    return frozenset(t for t in re.split(r"[^a-zA-Z0-9]+", spaced.lower()) if t)


def _expand_synonyms(tokens: frozenset[str]) -> frozenset[str]:
    expanded = set(tokens)
    for token in tokens:
        expanded |= _FIELD_SYNONYMS.get(token, frozenset())
    return frozenset(expanded)


def _normalize_field_name(name: str) -> str:
    return "_".join(sorted(_tokenize_field_name(name)))


class FieldResolver:
    """Resolves account/member/contact database field values for general templates."""

    TABLE_MODEL_MAP: dict[str, Any] = {
        "client": Client,
        "account_member": AccountMember,
        "contact": AdditionalInterest,
        "named_insured_contact": AdditionalInterest,
    }

    @staticmethod
    def resolve(
        table_name: str,
        field_path: str,
        client_code: str | None = None,
        policy_id: int | None = None,
        certificate_holder_id: int | None = None,
        named_insured_id: int | None = None,
        selected_vehicle_indices: list[int] | None = None,
    ) -> Any:
        del policy_id, selected_vehicle_indices
        if table_name not in FieldResolver.TABLE_MODEL_MAP:
            raise ValueError(f"Unknown table: {table_name}")

        model = FieldResolver.TABLE_MODEL_MAP[table_name]

        if table_name == "client":
            if not client_code:
                raise ValueError("client_code required to resolve client fields")
            record = db.session.execute(
                sa.select(model).where(model.customer_code == client_code)
            ).scalar_one_or_none()
            if record and field_path in ("phone", "email", "address"):
                if field_path == "phone":
                    return record.primary_phone or ""
                if field_path == "email":
                    return record.primary_email or ""
                return record.address1 or ""
            return FieldResolver._get_nested_value(record, field_path) if record else ""

        if table_name == "account_member":
            member = db.session.get(AccountMember, named_insured_id) if named_insured_id else None
            if not member and client_code:
                links = db.session.execute(
                    sa.select(AccountMemberLink)
                    .where(
                        AccountMemberLink.customer_code == client_code,
                        AccountMemberLink.end_date.is_(None),
                    )
                    .order_by(AccountMemberLink.is_primary.desc(), AccountMemberLink.created_at)
                ).scalars().all()
                members = [db.session.get(AccountMember, link.member_id) for link in links]
                members = [m for m in members if m]
                member = (
                    next((m for m in members if m.company_name), None)
                    or next((m for m, link in zip(members, links, strict=False) if link.is_primary), None)
                    or (members[0] if members else None)
                )
            if not member:
                return ""

            def _primary_addr(m: Any) -> dict[str, Any] | None:
                addrs = m.addresses or []
                return next((a for a in addrs if a.get("is_primary")), addrs[0] if addrs else None)

            addr = _primary_addr(member)
            if not addr and client_code:
                entity_link = db.session.execute(
                    sa.select(AccountMemberLink).where(
                        AccountMemberLink.customer_code == client_code,
                        AccountMemberLink.member_type == "entity",
                        AccountMemberLink.end_date.is_(None),
                    )
                ).scalars().first()
                entity = db.session.get(AccountMember, entity_link.member_id) if entity_link else None
                if entity and entity.id != member.id:
                    addr = _primary_addr(entity)

            client_obj = (
                db.session.execute(
                    sa.select(Client).where(Client.customer_code == client_code)
                ).scalar_one_or_none()
                if client_code
                else None
            )

            if field_path == "full_name":
                if member.company_name:
                    return (member.company_name or "").strip()
                fn = (member.first_name or "").strip()
                ln = (member.last_name or "").strip()
                return f"{fn} {ln}".strip() if ln else fn
            if field_path == "mailing_address":
                if addr:
                    return addr.get("address1") or addr.get("address2") or ""
                return (client_obj.address1 or "") if client_obj else ""
            if field_path == "city":
                if addr:
                    return addr.get("city", "")
                return (client_obj.city or "") if client_obj else ""
            if field_path == "province":
                if addr:
                    return addr.get("province", "")
                return (client_obj.province or "") if client_obj else ""
            if field_path == "postal_code":
                if addr:
                    return addr.get("postal_code", "")
                return (client_obj.postal_code or "") if client_obj else ""
            if field_path == "address2":
                return (addr.get("address2") or "") if addr else ""

            return getattr(member, field_path, "") or ""

        if table_name == "contact":
            if not certificate_holder_id:
                raise ValueError("certificate_holder_id required to resolve certificate holder fields")
            record = db.session.get(model, certificate_holder_id)
            return FieldResolver._get_nested_value(record, field_path) if record else ""

        if table_name == "named_insured_contact":
            if not named_insured_id:
                raise ValueError("named_insured_id required to resolve additional named insured fields")
            record = db.session.get(model, named_insured_id)
            return FieldResolver._get_nested_value(record, field_path) if record else ""

        return ""

    @staticmethod
    def _get_nested_value(obj: Any, field_path: str) -> Any:
        value = obj
        for part in field_path.split("."):
            if value is None:
                return ""
            if hasattr(value, part):
                value = getattr(value, part)
            elif isinstance(value, dict):
                value = value.get(part, "")
            elif isinstance(value, str):
                try:
                    json_data = json.loads(value)
                    value = json_data.get(part, "")
                except (json.JSONDecodeError, AttributeError):
                    return ""
            else:
                return ""

        if value is None:
            return ""
        if isinstance(value, (int, float, str)):
            return value
        if hasattr(value, "isoformat"):
            return value.isoformat()
        return str(value)

    @staticmethod
    def get_available_tables(coverage_template_id: int | None = None) -> list[dict[str, Any]]:
        del coverage_template_id
        return [
            {
                "name": "client",
                "label": "Client",
                "description": "Client information (name, address, contact details)",
                "category": "Client & Contacts",
                "requires": ["client_code"],
            },
            {
                "name": "account_member",
                "label": "Account Member (Named Insured)",
                "description": "A named insured / member on the account (person or entity), including computed name and address fields",
                "category": "Client & Contacts",
                "requires": ["client_code"],
            },
            {
                "name": "contact",
                "label": "Certificate Holder",
                "description": "Certificate holder for this document (selected at generation time)",
                "category": "Client & Contacts",
                "requires": ["client_code"],
            },
            {
                "name": "named_insured_contact",
                "label": "Additional Named Insured",
                "description": "Additional named insured contact for this document (selected at generation time)",
                "category": "Client & Contacts",
                "requires": ["client_code"],
            },
        ]

    @staticmethod
    def get_table_fields(
        table_name: str,
        scope: str = "client",
        coverage_template_id: int | None = None,
    ) -> list[dict[str, Any]]:
        del coverage_template_id
        if table_name not in FieldResolver.TABLE_MODEL_MAP:
            raise ValueError(f"Unknown table: {table_name}")

        model = FieldResolver.TABLE_MODEL_MAP[table_name]
        mapper = class_mapper(model)
        internal_only = _INTERNAL_ONLY_FIELDS.get(table_name, frozenset()) if scope == "client" else frozenset()

        fields: list[dict[str, Any]] = []
        for column in mapper.columns:
            if not _is_orm_field_visible(column.name) or column.name in internal_only:
                continue
            fields.append(
                {
                    "name": column.name,
                    "label": column.name.replace("_", " ").title(),
                    "type": str(column.type),
                    "nullable": column.nullable,
                    "is_json": False,
                }
            )

        if table_name == "account_member":
            fields.extend(_ACCOUNT_MEMBER_VIRTUAL_FIELDS)

        return sorted(fields, key=lambda x: x["name"])

    @staticmethod
    def validate_mapping(table_name: str, field_path: str) -> tuple[bool, str | None]:
        if table_name not in FieldResolver.TABLE_MODEL_MAP:
            return False, f"Unknown table: {table_name}"

        model = FieldResolver.TABLE_MODEL_MAP[table_name]
        mapper = class_mapper(model)
        first_part = field_path.split(".")[0]
        visible_columns = {col.name for col in mapper.columns if _is_orm_field_visible(col.name)}
        virtual_for_table = (
            {f["name"] for f in _ACCOUNT_MEMBER_VIRTUAL_FIELDS}
            if table_name == "account_member"
            else set()
        )
        if first_part not in visible_columns and first_part not in virtual_for_table:
            return False, f"Field '{first_part}' not found in table '{table_name}'"
        return True, None

    @staticmethod
    def suggest_mappings(
        variable_name: str,
        top_n: int = 5,
        coverage_template_id: int | None = None,
    ) -> list[dict[str, Any]]:
        from rapidfuzz import fuzz

        var_norm = _normalize_field_name(variable_name)
        var_tokens = _expand_synonyms(_tokenize_field_name(variable_name))

        candidates: list[dict[str, Any]] = []
        for table in FieldResolver.get_available_tables(coverage_template_id=coverage_template_id):
            try:
                fields = FieldResolver.get_table_fields(table["name"], scope="internal")
            except ValueError:
                continue
            for field in fields:
                bare_key = field["name"].rsplit(".", 1)[-1]
                field_norm = _normalize_field_name(bare_key)
                label_norm = _normalize_field_name(field.get("label", ""))
                field_tokens = _expand_synonyms(
                    _tokenize_field_name(bare_key)
                    | _tokenize_field_name(field.get("label", ""))
                    | _tokenize_field_name(table.get("label", ""))
                )
                name_score = max(
                    fuzz.ratio(var_norm, field_norm) / 100.0,
                    fuzz.ratio(var_norm, label_norm) / 100.0,
                )
                token_score = (
                    fuzz.token_sort_ratio(" ".join(var_tokens), " ".join(field_tokens)) / 100.0
                    if var_tokens and field_tokens
                    else 0.0
                )
                shared_tokens = var_tokens & field_tokens
                token_overlap = (
                    len(shared_tokens) / min(len(var_tokens), len(field_tokens))
                    if var_tokens and field_tokens
                    else 0.0
                )
                score = name_score * 0.3 + token_score * 0.2 + token_overlap * 0.5
                if field_norm == var_norm:
                    score = 1.0
                if score > 0:
                    candidates.append(
                        {
                            "table": table["name"],
                            "table_label": table["label"],
                            "field": field["name"],
                            "field_label": field.get("label", field["name"]),
                            "score": round(score, 4),
                        }
                    )

        candidates.sort(key=lambda c: c["score"], reverse=True)
        return candidates[:top_n]

    @staticmethod
    def suggest_mappings_bulk(
        variable_names: list[str],
        top_n: int = 5,
        coverage_template_id: int | None = None,
    ) -> dict[str, list[dict[str, Any]]]:
        return {
            name: FieldResolver.suggest_mappings(
                name,
                top_n=top_n,
                coverage_template_id=coverage_template_id,
            )
            for name in variable_names
        }
