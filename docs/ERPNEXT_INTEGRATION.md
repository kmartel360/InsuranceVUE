# ERPNext Accounting Integration — Design & Implementation Plan

**Status:** Design / Pre-implementation review  
**Date:** 2026-02-19  
**Scope:** Accounting integration only (Phase 1). ERPNext used as the financial reporting and general ledger layer; your Flask app remains the system of record for insurance-specific data.

---

## 1. Background & Motivation

The existing `BillingLedger` table and `ledger_service.py` are well-designed for operational insurance accounting (commission tracking, agency/company bill flows, statement reconciliation). However they do not produce:

- Auditor-ready P&L, Balance Sheet, Cash Flow statements
- Accounts Receivable aging schedules
- Multi-entity (multi-brokerage) consolidated reporting
- A UI that accountants/bookkeepers can work in without accessing raw data

ERPNext (built on the Frappe framework) is a mature open-source ERP that covers all of the above. The goal is to push ledger entries from this app into ERPNext asynchronously, so that financial reporting lives in ERPNext while all insurance operations remain in this app.

---

## 2. Chosen Architecture — Revised Option B

> **BillingLedger stays as the local write buffer and sync queue. ERPNext is the authoritative accounting system. ERPNext is never in the synchronous write path.**

```
┌─────────────────────────────────────────────────────────┐
│                   Your Flask App                        │
│                                                         │
│  PolicyEvent ──► ledger_service ──► BillingLedger       │
│                                         │               │
│                                    (erpnext_synced=False)│
│                                         │               │
│                              Async sync worker          │
│                              (cron / APScheduler)       │
└─────────────────────────────────────────────────────────┘
                                    │
                          POST /api/resource/
                          Journal Entry or
                          Payment Entry
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────┐
│                      ERPNext                            │
│                                                         │
│  General Ledger ◄── Journal Entries                     │
│  AR/AP Ledger   ◄── Payment Entries                     │
│                                                         │
│  ► P&L, Balance Sheet, Cash Flow                        │
│  ► AR Aging, Commission Reports                         │
│  ► Accountant / bookkeeper access                       │
└─────────────────────────────────────────────────────────┘
```

### Why not put ERPNext in the write path?

Even at very high uptime, a network call to ERPNext on every `PolicyEvent` save creates a distributed transaction:

- If ERPNext times out, does the PolicyEvent roll back? Get retried? Get dropped?
- Deployment restarts, network blips, and ERPNext upgrades all become outage windows for your app

By making the sync asynchronous, your app continues working at full speed regardless of ERPNext availability. Unsynced entries queue up and push when connectivity is restored.

---

## 3. ERPNext Hosting

### Self-hosted (recommended — matches existing Docker stack)

The official `frappe/frappe_docker` repository provides a production-ready Docker Compose stack. It would run as a separate compose project alongside the existing `docker-compose.yml`.

**Minimum resource profile (small brokerage):**

- 2 vCPU, 4 GB RAM, 20 GB disk
- Services: frappe-web, frappe-worker, frappe-scheduler, MariaDB, Redis cache, Redis queue, Nginx

**Frappe Cloud alternative:** ~$25–50 CAD/mo for a hosted instance. Zero infrastructure management, but data leaves your server.

---

## 4. ERPNext Configuration (One-Time Setup)

### 4.1 Company & Currency

```
Company name:   [Brokerage legal name]
Default currency: CAD
Fiscal year:    Jan 1 – Dec 31 (or per brokerage)
```

### 4.2 Chart of Accounts (Insurance Brokerage)

Accounts to create under the ERPNext default Canadian chart:

