from flask import Blueprint, request, jsonify, make_response, g, current_app
from datetime import date
from decimal import Decimal
from models import TaxBracket, db

bp = Blueprint("tax", __name__, url_prefix="/api/tax")


# 2025 and 2026 CRA Tax Brackets (Federal + Provincial)
# Source: CRA Notice of Assessment / Revenue Canada indexed amounts
TAX_BRACKET_DATA = {
    2025: {
        "FEDERAL": [
            {"min": 0, "max": 55867, "rate": 0.15, "bpa": 15705},
            {"min": 55867, "max": 111733, "rate": 0.205, "bpa": 15705},
            {"min": 111733, "max": 173205, "rate": 0.26, "bpa": 15705},
            {"min": 173205, "max": 246752, "rate": 0.29, "bpa": 15705},
            {"min": 246752, "max": None, "rate": 0.33, "bpa": 15705},
        ],
        "ON": [
            {"min": 0, "max": 51446, "rate": 0.0505, "bpa": 11865},
            {"min": 51446, "max": 102894, "rate": 0.0915, "bpa": 11865},
            {"min": 102894, "max": 150000, "rate": 0.1116, "bpa": 11865},
            {"min": 150000, "max": 220000, "rate": 0.1216, "bpa": 11865},
            {"min": 220000, "max": None, "rate": 0.1316, "bpa": 11865},
        ],
        "BC": [
            {"min": 0, "max": 45654, "rate": 0.0506, "bpa": 12265},
            {"min": 45654, "max": 91310, "rate": 0.0770, "bpa": 12265},
            {"min": 91310, "max": 105716, "rate": 0.1050, "bpa": 12265},
            {"min": 105716, "max": 181232, "rate": 0.1229, "bpa": 12265},
            {"min": 181232, "max": 252752, "rate": 0.1453, "bpa": 12265},
            {"min": 252752, "max": None, "rate": 0.1653, "bpa": 12265},
        ],
        "AB": [
            {"min": 0, "max": 148269, "rate": 0.10, "bpa": 21885},
            {"min": 148269, "max": 177922, "rate": 0.12, "bpa": 21885},
            {"min": 177922, "max": 237230, "rate": 0.13, "bpa": 21885},
            {"min": 237230, "max": 355845, "rate": 0.14, "bpa": 21885},
            {"min": 355845, "max": None, "rate": 0.15, "bpa": 21885},
        ],
        "QC": [
            {"min": 0, "max": 49275, "rate": 0.15, "bpa": 15705},
            {"min": 49275, "max": 98540, "rate": 0.20, "bpa": 15705},
            {"min": 98540, "max": 119910, "rate": 0.2575, "bpa": 15705},
            {"min": 119910, "max": 179751, "rate": 0.2575, "bpa": 15705},
            {"min": 179751, "max": None, "rate": 0.2975, "bpa": 15705},
        ],
    },
    2026: {
        "FEDERAL": [
            {"min": 0, "max": 57019, "rate": 0.15, "bpa": 16094},
            {"min": 57019, "max": 114038, "rate": 0.205, "bpa": 16094},
            {"min": 114038, "max": 177158, "rate": 0.26, "bpa": 16094},
            {"min": 177158, "max": 252621, "rate": 0.29, "bpa": 16094},
            {"min": 252621, "max": None, "rate": 0.33, "bpa": 16094},
        ],
        "ON": [
            {"min": 0, "max": 52653, "rate": 0.0505, "bpa": 12159},
            {"min": 52653, "max": 105306, "rate": 0.0915, "bpa": 12159},
            {"min": 105306, "max": 153600, "rate": 0.1116, "bpa": 12159},
            {"min": 153600, "max": 225400, "rate": 0.1216, "bpa": 12159},
            {"min": 225400, "max": None, "rate": 0.1316, "bpa": 12159},
        ],
        "BC": [
            {"min": 0, "max": 46919, "rate": 0.0506, "bpa": 12583},
            {"min": 46919, "max": 93838, "rate": 0.0770, "bpa": 12583},
            {"min": 93838, "max": 108408, "rate": 0.1050, "bpa": 12583},
            {"min": 108408, "max": 185716, "rate": 0.1229, "bpa": 12583},
            {"min": 185716, "max": 258886, "rate": 0.1453, "bpa": 12583},
            {"min": 258886, "max": None, "rate": 0.1653, "bpa": 12583},
        ],
        "AB": [
            {"min": 0, "max": 151896, "rate": 0.10, "bpa": 22414},
            {"min": 151896, "max": 182090, "rate": 0.12, "bpa": 22414},
            {"min": 182090, "max": 242809, "rate": 0.13, "bpa": 22414},
            {"min": 242809, "max": 364318, "rate": 0.14, "bpa": 22414},
            {"min": 364318, "max": None, "rate": 0.15, "bpa": 22414},
        ],
        "QC": [
            {"min": 0, "max": 50438, "rate": 0.15, "bpa": 16094},
            {"min": 50438, "max": 100876, "rate": 0.20, "bpa": 16094},
            {"min": 100876, "max": 122704, "rate": 0.2575, "bpa": 16094},
            {"min": 122704, "max": 184101, "rate": 0.2575, "bpa": 16094},
            {"min": 184101, "max": None, "rate": 0.2975, "bpa": 16094},
        ],
    }
}


