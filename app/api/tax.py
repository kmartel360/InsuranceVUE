"""DEPRECATED(modernization): Unregistered from ``app/api/__init__.py`` and replaced
by ``app/routers/finance.py`` + ``app/schemas/finance.py`` (Track D). Retained
temporarily for historical reference until final Flask removal.
"""
from flask import jsonify
from . import api_bp
import models


@api_bp.route('/tax-categories', methods=['GET'])
def get_tax_categories():
    """
    Get all active tax categories
    
    Returns a list of tax categories for budget classification.
    """
    tax_categories = models.TaxCategory.query.filter_by(is_active=True).order_by(
        models.TaxCategory.display_order,
        models.TaxCategory.label
    ).all()
    
    return jsonify([{
        'title': tc.label,
        'value': tc.id  # Return ID instead of value string
    } for tc in tax_categories])
