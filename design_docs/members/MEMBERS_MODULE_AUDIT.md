# Members Module Audit

Started: 2026-10-17 · First instance of the new **per-module audit file**
convention (see `../CODE_AUDIT_PLAN.md` Standing Process, step 5). Covers the
Members portion of Phase 2 ("Accounts & Members") — the Accounts half of
Phase 2 still needs its own pass/file later.

**Scope reviewed:** `models.py` (`AccountMember`, `AccountMemberLink`,
`MemberRelationshipType`, `PolicyInsured`, `AutoDriver`), `app/api/account_members.py`
(full file, 1021 lines), `docs/modules/members.md`, `frontend-primevue/src/services/membersApi.ts`
+ `clientsApi.ts`, and all 8 members-domain Vue files (`MembersPage.vue`,
`MemberDetailPage.vue`, `MemberFinderDialog.vue`, `MemberProfileEditDialog.vue`,
`MergeMemberDialog.vue`, `ClientMembersCard.vue`, `MemberEditDrawer.vue`,
`MemberLinkEditDialog.vue`).

---

## Fixed during this audit

Low-risk, obviously-correct, single-file-scoped fixes applied immediately per
Standing Process step 6. Verified with `python -m py_compile` and
`pnpm run type-check` (both clean).

| # | Fix | Files |
|---|---|---|
| F1 | **Convention violation — all 8 members-domain Vue files called the deprecated `clientsApi` compat shim instead of the canonical `membersApi` domain service.** `clientsApi.ts` only ever `.bind()`-re-exports `membersApi` methods under legacy names (confirmed 1:1, e.g. `searchMembers`→`search`, `deleteMemberGlobal`→`delete`, `createMember`→`linkToAccount`, `updateMember`→`updateOnAccount`, `listMembers`→`listForAccount`, `deleteMember`→`unlinkFromAccount`, `updateMemberGlobal`→`update`, `mergePreview`/`mergeMembers`→`mergePreview`/`merge`) — so this was a pure, behavior-identical rename. Every one of the 8 files imported `clientsApi` for **no reason other than habit**; `membersApi.ts` (the documented canonical service for this domain) was effectively unused by its own module's UI. | `MembersPage.vue`, `MemberDetailPage.vue`, `MemberFinderDialog.vue`, `MemberProfileEditDialog.vue`, `MergeMemberDialog.vue`, `ClientMembersCard.vue`, `MemberEditDrawer.vue`, `MemberLinkEditDialog.vue` |
| F2 | Stale module docstring — documented routes as `/clients/<code>/members` when the actual route decorators (and real behavior) are `/accounts/<code>/members`. | `app/api/account_members.py` (module docstring) |
| F3 | Stale doc claim — `docs/modules/members.md` said `DELETE /members/<id>` "fails if linked to active accounts." It does not; it cascade-deletes unconditionally. The risk is mitigated at the **frontend** layer instead — both `MemberDetailPage.vue` and `MembersPage.vue` show a `useConfirm()` dialog that accurately lists the number of active account links and policy roles that will be removed before calling `membersApi.delete()`. Rewrote the doc row to describe actual behavior. | `docs/modules/members.md` |

**Not fixed (same convention violation, out of scope for this file):**
`frontend-primevue/src/components/accounts/ClientFormDialog.vue` also calls
`clientsApi.searchMembers(...)` and `clientsApi.createMember(...)` (initial
members created inline during account creation). That file is Accounts-domain,
not Members-domain, and also legitimately uses `clientsApi.create()` /
`clientsApi.generateFormCode()` for the Account half of its job — fixing it
belongs to the Accounts module audit. Carry this forward as a known item when
that audit happens.

---

## Resolved findings (2026-10-17 follow-up pass)

Findings #1-#5 were fixed per user direction ("take care of 2-5, if it's dead code clean it up"):

