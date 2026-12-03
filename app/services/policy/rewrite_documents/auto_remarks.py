"""Fill the original Auto remarks layout, expanding its vehicle answer rows."""

from functools import lru_cache
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

import sqlalchemy as sa
from pypdf import PdfReader, PdfWriter, Transformation
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer

import models
from app.extensions import db
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError

from .context import build_document_context

MASTER_PATH = Path(__file__).with_name("assets") / "auto_remarks_layout.pdf"
# Original heading, answer-row and divider positions, in top-down points.
_COVERAGES = (
    ("collision", 95.5, 167.5, 187.02, 190.2, 117.6, 350.3),
    ("comprehensive", 190.2, 223.0, 241.32, 244.5, 117.6, 350.3),
    ("all_perils", 244.5, 287.1, 305.4, 308.6, 117.6, 350.3),
    ("opcf_43", 308.6, 340.2, 359.70, 362.9, 117.6, 350.3),
    ("loss_of_use", 362.9, 394.5, 414.06, 417.2, 117.6, 351.9),
    ("opcf27", 417.2, 468.4, 487.92, 491.2, 117.6, 351.9),
    ("accident_forgiveness", 491.2, 522.7, 542.22, 545.5, 117.6, 351.9),
    ("conviction_protection", 545.5, 567.3, 586.80, 590.0, 117.6, 351.9),
    ("telematics", 590.0, 611.8, 631.32, 635.0, 110.0, 351.9),
)
_ROW_PITCH = 13
_ROW_HEIGHT = 11.5
_VEHICLES_PER_BATCH = 4
_ANSWERS = {
    "applicable": "Applicable", "not_applicable": "Not Applicable",
    "yes": "Yes", "no": "No", "full_pay": "Full Pay", "monthly": "Monthly",
}
_USES = {"pleasure": "Pleasure", "commute": "Commute", "business": "Business", "farm": "Farm"}


def _use_details(vehicle, key):
    record = vehicle.get("application_remarks") or {}
    state = record.get(key)
    if state is None:
        return ""
    if state == "not_applicable":
        return _ANSWERS[state]
    explanation = record.get("pleasure_reason" if key == "pleasure_use" else "business_use_type")
    use_code = vehicle.get("use_code")
    use_label = _USES.get(use_code, str(use_code).replace("_", " ").title()) if use_code else None
    return "; ".join(part for part in (
        _ANSWERS.get(state),
        f"Recorded use: {use_label}" if use_label else None,
        explanation if state == "applicable" else None,
    ) if part)


@lru_cache(maxsize=1)
def _master_pdf_bytes() -> bytes:
    return MASTER_PATH.read_bytes()


def _paste(page, piece, left, top):
    page.merge_transformed_page(piece, Transformation().translate(
        tx=left - float(piece.cropbox.left),
        ty=792 - top - float(piece.cropbox.top),
    ))


def _aggregate_use(vehicles, key):
    answers = [(vehicle.get("application_remarks") or {}).get(key) for vehicle in vehicles]
    if "applicable" in answers:
        return "applicable"
    if answers and all(answer == "not_applicable" for answer in answers):
        return "not_applicable"
    return None


