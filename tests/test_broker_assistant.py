"""Tests for the Gemini Broker AI Assistant (UW manuals, PII redaction, RBAC, and routes)."""

from __future__ import annotations

import json
from datetime import date

import models
from app.services.gemini.broker_assistant_service import (
    build_redacted_page_context,
    scrub_pii_text,
)
from app.services.gemini.uw_manual_index import (
    UnderwritingManualIndex,
    detect_carriers_in_query,
    get_uw_manuals_dir,
)
from tests.auth_support import established_session_headers
from tests.factories import make_account, make_branch, make_rewrite_quote


def test_uw_manual_index_loads_all_ontario_manuals_including_encrypted_aviva(tmp_path):
    manuals_dir = get_uw_manuals_dir()
    index = UnderwritingManualIndex(
        manuals_dir=manuals_dir,
        cache_path=tmp_path / "uw_index.json",
    )

    manuals = index.list_manuals()
    carriers = {m.carrier for m in manuals}
    assert len(manuals) == 11
    assert {"Aviva", "CAA", "Echelon", "Economical", "Intact", "Jevco", "Pafco", "Pembridge", "SGI Canada", "Unica", "Wawanesa"} <= carriers

    aviva = next(m for m in manuals if m.carrier == "Aviva")
    assert aviva.page_count > 300

    # Disk cache should have been written and reloaded cleanly on a fresh instance.
    assert (tmp_path / "uw_index.json").is_file()
    reloaded = UnderwritingManualIndex(
        manuals_dir=manuals_dir,
        cache_path=tmp_path / "uw_index.json",
    )
    assert len(reloaded.list_manuals()) == 11

    # Cross-carrier query returns balanced hits with carrier, filename, page, excerpt.
    winter_hits = reloaded.search("winter tire discount requirements", top_k=6)
    assert len(winter_hits) >= 2
    assert all(h.page >= 1 and h.excerpt and h.carrier for h in winter_hits)
    assert len({h.carrier for h in winter_hits}) >= 2

    # Explicit carrier filter strictly restricts results.
    aviva_hits = reloaded.search("conviction minor major", carriers=["Aviva"], top_k=4)
    assert len(aviva_hits) >= 1
    assert all(h.carrier == "Aviva" for h in aviva_hits)


def test_detect_carriers_in_query():
    found = detect_carriers_in_query("Compare Intact and Economical on winter tires")
    assert set(found) == {"Intact", "Economical"}


def test_scrub_pii_text_masks_sensitive_patterns():
    raw = (
        "Email jane.doe@example.com or call 416-555-0199. "
        "DL D1234-56789-01234, VIN 1FTFW1E50NFA12345, Postal M5V 2T6."
    )
    scrubbed = scrub_pii_text(raw)
    assert "jane.doe@example.com" not in scrubbed
    assert "416-555-0199" not in scrubbed
    assert "D1234-56789-01234" not in scrubbed
    assert "1FTFW1E50NFA12345" not in scrubbed
    assert "M5V 2T6" not in scrubbed


def test_build_redacted_page_context_enforces_rbac_and_strips_pii(db, make_user):
    branch_a = make_branch(db, name="Branch A")
    branch_b = make_branch(db, name="Branch B")
    owner = make_user(
        email="owner@example.test",
        branch_id=branch_a.id,
        brokerage_id=branch_a.brokerage_id,
    )
    outsider = make_user(
        email="outsider@example.test",
        branch_id=branch_b.id,
        brokerage_id=branch_b.brokerage_id,
        can_view_all_clients=False,
    )

    account = make_account(
        db,
        branch_id=branch_a.id,
        brokerage_id=branch_a.brokerage_id,
        writing_user_id=owner.id,
        name="Secret Client Corp",
        address1="742 Evergreen Terrace",
        city="Milton",
        province="ON",
        postal_code="L9T 1A1",
        phones=[{"type": "mobile", "number": "905-555-8822"}],
        emails=[{"type": "primary", "email": "secret.client@example.com"}],
        notes="Call 905-555-8822 or email secret.client@example.com",
    )

    member = models.AccountMember(
        first_name="Alicia",
        last_name="PrivateName",
        dob=date(1988, 5, 14),
        phones=[{"type": "mobile", "number": "905-555-9999"}],
        emails=[{"type": "personal", "email": "alicia@example.com"}],
        is_primary=True,
    )
    db.session.add(member)
    db.session.flush()
    db.session.add(
        models.AccountMemberLink(
            customer_code=account.customer_code,
            member_id=member.id,
            member_type="insured",
            relationship="self",
            is_primary=True,
        )
    )

    quote = make_rewrite_quote(
        db,
        account,
        owner,
        policy_number="AUTO-998877",
        contract_data={
            "vehicles": [
                {
                    "vehicle_key": "v-1",
                    "year": 2024,
                    "make": "Honda",
                    "model": "CR-V",
                    "vin": "2HKRS4H7XRH123456",
                    "license_plate": "ABCD123",
                    "use": "commute",
                    "annual_km": 18000,
                }
            ],
            "drivers": [
                {
                    "driver_key": "d-1",
                    "first_name": "Alicia",
                    "last_name": "PrivateName",
                    "date_of_birth": "1988-05-14",
                    "licence_number": "P1234-56789-88514",
                    "licence_class": "G",
                    "years_licensed": 18,
                    "convictions": [{"type": "minor", "year": 2024}],
                }
            ],
        },
        policy_information={
            "prior_insurer": "Intact",
            "years_continuously_insured": 9,
            "bank_account_number": "00123456789",
        },
    )
    db.session.add(
        models.ClientActivity(
            activity_type="manual",
            title="Follow up on winter tire proof — call 905-555-7777",
            status="open",
            priority="high",
            client_customer_code=account.customer_code,
            follow_up_date=date(2026, 12, 1),
        )
    )
    db.session.commit()

    # Out-of-scope agent must get None (fail closed).
    denied_ctx, denied_meta, denied_insurer = build_redacted_page_context(
        db.session,
        outsider,
        customer_code=account.customer_code,
        quote_id=quote.id,
    )
    assert denied_ctx is None
    assert denied_meta is None
    assert denied_insurer is None

    # In-scope owner gets underwriting details with zero PII or commission splits.
    ctx, meta, active_insurer = build_redacted_page_context(
        db.session,
        owner,
        customer_code=account.customer_code,
        quote_id=quote.id,
        route_name="policy-rewrite-auto-detail",
        route_path=f"/accounts/{account.customer_code}/policy-rewrite/auto-quotes/{quote.id}",
    )
    assert ctx is not None
    assert meta is not None
    assert meta["customer_code"] == account.customer_code
    assert meta["quote_id"] == quote.id
    assert meta["pii_redacted"] is True
    assert active_insurer is not None

    serialized = json.dumps(ctx)
    # Safe underwriting info IS preserved:
    assert "Milton" in serialized
    assert "Honda" in serialized
    assert "CR-V" in serialized
    assert "age_years" in serialized
    assert "years_licensed" in serialized
    assert "Intact" in serialized
    assert "winter tire proof" in serialized

    # Sensitive PII & internal financials MUST NEVER appear:
    for forbidden in (
        "Secret Client Corp",
        "Alicia",
        "PrivateName",
        "742 Evergreen Terrace",
        "L9T 1A1",
        "905-555-8822",
        "905-555-9999",
        "905-555-7777",
        "secret.client@example.com",
        "alicia@example.com",
        "1988-05-14",
        "P1234-56789-88514",
        "2HKRS4H7XRH123456",
        "ABCD123",
        "00123456789",
        "brokerage_amount",
        "agent_amount",
        "insurer_rate",
    ):
        assert forbidden not in serialized, f"Forbidden PII/financial value leaked: {forbidden}"


