"""
Commercial Coverage Blueprint - Manage commercial insurance coverages
"""
from flask import Blueprint, request, jsonify, current_app
from models import db, Term, CommercialCoverage, InsuranceCompany

bp = Blueprint('commercial', __name__)


def register(app):
    """Register commercial coverage blueprint"""
    
    @bp.route("/api/commercial/<int:coverage_id>", methods=["GET"])
    def get_commercial_coverage(coverage_id):
        """Get a specific commercial coverage by ID"""
        cov = CommercialCoverage.query.get_or_404(coverage_id)
        return jsonify(cov.to_dict())
    
    @bp.route("/api/terms/<int:term_id>/commercial-coverage", methods=["GET", "POST", "PUT", "DELETE"])
    def term_commercial_coverage(term_id):
        """
        Handle commercial coverage CRUD for a specific term/policy
        
        GET: Retrieve commercial coverage for term
        POST/PUT: Create or update commercial coverage
        DELETE: Remove commercial coverage
        """
        term = Term.query.get_or_404(term_id)
        
        if request.method == "GET":
            cov = CommercialCoverage.query.filter_by(policy_id=term.id).first()
            if cov:
                return jsonify(cov.to_dict())
            return jsonify({})
        
        if request.method == "DELETE":
            cov = CommercialCoverage.query.filter_by(policy_id=term.id).first()
            if cov:
                db.session.delete(cov)
                db.session.commit()
                return jsonify({"status": "deleted", "term_id": term_id})
            return jsonify({"status": "not_found", "term_id": term_id}), 404
        
        # POST/PUT: Create or update coverage
        data = request.get_json() or {}
        current_app.logger.debug(f"[Commercial Coverage] Received data keys: {list(data.keys())}")
        
        cov = CommercialCoverage.query.filter_by(policy_id=term.id).first()
        if not cov:
            cov = CommercialCoverage(policy_id=term.id)
            db.session.add(cov)
            current_app.logger.info(f"[Commercial Coverage] Creating new coverage for term {term_id}")
        else:
            current_app.logger.info(f"[Commercial Coverage] Updating existing coverage {cov.id} for term {term_id}")
        
        # Update JSON fields (primary storage)
        if "liability_data" in data:
            cov.liability_data = data["liability_data"]
        
        if "property_data" in data:
            cov.property_data = data["property_data"]
        
        if "additional_coverages" in data:
            cov.additional_coverages = data["additional_coverages"]
        
        if "custom_coverages" in data:
            # Normalize custom coverages to ensure checked is boolean
            incoming_custom = data["custom_coverages"] or {}
            try:
                if isinstance(incoming_custom, dict):
                    covers = incoming_custom.get("coverages", []) or []
                    normalized = []
                    for c in covers:
                        if not isinstance(c, dict):
                            continue
                        chk = c.get("checked", False)
                        # Normalize truthy string/int values to boolean
                        if isinstance(chk, str):
                            chk_bool = chk.strip().lower() in ("true", "1", "yes", "on")
                        else:
                            chk_bool = bool(chk)
                        newc = dict(c)
                        newc["checked"] = chk_bool
                        normalized.append(newc)
                    cov.custom_coverages = {"coverages": normalized}
                else:
                    cov.custom_coverages = incoming_custom
            except Exception as e:
                current_app.logger.exception(f"[Commercial Coverage] Failed to normalize custom_coverages: {e}")
                return jsonify({"error": "Invalid custom_coverages format"}), 400
        
        # Update description_of_operations (required field)
        if "description_of_operations" in data:
            cov.description_of_operations = data["description_of_operations"]
        
        # Update insurance company (FK or text fallback)
        if "insurance_company_id" in data and data["insurance_company_id"]:
            cov.insurance_company_id = data["insurance_company_id"]
            cov.insurance_company = None
        elif "insurance_company" in data:
            company_name = data["insurance_company"].strip() if data["insurance_company"] else ""
            if company_name:
                existing_company = InsuranceCompany.query.filter_by(name=company_name).first()
                if existing_company:
                    cov.insurance_company_id = existing_company.id
                    cov.insurance_company = None
                else:
                    cov.insurance_company = company_name
                    cov.insurance_company_id = None
            else:
                # Fall back to term's insurance company
                if term.insurance_company_id:
                    cov.insurance_company_id = term.insurance_company_id
                    cov.insurance_company = None
        
        try:
            db.session.commit()
            current_app.logger.info(f"[Commercial Coverage] Successfully saved coverage {cov.id} for term {term_id}")
            return jsonify(cov.to_dict())
        except Exception as e:
            db.session.rollback()
            current_app.logger.exception(f"[Commercial Coverage] Failed to save coverage for term {term_id}: {e}")
            return jsonify({"error": "Failed to save commercial coverage", "details": str(e)}), 500
    
    @bp.route("/api/commercial", methods=["GET"])
    def list_commercial_coverages():
        """List all commercial coverages with optional filtering"""
        page = request.args.get("page", 1, type=int)
        limit = request.args.get("limit", 50, type=int)
        
        query = CommercialCoverage.query
        
        # Filter by term_id if provided
        term_id = request.args.get("term_id", type=int)
        if term_id:
            query = query.filter_by(policy_id=term_id)
        
        # Paginate
        total = query.count()
        coverages = query.offset((page - 1) * limit).limit(limit).all()
        
        return jsonify({
            "data": [cov.to_dict() for cov in coverages],
            "pagination": {
                "total": total,
                "page": page,
                "limit": limit,
                "pages": (total + limit - 1) // limit
            }
        })
    
    # Register blueprint without prefix (routes already have /api prefix)
    app.register_blueprint(bp)
    current_app.logger.info("[Commercial Coverage] Blueprint registered successfully")
