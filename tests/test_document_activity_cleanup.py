"""Tests for DocumentService.delete_document activity cleanup and orphan cleanup script."""

from __future__ import annotations

from datetime import date, datetime

import sqlalchemy as sa

import models
from app.utils.documents.document_service import DocumentService
from scripts.cleanup_orphaned_document_activities import cleanup_orphaned_document_activities


def _make_account_and_category(db):
    account = models.Account(customer_code="990001", name="Cleanup Test Account")
    category = models.DocumentCategory(
        name="CLEANUP_TEST_CAT",
        category_type="client_document",
        is_active=True,
    )
    db.session.add_all([account, category])
    db.session.flush()
    return account, category


def _make_document(db, account, category, filename="sample.pdf"):
    doc = models.Document(
        client_customer_code=account.customer_code,
        document_category_id=category.id,
        document_type="client",
        filename=filename,
        stored_filename=filename,
        file_path=f"instance/nonexistent_{filename}",
        file_size=128,
        mime_type="application/pdf",
    )
    db.session.add(doc)
    db.session.flush()
    return doc


def test_delete_document_removes_only_safe_system_doc_activities(app, db):
    with app.app_context():
        account, category = _make_account_and_category(db)
        doc = _make_document(db, account, category, "policy_packet.pdf")

        # Should BE DELETED when doc is deleted:
        del_uploaded = models.ClientActivity(
            activity_type="document_uploaded",
            source="system",
            status="closed",
            title="Document Uploaded: policy_packet.pdf",
            description="Document Uploaded",
            notes="",
            client_customer_code=account.customer_code,
            related_document_id=doc.id,
        )
        del_generated = models.ClientActivity(
            activity_type="document_generated",
            source="system",
            status="closed",
            title="Document Generated: Liability Slip",
            description="Liability Slip",
            notes=None,
            client_customer_code=account.customer_code,
            related_document_id=doc.id,
        )

        # Should BE KEPT (with related_document_id set to NULL):
        keep_email = models.ClientActivity(
            activity_type="email_sent",
            source="system",
            status="closed",
            title="Email: Policy docs",
            client_customer_code=account.customer_code,
            related_document_id=doc.id,
        )
        keep_cert = models.ClientActivity(
            activity_type="certificate_issued",
            source="system",
            status="closed",
            title="Certificate Issued",
            client_customer_code=account.customer_code,
            related_document_id=doc.id,
        )
        keep_manual = models.ClientActivity(
            activity_type="document_uploaded",
            source="manual",
            status="closed",
            title="Manual upload record",
            client_customer_code=account.customer_code,
            related_document_id=doc.id,
        )
        keep_open = models.ClientActivity(
            activity_type="document_uploaded",
            source="system",
            status="open",
            title="Open doc review",
            client_customer_code=account.customer_code,
            related_document_id=doc.id,
        )
        keep_fup = models.ClientActivity(
            activity_type="document_uploaded",
            source="system",
            status="closed",
            follow_up_date=date(2026, 12, 15),
            title="Follow-up doc",
            client_customer_code=account.customer_code,
            related_document_id=doc.id,
        )
        keep_noted = models.ClientActivity(
            activity_type="document_generated",
            source="system",
            status="closed",
            notes="Client confirmed signed copy",
            title="Noted doc",
            client_customer_code=account.customer_code,
            related_document_id=doc.id,
        )
        keep_email_logged = models.ClientActivity(
            activity_type="document_generated",
            source="system",
            status="closed",
            title="Doc attached to email log",
            client_customer_code=account.customer_code,
            related_document_id=doc.id,
        )
        db.session.add_all(
            [
                del_uploaded,
                del_generated,
                keep_email,
                keep_cert,
                keep_manual,
                keep_open,
                keep_fup,
                keep_noted,
                keep_email_logged,
            ]
        )
        db.session.flush()

        email_log = models.EmailLog(
            customer_code=account.customer_code,
            activity_id=keep_email_logged.id,
            to_email="client@example.com",
            subject="Attached document",
            body_text="See attached.",
        )
        db.session.add(email_log)
        db.session.commit()

        deleted_ids = {del_uploaded.id, del_generated.id}
        kept_ids = {
            keep_email.id,
            keep_cert.id,
            keep_manual.id,
            keep_open.id,
            keep_fup.id,
            keep_noted.id,
            keep_email_logged.id,
        }

        DocumentService.delete_document(doc.id, session=db.session)

        remaining = {
            row.id: row
            for row in db.session.execute(
                sa.select(models.ClientActivity).where(
                    models.ClientActivity.client_customer_code == account.customer_code
                )
            )
            .scalars()
            .all()
        }

        assert deleted_ids.isdisjoint(remaining.keys())
        assert set(remaining.keys()) == kept_ids
        for kept in remaining.values():
            assert kept.related_document_id is None


