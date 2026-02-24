"""
Commission System APIs

Endpoints for:
- Commission structures (CRUD, preview calculation)
- Commission calculations (calculate, recalculate, reports)
- Company agreements (CRUD, conflict checking)
"""
from flask import Blueprint, request, jsonify
from sqlalchemy import func, or_, and_
from datetime import datetime, date, timedelta
from decimal import Decimal

from app.extensions import db
from models import (
    CommissionStructure, CommissionCalculation, CommissionCompanyAgreement,
    PolicyEvent, Policy, User, Branch, Brokerage, LineOfBusiness, InsuranceCompany
)
from app.services.commission_calculator import CommissionCalculator, CommissionCalculationError
from app.services.company_agreement_service import CompanyAgreementService, CompanyAgreementError
from app.services.validation_helpers import (
    validate_commission_percentages, validate_commission_rate,
    validate_date_range, validate_transaction_types, ValidationError
)
from .utils import register_error_handlers

commissions_bp = Blueprint('commissions', __name__, url_prefix='/commissions')

# Register error handlers
register_error_handlers(commissions_bp)


# ============================================================================
# COMMISSION STRUCTURE ENDPOINTS
# ============================================================================

@commissions_bp.route('/structures', methods=['POST'])
def create_structure():
    """
    Create a new commission structure
    
    POST /api/commissions/structures
    
    Request Body:
    {
        "code": "AGENT_BONUS",
        "name": "Agent Bonus Structure",
        "brokerage_percentage": 5.00,
        "branch_percentage": 15.00,
        "user_percentage": 80.00,
        "transaction_types": "NBS,RWL",
        "effective_date": "2026-03-01",
        "end_date": null,
        "user_id": 5,
        "branch_id": null,
        "is_active": true,
        "is_default": false,
        "notes": "Special bonus structure for top performers"
    }
    
    Returns:
    {
        "success": true,
        "structure": {...},
        "message": "Commission structure created successfully"
    }
    """
    try:
        data = request.get_json()
        
        # Validate required fields
        if not data.get('code'):
            return jsonify({'success': False, 'error': 'Code is required'}), 400
        
        if not data.get('name'):
            return jsonify({'success': False, 'error': 'Name is required'}), 400
        
        # Validate percentages
        try:
            validate_commission_percentages(
                Decimal(str(data.get('brokerage_percentage', 0))),
                Decimal(str(data.get('branch_percentage', 0))),
                Decimal(str(data.get('user_percentage', 0)))
            )
        except ValidationError as e:
            return jsonify({'success': False, 'error': str(e)}), 400
        
        # Validate transaction types if provided
        if data.get('transaction_types'):
            try:
                validate_transaction_types(
                    data['transaction_types'],
                    ['NBS', 'RWL', 'END', 'CNC', 'CHG']
                )
            except ValidationError as e:
                return jsonify({'success': False, 'error': str(e)}), 400
        
        # Validate date range
        effective_date = data.get('effective_date')
        end_date = data.get('end_date')
        if effective_date and end_date:
            try:
                validate_date_range(
                    date.fromisoformat(effective_date),
                    date.fromisoformat(end_date)
                )
            except ValidationError as e:
                return jsonify({'success': False, 'error': str(e)}), 400
        
        # Check for duplicate code
        existing = CommissionStructure.query.filter_by(code=data['code']).first()
        if existing:
            return jsonify({'success': False, 'error': f"Structure with code '{data['code']}' already exists"}), 400
        
        # Create structure
        structure = CommissionStructure(
            code=data['code'],
            name=data['name'],
            description=data.get('description'),
            brokerage_percentage=Decimal(str(data.get('brokerage_percentage', 10))),
            branch_percentage=Decimal(str(data.get('branch_percentage', 25))),
            user_percentage=Decimal(str(data.get('user_percentage', 65))),
            transaction_types=data.get('transaction_types'),
            effective_date=date.fromisoformat(effective_date) if effective_date else None,
            end_date=date.fromisoformat(end_date) if end_date else None,
            user_id=data.get('user_id'),
            branch_id=data.get('branch_id'),
            is_active=data.get('is_active', True),
            is_default=data.get('is_default', False),
            notes=data.get('notes')
        )
        
        db.session.add(structure)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'structure': structure.to_dict(),
            'message': 'Commission structure created successfully'
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@commissions_bp.route('/structures', methods=['GET'])
def list_structures():
    """
    List all commission structures with filtering
    
    GET /api/commissions/structures?is_active=true&user_id=5&branch_id=1
    
    Query Parameters:
    - is_active: Filter by active status
    - is_default: Filter by default flag
    - user_id: Filter by user-specific structures
    - branch_id: Filter by branch-specific structures
    - search: Search by code or name
    
    Returns:
    {
        "success": true,
        "structures": [...],
        "count": 15
    }
    """
    try:
        query = CommissionStructure.query
        
        # Filter by active status
        is_active = request.args.get('is_active')
        if is_active is not None:
            query = query.filter_by(is_active=is_active.lower() == 'true')
        
        # Filter by default flag
        is_default = request.args.get('is_default')
        if is_default is not None:
            query = query.filter_by(is_default=is_default.lower() == 'true')
        
        # Filter by user
        user_id = request.args.get('user_id', type=int)
        if user_id:
            query = query.filter_by(user_id=user_id)
        
        # Filter by branch
        branch_id = request.args.get('branch_id', type=int)
        if branch_id:
            query = query.filter_by(branch_id=branch_id)
        
        # Search filter
        search = request.args.get('search')
        if search:
            query = query.filter(
                or_(
                    CommissionStructure.code.ilike(f'%{search}%'),
                    CommissionStructure.name.ilike(f'%{search}%')
                )
            )
        
        structures = query.order_by(CommissionStructure.created_at.desc()).all()
        
        return jsonify({
            'success': True,
            'structures': [s.to_dict() for s in structures],
            'count': len(structures)
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@commissions_bp.route('/structures/<int:structure_id>', methods=['GET'])
def get_structure(structure_id):
    """
    Get commission structure details
    
    GET /api/commissions/structures/1
    
    Returns:
    {
        "success": true,
        "structure": {...},
        "usage_stats": {
            "total_calculations": 125,
            "last_used": "2026-02-15",
            "total_commission": 45678.90
        }
    }
    """
    try:
        structure = CommissionStructure.query.get(structure_id)
        if not structure:
            return jsonify({'success': False, 'error': 'Structure not found'}), 404
        
        # Calculate usage stats
        calculations = CommissionCalculation.query.filter_by(
            commission_structure_id=structure_id
        ).all()
        
        usage_stats = {
            'total_calculations': len(calculations),
            'last_used': max([c.calculated_at for c in calculations]).date().isoformat() if calculations else None,
            'total_commission': float(sum(c.total_commission for c in calculations))
        }
        
        return jsonify({
            'success': True,
            'structure': structure.to_dict(),
            'usage_stats': usage_stats
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@commissions_bp.route('/structures/<int:structure_id>', methods=['PUT'])
def update_structure(structure_id):
    """
    Update commission structure
    
    PUT /api/commissions/structures/1
    
    Request Body: (all fields optional)
    {
        "name": "Updated Name",
        "user_percentage": 70.00,
        "branch_percentage": 20.00,
        "brokerage_percentage": 10.00,
        "is_active": false
    }
    
    Returns:
    {
        "success": true,
        "structure": {...},
        "message": "Structure updated successfully"
    }
    """
    try:
        structure = CommissionStructure.query.get(structure_id)
        if not structure:
            return jsonify({'success': False, 'error': 'Structure not found'}), 404
        
        data = request.get_json()
        
        # If updating percentages, validate they sum to 100%
        brokerage = Decimal(str(data.get('brokerage_percentage', structure.brokerage_percentage)))
        branch = Decimal(str(data.get('branch_percentage', structure.branch_percentage)))
        user = Decimal(str(data.get('user_percentage', structure.user_percentage)))
        
        try:
            validate_commission_percentages(brokerage, branch, user)
        except ValidationError as e:
            return jsonify({'success': False, 'error': str(e)}), 400
        
        # Update fields
        updatable_fields = [
            'name', 'description', 'brokerage_percentage', 'branch_percentage',
            'user_percentage', 'transaction_types', 'effective_date', 'end_date',
            'is_active', 'is_default', 'notes'
        ]
        
        for field in updatable_fields:
            if field in data:
                if field in ['brokerage_percentage', 'branch_percentage', 'user_percentage']:
                    setattr(structure, field, Decimal(str(data[field])))
                elif field in ['effective_date', 'end_date'] and data[field]:
                    setattr(structure, field, date.fromisoformat(data[field]))
                else:
                    setattr(structure, field, data[field])
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'structure': structure.to_dict(),
            'message': 'Structure updated successfully'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@commissions_bp.route('/structures/<int:structure_id>', methods=['DELETE'])
def deactivate_structure(structure_id):
    """
    Deactivate commission structure (soft delete)
    
    DELETE /api/commissions/structures/1
    
    Returns:
    {
        "success": true,
        "message": "Structure deactivated successfully"
    }
    """
    try:
        structure = CommissionStructure.query.get(structure_id)
        if not structure:
            return jsonify({'success': False, 'error': 'Structure not found'}), 404
        
        structure.is_active = False
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Structure deactivated successfully'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@commissions_bp.route('/structures/preview', methods=['POST'])
def preview_calculation():
    """
    Preview commission calculation without saving
    
    POST /api/commissions/structures/preview
    
    Request Body:
    {
        "structure_id": 1,
        "premium": 2000.00,
        "commission_rate": 0.125
    }
    
    Returns:
    {
        "success": true,
        "preview": {
            "premium": 2000.00,
            "commission_rate": 0.125,
            "total_commission": 250.00,
            "brokerage_amount": 25.00,
            "branch_amount": 62.50,
            "user_amount": 162.50,
            "structure": {...}
        }
    }
    """
    try:
        data = request.get_json()
        
        # Validate input
        if not data.get('structure_id'):
            return jsonify({'success': False, 'error': 'Structure ID is required'}), 400
        
        structure = CommissionStructure.query.get(data['structure_id'])
        if not structure:
            return jsonify({'success': False, 'error': 'Structure not found'}), 404
        
        premium = Decimal(str(data.get('premium', 0)))
        rate = Decimal(str(data.get('commission_rate', 0)))
        
        # Preview calculation
        preview = CommissionCalculator.preview_calculation(
            premium=premium,
            commission_rate=rate,
            structure=structure
        )
        
        return jsonify({
            'success': True,
            'preview': preview
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# ============================================================================
# COMPANY AGREEMENT ENDPOINTS
# ============================================================================

@commissions_bp.route('/agreements', methods=['POST'])
def create_agreement():
    """
    Create a new company commission agreement
    
    POST /api/commissions/agreements
    
    Request Body:
    {
        "insurance_company_id": 1,
        "line_of_business_id": 2,
        "commission_rate": 0.125,
        "effective_date": "2026-03-01",
        "end_date": null,
        "label": "Standard",
        "transaction_types": "NBS,RWL",
        "priority": 1,
        "notes": "Q1 2026 agreement"
    }
    
    Returns:
    {
        "success": true,
        "agreement": {...},
        "message": "Agreement created successfully"
    }
    """
    try:
        data = request.get_json()
        
        # Validate required fields
        required = ['insurance_company_id', 'line_of_business_id', 'commission_rate', 'effective_date']
        for field in required:
            if not data.get(field):
                return jsonify({'success': False, 'error': f'{field} is required'}), 400
        
        # Create agreement using service
        agreement = CompanyAgreementService.create_agreement(
            insurance_company_id=data['insurance_company_id'],
            line_of_business_id=data['line_of_business_id'],
            commission_rate=Decimal(str(data['commission_rate'])),
            effective_date=date.fromisoformat(data['effective_date']),
            label=data.get('label'),
            transaction_types=data.get('transaction_types'),
            end_date=date.fromisoformat(data['end_date']) if data.get('end_date') else None,
            priority=data.get('priority', 1),
            notes=data.get('notes'),
            check_conflicts=data.get('check_conflicts', False),
            commit=True
        )
        
        return jsonify({
            'success': True,
            'agreement': agreement.to_dict() if hasattr(agreement, 'to_dict') else {
                'id': agreement.id,
                'insurance_company_id': agreement.insurance_company_id,
                'line_of_business_id': agreement.line_of_business_id,
                'label': agreement.label,
                'commission_rate': float(agreement.commission_rate),
                'effective_date': agreement.effective_date.isoformat(),
                'end_date': agreement.end_date.isoformat() if agreement.end_date else None,
                'transaction_types': agreement.transaction_types,
                'priority': agreement.priority
            },
            'message': 'Agreement created successfully'
        }), 201
        
    except CompanyAgreementError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@commissions_bp.route('/agreements', methods=['GET'])
def list_agreements():
    """
    List all company agreements with filtering
    
    GET /api/commissions/agreements?insurance_company_id=1&line_of_business_id=2&is_active=true
    
    Query Parameters:
    - insurance_company_id: Filter by company
    - line_of_business_id: Filter by line of business
    - is_active: Show only active agreements (as of today)
    
    Returns:
    {
        "success": true,
        "agreements": [...],
        "count": 12
    }
    """
    try:
        insurance_company_id = request.args.get('insurance_company_id', type=int)
        line_of_business_id = request.args.get('line_of_business_id', type=int)
        is_active = request.args.get('is_active')
        
        if is_active and is_active.lower() == 'true':
            # Use service to get active agreements
            if insurance_company_id:
                agreements = CompanyAgreementService.get_active_agreements(
                    insurance_company_id=insurance_company_id,
                    line_of_business_id=line_of_business_id
                )
            else:
                # Get all active agreements
                today = date.today()
                agreements = CommissionCompanyAgreement.query.filter(
                    CommissionCompanyAgreement.effective_date <= today,
                    or_(
                        CommissionCompanyAgreement.end_date.is_(None),
                        CommissionCompanyAgreement.end_date >= today
                    )
                ).all()
        else:
            query = CommissionCompanyAgreement.query
            
            if insurance_company_id:
                query = query.filter_by(insurance_company_id=insurance_company_id)
            
            if line_of_business_id:
                query = query.filter_by(line_of_business_id=line_of_business_id)
            
            agreements = query.order_by(
                CommissionCompanyAgreement.effective_date.desc()
            ).all()
        
        return jsonify({
            'success': True,
            'agreements': [{
                'id': a.id,
                'insurance_company_id': a.insurance_company_id,
                'line_of_business_id': a.line_of_business_id,
                'label': a.label,
                'commission_rate': float(a.commission_rate),
                'effective_date': a.effective_date.isoformat(),
                'end_date': a.end_date.isoformat() if a.end_date else None,
                'transaction_types': a.transaction_types,
                'priority': a.priority,
                'notes': a.notes
            } for a in agreements],
            'count': len(agreements)
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@commissions_bp.route('/agreements/<int:agreement_id>', methods=['GET'])
def get_agreement(agreement_id):
    """
    Get agreement details
    
    GET /api/commissions/agreements/1
    
    Returns:
    {
        "success": true,
        "agreement": {...}
    }
    """
    try:
        agreement = CommissionCompanyAgreement.query.get(agreement_id)
        if not agreement:
            return jsonify({'success': False, 'error': 'Agreement not found'}), 404
        
        return jsonify({
            'success': True,
            'agreement': {
                'id': agreement.id,
                'insurance_company_id': agreement.insurance_company_id,
                'line_of_business_id': agreement.line_of_business_id,
                'label': agreement.label,
                'commission_rate': float(agreement.commission_rate),
                'effective_date': agreement.effective_date.isoformat(),
                'end_date': agreement.end_date.isoformat() if agreement.end_date else None,
                'transaction_types': agreement.transaction_types,
                'priority': agreement.priority,
                'notes': agreement.notes
            }
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@commissions_bp.route('/agreements/<int:agreement_id>', methods=['PUT'])
def update_agreement(agreement_id):
    """
    Update company agreement
    
    PUT /api/commissions/agreements/1
    
    Request Body: (all fields optional)
    {
        "commission_rate": 0.15,
        "end_date": "2026-12-31",
        "notes": "Updated for Q2"
    }
    
    Returns:
    {
        "success": true,
        "agreement": {...},
        "message": "Agreement updated successfully"
    }
    """
    try:
        data = request.get_json()
        
        # Prepare update parameters
        update_params = {'agreement_id': agreement_id, 'commit': True}
        
        if 'commission_rate' in data:
            update_params['commission_rate'] = Decimal(str(data['commission_rate']))
        if 'line_of_business_id' in data:
            update_params['line_of_business_id'] = data['line_of_business_id']
        if 'effective_date' in data:
            update_params['effective_date'] = date.fromisoformat(data['effective_date'])
        if 'end_date' in data:
            update_params['end_date'] = date.fromisoformat(data['end_date']) if data['end_date'] else None
        if 'transaction_types' in data:
            update_params['transaction_types'] = data['transaction_types']
        if 'priority' in data:
            update_params['priority'] = data['priority']
        if 'notes' in data:
            update_params['notes'] = data['notes']
        if 'label' in data:
            update_params['label'] = data['label']
        
        update_params['check_conflicts'] = data.get('check_conflicts', True)
        
        # Update using service
        agreement = CompanyAgreementService.update_agreement(**update_params)
        
        return jsonify({
            'success': True,
            'agreement': {
                'id': agreement.id,
                'insurance_company_id': agreement.insurance_company_id,
                'line_of_business_id': agreement.line_of_business_id,
                'label': agreement.label,
                'commission_rate': float(agreement.commission_rate),
                'effective_date': agreement.effective_date.isoformat(),
                'end_date': agreement.end_date.isoformat() if agreement.end_date else None,
                'transaction_types': agreement.transaction_types,
                'priority': agreement.priority,
                'notes': agreement.notes
            },
            'message': 'Agreement updated successfully'
        })
        
    except CompanyAgreementError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@commissions_bp.route('/agreements/<int:agreement_id>', methods=['DELETE'])
def delete_agreement(agreement_id):
    """
    Hard-delete a commission agreement.
    Clears commission_agreement_id on any policies/events that reference it first.
    """
    try:
        from models import Policy, PolicyEvent
        agreement = CommissionCompanyAgreement.query.get(agreement_id)
        if not agreement:
            return jsonify({'success': False, 'error': 'Agreement not found'}), 404

        # Clear FK references so the delete doesn't fail
        Policy.query.filter_by(commission_agreement_id=agreement_id).update(
            {'commission_agreement_id': None}, synchronize_session=False
        )
        PolicyEvent.query.filter_by(commission_agreement_id=agreement_id).update(
            {'commission_agreement_id': None}, synchronize_session=False
        )

        db.session.delete(agreement)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Agreement deleted'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@commissions_bp.route('/agreements/<int:agreement_id>/end', methods=['PUT'])
def end_agreement(agreement_id):
    """
    End a company agreement
    
    PUT /api/commissions/agreements/1/end
    
    Request Body:
    {
        "end_date": "2026-12-31",
        "notes": "Contract terminated early"
    }
    
    Returns:
    {
        "success": true,
        "agreement": {...},
        "message": "Agreement ended successfully"
    }
    """
    try:
        data = request.get_json()
        
        if not data.get('end_date'):
            return jsonify({'success': False, 'error': 'end_date is required'}), 400
        
        # End using service
        agreement = CompanyAgreementService.end_agreement(
            agreement_id=agreement_id,
            end_date=date.fromisoformat(data['end_date']),
            notes=data.get('notes'),
            commit=True
        )
        
        return jsonify({
            'success': True,
            'agreement': {
                'id': agreement.id,
                'end_date': agreement.end_date.isoformat()
            },
            'message': 'Agreement ended successfully'
        })
        
    except CompanyAgreementError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@commissions_bp.route('/agreements/conflicts', methods=['POST'])
def check_conflicts():
    """
    Check for conflicting agreements
    
    POST /api/commissions/agreements/conflicts
    
    Request Body:
    {
        "insurance_company_id": 1,
        "line_of_business_id": 2,
        "effective_date": "2026-03-01",
        "end_date": "2026-12-31",
        "transaction_types": "NBS"
    }
    
    Returns:
    {
        "success": true,
        "has_conflicts": true,
        "conflicts": [...]
    }
    """
    try:
        data = request.get_json()
        
        # Validate required fields
        required = ['insurance_company_id', 'line_of_business_id', 'effective_date']
        for field in required:
            if not data.get(field):
                return jsonify({'success': False, 'error': f'{field} is required'}), 400
        
        # Find conflicts
        conflicts = CompanyAgreementService.find_conflicts(
            insurance_company_id=data['insurance_company_id'],
            line_of_business_id=data['line_of_business_id'],
            effective_date=date.fromisoformat(data['effective_date']),
            end_date=date.fromisoformat(data['end_date']) if data.get('end_date') else None,
            transaction_types=data.get('transaction_types'),
            exclude_id=data.get('exclude_agreement_id')
        )
        
        return jsonify({
            'success': True,
            'has_conflicts': len(conflicts) > 0,
            'conflicts': [{
                'id': c.id,
                'insurance_company_id': c.insurance_company_id,
                'line_of_business_id': c.line_of_business_id,
                'label': c.label,
                'commission_rate': float(c.commission_rate),
                'effective_date': c.effective_date.isoformat(),
                'end_date': c.end_date.isoformat() if c.end_date else None,
                'transaction_types': c.transaction_types
            } for c in conflicts]
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# ============================================================================
# COMMISSION CALCULATION ENDPOINTS
# ============================================================================

@commissions_bp.route('/calculate', methods=['POST'])
def calculate_commission():
    """
    Calculate commission for a policy event
    
    POST /api/commissions/calculate
    
    Request Body:
    {
        "policy_event_id": 123,
        "user_id": 5
    }
    
    Returns:
    {
        "success": true,
        "calculation": {...},
        "message": "Commission calculated successfully"
    }
    """
    try:
        data = request.get_json()
        
        if not data.get('policy_event_id'):
            return jsonify({'success': False, 'error': 'policy_event_id is required'}), 400
        
        # Get event
        event = PolicyEvent.query.get(data['policy_event_id'])
        if not event:
            return jsonify({'success': False, 'error': 'Policy event not found'}), 404
        
        # Calculate
        calculation = CommissionCalculator.calculate_for_policy_event(
            event=event,
            user_id=data.get('user_id'),
            commit=True
        )
        
        return jsonify({
            'success': True,
            'calculation': calculation.to_dict(),
            'message': 'Commission calculated successfully'
        })
        
    except CommissionCalculationError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500


@commissions_bp.route('/recalculate', methods=['POST'])
def recalculate_commissions():
    """
    Bulk recalculate commissions for date range
    
    POST /api/commissions/recalculate
    
    Request Body:
    {
        "start_date": "2026-01-01",
        "end_date": "2026-01-31",
        "user_id": 5,
        "branch_id": 1,
        "force": false
    }
    
    Returns:
    {
        "success": true,
        "results": {
            "success": 45,
            "failed": 2,
            "skipped": 10,
            "errors": [...]
        },
        "message": "Recalculation complete"
    }
    """
    try:
        data = request.get_json()
        
        # Validate dates
        if not data.get('start_date') or not data.get('end_date'):
            return jsonify({'success': False, 'error': 'start_date and end_date are required'}), 400
        
        # Recalculate
        results = CommissionCalculator.recalculate_for_date_range(
            start_date=date.fromisoformat(data['start_date']),
            end_date=date.fromisoformat(data['end_date']),
            user_id=data.get('user_id'),
            branch_id=data.get('branch_id'),
            force=data.get('force', False)
        )
        
        return jsonify({
            'success': True,
            'results': results,
            'message': f"Recalculation complete: {results['success']} succeeded, {results['failed']} failed, {results['skipped']} skipped"
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@commissions_bp.route('/calculations/<int:calculation_id>', methods=['GET'])
def get_calculation(calculation_id):
    """
    Get calculation details
    
    GET /api/commissions/calculations/1
    
    Returns:
    {
        "success": true,
        "calculation": {...}
    }
    """
    try:
        calculation = CommissionCalculation.query.get(calculation_id)
        if not calculation:
            return jsonify({'success': False, 'error': 'Calculation not found'}), 404
        
        return jsonify({
            'success': True,
            'calculation': calculation.to_dict()
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@commissions_bp.route('/calculations/by-user/<int:user_id>', methods=['GET'])
def get_user_commissions(user_id):
    """
    Get user commission history
    
    GET /api/commissions/calculations/by-user/5?start_date=2026-01-01&end_date=2026-01-31
    
    Returns:
    {
        "success": true,
        "user_id": 5,
        "calculations": [...],
        "summary": {
            "total_policies": 25,
            "total_premium": 50000.00,
            "total_commission": 6500.00,
            "total_agent_share": 4225.00
        }
    }
    """
    try:
        user = User.query.get(user_id)
        if not user:
            return jsonify({'success': False, 'error': 'User not found'}), 404
        
        query = CommissionCalculation.query.filter_by(calculated_by=user_id)
        
        # Date filtering
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        if start_date:
            query = query.filter(CommissionCalculation.calculated_at >= date.fromisoformat(start_date))
        if end_date:
            query = query.filter(CommissionCalculation.calculated_at <= date.fromisoformat(end_date))
        
        calculations = query.order_by(CommissionCalculation.calculated_at.desc()).all()
        
        # Calculate summary
        summary = {
            'total_policies': len(calculations),
            'total_premium': float(sum(c.premium for c in calculations)),
            'total_commission': float(sum(c.total_commission for c in calculations)),
            'total_agent_share': float(sum(c.user_amount for c in calculations))
        }
        
        return jsonify({
            'success': True,
            'user_id': user_id,
            'calculations': [c.to_dict() for c in calculations],
            'summary': summary
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@commissions_bp.route('/calculations/by-branch/<int:branch_id>', methods=['GET'])
def get_branch_commissions(branch_id):
    """
    Get branch commission report
    
    GET /api/commissions/calculations/by-branch/1?period=2026-02
    
    Returns:
    {
        "success": true,
        "branch_id": 1,
        "period": "2026-02",
        "calculations": [...],
        "summary": {
            "total_policies": 150,
            "total_premium": 300000.00,
            "total_commission": 37500.00,
            "brokerage_share": 3750.00,
            "branch_share": 9375.00,
            "agents_share": 24375.00
        }
    }
    """
    try:
        branch = Branch.query.get(branch_id)
        if not branch:
            return jsonify({'success': False, 'error': 'Branch not found'}), 404
        
        # Get period (default: current month)
        period = request.args.get('period', datetime.now().strftime('%Y-%m'))
        
        # Get policy events for this branch in the period
        events = db.session.query(PolicyEvent).join(Policy).filter(
            Policy.branch_id == branch_id,
            PolicyEvent.statement_month == period
        ).all()
        
        # Get calculations for these events
        event_ids = [e.id for e in events]
        calculations = CommissionCalculation.query.filter(
            CommissionCalculation.policy_event_id.in_(event_ids)
        ).all()
        
        # Calculate summary
        summary = {
            'total_policies': len(calculations),
            'total_premium': float(sum(c.premium for c in calculations)),
            'total_commission': float(sum(c.total_commission for c in calculations)),
            'brokerage_share': float(sum(c.brokerage_amount for c in calculations)),
            'branch_share': float(sum(c.branch_amount for c in calculations)),
            'agents_share': float(sum(c.user_amount for c in calculations))
        }
        
        return jsonify({
            'success': True,
            'branch_id': branch_id,
            'period': period,
            'calculations': [c.to_dict() for c in calculations],
            'summary': summary
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500
