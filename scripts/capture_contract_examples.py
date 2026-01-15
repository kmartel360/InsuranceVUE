"""Capture real request/response JSON for Memory Bank contract pages.

This script:
- Creates an app instance and uses Flask test_client (no network).
- Generates a JWT for an existing (or temporary) user without using any passwords.
- Calls selected endpoints and prints success + error payloads.

It intentionally does NOT print any auth token.
"""

from __future__ import annotations

import json
import secrets
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

def _bootstrap_sys_path() -> None:
    """Ensure project root is on sys.path when running from scripts/."""
    root = Path(__file__).resolve().parents[1]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))


def pretty(data) -> str:
    return json.dumps(data, indent=2, sort_keys=False)


def ensure_user(db, models, hash_password) -> Any:
    """Get any active user or create a temporary one for local docs capture."""
    user = models.User.query.filter_by(active=True).first()
    if user:
        return user

    email = f"mb-local-docs-{secrets.token_hex(4)}@example.com"
    user = models.User(
        email=email,
        username=email.split("@")[0],
        password=hash_password(secrets.token_urlsafe(16)),
        active=True,
        confirmed_at=datetime.utcnow(),
        fs_uniquifier=f"{email}_{datetime.utcnow().timestamp()}",
        is_admin=False,
    )
    db.session.add(user)
    db.session.commit()
    return user


def ensure_client(db, models) -> Any:
    """Get any client or create a minimal one for local docs capture."""
    client = models.Client.query.first()
    if client:
        return client

    client = models.Client(
        customer_code=models.Client.generate_customer_code(),
        name="Docs Client",
        customer_type="personal",
        city="Toronto",
        province="ON",
    )
    db.session.add(client)
    db.session.commit()
    return client


def ensure_policy_type(db, models) -> Any:
    """Get any policy type or create one for local docs capture."""
    policy_type = models.Policy_Type.query.first()
    if policy_type:
        return policy_type

    policy_type = models.Policy_Type(
        name=f"Docs LOB {secrets.token_hex(3)}",
        commission_rate=0.125,
        raw_lobs="DOCS",
    )
    db.session.add(policy_type)
    db.session.commit()
    return policy_type


def ensure_insurance_company(db, models) -> Any:
    """Get any insurance company or create one for local docs capture."""
    company = models.InsuranceCompany.query.first()
    if company:
        return company

    company = models.InsuranceCompany(
        name=f"Docs Carrier {secrets.token_hex(3)}",
        city="Toronto",
        province="ON",
        emails=["docs@example.com"],
    )
    db.session.add(company)
    db.session.commit()
    return company


def auth_headers(token: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "X-Operator": "docs",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }


