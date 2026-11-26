"""DEPRECATED(modernization): Legacy Flask System Settings API endpoints.

Unregistered from ``app/api/__init__.py`` and superseded by FastAPI
``app/routers/system_settings.py`` + ``app/services/system_settings_service.py``
+ ``app/schemas/system_settings.py``.
Safe to delete during final legacy Flask cleanup.
"""
import json
import logging

from flask import jsonify, request, g

logger = logging.getLogger(__name__)

from app.extensions import db
from app.utils.settings_service import SettingsService
from app.utils.audit import create_audit_log
from marshmallow import ValidationError
from . import api_bp
from .schemas import SystemSettingsSchema, SystemSettingValueSchema
from .utils import require_admin, require_auth, get_current_user_id
from models import SystemSettings

_setting_schema = SystemSettingsSchema()
_settings_schema = SystemSettingsSchema(many=True)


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
        err = require_admin()
        if err:
            return err

        category = request.args.get('category')
        include_non_editable = request.args.get('include_non_editable', 'true').lower() == 'true'
        search = request.args.get('search', '').strip()
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 50, type=int), 500)
        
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


@api_bp.route('/system-settings/timezone', methods=['GET'])
def get_app_timezone_setting():
    """
    Return the brokerage-wide display timezone (System Settings → default_timezone).

    Unlike the other /system-settings routes this is available to any authenticated
    user (not admin-only) since every user's UI needs this value to render dates/times
    consistently regardless of the viewer's own device/browser timezone.
    """
    try:
        err = require_auth()
        if err:
            return err

        timezone = SettingsService.get('system.timezone', default='America/Toronto', category='system')
        return jsonify({'timezone': timezone}), 200

    except Exception:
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
        err = require_admin()
        if err:
            return err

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
        err = require_admin()
        if err:
            return err

        setting = SystemSettings.query.get_or_404(setting_id)

        # Check if setting is editable
        if not setting.is_editable:
            return jsonify({
                'error': 'This setting is read-only and cannot be modified',
                'key': setting.key,
                'is_editable': False
            }), 403
        
        data = request.get_json()
        try:
            data = SystemSettingValueSchema().load(data or {})
        except ValidationError as ve:
            return jsonify({'error': 'Validation failed', 'details': ve.messages}), 422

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

        db.session.commit()
        
        # Clear cache so new value is used immediately
        SettingsService.clear_cache()
        
        # Create audit log
        if get_current_user_id():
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
                logger.warning('Audit log failed for system_settings update: %s', audit_error)
        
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
        err = require_admin()
        if err:
            return err

        SettingsService.clear_cache()

        if get_current_user_id():
            try:
                create_audit_log(
                    db=db,
                    operation='clear_cache',
                    entity_type='system_settings',
                    entity_id=None,
                    changes={'action': 'settings_cache_cleared'}
                )
            except Exception as audit_error:
                logger.warning('Audit log failed for cache clear: %s', audit_error)
        
        return jsonify({
            'message': 'Settings cache cleared successfully'
        }), 200
    
    except Exception as e:
        logger.exception('An error occurred')
        return jsonify({'error': 'An unexpected error occurred'}), 500


@api_bp.route('/system-settings/migrate-client-dirs', methods=['POST'])
def migrate_client_dirs():
    """Re-run the client directory rename migration (admin only).

    Renames directories from ``{code}_{name}/`` to ``{name}_{code}/`` and
    updates all Document.file_path records.  Pass ``{"force": true}`` in the
    body to re-run even if the migration flag is already set.
    """
    err = require_admin()
    if err:
        return err
    try:
        force = (request.get_json(silent=True) or {}).get('force', False)
        from app.utils.migrate_client_dirs import run as _run
        result = _run(force=bool(force))
        return jsonify({'success': True, 'data': result})
    except Exception as exc:
        logger.exception('Client-dir migration failed')
        return jsonify({'success': False, 'error': str(exc)}), 500



