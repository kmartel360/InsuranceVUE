from flask import Blueprint

commercial_coverage_v2_bp = Blueprint("commercial_coverage_v2", __name__, url_prefix="/commercial-coverage-v2")

from . import coverage, locations, changes, mapping, specialty  # noqa: F401, E402