- **#1**: Added `require_admin()` to `create_relationship_type()`, `update_relationship_type()`, `delete_relationship_type()` in `app/api/account_members.py`.
- **#2**: `merge_preview()` now computes and returns `role_collisions` (per-policy `{policy_id, policy_number, duplicate_role, survivor_role}`); `MergeMemberDialog.vue` renders an explicit warning list when present. `MergePreview` TS type updated with a new `MergeRoleCollision` interface.
- **#3**: `AccountMember.is_driver_only` — dropped entirely (stored column + schema field + physical DB column via migration `a94c4e2e7017`). The live, correct `/members/audit` computed value is unaffected.
- **#4**: `AccountMember.member_type` — dropped as a stored column. Replaced with a computed `AccountMember.primary_member_type` property (entity > insured > contact priority across active `AccountMemberLink` rows). `AccountMemberSchema.member_type` now reads this via `fields.Method`. The dead `create_member()` dual-write was removed.
- **#5**: `AccountMember.customer_code` — dropped as a stored column/FK. Also required removing two previously-unknown live consumers discovered during repo-wide re-verification: a defensive re-pointing block in `account.py`'s `merge_clients()` and `change_customer_code()`, and `Account.account_members` — a dead ORM relationship that depended on the dropped FK. Also fixed a real pre-existing bug in `marketing.py`'s birthday-automation query, which joined on the deprecated column (only ever matching one stale account for a member linked to multiple accounts) — now joins through `AccountMemberLink` instead.

All three columns were physically dropped via migration `a94c4e2e7017_drop_deprecated_account_member_columns.py`. Full backend test suite (34 tests) and frontend type-check pass cleanly after the change.

## Open findings (need sign-off before fixing)

