"""Rewrite-only vehicle liability slips, four cards per Letter page."""

from __future__ import annotations

import io
from functools import lru_cache
from pathlib import Path
from typing import Any

import sqlalchemy as sa
from pypdf import PdfReader, PdfWriter
from pypdf.generic import RectangleObject
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas as rl_canvas

import models
from app.extensions import db
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.services.policy.rewrite_documents import service
from app.utils.core.settings_service import SettingsService

MASTER_PATH = Path(__file__).with_name("assets") / "liability_slip_blank.pdf"
DEFAULT_AGENT_NAME = "All-Risks Insurance Brokers Limited"

_PAGE_WIDTH, _PAGE_HEIGHT = 612.0, 792.0
_CARDS_PER_PAGE = 4
_ROW_PITCH = 174.95
_CARD1_BOTTOM_CLIP = 605.5
_FONT_BOLD = "Helvetica-Bold"


def _slip_values(context: dict[str, Any], vehicle: dict[str, Any]) -> dict[str, str]:
    data = context["data"]
    policy = data["policy"]
    address = data["addresses"]["mailing"]
    city = address.get("city") or ""
    region = " ".join(
        str(address[key]).strip() for key in ("province", "postal_code") if address.get(key)
    )
    brokerage = (policy.get("brokerage_name") or "").strip() or DEFAULT_AGENT_NAME
    return {
        "insurance_company": data["company"].get("name") or "",
        "named_insured": policy.get("named_insureds_display") or "",
        "insured_address": ", ".join(
            str(address[key]).strip() for key in ("address1", "address2") if address.get(key)
        ),
        "insured_city_province_postal": ", ".join(part for part in (city, region) if part),
        "policy_number": policy.get("policy_number") or "",
        "agent_name": brokerage,
        "effective_date": policy.get("effective_date") or "",
        "expiry_date": policy.get("expiry_date") or "",
        "vehicle_insured": vehicle.get("year_make_model") or "",
        "vin": vehicle.get("vin") or "",
    }


def _fit_font_size(text: str, max_width: float, base_size: float, min_size: float = 5.0) -> float:
    if not text:
        return base_size
    width = stringWidth(text, _FONT_BOLD, base_size)
    if width <= max_width:
        return base_size
    return max(min_size, round(base_size * (max_width / width), 2))


def _wrap_two_lines(text: str, max_width: float, size: float) -> list[str]:
    if not text:
        return []
    if stringWidth(text, _FONT_BOLD, size) <= max_width:
        return [text]
    words = text.split()
    line1: list[str] = []
    rest: list[str] = []
    for idx, word in enumerate(words):
        candidate = " ".join([*line1, word])
        if line1 and stringWidth(candidate, _FONT_BOLD, size) > max_width:
            rest = words[idx:]
            break
        line1.append(word)
    if not rest:
        return [" ".join(line1)]
    return [" ".join(line1), " ".join(rest)]


def _draw_fitted(
    pdf_canvas: rl_canvas.Canvas,
    x: float,
    y: float,
    text: str,
    max_width: float,
    base_size: float,
    *,
    min_size: float = 5.0,
) -> None:
    cleaned = " ".join(str(text or "").split())
    if not cleaned:
        return
    size = _fit_font_size(cleaned, max_width, base_size, min_size=min_size)
    pdf_canvas.setFont(_FONT_BOLD, size)
    pdf_canvas.drawString(x, y, cleaned)


def _build_overlay_page(chunk: list[dict[str, Any]]) -> bytes:
    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=(_PAGE_WIDTH, _PAGE_HEIGHT))
    c.setFillColorRGB(0, 0, 0)

    for slot, record in enumerate(chunk):
        dy = -slot * _ROW_PITCH

        # Row 0: Insurance Company (box y=753.15..769.25, label y=754.45)
        _draw_fitted(c, 42.6, 760.8 + dy, record.get("insurance_company", ""), 254.0, 8.2, min_size=5.5)

        # Row 1: Named Insured (wraps up to 2 lines) + Address + City/Prov/Postal (label y=748.2, bottom y=700.05)
        ni_size = 8.4
        named_insured = " ".join(str(record.get("named_insured") or "").split())
        ni_lines = _wrap_two_lines(named_insured, 254.0, ni_size)
        cur_y = 738.0 + dy
        line_step = 9.8
        for line in ni_lines:
            _draw_fitted(c, 42.6, cur_y, line, 254.0, ni_size, min_size=5.5)
            cur_y -= line_step
        address_line = record.get("insured_address") or ""
        if address_line:
            _draw_fitted(c, 42.6, cur_y, address_line, 254.0, 8.2, min_size=5.5)
            cur_y -= line_step
        city_line = record.get("insured_city_province_postal") or ""
        if city_line:
            _draw_fitted(c, 42.6, cur_y, city_line, 254.0, 8.2, min_size=5.5)

        # Row 2: Policy Number (left) & Agent / Brokerage (right) (label y=695.1, bottom y=674.05)
        _draw_fitted(c, 42.6, 684.5 + dy, record.get("policy_number", ""), 124.0, 8.6, min_size=5.5)
        agent_name = " ".join(str(record.get("agent_name") or "").split()) or DEFAULT_AGENT_NAME
        agent_lines = _wrap_two_lines(agent_name, 120.0, 7.6)
        agent_y = 685.8 + dy
        for line in agent_lines:
            _draw_fitted(c, 177.6, agent_y, line, 120.0, 7.6, min_size=5.5)
            agent_y -= 8.8

        # Row 3: Effective Date & Expiry Date (YYYY-MM-DD) (label y=669.1, bottom y=657.95)
        _draw_fitted(c, 42.6, 660.3 + dy, record.get("effective_date", ""), 124.0, 8.2, min_size=5.5)
        _draw_fitted(c, 177.6, 660.3 + dy, record.get("expiry_date", ""), 120.0, 8.2, min_size=5.5)

        # Row 4: Insured Vehicle & VIN (label y=653.0, bottom y=641.85)
        veh = " ".join(str(record.get("vehicle_insured") or "").split())
        vin = " ".join(str(record.get("vin") or "").split())
        veh_vin = "  ".join(part for part in (veh, vin) if part)
        _draw_fitted(c, 42.6, 644.3 + dy, veh_vin, 254.0, 8.0, min_size=5.2)

    c.save()
    return buf.getvalue()


