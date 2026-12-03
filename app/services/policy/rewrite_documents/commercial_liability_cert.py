"""Built-in Certificate of Liability Insurance (Commercial) pure-PDF generator."""

from __future__ import annotations

import io
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

import sqlalchemy as sa
from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas as rl_canvas

import models
from app.extensions import db
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.services.policy.rewrite_documents import service
from app.services.policy.rewrite_documents.auto_quote_proposal import _fmt_limit, _fmt_postal, _to_float
from app.utils.core.settings_service import SettingsService, app_now
from app.utils.documents.document_service import DocumentService

MASTER_PATH = Path(__file__).with_name("assets") / "commercial_liability.pdf"
DEFAULT_BROKERAGE_NAME = "All-Risks Insurance Brokers Limited"
_PAGE_WIDTH, _PAGE_HEIGHT = 612.0, 792.0
_FONT_BOLD = "Helvetica-Bold"
_FONT_REG = "Helvetica"
_FONT_SIG = "Times-BoldItalic"

_FALLBACK_CATEGORIES = ("CERTIFICATE", "GENERAL FORMS", "General Documents")

# Fields aligned right (limits & deductibles)
_RIGHT_ALIGN_SUFFIXES = ("_limit", "_deductible")
# Fields centered horizontally
_CENTER_FIELDS = {
    "effective_date",
    "expiry_date",
    "liability_auto_insurance_effective_date",
    "liability_auto_insurance_expiry_date",
    "liability_excess_insurance_effective_date",
    "liability_excess_insurance_expiry_date",
    "cancellation_notice_days",
    "generation_date",
}
# Tall multi-line fields (height >= 18pt) where 2-line wrapping improves readability
_MULTILINE_FIELDS = {
    "insurance_company",
    "policy_number",
    "liability_auto_insurance_insurer",
    "liability_auto_insurance_policy_number",
}
# Narrower / taller fields that look better in regular weight
_REGULAR_WEIGHT_FIELDS = {
    "liability_description_of_operations",
    "certificate_description_line1",
    "certificate_description_line2",
    "custom_coverage_1_description",
    "custom_coverage_2_description",
}


def _fmt_slash_date(raw: Any) -> str:
    """Format ISO YYYY-MM-DD (or date) as YYYY/MM/DD to match the form's column header."""
    if raw is None:
        return ""
    if isinstance(raw, date):
        return raw.strftime("%Y/%m/%d")
    text = str(raw).strip()
    if not text:
        return ""
    if len(text) >= 10 and text[4] == "-" and text[7] == "-":
        return f"{text[:4]}/{text[5:7]}/{text[8:10]}"
    return text


def _fmt_amount(raw: Any) -> str:
    if raw is None or raw == "":
        return ""
    val = _to_float(raw)
    if val is None:
        return str(raw).strip()
    if abs(val - round(val)) < 1e-6:
        return _fmt_limit(val)
    return f"${val:,.2f}"


def _clean(value: Any) -> str:
    return " ".join(str(value or "").split())


def _fmt_phone(raw: Any) -> str:
    text = _clean(raw)
    digits = "".join(ch for ch in text if ch.isdigit())
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    if len(digits) == 10 and text.replace("+", "").replace("-", "").replace(" ", "").replace("(", "").replace(")", "") == digits:
        return f"{digits[:3]}-{digits[3:6]}-{digits[6:]}"
    return text


def _format_issuer(brokerage_name: str, branch_name: str) -> str:
    if not branch_name:
        return brokerage_name
    if brokerage_name.lower() in branch_name.lower():
        return branch_name
    return f"{brokerage_name} - {branch_name}"


def _contact_dict(raw: dict[str, Any] | None) -> dict[str, str]:
    if not isinstance(raw, dict):
        return {"name": "", "address1": "", "address2": "", "city": "", "province": "", "postal_code": ""}
    return {
        "name": _clean(raw.get("name")),
        "address1": _clean(raw.get("address1")),
        "address2": _clean(raw.get("address2")),
        "city": _clean(raw.get("city")),
        "province": _clean(raw.get("province")).upper(),
        "postal_code": _fmt_postal(raw.get("postal_code")),
    }


