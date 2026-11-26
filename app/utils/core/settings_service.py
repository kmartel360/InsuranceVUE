"""
Service for managing system settings with caching.

This service provides a high-performance interface for retrieving and managing
application configuration settings stored in the database.
"""
import time
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from flask import current_app


class SettingsService:
    """Service for retrieving and managing system settings."""

    # Short-TTL process-local cache keyed by setting key (or 'category:key').
    # A 5-second TTL keeps hot reads fast while guaranteeing multi-worker
    # Uvicorn/Gunicorn deployments pick up updates within seconds even when
    # another worker handled the PUT request.
    _CACHE_TTL_SECONDS = 5.0
    _cache: dict[str, tuple[float, object]] = {}

    @classmethod
    def get(cls, key, default=None, category=None):
        """
        Get a setting value by key.
        
        Args:
            key: Setting key to retrieve
            default: Default value if setting not found
            category: Optional category filter
            
        Returns:
            Setting value converted to appropriate type, or default if not found
        """
        from models import SystemSettings
        
        cache_key = f"{category}:{key}" if category else key
        now = time.monotonic()

        # Check memory cache first (respecting TTL)
        cached = cls._cache.get(cache_key)
        if cached is not None and cached[0] > now:
            return cached[1]
        
        # Query database
        query = SystemSettings.query.filter_by(key=key)
        if category:
            query = query.filter_by(category=category)
        
        setting = query.first()
        if setting:
            value = setting.get_typed_value()
            cls._cache[cache_key] = (now + cls._CACHE_TTL_SECONDS, value)
            return value
        
        return default
    
    @classmethod
    def set(cls, key, value, value_type='string', category='general', description=None, is_editable=True):
        """
        Set or update a setting value.
        
        Args:
            key: Setting key
            value: Value to set
            value_type: Type of value (string, int, float, bool, json)
            category: Setting category
            description: Human-readable description
            is_editable: Whether setting can be edited via UI
            
        Returns:
            SystemSettings instance
        """
        from models import SystemSettings, db
        
        setting = SystemSettings.query.filter_by(key=key).first()
        if setting:
            setting.set_typed_value(value)
            setting.updated_at = datetime.utcnow()
            if description:
                setting.description = description
        else:
            setting = SystemSettings(
                key=key,
                value_type=value_type,
                category=category,
                description=description,
                is_editable=is_editable
            )
            setting.set_typed_value(value)
            db.session.add(setting)
        
        db.session.flush()

        # Clear cache for this key
        cache_key = f"{category}:{key}" if category else key
        cls._cache.pop(cache_key, None)

        return setting
    
    @classmethod
    def get_category(cls, category):
        """
        Get all settings in a category.
        
        Args:
            category: Category name
            
        Returns:
            Dictionary of key:value pairs
        """
        from models import SystemSettings
        
        settings = SystemSettings.query.filter_by(category=category).all()
        return {s.key: s.get_typed_value() for s in settings}
    
    @classmethod
    def get_all(cls, include_non_editable=True):
        """
        Get all settings, optionally filtered by editability.
        
        Args:
            include_non_editable: Whether to include non-editable settings
            
        Returns:
            Dictionary of settings grouped by category
        """
        from models import SystemSettings
        
        query = SystemSettings.query
        if not include_non_editable:
            query = query.filter_by(is_editable=True)
        
        settings = query.all()
        
        grouped = {}
        for setting in settings:
            if setting.category not in grouped:
                grouped[setting.category] = {}
            grouped[setting.category][setting.key] = setting.get_typed_value()
        
        return grouped
    
    @classmethod
    def clear_cache(cls):
        """Clear the settings cache."""
        cls._cache.clear()
        if current_app:
            current_app.logger.info("Settings cache cleared")
    
    @classmethod
    def get_setting_object(cls, key, category=None):
        """
        Get the full SystemSettings object (not just the value).
        
        Args:
            key: Setting key
            category: Optional category filter
            
        Returns:
            SystemSettings instance or None
        """
        from models import SystemSettings
        
        query = SystemSettings.query.filter_by(key=key)
        if category:
            query = query.filter_by(category=category)
        
        return query.first()
    
    @classmethod
    def bulk_set(cls, settings_dict, category=None):
        """
        Set multiple settings at once.
        
        Args:
            settings_dict: Dictionary of {key: value} pairs
            category: Optional category to apply to all settings
            
        Returns:
            Number of settings created/updated
        """
        from models import SystemSettings, db
        
        count = 0
        for key, value in settings_dict.items():
            # Try to find existing setting to preserve type and category
            existing = SystemSettings.query.filter_by(key=key).first()
            if existing:
                existing.set_typed_value(value)
                existing.updated_at = datetime.utcnow()
            else:
                # Infer type from value
                if isinstance(value, bool):
                    value_type = 'bool'
                elif isinstance(value, int):
                    value_type = 'int'
                elif isinstance(value, float):
                    value_type = 'float'
                elif isinstance(value, (list, dict)):
                    value_type = 'json'
                else:
                    value_type = 'string'
                
                setting = SystemSettings(
                    key=key,
                    value_type=value_type,
                    category=category or 'general'
                )
                setting.set_typed_value(value)
                db.session.add(setting)
            
            count += 1
        
        db.session.flush()
        cls.clear_cache()

        return count


def get_app_timezone() -> ZoneInfo:
    """Return the brokerage's configured display timezone (System Settings → system.timezone)."""
    tz_name = SettingsService.get('system.timezone', default='America/Toronto', category='system')
    try:
        return ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo('America/Toronto')


def app_now() -> datetime:
    """Current time, timezone-aware, in the app's configured display timezone.

    Use for human-facing dates/timestamps (generated documents, emails) — not for
    DB storage, which stays naive UTC (datetime.utcnow()) throughout the app.
    """
    return datetime.now(get_app_timezone())
