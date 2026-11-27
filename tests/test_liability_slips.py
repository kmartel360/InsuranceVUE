"""Unit tests for pure-PDF Liability Slips (Pink Cards) generation."""

from __future__ import annotations

import pytest
from pypdf import PdfReader

from app.services.policy.rewrite_documents import liability_slips


def _sample_record(index: int, *, agent_name: str | None = None) -> dict[str, str]:
    rec = {
        "insurance_company": "Aviva Insurance Company of Canada",
        "named_insured": "Sarah Michelle Thompson & David Thompson",
        "insured_address": "418 Maplewood Crescent",
        "insured_city_province_postal": "Milton, ON L9T 4P2",
        "policy_number": "ARIB014247PA",
        "effective_date": "2026-11-15",
        "expiry_date": "2027-11-15",
        "vehicle_insured": f"202{index % 6} Toyota RAV4 Hybrid XLE",
        "vin": f"2T3RWRFV5SW1849{index:02d}",
    }
    if agent_name is not None:
        rec["agent_name"] = agent_name
    return rec


@pytest.mark.parametrize("count", [1, 2, 3, 4, 5, 12, 25])
def test_render_slips_paginates_four_per_letter_page_without_pdftk(tmp_path, count):
    values = [_sample_record(idx) for idx in range(count)]
    output = tmp_path / f"slips_{count}.pdf"
    liability_slips._render_slips(values, output)

    reader = PdfReader(output)
    expected_pages = (count + 3) // 4
    assert len(reader.pages) == expected_pages
    assert not reader.get_fields()

    for page_idx, page in enumerate(reader.pages):
        assert tuple(page.mediabox) == (0, 0, 612, 792)
        text = " ".join((page.extract_text() or "").split())
        expected = values[page_idx * 4:(page_idx + 1) * 4]
        assert text.count("ARIB014247PA") == len(expected)
        assert "All-Risks Insurance Brokers Limited" in text
        for rec in expected:
            assert rec["vehicle_insured"] in text
            assert rec["vin"] in text
            assert rec["effective_date"] in text
            assert rec["expiry_date"] in text


def test_slip_values_extracts_brokerage_name_and_keeps_iso_dates():
    context = {
        "data": {
            "policy": {
                "policy_number": "POL-999",
                "named_insureds_display": "Jane Doe & John Doe",
                "effective_date": "2026-05-01",
                "expiry_date": "2027-05-01",
                "brokerage_name": "All-Risks Insurance Brokers Limited",
            },
            "company": {"name": "Intact Insurance"},
            "addresses": {
                "mailing": {
                    "address1": "100 Main St",
                    "address2": "Unit 2",
                    "city": "Milton",
                    "province": "ON",
                    "postal_code": "L9T 1A1",
                }
            },
        }
    }
    vehicle = {
        "year_make_model": "2025 Honda Civic Touring",
        "vin": "2HGFE2F59SH123456",
    }
    vals = liability_slips._slip_values(context, vehicle)
    assert vals == {
        "insurance_company": "Intact Insurance",
        "named_insured": "Jane Doe & John Doe",
        "insured_address": "100 Main St, Unit 2",
        "insured_city_province_postal": "Milton, ON L9T 1A1",
        "policy_number": "POL-999",
        "agent_name": "All-Risks Insurance Brokers Limited",
        "effective_date": "2026-05-01",
        "expiry_date": "2027-05-01",
        "vehicle_insured": "2025 Honda Civic Touring",
        "vin": "2HGFE2F59SH123456",
    }


def test_render_slips_handles_long_values_and_bold_font(tmp_path):
    values = [
        {
            "insurance_company": "EXAMPLE NORTHERN GENERAL INSURANCE COMPANY OF CANADA",
            "named_insured": "EXAMPLE AUTOMOTIVE SERVICES AND COMMERCIAL OPERATIONS INC. & Alexandra Example & Morgan Example",
            "insured_address": "1234 Example Boulevard West, Suite 567",
            "insured_city_province_postal": "Mississauga, ON A1A 1A1",
            "policy_number": "AUTO-SAMPLE-1234567",
            "agent_name": "All-Risks Insurance Brokers Limited",
            "effective_date": "2026-11-15",
            "expiry_date": "2027-11-15",
            "vehicle_insured": "2026 Toyota Grand Highlander Hybrid Limited AWD",
            "vin": f"1HGCM82633A{123450 + idx:06d}",
        }
        for idx in range(5)
    ]
    output = tmp_path / "slips_long.pdf"
    liability_slips._render_slips(values, output)

    pdf_bytes = output.read_bytes()
    assert b"/Helvetica-Bold" in pdf_bytes

    reader = PdfReader(output)
    assert len(reader.pages) == 2
    p1 = " ".join((reader.pages[0].extract_text() or "").split())
    p2 = " ".join((reader.pages[1].extract_text() or "").split())
    assert p1.count("AUTO-SAMPLE-1234567") == 4
    assert p2.count("AUTO-SAMPLE-1234567") == 1
    for rec in values[:4]:
        assert rec["vin"] in p1
    assert values[4]["vin"] in p2


def test_render_slips_rejects_empty_vehicle_list(tmp_path):
    with pytest.raises(ValueError, match="At least one vehicle"):
        liability_slips._render_slips([], tmp_path / "empty.pdf")