def _coverage_included(row: dict[str, Any] | None) -> bool:
    if not isinstance(row, dict):
        return False
    if row.get("included") is False:
        return False
    if row.get("included") is True:
        return True
    return row.get("limit") is not None


def build_commercial_liability_cert_payload(
    context: dict[str, Any],
    *,
    certificate_holder: dict[str, Any] | None = None,
    additional_insured: dict[str, Any] | None = None,
    description_line1: str | None = None,
    description_line2: str | None = None,
    cancellation_notice_days: str | int | None = None,
    custom_coverages: list[dict[str, Any]] | None = None,
    broker_fax: str | None = None,
) -> dict[str, Any]:
    """Map rewrite commercial document context + certificate inputs to all 100 form fields."""
    data = context["data"]
    policy = data.get("policy") or {}
    company = data.get("company") or {}
    addresses = data.get("addresses") or {}
    mailing = addresses.get("mailing") or {}
    branch = addresses.get("branch") or {}
    contract = data.get("contract") or {}
    liability = contract.get("liability") or {}
    liab_options = liability.get("options") or {}
    liab_covs = liability.get("coverages") or {}
    auto_ins = liability.get("auto_insurance") or {}
    excess_ins = liability.get("excess_insurance") or {}

    holder = _contact_dict(certificate_holder)
    add_ins = _contact_dict(additional_insured)

    holder_addr = ", ".join(p for p in (holder["address1"], holder["address2"]) if p)
    mailing_addr = ", ".join(
        _clean(mailing.get(k)) for k in ("address1", "address2") if _clean(mailing.get(k))
    )
    branch_street = _clean(branch.get("street_display")) or ", ".join(
        _clean(branch.get(k)) for k in ("address1", "address2") if _clean(branch.get(k))
    )
    branch_city_prov = _clean(branch.get("city_province")) or ", ".join(
        p for p in (_clean(branch.get("city")), _clean(branch.get("province")).upper()) if p
    )

    # Line 1 of Box 3 always reflects the saved policy's liability Description of Operations (even if blank).
    desc_ops = _clean(liability.get("description_of_operations"))

    liab_types = set(liability.get("commercial_liability_type") or [])
    broker_name = _clean(policy.get("broker_name"))
    brokerage_name = _clean(policy.get("brokerage_name")) or DEFAULT_BROKERAGE_NAME
    branch_name = _clean(policy.get("broker_branch_name"))
    issuer_name = _format_issuer(brokerage_name, branch_name)

    # Cancellation days: explicit input overrides policy option (60 / 30 days)
    if cancellation_notice_days is not None and str(cancellation_notice_days).strip() != "":
        cancel_days = _clean(cancellation_notice_days)
    elif liab_options.get("notice_60_days"):
        cancel_days = "60"
    elif liab_options.get("notice_30_days"):
        cancel_days = "30"
    else:
        cancel_days = ""

    fields: dict[str, Any] = {
        # Box 1 — Certificate Holder
        "certificate_holder_name": holder["name"],
        "certificate_holder_address1": holder_addr,
        "certificate_holder_city": holder["city"],
        "certificate_holder_province": holder["province"],
        "certificate_holder_postal_code": holder["postal_code"],
        # Box 2 — Named Insured
        "named_insured": _clean(policy.get("named_insureds_display"))
        or _clean(policy.get("named_insured_company_name")),
        "insured_mailing_address1": mailing_addr,
        "insured_mailing_city": _clean(mailing.get("city")),
        "insured_mailing_province": _clean(mailing.get("province")).upper(),
        "insured_mailing_postal_code": _fmt_postal(mailing.get("postal_code")),
        # Box 3 — Description of Operations / Locations / Special Items
        "liability_description_of_operations": desc_ops,
        "certificate_description_line1": _clean(description_line1),
        "certificate_description_line2": _clean(description_line2),
        # Box 4 — Commercial General Liability
        "insurance_company": _clean(company.get("name")),
        "policy_number": _clean(policy.get("policy_number")),
        "effective_date": _fmt_slash_date(policy.get("effective_date")),
        "expiry_date": _fmt_slash_date(policy.get("expiry_date")),
        "liability_commercial_liability_type_claims_made": "claims_made" in liab_types,
        "liability_commercial_liability_type_occurrence": "occurrence" in liab_types,
        "liability_options_products_completed_operations": bool(
            liab_options.get("products_completed_operations")
            or _coverage_included(liab_covs.get("products_completed_operations"))
        ),
        "liability_options_employers_liability": bool(liab_options.get("employers_liability")),
        "liability_options_cross_liability": bool(liab_options.get("cross_liability")),
        "liability_options_waiver_of_subrogation": bool(
            liab_options.get("waiver_of_subrogation") or liab_options.get("waiver_in_favour")
        ),
        "liability_options_tenants_legal_liability": bool(
            liab_options.get("tenants_legal_liability")
            or _coverage_included(liab_covs.get("tenants_legal_liability"))
        ),
        "liability_options_pollution_extension": bool(
            liab_options.get("pollution_extension")
            or _coverage_included(liab_covs.get("pollution_extension"))
        ),
        "liability_options_non_owned_automobiles": bool(
            liab_options.get("non_owned_automobiles")
            or _coverage_included(liab_covs.get("non_owned_automobiles"))
        ),
        "liability_options_hired_automobiles": bool(
            liab_options.get("hired_automobiles")
            or _coverage_included(liab_covs.get("hired_automobiles"))
        ),
        # Box 5 — Cancellation
        "cancellation_notice_days": cancel_days,
        # Box 6 — Brokerage / Agency
        "brokerage_name": brokerage_name,
        "brokerage_address1": branch_street,
        "brokerage_city_province": branch_city_prov,
        "brokerage_postal_code": _fmt_postal(branch.get("postal_code")),
        "broker_client_id": _clean(policy.get("account_customer_code")),
        # Box 7 — Additional Insured
        "additional_insured_name": add_ins["name"],
        "additional_insured_address1": add_ins["address1"],
        "additional_insured_address2": add_ins["address2"],
        "additional_insured_city": add_ins["city"],
        "additional_insured_province": add_ins["province"],
        "additional_insured_postal_code": add_ins["postal_code"],
        # Box 8 — Certificate Authorization
        "authorization_issuer": issuer_name,
        "authorization_representative": broker_name,
        "authorization_signature": broker_name,
        "broker_phone": _fmt_phone(policy.get("broker_phone")),
        "broker_fax": _fmt_phone(broker_fax),
        "generation_date": _fmt_slash_date(policy.get("generation_date") or app_now().date().isoformat()),
        "broker_email": _clean(policy.get("broker_email")),
    }

    # CGL Coverage amounts & Personal Injury checkboxes
    for cov_key in (
        "general_aggregate",
        "each_occurrence",
        "products_completed_operations",
        "personal_injury",
        "personal_advertising_injury",
        "medical_payments",
        "tenants_legal_liability",
        "pollution_extension",
        "non_owned_automobiles",
        "hired_automobiles",
    ):
        row = liab_covs.get(cov_key) if isinstance(liab_covs, dict) else None
        inc = _coverage_included(row)
        if cov_key in ("personal_injury", "personal_advertising_injury"):
            fields[f"liability_coverages_{cov_key}_included"] = inc
        if isinstance(row, dict) and row.get("included") is not False and (inc or row.get("deductible") is not None):
            fields[f"liability_coverages_{cov_key}_deductible"] = _fmt_amount(row.get("deductible"))
            fields[f"liability_coverages_{cov_key}_limit"] = _fmt_amount(row.get("limit"))

    # Optional Custom Coverages (up to 2 rows)
    for slot_idx, custom in enumerate((custom_coverages or [])[:2], start=1):
        if not isinstance(custom, dict):
            continue
        desc = _clean(custom.get("description"))
        ded = _fmt_amount(custom.get("deductible"))
        lim = _fmt_amount(custom.get("limit"))
        if desc or ded or lim:
            fields[f"custom_coverage_{slot_idx}_included"] = True
            fields[f"custom_coverage_{slot_idx}_description"] = desc
            fields[f"custom_coverage_{slot_idx}_deductible"] = ded
            fields[f"custom_coverage_{slot_idx}_limit"] = lim

    # Automobile Liability section
    auto_opts = auto_ins.get("options") or {}
    auto_covs = auto_ins.get("coverages") or {}
    auto_active = auto_ins.get("included") is not False and bool(
        auto_ins.get("included")
        or _clean(auto_ins.get("insurer"))
        or _clean(auto_ins.get("policy_number"))
        or any(auto_opts.values())
        or any(_coverage_included(v) for v in auto_covs.values() if isinstance(v, dict))
    )
    if auto_active:
        fields["liability_auto_insurance_insurer"] = _clean(auto_ins.get("insurer"))
        fields["liability_auto_insurance_policy_number"] = _clean(auto_ins.get("policy_number"))
        fields["liability_auto_insurance_effective_date"] = _fmt_slash_date(auto_ins.get("effective_date"))
        fields["liability_auto_insurance_expiry_date"] = _fmt_slash_date(auto_ins.get("expiry_date"))
        for opt_key in ("described_automobiles", "all_owned_automobiles", "leased_automobiles"):
            fields[f"liability_auto_insurance_options_{opt_key}"] = bool(auto_opts.get(opt_key))
        for cov_key in (
            "combined_liability",
            "bodily_injury_per_person",
            "bodily_injury_per_accident",
            "property_damage",
        ):
            row = auto_covs.get(cov_key) if isinstance(auto_covs, dict) else None
            if (
                isinstance(row, dict)
                and row.get("included") is not False
                and (_coverage_included(row) or row.get("deductible") is not None)
            ):
                fields[f"liability_auto_insurance_coverages_{cov_key}_deductible"] = _fmt_amount(row.get("deductible"))
                fields[f"liability_auto_insurance_coverages_{cov_key}_limit"] = _fmt_amount(row.get("limit"))

    # Excess Liability section
    excess_covs = excess_ins.get("coverages") or {}
    excess_active = excess_ins.get("included") is not False and bool(
        excess_ins.get("included")
        or _clean(excess_ins.get("insurer"))
        or _clean(excess_ins.get("policy_number"))
        or any(_coverage_included(v) for v in excess_covs.values() if isinstance(v, dict))
    )
    if excess_active:
        fields["liability_excess_insurance_included"] = True
        fields["liability_excess_insurance_insurer"] = _clean(excess_ins.get("insurer"))
        fields["liability_excess_insurance_policy_number"] = _clean(excess_ins.get("policy_number"))
        fields["liability_excess_insurance_effective_date"] = _fmt_slash_date(excess_ins.get("effective_date"))
        fields["liability_excess_insurance_expiry_date"] = _fmt_slash_date(excess_ins.get("expiry_date"))
        for cov_key in ("each_occurrence", "aggregate"):
            row = excess_covs.get(cov_key) if isinstance(excess_covs, dict) else None
            if (
                isinstance(row, dict)
                and row.get("included") is not False
                and (_coverage_included(row) or row.get("deductible") is not None)
            ):
                fields[f"liability_excess_insurance_coverages_{cov_key}_deductible"] = _fmt_amount(row.get("deductible"))
                fields[f"liability_excess_insurance_coverages_{cov_key}_limit"] = _fmt_amount(row.get("limit"))

    return fields


