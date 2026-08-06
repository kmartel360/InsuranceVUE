# Client Management UI Redesign

## The Problem

Client data is currently edited in three separate, inconsistent places:

| Where               | Component                         | Edits What                                                  | Issues                                                                                        |
| ------------------- | --------------------------------- | ----------------------------------------------------------- | --------------------------------------------------------------------------------------------- |
| Actions menu → Edit | `ClientFormDialog` (edit mode)    | Client-level name, phones, emails, address                  | Duplicates data that also lives on AccountMember; unclear what "phone" is the source of truth |
| Member card → Edit  | `ClientMembersCard` inline dialog | AccountMember fields (name, DOB, phones, emails, addresses) | Separate dialog with different layout; no Google data visible                                 |
| Google sync         | `GoogleContactSyncDialog`         | Both directions — App ↔ Google                              | Third edit path, triggered from a completely different part of the UI                         |

Beyond the UI friction, there is a **data model structural issue** that causes confusion:

---

## Structural Issue: Redundant Fields on `Client`

The `Client` model carries contact fields that logically belong on `AccountMember`:

```
Client
├── first_name, last_name          ← duplicates AccountMember.first_name/last_name (primary insured)
├── first_name_2, last_name_2      ← duplicate of second AccountMember
├── company_name, contact          ← duplicates entity AccountMember.company_name
├── phone, email                   ← legacy single fields (deprecated)
├── phones[], emails[]             ← JSON arrays — duplicated on AccountMember
├── address, address1, address2,   ← duplicated on AccountMember.addresses[]
│   city, province, postal_code
└── notes
```

`AccountMember` then also has `phones[]`, `emails[]`, `addresses[]`, and `notes` — the same data in two places. The `ClientDetailPage` currently cascades: tries entity member → primary member → falls back to `Client.*` columns.

### What `Client` Should Own

Only the administrative shell:

- `customer_code` (PK)
- `customer_type` (personal / commercial)
- `name` (computed display name — derived, not edited directly)
- `active`
- `notes` (account-level notes, separate from member notes)
- Broker assignment: `brokerage_id`, `branch_id`, `writing_user_id`
- `created_at`, `updated_at`, `_version`

### What `AccountMember` Already Correctly Owns

- `first_name`, `last_name`, `dob`
- `company_name` (entity type)
- `phones[]`, `emails[]`, `addresses[]`
- `notes`
- `is_primary`
- `google_contact_id` → link to `GoogleContact`

### Plan for Legacy Fields

Do **not** migrate or delete the legacy `Client` columns now — that requires a migration + audit of all API endpoints. Instead:

1. The new UI **stops writing** to `Client.phones`, `Client.emails`, `Client.address*`, `Client.first_name`, etc.
2. All reads cascade as today (AccountMember first, Client fallback).
3. A future migration phase can backfill AccountMember from Client legacy fields and nullify the Client columns.

---

## Google Contact Linkage Model

```
GoogleContact (one per google resource name per user)
  └── matched_member_id → AccountMember (canonical link, set when match approved)

AccountMember
  └── google_contact_id → GoogleContact (reverse link)

GoogleContactClient (junction — one Google contact can link to multiple client files)
  ├── google_contact_id
  └── customer_code
```

A person may appear in multiple client files (e.g. Eduard is both a personal client and a director on a commercial file). The junction table handles this. The `AccountMember.google_contact_id` is the live sync link per member.

---

## Target UI Architecture

### Two Drawers, One Page

All editing stays on `ClientDetailPage`. Two PrimeVue `Drawer` components slide in from the right:

```
ClientDetailPage
├── ClientEditDrawer      (account-level settings)
└── MemberEditDrawer      (all member editing + Google sync)
```

No dialogs for editing. No separate navigation.

---

### `ClientEditDrawer` (new — `components/clients/ClientEditDrawer.vue`)

**Trigger:** Actions menu → "Edit Account"
**Width:** 440px
**Saves to:** `Client` record + primary `AccountMember` name fields

**Fields:**

| Section           | Fields                                           |
| ----------------- | ------------------------------------------------ |
| Account           | Customer Code (read-only) · Active toggle        |
| Identity          | _Personal:_ Primary insured first + last name    |
|                   | _Commercial:_ Company name                       |
| Account Notes     | Textarea (account-level notes, not member notes) |
| Broker Assignment | Brokerage · Branch · Writing User                |

**Sub-actions (within drawer):**

- "Change Customer Code" → inline confirmation step
- "Merge Client" → opens existing MergeClientDialog
- "Deactivate / Reactivate" → confirmation inline

**Removed from this drawer:** phones, emails, address — those all live on AccountMember now.

---

### `MemberEditDrawer` (new — `components/clients/MemberEditDrawer.vue`)

**Trigger:**

- Member card → "Edit" button
- "Add Member" button (any type)
- Creates new or edits existing `AccountMember`

**Width:**

- **480px** — no Google contact linked
- **840px** — member linked to a Google contact (two-column layout)

**Layout when Google-linked (two columns):**

