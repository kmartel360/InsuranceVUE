"""Tax Profile API endpoints."""
from flask import Blueprint, request, jsonify, g
from app.extensions import db
from models import TaxProfile
from app.api import api_bp
from sqlalchemy import and_

def get_current_user_id():
    """Get current user ID from g object (set by JWT auth middleware)"""
    return getattr(g, 'current_user_id', None)

def require_auth():
    """Check if user is authenticated"""
    user_id = get_current_user_id()
    if not user_id:
        return jsonify({'error': 'Authentication required'}), 401
    return None

@api_bp.route("/tax-profiles", methods=["GET"])
def get_tax_profiles():
    """Get tax profile for current user and year."""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    user_id = get_current_user_id()
    year = request.args.get("year", type=int)
    
    if not year:
        return jsonify({"error": "Year parameter is required"}), 400
    
    profile = TaxProfile.query.filter_by(user_id=user_id, year=year).first()
    
    if not profile:
        # Return empty profile structure
        return jsonify({
            "user_id": user_id,
            "year": year,
            "marital_status": "single",
            "spouse_income": 0,
            "number_of_children": 0,
            "children_under_7": 0,
            "vehicle_business_percent": 0,
            "home_office_business_percent": 0,
            "rrsp_contributions": 0,
            "childcare_expenses": 0,
            "medical_expenses": 0,
            "tuition_fees": 0,
            "other_income": 0,
            "tax_installments_paid": 0,
            "advertising": 0,
            "insurance": 0,
            "interest_bank_charges": 0,
            "professional_fees": 0,
            "office_expenses": 0,
            "supplies": 0,
            "meals_entertainment": 0,
            "rent": 0,
            "salaries_wages": 0,
            "telephone_utilities": 0,
            "travel": 0,
            "other_expenses": 0,
            "cca": 0,
            "vehicle_fuel": 0,
            "vehicle_license": 0,
            "vehicle_maintenance": 0
        })
    
    return jsonify({
        "id": profile.id,
        "user_id": profile.user_id,
        "year": profile.year,
        "marital_status": profile.marital_status,
        "spouse_income": float(profile.spouse_income or 0),
        "number_of_children": profile.number_of_children or 0,
        "children_under_7": profile.children_under_7 or 0,
        "vehicle_business_percent": float(profile.vehicle_business_percent or 0),
        "home_office_business_percent": float(profile.home_office_business_percent or 0),
        "rrsp_contributions": float(profile.rrsp_contributions or 0),
        "childcare_expenses": float(profile.childcare_expenses or 0),
        "medical_expenses": float(profile.medical_expenses or 0),
        "tuition_fees": float(profile.tuition_fees or 0),
        "other_income": float(profile.other_income or 0),
        "tax_installments_paid": float(profile.tax_installments_paid or 0),
        "advertising": float(profile.advertising or 0),
        "insurance": float(profile.insurance or 0),
        "interest_bank_charges": float(profile.interest_bank_charges or 0),
        "professional_fees": float(profile.professional_fees or 0),
        "office_expenses": float(profile.office_expenses or 0),
        "supplies": float(profile.supplies or 0),
        "meals_entertainment": float(profile.meals_entertainment or 0),
        "rent": float(profile.rent or 0),
        "salaries_wages": float(profile.salaries_wages or 0),
        "telephone_utilities": float(profile.telephone_utilities or 0),
        "travel": float(profile.travel or 0),
        "other_expenses": float(profile.other_expenses or 0),
        "cca": float(profile.cca or 0),
        "vehicle_fuel": float(profile.vehicle_fuel or 0),
        "vehicle_license": float(profile.vehicle_license or 0),
        "vehicle_maintenance": float(profile.vehicle_maintenance or 0),
        "created_at": profile.created_at.isoformat() if profile.created_at else None,
        "updated_at": profile.updated_at.isoformat() if profile.updated_at else None
    })