def render_auto_remarks(data):
    master = PdfReader(BytesIO(_master_pdf_bytes()))
    if len(master.pages) != 24 or master.get_fields() or any(
        tuple(page.mediabox) != (0, 0, 612, 792) for page in master.pages
    ):
        raise RuntimeError("The Auto application-remarks layout master is invalid.")
    writer = PdfWriter()
    overlays = []
    continuations = []
    references = {}
    policy = data["policy"]
    remarks = data["contract"].get("application_remarks") or {}
    vehicles = data["contract"]["vehicles"]

    def text(value):
        return "" if value is None else str(value)

    def reference(label, value):
        key = (label, value)
        if key not in references:
            references[key] = len(continuations) + 1
            continuations.append(key)
        return references[key]

    def put(canvas, rect, value, label, size=8):
        value = text(value)
        if not value:
            return
        left, top, right, _bottom = rect
        if "\n" in value or stringWidth(value, "Helvetica", size) > right - left:
            number = reference(label, value)
            value = f"See continuation [{number}]"
            if stringWidth(value, "Helvetica", size) > right - left:
                value = f"[{number}]"
        canvas.setFont("Helvetica", size)
        canvas.setFillColor(colors.black)
        canvas.drawString(left, 792 - top - size, value)

    def answer(canvas, value, options):
        if value not in options:
            return
        left, top, _right, _bottom = next(iter(options.values()))
        canvas.setFont("Helvetica-Bold", 8.5)
        canvas.setFillColor(colors.black)
        canvas.drawString(left, 792 - top - 8, _ANSWERS[value])

    def header(canvas):
        dates = " / ".join(text(policy.get(key)) for key in ("effective_date", "expiry_date"))
        for index, (label, value) in enumerate((
            ("Named insured", policy.get("named_insureds_display")),
            ("Policy / Quote", policy.get("policy_number") or data.get("quote_label")),
            ("Insurer", data["company"].get("name")),
            ("Policy effective / expiry", dates if dates.strip(" /") else ""),
        )):
            if value:
                put(canvas, (72, 26 + index * 11, 540, 37 + index * 11),
                    f"{label}: {value}", label, 7.5)

    def new_page(source=None):
        page = writer.add_blank_page(width=612, height=792)
        if source is not None:
            page.merge_page(source)
        stream = BytesIO()
        canvas = Canvas(stream, pagesize=(612, 792))
        overlays.append((stream, canvas))
        header(canvas)
        return page, canvas

    def vehicle_label(canvas, vehicle, number, top):
        identity = " - ".join(part for part in (
            vehicle.get("year_make_model"), f"VIN {vehicle['vin']}" if vehicle.get("vin") else "",
        ) if part)
        value = f"Vehicle {number}" + (f" - {identity}" if identity else "")
        if stringWidth(value, "Helvetica", 7.5) > 140:
            value = f"Vehicle {number} [{reference(f'Vehicle {number}', identity)}]"
        put(canvas, (400, top, 540, top + _ROW_HEIGHT), value, f"Vehicle {number}", 7.5)

    def coverage_answer(canvas, vehicle, number, spec, top):
        key, _heading, _row, _line, _next, first_box, last_box = spec
        answer = ((vehicle.get("application_remarks") or {}).get("coverage_discussions") or {}).get(key)
        options = ("accepted" if key == "telematics" else "applicable", "declined", "does_not_qualify")
        if answer in options:
            left = (first_box, 215.9, last_box)[options.index(answer)]
            canvas.setFont("Helvetica-Bold", 6)
            canvas.drawString(left + 1.8, 792 - top - 7.1, "X")
        vehicle_label(canvas, vehicle, number, top)

    _page, canvas = new_page(master.pages[0])
    underwriter = "\n".join(part for part in (
        text(remarks.get("underwriter_name")),
        f"Reason for referral: {remarks['referral_reason']}" if remarks.get("referral_reason") else "",
    ) if part)
    for rect, value, label in (
        ((355, 136, 540, 147), underwriter, "Underwriter and reason for referral"),
        ((223, 148, 540, 159), remarks.get("account_executive", policy.get("broker_name")), "Name of Account Executive"),
        ((235, 159, 540, 170), " ".join(text(remarks.get(key)) for key in ("bound_date", "bound_time")).strip(), "Date and time bound (Toronto)"),
        ((333, 171, 540, 182), remarks.get("insured_relationship"), "Relationship between named insureds"),
        ((376, 183, 460, 194), remarks.get("home_policy_number") if remarks.get("home_cross_file") == "applicable" else None, "Homeowners cross-file policy number"),
        ((300, 206, 540, 217), {True: "Yes", False: "No"}.get(remarks.get("ownership_reviewed")), "Ownership received and reviewed"),
        ((144, 228, 540, 239), remarks.get("company_approval_explanation") if remarks.get("company_approval") in ("yes", "no") else None, "Company underwriting approval explanation"),
        ((228, 251, 540, 262), remarks.get("opcf28a_details") if remarks.get("opcf28a") == "applicable" else None, "OPCF 28A details"),
        ((200, 273, 540, 284), remarks.get("non_payment_details") if remarks.get("non_payment_history") == "applicable" else None, "Lapse/cancellations for non-payment details"),
        ((301, 484, 540, 495), remarks.get("spouse_unlicensed_reason") if remarks.get("spouse_unlicensed") == "applicable" else None, "Spouse does not have a licence - reason"),
    ):
        put(canvas, rect, value, label)
    answer(canvas, remarks.get("home_cross_file"), {
        "not_applicable": (205, 183, 265, 193), "applicable": (288, 183, 332, 193),
    })
    answer(canvas, remarks.get("payment_method"), {
        "full_pay": (235, 194, 270, 204), "monthly": (324, 194, 360, 204),
    })
    answer(canvas, remarks.get("company_approval"), {
        "yes": (402, 217, 416, 227), "no": (423, 217, 435, 227),
        "not_applicable": (449, 217, 540, 227),
    })
    answer(canvas, remarks.get("opcf28a"), {
        "applicable": (180, 239, 224, 249), "not_applicable": (261, 239, 322, 249),
    })
    answer(canvas, remarks.get("non_payment_history"), {
        "applicable": (271, 262, 316, 272), "not_applicable": (360, 262, 421, 272),
    })
    for collection, flag, top, label, not_applicable in (
        ("autoplus_operators", "autoplus_other_operators", 329, "Other operators on Autoplus/DASH not on the application", 218),
        ("household_operators", "household_other_operators", 373, "Other household operators not on the application", 216),
    ):
        value = "\n".join(
            f"Operator {index + 1}: " + "; ".join(
                f"{name}: {operator[key]}" for key, name in (
                    ("name", "Name"), ("relationship", "Relationship"), ("licence_number", "Driver's licence number"),
                    ("insurance_company", "Insurance company"), ("policy_number", "Policy number"), ("expiry_date", "Expiry date"),
                ) if operator.get(key) is not None
            ) for index, operator in enumerate(remarks.get(collection) or [])
            if remarks.get(flag) == "applicable"
        )
        put(canvas, (133, top, 540, top + 11), value, label)
        answer(canvas, remarks.get(flag), {
            "applicable": (108, top - 23, 153, top - 13),
            "not_applicable": (not_applicable, top - 23, not_applicable + 61, top - 13),
        })
    pleasure_state = _aggregate_use(vehicles, "pleasure_use")
    business_state = _aggregate_use(vehicles, "business_use")
    pleasure = "" if pleasure_state == "not_applicable" else "\n".join(
        f"Vehicle {index + 1}: {details}" for index, vehicle in enumerate(vehicles)
        if (details := _use_details(vehicle, "pleasure_use"))
    )
    put(canvas, (141, 451, 540, 462), pleasure, "Vehicles rated as pleasure use and reasons")
    answer(canvas, pleasure_state, {
        "applicable": (108, 462, 153, 472), "not_applicable": (180, 462, 241, 472),
    })
    answer(canvas, remarks.get("spouse_unlicensed"), {
        "applicable": (108, 495, 153, 505), "not_applicable": (216, 495, 277, 505),
    })
    answer(canvas, business_state, {
        "applicable": (108, 529, 153, 539), "not_applicable": (216, 529, 277, 539),
    })
    extra_vehicles = []
    for index, vehicle in enumerate(vehicles):
        record = vehicle.get("application_remarks") or {}
        percentage = vehicle.get("business_pct") if record.get("business_use") == "applicable" else None
        use = "" if business_state == "not_applicable" else _use_details(vehicle, "business_use")
        if index < 3:
            top = 551 + index * 11
            amount = text(percentage).removesuffix(".0")
            label = f"Vehicle {index + 1} - business use percentage"
            if stringWidth(amount, "Helvetica", 8) > 28:
                amount = f"[{reference(label, amount + '%')}]"
            put(canvas, (150, top, 178, top + 11), amount, label)
            put(canvas, (268, top, 540, top + 11), use, f"Vehicle {index + 1} - type of business use")
        elif percentage is not None or use:
            value = "\n".join(filter(None, (
                f"Percentage: {text(percentage).removesuffix('.0')}%" if percentage is not None else "",
                f"Type of use: {use}" if use else "",
            )))
            extra_vehicles.append(reference(f"Vehicle {index + 1} - business use", value))
    if extra_vehicles:
        numbers = f"[{extra_vehicles[0]}]"
        if len(extra_vehicles) > 1:
            numbers += f"-[{extra_vehicles[-1]}]"
        put(canvas, (290, 529, 540, 540), f"Additional vehicles: see continuation {numbers}", "Additional vehicles")
    answer(canvas, remarks.get("commercial_ridesharing"), {
        "applicable": (252, 595, 298, 605), "not_applicable": (360, 595, 421, 605),
    })
    put(canvas, (433, 595, 540, 606),
        remarks.get("commercial_ridesharing_details") if remarks.get("commercial_ridesharing") == "applicable" else None,
        "Commercial use/ridesharing details")

    if len(vehicles) == 1:
        _page, canvas = new_page(master.pages[1])
        for spec in _COVERAGES:
            coverage_answer(canvas, vehicles[0], 1, spec, spec[2])
    elif vehicles:
        page = None
        for start in range(0, len(vehicles), _VEHICLES_PER_BATCH):
            batch = vehicles[start:start + _VEHICLES_PER_BATCH]
            page, canvas = new_page()
            _paste(page, master.pages[21], 72, 70)
            put(canvas, (400, 73, 540, 85), f"Vehicles {start + 1}-{start + len(batch)}", "Vehicles", 8)
            top = 95.5
            for index, spec in enumerate(_COVERAGES):
                _key, heading, row, divider, following, _first, _last = spec
                height = following - heading + (len(batch) - 1) * _ROW_PITCH
                if top + height > 635:
                    page, canvas = new_page()
                    _paste(page, master.pages[21], 72, 70)
                    put(canvas, (400, 73, 540, 85), f"Vehicles {start + 1}-{start + len(batch)} (continued)", "Vehicles", 7.5)
                    top = 95.5
                _paste(page, master.pages[2 + index * 2], 72, top)
                answer_top = top + row - heading
                for offset, vehicle in enumerate(batch):
                    position = answer_top + offset * _ROW_PITCH
                    _paste(page, master.pages[3 + index * 2], 72, position)
                    coverage_answer(canvas, vehicle, start + offset + 1, spec, position)
                _paste(page, master.pages[23], 72, top + divider - heading + (len(batch) - 1) * _ROW_PITCH)
                top += height
        if page is not None:
            _paste(page, master.pages[22], 72, 645)
    else:
        page, _canvas = new_page(master.pages[1])

    if continuations:
        body = ParagraphStyle("RemarksContinuation", fontName="Helvetica", fontSize=9, leading=12)
        heading = ParagraphStyle("RemarksContinuationHeading", parent=body, fontName="Helvetica-Bold",
                                 keepWithNext=True, spaceBefore=8, spaceAfter=4)
        story = []
        for number, (label, value) in enumerate(continuations, 1):
            story.extend((
                Paragraph(escape(f"[{number}] {label}"), heading),
                Paragraph(escape(value).replace("\n", "<br/>"), body),
                Spacer(1, 8),
                HRFlowable(width="100%", thickness=1, color=colors.HexColor("#a0a0a0")),
            ))
        stream = BytesIO()
        SimpleDocTemplate(stream, pagesize=(612, 792), leftMargin=72, rightMargin=72,
                          topMargin=155, bottomMargin=65).build(story)
        continuation_pdf = PdfReader(stream)
        for content in continuation_pdf.pages:
            page, canvas = new_page()
            _paste(page, master.pages[20], 72, 86)
            put(canvas, (72, 138, 540, 150), "Application details (continued)", "Continuation", 9)
            page.merge_page(content)

    for index, (stream, canvas) in enumerate(overlays):
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.black)
        if continuations:
            canvas.drawString(72, 42, "References [n] are printed in the application details continuation.")
        canvas.drawRightString(540, 30, f"Page {index + 1}")
        canvas.save()
        writer.pages[index].merge_page(PdfReader(stream).pages[0])
    writer.add_metadata({"/Title": "Auto Application Remarks"})
    writer.compress_identical_objects()
    output = BytesIO()
    writer.write(output)
    output.seek(0)
    return output


def print_auto_remarks(quote, *, revision=None, saved_quote=False, version=None):
    if saved_quote:
        # Keep the checked quote version and its correction/change source consistent.
        quote = db.session.execute(
            sa.select(models.PolicyRewriteQuote)
            .where(
                models.PolicyRewriteQuote.id == quote.id,
                models.PolicyRewriteQuote.client_customer_code == quote.client_customer_code,
            )
            .with_for_update(read=True)
            .execution_options(populate_existing=True)
        ).scalar_one_or_none()
        if quote is None:
            raise PolicyRewriteQuoteError("The saved quote or policy is no longer available.", 404)
        if version != quote.version:
            raise PolicyRewriteQuoteError("The saved quote or policy changed. Reload before printing remarks.", 409)
    context = build_document_context(
        quote, revision, saved_quote=saved_quote, allow_recorded_revision=True,
    )
    if context["contract_type"] != "auto":
        raise PolicyRewriteQuoteError("Application remarks are only available for Auto contracts.", 422)
    data = context["data"]
    data["quote_label"] = f"Quote {quote.id}"
    return render_auto_remarks(data)
