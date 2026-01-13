"""
API endpoints for referral tracking.
"""
from flask import Blueprint, jsonify, request
from app.extensions import db
from models import Referral, Client
from datetime import date

referral_bp = Blueprint("referral_bp", __name__)


@referral_bp.route("/api/referrals", methods=["GET"])
def get_referrals():
    """Get all referrals with pagination."""
    try:
        page = request.args.get("page", 1, type=int)
        per_page = request.args.get("per_page", 25, type=int)
        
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
            "data": [r.to_dict() for r in referrals],
            "total": total,
            "page": page,
            "per_page": per_page
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@referral_bp.route("/api/referrals/<int:referral_id>", methods=["GET"])
def get_referral(referral_id):
    """Get a single referral by ID."""
    try:
        referral = Referral.query.get_or_404(referral_id)
        return jsonify(referral.to_dict())
    except Exception as e:
        return jsonify({"error": str(e)}), 404


@referral_bp.route("/api/referrals", methods=["POST"])
def create_referral():
    """Create a new referral."""
    try:
        data = request.get_json()
        
        # Validate required fields
        if not data.get("prospect_name"):
            return jsonify({"error": "prospect_name is required"}), 400
        
        # Validate referrer exists if provided
        if data.get("referrer_customer_code"):
            referrer = Client.query.get(data["referrer_customer_code"])
            if not referrer:
                return jsonify({"error": "Referrer client not found"}), 404
        
        # Validate status if provided
        valid_statuses = ["new", "contacted", "scheduled", "quoted", "converted", "lost"]
        if data.get("status") and data["status"] not in valid_statuses:
            return jsonify({"error": f"Status must be one of: {', '.join(valid_statuses)}"}), 400
        
        # Create referral
        referral = Referral(
            referrer_customer_code=data.get("referrer_customer_code"),
            prospect_name=data["prospect_name"],
            prospect_phone=data.get("prospect_phone"),
            prospect_email=data.get("prospect_email"),
            status=data.get("status", "new"),
            notes=data.get("notes"),
            converted_customer_code=data.get("converted_customer_code")
        )
        
        db.session.add(referral)
        db.session.commit()
        
        return jsonify(referral.to_dict()), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500


@referral_bp.route("/api/referrals/<int:referral_id>", methods=["PUT"])
def update_referral(referral_id):
    """Update an existing referral."""
    try:
        referral = Referral.query.get_or_404(referral_id)
        data = request.get_json()
        
        # Validate referrer exists if provided
        if data.get("referrer_customer_code"):
            referrer = Client.query.get(data["referrer_customer_code"])
            if not referrer:
                return jsonify({"error": "Referrer client not found"}), 404
        
        # Validate status if provided
        valid_statuses = ["new", "contacted", "scheduled", "quoted", "converted", "lost"]
        if data.get("status") and data["status"] not in valid_statuses:
            return jsonify({"error": f"Status must be one of: {', '.join(valid_statuses)}"}), 400
        
        # Update fields
        if "referrer_customer_code" in data:
            referral.referrer_customer_code = data["referrer_customer_code"]
        if "prospect_name" in data:
            referral.prospect_name = data["prospect_name"]
        if "prospect_phone" in data:
            referral.prospect_phone = data["prospect_phone"]
        if "prospect_email" in data:
            referral.prospect_email = data["prospect_email"]
        if "status" in data:
            referral.status = data["status"]
        if "notes" in data:
            referral.notes = data["notes"]
        if "converted_customer_code" in data:
            referral.converted_customer_code = data["converted_customer_code"]
        
        referral.updated_at = date.today()
        db.session.commit()
        
        return jsonify(referral.to_dict())
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500


@referral_bp.route("/api/referrals/<int:referral_id>", methods=["DELETE"])
def delete_referral(referral_id):
    """Delete a referral."""
    try:
        referral = Referral.query.get_or_404(referral_id)
        db.session.delete(referral)
        db.session.commit()
        return jsonify({"message": "Referral deleted successfully"}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500
