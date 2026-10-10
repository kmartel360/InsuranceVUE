# QA Test Plan — Commercial Applications, Binding & Commercial Coverage V2

**Audience:** Manual testers / brokers doing UAT.
**Goal:** Catch usability problems and functional errors in the commercial application wizard, the quote→bound-policy binding flow, and the new Commercial Coverage V2 module before they reach production.

## How to use this document

- Work through each test case in order within a section — later cases often depend on data created earlier (e.g. you need a quote before you can bind it).
- Record a result for every case: **Pass**, **Fail**, or **Blocked** (couldn't attempt it because something upstream failed).
- For any **Fail**, capture: the exact steps that triggered it, the full error message/toast text, the browser console error (F12 → Console) if there is one, and a screenshot.
- Use a **fresh test Account** (client) for this pass so you don't corrupt real client data — create one named something like `QA TEST — <your name> — <date>`.
- "Expected" describes correct behavior. If actual behavior differs in *any* way (wrong wording, wrong color, silently doing nothing, wrong redirect), it's a Fail — don't just check for "did it crash".

| Field | Value |
|---|---|
| Tester name | |
| Date | |
| Environment (dev / staging / prod) | |
| Browser + version | |

---

## Section A — Commercial Application Wizard

### A1. Starting a new application from a client's Accounts page

| # | Steps | Expected Result | Pass/Fail | Notes |
|---|---|---|---|---|
| A1.1 | Open the test Account → find the action to start a new Commercial Application. | An ApplicationType picker appears (list of configured application types, e.g. "Contractors Liability"). | | |
| A1.2 | Pick an ApplicationType. | Wizard loads with a step list (stepper) matching that type's configured steps. Step 1 is shown by default. | | |
| A1.3 | Navigate away without saving, then return to the application. | Prompted to confirm losing changes, OR changes are preserved — whichever is intended, it should be consistent and never silently discard data without warning. | | |

### A2. Starting a new application as a commercial quote (linked to a Policy)

| # | Steps | Expected Result | Pass/Fail | Notes |
|---|---|---|---|---|
| A2.1 | From the test Account, create a new Policy with a commercial Line of Business via "New Policy". | You're routed straight into the Commercial Application wizard for that policy (`/commercial-application/policy/:policyId`). | | |
| A2.2 | If no ApplicationType is linked yet, the picker should appear first. | Selecting a type links it to the policy and loads the wizard. | | |
| A2.3 | Reload the page / navigate back into this same policy's application later. | The same, already-selected ApplicationType and all previously entered data loads — it does NOT re-prompt for a type or lose data. | | |
| A2.4 | Check the page header/status indicator. | Shows the application is in "quote" state (not yet bound) — e.g. a status tag, and a **Bind & Issue Policy** button is visible instead of "Submit Application". | | |

### A3. Filling out dynamic wizard steps

| # | Steps | Expected Result | Pass/Fail | Notes |
|---|---|---|---|---|
| A3.1 | On Step 1, enter text/number/date/select/checkbox fields across a few different field types. | All inputs accept and retain values; no console errors. | | |
| A3.2 | Find a field with a dependent/conditional field (e.g. "subcontractors hired" → extra fields appear). | Toggling the controlling field shows/hides the dependent fields immediately, and hidden fields' stale values don't silently get submitted. | | |
| A3.3 | Find a repeater/table section (e.g. revenue breakdown). | Add Row / remove row works; totals (if any) recalculate correctly. | | |
| A3.4 | Enter an obviously invalid value in a typed field (e.g. letters in a currency field, a past date where a future date is expected if applicable). | Reasonable client-side validation or graceful handling — no crash, no silently saved garbage value. | | |
| A3.5 | Click through **Next** across all steps to the last step. | Stepper advances correctly; the step indicator reflects current position; browser back button doesn't put the form in a broken state. | | |
| A3.6 | Click **Previous** from a later step. | Returns to the prior step with previously entered data intact. | | |

### A4. Save Draft

| # | Steps | Expected Result | Pass/Fail | Notes |
|---|---|---|---|---|
| A4.1 | Partially fill the form (don't complete all steps) and click **Save Draft**. | Success toast; no required-field errors block a draft save. | | |
| A4.2 | Refresh the browser. | All previously saved draft data reloads correctly, including table/repeater rows and conditional-field state. | | |
| A4.3 | Save Draft twice in a row quickly (double-click). | No duplicate application records created; no error. | | |

### A5. Submitting a standalone application (not policy-linked)

| # | Steps | Expected Result | Pass/Fail | Notes |
|---|---|---|---|---|
| A5.1 | Complete all required fields across all steps, reach the last step, click **Submit Application**. | Status changes to "submitted"; `submitted_at` timestamp set; success toast/redirect. | | |
| A5.2 | Leave a required field blank and try to submit. | Blocked with a clear message pointing at the missing field/step — not a generic/unhelpful error. | | |
| A5.3 | After submitting, try to edit the application again. | Confirm the intended behavior (locked vs. still editable) is actually what happens — flag if it silently allows edits to a "submitted" record with no warning. | | |

### A6. Document generation from an application

| # | Steps | Expected Result | Pass/Fail | Notes |
|---|---|---|---|---|
| A6.1 | From a filled-in application, generate/preview the Word document export. | Document downloads/opens and reflects the entered answers at the correct placeholders — spot check at least 10 fields across different steps. | | |
| A6.2 | Leave several optional fields blank, generate again. | Blank fields render as empty/blank in the doc, not literal `{{placeholder}}` text or `None`/`null`. | | |
| A6.3 | Fields with special characters (apostrophes, `&`, quotes, long text) render correctly in the generated document. | No mangled characters, no broken document. | | |

---

## Section B — Binding / Issuing a Policy from an Application

> Precondition for all of Section B: you have a commercial quote Policy (A2) with its linked CommercialApplication filled in with at least basic data.

### B1. Bind & Issue Policy — happy path

| # | Steps | Expected Result | Pass/Fail | Notes |
|---|---|---|---|---|
| B1.1 | On the quote's application page, click **Bind & Issue Policy**. | A confirmation/detail step (if any) appears for insurer, line of business, commission agreement, billing type, premium, start/expiry dates, named insureds. | | |
| B1.2 | Fill in all bind fields with valid data, including a commission agreement that has all 3 required tiers configured (insurer agreement, brokerage↔branch, user). Confirm. | Success — policy becomes active/issued; application status flips to "bound"; you're shown the issued policy. | | |
| B1.3 | Open the Policy record directly. | `policy_status` = `active`, `issued_at` is set, premium/dates/insurer/LOB match what was entered at bind time. | | |
| B1.4 | Check the policy's commission/ledger data (Commissions tab or statement). | An NBS transaction/event exists with calculated commission amounts — not blank/zero unless genuinely zero. | | |
| B1.5 | Check named insureds on the policy. | Any named insureds selected during bind now appear linked to the policy. | | |

### B2. Bind validation / error cases

| # | Steps | Expected Result | Pass/Fail | Notes |
|---|---|---|---|---|
| B2.1 | Attempt to bind with no commission agreement selected (or one missing a required tier — e.g. no `UserCommissionAgreement` for the writing user). | Clear 400-style error naming the missing agreement tier — not a 500 / stack trace / blank white screen. | | |
| B2.2 | Attempt to bind with an invalid/garbled date (if the UI allows typing a raw date). | Rejected with "Invalid date format" or equivalent — not a silent crash. | | |
| B2.3 | Attempt to bind twice in a row (double-click the Bind button, or bind, then try again on the same page without refreshing). | Second attempt is blocked with "Policy is already issued" / "not a quote" — does NOT create duplicate NBS events or double-count commission. | | |
| B2.4 | Attempt to bind a policy with no CommercialApplication linked (edge case — may not be reachable via UI, but try via an application you've unlinked if possible). | Clear error, no server crash. | | |

### B3. Revert to Quote

| # | Steps | Expected Result | Pass/Fail | Notes |
|---|---|---|---|---|
| B3.1 | On a bound application/policy, click **Revert to Quote** (if available to your role). | Confirmation prompt before reverting (this is a destructive-ish action). | | |
| B3.2 | Confirm the revert. | Policy returns to quote state; application status reverts off "bound"; verify no orphaned commission ledger entries are left behind from the original bind. | | |
| B3.3 | Re-bind after reverting. | Works cleanly a second time with fresh data — no leftover stale state from the first bind. | | |

---

## Section C — Commercial Coverage V2 (new structured coverage module)

> ⚠️ This module is a standalone test build and is **not yet linked from the sidebar/nav**. Navigate directly by URL: `/commercial-coverage-v2/new` to create, or `/commercial-coverage-v2/<id>` for an existing record.

### C1. Creating a coverage record

| # | Steps | Expected Result | Pass/Fail | Notes |
|---|---|---|---|---|
| C1.1 | Go to `/commercial-coverage-v2/new`. Fill in the Business Profile card (description, construction type, year built, square footage, employees, occupancy type, sprinklered). | All fields accept input without error. | | |
| C1.2 | Click **Create Coverage Record**. | Record is created, you're redirected to `/commercial-coverage-v2/<new-id>`, and the full tabbed coverage editor appears (Property, Liability, Automobile, Multi-Peril, Business Interruption, Equipment Breakdown, Crime, Cyber, Legal, Additional/Custom). | | |

### C2. Entering coverage details across tabs

| # | Steps | Expected Result | Pass/Fail | Notes |
|---|---|---|---|---|
| C2.1 | Add at least one location under the **Property** tab, filling in several fields (building limit, deductible, flood/earthquake checkboxes, etc.). | Values persist in the UI; **Add Location** / remove-location controls work correctly, including removing a location that was just added before any save. | | |
| C2.2 | Fill in several fields in **Liability** (CGL limit/deductible, hold-harmless clause, umbrella limit, etc). | Values retained; currency fields format sensibly; checkboxes toggle correctly. | | |
| C2.3 | Repeat for Automobile, Multi-Peril, Business Interruption, Equipment Breakdown, Crime, Cyber, Legal tabs — enter at least one field each. | No tab-switching data loss — switching tabs and coming back preserves unsaved in-progress edits. | | |
| C2.4 | Click **Save**. | Success toast; reload the page (`F5`) and confirm every field entered across every tab persisted correctly, including nested JSON category data and the location row. | | |

### C3. Pull from Application

> Precondition: the coverage record's `commercial_application_id` must already be linked to a CommercialApplication (this currently has to be set when the coverage record is created/linked on the backend — there is no in-page application picker yet).

| # | Steps | Expected Result | Pass/Fail | Notes |
|---|---|---|---|---|
| C3.1 | Open a coverage record that has a linked application. Confirm the **Pull from Application** button is visible. | Button only appears when a linked application exists — confirm it's absent for a coverage record with no linked application. | | |
| C3.2 | Click **Pull from Application**. | A summary dialog appears listing "Mapped" fields (with the value pulled in) and "Left as Default" fields (fields the application never asked about). | | |
| C3.3 | Close the dialog and inspect the coverage tabs. | Fields listed as "Mapped" now show the pulled-in values in the actual form fields (page data refreshed automatically). | | |
| C3.4 | Check the Liability tab specifically for the 4 bundled items (Personal & Advertising Injury, Pollution Liability, Non-Owned Automobile, Hired Automobile). | These should remain at their existing default values and appear in "Left as Default" with an explanatory note — they must NOT be silently overwritten/inferred. | | |
| C3.5 | Manually change a previously-mapped field's value, then click **Pull from Application** again. | Re-running is safe (idempotent) — it re-applies the application's current data to the mapped fields again; fields you'd manually customized that aren't part of the mapping are left untouched. | | |

### C4. Make a Change workflow

| # | Steps | Expected Result | Pass/Fail | Notes |
|---|---|---|---|---|
| C4.1 | From a saved coverage record, click **Make a Change**. | Navigates to the change page, showing a before/after editing view plus a change session summary panel. | | |
| C4.2 | Edit a few fields across different categories (e.g. a liability limit, a location's building limit, add a new location). | Changes are reflected live; the session panel should show a running diff of what's changed vs. the "before" snapshot. | | |
| C4.3 | Try removing a location you just added locally (before committing). | Removes cleanly with no API error, since it's local-only until commit. | | |
| C4.4 | Set an effective date, optionally add notes, leave "Generate Document" checked, and click **Commit**. | Success dialog appears showing the change summary (human-readable list of what changed), and (if a change-letter template is configured) a **View Letter** button to open the generated document. | | |
| C4.5 | Click **View Letter** (if present). | Opens the generated document in a new tab; document content accurately reflects the changes made (field-by-field before → after). | | |
| C4.6 | If no template is configured, confirm the commit still succeeds gracefully (just without a document) rather than failing the whole change. | Change is recorded even though doc generation couldn't run. | | |
| C4.7 | Click **Done**, return to the coverage page. | The coverage record now reflects all committed changes. | | |
| C4.8 | Navigate to view change history, if available on the coverage page. | All committed changes appear in the log with correct effective dates and summaries. | | |

### C5. Data integrity / edge cases

| # | Steps | Expected Result | Pass/Fail | Notes |
|---|---|---|---|---|
| C5.1 | Enter extreme values (very large currency amounts, 0, negative numbers where they shouldn't be allowed). | Reasonable validation or graceful acceptance — no crash. | | |
| C5.2 | Leave every field blank and attempt to Save. | Should succeed (all fields are optional on a draft) without forcing fake data. | | |
| C5.3 | Open the same coverage record in two browser tabs, edit and save in one, then try saving a change in the other. | Confirm what actually happens (overwrite / conflict message) — flag if the second save silently destroys the first tab's changes with no warning. | | |

---

## Section D — Cross-cutting checks (apply across all of A/B/C)

| # | Check | Expected Result | Pass/Fail | Notes |
|---|---|---|---|---|
| D1 | Permissions: attempt each flow as a non-admin / limited-role user if your system has roles. | Access is appropriately restricted or allowed per the intended permission model — no flow silently fails or 500s due to auth. | | |
| D2 | Network hiccup: use browser devtools to throttle/offline mid-save. | A clear error/toast appears; no silent data loss; retry works once connectivity returns. | | |
| D3 | Long text / special characters (emoji, non-English text, very long strings) in free-text fields. | No crashes, no mangled display, no truncation that loses meaning without warning. | | |
| D4 | Browser refresh mid-action (e.g. mid-bind, mid-commit). | No duplicate records created on retry; the UI recovers to a sane state on reload. | | |
| D5 | Audit trail: confirm the `X-Operator` / created-by / updated-by values recorded for actions in this plan match the actual tester, not blank or a wrong user. | | | |

---

## Summary

| Section | Total Cases | Pass | Fail | Blocked |
|---|---|---|---|---|
| A — Wizard | 19 | | | |
| B — Binding | 11 | | | |
| C — Coverage V2 | 20 | | | |
| D — Cross-cutting | 5 | | | |

List all Fail/Blocked case IDs with a one-line summary here for triage:

-
