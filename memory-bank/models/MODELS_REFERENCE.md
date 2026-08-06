# Models & Schemas Quick Reference

All models: `models.py` (root). All schemas: `app/api/schemas.py`.
**Always verify exact column names here before writing any query, migration, or delete logic.**

---

## models.py — Line Index

| Model                        | Line | Table                           | Key notes                               |
| ---------------------------- | ---- | ------------------------------- | --------------------------------------- |
| `LineOfBusiness`             | 11   | `policy_type`                   | name, code                              |
| `Budget`                     | 33   | `budget`                        | year, brokerage_id                      |
| `BudgetMonth`                | 71   | `budget_month`                  | budget_id, month, amounts               |
| `VehicleExpense`             | 104  | `vehicle_expense`               | user_id, date, amount                   |
| `HomeOfficeExpense`          | 218  | `home_office_expense`           |                                         |
| `HomeOfficeSettings`         | 293  | `home_office_settings`          |                                         |
| `PersonalInfo`               | 315  | `personal_info`                 | user_id                                 |
| `TodoItem`                   | 350  | `todo_items`                    | client_customer_code, completed         |
| `ClientActivity`             | 394  | `client_activity`               | client_customer_code, related_policy_id |
| `Referral`                   | 486  | `referral`                      | status                                  |
| `EmailTemplate`              | 523  | `email_template`                |                                         |
| `Client`                     | 552  | `client`                        | PK=customer_code (6-digit str), NOT int |
| `Policy`                     | 660  | `policy`                        | see detail below                        |
| `PolicyEvent`                | 818  | `policy_event`                  | see detail below                        |
| `Contact`                    | 942  | `contact`                       |                                         |
| `InsuranceCompany`           | 957  | `insurance_company`             |                                         |
| `CommercialCoverage`         | 976  | `commercial_coverage`           | policy_id                               |
| `AutoCoverage`               | 1008 | `auto_coverage`                 | policy_id                               |
| `Role`                       | 1038 | `roles`                         |                                         |
| `User`                       | 1048 | `users`                         | is_admin, branch_id                     |
| `ClientDocument`             | 1118 | `client_document`               |                                         |
| `TaxCategory`                | 1155 | `tax_category`                  |                                         |
| `TaxBracket`                 | 1181 | `tax_bracket`                   |                                         |
| `TaxProfile`                 | 1200 | `tax_profile`                   |                                         |
| `TokenBlacklist`             | 1295 | `token_blacklist`               |                                         |
| `RefreshToken`               | 1317 | `refresh_tokens`                |                                         |
| `AuditLog`                   | 1338 | `audit_log`                     |                                         |
| `DocumentCategory`           | 1540 | `document_category`             | category_type                           |
| `DocumentTemplate`           | 1575 | `document_template`             |                                         |
| `DocumentGenerationLog`      | 1618 | `document_generation_log`       |                                         |
| `Document`                   | 1641 | `document`                      | client_customer_code, policy_id         |
| `SystemSettings`             | 1786 | `system_settings`               | key/value store                         |
| `CommAppDocumentTemplate`    | 1842 | `comm_app_document_template`    |                                         |
| `FormComponent`              | 1882 | `form_component`                |                                         |
| `WizardStep`                 | 1923 | `wizard_step`                   |                                         |
| `StepComponents`             | 1976 | `step_components`               |                                         |
| `CoverageType`               | 2010 | `coverage_type`                 |                                         |
| `ApplicationType`            | 2049 | `application_type`              |                                         |
| `CommercialApplication`      | 2091 | `commercial_application`        | form_data (JSON), status                |
| `Brokerage`                  | 2174 | `brokerages`                    |                                         |
| `Branch`                     | 2250 | `branches`                      | brokerage_id                            |
| `CommissionStructure`        | 2335 | `commission_structures`         | brokerage/branch/user % must total 100  |
| `CommissionCalculation`      | 2422 | `commission_calculations`       | policy_id, policy_event_id              |
| `CommissionCompanyAgreement` | 2503 | `commission_company_agreements` | effective_date, end_date                |
| `BrokerageBranchAgreement`   | 2633 | `brokerage_branch_agreements`   |                                         |
| `UserCommissionAgreement`    | 2701 | `user_commission_agreements`    |                                         |
| `BillingLedger`              | 2776 | `billing_ledger`                | policy_id, policy_event_id              |
| `InsurerStatement`           | 2868 | `insurer_statements`            |                                         |
| `StatementItem`              | 2960 | `statement_items`               | policy_event_id (ondelete=SET NULL)     |
| `Prospect`                   | 3035 | `prospects`                     |                                         |