@lru_cache(maxsize=1)
def _master_field_geometry() -> dict[str, tuple[float, float, float, float, str]]:
    """Read exact widget rectangles and field types once from the bundled master PDF."""
    reader = PdfReader(str(MASTER_PATH))
    if len(reader.pages) != 1:
        raise RuntimeError("The commercial liability certificate master must have exactly one page.")
    page = reader.pages[0]
    annots = page.get("/Annots")
    if annots is None:
        raise RuntimeError("The commercial liability certificate master is missing field geometry.")
    geometry: dict[str, tuple[float, float, float, float, str]] = {}
    for annot_ref in annots.get_object():
        obj = annot_ref.get_object()
        parent = obj.get("/Parent")
        pobj = parent.get_object() if parent is not None else {}
        name = str(obj.get("/T") or pobj.get("/T") or "")
        ft = str(obj.get("/FT") or pobj.get("/FT") or "")
        rect = obj.get("/Rect")
        if name and rect and len(rect) == 4:
            geometry[name] = (float(rect[0]), float(rect[1]), float(rect[2]), float(rect[3]), ft)
    return geometry


def _fit_size(text: str, font_name: str, max_w: float, base: float, min_size: float = 4.8) -> float:
    w = stringWidth(text, font_name, base)
    if w <= max_w:
        return base
    return max(min_size, round(base * (max_w / w), 2))


