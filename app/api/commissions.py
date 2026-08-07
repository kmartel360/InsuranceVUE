"""
Commission System API — aggregator

Registers the three commission sub-modules onto commissions_bp:
  - commission_structures    → /api/commissions/structures/*
  - commission_agreements    → /api/commissions/agreements/*
  - commission_calculations  → /api/commissions/calculate|recalculate|calculations/*
"""
from flask import Blueprint
from .utils import register_error_handlers

commissions_bp = Blueprint('commissions', __name__, url_prefix='/commissions')
register_error_handlers(commissions_bp)

from .commission_structures import commission_structures_bp
from .commission_agreements import commission_agreements_bp
from .commission_calculations import commission_calculations_bp

commissions_bp.register_blueprint(commission_structures_bp)
commissions_bp.register_blueprint(commission_agreements_bp)
commissions_bp.register_blueprint(commission_calculations_bp)
