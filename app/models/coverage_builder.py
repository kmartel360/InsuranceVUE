"""Coverage Builder Rewrite models."""

from sqlalchemy import CheckConstraint

from app.db import utc_now
from app.extensions import db

from .base import VersionedMixin


class CoverageBuilderRewriteComponent(VersionedMixin, db.Model):
    """Isolated draft components for the Coverage Builder Rewrite."""
    __tablename__ = "coverage_builder_rewrite_components"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    definition = db.Column(db.JSON, nullable=False)
    published_version = db.Column(db.Integer, nullable=False, default=0)
    created_by = db.Column(db.String(256), nullable=False)
    updated_by = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utc_now, onupdate=utc_now
    )


class CoverageBuilderRewriteVersion(db.Model):
    """Immutable published definition snapshot for the Coverage Builder Rewrite."""
    __tablename__ = "coverage_builder_rewrite_versions"
    __table_args__ = (
        db.UniqueConstraint(
            "component_id", "number", name="uq_coverage_builder_rewrite_versions_component_number"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    component_id = db.Column(
        db.Integer,
        db.ForeignKey("coverage_builder_rewrite_components.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    number = db.Column(db.Integer, nullable=False)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    definition = db.Column(db.JSON, nullable=False)
    published_by = db.Column(db.String(256), nullable=False)
    published_at = db.Column(db.DateTime, nullable=False, default=utc_now)


class CoverageBuilderRewritePage(VersionedMixin, db.Model):
    """Isolated draft page: an ordered list of pinned published component versions."""
    __tablename__ = "coverage_builder_rewrite_pages"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('standard', 'specialty')",
            name="ck_coverage_builder_rewrite_pages_kind",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    kind = db.Column(db.String(20), nullable=False, default="standard")
    definition = db.Column(db.JSON, nullable=False)
    published_version = db.Column(db.Integer, nullable=False, default=0)
    created_by = db.Column(db.String(256), nullable=False)
    updated_by = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utc_now, onupdate=utc_now
    )


class CoverageBuilderRewritePageVersion(db.Model):
    """Immutable published page snapshot; pins component versions, never copies them."""
    __tablename__ = "coverage_builder_rewrite_page_versions"
    __table_args__ = (
        db.UniqueConstraint(
            "page_id", "number", name="uq_coverage_builder_rewrite_page_versions_page_number"
        ),
        CheckConstraint(
            "kind IN ('standard', 'specialty')",
            name="ck_coverage_builder_rewrite_page_versions_kind",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    page_id = db.Column(
        db.Integer,
        db.ForeignKey("coverage_builder_rewrite_pages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    number = db.Column(db.Integer, nullable=False)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    kind = db.Column(db.String(20), nullable=False)
    definition = db.Column(db.JSON, nullable=False)
    published_by = db.Column(db.String(256), nullable=False)
    published_at = db.Column(db.DateTime, nullable=False, default=utc_now)


class CoverageBuilderRewriteForm(VersionedMixin, db.Model):
    """Isolated draft form: ordered pinned pages, visibility rules and offered specialty pages."""
    __tablename__ = "coverage_builder_rewrite_forms"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    definition = db.Column(db.JSON, nullable=False)
    published_version = db.Column(db.Integer, nullable=False, default=0)
    created_by = db.Column(db.String(256), nullable=False)
    updated_by = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utc_now, onupdate=utc_now
    )


class CoverageBuilderRewriteFormVersion(db.Model):
    """Immutable published form snapshot; pins page versions, never copies them."""
    __tablename__ = "coverage_builder_rewrite_form_versions"
    __table_args__ = (
        db.UniqueConstraint(
            "form_id", "number", name="uq_coverage_builder_rewrite_form_versions_form_number"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    form_id = db.Column(
        db.Integer,
        db.ForeignKey("coverage_builder_rewrite_forms.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    number = db.Column(db.Integer, nullable=False)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    definition = db.Column(db.JSON, nullable=False)
    published_by = db.Column(db.String(256), nullable=False)
    published_at = db.Column(db.DateTime, nullable=False, default=utc_now)
