"""System Settings API endpoints."""
from flask import jsonify, request, g
import logging
logger = logging.getLogger(__name__)
from app.extensions import db
from app.utils.settings_service import SettingsService
from app.utils.audit import create_audit_log
from . import api_bp
from .schemas import SystemSettingsSchema
from models import SystemSettings, User

_setting_schema = SystemSettingsSchema()
_settings_schema = SystemSettingsSchema(many=True)


def get_current_user():
    """Get current user from Flask g object"""
    user_id = getattr(g, 'current_user_id', None)
    if not user_id:
        return None
    return User.query.get(user_id)


def require_admin():
    """Check if current user is admin. Returns (is_admin, error_response)"""
    user = get_current_user()
    if not user:
        return False, (jsonify({"error": "Authentication required"}), 401)
    
    # Check if user is admin (either is_admin flag or has 'admin' role)
    is_admin = user.is_admin or any(role.name.lower() == 'admin' for role in user.roles)
    
    if not is_admin:
        return False, (jsonify({"error": "Admin access required"}), 403)
    
    return True, None


# =============================================================================
# SYSTEM SETTINGS
# =============================================================================

@api_bp.route('/system-settings', methods=['GET'])
def get_system_settings():
    """
    Get all system settings or filter by category with pagination.
    
    Query Parameters:
    - category: Filter by category (documents, certificates, system, pagination, categories)
    - include_non_editable: true/false (default: true) - Include read-only settings
    - search: Search in key, description
    - page: Page number (default: 1)
    - per_page: Items per page (default: 50)
    
    Returns:
        List of system settings grouped by category with pagination
    """
    try:
        # Check admin permission
        is_admin, error_response = require_admin()
        if not is_admin:
            return error_response
        
        category = request.args.get('category')
        include_non_editable = request.args.get('include_non_editable', 'true').lower() == 'true'
        search = request.args.get('search', '').strip()
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 50, type=int)
        
        if category:
            # Get settings for specific category
            query = SystemSettings.query.filter_by(category=category)
        else:
            # Get all settings
            query = SystemSettings.query
        
        # Filter by editable flag if requested
        if not include_non_editable:
            query = query.filter_by(is_editable=True)
        
        # Apply search filter
        if search:
            query = query.filter(
                db.or_(
                    SystemSettings.key.ilike(f'%{search}%'),
                    SystemSettings.description.ilike(f'%{search}%')
                )
            )
        
        # Order by category, then key
        query = query.order_by(SystemSettings.category, SystemSettings.key)
        
        # Get total before pagination
        total = query.count()
        
        # Apply pagination
        settings = query.limit(per_page).offset((page - 1) * per_page).all()
        
        # Group by category
        if category:
            # Single category - return flat list
            result = _settings_schema.dump(settings)
            return jsonify({
                'category': category,
                'data': result,
                'total': total,
                'page': page,
                'per_page': per_page
            }), 200
        else:
            # Multiple categories - return grouped
            grouped = {}
            for setting in settings:
                cat = setting.category
                if cat not in grouped:
                    grouped[cat] = []
                grouped[cat].append(_setting_schema.dump(setting))
            
            return jsonify({
                'data': grouped,
                'total': total,
                'page': page,
                'per_page': per_page
            }), 200
    
    except Exception as e:
        logger.exception('An error occurred')
        return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/system-settings/<int:setting_id>', methods=['GET'])
def get_system_setting(setting_id):
    """
    Get a single system setting by ID.
    
    Returns:
        Single system setting with full details
    """
    try:
        # Check admin permission
        is_admin, error_response = require_admin()
        if not is_admin:
            return error_response
        
        setting = SystemSettings.query.get_or_404(setting_id)
        
        return jsonify({
            'data': _setting_schema.dump(setting)
        }), 200
    
    except Exception as e:
        logger.exception('An error occurred')
        return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/system-settings/<int:setting_id>', methods=['PUT'])