@lru_cache(maxsize=1)
def _master_pdf_bytes() -> bytes:
    return MASTER_PATH.read_bytes()


def _render_slips(values: list[dict[str, Any]], output_path: Path | str) -> None:
    if not values:
        raise ValueError("At least one vehicle is required to render liability slips.")
    master_bytes = _master_pdf_bytes()
    probe = PdfReader(io.BytesIO(master_bytes))
    if len(probe.pages) != 1:
        raise RuntimeError("The liability-slip master must contain exactly one Letter page.")
    if tuple(probe.pages[0].mediabox) != (0, 0, _PAGE_WIDTH, _PAGE_HEIGHT):
        raise RuntimeError("The liability-slip master has invalid dimensions.")

    writer = PdfWriter()
    for page_start in range(0, len(values), _CARDS_PER_PAGE):
        chunk = values[page_start:page_start + _CARDS_PER_PAGE]
        count = len(chunk)

        bg_page = PdfReader(io.BytesIO(master_bytes)).pages[0]
        if count < _CARDS_PER_PAGE:
            cut_y = _CARD1_BOTTOM_CLIP - (count - 1) * _ROW_PITCH
            clip_box = RectangleObject((0, cut_y, _PAGE_WIDTH, _PAGE_HEIGHT))
            bg_page.mediabox = clip_box
            bg_page.cropbox = clip_box

        page = writer.add_blank_page(width=_PAGE_WIDTH, height=_PAGE_HEIGHT)
        page.merge_page(bg_page)

        overlay_bytes = _build_overlay_page(chunk)
        page.merge_page(PdfReader(io.BytesIO(overlay_bytes)).pages[0])

    writer.add_metadata({"/Title": "Motor Vehicle Liability Insurance Cards"})
    with open(output_path, "wb") as handle:
        writer.write(handle)


def generate_liability_slips(quote, vehicle_keys, *, revision=None, saved_quote=False, version=None):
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
                "The saved policy or quote changed. Reload the source and select vehicles again.", 409,
            )
    context = service.build_document_context(quote, revision, saved_quote=saved_quote)
    if context["contract_type"] != "auto":
        raise PolicyRewriteQuoteError("Liability slips are only available for Auto contracts.", 422)
    if not vehicle_keys or len(vehicle_keys) != len(set(vehicle_keys)):
        raise PolicyRewriteQuoteError("Select one or more distinct vehicles.", 422)
    vehicles = context["data"]["contract"]["vehicles"]
    by_key = {}
    for asset, vehicle in zip(context["assets"]["vehicles"], vehicles, strict=True):
        key = asset["key"]
        if not key or key in by_key:
            raise PolicyRewriteQuoteError(
                "The saved vehicle identities are invalid. Correct the saved source before generating slips.",
                409,
            )
        by_key[key] = vehicle
    if any(key not in by_key for key in vehicle_keys):
        raise PolicyRewriteQuoteError("Select vehicles from the chosen saved source.", 422)
    category_name = SettingsService.get("liability_slip_category_name", default="LIABILITY SLIP")
    category = db.session.execute(
        sa.select(models.DocumentCategory).where(
            models.DocumentCategory.name == category_name,
            models.DocumentCategory.category_type == "client_document",
            models.DocumentCategory.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if category is None:
        raise PolicyRewriteQuoteError(
            "The liability-slip document category is unavailable. Ask an administrator to configure it.",
            409,
        )
    values = [_slip_values(context, by_key[key]) for key in vehicle_keys]
    return service.store_document(
        quote,
        context,
        name="Liability Slips",
        category=category,
        render=lambda path: _render_slips(values, path),
        audit_changes={
            "document_kind": "liability_slips",
            "vehicle_keys": vehicle_keys,
            "slip_count": len(values),
        },
    )