---

## Policy — Column Detail (line 660)

| Column                    | Type                                     | Nullable | Default          | Notes                                                      |
| ------------------------- | ---------------------------------------- | -------- | ---------------- | ---------------------------------------------------------- |
| `id`                      | Integer PK                               | no       | —                |                                                            |
| `client_customer_code`    | String(6) FK→client                      | no       | —                | 6-digit string, NOT int                                    |
| `policy_number`           | String(64)                               | no       | —                |                                                            |
| `line_of_business_id`     | Integer FK→policy_type                   | yes      | —                |                                                            |
| `insurance_company_id`    | Integer FK→insurance_company             | yes      | —                |                                                            |
| `commission_agreement_id` | Integer FK→commission_company_agreements | yes      | SET NULL         |                                                            |
| `start_date`              | Date                                     | no       | —                |                                                            |
| `expiry_date`             | Date                                     | yes      | —                |                                                            |
| `is_renewal`              | Boolean                                  | yes      | False            | legacy; prefer `term_type`                                 |
| `term_type`               | String(10)                               | yes      | `'NBS'`          | **'NBS' or 'RWL' — authoritative**                         |
| `premium`                 | Numeric(12,2)                            | yes      | —                | inception premium                                          |
| `latest_premium`          | Numeric(12,2)                            | yes      | —                | current premium after PCH/RII                              |
| `actual_commission`       | Numeric(12,2)                            | yes      | —                | agent's commission share                                   |
| `commission_rate`         | Numeric(5,4)                             | yes      | —                |                                                            |
| `is_active`               | Boolean                                  | yes      | True             | False = cancelled                                          |
| `billing_type`            | String(20)                               | no       | `'company_bill'` | `'agency_bill'` or `'company_bill'`                        |
| `policy_status`           | String(20)                               | no       | `'active'`       | `active\|cancelled\|lapsed\|non_renewed\|expired\|renewed` |
| `cancellation_date`       | Date                                     | yes      | —                | effective date for XLC                                     |
| `issued_at`               | DateTime                                 | yes      | NULL             | NULL = quote; set = issued                                 |
| `branch_id`               | Integer FK→branches                      | yes      | —                |                                                            |
| `writing_user_id`         | Integer FK→users                         | yes      | —                |                                                            |
| `servicing_user_id`       | Integer FK→users                         | yes      | —                |                                                            |
| `_version`                | Integer                                  | no       | 1                | optimistic locking                                         |
| `last_statement_date`     | Date                                     | yes      | —                |                                                            |
| `created_at`              | Date                                     | yes      | today            |                                                            |
| `updated_at`              | Date                                     | yes      | today            |                                                            |

**`policy_status` lifecycle**: `active` → `renewed` (old term when new term created) / `cancelled` / `lapsed` / `non_renewed`

**`term_type` rule**: Always `'NBS'` or `'RWL'`. Never query `is_renewal` directly — derive with `term_type == 'RWL'`. Set at creation; do NOT leave NULL.

---

## PolicyEvent — Column Detail (line 818)

| Column                      | Type                                     | Nullable | Default  | Notes                                                            |
| --------------------------- | ---------------------------------------- | -------- | -------- | ---------------------------------------------------------------- |
| `id`                        | Integer PK                               | no       | —        |                                                                  |
| `policy_id`                 | Integer FK→policy                        | no       | —        |                                                                  |
| `client_customer_code`      | String(6) FK→client                      | yes      | —        |                                                                  |
| `policy_number`             | String(64)                               | yes      | —        | denormalized                                                     |
| `transaction_type`          | String(32)                               | yes      | —        | **NBS\|RWL\|PCH\|REI\|XLC\|NRW\|LAP\|END**                       |
| `start_date`                | Date                                     | yes      | —        | term start (use for ordering inception events)                   |
| `expiry_date`               | Date                                     | yes      | —        |                                                                  |
| `transaction_date`          | Date                                     | yes      | —        | paperwork date (≠ start_date)                                    |
| `statement_month`           | String(7)                                | yes      | —        | `YYYY-MM`; filter with `LIKE 'YYYY-MM%'`                         |
| `line_of_business_id`       | Integer FK→policy_type                   | yes      | —        |                                                                  |
| `insurance_company_id`      | Integer FK→insurance_company             | yes      | —        |                                                                  |
| `premium`                   | Numeric(12,2)                            | yes      | —        |                                                                  |
| `commission_rate`           | Numeric(5,4)                             | yes      | —        |                                                                  |
| `actual_commission`         | Numeric(12,2)                            | yes      | —        |                                                                  |
| `commission_calculation_id` | Integer FK→commission_calculations       | yes      | —        | **must be NULLed before deleting CommissionCalculations**        |
| `commission_agreement_id`   | Integer FK→commission_company_agreements | yes      | SET NULL |                                                                  |
| `transaction_category`      | String(20)                               | yes      | —        | inception\|endorsement\|reinstatement\|cancellation\|non_renewal |
| `notes`                     | Text                                     | yes      | —        |                                                                  |
| `branch_id`                 | Integer FK→branches                      | yes      | SET NULL |                                                                  |
| `writing_user_id`           | Integer FK→users                         | yes      | SET NULL |                                                                  |
| `deleted_at`                | Date                                     | yes      | —        | soft-delete; always filter `deleted_at IS NULL`                  |
| `created_at`                | Date                                     | yes      | today    |                                                                  |
| `updated_at`                | Date                                     | yes      | today    |                                                                  |