| ERPNext Account Name           | Type              | Notes                                    |
| ------------------------------ | ----------------- | ---------------------------------------- |
| `Premium Receivable - [Co]`    | Receivable        | Agency bill only                         |
| `Commission Receivable - [Co]` | Receivable        | Company bill commission due from insurer |
| `Client Premium Trust - [Co]`  | Current Liability | Premiums held in trust (agency bill)     |
| `Commission Income - [Co]`     | Income            | Revenue account                          |
| `Remittance Payable - [Co]`    | Payable           | Net premium owed to insurer              |
| `Bank - Operating - [Co]`      | Bank              | Operating account                        |
| `Bank - Trust - [Co]`          | Bank              | Trust account (agency bill)              |

### 4.3 Party Setup

| Your Model         | ERPNext Party Type                                    | ERPNext DocType     |
| ------------------ | ----------------------------------------------------- | ------------------- |
| `InsuranceCompany` | Supplier (remittance) + Customer (commission receipt) | Supplier / Customer |
| `Client`           | Customer                                              | Customer            |

A sync bootstrap script will seed these. New parties are created in ERPNext automatically when first referenced.

### 4.4 Integration User

Create a dedicated ERPNext user `api-sync@brokerage.local` with the `Accounts User` role. Generate API Key + API Secret from User settings → API Access tab. Store as environment variables only.

---

## 5. Data Model Changes

### 5.1 BillingLedger — New Sync Columns

```python
# models.py — BillingLedger additions
erpnext_doc_name   = db.Column(db.String(140), nullable=True, index=True)
# e.g. "ACC-JV-2026-00042" — null means not yet pushed
erpnext_synced_at  = db.Column(db.DateTime, nullable=True)
erpnext_sync_error = db.Column(db.String(512), nullable=True)
# Populated if the push failed — for manual review
```

Migration file: `migrations/versions/YYYYMMDD_erpnext_sync_columns.py`

### 5.2 InsuranceCompany — ERPNext Reference

```python
# models.py — InsuranceCompany additions
erpnext_supplier_name  = db.Column(db.String(140), nullable=True)
erpnext_customer_name  = db.Column(db.String(140), nullable=True)
# ERPNext supplier name for remittance, customer name for commission receipts
```

### 5.3 Client — ERPNext Reference

```python
# models.py — Client additions
erpnext_customer_name = db.Column(db.String(140), nullable=True)
# ERPNext Customer name — set on first sync
```

---

## 6. BillingLedger → ERPNext Mapping

### Entry Type Mapping

| `entry_type`          | ERPNext DocType         | Debit Account         | Credit Account        |
| --------------------- | ----------------------- | --------------------- | --------------------- |
| `COMMISSION_EARNED`   | Journal Entry           | Commission Receivable | Commission Income     |
| `COMMISSION_RECEIVED` | Payment Entry (Receive) | Bank - Operating      | Commission Receivable |
| `PREMIUM_RECEIVABLE`  | Journal Entry           | Premium Receivable    | Client Premium Trust  |
| `PREMIUM_RECEIVED`    | Payment Entry (Receive) | Bank - Trust          | Premium Receivable    |
| `REMITTANCE_DUE`      | Journal Entry           | Client Premium Trust  | Remittance Payable    |
| `REMITTANCE_PAID`     | Payment Entry (Pay)     | Remittance Payable    | Bank - Trust          |

Reversals (negative `amount`) are pushed as negative amounts on the same accounts — ERPNext handles them correctly on JEs. For Payment Entries, negative amounts are converted to separate reversal JEs.

---

## 7. Implementation Plan

### Phase 1 — Foundation (estimated: 2–3 days dev)

#### Step 1: Database Migration

```
migrations/versions/YYYYMMDD_erpnext_sync_columns.py
```

Adds `erpnext_doc_name`, `erpnext_synced_at`, `erpnext_sync_error` to `billing_ledger`.  
Adds `erpnext_supplier_name`, `erpnext_customer_name` to `insurance_company`.  
Adds `erpnext_customer_name` to `client`.

#### Step 2: Config