def seed_tax_brackets():
    """Seed default tax brackets for 2025 and 2026 if not already present"""
    for year, jurisdictions in TAX_BRACKET_DATA.items():
        for jurisdiction, brackets in jurisdictions.items():
            for bracket in brackets:
                # Check if this bracket already exists
                existing = TaxBracket.query.filter_by(
                    year=year,
                    jurisdiction=jurisdiction,
                    bracket_min=bracket["min"],
                ).first()
                if not existing:
                    tax_bracket = TaxBracket(
                        year=year,
                        jurisdiction=jurisdiction,
                        bracket_min=Decimal(str(bracket["min"])),
                        bracket_max=Decimal(str(bracket["max"])) if bracket["max"] else None,
                        rate=Decimal(str(bracket["rate"])),
                        basic_personal_amount=Decimal(str(bracket["bpa"])),
                        lowest_rate=Decimal(str(bracket["rate"])),  # For credits
                    )
                    db.session.add(tax_bracket)
            db.session.commit()


@bp.route("/brackets", methods=["GET"])
def get_tax_brackets():
    """Get tax brackets for a given year and province"""
    year = request.args.get("year", type=int, default=date.today().year)
    province = request.args.get("province", "ON")  # Default to Ontario
    
    if year not in [2025, 2026]:
        return make_response(
            jsonify({"error": "unsupported_year", "detail": f"Only 2025 and 2026 are supported"}),
            400
        )
    
    # Fetch federal brackets
    federal_brackets = TaxBracket.query.filter_by(
        year=year,
        jurisdiction="FEDERAL"
    ).order_by(TaxBracket.bracket_min).all()
    
    # Fetch provincial brackets
    provincial_brackets = TaxBracket.query.filter_by(
        year=year,
        jurisdiction=province.upper()
    ).order_by(TaxBracket.bracket_min).all()
    
    def bracket_to_dict(b):
        return {
            "bracket_min": float(b.bracket_min),
            "bracket_max": float(b.bracket_max) if b.bracket_max else None,
            "rate": float(b.rate),
            "bpa": float(b.basic_personal_amount) if b.basic_personal_amount else None,
            "lowest_rate": float(b.lowest_rate) if b.lowest_rate else None,
        }
    
    return jsonify({
        "year": year,
        "province": province.upper(),
        "federal": [bracket_to_dict(b) for b in federal_brackets],
        "provincial": [bracket_to_dict(b) for b in provincial_brackets],
    })


@bp.before_app_request
def init_tax_brackets():
    """Initialize tax brackets on first request if not present"""
    if TaxBracket.query.count() == 0:
        seed_tax_brackets()
