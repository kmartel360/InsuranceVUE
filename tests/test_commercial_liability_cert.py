"""Unit tests for built-in Commercial Certificate of Liability Insurance PDF generator."""

from __future__ import annotations

import pytest
from pydantic import ValidationError
from pypdf import PdfReader

from app.schemas.policy_rewrite_documents import RewriteCommercialLiabilityCertGenerateRequest
from app.services.policy.rewrite_documents.commercial_liability_cert import (
    build_commercial_liability_cert_payload,
    render_commercial_liability_cert,
)


def _sample_context(*, broker_name: str = "Kevin Martel") -> dict:
    return {
        "contract_type": "commercial",
        "data": {
            "policy": {
                "policy_number": "COMM-998120",
                "named_insureds_display": "Maple Leaf Mechanical & Contracting Inc.",
                "effective_date": "2026-11-15",
                "expiry_date": "2027-11-15",
                "account_customer_code": "436718",
                "brokerage_name": "All-Risks Insurance Brokers Limited",
                "broker_branch_name": "All-Risks Insurance Brokers - Milton",
                "broker_name": broker_name,
                "broker_phone": "905-699-1318",
                "broker_email": "kmartel@all-risks.com",
                "generation_date": "2026-11-14",
            },
            "company": {"name": "Aviva Insurance Company of Canada"},
            "addresses": {
                "mailing": {
                    "address1": "840 Industrial Parkway South",
                    "address2": "Unit 12",
                    "city": "Milton",
                    "province": "ON",
                    "postal_code": "L9T 2X5",
                },
                "branch": {
                    "address1": "420 Bronte St South",
                    "address2": "Suite 212",
                    "street_display": "420 Bronte St South, Suite 212",
                    "city": "Milton",
                    "province": "ON",
                    "city_province": "Milton, ON",
                    "postal_code": "L9T 0H9",
                },
            },
            "contract": {
                "operations": {
                    "description": "Commercial HVAC installation, servicing, and mechanical contracting",
                },
                "liability": {
                    "description_of_operations": "Commercial HVAC & Mechanical Contracting",
                    "commercial_liability_type": ["occurrence"],
                    "options": {
                        "products_completed_operations": True,
                        "employers_liability": True,
                        "cross_liability": True,
                        "waiver_of_subrogation": True,
                        "tenants_legal_liability": True,
                        "non_owned_automobiles": True,
                        "notice_30_days": True,
                    },
                    "coverages": {
                        "general_aggregate": {"included": True, "deductible": 1000, "limit": 5000000},
                        "each_occurrence": {"included": True, "deductible": 1000, "limit": 2000000},
                        "products_completed_operations": {"included": True, "deductible": 1000, "limit": 2000000},
                        "personal_advertising_injury": {"included": True, "deductible": 1000, "limit": 2000000},
                        "medical_payments": {"included": True, "deductible": None, "limit": 25000},
                        "tenants_legal_liability": {"included": True, "deductible": 1000, "limit": 500000},
                        "non_owned_automobiles": {"included": True, "deductible": 1000, "limit": 2000000},
                    },
                    "auto_insurance": {
                        "included": True,
                        "insurer": "Intact Insurance Company",
                        "policy_number": "AUTO-774411",
                        "effective_date": "2026-11-15",
                        "expiry_date": "2027-11-15",
                        "options": {
                            "described_automobiles": True,
                            "leased_automobiles": True,
                        },
                        "coverages": {
                            "combined_liability": {"included": True, "deductible": 1000, "limit": 2000000},
                        },
                    },
                    "excess_insurance": {
                        "included": True,
                        "insurer": "Chubb Insurance",
                        "policy_number": "UMB-551100",
                        "effective_date": "2026-11-15",
                        "expiry_date": "2027-11-15",
                        "coverages": {
                            "each_occurrence": {"included": True, "limit": 3000000},
                            "aggregate": {"included": True, "limit": 3000000},
                        },
                    },
                },
            },
        },
    }


def _holder() -> dict:
    return {
        "name": "Town of Milton",
        "address1": "150 Mary Street",
        "address2": None,
        "city": "Milton",
        "province": "ON",
        "postal_code": "L9T 6Z5",
    }