```python
# app/config.py — new env vars
ERPNEXT_URL         = os.getenv("ERPNEXT_URL", "")          # e.g. https://erp.yourdomain.com
ERPNEXT_API_KEY     = os.getenv("ERPNEXT_API_KEY", "")
ERPNEXT_API_SECRET  = os.getenv("ERPNEXT_API_SECRET", "")
ERPNEXT_COMPANY     = os.getenv("ERPNEXT_COMPANY", "")      # ERPNext company name string
ERPNEXT_ENABLED     = os.getenv("ERPNEXT_ENABLED", "false").lower() == "true"
```

ERPNext integration is **opt-in** via `ERPNEXT_ENABLED=true`. When false, sync is a no-op and nothing changes in existing behaviour.

#### Step 3: ERPNext Client (`app/services/erpnext_client.py`)

Low-level HTTP wrapper:

```python
"""
Thin wrapper around the Frappe REST API.
All methods raise ERPNextError on failure.
"""
import requests
from flask import current_app

class ERPNextError(Exception):
    pass

def _headers():
    key    = current_app.config["ERPNEXT_API_KEY"]
    secret = current_app.config["ERPNEXT_API_SECRET"]
    return {
        "Authorization": f"token {key}:{secret}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }

def _base():
    return current_app.config["ERPNEXT_URL"].rstrip("/")

def create_doc(doctype: str, data: dict) -> dict:
    """POST /api/resource/{doctype} — returns the created document dict."""
    r = requests.post(f"{_base()}/api/resource/{doctype}",
                      json=data, headers=_headers(), timeout=15)
    r.raise_for_status()
    return r.json()["data"]

def submit_doc(doctype: str, name: str) -> dict:
    """PUT /api/resource/{doctype}/{name}/submit — post to GL."""
    r = requests.put(f"{_base()}/api/resource/{doctype}/{name}/submit",
                     headers=_headers(), timeout=15)
    r.raise_for_status()
    return r.json()["data"]

def get_or_create_customer(customer_name: str, customer_group: str = "All Customer Groups") -> str:
    """Ensure a Customer exists in ERPNext; return its name."""
    ...

def get_or_create_supplier(supplier_name: str) -> str:
    """Ensure a Supplier exists in ERPNext; return its name."""
    ...
```

#### Step 4: Sync Service (`app/services/erpnext_sync.py`)

