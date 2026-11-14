"""One paginated application-remarks PDF for the entire saved Auto contract."""

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

import models
from app.services.policy.rewrite_auto_quote_service import PolicyRewriteQuoteError
from .context import build_document_context


COVERAGE_EXPLANATIONS = (
    ("collision", "Collision Coverage",
     "Covers losses when an insured vehicle is involved in a collision with another object or overturns. "
     "This coverage generally applies when you are at fault in an accident "
     "(damage from non-at-fault accidents is covered under the mandatory Direct Compensation-Property Damage section). "
     "Coverage is subject to the applicable deductible. "
     "Please note that hit-and-run accidents, including incidents occurring in parking lots, are covered only under collision."),
    ("comprehensive", "Comprehensive Coverage",
     "Pays for losses caused by fire; theft or attempted theft; lightning, windstorm, hail or rising water; "
     "vandalism; falling or flying objects; and earthquake. Payment is subject to the applicable deductible."),
    ("all_perils", "All Perils Coverage",
     "This option combines the coverages of Collision and Comprehensive and also includes coverage for loss or damage caused "
     "if a person who lives in your household steals a described automobile. Coverage also applies if an employee who drives "
     "or uses, services or repairs a described automobile, steals it."),
    ("opcf_43", "OPCF 43 - Waiver of Depreciation",
     "Waives depreciation if you are the original owner or lessee of the automobile and the loss or damage occurs within a "
     "specified time of the purchase or lease. For new demo vehicles there is a limitation on kilometres at the time of purchase."),
    ("loss_of_use", "OPCF 20 - Loss of Use",
     "Provides coverage for you when you need to pay for other means of transportation because of a loss or damage to your "
     "automobile caused by a peril for which you are insured. "
     "(Coverage is only available when collision and comprehensive coverage is purchased.)"),
    ("opcf27", "OPCF 27 - Non-Owned Automobile",
     "Extends coverage for loss or damage to a non-owned automobile including its equipment when the vehicle is in the care, "
     "custody, or control of the insured and when a listed insured driver drives, rents or leases an automobile that they do not own. "
     "(Coverage only available when collision and comprehensive coverage is purchased.)"),
    ("accident_forgiveness", "Accident Waiver",
     "Preserves your preferred rating if you are involved in an accident where you are deemed at fault. "
     "This protection applies to your first at-fault claim only."),
    ("conviction_protection", "Minor Conviction Protection Endorsement",
     "Prevents your rating from being affected by your first minor conviction, provided the driver has been licensed for at least 6 years or more."),
    ("telematics", "Usage Based Insurance (UBI/Telematics)",
     "The UBI program offered by the carrier has been explained to the insured in detail by the broker outlining its benefits."),
)
_APPLICABILITY = (("applicable", "Applicable"), ("not_applicable", "Not applicable"))
_DECISIONS = (("applicable", "Applicable"), ("declined", "Declined"), ("does_not_qualify", "Does not qualify"))
_ACKNOWLEDGEMENT = (
    "The Insured confirms that they have read and reviewed the information above and agree to the coverages and options selected."
)
_NO_COMMERCIAL_USE = (
    "If Not applicable is selected, the insured has confirmed that the vehicles are not used for commercial purposes, "
    "including deliveries, ridesharing (e.g. Uber or Lyft) or food delivery services (e.g. Uber Eats)."
)


