from pathlib import Path
import shutil
from types import SimpleNamespace

import pytest

from app.services.policy.rewrite_home import quote_preview


def test_homeowner_sample_extracts_risk_carrier_premium_and_coverages():
    path = Path(__file__).resolve().parent / "fixtures" / "testhomequote.pdf"
    if not path.exists():
        pytest.skip("Optional user-provided Home PDF is not distributed with the tests.")

    preview = quote_preview.parse_home_quote_preview(str(path))

    assert preview["schema_version"] == 1
    assert preview["policy_type"] == "homeowner"
    assert preview["term"] == {"effective_date": "2026-10-24", "expiry_date": None}
    assert preview["carrier"] == "Aviva"
    assert preview["premium"] == {"annual": 955, "tax": 76.4, "total": 1031.4}
    assert preview["property"]["year_built"] == 1946
    assert preview["property"]["risk_province"] == "ON"
    assert preview["property"]["num_stories"] == 1
    assert preview["property"]["num_full_baths"] == 1
    assert preview["property"]["num_half_baths"] == 1
    assert preview["property"]["occupancy_type"] == "owner_occupied"
    assert preview["property"]["structure_type"] == "Detached"
    assert preview["property"]["dwelling_occupied_since"] == "2024-08-08"
    assert preview["property"]["mortgage_count"] == 0
    assert preview["property"]["family_count"] == 1
    assert preview["property"]["number_of_units"] == 1
    assert preview["property"]["in_law_suite"] is False
    assert preview["property"]["basement_present"] is False
    assert preview["property"]["garage_type"] == "Built-in"
    assert preview["property"]["garage_spaces"] == 1
    assert preview["property"]["basement_area_sqft"] == 700
    assert preview["property"]["finished_basement_percent"] == 90
    assert preview["property"]["metres_to_hydrant"] == 150
    assert preview["property"]["kilometres_to_firehall"] == 5
    assert preview["property"]["construction_type"] == "Frame (Wood)"
    assert preview["property"]["roof_type"] == "Asphalt Shingles"
    assert preview["property"]["roof_year"] == 2024
    assert preview["property"]["square_footage"] == 1109
    assert preview["property"]["num_stories"] == 1
    assert preview["property"]["garage_type"] == "Built-in"
    assert preview["property"]["garage_spaces"] == 1
    assert preview["property"]["dwelling_limit"] == 477750
    assert preview["property"]["contents_limit"] == 382200
    assert preview["property"]["liability_limit"] == 1000000
    assert preview["property"]["base_deductible"] == 1000
    assert any(row["code"] == "service_line" and row["limit_amount"] == 25000 for row in preview["coverages"])
    assert any("No term length was assumed" in warning for warning in preview["warnings"])
    assert all("text" not in page and "words" not in page for page in preview["metadata"]["pages"])


def test_home_deductible_and_contents_aliases_are_extracted_without_duplicate_rows():
    page = quote_preview.PageContent(
        number=1,
        text=(
            "$400,000 $20,000 $100,000 $1,000\n"
            "Outbuildings Contents Deductible Liability\n"
            "Water Damage Deductible $2,500"
        ),
        words=[],
        method="text",
    )

    facts = quote_preview._base_coverage_facts([page])

    assert facts["base_deductible"] == 1000
    assert facts["water_damage_deductible"] == 2500
    assert quote_preview._coverage_code("All Risk Contents") == "contents"


def test_image_only_page_uses_ocr_and_reports_its_method(monkeypatch):
    class Page:
        def extract_text(self, **_):
            return ""

        def to_image(self, **_):
            return SimpleNamespace(original="raster")

    class PDF:
        pages = [Page()]

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    monkeypatch.setattr(quote_preview.pdfplumber, "open", lambda _: PDF())
    monkeypatch.setattr(quote_preview, "_ocr_page", lambda _page, number: quote_preview.PageContent(
        number=number, text="Primary Dwelling - Condo", words=[], method="ocr", ocr_confidence=92,
    ))

    pages = quote_preview._read_pages("image-only.pdf")
    preview = quote_preview.build_home_quote_preview(pages)

    assert pages[0].method == "ocr"
    assert preview["policy_type"] == "condo"
    assert any("OCR was used on page(s) 1" in warning for warning in preview["warnings"])


@pytest.mark.parametrize(
    ("filename", "policy_type", "premium"),
    [
        ("testcondoquote.pdf", "condo", 254),
        ("testtenantquote.pdf", "tenant", 504),
    ],
)
def test_scanned_home_samples_use_ocr_when_tesseract_is_available(filename, policy_type, premium):
    if not shutil.which("tesseract"):
        pytest.skip("Tesseract is not installed in this test environment.")
    path = Path(__file__).resolve().parent / "fixtures" / filename
    if not path.exists():
        pytest.skip("Optional user-provided scanned PDF is not distributed with the tests.")

    preview = quote_preview.parse_home_quote_preview(str(path))

    assert preview["policy_type"] == policy_type
    assert preview["premium"]["annual"] == premium
    assert any(page["method"] == "ocr" for page in preview["metadata"]["pages"])
    assert any("OCR was used" in warning for warning in preview["warnings"])
    coverage = {row["code"]: row for row in preview["coverages"]}
    if policy_type == "condo":
        assert preview["property"]["liability_limit"] == 1_000_000
        assert coverage["loss_assessment"]["limit_amount"] == 75_000
        assert coverage["improvements"]["limit_amount"] == 60_000
    else:
        assert preview["property"]["contents_limit"] == 50_000
        assert preview["property"]["liability_limit"] == 1_000_000
        assert "dwelling" not in coverage


def test_text_layer_page_skips_ocr(monkeypatch):
    class Page:
        def extract_text(self, **_):
            return "Primary Dwelling - Tenant"

        def extract_words(self, **_):
            return [{"text": "Tenant", "x0": 0, "x1": 1, "top": 0, "bottom": 1}]

    class PDF:
        pages = [Page()]

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    monkeypatch.setattr(quote_preview.pdfplumber, "open", lambda _: PDF())
    monkeypatch.setattr(quote_preview, "_ocr_page", lambda *_: pytest.fail("OCR should not run for text PDFs"))

    pages = quote_preview._read_pages("text-layer.pdf")

    assert pages[0].method == "text"
    assert "Tenant" in pages[0].text


def test_malformed_pdf_has_a_readable_error(tmp_path):
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"not a PDF")

    with pytest.raises(ValueError, match="Could not open this PDF"):
        quote_preview.parse_home_quote_preview(str(path))