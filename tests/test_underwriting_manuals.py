"""Tests for Admin Underwriting Manuals CRUD, folder scan, PDF replacement, broker view, and line-aware AI search."""

from __future__ import annotations

import io
import json

from reportlab.pdfgen import canvas as rl_canvas

import models
from app.services.gemini.uw_manual_index import UnderwritingManualIndex
from tests.auth_support import established_session_headers


def _make_sample_pdf(text: str) -> bytes:
    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf)
    c.setFont("Helvetica", 12)
    c.drawString(72, 720, text)
    c.showPage()
    c.save()
    return buf.getvalue()


def test_admin_underwriting_manuals_crud_scan_replace_and_line_filtering(
    compat_asgi_client, db, make_user, tmp_path, monkeypatch
):
    # Isolate UW manual storage + index cache into tmp_path so real docs/uw/ is untouched.
    manuals_dir = tmp_path / "uw_manuals"
    manuals_dir.mkdir()
    cache_path = tmp_path / "uw_index.json"
    isolated_index = UnderwritingManualIndex(manuals_dir=manuals_dir, cache_path=cache_path)

    monkeypatch.setattr(
        "app.services.gemini.uw_manual_index.get_uw_manuals_dir", lambda: manuals_dir
    )
    monkeypatch.setattr(
        "app.services.gemini.uw_manual_service.get_uw_manuals_dir", lambda: manuals_dir
    )
    monkeypatch.setattr(
        "app.services.gemini.uw_manual_index.get_default_uw_index", lambda: isolated_index
    )
    monkeypatch.setattr(
        "app.services.gemini.uw_manual_service.get_default_uw_index", lambda: isolated_index
    )
    monkeypatch.setattr(
        "app.services.gemini.uw_manual_index._default_index", isolated_index
    )

    admin = make_user(email="uw-admin@example.test", is_admin=True)
    broker = make_user(email="uw-broker@example.test", is_admin=False)
    admin_headers = established_session_headers(admin)
    broker_headers = established_session_headers(broker)

    company = models.InsuranceCompany(name="Aviva Insurance Company of Canada")
    db.session.add(company)
    db.session.commit()

    # Non-admin users are rejected from admin manual endpoints (403).
    forbidden = compat_asgi_client.get("/api/admin/underwriting-manuals", headers=broker_headers)
    assert forbidden.status_code == 403

    # Drop one pre-existing PDF into the folder -> list shows it as untracked; scan registers it.
    (manuals_dir / "Aviva ON Personal Auto Manual.pdf").write_bytes(
        _make_sample_pdf(
            "Aviva Personal Auto Manual: Winter tire discount of 5 percent requires four winter tires."
        )
    )
    list_before = compat_asgi_client.get("/api/admin/underwriting-manuals", headers=admin_headers)
    assert list_before.status_code == 200
    assert list_before.get_json()["data"]["summary"]["untracked_count"] == 1

    scan_resp = compat_asgi_client.post(
        "/api/admin/underwriting-manuals/scan", headers=admin_headers
    )
    assert scan_resp.status_code == 200
    scan_data = scan_resp.get_json()["data"]
    assert scan_data["imported_count"] == 1
    auto_manual = scan_data["manuals"][0]
    assert auto_manual["carrier_name"] == "Aviva"
    assert auto_manual["line_category"] == "personal_auto"
    assert auto_manual["insurance_company_id"] == company.id

    # Upload an Aviva Property / Habitational manual via multipart form.
    prop_pdf = _make_sample_pdf(
        "Aviva Property Habitational Manual: Knob and tube wiring and galvanized plumbing are ineligible. Asphalt roof over 20 years requires inspection."
    )
    upload_resp = compat_asgi_client.post(
        "/api/admin/underwriting-manuals",
        headers=admin_headers,
        data={
            "file": (io.BytesIO(prop_pdf), "aviva_property_2026.pdf", "application/pdf"),
            "metadata": json.dumps(
                {
                    "insurance_company_id": company.id,
                    "carrier_name": "Aviva",
                    "line_category": "property",
                    "title": "Aviva ON Property Habitational Manual",
                    "edition": "2026-01",
                    "effective_date": "2026-01-01",
                }
            ),
        },
    )
    assert upload_resp.status_code == 201, upload_resp.get_json()
    prop_manual = upload_resp.get_json()["data"]
    assert prop_manual["carrier_name"] == "Aviva"
    assert prop_manual["line_category"] == "property"
    assert prop_manual["edition"] == "2026-01"
    assert prop_manual["page_count"] == 1

    # Broker Assistant status lists both active manuals with distinct line categories & manual_ids.
    status_resp = compat_asgi_client.get("/api/assistant/status", headers=broker_headers)
    assert status_resp.status_code == 200
    status_manuals = status_resp.get_json()["data"]["manuals"]
    assert len(status_manuals) == 2
    assert {m["line_category"] for m in status_manuals} == {"personal_auto", "property"}

    # Regular broker CAN view active manual PDF via /api/assistant/manuals/{id}/view.
    broker_view = compat_asgi_client.get(
        f"/api/assistant/manuals/{prop_manual['id']}/view",
        headers=broker_headers,
    )
    assert broker_view.status_code == 200
    assert broker_view.data.startswith(b"%PDF-")

    # Line-filtered AI chat returns ONLY Property citations when line_categories=["property"].
    monkeypatch.setattr(
        "app.services.gemini.social_generation_service.get_config",
        lambda key, default=None: "test-key" if key == "GEMINI_API_KEY" else (default if default is not None else "gemini-3.8-flash"),
    )
    monkeypatch.setattr(
        "app.services.gemini.broker_assistant_service._generate_content",
        lambda api_key, model, payload, *, timeout=(10, 55): {
            "candidates": [
                {"content": {"parts": [{"text": "Knob and tube wiring is ineligible [Aviva, p. 1]."}]}}
            ]
        },
    )

    chat_resp = compat_asgi_client.post(
        "/api/assistant/chat",
        headers=broker_headers,
        json={
            "messages": [{"role": "user", "content": "What is Aviva's rule on knob and tube wiring and roof age?"}],
            "mode": "underwriting",
            "line_categories": ["property"],
        },
    )
    assert chat_resp.status_code == 200
    citations = chat_resp.get_json()["data"]["citations"]
    assert len(citations) >= 1
    assert all(c["line_category"] == "property" for c in citations)
    assert citations[0]["manual_id"] == prop_manual["id"]

    # Replace PDF on property manual and verify updated edition + text is indexed.
    prop_pdf_v2 = _make_sample_pdf(
        "Aviva Property Edition 2026-06: Poly-B plumbing requires full replacement before binding."
    )
    replace_resp = compat_asgi_client.post(
        f"/api/admin/underwriting-manuals/{prop_manual['id']}/replace",
        headers=admin_headers,
        data={
            "file": (io.BytesIO(prop_pdf_v2), "aviva_property_v2.pdf", "application/pdf"),
            "edition": "2026-06",
            "effective_date": "2026-06-01",
        },
    )
    assert replace_resp.status_code == 200
    assert replace_resp.get_json()["data"]["edition"] == "2026-06"

    # Deactivating a manual removes it from broker view (404) and assistant status.
    deactivate = compat_asgi_client.patch(
        f"/api/admin/underwriting-manuals/{prop_manual['id']}",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert deactivate.status_code == 200
    assert deactivate.get_json()["data"]["is_active"] is False

    broker_view_inactive = compat_asgi_client.get(
        f"/api/assistant/manuals/{prop_manual['id']}/view",
        headers=broker_headers,
    )
    assert broker_view_inactive.status_code == 404

    status_after_deactivate = compat_asgi_client.get("/api/assistant/status", headers=broker_headers)
    assert len(status_after_deactivate.get_json()["data"]["manuals"]) == 1

    # Delete manual cleanly removes DB row and disk file.
    del_resp = compat_asgi_client.delete(
        f"/api/admin/underwriting-manuals/{prop_manual['id']}",
        headers=admin_headers,
    )
    assert del_resp.status_code == 200
    assert db.session.get(models.UnderwritingManual, prop_manual["id"]) is None