def _wrap_two_lines(text: str, font_name: str, max_w: float, size: float) -> list[str]:
    if stringWidth(text, font_name, size) <= max_w:
        return [text]
    words = text.split()
    line1: list[str] = []
    rest: list[str] = []
    for idx, word in enumerate(words):
        cand = " ".join([*line1, word])
        if line1 and stringWidth(cand, font_name, size) > max_w:
            rest = words[idx:]
            break
        line1.append(word)
    if not rest:
        return [" ".join(line1)]
    return [" ".join(line1), " ".join(rest)]


def _draw_checkmark(c: rl_canvas.Canvas, x1: float, y1: float, x2: float, y2: float) -> None:
    """Draw a crisp vector X centered inside the form's printed checkbox square."""
    pad_x = (x2 - x1) * 0.14
    pad_y = (y2 - y1) * 0.14
    c.saveState()
    c.setStrokeColorRGB(0, 0, 0)
    c.setLineWidth(0.95)
    c.setLineCap(1)
    c.line(x1 + pad_x, y1 + pad_y, x2 - pad_x, y2 - pad_y)
    c.line(x1 + pad_x, y2 - pad_y, x2 - pad_x, y1 + pad_y)
    c.restoreState()


def _build_overlay(fields: dict[str, Any], geometry: dict[str, tuple[float, float, float, float, str]]) -> bytes:
    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=(_PAGE_WIDTH, _PAGE_HEIGHT))
    c.setFillColorRGB(0, 0, 0)

    for name, (x1, y1, x2, y2, ft) in geometry.items():
        val = fields.get(name)
        if name == "authorization_signature":
            sig_name = _clean(val)
            if sig_name:
                c.saveState()
                clip = c.beginPath()
                clip.rect(x1, y1, x2 - x1, y2 - y1)
                c.clipPath(clip, stroke=0, fill=0)
                c.setFillColorRGB(0.11, 0.14, 0.19)
                sz = _fit_size(sig_name, _FONT_SIG, (x2 - x1) - 6, 13.5, min_size=8.0)
                c.setFont(_FONT_SIG, sz)
                c.drawString(x1 + 3, y1 + ((y2 - y1) - sz * 0.72) / 2, sig_name)
                c.restoreState()
            continue

        if ft == "/Btn":
            if bool(val):
                _draw_checkmark(c, x1, y1, x2, y2)
            continue

        text = _clean(val)
        if not text:
            continue

        box_w = x2 - x1
        box_h = y2 - y1
        pad_x = 2.4
        avail_w = max(8.0, box_w - 2 * pad_x)
        font_name = _FONT_REG if name in _REGULAR_WEIGHT_FIELDS else _FONT_BOLD

        c.saveState()
        clip = c.beginPath()
        clip.rect(x1, y1 - 1, box_w, box_h + 2)
        c.clipPath(clip, stroke=0, fill=0)
        try:
            if name in _MULTILINE_FIELDS and box_h >= 18.0:
                base_sz = 7.4
                lines = _wrap_two_lines(text, font_name, avail_w, base_sz)
                if len(lines) == 1:
                    sz = _fit_size(lines[0], font_name, avail_w, base_sz, min_size=5.0)
                    c.setFont(font_name, sz)
                    baseline = y1 + (box_h - sz * 0.72) / 2
                    c.drawCentredString((x1 + x2) / 2, baseline, lines[0])
                else:
                    line_sz = min(
                        _fit_size(lines[0], font_name, avail_w, 6.8, min_size=4.8),
                        _fit_size(lines[1], font_name, avail_w, 6.8, min_size=4.8),
                    )
                    c.setFont(font_name, line_sz)
                    gap = line_sz * 1.25
                    mid_y = (y1 + y2) / 2
                    c.drawCentredString((x1 + x2) / 2, mid_y + gap * 0.18, lines[0])
                    c.drawCentredString((x1 + x2) / 2, mid_y - gap * 0.82, lines[1])
                continue

            base_sz = min(8.2, max(6.4, box_h * 0.64))
            if name in _CENTER_FIELDS:
                base_sz = min(7.6, base_sz)
            sz = _fit_size(text, font_name, avail_w, base_sz, min_size=4.8)
            c.setFont(font_name, sz)
            baseline = y1 + (box_h - sz * 0.72) / 2

            if name.endswith(_RIGHT_ALIGN_SUFFIXES):
                c.drawRightString(x2 - pad_x, baseline, text)
            elif name in _CENTER_FIELDS:
                c.drawCentredString((x1 + x2) / 2, baseline, text)
            else:
                c.drawString(x1 + pad_x, baseline, text)
        finally:
            c.restoreState()

    c.save()
    return buf.getvalue()