```
┌─────────────────────────┬──────────────────────────────┐
│  APP DATA (editable)    │  GOOGLE DATA (read-only)     │
├─────────────────────────┼──────────────────────────────┤
│ First name: [Eduard  ]  │ Eduard            [← Use]    │
│ Last name:  [Munteanu]  │ Munteanu          [← Use]    │
│ DOB:        [1985-...] │ 1985-06-01        [← Use]    │
│ Phone:      [416-...  ] │ 416-555-9012      [← Use]    │
│ Email:      [...      ] │ e@example.com     [← Use]    │
│ Address:    [...      ] │ 123 Main St ON    [← Use]    │
└─────────────────────────┴──────────────────────────────┘
```

The `[← Use]` button copies the Google value into the App form field. On save, a "Sync changes back to Google" checkbox in the footer optionally pushes the saved App data back to Google.

**Form fields:**

| Section   | Fields                                   | Notes                                                        |
| --------- | ---------------------------------------- | ------------------------------------------------------------ |
| Type      | member_type (entity / insured / contact) | Commercial only                                              |
| Identity  | company_name                             | Entity only                                                  |
|           | first_name, last_name                    | Non-entity                                                   |
|           | relationship                             | Select from `MemberRelationshipType` API                     |
|           | date_of_birth                            | DatePicker                                                   |
| Contact   | phones[]                                 | type + number, multi-entry                                   |
|           | emails[]                                 | type + email, multi-entry                                    |
| Addresses | addresses[]                              | type, is_primary, address1, address2, city, province, postal |
| Flags     | is_primary                               | Checkbox — auto-clears other primaries of same type          |
| Notes     | notes                                    | Textarea                                                     |

**Google section (header area):**

- _Linked:_ Badge showing Google contact name + "Unlink" button
- _Not linked:_ "Link to Google Contact" button → search/select modal

**Footer:**

- Save · Cancel · Delete (danger, with confirm)
- _When Google-linked:_ "Sync saved changes to Google" checkbox

---

### `ClientMembersCard.vue` (modified — strip inline form dialog)

The member card display stays the same visually. The ~200-line inline member form Dialog is removed.

**Before:** Edit button → opens inline Dialog inside the card component  
**After:** Edit button → `$emit('edit-member', member)` → parent opens `MemberEditDrawer`

**Changes:**

- Remove: `memberFormVisible`, `editingMember`, `memberForm` state
- Remove: `saveMember()`, `deleteMember()`, address copy logic, the `<Dialog>` block
- Remove: `ClientFormDialog` import
- Add emits: `edit-member(member)`, `add-member(memberType?: string)`
- Keep: member card display, Google link/unlink badge rendering, `@client-changed` emit

---

### `ClientDetailPage.vue` (modified — wire both drawers)

**Changes:**

- Remove: `showEditDialog`, `ClientFormDialog` import/usage
- Add: `showClientDrawer`, `showMemberDrawer`, `editingMember` state
- Wire: Actions menu "Edit Account" → `showClientDrawer = true`
- Wire: `@edit-member` from ClientMembersCard → `editingMember = member; showMemberDrawer = true`
- Wire: `@add-member` from ClientMembersCard → `editingMember = null; showMemberDrawer = true`
- Wire: `@saved` from both drawers → `load()`
- Render both drawers at page level (not inside the card)

---

### `ClientFormDialog.vue` (modified — remove edit mode)

The create-new-client flow remains unchanged. The edit mode block is removed entirely (replaced by `ClientEditDrawer`).

---

### `GoogleContactSyncDialog.vue` (keep for other pages)

The component stays because `ContactsPage.vue` and `GoogleContactsPage.vue` still use it for the bulk Google sync workflow. It is no longer used from `ClientDetailPage` — that use case moves into `MemberEditDrawer`.

---

## Implementation Order

```
Phase 1 — New components (can be built independently)
  1. ClientEditDrawer.vue
  2. MemberEditDrawer.vue (no Google column yet)
  3. MemberEditDrawer.vue — add Google two-column layout

Phase 2 — Wire into existing pages
  4. ClientMembersCard.vue — remove inline form, add emits
  5. ClientDetailPage.vue — remove old dialog, add both drawers

Phase 3 — Cleanup
  6. ClientFormDialog.vue — remove edit mode block
  7. Verify GoogleContactSyncDialog still works in ContactsPage / GoogleContactsPage
  8. npm run build — clean

Phase 4 — Data model (future, separate milestone)
  9. Audit which API endpoints still write to Client.phones/emails/address*
  10. Migration: backfill AccountMember from Client legacy columns where AccountMember is empty
  11. Nullify / deprecate legacy Client columns
  12. Update ClientDetailPage cascade reads → AccountMember only
```

---

## Acceptance Criteria

- [ ] Actions menu "Edit Account" → `ClientEditDrawer` slides in from right
- [ ] Member card "Edit" → `MemberEditDrawer` with all fields populated
- [ ] Member card "Add Member" → empty `MemberEditDrawer`
- [ ] Google-linked member → two-column layout with `[← Use]` per field
- [ ] `[← Use]` copies Google value into the form field
- [ ] Save with "Sync to Google" checked → pushes changes back to Google contact
- [ ] "Unlink Google Contact" works within the drawer
- [ ] Delete member → confirm → drawer closes, card refreshes
- [ ] No `ClientFormDialog` edit-mode usage remains in `ClientDetailPage`
- [ ] No `GoogleContactSyncDialog` usage remains in `ClientDetailPage`
- [ ] `npm run build` passes cleanly
- [ ] All existing create-new-client flows still work
