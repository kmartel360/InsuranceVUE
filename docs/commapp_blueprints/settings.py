from flask import Blueprint, request, jsonify, make_response, g, current_app
from datetime import date
from decimal import Decimal
from models import Budget, PersonalInfo, LineOfBusiness, HomeOfficeSettings, User, TaxCategory, db, seed_tax_categories
from .reports_service import update_line_of_business_settings, get_available_timezones
from utils.caching import cache_1hour, cache_30min, cache_1day, invalidate_cache
from utils.pagination import paginate

bp = Blueprint("settings", __name__, url_prefix="/api")


def register(app):
    """Register the settings blueprint and initialize tax categories"""
    app.register_blueprint(bp)
    
    # Seed tax categories on app startup (runs once)
    with app.app_context():
        try:
            if TaxCategory.query.count() == 0:
                seed_tax_categories()
                app.logger.info("Seeded tax categories")
        except Exception as e:
            app.logger.error(f"Failed to seed tax categories: {e}")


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


@bp.route("/_legacy/budget", methods=["GET", "POST"])
def api_budget_legacy():
    if not getattr(g, "current_user", None):
        return make_response(jsonify({"error": "authentication_required"}), 401)
    user = g.current_user
    if request.method == "GET":
        q = Budget.query.filter_by(user_id=user.id)
        
        # Check for pagination
        page = request.args.get('page', type=int)
        limit = request.args.get('limit', type=int)
        
        if page or limit:
            # Return paginated response
            result = paginate(q)
            return jsonify(result.to_dict(lambda i: i.to_dict()))
        
        # Return non-paginated response for backward compatibility
        items = q.all()
        return jsonify([i.to_dict() for i in items])
    # POST
    payload = request.get_json() or {}
    try:
        item = Budget(
            category=payload.get("category") or "",
            description=payload.get("description"),
            amount=payload.get("amount") or 0,
            frequency=payload.get("frequency") or "monthly",
            is_deductible=bool(payload.get("is_deductible", False)),
            tax_category=payload.get("tax_category"),
            year=payload.get("year") or date.today().year,
            user_id=user.id,
        )
        db.session.add(item)
        db.session.commit()
        return jsonify(item.to_dict())
    except Exception as e:
        try:
            db.session.rollback()
        except Exception:
            pass
        return make_response(jsonify({"error": "could_not_create_budget", "detail": str(e)}), 500)


@bp.route("/_legacy/budget/<int:budget_id>", methods=["PUT", "DELETE"])
def api_budget_detail_legacy(budget_id):
    budget = Budget.query.get_or_404(budget_id)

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
        except:
            return jsonify({"error": "invalid amount"}), 400
    if "frequency" in data:
        budget.frequency = data["frequency"]
    if "is_deductible" in data:
        budget.is_deductible = data["is_deductible"]
    if "tax_category" in data:
        budget.tax_category = data["tax_category"]
    if "year" in data:
        try:
            budget.year = (
                int(data["year"]) if data["year"] is not None and data["year"] != "" else date.today().year
            )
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
            "year": (
                int(budget.year) if getattr(budget, "year", None) is not None else date.today().year
            ),
            "created_at": (budget.created_at.isoformat() if budget.created_at else None),
        }
    )


@bp.route("/personal_info", methods=["GET", "PUT"])
def api_personal_info():
    # Get current user from JWT token
    current_user_id = _get_current_user_id()
    if not current_user_id:
        return jsonify({"error": "authentication_required"}), 401
    
    # Get PersonalInfo for current user
    pi = PersonalInfo.query.filter_by(user_id=current_user_id).first()
    if request.method == "GET":
        return jsonify(pi.to_dict() if pi else None)
    payload = request.get_json() or {}
    try:
        if not pi:
            pi = PersonalInfo(user_id=current_user_id)
        for k in [
            "full_name",
            "business_name",
            "email",
            "phone",
            "address",
            "city",
            "province",
            "postal_code",
            "country",
            "sin",
            "business_number",
            "timezone",
            "has_spouse",
            "num_dependent_children",
            "tax_installments_2024",
            "tax_installments_2025",
            "tax_installments_2026",
        ]:
            if k in payload:
                setattr(pi, k, payload.get(k))
        db.session.add(pi)
        db.session.commit()
        return jsonify(pi.to_dict())
    except Exception as e:
        try:
            db.session.rollback()
        except Exception:
            pass
        return make_response(jsonify({"error": "could_not_save_personal_info", "detail": str(e)}), 500)


@bp.route("/settings/policy-types", methods=["GET", "POST"])
@cache_1hour  # Cache GET requests for 1 hour
def api_policy_types():
    """Manage Line of Business settings"""
    if request.method == "GET":
        lobs = LineOfBusiness.query.order_by(LineOfBusiness.name).all()
        # Return mapping for backward compatibility
        return jsonify({lob.name: float(lob.commission_rate) for lob in lobs})

    # POST invalidates cache
    data = request.get_json() or {}
    result = update_line_of_business_settings(data)
    invalidate_cache('/api/settings/policy-types')
    invalidate_cache('/api/settings/policy-types-list')
    return jsonify(result)


