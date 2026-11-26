"""Coverage templates, form components, and coverage-builder rewrite models."""

from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import CheckConstraint
from sqlalchemy.orm import backref as sa_backref, declared_attr, validates

from app.extensions import db
from .base import VersionedMixin


class FormComponent(db.Model):
    """
    Reusable form sections (granular building blocks within wizard steps).
    Renamed from SectionLibrary for clarity.
    """
    __tablename__ = "commapp_form_components"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(100), unique=True, nullable=False, index=True)
    name = db.Column(db.String(200), nullable=False)
    display_label = db.Column(db.String(200))  # label shown inside the application form
    category = db.Column(db.String(100), index=True)  # for grouping in the library
    description = db.Column(db.Text)
    section_type = db.Column(db.String(50), index=True)  # 'form', 'table', 'repeater', 'conditional'
    
    # Vue component reference
    vue_component_name = db.Column(db.String(200))
    
    # Field schema (defines data structure and validation)
    field_schema = db.Column(db.JSON, nullable=False)
    
    # Template placeholder mapping
    placeholder_map = db.Column(db.JSON)
    
    # Reusability tracking
    usage_count = db.Column(db.Integer, default=0)
    used_in_components = db.Column(db.JSON)  # List of component codes using this
    
    # UI configuration
    icon = db.Column(db.String(50))
    default_props = db.Column(db.JSON)
    
    # Status
    is_active = db.Column(db.Boolean, default=True, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f"<FormComponent {self.id} '{self.code}' ({self.section_type})>"


class TemplateSection(db.Model):
    """
    A section (tab) within a CoverageTemplate, composed of form components.
    Previously named WizardStep/ApplicationComponent.
    """
    __tablename__ = "template_sections"
    
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(100), unique=True, nullable=False, index=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    category = db.Column(db.String(100), index=True)  # 'core', 'coverage', 'exposure'
    
    # Section composition (sections are linked via component_sections table)
    
    # Template placeholder mapping (aggregate of all sections)
    placeholder_map = db.Column(db.JSON)
    
    # Dependencies
    depends_on_components = db.Column(db.JSON)  # List of component codes that must come first
    
    # UI
    icon = db.Column(db.String(50))
    order_priority = db.Column(db.Integer, default=100)

    # If True, this step is an optional "specialty" tab (e.g. Roofing, Automotive Shop)
    # that is not part of any CoverageTemplate's default section_config — it is instead
    # offered via the "Insert Specialty Step" picker on the Commercial Coverage v2 page.
    is_specialty = db.Column(db.Boolean, default=False, nullable=False, index=True)

    # Status
    is_active = db.Column(db.Boolean, default=True, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    form_components = db.relationship(
        "FormComponent",
        secondary="template_section_components",
        backref="wizard_steps",
        overlaps="step_links,wizard_step,form_component,step_links"
    )
    
    # Direct access to the association objects (links)
    step_links = db.relationship(
        "TemplateSectionComponents",
        backref=db.backref("wizard_step", overlaps="form_components,wizard_steps"),
        cascade="all, delete-orphan",
        order_by="TemplateSectionComponents.order_position",
        overlaps="form_components,wizard_steps"
    )
    
    def __repr__(self):
        return f"<TemplateSection {self.id} '{self.code}'>"


class TemplateSectionComponents(db.Model):
    """
    Junction table linking template sections to their form component building blocks.
    Previously named StepComponents/ComponentSection.
    """
    __tablename__ = "template_section_components"
    
    id = db.Column(db.Integer, primary_key=True)
    wizard_step_id = db.Column(db.Integer, db.ForeignKey("template_sections.id", ondelete="CASCADE"), nullable=False, index=True)
    form_component_id = db.Column(db.Integer, db.ForeignKey("commapp_form_components.id"), nullable=False, index=True)
    
    # Configuration
    order_position = db.Column(db.Integer, default=0)
    is_required = db.Column(db.Boolean, default=False)
    conditional_logic = db.Column(db.JSON)  # Show section if condition met

    # Explicit relationships for Marshmallow Nested fields
    form_component = db.relationship(
        "FormComponent",
        backref=db.backref("step_links", cascade="all, delete-orphan", overlaps="form_components,wizard_steps"),
        overlaps="form_components,wizard_steps"
    )
    
    # Unique constraint
    __table_args__ = (
        db.UniqueConstraint('wizard_step_id', 'form_component_id', name='_step_component_uc'),
    )
    
    def __repr__(self):
        return f"<TemplateSectionComponents wizard_step={self.wizard_step_id} form_component={self.form_component_id}>"


class CoverageTemplate(db.Model):
    """
    A hand-built, admin-controlled coverage page template for a line of business.
    Defines the set of TemplateSections (tabs) rendered on the Coverage page.
    Previously named ApplicationType.
    """
    __tablename__ = "coverage_templates"
    
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(100), unique=True, nullable=False, index=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    
    # Template reference
    template_id = db.Column(db.Integer, db.ForeignKey("commapp_document_templates.id"), nullable=True)
    
# Section configuration
    enabled_components = db.Column(db.JSON, nullable=False)  # List of FormComponent IDs, enabled order
    required_components = db.Column(db.JSON)  # TemplateSection IDs that must be completed
    optional_components = db.Column(db.JSON)  # TemplateSection IDs that can be skipped

    # Coverage configuration
    available_coverages = db.Column(db.JSON)  # List of coverage codes
    default_coverages = db.Column(db.JSON)  # Pre-selected coverages
    
    # UI configuration
    step_order = db.Column(db.JSON)  # Custom section ordering
    section_config = db.Column(db.JSON)  # {"steps": [{"step_id": int, "name": str, "components": [int]}]} — per-section FormComponent selection
    category = db.Column(db.String(100), nullable=True, index=True)

    # If True, this is the default CoverageTemplate used for policies whose
    # LineOfBusiness.name matches `category` (or the global fallback default
    # when `category` is None). Enforced unique-per-category in the API layer.
    is_default = db.Column(db.Boolean, default=False, nullable=False, index=True)

    # Status
    is_active = db.Column(db.Boolean, default=True, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    template = db.relationship("CommAppDocumentTemplate", backref="coverage_templates")
    
    def __repr__(self):
        return f"<CoverageTemplate {self.id} '{self.code}'>"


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
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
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
    published_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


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
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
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
    published_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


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
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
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
    published_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