def render_commercial_liability_cert(fields: dict[str, Any]) -> io.BytesIO:
    """Render a flattened, pure-PDF Certificate of Liability Insurance stream."""
    geometry = _master_field_geometry()
    reader = PdfReader(str(MASTER_PATH))
    writer = PdfWriter()
    page = writer.add_page(reader.pages[0])
    if "/Annots" in page:
        del page[NameObject("/Annots")]

    overlay_bytes = _build_overlay(fields, geometry)
    overlay_page = PdfReader(io.BytesIO(overlay_bytes)).pages[0]
    page.merge_page(overlay_page)

    if "/AcroForm" in writer._root_object:
        del writer._root_object[NameObject("/AcroForm")]
    policy_no = _clean(fields.get("policy_number"))
    title = f"Certificate of Liability Insurance - {policy_no}" if policy_no else "Certificate of Liability Insurance"
    writer.add_metadata({"/Title": title})

    output = io.BytesIO()
    writer.write(output)
    output.seek(0)
    return output


def _resolve_cert_category() -> models.DocumentCategory:
    configured = SettingsService.get("commercial_liability_cert_category_name", default="CERTIFICATE")
    candidates = [configured, *[name for name in _FALLBACK_CATEGORIES if name != configured]]
    rows = db.session.execute(
        sa.select(models.DocumentCategory).where(
            models.DocumentCategory.name.in_(candidates),
            models.DocumentCategory.category_type == "client_document",
            models.DocumentCategory.is_active.is_(True),
        )
    ).scalars().all()
    by_name = {row.name: row for row in rows}
    for name in candidates:
        if name in by_name:
            return by_name[name]
    raise PolicyRewriteQuoteError(
        "The certificate document category is unavailable. Ask an administrator to configure it.", 409,
    )