@bp.route("/settings/policy-types/<policy_type>", methods=["DELETE"])
def api_delete_policy_type(policy_type):
    """D# Invalidate caches
        invalidate_cache('/api/settings/policy-types')
        invalidate_cache('/api/settings/policy-types-list')
        elete a Line of Business"""
    lob = LineOfBusiness.query.filter_by(name=policy_type).first()
    if lob:
        db.session.delete(lob)
        db.session.commit()
        return jsonify({"status": "deleted"})
    return jsonify({"error": "Line of business not found"}), 404
@cache_1hour  # Cache for 1 hour


@bp.route("/settings/policy-types-list", methods=["GET"])
def api_policy_types_list():
    """Return list of LOBs with ids for frontend forms"""
    lobs = LineOfBusiness.query.order_by(LineOfBusiness.name).all()
    return jsonify([
        {
            "id": lob.id,
            "name": lob.name,
            "commission_rate": float(lob.commission_rate),
            "raw_lobs": (lob.raw_lobs or ""),
        }
        for lob in lobs
    ])


@bp.route("/settings/home-office", methods=["GET", "POST"])
def api_home_office_settings():
    """Manage home office settings for tax deductions"""
    # Get current user from JWT token
    current_user_id = _get_current_user_id()
    if not current_user_id:
        return jsonify({"error": "authentication_required"}), 401
    
    if request.method == "GET":
        settings = HomeOfficeSettings.query.filter_by(user_id=current_user_id).first()
        if settings:
            return jsonify({
                "total_rooms": float(settings.total_rooms),
                "office_rooms": float(settings.office_rooms),
                "percentage": float(
                    settings.office_rooms / settings.total_rooms * 100
                ),
            })
        return jsonify({"total_rooms": 0, "office_rooms": 0, "percentage": 0})

    data = request.get_json() or {}
    total_rooms = data.get("total_rooms")
    office_rooms = data.get("office_rooms")

    if not total_rooms or not office_rooms:
        return jsonify({"error": "total_rooms and office_rooms required"}), 400

    try:
        total_val = Decimal(str(total_rooms))
        office_val = Decimal(str(office_rooms))

        if total_val <= 0 or office_val <= 0 or office_val > total_val:
            return jsonify({"error": "invalid room values"}), 400
    except:
        return jsonify({"error": "invalid numbers"}), 400

    settings = HomeOfficeSettings.query.filter_by(user_id=current_user_id).first()
    if settings:
        settings.total_rooms = total_val
        settings.office_rooms = office_val
        settings.updated_at = date.today()
    else:
        settings = HomeOfficeSettings(
            user_id=current_user_id,  # Associate with current user
            total_rooms=total_val, office_rooms=office_val
        )
        db.session.add(settings)

    db.session.commit()

    return jsonify({
        "status": "saved",
        "total_rooms": float(settings.total_rooms),
        "office_rooms": float(settings.office_rooms),
        "percentage": float(settings.office_rooms / settings.total_rooms * 100),
    })


@bp.route("/settings/personal-info", methods=["GET", "POST", "PUT"])
def api_personal_info_new():
    """Manage personal information for tax purposes"""
    # Get current user from JWT token
    current_user_id = _get_current_user_id()
    if not current_user_id:
        return jsonify({"error": "authentication_required"}), 401
    
    if request.method == "GET":
        info = PersonalInfo.query.filter_by(user_id=current_user_id).first()
        if info:
            return jsonify({
                "full_name": info.full_name or "",
                "business_name": info.business_name or "",
                "email": info.email or "",
                "phone": info.phone or "",
                "address": info.address or "",
                "city": info.city or "",
                "province": info.province or "",
                "postal_code": info.postal_code or "",
                "country": info.country or "Canada",
                "sin": info.sin or "",
                "timezone": info.timezone
                or (current_app.config.get("EXPORT_TIMEZONE") or "UTC"),
                "business_number": info.business_number or "",
                "has_spouse": info.has_spouse or False,
                "num_dependent_children": info.num_dependent_children or 0,
            })
        return jsonify({
            "full_name": "",
            "business_name": "",
            "email": "",
            "phone": "",
            "address": "",
            "city": "",
            "province": "",
            "postal_code": "",
            "country": "Canada",
            "sin": "",
            "business_number": "",
            "has_spouse": False,
            "num_dependent_children": 0,
        })

    data = request.get_json() or {}
    info = PersonalInfo.query.filter_by(user_id=current_user_id).first()

    if info:
        # Only update fields that are explicitly provided in the request
        if "full_name" in data:
            info.full_name = data.get("full_name", "")
        if "business_name" in data:
            info.business_name = data.get("business_name", "")
        if "email" in data:
            info.email = data.get("email", "")
        if "phone" in data:
            info.phone = data.get("phone", "")
        if "address" in data:
            info.address = data.get("address", "")
        if "city" in data:
            info.city = data.get("city", "")
        if "province" in data:
            info.province = data.get("province", "")
        if "postal_code" in data:
            info.postal_code = data.get("postal_code", "")
        if "country" in data:
            info.country = data.get("country", "Canada")
        if "sin" in data:
            info.sin = data.get("sin", "")
        if "business_number" in data:
            info.business_number = data.get("business_number", "")
        if "has_spouse" in data:
            info.has_spouse = bool(data.get("has_spouse", False))
        if "num_dependent_children" in data:
            info.num_dependent_children = int(data.get("num_dependent_children", 0))
        if "timezone" in data:
            info.timezone = data.get("timezone")
        info.updated_at = date.today()
    else:
        # Ensure timezone is set for new record
        if "timezone" not in data:
            data["timezone"] = current_app.config.get("EXPORT_TIMEZONE") or "UTC"
        info = PersonalInfo(
            user_id=current_user_id,  # Associate with current user
            full_name=data.get("full_name", ""),
            business_name=data.get("business_name", ""),
            email=data.get("email", ""),
            phone=data.get("phone", ""),
            address=data.get("address", ""),
            city=data.get("city", ""),
            province=data.get("province", ""),
            postal_code=data.get("postal_code", ""),
            country=data.get("country", "Canada"),
            sin=data.get("sin", ""),
            business_number=data.get("business_number", ""),
            timezone=data.get("timezone"),
            has_spouse=bool(data.get("has_spouse", False)),
            num_dependent_children=int(data.get("num_dependent_children", 0)),
        )
        db.session.add(info)

    db.session.commit()
    return jsonify({"status": "saved"})