```python
"""
Sync BillingLedger entries to ERPNext Journal/Payment Entries.

Designed to be called from:
  - A nightly cron / APScheduler job
  - Manually from the admin panel
  - Post-reconciliation hook (statement_service.py)

Never called synchronously in the user request path.
"""
from decimal import Decimal
from datetime import datetime
from app.extensions import db
from models import BillingLedger, Policy, Client, InsuranceCompany
from app.services import erpnext_client as erp
from flask import current_app

ACCOUNT_MAP = {
    # Maps entry_type → (debit_account_suffix, credit_account_suffix)
    "COMMISSION_EARNED":   ("Commission Receivable",  "Commission Income"),
    "COMMISSION_RECEIVED": None,   # Payment Entry — handled separately
    "PREMIUM_RECEIVABLE":  ("Premium Receivable",     "Client Premium Trust"),
    "PREMIUM_RECEIVED":    None,   # Payment Entry
    "REMITTANCE_DUE":      ("Client Premium Trust",   "Remittance Payable"),
    "REMITTANCE_PAID":     None,   # Payment Entry
}

PAYMENT_ENTRY_TYPES = {"COMMISSION_RECEIVED", "PREMIUM_RECEIVED", "REMITTANCE_PAID"}

def sync_pending(batch_size: int = 100) -> dict:
    """
    Push all unsynced BillingLedger entries to ERPNext.
    Returns summary: { pushed: int, failed: int, skipped: int }
    """
    if not current_app.config.get("ERPNEXT_ENABLED"):
        return {"pushed": 0, "failed": 0, "skipped": 0, "reason": "disabled"}

    pending = (
        BillingLedger.query
        .filter(BillingLedger.erpnext_doc_name.is_(None))
        .filter(BillingLedger.erpnext_sync_error.is_(None))  # skip previously failed
        .order_by(BillingLedger.entry_date)
        .limit(batch_size)
        .all()
    )

    pushed = failed = skipped = 0
    for entry in pending:
        try:
            doc_name = _push_entry(entry)
            entry.erpnext_doc_name  = doc_name
            entry.erpnext_synced_at = datetime.utcnow()
            entry.erpnext_sync_error = None
            pushed += 1
        except Exception as exc:
            entry.erpnext_sync_error = str(exc)[:512]
            failed += 1
        db.session.commit()

    return {"pushed": pushed, "failed": failed, "skipped": skipped}

def retry_failed(batch_size: int = 50) -> dict:
    """Re-attempt previously failed entries."""
    failed_entries = (
        BillingLedger.query
        .filter(BillingLedger.erpnext_doc_name.is_(None))
        .filter(BillingLedger.erpnext_sync_error.isnot(None))
        .order_by(BillingLedger.entry_date)
        .limit(batch_size)
        .all()
    )
    for entry in failed_entries:
        entry.erpnext_sync_error = None   # clear so sync_pending picks it up
    db.session.commit()
    return sync_pending(batch_size)

def _push_entry(entry: BillingLedger) -> str:
    """Convert one BillingLedger row into an ERPNext document and return its name."""
    company = current_app.config["ERPNEXT_COMPANY"]

    if entry.entry_type in PAYMENT_ENTRY_TYPES:
        return _push_payment_entry(entry, company)
    else:
        return _push_journal_entry(entry, company)

def _push_journal_entry(entry: BillingLedger, company: str) -> str:
    debit_acc, credit_acc = ACCOUNT_MAP[entry.entry_type]
    amount = abs(float(entry.amount))
    multiplier = -1 if float(entry.amount) < 0 else 1

    # Resolve party references for receivables/payables
    policy  = entry.policy
    client  = _get_client(policy)
    insurer = _get_insurer(entry)

    accounts = [
        {
            "account": f"{debit_acc} - {company[:2]}",
            "debit_in_account_currency":  amount if multiplier > 0 else 0,
            "credit_in_account_currency": amount if multiplier < 0 else 0,
            **({"party_type": "Customer", "party": client.erpnext_customer_name}
               if "Receivable" in debit_acc and client else {}),
        },
        {
            "account": f"{credit_acc} - {company[:2]}",
            "debit_in_account_currency":  amount if multiplier < 0 else 0,
            "credit_in_account_currency": amount if multiplier > 0 else 0,
            **({"party_type": "Supplier", "party": insurer.erpnext_supplier_name}
               if "Payable" in credit_acc and insurer else {}),
        },
    ]

    payload = {
        "doctype":        "Journal Entry",
        "posting_date":   entry.entry_date.isoformat(),
        "company":        company,
        "voucher_type":   "Journal Entry",
        "user_remark":    (
            f"{entry.entry_type} | Policy {policy.policy_number if policy else entry.policy_id} "
            f"| Event {entry.policy_event_id or '-'} | Ledger #{entry.id}"
        ),
        "accounts":       accounts,
    }

    doc  = erp.create_doc("Journal Entry", payload)
    erp.submit_doc("Journal Entry", doc["name"])
    return doc["name"]

def _push_payment_entry(entry: BillingLedger, company: str) -> str:
    # TODO: implement Payment Entry push
    # For now, falls back to a Journal Entry representation
    return _push_journal_entry(entry, company)

def _get_client(policy) -> "Client | None":
    if not policy:
        return None
    return Client.query.filter_by(customer_code=policy.client_customer_code).first()

def _get_insurer(entry: BillingLedger) -> "InsuranceCompany | None":
    if not entry.insurance_company_id:
        return None
    return InsuranceCompany.query.get(entry.insurance_company_id)
```

