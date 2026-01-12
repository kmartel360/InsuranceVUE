from flask import Blueprint, request, jsonify, make_response, g
from decimal import Decimal
from models import db, TaxBracket, User
from sqlalchemy import text
from datetime import date

bp = Blueprint("taxes", __name__, url_prefix="/api")


def _get_current_user_id():
    """Get the current user's ID from JWT token (stored in g.current_user by auth middleware).
    Returns user ID or None if not authenticated.
    """
    try:
        user_identifier = getattr(g, "current_user", None)
        if not user_identifier:
            return None
        
        # user_identifier could be email or username
        user = User.query.filter_by(email=user_identifier).first()
        if not user:
            user = User.query.filter_by(username=user_identifier).first()
        
        return user.id if user else None
    except Exception:
        return None


@bp.route("/tax/expenses", methods=["POST"])
def api_tax_expenses():
    current_user_id = _get_current_user_id()
    if not current_user_id:
        return make_response(jsonify({"error": "authentication_required"}), 401)
    
    payload = request.get_json() or {}
    expenses = payload.get("expenses") or []
    saved = []
    try:
        for e in expenses:
            b = None
            try:
                from models import Budget

                b = Budget(
                    category=e.get("category") or e.get("name") or "tax_expense",
                    description=e.get("description") or e.get("notes"),
                    amount=e.get("amount") or 0,
                    frequency=e.get("frequency") or "one-time",
                    is_deductible=bool(e.get("is_deductible", True)),
                    tax_category=e.get("tax_category"),
                    year=e.get("year") or date.today().year,
                    user_id=current_user_id,
                )
                db.session.add(b)
                saved.append(b)
            except Exception:
                continue
        db.session.commit()
        return jsonify([s.to_dict() for s in saved])
    except Exception as e:
        try:
            db.session.rollback()
        except Exception:
            pass
        return make_response(jsonify({"error": "could_not_save_expenses", "detail": str(e)}), 500)


@bp.route("/settings/tax-installments", methods=["GET", "POST"])
def api_tax_installments():
    # Get current user from JWT token
    current_user_id = _get_current_user_id()
    if not current_user_id:
        return jsonify({"error": "authentication_required"}), 401
    
    # Support scoping installments by year via query param ?year=YYYY or JSON { year: YYYY }
    from models import PersonalInfo
    
    year_q = request.args.get("year")
    data = request.get_json(silent=True) or {}
    year = year_q or data.get("year", "2025")
    
    # Get or create PersonalInfo record for current user
    personal_info = PersonalInfo.query.filter_by(user_id=current_user_id).first()
    if not personal_info:
        personal_info = PersonalInfo(user_id=current_user_id)
        db.session.add(personal_info)
        db.session.commit()
    
    # Map year to field name
    field_name = f"tax_installments_{year}"
    if not hasattr(personal_info, field_name):
        return jsonify({"error": f"unsupported_year"}), 400
    
    if request.method == "GET":
        val = getattr(personal_info, field_name, 0)
        return jsonify({"installments": float(val or 0), "year": year})

    # POST: Save installments
    installments = data.get("installments", 0)
    try:
        installments_val = Decimal(str(installments))
        if installments_val < 0:
            return jsonify({"error": "invalid_installments"}), 400
    except Exception:
        return jsonify({"error": "invalid_installments"}), 400

    setattr(personal_info, field_name, installments_val)
    db.session.commit()

    return jsonify({"status": "saved", "installments": float(installments_val), "year": year})


def register(app):
    app.register_blueprint(bp)


@bp.route("/home_office_settings", methods=["GET", "PUT"])
def api_home_office_settings():
    if not getattr(g, "current_user", None):
        return make_response(jsonify({"error": "authentication_required"}), 401)
    
    user_id = g.current_user  # This is the user identifier string
    try:
        from models import HomeOfficeSettings

        hs = HomeOfficeSettings.query.filter_by(user_id=user_id).first()
    except Exception:
        hs = None

    if request.method == "GET":
        return jsonify(hs.to_dict() if hs else None)

    payload = request.get_json() or {}
    try:
        if not hs:
            hs = HomeOfficeSettings(user_id=user_id)
        if "total_rooms" in payload:
            hs.total_rooms = payload.get("total_rooms")
        if "office_rooms" in payload:
            hs.office_rooms = payload.get("office_rooms")
        db.session.add(hs)
        db.session.commit()
        return jsonify(hs.to_dict())
    except Exception as e:
        try:
            db.session.rollback()
        except Exception:
            pass
        return make_response(jsonify({"error": "could_not_save_home_office", "detail": str(e)}), 500)


# 2025 and 2026 CRA Tax Brackets (Federal + Ontario Only)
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


@bp.route("/tax/brackets", methods=["GET"])
def get_tax_brackets():
    """Get tax brackets for a given year and province"""
    year = request.args.get("year", type=int, default=2025)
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


def register(app):
    """Register the taxes blueprint on the app and initialize tax brackets"""
    app.register_blueprint(bp)
    
    # Initialize tax brackets on app startup
    with app.app_context():
        if TaxBracket.query.count() == 0:
            seed_tax_brackets()
