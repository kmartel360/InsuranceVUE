from flask import Blueprint, request, jsonify, make_response, g
from datetime import date
from decimal import Decimal
from models import Budget, User, db

bp = Blueprint("budget", __name__, url_prefix="/api")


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


@bp.route("/budget", methods=["GET", "POST"])
def api_budget():
    if request.method == "GET":
        # Get current user from JWT token (set by auth middleware)
        current_user_id = _get_current_user_id()
        if not current_user_id:
            return jsonify({"error": "authentication_required"}), 401
        
        # Filter budget items by user_id
        items = Budget.query.filter_by(user_id=current_user_id).order_by(Budget.category).all()
        return jsonify(
            [
                {
                    "id": b.id,
                    "category": b.category,
                    "description": b.description,
                    "amount": float(b.amount),
                    "frequency": b.frequency,
                    "is_deductible": (b.is_deductible if hasattr(b, "is_deductible") else False),
                    "tax_category": (b.tax_category if hasattr(b, "tax_category") else None),
                    "year": (
                        int(b.year) if hasattr(b, "year") and b.year is not None else date.today().year
                    ),
                    "created_at": (b.created_at.isoformat() if b.created_at else None),
                }
                for b in items
            ]
        )

    # Get current user from JWT token
    current_user_id = _get_current_user_id()
    if not current_user_id:
        return jsonify({"error": "authentication_required"}), 401
    
    data = request.get_json() or {}
    category = data.get("category")
    description = data.get("description", "")
    amount = data.get("amount")
    frequency = data.get("frequency", "monthly")
    is_deductible = data.get("is_deductible", False)
    tax_category = data.get("tax_category")
    year = data.get("year")

    if not category or amount is None:
        return jsonify({"error": "category and amount required"}), 400

    try:
        amount_val = Decimal(str(amount))
    except Exception:
        return jsonify({"error": "invalid amount"}), 400

    try:
        year_val = int(year) if year is not None and year != "" else date.today().year
    except Exception:
        year_val = date.today().year

    budget = Budget(
        user_id=current_user_id,  # Associate with current user
        category=category,
        description=description,
        amount=amount_val,
        frequency=frequency,
        is_deductible=is_deductible,
        tax_category=tax_category,
        year=year_val,
    )
    db.session.add(budget)
    db.session.commit()

    return (
        jsonify(
            {
                "id": budget.id,
                "category": budget.category,
                "description": budget.description,
                "amount": float(budget.amount),
                "frequency": budget.frequency,
                "is_deductible": budget.is_deductible,
                "tax_category": budget.tax_category,
                "year": (
                    int(budget.year) if getattr(budget, "year", None) is not None else date.today().year
                ),
                "created_at": (budget.created_at.isoformat() if budget.created_at else None),
            }
        ),
        201,
    )


@bp.route("/budget/<int:budget_id>", methods=["PUT", "DELETE"])
def api_budget_detail(budget_id):
    # Get current user from JWT token
    current_user_id = _get_current_user_id()
    if not current_user_id:
        return jsonify({"error": "authentication_required"}), 401
    
    budget = Budget.query.get_or_404(budget_id)
    
    # Verify that the budget item belongs to the current user
    if budget.user_id != current_user_id:
        return jsonify({"error": "forbidden"}), 403

    if request.method == "DELETE":
        db.session.delete(budget)
        db.session.commit()
        return jsonify({"status": "deleted"})

    data = request.get_json() or {}
    if "category" in data:
        budget.category = data["category"]
    if "description" in data:
        budget.description = data["description"]
    if "amount" in data:
        try:
            budget.amount = Decimal(str(data["amount"]))
        except Exception:
            return jsonify({"error": "invalid amount"}), 400
    if "frequency" in data:
        budget.frequency = data["frequency"]
    if "is_deductible" in data:
        budget.is_deductible = data["is_deductible"]
    if "tax_category" in data:
        budget.tax_category = data["tax_category"]
    if "year" in data:
        try:
            budget.year = int(data["year"]) if data["year"] is not None and data["year"] != "" else date.today().year
        except Exception:
            pass

    db.session.commit()
    return jsonify(
        {
            "id": budget.id,
            "category": budget.category,
            "description": budget.description,
            "amount": float(budget.amount),
            "frequency": budget.frequency,
            "year": int(budget.year) if getattr(budget, "year", None) is not None else date.today().year,
            "created_at": (budget.created_at.isoformat() if budget.created_at else None),
        }
    )


def register(app):
    app.register_blueprint(bp)