def _load_additional_interest(contact_id: int | None, label: str) -> dict[str, Any] | None:
    if contact_id is None:
        return None
    entity = db.session.get(models.AdditionalInterest, contact_id)
    if entity is None:
        raise PolicyRewriteQuoteError(f"The selected contact for {label} was not found.", 422)
    return {
        "name": entity.name,
        "address1": entity.address1,
        "address2": entity.address2,
        "city": entity.city,
        "province": entity.province,
        "postal_code": entity.postal_code,
    }


def generate_and_track_commercial_liability_cert(
    quote,
    *,
    certificate_holder_id: int | None = None,
    additional_insured_id: int | None = None,
    additional_insured_same_as_holder: bool = False,
    holder_snapshot_fallback: dict[str, Any] | None = None,
    additional_insured_snapshot_fallback: dict[str, Any] | None = None,
    description_line1: str | None = None,
    description_line2: str | None = None,
    cancellation_notice_days: str | int | None = None,
    custom_coverages: list[dict[str, Any]] | None = None,
    broker_fax: str | None = None,
    revision=None,
    saved_quote: bool = False,
    version: int | None = None,
    actor: models.User | None = None,
    reissued_from_id: int | None = None,
    supersede_previous: bool = True,
    delivery_email: str | None = None,
    notes: str | None = None,
    commit: bool = True,
):
    """Generate a Commercial Liability COI PDF and record a tracked certificate entry atomically."""
    from app.services.policy.rewrite_documents.certificate_service import (
        record_commercial_liability_certificate,
    )

    if saved_quote:
        locked_quote = db.session.execute(
            sa.select(models.PolicyRewriteQuote)
            .where(models.PolicyRewriteQuote.id == quote.id)
            .with_for_update(read=True)
            .execution_options(populate_existing=True)
        ).scalar_one_or_none()
        if locked_quote is None:
            raise PolicyRewriteQuoteError("Policy not found.", 404)
        quote = locked_quote
        if version != quote.version:
            raise PolicyRewriteQuoteError(
                "The saved policy or quote changed. Reload the source and try again.", 409,
            )

    context = service.build_document_context(quote, revision, saved_quote=saved_quote)
    if context["contract_type"] != "commercial":
        raise PolicyRewriteQuoteError(
            "Certificates of Liability Insurance are only available for Commercial contracts.", 422,
        )

    holder = (
        _load_additional_interest(certificate_holder_id, "Certificate Holder")
        if certificate_holder_id is not None
        else (dict(holder_snapshot_fallback) if isinstance(holder_snapshot_fallback, dict) else None)
    )
    if additional_insured_same_as_holder:
        add_insured = holder
    elif additional_insured_id is not None:
        add_insured = _load_additional_interest(additional_insured_id, "Additional Insured")
    elif isinstance(additional_insured_snapshot_fallback, dict):
        add_insured = dict(additional_insured_snapshot_fallback)
    else:
        add_insured = None

    category = _resolve_cert_category()
    fields = build_commercial_liability_cert_payload(
        context,
        certificate_holder=holder,
        additional_insured=add_insured,
        description_line1=description_line1,
        description_line2=description_line2,
        cancellation_notice_days=cancellation_notice_days,
        custom_coverages=custom_coverages,
        broker_fax=broker_fax,
    )

    def _write_pdf(output_path: Path):
        stream = render_commercial_liability_cert(fields)
        Path(output_path).write_bytes(stream.getvalue())

    document = service.store_document(
        quote,
        context,
        name="Certificate of Liability Insurance",
        category=category,
        render=_write_pdf,
        audit_changes={
            "document_kind": "commercial_liability_certificate",
            "certificate_holder_id": certificate_holder_id,
            "additional_insured_id": certificate_holder_id if additional_insured_same_as_holder else additional_insured_id,
            "reissued_from_id": reissued_from_id,
        },
        commit=False,
    )

    try:
        cert = record_commercial_liability_certificate(
            db.session,
            quote=quote,
            document=document,
            certificate_holder_id=certificate_holder_id,
            certificate_holder_snapshot=holder,
            additional_insured_id=additional_insured_id,
            additional_insured_same_as_holder=additional_insured_same_as_holder,
            additional_insured_snapshot=add_insured,
            description_line1=description_line1,
            description_line2=description_line2,
            cancellation_notice_days=cancellation_notice_days,
            custom_coverages=custom_coverages,
            broker_fax=broker_fax,
            actor=actor,
            reissued_from_id=reissued_from_id,
            supersede_previous=supersede_previous,
            delivery_email=delivery_email,
            notes=notes,
        )
        if commit:
            db.session.commit()
        return document, cert
    except Exception:
        if commit:
            db.session.rollback()
        if document.file_path:
            DocumentService.resolve_stored_path(document.file_path).unlink(missing_ok=True)
        raise
