"""Shared SQLAlchemy model mixins (optimistic locking, reconciliation)."""

from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import CheckConstraint
from sqlalchemy.orm import backref as sa_backref, declared_attr, validates

from app.extensions import db


class VersionedMixin:
    """Adds an opaque `_version` counter for optimistic locking.

    ORM updates/deletes predicate on the loaded counter; changed rows advance
    it automatically. Counters are opaque, not a count of business commands.
    Bulk SQL writes bypass mapper versioning and need explicit command guards.

    Exposes it as a plain `version` property/setter so route and schema code
    never has to touch the underscored column name directly. Mix in via
    ``class Foo(VersionedMixin, db.Model):`` (mixin first so its column
    definition is picked up by the declarative metaclass).
    """
    _version = db.Column(db.Integer, default=1, nullable=False)

    @declared_attr
    def __mapper_args__(cls):
        return {"version_id_col": cls._version}

    @property
    def version(self):
        return self._version

    @version.setter
    def version(self, value):
        self._version = value


class ReconciliationMixin:
    """Manual statement reconciliation (Earnings month-detail checkmark) —
    attests a transaction was checked against the insurer's printed statement.

    Reusable in place of hand-copying the same 3-column pattern per model
    (previously duplicated, with 3 subtly different shapes, across PolicyEvent,
    BillingLedger, and InsurerStatement). Kept orthogonal to any `status` field
    on the host model — reconciliation is a separate manual checkmark, not a
    lifecycle state.
    """
    reconciled = db.Column(db.Boolean, nullable=False, default=False)
    reconciled_at = db.Column(db.DateTime, nullable=True)

    @declared_attr
    def reconciled_by(cls):
        return db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)

    @declared_attr
    def reconciled_by_rel(cls):
        return db.relationship('User', foreign_keys=[cls.reconciled_by])
