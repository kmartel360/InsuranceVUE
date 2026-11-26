"""Backwards-compatible re-export barrel for all SQLAlchemy models.

Models now live in domain modules under ``app/models/``. Existing imports
such as ``import models`` or ``from models import Account, db`` remain
fully supported.
"""

from app.models import *  # noqa: F401, F403
from app.models import __all__  # noqa: F401