def test_cleanup_orphaned_document_activities_script_guards_and_before_filter(app, db):
    with app.app_context():
        account, category = _make_account_and_category(db)
        live_doc = _make_document(db, account, category, "live.pdf")

        orphan_old_gen = models.ClientActivity(
            activity_type="document_generated",
            source="system",
            status="closed",
            title="Document Generated: Old Slip",
            related_document_id=None,
            client_customer_code=account.customer_code,
            created_at=datetime(2026, 3, 1, 10, 0, 0),
        )
        orphan_new_upl = models.ClientActivity(
            activity_type="document_uploaded",
            source="system",
            status="closed",
            title="Document Uploaded: recent.pdf",
            related_document_id=None,
            client_customer_code=account.customer_code,
            created_at=datetime(2026, 11, 20, 10, 0, 0),
        )
        linked_gen = models.ClientActivity(
            activity_type="document_generated",
            source="system",
            status="closed",
            title="Document Generated: Live Doc",
            related_document_id=live_doc.id,
            client_customer_code=account.customer_code,
            created_at=datetime(2026, 3, 1, 10, 0, 0),
        )
        renewal = models.ClientActivity(
            activity_type="policy_renewal",
            source="system",
            status="closed",
            title="Policy Renewed",
            related_document_id=None,
            client_customer_code=account.customer_code,
            created_at=datetime(2026, 3, 1, 10, 0, 0),
        )
        change = models.ClientActivity(
            activity_type="policy_change",
            source="system",
            status="closed",
            title="Policy Changed",
            related_document_id=None,
            client_customer_code=account.customer_code,
            created_at=datetime(2026, 3, 1, 10, 0, 0),
        )
        open_orphan = models.ClientActivity(
            activity_type="document_uploaded",
            source="system",
            status="open",
            title="Document Uploaded: still open",
            related_document_id=None,
            client_customer_code=account.customer_code,
            created_at=datetime(2026, 3, 1, 10, 0, 0),
        )
        noted_orphan = models.ClientActivity(
            activity_type="document_generated",
            source="system",
            status="closed",
            notes="Important broker note",
            title="Document Generated: noted",
            related_document_id=None,
            client_customer_code=account.customer_code,
            created_at=datetime(2026, 3, 1, 10, 0, 0),
        )
        db.session.add_all(
            [
                orphan_old_gen,
                orphan_new_upl,
                linked_gen,
                renewal,
                change,
                open_orphan,
                noted_orphan,
            ]
        )
        db.session.commit()
        old_id = orphan_old_gen.id
        new_id = orphan_new_upl.id
        protected_ids = (linked_gen.id, renewal.id, change.id, open_orphan.id, noted_orphan.id)

        # 1. Dry-run matches both orphans without deleting anything
        dry = cleanup_orphaned_document_activities(db.session, apply=False)
        assert dry["matched_count"] == 2
        assert dry["deleted_count"] == 0
        assert dry["skipped_by_guard"]["not_closed"] == 1
        assert dry["skipped_by_guard"]["has_notes"] == 1

        # 2. --before 2026-06-01 only deletes orphan_old_gen
        partial = cleanup_orphaned_document_activities(
            db.session, apply=True, before=date(2026, 6, 1)
        )
        db.session.commit()
        assert partial["deleted_count"] == 1
        assert db.session.get(models.ClientActivity, old_id) is None
        assert db.session.get(models.ClientActivity, new_id) is not None

        # 3. Full apply removes remaining orphan_new_upl and preserves all protected rows
        final = cleanup_orphaned_document_activities(db.session, apply=True)
        db.session.commit()
        assert final["deleted_count"] == 1
        assert db.session.get(models.ClientActivity, new_id) is None

        for protected_id in protected_ids:
            assert db.session.get(models.ClientActivity, protected_id) is not None

        # Confirm audit log entry recorded
        audit = db.session.execute(
            sa.select(models.AuditLog).where(
                models.AuditLog.operator == "cli:cleanup_orphaned_document_activities"
            )
        ).scalars().all()
        assert len(audit) == 2