#### Step 5: Scheduler Job

Using APScheduler (already available via Flask-APScheduler or a simple cron script):

```python
# In run.py or a dedicated scheduler module
from app.services import erpnext_sync

@scheduler.task('cron', id='erpnext_sync', hour=2, minute=0)
def nightly_erpnext_sync():
    """Sync all pending BillingLedger entries to ERPNext at 2 AM."""
    with app.app_context():
        result = erpnext_sync.sync_pending(batch_size=500)
        app.logger.info(f"ERPNext nightly sync: {result}")
```

#### Step 6: Admin API Endpoint

```python
# Endpoint: POST /api/admin/erpnext/sync
# Allows admin panel to trigger a manual sync and view status

@admin_bp.route('/erpnext/sync', methods=['POST'])
@admin_required
def trigger_erpnext_sync():
    result = erpnext_sync.sync_pending()
    return jsonify(result)

@admin_bp.route('/erpnext/status', methods=['GET'])
@admin_required
def erpnext_status():
    synced    = BillingLedger.query.filter(BillingLedger.erpnext_doc_name.isnot(None)).count()
    pending   = BillingLedger.query.filter(BillingLedger.erpnext_doc_name.is_(None),
                                           BillingLedger.erpnext_sync_error.is_(None)).count()
    failed    = BillingLedger.query.filter(BillingLedger.erpnext_sync_error.isnot(None)).count()
    return jsonify({"synced": synced, "pending": pending, "failed": failed})
```

#### Step 7: Read-Back Queries (for Vue frontend)

A dedicated ERPNext query module proxies financial data back through your API, so frontend users never need ERPNext access:

```python
# app/services/erpnext_query.py

def get_client_ar_summary(customer_code: str) -> dict:
    """
    Pull outstanding AR balance for a client from ERPNext.
    Returns: { balance: float, currency: str }
    """
    if not current_app.config.get("ERPNEXT_ENABLED"):
        return None

    client = Client.query.filter_by(customer_code=customer_code).first()
    if not client or not client.erpnext_customer_name:
        return None

    r = requests.get(
        f"{_base()}/api/resource/GL Entry",
        params={
            "filters": json.dumps([
                ["party", "=", client.erpnext_customer_name],
                ["party_type", "=", "Customer"],
                ["is_cancelled", "=", 0],
            ]),
            "fields": json.dumps(["debit", "credit", "posting_date",
                                  "voucher_no", "account", "remarks"]),
            "limit": 500,
        },
        headers=_headers(),
        timeout=10,
    )
    entries = r.json().get("data", [])
    balance = sum(e["debit"] - e["credit"] for e in entries)
    return {"balance": balance, "entry_count": len(entries), "currency": "CAD"}

def get_commission_report(start_date: str, end_date: str) -> dict:
    """Pull commission earned vs received from ERPNext for a date range."""
    ...
```

---

## 8. Master Data Bootstrap

Before the first sync, existing Insurance Companies and Clients need to exist in ERPNext as Suppliers/Customers. A one-time script handles this:

```python
# scripts/bootstrap_erpnext_parties.py

def bootstrap():
    companies = InsuranceCompany.query.all()
    for c in companies:
        if not c.erpnext_supplier_name:
            supplier = erp.get_or_create_supplier(c.name)
            c.erpnext_supplier_name = supplier
        if not c.erpnext_customer_name:
            customer = erp.get_or_create_customer(c.name)
            c.erpnext_customer_name = customer

    clients = Client.query.filter_by(active=True).all()
    for cl in clients:
        if not cl.erpnext_customer_name:
            customer = erp.get_or_create_customer(cl.name)
            cl.erpnext_customer_name = customer

    db.session.commit()
    print(f"Bootstrapped {len(companies)} companies, {len(clients)} clients")
```

New Insurance Companies and Clients are auto-created in ERPNext on first sync reference.

---

## 9. Environment Variables (`.env`)

