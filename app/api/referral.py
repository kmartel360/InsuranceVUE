"""
DEPRECATED(modernization): Replaced by ``app/routers/crm.py`` (FastAPI)
and ``app/services/crm/referral_service.py``.

``referral_bp`` is no longer registered and will be deleted during legacy cleanup.
"""
from flask import Blueprint, jsonify, request
import logging
logger = logging.getLogger(__name__)
from app.extensions import db
from models import Referral, Client
from datetime import date
from marshmallow import ValidationError
from .schemas import ReferralSchema

referral_bp = Blueprint("referral_bp", __name__, url_prefix="/referrals")

_referral_schema = ReferralSchema()
_referrals_schema = ReferralSchema(many=True)


@referral_bp.route("", methods=["GET"])
def get_referrals():
    """Get all referrals with pagination."""
    try:
        page = request.args.get("page", 1, type=int)
        per_page = min(request.args.get("per_page", 25, type=int), 500)
        
        # Build query
        query = Referral.query
        
        # Filter by status if provided
        status = request.args.get("filter[status_eq]")
        if status:
            query = query.filter(Referral.status == status)
        
        # Filter by referrer if provided
        referrer = request.args.get("filter[referrer_customer_code_eq]")
        if referrer:
            query = query.filter(Referral.referrer_customer_code == referrer)
        
        # Order by most recent first
        query = query.order_by(Referral.created_at.desc())
        
        # Paginate
        total = query.count()
        referrals = query.limit(per_page).offset((page - 1) * per_page).all()
        
        return jsonify({
            "data": _referrals_schema.dump(referrals),
            "total": total,
            "page": page,
            "per_page": per_page
        })
    except Exception as e:
        return jsonify({"error": 'An unexpected error occurred'}), 500


@referral_bp.route("/<int:referral_id>", methods=["GET"])
def get_referral(referral_id):
    """Get a single referral by ID."""
    try:
        referral = Referral.query.get_or_404(referral_id)
        return jsonify(_referral_schema.dump(referral))
    except Exception as e:
        return jsonify({"error": str(e)}), 404


@referral_bp.route("", methods=["POST"])
def create_referral():
    """Create a new referral."""
    try:
        data = request.get_json()
        
        # Validate referrer exists if provided
        if data and data.get("referrer_customer_code"):
            referrer = Client.query.get(data["referrer_customer_code"])
            if not referrer:
                return jsonify({"error": "Referrer client not found"}), 404
        
        try:
            referral = _referral_schema.load(data or {})
        except ValidationError as err:
            return jsonify({"error": "Validation failed", "details": err.messages}), 422
        
        db.session.add(referral)
        db.session.commit()
        
        return jsonify(_referral_schema.dump(referral)), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": 'An unexpected error occurred'}), 500


@referral_bp.route("/<int:referral_id>", methods=["PUT"])
def update_referral(referral_id):
    """Update an existing referral."""
    try:
        referral = Referral.query.get_or_404(referral_id)
        data = request.get_json()
        
        # Validate referrer exists if provided
        if data and data.get("referrer_customer_code"):
            referrer = Client.query.get(data["referrer_customer_code"])
            if not referrer:
                return jsonify({"error": "Referrer client not found"}), 404
        
        try:
            _referral_schema.load(data or {}, instance=referral, partial=True)
        except ValidationError as err:
            return jsonify({"error": "Validation failed", "details": err.messages}), 422
        
        referral.updated_at = date.today()
        db.session.commit()
        
        return jsonify(_referral_schema.dump(referral))
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": 'An unexpected error occurred'}), 500


@referral_bp.route("/<int:referral_id>", methods=["DELETE"])
def delete_referral(referral_id):
    """Delete a referral."""
    try:
        referral = Referral.query.get_or_404(referral_id)
        db.session.delete(referral)
        db.session.commit()
        return jsonify({"message": "Referral deleted successfully"}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": 'An unexpected error occurred'}), 500