| # | Severity | Location | Issue |
|---|---|---|---|
| 1 | **Medium** | `app/api/account_members.py:992,1004,1016` (`create_relationship_type`, `update_relationship_type`, `delete_relationship_type`) | No `require_admin()` check on any of the three mutating `/member-relationship-types` routes, despite the module docstring explicitly labeling them `(admin)` and despite the sibling `/members/audit` route in the same file enforcing `require_admin()`. Any authenticated user can currently create/edit/delete the relationship-type lookup table. Needs a decision: add the missing `require_admin()` calls (matching the stated intent), or fix the docstring if open access is actually intended. |
| 2 | **Medium/High (silent data loss)** | `app/api/account_members.py` `merge_member()` lines ~746-752 | When merging, if the duplicate holds a *different* `PolicyInsured` role than the survivor on the **same policy** (e.g. duplicate = "Additional Interest" on Policy X, survivor = "Named Insured" on Policy X), the code intentionally drops the duplicate's row (`uq_policy_insured` is `(policy_id, member_id)` — role is not part of the key, so keeping both isn't even possible). This is **correct given the constraint**, but `merge_preview()` (lines 639-677) only returns an aggregate `duplicate_policy_insured_count` — it never computes or surfaces *which* policies have a role that will actually be lost. A user merging two members has no way to know a role is about to silently disappear until after confirming. Recommend: have `merge_preview` compute the specific policy/role collisions (not just a count) and have the frontend's `MergeMemberDialog.vue` display them as an explicit warning list. |
| 3 | **Low/Medium (dead code / confusing duplication)** | `models.py:726` (`AccountMember.is_driver_only`), `app/api/schemas.py:45`, `app/api/account_members.py:91,463,500` | Two unrelated things share the name "is_driver_only": (a) a **stored, schema-dumped column** that is hardcoded to `False` by `_serialize_member()` (the account-scoped serializer) and never written by any current code path — frozen at whatever the `6b52365f7a44` migration backfilled years ago; and (b) a **live computed value** inside the `/members/audit` endpoint only (`is_driver_only(m)` helper), which is what `MemberAuditPage.vue` actually displays and is correct. `docs/modules/template_field_catalog.md:38` still lists the stored column as an available document-template field — if ever mapped into a generated document it would always render `False`. Recommend dropping the stored column + schema field in a follow-up migration once confirmed there are no other readers, and renaming the computed concept so there's exactly one definition of "driver only." |
| 4 | **Low/Medium (dual-write drift risk)** | `app/api/account_members.py` `create_member()`, `models.py:688` (`AccountMember.member_type`) | `AccountMember.member_type` is a deprecated column, superseded by the per-link `AccountMemberLink.member_type` (a person's type can legitimately differ per account — e.g. spouse on one account, employee-contact on another). `create_member()` still writes to the member-level column "for compat" at creation time, but nothing re-syncs it afterward — updating a link's `member_type` later does **not** update the member's. The two values are only guaranteed to match at the instant of creation. Recommend confirming nothing still reads `AccountMember.member_type` (a repo-wide grep came back empty for any *read* site in `account_members.py` itself — only the deprecated write remains) and then dropping the column. |
| 5 | **Low (dead legacy FK)** | `models.py` `AccountMember.customer_code` (`ondelete='SET NULL'`) | Confirmed via grep: every `customer_code` reference in `app/api/account_members.py` (21 matches) is `link.customer_code` / `client.customer_code`, **never** `member.customer_code`. The member-level FK predates the `AccountMemberLink` join-table model (a member could only ever belong to one account) and appears fully superseded. Candidate for removal in a future migration once a repo-wide grep confirms no other reader exists. |
| 6 | **Info (not a bug, verified safe)** | `models.py:4071` `AutoDriver.linked_member_id` (no unique constraint) | `merge_member()`'s own comment confirms this is intentional: a driver-slot FK with no uniqueness constraint means re-pointing a duplicate's `AutoDriver` rows onto the survivor during a merge needs no conflict handling (a person can legitimately be a driver across multiple policies/vehicles). No action needed — included here only because it was part of the original investigation scope. |
| 7 | **Info (verified non-issue)** | `member_bp` error handling | `member_bp` does not call `register_error_handlers(member_bp)` itself (unlike `commissions_bp`, `organizations_bp`, etc., which do, redundantly). Confirmed this is fine: `register_error_handlers(api_bp)` is called once at the top of `app/api/__init__.py` before any sub-blueprints are registered, and Flask's nested-blueprint error propagation (2.0+) walks up to the parent blueprint's handlers when a child has none of its own. `member_bp` routes do return proper JSON errors. Stylistic inconsistency only — every other sub-blueprint calls it explicitly even though it's redundant; not worth matching that redundancy. |

---

## Current limitations (by design, not bugs — documented for awareness)

- **`AccountMemberLink` is the only source of truth for account membership**, but the legacy `AccountMember.member_type`/`customer_code` columns still exist on the table (see findings #4, #5) — anyone writing new code against this model needs to know to ignore those two columns and use the link table instead. Nothing currently enforces that at the type level.
- **Merge is scalar-field + aggregate-count only** — it does a good job of avoiding literal DB constraint violations, but doesn't give the user fine-grained, policy-by-policy visibility into what will be dropped (finding #2).
- **Relationship-type CRUD has no visible audit trail** — unlike member profile edits (routed through `_sync_client_name`/`_sync_client_address` with document-dir rename tracking), creating/editing/deleting a `MemberRelationshipType` has no operator/audit logging at all. Low priority since it's a small admin lookup table, but worth noting if `get_operator()` auditing is ever extended module-by-module.

## Old / dead code identified

- ~~`AccountMember.member_type` column~~ — dropped (finding #4, resolved).
- ~~`AccountMember.customer_code` legacy FK~~ — dropped (finding #5, resolved).
- ~~`AccountMember.is_driver_only` stored column~~ — dropped (finding #3, resolved).
- `clientsApi.ts`'s 9 member-related `.bind()` re-export lines — now that all in-module consumers were migrated to `membersApi` directly (fix F1), these exist solely for `ClientFormDialog.vue` (Accounts module). Once that file is also migrated (in a future Accounts-module pass), these 9 lines can be deleted from `clientsApi.ts` entirely.

## Where we can make the system better

1. Surface per-policy role conflicts in `merge_preview()` so `MergeMemberDialog.vue` can warn specifically, not just with a count (finding #2) — highest-value fix here, since it's a genuine silent-data-loss path on a user-triggered destructive action.
2. Decide and apply admin-gating on `/member-relationship-types` write routes (finding #1) — quick, but needs a product decision on who should manage this lookup table.
3. Schedule a follow-up migration to drop the three dead/confusing columns (findings #3, #4, #5) once a final repo-wide grep confirms zero remaining readers — this would also let `docs/modules/template_field_catalog.md` drop its stale `is_driver_only` field-mapping entry.
4. Finish the `clientsApi` → `membersApi` migration by updating `ClientFormDialog.vue` (Accounts module), then delete the now-unused member-related re-export lines from `clientsApi.ts`.

---

## Status

| Item | Status |
|---|---|
| Backend route-by-route read (`account_members.py`, full file) | ✅ Done |
| Models read (`AccountMember`, `AccountMemberLink`, `MemberRelationshipType`, `PolicyInsured`, `AutoDriver`) | ✅ Done |
| All 8 members-domain Vue files migrated off `clientsApi` → `membersApi` | ✅ Done (F1) |
| Stale docs fixed (module docstring, `docs/modules/members.md`) | ✅ Done (F2, F3) |
| Findings #1-5 | ✅ Fixed (2026-10-17) |
| Findings #6-7 | ℹ️ Info-only, no action needed |
| Typography-standard compliance spot-check on members pages | 🔲 Not done — defer to Phase 9 (frontend-wide pass already covers this) |