def render_auto_remarks(data):
    output = BytesIO()
    body = ParagraphStyle("RemarksBody", fontName="Helvetica", fontSize=9, leading=12,
                          textColor=colors.HexColor("#1e293b"), alignment=TA_LEFT)
    label = ParagraphStyle("RemarksLabel", parent=body, fontName="Helvetica-Bold")
    heading = ParagraphStyle("RemarksHeading", parent=label, fontSize=12, leading=16,
                             spaceBefore=12, spaceAfter=6, keepWithNext=True)
    title = ParagraphStyle("RemarksTitle", parent=heading, fontSize=19, leading=23, spaceBefore=0)
    story = []

    def paragraph(value, style=body):
        text = "" if value is None else str(value)
        return Paragraph(escape(text).replace("\n", "<br/>") or "________________________", style)

    def choices(value, options=_APPLICABILITY):
        return "    ".join(f"[{'X' if value == key else ' '}] {text}" for key, text in options)

    def rows(items):
        table = Table(
            [[paragraph(key, label), paragraph(value)] for key, value in items],
            colWidths=[148, 380], splitByRow=1, splitInRow=1,
        )
        table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eff6ff")),
        ]))
        story.append(table)

    def signatures():
        lines = Table([
            [paragraph("X________________________________"), paragraph("X________________________________")],
            [paragraph("Named insured signature"), paragraph("Named insured signature")],
        ], colWidths=[264, 264])
        lines.setStyle(TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
        story.append(KeepTogether([
            Spacer(1, 12),
            paragraph(_ACKNOWLEDGEMENT, label),
            Spacer(1, 22),
            lines,
        ]))

    policy = data["policy"]
    remarks = data["contract"].get("application_remarks") or {}
    story.append(paragraph("Auto Application Remarks", title))
    rows([
        ("Named insured", policy.get("named_insureds_display")),
        ("Policy / Quote", policy.get("policy_number") or data.get("quote_label")),
        ("Insurer", data["company"].get("name")),
        ("Policy effective / expiry", " / ".join(str(policy.get(key) or "") for key in ("effective_date", "expiry_date"))),
    ])
    story.append(paragraph("Underwriting and application details", heading))
    rows([
        ("Underwriter", remarks.get("underwriter_name")),
        ("Reason for referral", remarks.get("referral_reason")),
        ("Account executive", remarks.get("account_executive")),
        ("Date and time bound (Toronto)", " ".join(str(remarks.get(key) or "") for key in ("bound_date", "bound_time"))),
        ("Relationship between named insureds", remarks.get("insured_relationship")),
        ("Homeowners cross-file", choices(remarks.get("home_cross_file"))),
        ("Home policy number", remarks.get("home_policy_number")),
        ("Premium payment", choices(remarks.get("payment_method"), (("full_pay", "Full pay"), ("monthly", "Monthly")))),
        ("Ownership received and reviewed", choices(remarks.get("ownership_reviewed"), ((True, "Yes"), (False, "No")))),
        ("Company underwriting approval on file", choices(remarks.get("company_approval"), (("yes", "Yes"), ("no", "No"), ("not_applicable", "Not applicable")))),
        ("Approval explanation", remarks.get("company_approval_explanation")),
        ("OPCF 28A", choices(remarks.get("opcf28a"))),
        ("OPCF 28A details", remarks.get("opcf28a_details")),
        ("Lapse / cancellation for non-payment", choices(remarks.get("non_payment_history"))),
        ("Non-payment details", remarks.get("non_payment_details")),
    ])
    story.append(paragraph("Other operators", heading))
    story.append(paragraph(
        "Review prior policy details on DASH/Autoplus to verify discrepancies in vehicle use, rating, driver assignments, cancellations and claims."
    ))
    for prefix, section, collection in (
        ("autoplus_other_operators", "On Autoplus/DASH but not on the application", "autoplus_operators"),
        ("household_other_operators", "In the household but not on the application", "household_operators"),
    ):
        rows([(section, choices(remarks.get(prefix)))])
        for index, operator in enumerate(remarks.get(collection, [])):
            story.append(paragraph(f"{section} - Operator {index + 1}", heading))
            rows([(text, operator.get(key)) for key, text in (
                ("name", "Name"), ("relationship", "Relationship"), ("licence_number", "Driver's licence number"),
                ("insurance_company", "Insurance company"), ("policy_number", "Policy number"), ("expiry_date", "Expiry date"),
            )])
    story.append(paragraph("Vehicle use and household remarks", heading))
    rows([
        ("Spouse does not have a licence", choices(remarks.get("spouse_unlicensed"))),
        ("Reason", remarks.get("spouse_unlicensed_reason")),
        ("Commercial use / ridesharing", choices(remarks.get("commercial_ridesharing"))),
        ("Commercial use details", remarks.get("commercial_ridesharing_details")),
    ])
    story.append(paragraph(_NO_COMMERCIAL_USE))
    for index, vehicle in enumerate(data["contract"]["vehicles"]):
        record = vehicle.get("application_remarks") or {}
        percentage = record.get("business_percentage")
        story.append(paragraph(f"Vehicle {index + 1} - {vehicle.get('year_make_model') or ''}", heading))
        rows([
            ("VIN", vehicle.get("vin")),
            ("Pleasure use (no commute)", choices(record.get("pleasure_use"))),
            ("Pleasure-use reason", record.get("pleasure_reason")),
            ("Business use", choices(record.get("business_use"))),
            ("Business use percentage", f"{str(percentage).removesuffix('.0')}%" if percentage is not None else None),
            ("Type of business use", record.get("business_use_type")),
        ])
    signatures()
    story.append(paragraph("Coverage explanations", heading))
    for _key, text, explanation in COVERAGE_EXPLANATIONS:
        story.append(paragraph(text, heading))
        story.append(paragraph(explanation))
    story.append(paragraph("Per-vehicle coverage discussion", heading))
    story.append(paragraph("These recorded answers do not change purchased coverage or determine insurer eligibility. Unanswered items remain unselected."))
    for index, vehicle in enumerate(data["contract"]["vehicles"]):
        story.append(paragraph(f"Vehicle {index + 1} - {vehicle.get('year_make_model') or ''}", heading))
        answers = (vehicle.get("application_remarks") or {}).get("coverage_discussions") or {}
        rows([
            (text, choices(answers.get(key), (("accepted", "Accepted"), *_DECISIONS[1:]) if key == "telematics" else _DECISIONS))
            for key, text, _explanation in COVERAGE_EXPLANATIONS
        ])
    signatures()

    def footer(canvas, document):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#475569"))
        canvas.drawString(42, 26, "Auto Application Remarks")
        canvas.drawRightString(570, 26, f"Page {document.page}")
        canvas.restoreState()

    document = SimpleDocTemplate(output, pagesize=(612, 792), rightMargin=42, leftMargin=42,
                                 topMargin=36, bottomMargin=44, title="Auto Application Remarks")
    document.build(story, onFirstPage=footer, onLaterPages=footer)
    output.seek(0)
    return output


def print_auto_remarks(quote, *, revision=None, saved_quote=False, version=None):
    if saved_quote:
        # Keep the checked quote version and its correction/change source consistent.
        quote = models.PolicyRewriteQuote.query.filter_by(
            id=quote.id, client_customer_code=quote.client_customer_code,
        ).populate_existing().with_for_update(read=True).one_or_none()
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