```env
# ERPNext Integration
ERPNEXT_ENABLED=true
ERPNEXT_URL=https://erp.yourdomain.com
ERPNEXT_API_KEY=your_api_key_here
ERPNEXT_API_SECRET=your_api_secret_here
ERPNEXT_COMPANY=Your Brokerage Ltd
```

All existing env vars remain unchanged. ERPNext integration is fully disabled when `ERPNEXT_ENABLED` is absent or `false`.

---

## 10. Open Questions / Decisions Needed

| #   | Question                                      | Options                                                                   | Default                            |
| --- | --------------------------------------------- | ------------------------------------------------------------------------- | ---------------------------------- |
| 1   | **ERPNext hosting**                           | Self-host Docker vs Frappe Cloud                                          | Self-host                          |
| 2   | **Sync frequency**                            | Nightly cron vs event-driven (post-reconciliation)                        | Nightly to start                   |
| 3   | **Historical data backfill**                  | Push all existing `BillingLedger` rows or start fresh from go-live date   | Start fresh                        |
| 4   | **Payment Entries vs JEs for cash movements** | ERPNext Payment Entry (proper AR/AP clearing) vs simplified Journal Entry | Journal Entry first, migrate later |
| 5   | **Multi-company**                             | Single ERPNext company or one per brokerage                               | Single for now                     |
| 6   | **Accountant access to ERPNext**              | Who gets ERPNext logins?                                                  | Accounting staff only              |

---

## 11. File Structure After Implementation

```
app/
  config.py                     ← ERPNEXT_* config keys added
  services/
    erpnext_client.py           ← NEW: HTTP wrapper for Frappe REST API
    erpnext_sync.py             ← NEW: BillingLedger → ERPNext push logic
    erpnext_query.py            ← NEW: Read-back queries (AR balance, etc.)
  api/
    admin.py                    ← MODIFIED: /admin/erpnext/sync + /status endpoints

models.py                       ← MODIFIED: 3 new columns on BillingLedger,
                                              2 on InsuranceCompany, 1 on Client

migrations/versions/
  YYYYMMDD_erpnext_sync_cols.py ← NEW: Alembic migration

scripts/
  bootstrap_erpnext_parties.py  ← NEW: One-time seeding script
```

---

## 12. Risks & Mitigations

| Risk                                             | Mitigation                                                                         |
| ------------------------------------------------ | ---------------------------------------------------------------------------------- |
| ERPNext API down during sync window              | Retry queue via `erpnext_sync_error`; entries accumulate and catch up              |
| Account name mismatch (chart of accounts suffix) | Make account suffix configurable via env var; validate on first sync               |
| Duplicate entries if sync runs twice             | `erpnext_doc_name IS NOT NULL` check prevents re-push; ERPNext JE reference stored |
| ERPNext upgrade breaks API                       | Frappe REST API is stable and versioned; monitor frappe changelog                  |
| Party doesn't exist in ERPNext                   | `get_or_create_*` functions handle missing parties transparently                   |
| Historical data volume                           | Backfill in batches of 100 with commit per batch; can be paused/resumed            |

---

## 13. Phase 2 Considerations (Future)

Once Phase 1 is stable and trusted:

- **Proper Payment Entries** for `PREMIUM_RECEIVED`, `COMMISSION_RECEIVED`, `REMITTANCE_PAID` — these clear AR/AP properly and are needed for aging schedules
- **Sales Invoices per policy event** — replaces the Journal Entry approach; enables invoice-level receipt matching in ERPNext
- **ERPNext dashboard widget** embedded in Vue admin page via iframe (ERPNext supports this)
- **Commission reports pulled from ERPNext** replacing the current `ledger_service.get_commission_summary()`
- **Webhook from ERPNext back to Flask** — if accountant makes corrections in ERPNext, push an amendment note back

---

_This document covers Phase 1 design only. Implementation begins after decision on open questions in Section 10._