@cache_1day  # Cache for 24 hours - this data never changes
@bp.route("/timezones", methods=["GET"])
def api_timezones():
    """Get list of common timezones for selection"""
    # Return a curated list of common timezones instead of all
    common_timezones = [
        "America/Toronto",
        "America/New_York",
        "America/Chicago",
        "America/Denver",
        "America/Los_Angeles",
        "America/Vancouver",
        "America/Anchorage",
        "America/Honolulu",
        "Europe/London",
        "Europe/Paris",
        "Europe/Berlin",
        "Europe/Amsterdam",
        "Europe/Moscow",
        "Asia/Tokyo",
        "Asia/Shanghai",
        "Asia/Hong_Kong",
        "Asia/Singapore",
        "Asia/Bangkok",
        "Asia/Dubai",
        "Asia/Kolkata",
        "Australia/Sydney",
        "Australia/Melbourne",
        "Australia/Brisbane",
        "Pacific/Auckland",
        "UTC",
    ]
    return jsonify({"timezones": sorted(common_timezones)})


@bp.route("/settings/tax-categories", methods=["GET", "POST"])
def api_tax_categories():
    """Manage tax deductible categories"""
    if request.method == "GET":
        # GET is cached for performance
        categories = TaxCategory.query.filter_by(is_active=True).order_by(TaxCategory.display_order).all()
        return jsonify([cat.to_dict() for cat in categories])
    
    # POST - Create new category (admin only)
    if not getattr(g, "current_user", None):
        return make_response(jsonify({"error": "authentication_required"}), 401)
    
    data = request.get_json() or {}
    value = data.get("value")
    label = data.get("label")
    
    if not value or not label:
        return make_response(jsonify({"error": "value and label required"}), 400)
    
    # Check for duplicate
    existing = TaxCategory.query.filter_by(value=value).first()
    if existing:
        return make_response(jsonify({"error": "value already exists"}), 409)
    
    cat = TaxCategory(
        value=value,
        label=label,
        category_group=data.get("category_group"),
        is_active=data.get("is_active", True),
        display_order=data.get("display_order", 0),
    )
    db.session.add(cat)
    db.session.commit()
    
    return jsonify(cat.to_dict()), 201


@bp.route("/settings/tax-categories/<int:cat_id>", methods=["GET", "PUT", "DELETE"])
def api_tax_category_detail(cat_id):
    """Get, update, or delete a specific tax category"""
    cat = TaxCategory.query.get_or_404(cat_id)
    
    if request.method == "GET":
        return jsonify(cat.to_dict())
    
    # PUT/DELETE require authentication
    if not getattr(g, "current_user", None):
        return make_response(jsonify({"error": "authentication_required"}), 401)
    
    if request.method == "DELETE":
        db.session.delete(cat)
        db.session.commit()
        return jsonify({"status": "deleted"})
    
    # PUT - Update category
    data = request.get_json() or {}
    
    if "value" in data and data["value"] != cat.value:
        # Check for duplicate
        existing = TaxCategory.query.filter_by(value=data["value"]).first()
        if existing:
            return make_response(jsonify({"error": "value already exists"}), 409)
        cat.value = data["value"]
    
    if "label" in data:
        cat.label = data["label"]
    if "category_group" in data:
        cat.category_group = data["category_group"]
    if "is_active" in data:
        cat.is_active = data["is_active"]
    if "display_order" in data:
        cat.display_order = data["display_order"]
    
    cat.updated_at = date.today()
    db.session.commit()
    
    return jsonify(cat.to_dict())

