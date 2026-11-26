import importlib.util
import json
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
import sqlalchemy as sa

from app.utils.documents.template_service import TemplateService
from models import DocumentGenerationLog, DocumentTemplate

MAPPINGS = {
    "database_fields": [
        {"variable_name": "client_name", "source_table": "client", "source_field": "name"},
        {"variable_name": "policy_number", "source_table": "policy", "source_field": "policy_number"},
    ],
    "custom_fields": [
        {"name": "Bank Number", "field_type": "text"},
        {"name": "Name of Account Holder", "field_type": "text"},
    ],
}


def _template(db):
    template = DocumentTemplate(
        name="Pre-auth",
        template_filename="preauth.docx",
        template_path="preauth.docx",
        field_mappings=MAPPINGS,
    )
    db.session.add(template)
    db.session.flush()
    return template


def test_audit_snapshot_keeps_only_mapped_database_fields():
    template = DocumentTemplate(field_mappings=MAPPINGS)
    context = {
        "client_name": "Jane Doe",
        "policy_number": "P-1",
        "Bank Number": "001",
        "Name of Account Holder": "Jane Doe",
        "ad_hoc": "typed",
        "vehicles": [{"vin": "X"}],
    }

    snapshot = json.loads(TemplateService.audit_snapshot(template, context, {"ad_hoc": "typed"}))

    assert snapshot == {"client_name": "Jane Doe", "policy_number": "P-1"}


def test_audit_snapshot_excludes_typed_value_that_overrides_a_database_field():
    template = DocumentTemplate(field_mappings=MAPPINGS)
    context = {"client_name": "Typed Override", "policy_number": "P-1"}

    snapshot = json.loads(TemplateService.audit_snapshot(template, context, {"client_name": "Typed Override"}))

    assert snapshot == {"policy_number": "P-1"}


def test_scrub_migration_removes_typed_values_from_existing_logs(db):
    template = _template(db)
    ok = DocumentGenerationLog(
        template_id=template.id,
        generated_by="tester",
        success=True,
        field_values_snapshot=json.dumps({
            "client_name": "Jane Doe",
            "Bank Number": "001",
            "Name of Account Holder": "Jane Doe",
            "BranchTransit": "12345",
        }),
    )
    failed = DocumentGenerationLog(
        template_id=template.id,
        generated_by="tester",
        success=False,
        field_values_snapshot=json.dumps({"Bank Number": "001"}),
    )
    db.session.add_all([ok, failed])
    db.session.flush()

    path = Path(__file__).resolve().parents[1] / "migrations/versions/scrub_generation_log_inputs_001.py"
    spec = importlib.util.spec_from_file_location("scrub_generation_log_migration", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    connection = db.session.connection()
    with Operations.context(MigrationContext.configure(connection)):
        module.upgrade()

    rows = dict(connection.execute(
        sa.text("SELECT id, field_values_snapshot FROM document_generation_log WHERE id IN (:a, :b)"),
        {"a": ok.id, "b": failed.id},
    ).fetchall())
    assert json.loads(rows[ok.id]) == {"client_name": "Jane Doe"}
    assert rows[failed.id] is None


def test_scrub_backstop_drops_banking_keys_even_when_mapped():
    path = Path(__file__).resolve().parents[1] / "migrations/versions/scrub_generation_log_inputs_001.py"
    spec = importlib.util.spec_from_file_location("scrub_generation_log_migration_unit", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    mappings = {"database_fields": [{"variable_name": "bank_name"}, {"variable_name": "client_name"}]}

    result = module._scrub(json.dumps({"bank_name": "RBC", "client_name": "Jane"}), mappings)

    assert json.loads(result) == {"client_name": "Jane"}
    assert module._scrub("not json", mappings) is None