def main() -> None:
    _bootstrap_sys_path()

    from app import create_app
    from app.auth import generate_token
    from app.extensions import db
    from app.utils.password import hash_password
    import models

    app = create_app()

    with app.app_context():
        user = ensure_user(db, models, hash_password)
        client_model = ensure_client(db, models)
        lob_model = ensure_policy_type(db, models)
        carrier_model = ensure_insurance_company(db, models)
        token = generate_token(user)

        client = app.test_client()
        h = auth_headers(token)

        def req(method: str, path: str, body: dict | None = None, headers: dict | None = None):
            resp = client.open(
                path,
                method=method,
                headers=headers or h,
                json=body,
            )
            return resp.status_code, resp.get_json(silent=True), resp.data.decode("utf-8", errors="ignore")

        print("=== USERS ===")
        status, data, raw = req("GET", "/api/users/me", headers={"Accept": "application/json"})
        print("GET /api/users/me (no auth)")
        print(status)
        print(raw)

        status, data, raw = req("GET", "/api/users/me")
        print("GET /api/users/me")
        print(status)
        print(pretty(data))

        status, data, raw = req("PUT", "/api/users/me", {})
        print("PUT /api/users/me (empty body)")
        print(status)
        print(pretty(data))

        update_me = {
            "full_name": "Docs User",
            "phone": "416-555-0100",
            "city": "Toronto",
            "province": "ON",
            "country": "Canada",
        }
        status, data, raw = req("PUT", "/api/users/me", update_me)
        print("PUT /api/users/me")
        print(status)
        print(pretty(data))

        status, data, raw = req(
            "POST",
            "/api/users/me/change-password",
            {
                "current_password": "not-the-current-password",
                "new_password": "newpassword123",
                "confirm_password": "newpassword123",
            },
        )
        print("POST /api/users/me/change-password (incorrect current password)")
        print(status)
        print(pretty(data))

        status, data, raw = req("GET", "/api/users")
        print("GET /api/users")
        print(status)
        if isinstance(data, list):
            print(pretty(data[:1]))
        else:
            print(pretty(data))

        print("\n=== POLICY TYPES ===")
        status, data, raw = req("GET", "/api/policy-types", headers={"Accept": "application/json"})
        print("GET /api/policy-types (no auth)")
        print(status)
        print(raw)

        status, data, raw = req("GET", "/api/policy-types")
        print("GET /api/policy-types")
        print(status)
        if isinstance(data, list):
            print(pretty(data[:2]))
        else:
            print(pretty(data))

        status, data, raw = req("POST", "/api/policy-types", {})
        print("POST /api/policy-types (missing required fields)")
        print(status)
        print(pretty(data))

        policy_type_create = {
            "name": f"Docs Policy Type {secrets.token_hex(3)}",
            "commission_rate": 0.125,
            "raw_lobs": "DOCS",
        }
        status, data, raw = req("POST", "/api/policy-types", policy_type_create)
        print("POST /api/policy-types")
        print(status)
        print(pretty(data))
        policy_type_id = (data or {}).get("id")

        status, data, raw = req("GET", f"/api/policy-types/{policy_type_id}")
        print("GET /api/policy-types/{id}")
        print(status)
        print(pretty(data))

        status, data, raw = req("PUT", f"/api/policy-types/{policy_type_id}", {"raw_lobs": "DOCS,EXTRA"})
        print("PUT /api/policy-types/{id} (missing required fields)")
        print(status)
        print(pretty(data))

        # Successful PUT requires the full schema payload (name + commission_rate)
        status, existing_data, _ = req("GET", f"/api/policy-types/{policy_type_id}")
        policy_type_update = {
            "name": (existing_data or {}).get("name"),
            "commission_rate": (existing_data or {}).get("commission_rate"),
            "raw_lobs": "DOCS,EXTRA",
        }
        status, data, raw = req("PUT", f"/api/policy-types/{policy_type_id}", policy_type_update)
        print("PUT /api/policy-types/{id} (full body)")
        print(status)
        print(pretty(data))

        status, data, raw = req("DELETE", f"/api/policy-types/{policy_type_id}")
        print("DELETE /api/policy-types/{id}")
        print(status)
        print(raw)

        print("\n=== POLICY EVENTS ===")
        status, data, raw = req("GET", "/api/policy-events", headers={"Accept": "application/json"})
        print("GET /api/policy-events (no auth)")
        print(status)
        print(raw)

        status, data, raw = req("POST", "/api/policy-events", {})
        print("POST /api/policy-events (empty body)")
        print(status)
        print(pretty(data))

        policy_number = f"DOCS-{secrets.token_hex(3)}"
        nbs_create = {
            "transaction_type": "NBS",
            "client_customer_code": getattr(client_model, "customer_code", None),
            "policy_number": policy_number,
            "insurance_company_id": getattr(carrier_model, "id", None),
            "line_of_business_id": getattr(lob_model, "id", None),
            "start_date": "2026-01-01",
            "expiry_date": "2027-01-01",
            "premium": 1200.0,
            "statement_month": "2026-01-18",
        }
        status, data, raw = req("POST", "/api/policy-events", nbs_create)
        print("POST /api/policy-events (NBS)")
        print(status)
        print(pretty(data))
        created_policy_id = ((data or {}).get("policy") or {}).get("id")
        created_event_id = ((data or {}).get("event") or {}).get("id")

        status, data, raw = req(
            "POST",
            "/api/policy-events",
            {
                "transaction_type": "PCH",
                "policy_id": created_policy_id,
                "start_date": "2026-06-01",
                "expiry_date": "2027-01-01",
                "premium": 1500.0,
                "commission_rate": 0.125,
                "statement_month": "2026-06-18",
            },
        )
        print("POST /api/policy-events (non-NBS)")
        print(status)
        print(pretty(data))
        secondary_event_id = ((data or {}).get("event") or {}).get("id")

        status, data, raw = req("DELETE", f"/api/policy-events/{created_event_id}")
        print("DELETE /api/policy-events/{id} (try delete NBS while others exist)")
        print(status)
        print(pretty(data))

        status, data, raw = req("PUT", f"/api/policy-events/{secondary_event_id}", {"premium": 1400.0})
        print("PUT /api/policy-events/{id}")
        print(status)
        print(pretty(data))

        status, data, raw = req("DELETE", f"/api/policy-events/{secondary_event_id}")
        print("DELETE /api/policy-events/{id} (non-NBS)")
        print(status)
        print(pretty(data))

        status, data, raw = req("DELETE", f"/api/policy-events/{created_event_id}")
        print("DELETE /api/policy-events/{id} (NBS cleanup)")
        print(status)
        print(pretty(data))

        print("=== CONTACTS ===")
        status, data, raw = req("GET", "/api/contacts", headers={"Accept": "application/json"})
        print("GET /api/contacts (no auth)")
        print(status)
        print(raw)

        status, data, raw = req("GET", "/api/contacts?page=1&per_page=2")
        print("GET /api/contacts?page=1&per_page=2")
        print(status)
        print(pretty(data))

        contact_create = {
            "name": "Docs Contact",
            "address1": "123 Example St",
            "city": "Toronto",
            "province": "ON",
            "postal_code": "M5V 2T6",
        }
        status, data, raw = req("POST", "/api/contacts", contact_create)
        print("POST /api/contacts")
        print(status)
        print(pretty(data))
        contact_id = (data or {}).get("id")

        status, data, raw = req("GET", f"/api/contacts/{contact_id}")
        print("GET /api/contacts/{id}")
        print(status)
        print(pretty(data))

        status, data, raw = req("PUT", f"/api/contacts/{contact_id}", {"city": "Ottawa"})
        print("PUT /api/contacts/{id}")
        print(status)
        print(pretty(data))

        status, data, raw = req("DELETE", f"/api/contacts/{contact_id}")
        print("DELETE /api/contacts/{id}")
        print(status)
        print(raw)

        print("\n=== INSURANCE COMPANIES ===")
        status, data, raw = req("GET", "/api/insurance-companies", headers={"Accept": "application/json"})
        print("GET /api/insurance-companies (no auth)")
        print(status)
        print(raw)

        status, data, raw = req("GET", "/api/insurance-companies")
        print("GET /api/insurance-companies")
        print(status)
        print(pretty(data[:2] if isinstance(data, list) else data))

        status, data, raw = req("POST", "/api/insurance-companies", {})
        print("POST /api/insurance-companies (missing name)")
        print(status)
        print(pretty(data))

        company_create = {
            "name": f"Docs Insurance Co {secrets.token_hex(3)}",
            "city": "Toronto",
            "province": "ON",
            "emails": ["claims@example.com"],
        }
        status, data, raw = req("POST", "/api/insurance-companies", company_create)
        print("POST /api/insurance-companies")
        print(status)
        print(pretty(data))
        company_id = (data or {}).get("id")

        status, data, raw = req("GET", f"/api/insurance-companies/{company_id}")
        print("GET /api/insurance-companies/{id}")
        print(status)
        print(pretty(data))

        status, data, raw = req("PUT", f"/api/insurance-companies/{company_id}", {"phone": "416-555-0100"})
        print("PUT /api/insurance-companies/{id}")
        print(status)
        print(pretty(data))

        status, data, raw = req("DELETE", f"/api/insurance-companies/{company_id}")
        print("DELETE /api/insurance-companies/{id}")
        print(status)
        print(pretty(data))

        print("\n=== TODOS ===")
        status, data, raw = req("GET", "/api/todos", headers={"Accept": "application/json"})
        print("GET /api/todos (no auth)")
        print(status)
        print(raw)

        # Create a todo (optionally link to any existing client)
        any_client = models.Client.query.first()
        todo_create = {
            "note": "Docs Todo",
            "description": "Created for Memory Bank examples",
            "priority": "high",
            "category": "follow_up",
            "completed": False,
            "client_customer_code": getattr(any_client, "customer_code", None),
            "follow_up_date": "2026-02-01",
        }
        status, data, raw = req("POST", "/api/todos", todo_create)
        print("POST /api/todos")
        print(status)
        print(pretty(data))
        todo_id = (data or {}).get("id")

        status, data, raw = req("GET", "/api/todos")
        print("GET /api/todos (no pagination)")
        print(status)
        if isinstance(data, list):
            print(pretty(data[:2]))
        else:
            print(pretty(data))

        status, data, raw = req("GET", "/api/todos?page=1&limit=1")
        print("GET /api/todos?page=1&limit=1")
        print(status)
        print(pretty(data))

        status, data, raw = req("GET", f"/api/todos/{todo_id}")
        print("GET /api/todos/{id}")
        print(status)
        print(pretty(data))

        # Demonstrate update behavior with a minimal body
        status, data, raw = req("PUT", f"/api/todos/{todo_id}", {"completed": True})
        print("PUT /api/todos/{id} (minimal body)")
        print(status)
        print(pretty(data))

        status, data, raw = req("DELETE", f"/api/todos/{todo_id}")
        print("DELETE /api/todos/{id}")
        print(status)
        print(raw)


if __name__ == "__main__":
    main()