@api_bp.route("/tax-profiles", methods=["POST"])
def create_tax_profile():
    """Create or update tax profile for current user."""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    user_id = get_current_user_id()
    data = request.get_json()
    
    year = data.get("year")
    if not year:
        return jsonify({"error": "Year is required"}), 400
    
    # Check if profile already exists
    profile = TaxProfile.query.filter_by(user_id=user_id, year=year).first()
    
    if profile:
        # Update existing profile
        profile.marital_status = data.get("marital_status", profile.marital_status)
        profile.spouse_income = data.get("spouse_income", profile.spouse_income)
        profile.number_of_children = data.get("number_of_children", profile.number_of_children)
        profile.children_under_7 = data.get("children_under_7", profile.children_under_7)
        profile.vehicle_business_percent = data.get("vehicle_business_percent", profile.vehicle_business_percent)
        profile.home_office_business_percent = data.get("home_office_business_percent", profile.home_office_business_percent)
        profile.rrsp_contributions = data.get("rrsp_contributions", profile.rrsp_contributions)
        profile.childcare_expenses = data.get("childcare_expenses", profile.childcare_expenses)
        profile.medical_expenses = data.get("medical_expenses", profile.medical_expenses)
        profile.tuition_fees = data.get("tuition_fees", profile.tuition_fees)
        profile.other_income = data.get("other_income", profile.other_income)
        profile.tax_installments_paid = data.get("tax_installments_paid", profile.tax_installments_paid)
        # Operating expenses
        profile.advertising = data.get("advertising", profile.advertising)
        profile.insurance = data.get("insurance", profile.insurance)
        profile.interest_bank_charges = data.get("interest_bank_charges", profile.interest_bank_charges)
        profile.professional_fees = data.get("professional_fees", profile.professional_fees)
        profile.office_expenses = data.get("office_expenses", profile.office_expenses)
        profile.supplies = data.get("supplies", profile.supplies)
        profile.meals_entertainment = data.get("meals_entertainment", profile.meals_entertainment)
        profile.rent = data.get("rent", profile.rent)
        profile.salaries_wages = data.get("salaries_wages", profile.salaries_wages)
        profile.telephone_utilities = data.get("telephone_utilities", profile.telephone_utilities)
        profile.travel = data.get("travel", profile.travel)
        profile.other_expenses = data.get("other_expenses", profile.other_expenses)
        profile.cca = data.get("cca", profile.cca)
        # Manual vehicle expenses
        profile.vehicle_fuel = data.get("vehicle_fuel", profile.vehicle_fuel)
        profile.vehicle_license = data.get("vehicle_license", profile.vehicle_license)
        profile.vehicle_maintenance = data.get("vehicle_maintenance", profile.vehicle_maintenance)
    else:
        # Create new profile
        profile = TaxProfile(
            user_id=user_id,
            year=year,
            marital_status=data.get("marital_status", "single"),
            spouse_income=data.get("spouse_income", 0),
            number_of_children=data.get("number_of_children", 0),
            children_under_7=data.get("children_under_7", 0),
            vehicle_business_percent=data.get("vehicle_business_percent", 0),
            home_office_business_percent=data.get("home_office_business_percent", 0),
            rrsp_contributions=data.get("rrsp_contributions", 0),
            childcare_expenses=data.get("childcare_expenses", 0),
            medical_expenses=data.get("medical_expenses", 0),
            tuition_fees=data.get("tuition_fees", 0),
            other_income=data.get("other_income", 0),
            tax_installments_paid=data.get("tax_installments_paid", 0),
            # Operating expenses
            advertising=data.get("advertising", 0),
            insurance=data.get("insurance", 0),
            interest_bank_charges=data.get("interest_bank_charges", 0),
            professional_fees=data.get("professional_fees", 0),
            office_expenses=data.get("office_expenses", 0),
            supplies=data.get("supplies", 0),
            meals_entertainment=data.get("meals_entertainment", 0),
            rent=data.get("rent", 0),
            salaries_wages=data.get("salaries_wages", 0),
            telephone_utilities=data.get("telephone_utilities", 0),
            travel=data.get("travel", 0),
            other_expenses=data.get("other_expenses", 0),
            cca=data.get("cca", 0),
            # Manual vehicle expenses
            vehicle_fuel=data.get("vehicle_fuel", 0),
            vehicle_license=data.get("vehicle_license", 0),
            vehicle_maintenance=data.get("vehicle_maintenance", 0)
        )
        db.session.add(profile)
    
    db.session.commit()
    
    return jsonify({
        "id": profile.id,
        "user_id": profile.user_id,
        "year": profile.year,
        "marital_status": profile.marital_status,
        "spouse_income": float(profile.spouse_income or 0),
        "number_of_children": profile.number_of_children or 0,
        "children_under_7": profile.children_under_7 or 0,
        "vehicle_business_percent": float(profile.vehicle_business_percent or 0),
        "home_office_business_percent": float(profile.home_office_business_percent or 0),
        "rrsp_contributions": float(profile.rrsp_contributions or 0),
        "childcare_expenses": float(profile.childcare_expenses or 0),
        "medical_expenses": float(profile.medical_expenses or 0),
        "tuition_fees": float(profile.tuition_fees or 0),
        "other_income": float(profile.other_income or 0),
        "tax_installments_paid": float(profile.tax_installments_paid or 0),
        "advertising": float(profile.advertising or 0),
        "insurance": float(profile.insurance or 0),
        "interest_bank_charges": float(profile.interest_bank_charges or 0),
        "professional_fees": float(profile.professional_fees or 0),
        "office_expenses": float(profile.office_expenses or 0),
        "supplies": float(profile.supplies or 0),
        "meals_entertainment": float(profile.meals_entertainment or 0),
        "rent": float(profile.rent or 0),
        "salaries_wages": float(profile.salaries_wages or 0),
        "telephone_utilities": float(profile.telephone_utilities or 0),
        "travel": float(profile.travel or 0),
        "other_expenses": float(profile.other_expenses or 0),
        "cca": float(profile.cca or 0),
        "vehicle_fuel": float(profile.vehicle_fuel or 0),
        "vehicle_license": float(profile.vehicle_license or 0),
        "vehicle_maintenance": float(profile.vehicle_maintenance or 0)
    })


@api_bp.route("/tax-profiles/<int:profile_id>", methods=["DELETE"])
def delete_tax_profile(profile_id):
    """Delete a tax profile."""
    auth_error = require_auth()
    if auth_error:
        return auth_error
    
    user_id = get_current_user_id()
    profile = TaxProfile.query.filter_by(id=profile_id, user_id=user_id).first()
    
    if not profile:
        return jsonify({"error": "Tax profile not found"}), 404
    
    db.session.delete(profile)
    db.session.commit()
    
    return jsonify({"message": "Tax profile deleted successfully"})
