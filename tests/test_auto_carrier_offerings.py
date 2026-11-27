"""Integration tests for Per-Insurer Ontario Auto Offerings Matrix API & presets."""

from __future__ import annotations

import models
from app.services.auth.auth_service import generate_access_token
from app.services.catalog.auto_offerings_presets import CARRIER_PRESETS_BY_NAME
from app.utils.core.password import hash_password


def _bearer(user: models.User) -> dict[str, str]:
    return {"Authorization": f"Bearer {generate_access_token(user)}"}


def test_auto_offerings_catalogue_and_default_unconfigured_profile(
    asgi_client, db, auth_headers,
):
    cat_resp = asgi_client.get("/api/auto-offerings/catalogue", headers=auth_headers)
    assert cat_resp.status_code == 200, cat_resp.text
    cat = cat_resp.json()["data"]
    assert cat["jurisdiction"] == "ON"
    assert cat["product"] == "private_passenger_auto"
    codes = {d["code"] for d in cat["definitions"]}
    assert {"tpl", "dcpd", "all_perils", "loss_of_use", "opcf27", "opcf_43", "opcf_43a", "opcf_5", "opcf_49"} <= codes
    assert "PAK6" in cat["pak_codes"]

    company = models.InsuranceCompany(name="Custom Mutual")
    db.session.add(company)
    db.session.commit()

    prof_resp = asgi_client.get(
        f"/api/insurance-companies/{company.id}/auto-offerings",
        headers=auth_headers,
    )
    assert prof_resp.status_code == 200, prof_resp.text
    prof = prof_resp.json()["data"]
    assert prof["insurance_company_id"] == company.id
    assert prof["is_configured"] is False
    assert prof["has_preset"] is False
    assert prof["bundles"] == []
    assert all(item["availability"] == "unverified" for item in prof["offerings"])


def test_auto_offerings_rbac_upsert_validation_and_audit(
    asgi_client, db, auth_headers, admin_headers,
):
    company = models.InsuranceCompany(name="Economical Insurance")
    db.session.add(company)
    db.session.commit()

    # Standard broker without insurers.manage cannot write or apply preset
    assert (
        asgi_client.put(
            f"/api/insurance-companies/{company.id}/auto-offerings",
            headers=auth_headers,
            json={"market_segment": "standard", "policy_terms_months": [12]},
        ).status_code
        == 403
    )
    assert (
        asgi_client.post(
            f"/api/insurance-companies/{company.id}/auto-offerings/apply-preset",
            headers=auth_headers,
        ).status_code
        == 403
    )

    # Role with insurers.manage CAN save a custom matrix (including day-based Loss of Use & bundles)
    role = models.Role(name="auto_matrix_mgr", permissions=["insurers.manage"])
    mgr = models.User(
        email="matrix.mgr@example.com",
        username="matrix_mgr",
        password=hash_password("StrongPassword123"),
        active=True,
        is_admin=False,
    )
    mgr.roles.append(role)
    db.session.add_all([role, mgr])
    db.session.commit()
    mgr_headers = _bearer(mgr)

    save_resp = asgi_client.put(
        f"/api/insurance-companies/{company.id}/auto-offerings",
        headers=mgr_headers,
        json={
            "market_segment": "standard",
            "policy_terms_months": [12],
            "ab_scope": "vehicle",
            "ab_death_funeral_coupled": False,
            "notes": "Definity Ontario PPA matrix",
            "offerings": [
                {
                    "code": "tpl",
                    "availability": "available",
                    "limit_range": {"min": 200000, "max": 2000000},
                },
                {
                    "code": "loss_of_use",
                    "availability": "available",
                    "carrier_form_code": "NPCF TR",
                    "limit_unit": "days",
                    "allowed_limits": [60, 30, 45],
                },
                {
                    "code": "conviction_protection",
                    "availability": "available",
                    "scope": "operator",
                    "carrier_form_code": "NPCF CRP",
                },
            ],
            "bundles": [
                {
                    "code": "protection_plus",
                    "carrier_form_code": "Protection Plus",
                    "label": "Protection Plus",
                    "bundle_kind": "fixed_package",
                    "applied_pak_codes": ["pak7"],
                    "included_items": [
                        {"coverage_code": "loss_of_use", "fixed_limit": 30, "limit_unit": "days"},
                        {"coverage_code": "opcf_35", "fixed_limit": 50},
                    ],
                }
            ],
        },
    )
    assert save_resp.status_code == 200, save_resp.text
    saved = save_resp.json()["data"]
    assert saved["is_configured"] is True
    assert saved["updated_by"] == mgr.email
    by_code = {item["code"]: item for item in saved["offerings"]}
    assert by_code["loss_of_use"]["limit_unit"] == "days"
    assert by_code["loss_of_use"]["allowed_limits"] == [30, 45, 60]
    assert by_code["conviction_protection"]["scope"] == "operator"
    assert saved["bundles"][0]["code"] == "PROTECTION_PLUS"
    assert saved["bundles"][0]["applied_pak_codes"] == ["PAK7"]

    # Company detail endpoint reflects configured status
    co_resp = asgi_client.get(f"/api/insurance-companies/{company.id}", headers=auth_headers)
    assert co_resp.status_code == 200
    assert co_resp.json()["auto_offerings_configured"] is True

    # Audit log written
    audit = (
        db.session.query(models.AuditLog)
        .filter_by(
            operation="auto_carrier_offering_update",
            entity_type="AutoCarrierOffering",
            entity_id=str(company.id),
        )
        .first()
    )
    assert audit is not None
    assert audit.operator == mgr.email

    # Validation checks (422)
    bad_range = asgi_client.put(
        f"/api/insurance-companies/{company.id}/auto-offerings",
        headers=admin_headers,
        json={
            "market_segment": "standard",
            "policy_terms_months": [12],
            "offerings": [
                {"code": "tpl", "availability": "available", "limit_range": {"min": 2000000, "max": 500000}}
            ],
        },
    )
    assert bad_range.status_code == 422

    bad_pak = asgi_client.put(
        f"/api/insurance-companies/{company.id}/auto-offerings",
        headers=admin_headers,
        json={
            "market_segment": "standard",
            "policy_terms_months": [12],
            "bundles": [
                {
                    "code": "BAD_PAK",
                    "label": "Bad PAK",
                    "bundle_kind": "fixed_package",
                    "applied_pak_codes": ["PAK999"],
                    "included_items": [{"coverage_code": "loss_of_use"}],
                }
            ],
        },
    )
    assert bad_pak.status_code == 422


