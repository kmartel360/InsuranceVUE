# Insurance Client Management — Android API Documentation

> **Audience**: Android development team  
> **Backend**: Flask 3 / Python / PostgreSQL  
> **Base URL**: `http://<host>:5000`  
> **All API routes prefixed**: `/api/` (exceptions noted per section)

---

## Table of Contents

1. [Connection & Global Conventions](#1-connection--global-conventions)
2. [Authentication](#2-authentication)
3. [Data Models Reference](#3-data-models-reference)
4. [Clients API](#4-clients-api)
5. [Policies API](#5-policies-api)
6. [Policy Events API](#6-policy-events-api)
7. [Insurance Companies API](#7-insurance-companies-api)
8. [Lines of Business API](#8-lines-of-business-api)
9. [Contacts API](#9-contacts-api)
10. [Client Activities API](#10-client-activities-api)
11. [To-Do Items API](#11-to-do-items-api)
12. [Documents API](#12-documents-api)
13. [Document Templates API](#13-document-templates-api)
14. [Email Templates API](#14-email-templates-api)
15. [Users API (self-service)](#15-users-api-self-service)
16. [User Management API (admin)](#16-user-management-api-admin)
17. [Organizations API](#17-organizations-api)
18. [Commissions API](#18-commissions-api)
19. [Insurer Statements API](#19-insurer-statements-api)
20. [Prospects API](#20-prospects-api)
21. [Referrals API](#21-referrals-api)
22. [Renewals API](#22-renewals-api)
23. [Auto Coverage API](#23-auto-coverage-api)
24. [Commercial Coverage API](#24-commercial-coverage-api)
25. [Commercial Applications API](#25-commercial-applications-api)
26. [Dashboard API](#26-dashboard-api)
27. [Analytics API](#27-analytics-api)
28. [Budget API](#28-budget-api)
29. [Tax Categories API](#29-tax-categories-api)
30. [System Settings API](#30-system-settings-api)
31. [Error Reference](#31-error-reference)
32. [Enumeration Quick Reference](#32-enumeration-quick-reference)

---

## 1. Connection & Global Conventions

### Required Headers

Every authenticated request **must** include:

```
Authorization: Bearer <jwt_access_token>
Content-Type: application/json        (for POST/PUT/PATCH with JSON body)
X-Operator: <user_email_or_username>  (audit trail — include on all mutating requests)
```

### Response Envelope

Most endpoints return one of two shapes:

**Success (most list/detail endpoints)**

```json
{
  "data": [...],
  "total": 100,
  "page": 1,
  "per_page": 25
}
```

**Success (mutation endpoints)**

```json
{
  "success": true,
  "data": { ... }
}
```

**Error**

```json
{
  "success": false,
  "error": "Short label",
  "message": "Human-readable details"
}
```

Or for validation errors (HTTP 422):

```json
{
  "error": "Validation failed",
  "details": {
    "field_name": ["Error message"]
  }
}
```

### Pagination

Paginated endpoints accept:

| Parameter             | Type    | Default | Description           |
| --------------------- | ------- | ------- | --------------------- |
| `page`                | integer | 1       | Page number (1-based) |
| `per_page` or `limit` | integer | 25–50   | Items per page        |

Response includes `total`, `page`, `per_page`.

### Filtering

Advanced filtering uses the pattern: `?filter[field_operator]=value`

Common operators:

- `eq` — equals (`filter[status_eq]=open`)
- `ne` — not equals
- `gt` / `gte` — greater than / greater than or equal
- `lt` / `lte` — less than / less than or equal
- `like` — SQL LIKE (`filter[name_like]=John`)

### Sorting

```
?sort=field_name&order=asc|desc
```

### Dates

All dates are ISO 8601 strings:

- Date-only: `"2025-01-15"`
- DateTime: `"2025-01-15T10:30:00"` or `"2025-01-15T10:30:00Z"`

### File Uploads

File upload endpoints use `multipart/form-data` — do **not** set `Content-Type: application/json` for these requests.

---

## 2. Authentication

**Base path**: `/api/auth`  
**Public endpoints** (no Bearer token required): `/api/auth/login`, `/api/auth/forgot-password`, `/api/auth/reset-password`, `/health`

---

### POST `/api/auth/login`

Authenticate a user and receive a JWT access token.

**Rate limit**: 20/min, 100/hr

**Request**

```json
{
  "email": "agent@brokerage.com",
  "password": "securePassword123"
}
```

**Response 200**

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "user": {
    "id": 5,
    "email": "agent@brokerage.com",
    "username": "john.agent",
    "active": true,
    "is_admin": false,
    "brokerage_id": 1,
    "branch_id": 2,
    "roles": [{ "id": 1, "name": "agent" }]
  }
}
```

**Token Details**

- Algorithm: HS256
- Expiry: 24 hours
- Payload claims: `jti`, `user_id`, `email`, `username`, `exp`, `iat`

Store the `access_token` and include it in every subsequent request as `Authorization: Bearer <token>`.

---

### POST `/api/auth/logout`

**Auth required**: Yes

Blacklists the current token's `jti`. The token becomes invalid immediately.

**Response 200**

```json
{ "message": "Logged out successfully" }
```

---

### GET `/api/auth/verify`

**Auth required**: Yes

Validates the current token and returns the user object. Use this on app launch to check if a stored token is still valid.

**Response 200**

```json
{
  "valid": true,
  "user": {
    "id": 5,
    "email": "agent@brokerage.com",
    "username": "john.agent",
    "active": true,
    "is_admin": false
  }
}
```

**Response 401**: Token expired, invalid, or blacklisted.

---

### POST `/api/auth/forgot-password`

**Rate limit**: 5/min, 20/hr

**Request**

```json
{ "email": "agent@brokerage.com" }
```

**Response 200** — Always returns success to prevent email enumeration.

```json
{ "message": "If that email exists, a reset link has been sent." }
```

> **Note**: Reset tokens are logged server-side only. Coordinate with backend team for the reset flow.

---

### POST `/api/auth/reset-password`

**Rate limit**: 10/min

**Request**

```json
{
  "reset_token": "abc123...",
  "new_password": "newSecurePassword456"
}
```

**Response 200**

```json
{ "message": "Password reset successfully" }
```

---

## 3. Data Models Reference

### 3.1 Client

Primary table: `client`. Primary key: `customer_code` (6-character string, e.g. `"100001"`).

| Field                 | Type       | Notes                                                |
| --------------------- | ---------- | ---------------------------------------------------- |
| `customer_code`       | string(6)  | Primary key                                          |
| `customer_type`       | string     | `"personal"` or `"commercial"`                       |
| `name`                | string     | Full display name                                    |
| `first_name`          | string     |                                                      |
| `last_name`           | string     |                                                      |
| `first_name_2`        | string     | Spouse / second insured                              |
| `last_name_2`         | string     |                                                      |
| `company_name`        | string     | Commercial clients                                   |
| `contact`             | string     | Contact person for commercial                        |
| `gender`              | string     |                                                      |
| `date_of_birth`       | date       | `YYYY-MM-DD`                                         |
| `marital_status`      | string     |                                                      |
| `phones`              | JSON array | `[{"type":"cell","number":"416-555-1234"}]`          |
| `emails`              | JSON array | `[{"type":"personal","address":"john@example.com"}]` |
| `address1`            | string     | Street line 1                                        |
| `address2`            | string     | Street line 2                                        |
| `city`                | string     |                                                      |
| `province`            | string     | 2-letter province code (`ON`, `BC`, etc.)            |
| `postal_code`         | string     |                                                      |
| `country`             | string     | Default `"Canada"`                                   |
| `mailing_address1`    | string     | If different from physical                           |
| `mailing_address2`    | string     |                                                      |
| `mailing_city`        | string     |                                                      |
| `mailing_province`    | string     |                                                      |
| `mailing_postal_code` | string     |                                                      |
| `notes`               | text       | Free-form notes                                      |
| `active`              | boolean    |                                                      |
| `_version`            | integer    | Optimistic locking — must send back on PUT           |
| `created_at`          | datetime   |                                                      |
| `updated_at`          | datetime   |                                                      |
| `total_premium`       | decimal    | Computed — sum of active policy premiums             |
| `total_commission`    | decimal    | Computed                                             |

---

### 3.2 Policy

Primary table: `policy`.

| Field                     | Type      | Notes                                   |
| ------------------------- | --------- | --------------------------------------- |
| `id`                      | integer   | Primary key                             |
| `customer_code`           | string(6) | FK → Client                             |
| `policy_number`           | string    |                                         |
| `insurance_company_id`    | integer   | FK → InsuranceCompany                   |
| `line_of_business_id`     | integer   | FK → LineOfBusiness                     |
| `commission_agreement_id` | integer   | FK → CommissionCompanyAgreement         |
| `branch_id`               | integer   | FK → Branch                             |
| `writing_user_id`         | integer   | FK → User (the agent)                   |
| `start_date`              | date      |                                         |
| `expiry_date`             | date      |                                         |
| `premium`                 | decimal   | Original premium at issuance            |
| `latest_premium`          | decimal   | Most recent premium (updated by events) |
| `commission_rate`         | decimal   | e.g. `0.12` = 12%                       |
| `actual_commission`       | decimal   | Computed                                |
| `is_active`               | boolean   |                                         |
| `is_renewal`              | boolean   |                                         |
| `issued_at`               | datetime  | Null = still a quote/unissued           |
| `notes`                   | text      |                                         |
| `created_at`              | datetime  |                                         |
| `updated_at`              | datetime  |                                         |

---

### 3.3 PolicyEvent

Primary table: `policy_event`. Represents a transaction on a policy.

| Field                     | Type     | Notes                      |
| ------------------------- | -------- | -------------------------- |
| `id`                      | integer  | Primary key                |
| `policy_id`               | integer  | FK → Policy                |
| `policy_number`           | string   | Denormalized for searching |
| `client_customer_code`    | string   | Denormalized               |
| `transaction_type`        | string   | See enum below             |
| `start_date`              | date     |                            |
| `expiry_date`             | date     |                            |
| `premium`                 | decimal  |                            |
| `commission_rate`         | decimal  |                            |
| `actual_commission`       | decimal  |                            |
| `line_of_business_id`     | integer  |                            |
| `commission_agreement_id` | integer  |                            |
| `statement_month`         | string   | `"YYYY-MM"`                |
| `transaction_date`        | date     | Date of event              |
| `notes`                   | text     |                            |
| `deleted_at`              | datetime | Soft delete                |

**Transaction Types**:

- `NBS` — New Business
- `RWL` — Renewal
- `PCH` — Policy Change
- `XLC` — Cancellation
- `REI` — Reinstatement
- `NRW` — Non-Renewal
- `LAP` — Lapse

---

### 3.4 InsuranceCompany

Primary table: `insurance_company`.

| Field         | Type       | Notes                 |
| ------------- | ---------- | --------------------- |
| `id`          | integer    |                       |
| `name`        | string     |                       |
| `short_name`  | string     |                       |
| `phones`      | JSON array | Same format as Client |
| `emails`      | JSON array |                       |
| `address1`    | string     |                       |
| `address2`    | string     |                       |
| `city`        | string     |                       |
| `province`    | string     |                       |
| `postal_code` | string     |                       |
| `website`     | string     |                       |
| `notes`       | text       |                       |
| `is_active`   | boolean    |                       |

---

### 3.5 LineOfBusiness

Primary table: `policy_type`.

| Field              | Type    | Notes                             |
| ------------------ | ------- | --------------------------------- |
| `id`               | integer |                                   |
| `name`             | string  | Display name                      |
| `commission_rate`  | decimal | Default rate                      |
| `is_active`        | boolean |                                   |
| `business_segment` | string  | `"personal"` or `"commercial"`    |
| `coverage_type`    | string  | `"auto"`, `"commercial"`, or null |

---

### 3.6 User

Primary table: `users`.

| Field              | Type     | Notes                                                      |
| ------------------ | -------- | ---------------------------------------------------------- |
| `id`               | integer  |                                                            |
| `email`            | string   | Unique                                                     |
| `username`         | string   |                                                            |
| `active`           | boolean  |                                                            |
| `is_admin`         | boolean  |                                                            |
| `brokerage_id`     | integer  | FK → Brokerage                                             |
| `branch_id`        | integer  | FK → Branch                                                |
| `user_level`       | string   | `agent`, `branch_manager`, `regional_manager`, `corporate` |
| `department`       | string   |                                                            |
| `employment_type`  | string   | `full_time`, `part_time`, `contractor`, `commission_only`  |
| `employee_number`  | string   |                                                            |
| `hire_date`        | date     |                                                            |
| `license_number`   | string   |                                                            |
| `license_expiry`   | date     |                                                            |
| `license_province` | string   |                                                            |
| `confirmed_at`     | datetime | Email confirmation time                                    |
| `created_at`       | datetime |                                                            |
| `roles`            | array    | `[{"id":1,"name":"agent"}]`                                |
| `personal_info`    | object   | `{first_name, middle_name, last_name}`                     |

---

### 3.7 Brokerage

| Field        | Type     | Notes |
| ------------ | -------- | ----- |
| `id`         | integer  |       |
| `name`       | string   |       |
| `legal_name` | string   |       |
| `address`    | string   |       |
| `phone`      | string   |       |
| `email`      | string   |       |
| `website`    | string   |       |
| `is_active`  | boolean  |       |
| `created_at` | datetime |       |

---

### 3.8 Branch

| Field                     | Type    | Notes                             |
| ------------------------- | ------- | --------------------------------- |
| `id`                      | integer |                                   |
| `brokerage_id`            | integer | FK → Brokerage                    |
| `office_code`             | string  | Unique — alphanumeric             |
| `name`                    | string  |                                   |
| `address1`                | string  |                                   |
| `address2`                | string  |                                   |
| `city`                    | string  |                                   |
| `province`                | string  |                                   |
| `postal_code`             | string  |                                   |
| `phone`                   | string  |                                   |
| `email`                   | string  |                                   |
| `manager_user_id`         | integer | FK → User                         |
| `parent_branch_id`        | integer | For hierarchical branches         |
| `commission_structure_id` | integer | Default structure for this branch |
| `separate_accounting`     | boolean |                                   |
| `cost_center_code`        | string  |                                   |
| `is_active`               | boolean |                                   |

---

### 3.9 CommissionStructure

| Field                  | Type    | Notes                              |
| ---------------------- | ------- | ---------------------------------- |
| `id`                   | integer |                                    |
| `code`                 | string  | Unique identifier                  |
| `name`                 | string  |                                    |
| `brokerage_percentage` | decimal | Must sum to 100 with branch + user |
| `branch_percentage`    | decimal |                                    |
| `user_percentage`      | decimal |                                    |
| `transaction_types`    | string  | CSV: `"NBS,RWL"`                   |
| `is_active`            | boolean |                                    |
| `is_default`           | boolean |                                    |
| `effective_date`       | date    |                                    |
| `end_date`             | date    | Null = currently active            |
| `notes`                | text    |                                    |

---

### 3.10 CommissionCompanyAgreement

Rate agreement between an insurer, a line of business, and effective dates.

| Field                  | Type    | Notes                                  |
| ---------------------- | ------- | -------------------------------------- |
| `id`                   | integer |                                        |
| `insurance_company_id` | integer | FK → InsuranceCompany                  |
| `line_of_business_id`  | integer | FK → LineOfBusiness                    |
| `label`                | string  | e.g. `"Standard"`, `"Enhanced"`        |
| `commission_rate`      | decimal | e.g. `0.125`                           |
| `effective_date`       | date    |                                        |
| `end_date`             | date    | Null = currently active                |
| `transaction_types`    | string  | CSV of applicable types                |
| `priority`             | integer | Higher = preferred when multiple match |
| `notes`                | text    |                                        |

---

### 3.11 CommissionCalculation

Per-event commission ledger entry.

| Field              | Type     | Notes            |
| ------------------ | -------- | ---------------- |
| `id`               | integer  |                  |
| `policy_event_id`  | integer  | FK → PolicyEvent |
| `policy_id`        | integer  | FK → Policy      |
| `calculated_by`    | integer  | FK → User        |
| `premium`          | decimal  |                  |
| `commission_rate`  | decimal  |                  |
| `total_commission` | decimal  |                  |
| `brokerage_amount` | decimal  |                  |
| `branch_amount`    | decimal  |                  |
| `user_amount`      | decimal  | Agent's share    |
| `calculated_at`    | datetime |                  |

---

### 3.12 BillingLedger

| Field             | Type    | Notes                                                                                                 |
| ----------------- | ------- | ----------------------------------------------------------------------------------------------------- |
| `id`              | integer |                                                                                                       |
| `policy_id`       | integer |                                                                                                       |
| `policy_event_id` | integer |                                                                                                       |
| `entry_type`      | string  | `PREMIUM_DUE`, `PREMIUM_RECEIVED`, `COMMISSION_EARNED`, `COMMISSION_RECEIVED`, `ADJUSTMENT`, `REFUND` |
| `amount`          | decimal |                                                                                                       |
| `entry_date`      | date    |                                                                                                       |
| `statement_month` | string  | `YYYY-MM`                                                                                             |
| `reconciled`      | boolean |                                                                                                       |
| `notes`           | text    |                                                                                                       |

---

### 3.13 InsurerStatement

| Field                  | Type     | Notes                                                |
| ---------------------- | -------- | ---------------------------------------------------- |
| `id`                   | integer  |                                                      |
| `insurance_company_id` | integer  |                                                      |
| `statement_month`      | string   | `YYYY-MM`                                            |
| `statement_date`       | date     |                                                      |
| `status`               | string   | `uploaded`, `in_review`, `reconciled`, `discrepancy` |
| `reported_premium`     | decimal  | As per insurer statement                             |
| `reported_commission`  | decimal  |                                                      |
| `file_name`            | string   |                                                      |
| `notes`                | text     |                                                      |
| `created_at`           | datetime |                                                      |

---

### 3.14 StatementItem

One line on an insurer's commission statement.

| Field                  | Type    | Notes                           |
| ---------------------- | ------- | ------------------------------- |
| `id`                   | integer |                                 |
| `statement_id`         | integer | FK → InsurerStatement           |
| `raw_policy_number`    | string  | As-received from insurer        |
| `raw_commission`       | decimal |                                 |
| `raw_transaction_type` | string  |                                 |
| `raw_premium`          | decimal |                                 |
| `raw_commission_rate`  | decimal |                                 |
| `raw_insured_name`     | string  |                                 |
| `match_status`         | string  | `unmatched`, `auto`, `manual`   |
| `policy_event_id`      | integer | FK → PolicyEvent (when matched) |
| `notes`                | text    |                                 |

---

### 3.15 ClientActivity

| Field                  | Type     | Notes                             |
| ---------------------- | -------- | --------------------------------- |
| `id`                   | integer  |                                   |
| `client_customer_code` | string   |                                   |
| `policy_id`            | integer  | Optional                          |
| `document_id`          | integer  | Optional                          |
| `activity_type`        | string   | See enum                          |
| `status`               | string   | `open`, `closed`                  |
| `priority`             | string   | `low`, `medium`, `high`, `urgent` |
| `subject`              | string   |                                   |
| `description`          | text     |                                   |
| `due_date`             | date     |                                   |
| `follow_up_date`       | date     |                                   |
| `completed_date`       | date     |                                   |
| `created_by_user_id`   | integer  |                                   |
| `assigned_to_user_id`  | integer  |                                   |
| `closed_by_user_id`    | integer  |                                   |
| `closed_at`            | datetime |                                   |
| `created_at`           | datetime |                                   |

**Activity Types**: `manual`, `follow_up`, `call`, `meeting`, `note`, `email_sent`, `policy_change`, `policy_renewal`, `policy_cancellation`, `document_generated`, `document_uploaded`, `certificate_issued`

---

### 3.16 TodoItem

| Field                  | Type     | Notes                                                             |
| ---------------------- | -------- | ----------------------------------------------------------------- |
| `id`                   | integer  |                                                                   |
| `client_customer_code` | string   |                                                                   |
| `title`                | string   |                                                                   |
| `description`          | text     |                                                                   |
| `priority`             | string   | `low`, `medium`, `high`, `urgent`                                 |
| `category`             | string   | `general`, `follow_up`, `renewal`, `claim`, `billing`, `document` |
| `completed`            | boolean  |                                                                   |
| `follow_up_date`       | date     |                                                                   |
| `completed_at`         | datetime |                                                                   |
| `created_by_user_id`   | integer  |                                                                   |

---

### 3.17 Document

| Field                  | Type     | Notes                       |
| ---------------------- | -------- | --------------------------- |
| `id`                   | integer  |                             |
| `client_customer_code` | string   |                             |
| `policy_id`            | integer  | Optional link to a policy   |
| `user_id`              | integer  | Uploader                    |
| `document_category_id` | integer  | FK → DocumentCategory       |
| `document_type`        | string   | `"client"` or `"business"`  |
| `filename`             | string   | Original filename           |
| `stored_filename`      | string   | UUID-based filename on disk |
| `file_path`            | string   | Relative path on server     |
| `mime_type`            | string   |                             |
| `file_size`            | integer  | Bytes                       |
| `description`          | text     |                             |
| `created_at`           | datetime |                             |

---

### 3.18 AutoCoverage

| Field         | Type     | Notes                    |
| ------------- | -------- | ------------------------ |
| `id`          | integer  |                          |
| `policy_id`   | integer  | FK → Policy              |
| `drivers`     | JSON     | Array of driver objects  |
| `vehicles`    | JSON     | Array of vehicle objects |
| `description` | text     |                          |
| `created_at`  | datetime |                          |
| `updated_at`  | datetime |                          |

---

### 3.19 CommercialCoverage

| Field                       | Type     | Notes                      |
| --------------------------- | -------- | -------------------------- |
| `id`                        | integer  |                            |
| `policy_id`                 | integer  | FK → Policy                |
| `insurance_company_id`      | integer  |                            |
| `liability_data`            | JSON     | Liability coverage details |
| `property_data`             | JSON     | Property coverage details  |
| `additional_coverages`      | JSON     |                            |
| `custom_coverages`          | JSON     |                            |
| `description_of_operations` | text     |                            |
| `created_at`                | datetime |                            |
| `updated_at`                | datetime |                            |

---

### 3.20 Prospect

| Field                   | Type       | Notes                                              |
| ----------------------- | ---------- | -------------------------------------------------- |
| `id`                    | integer    |                                                    |
| `customer_type`         | string     | `"personal"` or `"commercial"`                     |
| `first_name`            | string     |                                                    |
| `last_name`             | string     |                                                    |
| `company_name`          | string     |                                                    |
| `phones`                | JSON array | Same format as Client                              |
| `emails`                | JSON array |                                                    |
| `address1`              | string     |                                                    |
| `city`                  | string     |                                                    |
| `province`              | string     |                                                    |
| `status`                | string     | `new`, `contacted`, `quoted`, `won`, `lost`        |
| `source`                | string     | `referral`, `cold_call`, `web`, `walk_in`, `other` |
| `assigned_user_id`      | integer    |                                                    |
| `brokerage_id`          | integer    |                                                    |
| `branch_id`             | integer    |                                                    |
| `notes`                 | text       |                                                    |
| `converted_client_code` | string     | Set when converted to client                       |
| `created_at`            | datetime   |                                                    |

---

### 3.21 Referral

| Field                    | Type     | Notes                                                          |
| ------------------------ | -------- | -------------------------------------------------------------- |
| `id`                     | integer  |                                                                |
| `referrer_customer_code` | string   | FK → Client                                                    |
| `referred_name`          | string   |                                                                |
| `referred_phone`         | string   |                                                                |
| `referred_email`         | string   |                                                                |
| `notes`                  | text     |                                                                |
| `status`                 | string   | `new`, `contacted`, `scheduled`, `quoted`, `converted`, `lost` |
| `created_at`             | datetime |                                                                |

---

### 3.22 CommercialApplication

| Field                   | Type     | Notes                                      |
| ----------------------- | -------- | ------------------------------------------ |
| `id`                    | integer  |                                            |
| `client_customer_code`  | string   | FK → Client                                |
| `application_type`      | string   | e.g. `"contractor_with_location"` (legacy) |
| `application_type_id`   | integer  | FK → ApplicationType (new modular)         |
| `status`                | string   | `draft`, `completed`, `submitted`, `bound` |
| `form_data`             | JSON     | All wizard step data merged                |
| `generated_document_id` | integer  | FK → Document if generated                 |
| `created_by`            | string   | Username                                   |
| `submitted_at`          | datetime |                                            |
| `created_at`            | datetime |                                            |
| `updated_at`            | datetime |                                            |

---

### 3.23 Budget

| Field             | Type    | Notes                  |
| ----------------- | ------- | ---------------------- |
| `id`              | integer |                        |
| `user_id`         | integer | FK → User              |
| `category`        | string  | Budget category name   |
| `tax_category_id` | integer | FK → TaxCategory       |
| `year`            | integer |                        |
| `is_deductible`   | boolean |                        |
| `description`     | text    |                        |
| `monthly_amounts` | array   | 12 BudgetMonth objects |

---

### 3.24 BudgetMonth

| Field       | Type    | Notes |
| ----------- | ------- | ----- |
| `id`        | integer |       |
| `budget_id` | integer |       |
| `month`     | integer | 1–12  |
| `amount`    | decimal |       |
| `notes`     | text    |       |

---

### 3.25 DocumentTemplate

| Field                      | Type        | Notes                                       |
| -------------------------- | ----------- | ------------------------------------------- |
| `id`                       | integer     |                                             |
| `name`                     | string      | Unique                                      |
| `description`              | text        |                                             |
| `category`                 | string      |                                             |
| `template_filename`        | string      | Stored `.docx` filename                     |
| `template_path`            | string      | Relative path on server                     |
| `file_size`                | integer     | Bytes                                       |
| `field_mappings`           | JSON string | Database field → placeholder mapping config |
| `custom_fields`            | JSON string | Extra fields config                         |
| `is_active`                | boolean     |                                             |
| `requires_policy`          | boolean     |                                             |
| `show_coverages`           | boolean     |                                             |
| `show_certificate_holder`  | boolean     |                                             |
| `show_named_insured`       | boolean     |                                             |
| `default_filename_pattern` | string      | Filename template with variables            |
| `version`                  | integer     | Increments on each update                   |
| `uploaded_by`              | string      |                                             |
| `uploaded_at`              | datetime    |                                             |

---

### 3.26 EmailTemplate

| Field       | Type    | Notes                                            |
| ----------- | ------- | ------------------------------------------------ |
| `id`        | integer |                                                  |
| `key`       | string  | Unique identifier (e.g. `"renewal_notice"`)      |
| `name`      | string  | Display name                                     |
| `subject`   | string  | Email subject line (may contain `{{variables}}`) |
| `body`      | text    | HTML body (may contain `{{variables}}`)          |
| `is_system` | boolean | System templates cannot be deleted               |

---

### 3.27 SystemSettings

| Field         | Type    | Notes                                                             |
| ------------- | ------- | ----------------------------------------------------------------- |
| `id`          | integer |                                                                   |
| `key`         | string  | Setting key                                                       |
| `value`       | string  | Stored as string                                                  |
| `value_type`  | string  | `string`, `int`, `float`, `bool`, `json`                          |
| `category`    | string  | `documents`, `certificates`, `system`, `pagination`, `categories` |
| `description` | text    | Human-readable explanation                                        |
| `is_editable` | boolean | False = read-only                                                 |

---

## 4. Clients API

**Base path**: `/api/clients`

---

### GET `/api/clients`

List all clients with filtering, sorting, and pagination.

**Query Parameters**

| Parameter                      | Description                                                        |
| ------------------------------ | ------------------------------------------------------------------ |
| `page`                         | Page number                                                        |
| `limit`                        | Items per page (max 500, default 50)                               |
| `sort`                         | Sort field: `name`, `created_at`, `customer_code`, `total_premium` |
| `order`                        | `asc` or `desc`                                                    |
| `include`                      | Comma-separated: `policies`, `todos`, `events`                     |
| `filter[status_eq]`            | `active` or `inactive`                                             |
| `filter[customer_type_eq]`     | `personal` or `commercial`                                         |
| `filter[name_like]`            | Search by name                                                     |
| `filter[city_eq]`              | Filter by city                                                     |
| `filter[province_eq]`          | Filter by province                                                 |
| `filter[renewal_window]`       | Integer — clients with renewals in next N days                     |
| `filter[missing_auto_or_home]` | `true` — clients with no auto or home policy                       |
| `filter[total_premium_gte]`    | Minimum total premium                                              |

**Response 200**

```json
{
  "data": [
    {
      "customer_code": "100001",
      "customer_type": "personal",
      "name": "John Smith",
      "first_name": "John",
      "last_name": "Smith",
      "phones": [{ "type": "cell", "number": "416-555-1234" }],
      "emails": [{ "type": "personal", "address": "john@example.com" }],
      "address1": "123 Main St",
      "city": "Toronto",
      "province": "ON",
      "postal_code": "M1A 1A1",
      "active": true,
      "_version": 3,
      "total_premium": 4500.0,
      "created_at": "2024-01-10T10:00:00"
    }
  ],
  "total": 235,
  "page": 1,
  "per_page": 50
}
```

---

### GET `/api/clients/search`

Typeahead/autocomplete search across name, code, phone, email, and policy number.

**Query Parameters**

| Parameter | Required | Description                          |
| --------- | -------- | ------------------------------------ |
| `q`       | Yes      | Search query (minimum 2 characters)  |
| `limit`   | No       | Maximum results (default 20, max 50) |

**Response 200**

```json
[
  {
    "customer_code": "100001",
    "name": "John Smith",
    "customer_type": "personal",
    "city": "Toronto",
    "province": "ON"
  }
]
```

---

### GET `/api/clients/{customer_code}`

Get a single client.

**Query Parameters**

| Parameter | Description                                    |
| --------- | ---------------------------------------------- |
| `include` | Comma-separated: `policies`, `todos`, `events` |

**Response 200** — Client object (same as list, with optional nested data).

**Response 404**

```json
{ "error": "Client not found" }
```

---

### POST `/api/clients`

Create a new client.

**Request Body**

```json
{
  "customer_type": "personal",
  "first_name": "Jane",
  "last_name": "Doe",
  "phones": [{ "type": "cell", "number": "416-555-9876" }],
  "emails": [{ "type": "personal", "address": "jane@example.com" }],
  "address1": "456 Oak Ave",
  "city": "Ottawa",
  "province": "ON",
  "postal_code": "K1A 0A9"
}
```

**Required fields**: `customer_type` (and at minimum a name — either `first_name`/`last_name` or `company_name`)

**Response 201** — Created client object.

---

### PUT `/api/clients/{customer_code}`

Update a client. Uses **optimistic locking** — you must include the `_version` field from your last GET.

**Request Body** (all fields optional except `_version`)

```json
{
  "_version": 3,
  "phones": [{ "type": "cell", "number": "416-555-0000" }],
  "address1": "789 New St"
}
```

**Response 200** — Updated client.

**Response 409 — Version Conflict**

```json
{
  "error": "Version conflict",
  "current_version": 4,
  "provided_version": 3
}
```

Re-fetch the client and retry with the current `_version`.

---

### DELETE `/api/clients/{customer_code}`

Permanently delete a client.

**Response 200**

```json
{ "message": "Client deleted" }
```

---

### POST `/api/clients/{customer_code}/merge/{target_customer_code}`

Merge `customer_code` into `target_customer_code`. All policies, activities, and documents from source are moved to target. Source client is deleted.

**Response 200**

```json
{ "message": "Clients merged successfully" }
```

---

## 5. Policies API

**Base path**: `/api/policies`

---

### GET `/api/policies`

**Query Parameters**

| Parameter                         | Description        |
| --------------------------------- | ------------------ |
| `customer_code`                   | Filter by client   |
| `include`                         | `client`, `events` |
| `page`, `per_page`                | Pagination         |
| `filter[is_active_eq]`            | `true`/`false`     |
| `filter[insurance_company_id_eq]` | Filter by insurer  |
| `filter[line_of_business_id_eq]`  | Filter by LOB      |

**Response 200**

```json
{
  "data": [
    {
      "id": 42,
      "customer_code": "100001",
      "policy_number": "AUT-2024-001",
      "insurance_company_id": 3,
      "line_of_business_id": 1,
      "start_date": "2024-01-01",
      "expiry_date": "2025-01-01",
      "premium": 1200.0,
      "latest_premium": 1350.0,
      "commission_rate": 0.12,
      "is_active": true,
      "is_renewal": false,
      "issued_at": "2024-01-01T09:00:00",
      "has_auto_coverage": true,
      "has_commercial_coverage": false
    }
  ],
  "total": 18,
  "page": 1,
  "per_page": 25
}
```

---

### GET `/api/policies/{id}`

Get single policy with all fields.

---

### POST `/api/policies`

Create a new policy (typically as a quote — `issued_at` will be null).

**Request Body**

```json
{
  "customer_code": "100001",
  "policy_number": "HOM-2025-001",
  "insurance_company_id": 2,
  "line_of_business_id": 3,
  "start_date": "2025-03-01",
  "expiry_date": "2026-03-01",
  "premium": 950.0,
  "commission_rate": 0.15,
  "notes": "Home policy renewal"
}
```

The `branch_id` and `writing_user_id` are automatically filled from the authenticated user's JWT.

**Response 201** — Created policy object.

---

### PUT `/api/policies/{id}`

Update a policy.

> **Note**: `commission_agreement_id`, `insurance_company_id`, and `line_of_business_id` are **locked** after `issued_at` is set (i.e. after issuance) and cannot be changed.

**Request Body** (partial)

```json
{
  "premium": 1050.0,
  "notes": "Updated premium after endorsement"
}
```

---

### DELETE `/api/policies/{id}`

Delete a policy.

---

### POST `/api/policies/{id}/issue`

Issue a quoted policy (sets `issued_at` and creates the initial NBS event).

**Request Body**

```json
{
  "transaction_date": "2025-01-15",
  "statement_month": "2025-01",
  "commission_agreement_id": 5,
  "notes": "Policy issued"
}
```

All fields are optional.

**Response 200**

```json
{
  "success": true,
  "policy": { ... },
  "event": { ... }
}
```

---

### POST `/api/policies/{id}/actions`

Perform a policy lifecycle action.

**Request Body**

```json
{
  "action": "renewal",
  "start_date": "2025-03-01",
  "expiry_date": "2026-03-01",
  "premium": 1100.0,
  "commission_rate": 0.12,
  "statement_month": "2025-02",
  "transaction_date": "2025-02-15",
  "notes": "Annual renewal"
}
```

**`action` values**:

- `renewal` — Creates RWL event
- `policy_change` — Creates PCH event
- `cancel` — Creates XLC event, sets policy inactive
- `reinstate` — Creates REI event, reactivates policy
- `non_renew` — Creates NRW event
- `lapse` — Creates LAP event

**Response 200**

```json
{
  "success": true,
  "policy": { ... },
  "event": { ... }
}
```

---

## 6. Policy Events API

**Base path**: `/api/policy-events`

---

### GET `/api/policy-events`

**Query Parameters**

| Parameter         | Description                           |
| ----------------- | ------------------------------------- |
| `policy_id`       | Filter by policy                      |
| `search`          | Search by policy number               |
| `statement_month` | Filter by statement month (`YYYY-MM`) |
| `per_page`        | Items per page                        |

---

### GET `/api/policy-events/{id}`

Get single event.

---

### POST `/api/policy-events`

Create a policy event directly.

**For NBS (New Business) — also creates the Policy:**

```json
{
  "transaction_type": "NBS",
  "client_customer_code": "100001",
  "policy_number": "AUT-2025-007",
  "insurance_company_id": 2,
  "line_of_business_id": 1,
  "start_date": "2025-04-01",
  "expiry_date": "2026-04-01",
  "premium": 1400.0,
  "commission_rate": 0.12,
  "statement_month": "2025-03",
  "transaction_date": "2025-03-28"
}
```

**For all other transaction types — requires existing policy:**

```json
{
  "transaction_type": "RWL",
  "policy_id": 42,
  "start_date": "2026-04-01",
  "expiry_date": "2027-04-01",
  "premium": 1500.0,
  "commission_rate": 0.12,
  "statement_month": "2026-03"
}
```

**Response 201** — Created event.

---

### PUT `/api/policy-events/{id}`

Update event. Triggers commission recalculation.

---

### DELETE `/api/policy-events/{id}`

Delete event (soft delete).

---

## 7. Insurance Companies API

**Base path**: `/api/insurance-companies`

---

### GET `/api/insurance-companies`

**Query Parameters**: `page`, `per_page`, `active_only` (boolean)

**Response 200**

```json
{
  "data": [
    {
      "id": 1,
      "name": "Intact Insurance",
      "short_name": "Intact",
      "phones": [],
      "emails": [],
      "address1": "700 University Ave",
      "city": "Toronto",
      "province": "ON",
      "is_active": true
    }
  ],
  "total": 15
}
```

---

### GET `/api/insurance-companies/{id}`

Get single insurer.

---

### POST `/api/insurance-companies`

```json
{
  "name": "Aviva Canada",
  "short_name": "Aviva",
  "phones": [{ "type": "main", "number": "1-800-387-4518" }],
  "address1": "2206 Eglinton Ave E",
  "city": "Toronto",
  "province": "ON",
  "postal_code": "M1L 4S8"
}
```

**Response 201** — Created insurer.

---

### PUT `/api/insurance-companies/{id}`

Update insurer. Partial updates supported.

---

### DELETE `/api/insurance-companies/{id}`

**Response 409** if insurer has attached policies.

---

## 8. Lines of Business API

**Base path**: `/api/line-of-business` (legacy alias: `/api/policy-types`)

Both paths are active and serve identical data.

---

### GET `/api/line-of-business`

Returns active lines of business.

**Response 200**

```json
[
  {
    "id": 1,
    "name": "Automobile",
    "commission_rate": 0.12,
    "is_active": true,
    "business_segment": "personal",
    "coverage_type": "auto"
  },
  {
    "id": 4,
    "name": "Commercial General Liability",
    "commission_rate": 0.15,
    "is_active": true,
    "business_segment": "commercial",
    "coverage_type": "commercial"
  }
]
```

---

### POST `/api/line-of-business`

```json
{
  "name": "Cyber Liability",
  "commission_rate": 0.2,
  "business_segment": "commercial",
  "is_active": true
}
```

---

### PUT `/api/line-of-business/{id}` / DELETE `/api/line-of-business/{id}`

Standard update/delete.

---

## 9. Contacts API

**Base path**: `/api/contacts`

Contacts are certificate holders and lienholders associated with clients.

---

### GET `/api/contacts`

**Query Parameters**: `page`, `per_page`, `search`

---

### POST `/api/contacts`

```json
{
  "name": "TD Bank Financial Group",
  "address1": "55 King St W",
  "city": "Toronto",
  "province": "ON",
  "postal_code": "M5K 1A2"
}
```

---

### PUT `/api/contacts/{id}` / DELETE `/api/contacts/{id}`

Standard update/delete.

---

## 10. Client Activities API

**Base path**: `/api/activities`

---

### GET `/api/activities`

**Query Parameters**

| Parameter              | Description                                  |
| ---------------------- | -------------------------------------------- |
| `client_customer_code` | Filter by client                             |
| `status`               | `open` or `closed`                           |
| `activity_type`        | Filter by type                               |
| `priority`             | `low`, `medium`, `high`, `urgent`            |
| `include`              | `client`, `policy`, `document`, `created_by` |
| `page`, `per_page`     | Pagination                                   |

---

### GET `/api/activities/{id}`

Returns activity with all related data.

---

### POST `/api/activities`

```json
{
  "client_customer_code": "100001",
  "activity_type": "follow_up",
  "status": "open",
  "priority": "medium",
  "subject": "Renewal discussion",
  "description": "Call client about upcoming home renewal",
  "due_date": "2025-02-28",
  "follow_up_date": "2025-02-25",
  "policy_id": 42
}
```

`created_by_user_id` is automatically set from JWT.

**Response 201** — Created activity.

---

### PUT `/api/activities/{id}`

Partial update. If `status` is set to `"closed"`, `closed_at` and `closed_by_user_id` are auto-filled.

---

### DELETE `/api/activities/{id}`

Standard delete.

---

### POST `/api/activities/bulk-close`

```json
{ "activity_ids": [1, 5, 12, 23] }
```

---

### POST `/api/activities/bulk-open`

```json
{ "activity_ids": [1, 5, 12] }
```

---

### GET `/api/activities/statistics`

Returns counts for open dashboard widgets.

**Response 200**

```json
{
  "total": 145,
  "open": 42,
  "overdue": 8,
  "upcoming_7days": 15,
  "by_type": {
    "follow_up": 18,
    "call": 12,
    "manual": 7
  },
  "by_priority": {
    "urgent": 3,
    "high": 12,
    "medium": 20,
    "low": 7
  }
}
```

---

## 11. To-Do Items API

**Base path**: `/api/todos`

---

### GET `/api/todos`

**Query Parameters**

| Parameter              | Description                                                       |
| ---------------------- | ----------------------------------------------------------------- |
| `client_customer_code` | Filter by client                                                  |
| `completed`            | `true`/`false`                                                    |
| `priority`             | `low`, `medium`, `high`, `urgent`                                 |
| `category`             | `general`, `follow_up`, `renewal`, `claim`, `billing`, `document` |
| `follow_up_date`       | Filter by date `YYYY-MM-DD`                                       |
| `sort`                 | `follow_up_date` (nulls last), `created_at`, `priority`           |
| `page`, `per_page`     | Pagination                                                        |

**Response 200** — Array of TodoItem objects with computed `status` field:

- `"active"` — not completed, not overdue
- `"overdue"` — not completed, past `follow_up_date`
- `"completed"` — `completed == true`

---

### POST `/api/todos`

```json
{
  "client_customer_code": "100001",
  "title": "Send renewal documents",
  "priority": "high",
  "category": "renewal",
  "follow_up_date": "2025-03-10"
}
```

---

### GET `/api/todos/{id}` / PUT `/api/todos/{id}` / DELETE `/api/todos/{id}`

Standard CRUD.

---

## 12. Documents API

**Base path**: `/api/clients/{customer_code}/documents` and `/api/document-categories`

---

### GET `/api/document-categories`

| Parameter       | Description                                  |
| --------------- | -------------------------------------------- |
| `active_only`   | `true`/`false`                               |
| `category_type` | `client_document`, `tax_document`, `general` |

---

### POST `/api/document-categories`

```json
{
  "name": "Proof of Insurance",
  "category_type": "client_document",
  "requires_policy": true
}
```

---

### PUT `/api/document-categories/{id}` / DELETE `/api/document-categories/{id}`

DELETE returns 409 if documents exist in the category.

---

### POST `/api/document-categories/reorder`

```json
{
  "categories": [
    { "id": 1, "sort_order": 1 },
    { "id": 3, "sort_order": 2 },
    { "id": 2, "sort_order": 3 }
  ]
}
```

---

### POST `/api/document-categories/{id}/toggle-active`

Toggles the `is_active` flag.

---

### GET `/api/clients/{customer_code}/documents`

List all documents for a client.

**Response 200**

```json
{
  "data": [
    {
      "id": 7,
      "filename": "pink_slip.pdf",
      "mime_type": "application/pdf",
      "file_size": 102400,
      "document_category_id": 3,
      "policy_id": 42,
      "created_at": "2025-01-10T11:00:00"
    }
  ]
}
```

---

### POST `/api/clients/{customer_code}/documents`

Upload a document. Use `multipart/form-data`.

**Form Fields**

| Field                  | Required | Description               |
| ---------------------- | -------- | ------------------------- |
| `file`                 | Yes      | The file to upload        |
| `document_category_id` | Yes      | Category ID               |
| `policy_id`            | No       | Link to a specific policy |
| `description`          | No       | Optional description      |

**Response 201** — Created document object.

---

### GET `/api/clients/{customer_code}/documents/{doc_id}`

Download/stream the document file. Returns the raw file with appropriate `Content-Type`.

---

### DELETE `/api/clients/{customer_code}/documents/{doc_id}`

Delete document (removes file from disk).

---

## 13. Document Templates API

**Base path**: `/api/document-templates`  
**Blueprint**: `template_bp`

---

### GET `/api/document-templates`

**Query Parameters**: `category`, `is_active` (`true`/`false`), `search`, `page`, `per_page`

**Response 200**

```json
{
  "data": [
    {
      "id": 1,
      "name": "Certificate of Insurance",
      "category": "certificate",
      "template_filename": "cert_of_insurance.docx",
      "file_size": 45056,
      "is_active": true,
      "requires_policy": true,
      "field_count": 24,
      "generation_count": 142,
      "last_generated_at": "2025-01-14T15:30:00"
    }
  ],
  "total": 8
}
```

---

### GET `/api/document-templates/{id}`

Returns full template including `field_mappings` and `custom_fields` JSON.

---

### POST `/api/document-templates/upload`

Upload a new `.docx` template. Use `multipart/form-data`.

**Form Fields**

| Field                     | Required | Description          |
| ------------------------- | -------- | -------------------- |
| `file`                    | Yes      | `.docx` file         |
| `name`                    | Yes      | Template name        |
| `description`             | No       |                      |
| `category`                | No       | Default: `"general"` |
| `requires_policy`         | No       | Boolean string       |
| `show_coverages`          | No       | Boolean string       |
| `show_certificate_holder` | No       | Boolean string       |
| `show_named_insured`      | No       | Boolean string       |

**Response 201** — Template object including `extracted_variables` (Jinja2 placeholders found in the `.docx`).

---

### PUT `/api/document-templates/{id}`

Update template metadata.

```json
{
  "name": "Updated Name",
  "is_active": false,
  "description": "Updated description",
  "requires_policy": true,
  "show_coverages": true
}
```

---

### POST `/api/document-templates/{id}/generate`

Generate a filled document from the template for a specific client/policy.

> See template_management.py for full generation endpoint details. The template engine resolves database field mappings and renders the `.docx` with actual data.

---

## 14. Email Templates API

**Base path**: `/api/email-templates`  
**Blueprint**: `email_template` bp

---

### GET `/api/email-templates`

**Query Parameters**: `page` (default 1), `per_page` (default 25)

System templates listed first, then user-created.

**Response 200**

```json
{
  "data": [
    {
      "id": 1,
      "key": "renewal_notice",
      "name": "Renewal Notice",
      "subject": "Your Policy {{policy_number}} is Renewing",
      "body": "<p>Dear {{client_name}},</p>...",
      "is_system": true
    }
  ],
  "total": 12
}
```

---

### GET `/api/email-templates/{key}`

Get template by key (not ID).

---

### POST `/api/email-templates`

```json
{
  "key": "welcome_email",
  "name": "Welcome Email",
  "subject": "Welcome to {{brokerage_name}}",
  "body": "<p>Dear {{first_name}},</p><p>Thank you for choosing us.</p>"
}
```

---

### PUT `/api/email-templates/{key}`

Update `name`, `subject`, `body`. Cannot change `key` or `is_system`.

---

### DELETE `/api/email-templates/{key}`

Cannot delete system templates (returns 403).

---

### POST `/api/email-templates/{key}/reset`

Reset a system template to its factory default.

---

### GET `/api/email-templates/available-variables`

Returns all available `{{variable}}` names grouped by model (Client, Policy, InsuranceCompany).

---

## 15. Users API (self-service)

**Base path**: `/api/users`

---

### GET `/api/users/me`

Returns the authenticated user's profile including `personal_info`.

**Response 200**

```json
{
  "id": 5,
  "email": "john@brokerage.com",
  "username": "john.agent",
  "active": true,
  "is_admin": false,
  "brokerage_id": 1,
  "branch_id": 2,
  "user_level": "agent",
  "employment_type": "full_time",
  "license_number": "ON-12345",
  "license_expiry": "2026-12-31",
  "license_province": "ON",
  "roles": [{ "id": 1, "name": "agent" }],
  "personal_info": {
    "first_name": "John",
    "middle_name": "",
    "last_name": "Smith"
  }
}
```

---

### PUT `/api/users/me`

Update own profile and personal info (partial updates).

```json
{
  "username": "john.smith",
  "first_name": "John",
  "last_name": "Smith",
  "license_number": "ON-12345",
  "license_expiry": "2026-12-31"
}
```

---

### POST `/api/users/me/change-password`

```json
{
  "current_password": "oldPassword123",
  "new_password": "newPassword456",
  "confirm_password": "newPassword456"
}
```

**Response 400** if `new_password != confirm_password` or current password is wrong.

---

## 16. User Management API (admin)

**Base path**: `/api/users`  
**All endpoints require `is_admin: true` or `admin` role**

---

### GET `/api/users`

List all users.

**Query Parameters**

| Parameter  | Description                 |
| ---------- | --------------------------- |
| `search`   | Search by email or username |
| `active`   | `true`/`false`              |
| `role`     | Filter by role name         |
| `page`     | Page number                 |
| `per_page` | Items per page (max 500)    |

**Response 200**

```json
{
  "data": [{/* User objects */}],
  "total": 28,
  "page": 1,
  "per_page": 50,
  "total_pages": 1
}
```

---

### GET `/api/users/{id}`

Get user by ID (admin only).

---

### POST `/api/users`

Create a new user (admin only).

**Required**: `email`, `password`

```json
{
  "email": "new.agent@brokerage.com",
  "password": "TempPassword123!",
  "username": "new.agent",
  "is_admin": false,
  "active": true,
  "brokerage_id": 1,
  "branch_id": 2,
  "user_level": "agent",
  "employment_type": "full_time",
  "license_number": "ON-99999",
  "license_province": "ON",
  "first_name": "Emily",
  "last_name": "Chen",
  "role_ids": [1]
}
```

**Response 201**

```json
{
  "message": "User created successfully",
  "data": {/* User object */}
}
```

**Response 409** — Email or username already exists.

---

### PUT `/api/users/{id}`

Update any user (admin only). Supports all fields from POST plus `role_ids`.

---

### DELETE `/api/users/{id}`

Soft-delete (sets `active: false`). Cannot delete your own account.

---

### POST `/api/users/{id}/reset-password`

Force-reset a user's password (admin only).

```json
{ "new_password": "NewTempPassword123!" }
```

---

## 17. Organizations API

**Base path**: `/api/organizations`  
**Blueprint**: `organizations_bp`

### Brokerages

---

#### GET `/api/organizations/brokerages`

**Query Parameters**: `is_active` (boolean), `search`

---

#### POST `/api/organizations/brokerages`

```json
{
  "name": "Maple Leaf Brokerage",
  "legal_name": "Maple Leaf Insurance Brokers Inc.",
  "address": "100 Bay St, Toronto, ON M5J 2W3",
  "phone": "416-555-1000",
  "email": "info@mapleleaf.ca"
}
```

---

#### GET `/api/organizations/brokerages/{id}`

Returns brokerage with stats: `branch_count`, `user_count`, `active_policies`.

---

#### PUT `/api/organizations/brokerages/{id}` / DELETE `/api/organizations/brokerages/{id}`

DELETE blocked if brokerage has branches or users.

---

### Branches

---

#### GET `/api/organizations/branches`

**Query Parameters**: `brokerage_id`, `is_active` (boolean), `search`

---

#### POST `/api/organizations/branches`

```json
{
  "brokerage_id": 1,
  "office_code": "TOR01",
  "name": "Toronto Downtown",
  "address1": "100 King St W",
  "city": "Toronto",
  "province": "ON",
  "postal_code": "M5X 1A1",
  "phone": "416-555-5678",
  "manager_user_id": 5,
  "is_active": true
}
```

`office_code` must be unique and alphanumeric.

---

#### GET `/api/organizations/branches/{id}`

Returns branch with:

- `branch` — Branch fields
- `brokerage` — Parent brokerage
- `users` — Array of users assigned to this branch
- `stats` — `total_users`, `active_users`, `total_policies`, `monthly_premium`
- `brokerage_agreements` — BrokerageBranchAgreement list
- `user_agreements` — UserCommissionAgreement list

---

#### PUT `/api/organizations/branches/{id}`

Updatable fields: `name`, `address1`, `address2`, `city`, `province`, `postal_code`, `phone`, `email`, `manager_user_id`, `parent_branch_id`, `commission_structure_id`, `separate_accounting`, `cost_center_code`, `is_active`

---

#### DELETE `/api/organizations/branches/{id}`

Blocked if branch has users, child branches, or linked policies.

---

#### GET `/api/organizations/branches/{id}/performance`

**Query Parameters**: `year` (int), `month` (int)

**Response 200**

```json
{
  "success": true,
  "branch_id": 1,
  "period": "2025-02",
  "metrics": {
    "total_policies": 45,
    "new_business": 12,
    "renewals": 30,
    "cancellations": 3,
    "total_premium": 125000.5,
    "total_commission": 15625.06,
    "brokerage_share": 1562.51,
    "branch_share": 3906.27,
    "agents_share": 10156.28
  },
  "top_agents": [
    {
      "user_id": 5,
      "username": "john.agent",
      "policies": 12,
      "premium": 35000.0,
      "commission": 4200.0
    }
  ]
}
```

---

### Brokerage-Branch Commission Agreements

---

#### GET `/api/organizations/branches/{id}/agreements/brokerage`

**Query Parameters**: `include_inactive` (boolean, default false)

---

#### POST `/api/organizations/branches/{id}/agreements/brokerage`

```json
{
  "transaction_type": "NBS",
  "brokerage_percentage": 25.0,
  "effective_date": "2025-01-01",
  "end_date": null,
  "notes": "Standard NBS split"
}
```

`transaction_type`: `NBS` or `RWL`  
`brokerage_percentage`: 0–100

---

#### PUT `/api/organizations/branches/{id}/agreements/brokerage/{agr_id}`

Partial update. Same fields as POST.

---

#### DELETE `/api/organizations/branches/{id}/agreements/brokerage/{agr_id}`

Soft-deactivates (sets `is_active: false`).

---

### User Commission Agreements

---

#### GET `/api/organizations/branches/{id}/agreements/users`

**Query Parameters**: `include_inactive` (boolean)

---

#### POST `/api/organizations/branches/{id}/agreements/users`

```json
{
  "user_id": 5,
  "transaction_type": "NBS",
  "user_percentage": 70.0,
  "effective_date": "2025-01-01"
}
```

---

#### PUT `/api/organizations/branches/{id}/agreements/users/{agr_id}`

Partial update. Same fields as POST.

---

#### DELETE `/api/organizations/branches/{id}/agreements/users/{agr_id}`

Soft-deactivates.

---

#### GET `/api/organizations/users/unassigned`

Returns active users not assigned to any branch.

---

## 18. Commissions API

**Base path**: `/api/commissions`  
**Blueprint**: `commissions_bp`

---

### Commission Structures

---

#### GET `/api/commissions/structures`

**Query Parameters**: `is_active`, `is_default`, `user_id`, `branch_id`, `search`

---

#### POST `/api/commissions/structures`

Percentages for brokerage + branch + user must sum to 100.

```json
{
  "code": "STD-NBS",
  "name": "Standard New Business",
  "brokerage_percentage": 10.0,
  "branch_percentage": 20.0,
  "user_percentage": 70.0,
  "transaction_types": "NBS",
  "effective_date": "2025-01-01",
  "is_active": true,
  "is_default": false,
  "notes": "Standard NBS structure"
}
```

**Response 400** if percentages don't sum to 100.

---

#### GET `/api/commissions/structures/{id}`

Returns structure with usage stats (how many events use it).

---

#### PUT `/api/commissions/structures/{id}`

Partial update. Same fields as POST.

---

#### DELETE `/api/commissions/structures/{id}`

Soft-deactivates the structure.

---

#### POST `/api/commissions/structures/preview`

Preview commission calculation with a structure before saving.

```json
{
  "structure_id": 3,
  "premium": 1500.0,
  "commission_rate": 0.12
}
```

**Response 200**

```json
{
  "success": true,
  "preview": {
    "total_commission": 180.0,
    "brokerage_amount": 18.0,
    "branch_amount": 36.0,
    "user_amount": 126.0
  }
}
```

---

### Company Agreements

---

#### GET `/api/commissions/agreements`

**Query Parameters**: `insurance_company_id`, `line_of_business_id`, `is_active` (boolean)

---

#### POST `/api/commissions/agreements`

```json
{
  "insurance_company_id": 2,
  "line_of_business_id": 1,
  "commission_rate": 0.125,
  "effective_date": "2025-01-01",
  "end_date": null,
  "label": "Standard Auto",
  "transaction_types": "NBS,RWL",
  "priority": 1,
  "notes": "2025 agreement"
}
```

Required: `insurance_company_id`, `line_of_business_id`, `commission_rate`, `effective_date`

---

#### GET `/api/commissions/agreements/{id}`

Returns agreement details.

---

#### PUT `/api/commissions/agreements/{id}`

Updatable: `commission_rate`, `line_of_business_id`, `effective_date`, `end_date`, `transaction_types`, `priority`, `notes`, `label`

---

#### DELETE `/api/commissions/agreements/{id}`

Hard-delete. Clears `commission_agreement_id` on any policies/events that reference it first.

---

#### PUT `/api/commissions/agreements/{id}/end`

```json
{
  "end_date": "2025-12-31",
  "notes": "Contract terminated"
}
```

---

#### POST `/api/commissions/agreements/conflicts`

Check for date-overlap conflicts before creating an agreement.

```json
{
  "insurance_company_id": 2,
  "line_of_business_id": 1,
  "effective_date": "2025-01-01",
  "end_date": "2025-12-31",
  "transaction_types": "NBS"
}
```

**Response 200**

```json
{
  "success": true,
  "has_conflicts": false,
  "conflicts": []
}
```

---

### Commission Calculations

---

#### POST `/api/commissions/calculate`

Calculate commission for a policy event.

```json
{
  "policy_event_id": 123,
  "user_id": 5
}
```

**Response 200**

```json
{
  "success": true,
  "calculation": {
    "id": 88,
    "policy_event_id": 123,
    "total_commission": 180.0,
    "brokerage_amount": 18.0,
    "branch_amount": 36.0,
    "user_amount": 126.0
  }
}
```

---

#### POST `/api/commissions/recalculate`

Bulk recalculate for a date range.

```json
{
  "start_date": "2025-01-01",
  "end_date": "2025-01-31",
  "user_id": null,
  "branch_id": null,
  "force": false
}
```

`force: true` — recalculate even if calculation already exists.

**Response 200**

```json
{
  "success": true,
  "results": {
    "success": 45,
    "failed": 2,
    "skipped": 10,
    "errors": ["Event 99: No active agreement found"]
  }
}
```

---

#### GET `/api/commissions/calculations/{id}`

Get a single calculation record.

---

#### GET `/api/commissions/calculations/by-user/{user_id}`

**Query Parameters**: `start_date`, `end_date`

**Response 200**

```json
{
  "success": true,
  "user_id": 5,
  "calculations": [...],
  "summary": {
    "total_policies": 25,
    "total_premium": 50000.00,
    "total_commission": 6500.00,
    "total_agent_share": 4225.00
  }
}
```

---

#### GET `/api/commissions/calculations/by-branch/{branch_id}`

**Query Parameters**: `period` (`YYYY-MM`, default: current month)

**Response 200**

```json
{
  "success": true,
  "branch_id": 1,
  "period": "2025-02",
  "summary": {
    "total_policies": 150,
    "total_premium": 300000.0,
    "total_commission": 37500.0,
    "brokerage_share": 3750.0,
    "branch_share": 9375.0,
    "agents_share": 24375.0
  }
}
```

---

## 19. Insurer Statements API

**Base path**: `/api/statements`  
**Blueprint**: `statements_bp`

Workflow: Create → Add Items → Auto-Match → Manual-Match unmatched → Reconcile

---

### POST `/api/statements/`

Create a statement header.

```json
{
  "insurance_company_id": 2,
  "statement_month": "2025-02",
  "statement_date": "2025-03-15",
  "reported_premium": 450000.0,
  "reported_commission": 56250.0,
  "notes": "February 2025 statement"
}
```

---

### GET `/api/statements/`

**Query Parameters**: `insurance_company_id`, `statement_month`, `status`, `page`, `per_page`

---

### GET `/api/statements/{id}`

Returns statement with all items.

---

### DELETE `/api/statements/{id}`

Blocked if status is `reconciled`.

---

### POST `/api/statements/{id}/items`

Add line items. Accepts a single object or an array.

```json
[
  {
    "raw_policy_number": "AUT-2024-001",
    "raw_commission": 144.0,
    "raw_transaction_type": "RWL",
    "raw_premium": 1200.0,
    "raw_insured_name": "John Smith"
  },
  {
    "raw_policy_number": "HOM-2024-007",
    "raw_commission": 210.0,
    "raw_transaction_type": "NBS"
  }
]
```

---

### DELETE `/api/statements/{id}/items/{item_id}`

Blocked if item is reconciled.

---

### PATCH `/api/statements/{id}/items/{item_id}`

Edit raw fields on an unmatched item.

---

### POST `/api/statements/{id}/auto-match`

Runs automated matching on all unmatched items. Matches by policy number.

**Response 200**

```json
{
  "success": true,
  "matched": 18,
  "unmatched": 3
}
```

---

### POST `/api/statements/{id}/items/{item_id}/match`

Manually match an item to a policy event.

```json
{
  "policy_event_id": 456,
  "notes": "Manually matched — slight policy number variation"
}
```

---

### POST `/api/statements/{id}/items/{item_id}/unmatch`

Remove a match (resets `match_status` to `unmatched`).

---

### POST `/api/statements/{id}/reconcile`

Finalize the statement. Writes `COMMISSION_RECEIVED` ledger entries.

```json
{ "allow_unmatched": false }
```

`allow_unmatched: true` — proceed even if some items are still unmatched.

**Response 400** if `allow_unmatched: false` and unmatched items exist.

---

### GET `/api/statements/{id}/summary`

Returns statement statistics.

---

## 20. Prospects API

**Base path**: `/api/prospects`  
**Blueprint**: `prospects_bp`

---

### GET `/api/prospects`

**Query Parameters**: `status`, `assigned_user_id`, `brokerage_id`, `branch_id`, `search`, `page`, `per_page`

---

### POST `/api/prospects`

```json
{
  "customer_type": "personal",
  "first_name": "Alice",
  "last_name": "Martin",
  "phones": [{ "type": "cell", "number": "647-555-4321" }],
  "emails": [{ "type": "personal", "address": "alice@example.com" }],
  "status": "new",
  "source": "referral",
  "notes": "Referred by John Smith (100001)"
}
```

Required: firstName + lastName OR `company_name`

---

### GET `/api/prospects/{id}` / PUT `/api/prospects/{id}` / DELETE `/api/prospects/{id}`

Standard CRUD.

---

### POST `/api/prospects/{id}/convert`

Convert a prospect to a full Client record.

**Response 200**

```json
{
  "success": true,
  "client": {/* new Client object */},
  "customer_code": "100242"
}
```

The prospect's `status` is set to `"won"` and `converted_client_code` is populated.

---

## 21. Referrals API

**Base path**: `/api/referrals`  
**Blueprint**: `referral_bp`

---

### GET `/api/referrals`

**Query Parameters**: `filter[status_eq]`, `filter[referrer_customer_code_eq]`, `page`, `per_page`

---

### POST `/api/referrals`

```json
{
  "referrer_customer_code": "100001",
  "referred_name": "Bob Johnson",
  "referred_phone": "416-555-7890",
  "referred_email": "bob@example.com",
  "notes": "Needs home and auto"
}
```

---

### GET `/api/referrals/{id}` / PUT `/api/referrals/{id}` / DELETE `/api/referrals/{id}`

Standard CRUD.

---

## 22. Renewals API

**Base path**: `/api/renewals`  
**Blueprint**: `renewals_bp`

---

### GET `/api/renewals`

Policies expiring in a given month that do not yet have a renewal event.

**Query Parameters**

| Parameter  | Required | Description                           |
| ---------- | -------- | ------------------------------------- |
| `month`    | Yes      | `YYYY-MM` — the expiry month to check |
| `page`     | No       |                                       |
| `per_page` | No       |                                       |

**Response 200**

```json
{
  "terms": [...],
  "month": "2025-03",
  "count": 12,
  "total": 12,
  "page": 1,
  "per_page": 25
}
```

---

## 23. Auto Coverage API

**Base path**: `/api/policies/{id}/auto-coverage`

---

### GET `/api/policies/{id}/auto-coverage`

Returns auto coverage for a policy, or 404 if none exists.

---

### POST `/api/policies/{id}/auto-coverage`

Create auto coverage (if none exists).

```json
{
  "drivers": [
    {
      "name": "John Smith",
      "date_of_birth": "1985-06-15",
      "license_number": "S5100-12345-60615",
      "license_province": "ON",
      "years_licensed": 18
    }
  ],
  "vehicles": [
    {
      "year": 2020,
      "make": "Honda",
      "model": "Civic",
      "vin": "1HGBH41JXMN109186",
      "use": "pleasure",
      "km_per_year": 15000
    }
  ]
}
```

---

### PUT `/api/policies/{id}/auto-coverage`

Update existing auto coverage. Same body as POST.

---

### DELETE `/api/policies/{id}/auto-coverage`

Delete auto coverage.

---

### GET `/api/auto-coverages`

List all auto coverages. **Query Parameters**: `policy_id`

---

### GET `/api/auto-coverages/{id}`

Get auto coverage by ID.

---

### POST `/api/auto-coverage/extract-pdf`

Extract auto coverage data from a PDF (uses AI extraction). `multipart/form-data`.

**Form Fields**: `file` — PDF file

**Response 200**

```json
{
  "success": true,
  "drivers": [...],
  "vehicles": [...],
  "coverages": [...]
}
```

---

## 24. Commercial Coverage API

**Base path**: `/api/policies/{id}/commercial-coverage`

---

### GET `/api/policies/{id}/commercial-coverage`

Returns commercial coverage or 404.

---

### POST `/api/policies/{id}/commercial-coverage`

```json
{
  "insurance_company_id": 3,
  "description_of_operations": "General contracting and renovation",
  "liability_data": {
    "commercial_general_liability": true,
    "cgl_limit": 2000000,
    "products_completed_operations": true
  },
  "property_data": {
    "building": false,
    "contents": true,
    "contents_limit": 100000
  },
  "additional_coverages": {},
  "custom_coverages": []
}
```

---

### PUT `/api/policies/{id}/commercial-coverage`

Update existing coverage. Same body as POST (partial supported).

---

### DELETE `/api/policies/{id}/commercial-coverage`

Delete commercial coverage.

---

### GET `/api/commercial-coverages` / GET `/api/commercial-coverages/{id}`

List all / Get by ID.

---

## 25. Commercial Applications API

**Base path**: `/api/commercial-applications`

---

### GET `/api/commercial-applications`

**Query Parameters**: `client_code`, `status`, `application_type`, `limit` (default 50), `offset`

---

### POST `/api/commercial-applications`

```json
{
  "client_customer_code": "100001",
  "application_type_id": 1,
  "form_data": {},
  "status": "draft"
}
```

---

### GET `/api/commercial-applications/{id}`

**Query Parameters**: `include_document` (`true`/`false`) — include generated document info

---

### PUT `/api/commercial-applications/{id}`

Update application. `form_data` is **deep-merged** (existing keys preserved unless overwritten).

```json
{
  "form_data": {
    "business_info": {
      "company_name": "ABC Contractors Ltd.",
      "years_in_business": 10
    }
  },
  "status": "draft"
}
```

**Status transitions**: `draft` → `completed` → `submitted` → `bound`

Setting `status: "submitted"` auto-sets `submitted_at` timestamp.

---

### DELETE `/api/commercial-applications/{id}`

Only draft applications can be deleted.

---

### POST `/api/commercial-applications/{id}/duplicate`

Creates a copy in `draft` status.

---

### POST `/api/commercial-applications/{id}/generate`

Generate a filled Word document from the application.

```json
{ "uploaded_by": "john.agent" }
```

**Response 200**

```json
{
  "success": true,
  "document_path": "docs/clientdocuments/100001/...",
  "document": {/* Document object */}
}
```

---

### GET `/api/commercial-applications/{id}/download`

Download the generated `.docx` file.

---

### GET `/api/clients/{customer_code}/commercial-applications`

List all commercial applications for a specific client.

---

## 26. Dashboard API

**Base path**: `/api/dashboard`

---

### GET `/api/dashboard/stats`

Commission and premium statistics.

**Query Parameters**

| Parameter | Description                                         |
| --------- | --------------------------------------------------- |
| `month`   | Single month `YYYY-MM`                              |
| `year`    | Full year `YYYY`                                    |
| `months`  | Comma-separated months: `"2025-01,2025-02,2025-03"` |

**Response 200**

```json
{
  "newbusinesspremium": 45000.0,
  "newbusinesscommission": 5400.0,
  "renewalpremium": 120000.0,
  "renewalcommission": 14400.0,
  "totalpremium": 165000.0,
  "totalcommission": 19800.0
}
```

---

### GET `/api/dashboard/card-stats`

KPI counts for the dashboard.

**Response 200**

```json
{
  "totalClients": 235,
  "activeClients": 218,
  "totalPolicies": 642,
  "activePolicies": 589,
  "openActivities": 42,
  "overdueFollowups": 8
}
```

---

### GET `/api/dashboard/cross-sell-opportunities`

Clients with exactly one active policy (potential for cross-selling). Returns up to 10.

---

### GET `/api/dashboard/vip-clients`

Clients with total premium over $15,000.

---

## 27. Analytics API

**Base path**: `/api/analytics`

---

### GET `/api/analytics/book-of-business`

Returns the authenticated agent's active book of business, broken down by insurer and LOB. Uses a 12-month rolling window.

**Query Parameters**

| Parameter            | Default | Description                      |
| -------------------- | ------- | -------------------------------- |
| `active_only`        | `true`  | Only non-expired policies        |
| `include_unassigned` | `true`  | Include policies without insurer |

**Response 200**

```json
{
  "date_range": {
    "from": "2024-01-14",
    "to": "2025-01-14"
  },
  "agent": {
    "id": 5,
    "name": "John Smith"
  },
  "summary": {
    "total_policies": 48,
    "total_premium": 72000.0,
    "total_commission": 8640.0,
    "company_count": 6,
    "personal": {
      "count": 35,
      "premium": 42000.0,
      "commission": 5040.0
    },
    "commercial": {
      "count": 13,
      "premium": 30000.0,
      "commission": 3600.0
    }
  },
  "companies": [
    {
      "id": 1,
      "name": "Intact Insurance",
      "policy_count": 18,
      "total_premium": 30000.0,
      "total_commission": 3600.0,
      "lines_of_business": [
        {
          "name": "Automobile",
          "policy_count": 12,
          "total_premium": 18000.0,
          "total_commission": 2160.0
        }
      ]
    }
  ]
}
```

---

### GET `/api/analytics/earnings`

Fiscal year earnings breakdown.

**Fiscal Year Definition**: December statement month (paid Jan) through November statement month (paid Dec).  
Example: Fiscal Year 2025 = statement months Dec 2024 – Nov 2025.

**Query Parameters**

| Parameter     | Default    | Description                |
| ------------- | ---------- | -------------------------- |
| `fiscal_year` | Current FY | Integer year               |
| `group_by`    | `month`    | `month`, `quarter`, `year` |

**Response 200**

```json
{
  "fiscal_year": 2025,
  "summary": {
    "new_business_total": 5200.0,
    "renewal_total": 9800.0,
    "grand_total": 15000.0
  },
  "monthly": [
    {
      "month": "2025-01",
      "new_business": 850.0,
      "renewal": 1200.0,
      "total": 2050.0,
      "policy_count": 14
    }
  ],
  "lob_breakdown": {
    "Automobile": {
      "new_business": 2400.0,
      "renewal": 4800.0,
      "count": 22
    }
  },
  "company_breakdown": {
    "Intact Insurance": {
      "new_business": 1800.0,
      "renewal": 3600.0,
      "count": 18
    }
  }
}
```

---

## 28. Budget API

**Base path**: `/api/budgets`

All budget data is **scoped to the authenticated user** — users can only see and modify their own budgets.

---

### GET `/api/budgets`

**Query Parameters**

| Parameter                  | Description                                                  |
| -------------------------- | ------------------------------------------------------------ |
| `include_monthly`          | `true`/`false` — include 12-month breakdown (default: false) |
| `year`                     | Filter by year                                               |
| `sort`                     | `category`, `year`, `created_at`                             |
| `order`                    | `asc` / `desc`                                               |
| `page`, `limit`            | Pagination (optional — omit for full list)                   |
| `filter[year_eq]`          | e.g. `2025`                                                  |
| `filter[is_deductible_eq]` | `true`/`false`                                               |

---

### GET `/api/budgets/{id}`

**Query Parameters**: `include_monthly` (default: `true`)

---

### POST `/api/budgets`

```json
{
  "category": "Advertising",
  "tax_category_id": 1,
  "year": 2025,
  "is_deductible": true,
  "description": "Digital advertising spend",
  "initial_amount": 500.0
}
```

`initial_amount` is applied to all 12 months as the starting value.

**Response 201** — Budget object with monthly breakdown.

---

### PUT `/api/budgets/{id}`

Update budget metadata (not monthly amounts — use the month endpoint for that).

---

### PUT `/api/budgets/{id}/monthly/{month}`

Update a specific month's amount.

`month` = 1–12

**Query Parameters**: `rollover=true` — apply this amount to all remaining months (month N through 12)

```json
{
  "amount": 750.0,
  "notes": "Increased for summer campaign"
}
```

---

### DELETE `/api/budgets/{id}`

Delete budget and all monthly records.

---

## 29. Tax Categories API

**Base path**: `/api/tax-categories`

---

### GET `/api/tax-categories`

Returns active tax categories for budget/T2125 classification.

**Response 200**

```json
[
  { "title": "Advertising", "value": 1 },
  { "title": "Business tax, fees, licences", "value": 2 },
  { "title": "Insurance", "value": 7 }
]
```

---

## 30. System Settings API

**Base path**: `/api/system-settings`  
**Admin required for all endpoints**

---

### GET `/api/system-settings`

**Query Parameters**

| Parameter              | Description                                                       |
| ---------------------- | ----------------------------------------------------------------- |
| `category`             | `documents`, `certificates`, `system`, `pagination`, `categories` |
| `include_non_editable` | `true`/`false` (default: `true`)                                  |
| `search`               | Search in key or description                                      |
| `page`, `per_page`     | Pagination                                                        |

If `category` is specified: returns flat `{category, data, total, ...}`.  
Otherwise: returns grouped by category `{data: {category: [...], ...}, total, ...}`.

---

### GET `/api/system-settings/{id}`

Get single setting.

---

### PUT `/api/system-settings/{id}`

Update a setting value.

```json
{ "value": "50" }
```

The value is automatically cast to the setting's `value_type` (`int`, `float`, `bool`, `json`, `string`).

**Response 403** if `is_editable: false`.

---

## 31. Error Reference

| HTTP Status | Meaning               | Common Cause                                                                        |
| ----------- | --------------------- | ----------------------------------------------------------------------------------- |
| 400         | Bad Request           | Missing required field, invalid value, business rule violation                      |
| 401         | Unauthorized          | Missing or invalid JWT token                                                        |
| 403         | Forbidden             | Authenticated but insufficient permissions                                          |
| 404         | Not Found             | Record does not exist                                                               |
| 409         | Conflict              | Optimistic locking version mismatch; duplicate unique field; foreign key constraint |
| 413         | Payload Too Large     | File upload exceeds server limit (50 MB default)                                    |
| 422         | Unprocessable Entity  | Marshmallow schema validation failure                                               |
| 500         | Internal Server Error | Unexpected server error                                                             |

### Optimistic Locking (409)

Only applies to Client updates. Always re-fetch the record and retry.

```json
{
  "error": "Version conflict",
  "current_version": 5,
  "provided_version": 3
}
```

---

## 32. Enumeration Quick Reference

### Transaction Types (PolicyEvent)

| Code  | Description   |
| ----- | ------------- |
| `NBS` | New Business  |
| `RWL` | Renewal       |
| `PCH` | Policy Change |
| `XLC` | Cancellation  |
| `REI` | Reinstatement |
| `NRW` | Non-Renewal   |
| `LAP` | Lapse         |

### Client Types

- `personal`
- `commercial`

### Activity Types

`manual`, `follow_up`, `call`, `meeting`, `note`, `email_sent`, `policy_change`, `policy_renewal`, `policy_cancellation`, `document_generated`, `document_uploaded`, `certificate_issued`

### Activity / Todo Priority

`low`, `medium`, `high`, `urgent`

### Todo Category

`general`, `follow_up`, `renewal`, `claim`, `billing`, `document`

### User Level

`agent`, `branch_manager`, `regional_manager`, `corporate`

### Employment Type

`full_time`, `part_time`, `contractor`, `commission_only`

### Prospect Status

`new`, `contacted`, `quoted`, `won`, `lost`

### Prospect Source

`referral`, `cold_call`, `web`, `walk_in`, `other`

### Referral Status

`new`, `contacted`, `scheduled`, `quoted`, `converted`, `lost`

### Commercial Application Status

`draft`, `completed`, `submitted`, `bound`

### Insurer Statement Status

`uploaded`, `in_review`, `reconciled`, `discrepancy`

### Statement Item Match Status

`unmatched`, `auto`, `manual`

### Business Segment (LineOfBusiness)

`personal`, `commercial`

### Coverage Type (LineOfBusiness)

`auto`, `commercial`, `null` (for non-classified)

### Document Category Type

`client_document`, `tax_document`, `general`

### BillingLedger Entry Type

`PREMIUM_DUE`, `PREMIUM_RECEIVED`, `COMMISSION_EARNED`, `COMMISSION_RECEIVED`, `ADJUSTMENT`, `REFUND`

### System Settings Category

`documents`, `certificates`, `system`, `pagination`, `categories`

---

_Document generated from source analysis of Flask backend. Verify endpoint field requirements against actual server responses during integration testing._