**Transaction type classification**:

- `NBS` → new business inception
- `RWL` → renewal inception
- `PCH` → mid-term premium change
- `REI` → reinstatement
- `XLC` → cancellation
- `NRW` → non-renewal (exclude from earnings)
- `LAP` → lapse (exclude from earnings)
- `END` → endorsement

**FK delete order** (hard-delete a policy):

1. NULL `StatementItem.policy_event_id` / `policy_id`
2. NULL `PolicyEvent.commission_calculation_id`
3. DELETE `CommissionCalculation` (filter by `policy_id`)
4. DELETE `BillingLedger` (filter by `policy_id`)
5. DELETE `ClientActivity` (filter by `related_policy_id`)
6. DELETE `PolicyEvent` rows
7. DELETE `Policy`

---

## Client — Column Detail (line 552)

| Column                                                    | Type         | Nullable | Notes                                        |
| --------------------------------------------------------- | ------------ | -------- | -------------------------------------------- |
| `customer_code`                                           | String(6) PK | no       | 6-digit string — **NOT an integer**          |
| `customer_type`                                           | String(16)   | yes      | `'personal'` or `'commercial'`               |
| `name`                                                    | String(128)  | no       |                                              |
| `first_name`, `last_name`                                 | String(64)   | yes      |                                              |
| `first_name_2`, `last_name_2`                             | String(64)   | yes      | second person                                |
| `phones`                                                  | JSON         | yes      | `[{type, number}]` — use over legacy `phone` |
| `emails`                                                  | JSON         | yes      | `[{type, email}]` — use over legacy `email`  |
| `address1`, `address2`, `city`, `province`, `postal_code` | String       | yes      | use over legacy `address`                    |
| `active`                                                  | Boolean      | yes      | True                                         |
| `brokerage_id`, `branch_id`, `writing_user_id`            | FK           | yes      | SET NULL                                     |
| `_version`                                                | Integer      | no       | 1 — optimistic locking                       |

---

## CommissionCalculation — Column Detail (line 2422)

| Column             | Type                                     | Notes                                                            |
| ------------------ | ---------------------------------------- | ---------------------------------------------------------------- |
| `id`               | Integer PK                               |                                                                  |
| `policy_id`        | Integer FK→policy                        |                                                                  |
| `policy_event_id`  | Integer FK→policy_event                  | **policy_event references this — NULL event FK before deleting** |
| `brokerage_amount` | Numeric(12,2)                            |                                                                  |
| `branch_amount`    | Numeric(12,2)                            |                                                                  |
| `user_amount`      | Numeric(12,2)                            | agent's share                                                    |
| `total_commission` | Numeric(12,2)                            |                                                                  |
| `structure_id`     | Integer FK→commission_structures         |                                                                  |
| `agreement_id`     | Integer FK→commission_company_agreements |                                                                  |

---

## CommissionCompanyAgreement — Column Detail (line 2503)

| Column                 | Type                             | Notes                                      |
| ---------------------- | -------------------------------- | ------------------------------------------ |
| `id`                   | Integer PK                       |                                            |
| `insurance_company_id` | Integer FK                       |                                            |
| `line_of_business_id`  | Integer FK                       |                                            |
| `structure_id`         | Integer FK→commission_structures |                                            |
| `commission_rate`      | Numeric(5,4)                     |                                            |
| `effective_date`       | Date                             | start of agreement window                  |
| `end_date`             | Date                             | NULL = currently active; set = deactivated |