def test_assistant_routes_auth_status_and_chat(
    compat_asgi_client, commissioned, monkeypatch
):
    quote, _writer, _operator, headers = commissioned

    # Unauthenticated requests are rejected.
    unauth = compat_asgi_client.get("/api/assistant/status")
    assert unauth.status_code == 401

    # Missing Gemini key: status shows configured=False, chat returns clean 400.
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(
        "app.services.gemini.social_generation_service.get_config",
        lambda key, default=None: "" if key == "GEMINI_API_KEY" else (default if default is not None else "gemini-3.8-flash"),
    )

    status_resp = compat_asgi_client.get("/api/assistant/status", headers=headers)
    assert status_resp.status_code == 200
    status_data = status_resp.get_json()["data"]
    assert status_data["configured"] is False
    assert status_data["key_source"] == "none"
    assert len(status_data["manuals"]) == 11

    missing_key_chat = compat_asgi_client.post(
        "/api/assistant/chat",
        headers=headers,
        json={"messages": [{"role": "user", "content": "What is Intact's winter tire rule?"}]},
    )
    assert missing_key_chat.status_code == 400
    assert "Account Settings" in missing_key_chat.get_json()["message"]

    # With server GEMINI_API_KEY + mocked Gemini HTTP response: returns reply + citations + page context.
    monkeypatch.setattr(
        "app.services.gemini.social_generation_service.get_config",
        lambda key, default=None: "test-gemini-key" if key == "GEMINI_API_KEY" else (default if default is not None else "gemini-3.8-flash"),
    )

    captured_payload: dict = {}

    def _fake_generate(api_key, model, payload, *, timeout=(10, 55)):
        captured_payload["api_key"] = api_key
        captured_payload["model"] = model
        captured_payload["payload"] = payload
        return {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "text": "Intact offers a winter tire discount when 4 winter tires are installed [Intact, p. 12]."
                            }
                        ]
                    }
                }
            ],
            "usageMetadata": {
                "promptTokenCount": 512,
                "candidatesTokenCount": 36,
                "totalTokenCount": 548,
            },
        }

    monkeypatch.setattr(
        "app.services.gemini.broker_assistant_service._generate_content",
        _fake_generate,
    )

    chat_resp = compat_asgi_client.post(
        "/api/assistant/chat",
        headers=headers,
        json={
            "messages": [
                {
                    "role": "user",
                    "content": "What is Intact's winter tire discount rule for this policy?",
                }
            ],
            "mode": "auto",
            "include_page_context": True,
            "page_context": {
                "route_name": "policy-rewrite-auto-detail",
                "route_path": f"/accounts/{quote.client_customer_code}/policy-rewrite/auto-quotes/{quote.id}",
                "customer_code": quote.client_customer_code,
                "quote_id": quote.id,
            },
        },
    )
    assert chat_resp.status_code == 200
    data = chat_resp.get_json()["data"]
    assert "winter tire discount" in data["reply"]
    assert data["key_source"] == "server"
    assert data["manuals_searched"] is True
    assert len(data["citations"]) >= 1
    assert all(c["carrier"] == "Intact" for c in data["citations"])
    assert data["page_context_used"]["customer_code"] == quote.client_customer_code
    assert data["page_context_used"]["quote_id"] == quote.id
    assert data["page_context_used"]["pii_redacted"] is True
    assert data["usage"]["total_tokens"] == 548

    # Verify prompt sent to Gemini included both the redacted page context and UW excerpts.
    prompt_sent = captured_payload["payload"]["contents"][-1]["parts"][0]["text"]
    assert "ACTIVE PAGE CONTEXT" in prompt_sent
    assert "ONTARIO UNDERWRITING MANUAL EXCERPTS" in prompt_sent