def test_all_eleven_carrier_presets_apply_and_company_delete_cascades(
    asgi_client, db, admin_headers,
):
    assert len(CARRIER_PRESETS_BY_NAME) == 11

    for carrier_name in CARRIER_PRESETS_BY_NAME:
        company = models.InsuranceCompany(name=carrier_name)
        db.session.add(company)
        db.session.commit()

        resp = asgi_client.post(
            f"/api/insurance-companies/{company.id}/auto-offerings/apply-preset",
            headers=admin_headers,
        )
        assert resp.status_code == 200, f"{carrier_name}: {resp.text}"
        data = resp.json()["data"]
        assert data["is_configured"] is True
        assert data["has_preset"] is True
        assert data["preset_key"] == carrier_name
        assert len(data["offerings"]) == 47

    # Spot-check Aviva bundled-only Loss of Use + Worry Free Bundle
    aviva = db.session.query(models.InsuranceCompany).filter_by(name="Aviva").one()
    aviva_prof = asgi_client.get(
        f"/api/insurance-companies/{aviva.id}/auto-offerings",
        headers=admin_headers,
    ).json()["data"]
    aviva_by_code = {item["code"]: item for item in aviva_prof["offerings"]}
    assert aviva_by_code["loss_of_use"]["availability"] == "bundled_only"
    assert aviva_by_code["opcf_43"]["allowed_durations_months"] == [48]
    assert {b["code"] for b in aviva_prof["bundles"]} == {"NPCF_20_27", "NPCF_CSD"}

    # Deleting an unused carrier cascades its AutoCarrierOffering cleanly
    del_resp = asgi_client.delete(f"/api/insurance-companies/{aviva.id}", headers=admin_headers)
    assert del_resp.status_code == 204
    assert (
        db.session.query(models.AutoCarrierOffering)
        .filter_by(insurance_company_id=aviva.id)
        .first()
        is None
    )
