# Prospects to Clients Unification Plan

## Goal

Replace the separate prospect pipeline with a single client-based workflow.

A prospect will become a client record with a lifecycle flag, rather than a separate record that later gets copied into a client.

---

## Stage 1 — Add client lifecycle fields

### Objective

Add prospect-specific lifecycle fields to the client model so the same record can represent either a prospect or a client.

### Changes

- Add to Client model in models.py:
  - is_prospect (boolean)
  - lifecycle_status (string)
  - source (string, optional)
  - prospect_stage (string, optional)
  - converted_from_prospect_id (nullable integer, optional)

### Acceptance criteria

- Client rows can be created as prospects without needing a separate Prospect record.
- Existing client flows remain unaffected.

---

## Stage 2 — Add a client-based quote model

### Objective

Move quote/X-date functionality to the client model so the same record can hold both prospect quotes and real client quotes.

### Changes

- Create a new quote model in models.py keyed by client_customer_code.
- Fields should include:
  - id
  - client_customer_code
  - lob
  - x_date
  - current_insurer
  - current_premium
  - quoted_premium
  - quote_date
  - quote_valid_until
  - status
  - notes
  - lob_data
  - created_at / updated_at

### Acceptance criteria

- Quotes can be created and edited directly against a client account.
- The quote model supports the same X-date workflow currently used for prospects.

---

## Stage 3 — Update the prospects API to use clients

### Objective

Make the /prospects API operate on Client records instead of a separate Prospect model.

### Changes

- Update app/api/prospects.py so that:
  - listing prospects filters Client rows where is_prospect = true
  - creating a prospect creates a Client row with is_prospect = true
  - updating a prospect updates the same Client row
  - quote CRUD works through the new client quote model

### Acceptance criteria

- The existing /prospects endpoints continue to work from the frontend.
- No separate Prospect table is required for new prospect creation.

---

## Stage 4 — Update schemas and response shape

### Objective

Expose the new client lifecycle and quote fields through the API.

### Changes

- Update app/api/schemas.py to include:
  - is_prospect
  - lifecycle_status
  - source
  - prospect_stage
  - client quotes in the API response shape used by the frontend

### Acceptance criteria

- Frontend can load prospect data and quote data from the updated API response.

---

## Stage 5 — Update the frontend prospect experience

### Objective

Keep the existing prospect UI but switch it to the new client-based backend.

### Changes

- Update frontend-primevue/src/services/prospectsApi.ts to use the new client-based API.
- Update the prospect pages to treat the data as client records:
  - frontend-primevue/src/pages/prospects/ProspectsPage.vue
  - frontend-primevue/src/pages/prospects/ProspectFormPage.vue
  - frontend-primevue/src/pages/prospects/XDatesPage.vue

### Acceptance criteria

- The prospect list page shows client records flagged as prospects.
- The prospect form edits a client record directly.
- X-dates are driven by client quotes.

---

## Stage 6 — Remove the prospect conversion flow

### Objective

Eliminate the old “convert prospect to client” copy workflow.

### Changes

- Remove or simplify the prospect conversion endpoint in app/api/prospects.py.
- Conversion becomes a state change:
  - is_prospect becomes false
  - lifecycle_status becomes client
  - same client record remains in place

### Acceptance criteria

- Creating a prospect no longer requires a separate conversion step.
- A prospect becomes a client simply by changing lifecycle state.

---

## Stage 7 — Update X-date and automation logic

### Objective

Make X-dates and renewals depend on the client quote model.

### Changes

- Update the X-date dashboard and any automation or reminder logic to read from the new client quote table.
- Remove dependency on ProspectQuote.

### Acceptance criteria

- Quotes still drive upcoming X-date reminders.
- The logic works for prospects and clients without a separate prospect table.

---

## Stage 8 — Validate and clean up

### Objective

Verify the new workflow end to end before removing any old code.

### Changes

- Smoke-test:
  - create a prospect client
  - add a quote
  - verify X-date appears
  - change lifecycle to client
- After validation, remove legacy Prospect/ProspectQuote usage if desired.

### Acceptance criteria

- The unified client workflow works in the app.
- No old prospect-only record flow is required for new work.

---

## Implementation order

1. Stage 1
2. Stage 2
3. Stage 3
4. Stage 4
5. Stage 5
6. Stage 6
7. Stage 7
8. Stage 8

---

## Notes

This plan assumes no old prospect data needs to be migrated, since you indicated the existing prospect data was never pushed to production.

---

## Completion status (2026-07-29)

All 8 stages are complete:

- Stages 1-4: Client lifecycle fields, ClientQuote model, prospects API on Client, schemas/response shape.
- Stage 5: Frontend (`prospectsApi.ts`, `ProspectsPage.vue`, `ProspectFormPage.vue`, `ProspectQuoteDialog.vue`) updated to string customer_code ids and the simplified convert flow.
- Stage 6: Conversion is a pure state flip on the same Client row (no copy, no seeded policies).
- Stage 7: X-dates and marketing automations (`welcome`, `prospect_x_date` triggers in `app/api/marketing.py`) read from `Client`/`ClientQuote`, not the legacy `Prospect`/`ProspectQuote` tables.
- Stage 8: End-to-end smoke tested (prospect CRUD, quotes, x-dates, convert, marketing automations). Dead `ProspectSchema`/`ProspectQuoteSchema` removed from `app/api/schemas.py`. Legacy `Prospect`/`ProspectQuote` model classes and DB tables are left in place (unused, not dropped) since no app code references them anymore and dropping tables wasn't explicitly requested.

The important architectural change is:

- prospect = client with is_prospect = true
- client = client with is_prospect = false