def test_commercial_liability_cert_maps_and_flattens_pdf():
    fields = build_commercial_liability_cert_payload(
        _sample_context(),
        certificate_holder=_holder(),
        additional_insured=_holder(),
        description_line1="Re: Municipal Arena HVAC Retrofit — Contract #2026-441",
        description_line2="Town of Milton is added as Additional Insured with respect to Named Insured operations.",
        custom_coverages=[
            {"description": "Broad Form Completed Ops", "deductible": 1000, "limit": 2000000}
        ],
    )
    assert fields["certificate_holder_name"] == "Town of Milton"
    assert fields["additional_insured_name"] == "Town of Milton"
    assert fields["effective_date"] == "2026/11/15"
    assert fields["expiry_date"] == "2027/11/15"
    assert fields["cancellation_notice_days"] == "30"
    assert fields["liability_commercial_liability_type_occurrence"] is True
    assert fields["liability_commercial_liability_type_claims_made"] is False
    assert fields["liability_coverages_each_occurrence_limit"] == "$2,000,000"
    assert fields["liability_auto_insurance_policy_number"] == "AUTO-774411"
    assert fields["liability_excess_insurance_included"] is True
    assert fields["custom_coverage_1_included"] is True
    assert fields["custom_coverage_1_limit"] == "$2,000,000"

    stream = render_commercial_liability_cert(fields)
    reader = PdfReader(stream)
    assert len(reader.pages) == 1
    assert not reader.get_fields()
    assert reader.pages[0].get("/Annots") is None

    text = " ".join((reader.pages[0].extract_text() or "").split())
    assert "Town of Milton" in text
    assert "Maple Leaf Mechanical & Contracting Inc." in text
    assert "COMM-998120" in text
    assert "2026/11/15" in text
    assert "2027/11/15" in text
    assert "$5,000,000" in text
    assert "$2,000,000" in text
    assert "AUTO-774411" in text
    assert "UMB-551100" in text
    assert "Broad Form Completed Ops" in text
    assert "436718" in text
    assert "905-699-1318" in text


def test_commercial_liability_cert_draws_other_broker_signature():
    ctx = _sample_context(broker_name="Alex Rivera")
    ctx["data"]["policy"]["broker_branch_name"] = "Milton"
    ctx["data"]["policy"]["broker_phone"] = "2267892518"
    fields = build_commercial_liability_cert_payload(
        ctx,
        certificate_holder=_holder(),
    )
    assert fields["authorization_issuer"] == "All-Risks Insurance Brokers Limited - Milton"
    assert fields["broker_phone"] == "226-789-2518"
    stream = render_commercial_liability_cert(fields)
    pdf_bytes = stream.getvalue()
    assert b"/Times-BoldItalic" in pdf_bytes
    text = " ".join((PdfReader(stream).pages[0].extract_text() or "").split())
    assert "Alex Rivera" in text
    assert "226-789-2518" in text


def test_commercial_liability_cert_schema_validation():
    # General proof of insurance with no certificate holder or additional insured
    req_blank = RewriteCommercialLiabilityCertGenerateRequest(saved_quote=True, version=3)
    assert req_blank.certificate_holder_id is None
    assert req_blank.additional_insured_id is None

    req = RewriteCommercialLiabilityCertGenerateRequest(
        certificate_holder_id=42,
        additional_insured_same_as_holder=True,
        saved_quote=True,
        version=3,
    )
    assert req.certificate_holder_id == 42
    assert req.additional_insured_same_as_holder is True

    req_rev = RewriteCommercialLiabilityCertGenerateRequest(
        certificate_holder_id=42,
        revision_id=19,
        cancellation_notice_days=30,
    )
    assert req_rev.revision_id == 19

    # Missing version when saved_quote=True
    with pytest.raises(ValidationError):
        RewriteCommercialLiabilityCertGenerateRequest(
            certificate_holder_id=42, saved_quote=True
        )

    # Both saved_quote and revision_id
    with pytest.raises(ValidationError):
        RewriteCommercialLiabilityCertGenerateRequest(
            certificate_holder_id=42, saved_quote=True, version=1, revision_id=19
        )

    # More than 2 custom coverages
    with pytest.raises(ValidationError):
        RewriteCommercialLiabilityCertGenerateRequest(
            certificate_holder_id=42,
            revision_id=19,
            custom_coverages=[
                {"description": "A"},
                {"description": "B"},
                {"description": "C"},
            ],
        )

    # Policy Description of Operations cannot be overridden
    with pytest.raises(ValidationError):
        RewriteCommercialLiabilityCertGenerateRequest(
            certificate_holder_id=42,
            revision_id=19,
            description_of_operations="Attempted override",
        )


def test_blank_policy_description_of_operations_stays_blank():
    ctx = _sample_context()
    ctx["data"]["contract"]["liability"]["description_of_operations"] = None
    fields = build_commercial_liability_cert_payload(
        ctx,
        certificate_holder=_holder(),
        description_line1="Line 2 note",
        description_line2="Line 3 note",
    )
    assert fields["liability_description_of_operations"] == ""
    assert fields["certificate_description_line1"] == "Line 2 note"
    assert fields["certificate_description_line2"] == "Line 3 note"