def update_system_setting(setting_id):
    """
    Update a system setting value.
    
    Request Body:
    {
        "value": "new_value"  // Will be converted to appropriate type
    }
    
    Returns:
        Updated system setting
    """
    try:
        # Check admin permission
        is_admin, error_response = require_admin()
        if not is_admin:
            return error_response
        
        setting = SystemSettings.query.get_or_404(setting_id)
        
        # Check if setting is editable
        if not setting.is_editable:
            return jsonify({
                'error': 'This setting is read-only and cannot be modified',
                'key': setting.key,
                'is_editable': False
            }), 403
        
        data = request.get_json()
        if not data or 'value' not in data:
            return jsonify({'error': 'Value is required'}), 400
        
        new_value = data['value']
        
        # Validate and convert value based on type
        try:
            if setting.value_type == 'int':
                new_value = int(new_value)
            elif setting.value_type == 'float':
                new_value = float(new_value)
            elif setting.value_type == 'bool':
                if isinstance(new_value, str):
                    new_value = new_value.lower() in ('true', '1', 'yes')
                else:
                    new_value = bool(new_value)
            elif setting.value_type == 'json':
                import json
                if isinstance(new_value, str):
                    json.loads(new_value)  # Validate JSON
                else:
                    json.dumps(new_value)  # Ensure it's JSON-serializable
            # string type requires no conversion
        except (ValueError, TypeError) as e:
            return jsonify({
                'error': f'Invalid value for type {setting.value_type}',
                'details': str(e)
            }), 400
        
        # Store old value for audit log
        old_value = setting.value
        
        # Update setting using the setter method (handles type conversion)
        setting.set_typed_value(new_value)
        setting.updated_at = db.func.current_timestamp()
        
        db.session.commit()
        
        # Clear cache so new value is used immediately
        SettingsService.clear_cache()
        
        # Create audit log
        user = get_current_user()
        if user:
            try:
                create_audit_log(
                    db=db,
                    operation='update',
                    entity_type='system_settings',
                    entity_id=setting.id,
                    changes={
                        'key': setting.key,
                        'old_value': old_value,
                        'new_value': setting.value
                    }
                )
            except Exception as audit_error:
                # Don't fail the request if audit logging fails
                pass
        
        return jsonify({
            'message': 'Setting updated successfully',
            'data': _setting_schema.dump(setting)
        }), 200
    
    except Exception as e:
        db.session.rollback()
        logger.exception('An error occurred')
        return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/system-settings/cache/clear', methods=['POST'])
def clear_settings_cache():
    """
    Clear the settings cache.
    Admin-only endpoint for manual cache invalidation.
    
    Returns:
        Success message
    """
    try:
        # Check admin permission
        is_admin, error_response = require_admin()
        if not is_admin:
            return error_response
        
        SettingsService.clear_cache()
        
        # Create audit log
        user = get_current_user()
        if user:
            try:
                create_audit_log(
                    db=db,
                    operation='clear_cache',
                    entity_type='system_settings',
                    entity_id=None,
                    changes={'action': 'settings_cache_cleared'}
                )
            except Exception as audit_error:
                pass
        
        return jsonify({
            'message': 'Settings cache cleared successfully'
        }), 200
    
    except Exception as e:
        logger.exception('An error occurred')
        return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/system-settings/categories', methods=['GET'])
def get_settings_categories():
    """
    Get list of all setting categories with counts.
    
    Returns:
        List of categories with setting counts
    """
    try:
        # Check admin permission
        is_admin, error_response = require_admin()
        if not is_admin:
            return error_response
        
        # Get distinct categories with counts
        result = db.session.query(
            SystemSettings.category,
            db.func.count(SystemSettings.id).label('count')
        ).group_by(SystemSettings.category).all()
        
        categories = [
            {
                'category': cat,
                'count': count
            }
            for cat, count in result
        ]
        
        return jsonify({
            'data': categories,
            'total': len(categories)
        }), 200
    
    except Exception as e:
        logger.exception('An error occurred')
        return jsonify({'error': 'An unexpected error occurred'}), 500
