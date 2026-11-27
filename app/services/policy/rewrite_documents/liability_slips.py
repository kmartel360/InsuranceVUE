"""Rewrite-only vehicle liability slips, four cards per Letter page."""

import io
import tempfile
from pathlib import Path

import sqlalchemy as sa
from pypdf import PdfReader, PdfWriter, Transformation
from pypdf.generic import NameObject, TextStringObject

import models
from app.extensions import db
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from app.services.policy.rewrite_documents import service
from app.utils.core.settings_service import SettingsService
from app.utils.documents.template_service import TemplateService

MASTER_PATH = Path(__file__).with_name("assets") / "liability_slip.pdf"
_FIELDS = {
    "insurance_company", "named_insured", "insured_address", "insured_city_province_postal",
    "policy_number", "effective_date", "expiry_date", "vehicle_insured", "vin",
}
_PAGE_WIDTH, _PAGE_HEIGHT = 612, 792
_CARD_WIDTH, _CARD_HEIGHT = 528, 170
_CARDS_PER_PAGE = 4
_TOP_MARGIN, _LEFT_MARGIN, _ROW_PITCH = 32, 42, 186


def _slip_values(context, vehicle):
    data = context["data"]
    policy = data["policy"]
    address = data["addresses"]["mailing"]
    city = address.get("city") or ""
    region = " ".join(str(address[key]).strip() for key in ("province", "postal_code") if address.get(key))
    return {
        "insurance_company": data["company"].get("name") or "",
        "named_insured": policy.get("named_insureds_display") or "",
        "insured_address": ", ".join(str(address[key]).strip() for key in ("address1", "address2") if address.get(key)),
        "insured_city_province_postal": ", ".join(part for part in (city, region) if part),
        "policy_number": policy.get("policy_number") or "",
        "effective_date": policy.get("effective_date") or "",
        "expiry_date": policy.get("expiry_date") or "",
        "vehicle_insured": vehicle.get("year_make_model") or "",
        "vin": vehicle.get("vin") or "",
    }


def _render_slips(values, output_path):
    master = MASTER_PATH.read_bytes()
    reader = PdfReader(io.BytesIO(master))
    if set(reader.get_fields() or {}) != _FIELDS or len(reader.pages) != 1:
        raise RuntimeError("The liability-slip master has an invalid field inventory.")
    if tuple(reader.pages[0].mediabox) != (0, 0, _CARD_WIDTH, _CARD_HEIGHT):
        raise RuntimeError("The liability-slip master has invalid dimensions.")
    batch = PdfWriter()
    fields = {}
    for index, record in enumerate(values):
        reader = PdfReader(io.BytesIO(master))
        # Let pdftk fit long saved values instead of silently clipping fixed-size text.
        for annotation in reader.pages[0].get("/Annots", []):
            annotation.get_object()[NameObject("/DA")] = TextStringObject("/Helv 0 Tf 0 g")
        prefix = f"slip_{index}"
        reader.add_form_topname(prefix)
        batch.append(reader)
        fields.update({f"{prefix}.{name}": value for name, value in record.items()})

    with tempfile.TemporaryDirectory(prefix="rewrite-liability-") as directory:
        input_path = Path(directory) / "batch.pdf"
        filled_path = Path(directory) / "filled.pdf"
        batch.write(input_path)
        # One renderer invocation for the entire selection, not one process per vehicle.
        TemplateService.fill_pdf_form(str(input_path), fields, str(filled_path))
        filled = PdfReader(filled_path)
        if len(filled.pages) != len(values) or filled.get_fields():
            raise RuntimeError("The liability-slip renderer did not produce the expected flattened cards.")
        result = PdfWriter()
        for index, card in enumerate(filled.pages):
            slot = index % _CARDS_PER_PAGE
            if slot == 0:
                result.add_blank_page(width=_PAGE_WIDTH, height=_PAGE_HEIGHT)
            result.pages[-1].merge_transformed_page(
                card,
                Transformation().translate(
                    tx=_LEFT_MARGIN,
                    ty=_PAGE_HEIGHT - _TOP_MARGIN - slot * _ROW_PITCH - _CARD_HEIGHT,
                ),
            )
        result.add_metadata({"/Title": "Motor Vehicle Liability Insurance Cards"})
        result.write(output_path)


def generate_liability_slips(quote, vehicle_keys, *, revision=None, saved_quote=False, version=None):
    if saved_quote and version != quote.version:
        raise PolicyRewriteQuoteError("The saved policy or quote changed. Reload the source and select vehicles again.", 409)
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
            raise PolicyRewriteQuoteError("The saved vehicle identities are invalid. Correct the saved source before generating slips.", 409)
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
        raise PolicyRewriteQuoteError("The liability-slip document category is unavailable. Ask an administrator to configure it.", 409)
    values = [_slip_values(context, by_key[key]) for key in vehicle_keys]
    return service.store_document(
        quote, context, name="Liability Slips", category=category,
        render=lambda path: _render_slips(values, path),
        audit_changes={"document_kind": "liability_slips", "vehicle_keys": vehicle_keys, "slip_count": len(values)},
    )