**Deactivation**: set `end_date` — do NOT hard-delete active agreements. Hard-delete must first NULL `Policy.commission_agreement_id` and `PolicyEvent.commission_agreement_id`.

---

## StatementItem — Column Detail (line 2960)

| Column                 | Type                    | Notes                                        |
| ---------------------- | ----------------------- | -------------------------------------------- |
| `policy_event_id`      | Integer FK→policy_event | `ondelete=SET NULL` — NULLed on event delete |
| `policy_id`            | Integer FK→policy       | `ondelete=SET NULL`                          |
| `insurer_statement_id` | Integer FK              |                                              |

---

## app/api/schemas.py — Line Index

| Schema                        | Line | Model                   | Notes                                               |
| ----------------------------- | ---- | ----------------------- | --------------------------------------------------- |
| `ClientSchema`                | 6    | `Client`                |                                                     |
| `PolicySchema`                | 93   | `Policy`                | includes `term_type`, `is_renewal`, `policy_status` |
| `PolicyEventSchema`           | 162  | `PolicyEvent`           |                                                     |
| `InsuranceCompanySchema`      | 190  | `InsuranceCompany`      |                                                     |
| `LineOfBusinessSchema`        | 208  | `LineOfBusiness`        |                                                     |
| `ContactSchema`               | 226  | `Contact`               |                                                     |
| `TodoItemSchema`              | 241  | `TodoItem`              |                                                     |
| `ClientActivitySchema`        | 265  | `ClientActivity`        |                                                     |
| `PersonalInfoSchema`          | 364  | `PersonalInfo`          |                                                     |
| `UserSchema`                  | 387  | `User`                  |                                                     |
| `BudgetMonthSchema`           | 417  | `BudgetMonth`           |                                                     |
| `BudgetSchema`                | 431  | `Budget`                |                                                     |
| `VehicleExpenseSchema`        | 460  | `VehicleExpense`        |                                                     |
| `HomeOfficeExpenseSchema`     | 492  | `HomeOfficeExpense`     |                                                     |
| `DocumentTemplateSchema`      | 516  | `DocumentTemplate`      |                                                     |
| `DocumentGenerationLogSchema` | 541  | `DocumentGenerationLog` |                                                     |
| `ReferralSchema`              | 563  | `Referral`              |                                                     |
| `EmailTemplateSchema`         | 585  | `EmailTemplate`         |                                                     |
| `TaxCategorySchema`           | 601  | `TaxCategory`           |                                                     |
| `TaxProfileSchema`            | 617  | `TaxProfile`            |                                                     |
| `SystemSettingsSchema`        | 659  | `SystemSettings`        |                                                     |
| `CommercialApplicationSchema` | 676  | `CommercialApplication` |                                                     |
| `CommercialCoverageSchema`    | 694  | `CommercialCoverage`    |                                                     |
| `AutoCoverageSchema`          | 873  | `AutoCoverage`          |                                                     |
| `DocumentCategorySchema`      | 891  | `DocumentCategory`      |                                                     |
| `DocumentSchema`              | 908  | `Document`              |                                                     |
| `AuditLogSchema`              | 939  | `AuditLog`              |                                                     |
| `PolicyActionSchema`          | 1001 | —                       | action request input                                |
| `BrokerageSchema`             | 1314 | `Brokerage`             |                                                     |
| `BranchSchema`                | 1342 | `Branch`                |                                                     |
| `CommissionStructureSchema`   | 1379 | `CommissionStructure`   |                                                     |
| `CommissionCalculationSchema` | 1405 | `CommissionCalculation` |                                                     |

---

## Common FK Gotchas

| Mistake                                     | Correct                                                                                      |
| ------------------------------------------- | -------------------------------------------------------------------------------------------- |
| `Policy.customer_code`                      | `Policy.client_customer_code`                                                                |
| `PolicyEvent.effective_date`                | `PolicyEvent.start_date` (coverage start) OR `PolicyEvent.transaction_date` (paperwork date) |
| `policy_event.statement_month = 'YYYY-MM'`  | Filter with `LIKE 'YYYY-MM%'` — field can be `YYYY-MM` or `YYYY-MM-DD`                       |
| Deleting `CommissionCalculation` directly   | NULL `PolicyEvent.commission_calculation_id` first                                           |
| Deleting `CommissionCompanyAgreement`       | NULL `Policy.commission_agreement_id` + `PolicyEvent.commission_agreement_id` first          |
| `Client.id`                                 | `Client.customer_code` — Client PK is a 6-char string                                        |
| Classifying NBS/RWL via `policy.is_renewal` | Use `policy.term_type == 'RWL'`                                                              |
