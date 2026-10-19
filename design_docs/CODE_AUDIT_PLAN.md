# Top-Down Code Audit Plan

Started: 2026-10-15

## Why this exists

Features have been added incrementally for a while now. This is a structured pass
to find **correctness bugs, bad/inconsistent logic, and code smells** across the
whole app — not a feature-cleanup or rename exercise (that's already tracked in
`BACKEND_CLEANUP_PLAN.md`) and not a security pass (already tracked in
`security/SECURITY_HARDENING_PLAN.md`). Those two plans still have open items — don't
redo that analysis, just fold their open items into the relevant phase below
when we get there.

**Scope:** `app/` (Flask backend) + `models.py` + `frontend-primevue/` (active
frontend only). `frontend-new/` is legacy/reference — skip unless something in
it is actively causing a bug a user reports.

**Known constraint:** there is no real automated test suite (`test scripts/` is
ad-hoc one-off scripts, not pytest). Every phase below relies on `py_compile` /
`pnpm run type-check` for safety plus a manual smoke-test checklist. Don't
attempt large mechanical refactors without a fallback plan (git commit between
phases, small diffs, verify before moving on).

**Update 2026-10-15 — a real pytest suite now exists** at `tests/` (see
`tests/README.md`), running against the real Postgres server isolated into a
dedicated `pytest_schema` schema via the real `create_app()` factory — no
separate test DB or docker needed to run it. Each phase below should add its
own `tests/test_<domain>.py` file as it's reviewed, and any bug found should
get a regression test alongside the fix (or a documented "known-gap" test if
the fix is deferred — see the pattern already used for findings #3, #6, #7).

---

## Standing process (repeat for every phase)

1. **Read first:** the module's doc in `docs/modules/*.md` if it exists. If it
   doesn't exist for a module we're reviewing, write one as we go (per the
   existing convention in `copilot-instructions.md`) — this pays for itself
   immediately in the next phase that touches the same area.
2. **Read the models:** the exact tables/columns/FKs/`ondelete` rules involved,
   straight from `models.py` — never assume.
3. **Smell scan** the relevant route/service files for:
   - Manual `if not data.get(...)` validation instead of Marshmallow schemas
   - Bare `except:` / `except Exception: pass` swallowing errors silently
   - `print(...)` debug statements left in
   - Missing `register_error_handlers` on a blueprint
   - N+1 query patterns (loop + `.query.get()` / lazy relationship access)
   - Inconsistent response envelope (`{'success':..,'data':..}` vs raw object)
   - Missing ownership/ownership-scope checks (e.g. no check that a policy
     belongs to the account/branch the current user can access)
   - Dead code / unused imports / commented-out blocks
   - TODO / FIXME / HACK comments — triage each one (fix, ticket, or delete)
4. **Frontend/backend consistency check:** field names match between the
   Marshmallow schema, the TS type in the matching `*Api.ts`, and what the
   `.vue` page actually renders. This is where the OPCF and named-insureds
   bugs this session came from — logic silently diverging between two places
   that look like they do the same thing but don't.
5. **Log findings.** A deep single-module dive (e.g. "audit the Members
   module") gets its **own dedicated file**: `design_docs/<module>/<MODULE>_MODULE_AUDIT.md`
   (see `members/MEMBERS_MODULE_AUDIT.md` for the template/shape — fixed-now items,
   open findings needing sign-off, current limitations, old/dead code,
   forward-looking improvements, status table). `CODE_AUDIT_FINDINGS.md`
   remains reserved for cross-cutting findings that don't belong to a single
   module (Phase 0's repo-wide scans, infra/doc findings, etc.) — add a single
   pointer row there linking to the new module file instead of duplicating
   entries. Don't fix everything inline — triage first.
6. **Fix immediately** only: Low-risk, obviously-correct, single-file fixes
   (typos, dead code removal, adding a missing error handler, silent
   except→logged). Everything Medium/High risk gets logged and batched into a
   deliberate follow-up with the user's sign-off before touching it (these
   often touch money/data integrity and deserve a dedicated session each).
7. Verify with `py_compile` (backend) or `pnpm run type-check` (frontend)
   before moving to the next file.

---

## Phase order (dependency-first — each phase builds confidence in the next)

### Phase 0 — Repo-wide automated smell scan
**Risk:** None (read-only) | **Effort:** ~1h

Cheap, high-signal pass across the *entire* repo before any deep dive, to build
the initial findings backlog instead of discovering the same smells file-by-file.

- [x] Grep `app/` for `except:` and bare `except Exception:` with no logging
      (see finding #9 — 6 genuinely bare `except:`; 72 `except Exception:` sites
      left for per-module triage in later phases)
- [x] Grep `app/` for `print(` (should be `logger.*`) — clean; all 77 raw
      matches were `register_blueprint(` substring false-positives or
      `>>> print(...)` docstring examples, no real debug prints left in `app/`
- [x] Grep `app/` + `frontend-primevue/src` for `TODO|FIXME|HACK|XXX` (see
      findings #10, #11 — two auth TODOs in `app/api/utils.py`, one in
      `app/api/document.py`; frontend has none, the 1 match was a phone-mask
      placeholder string `(XXX)XXX-XXXX`, not a real TODO)
- [x] Grep `app/api/*.py` for routes with manual validation (`if not data.get`)
      vs. schema-based — rough count per file to prioritize Phase 1/2 risk
      (only 2 hits repo-wide: `schemas.py:2279`, `utils.py:118` — manual
      validation is not a significant problem area, schema-based validation
      is already the dominant pattern)
- [x] Grep `frontend-primevue/src` for `: any` / `as any` (type-safety erosion)
      (see finding #12 — 232 occurrences / 51 files, deferred to Phase 9)
- [x] Grep `frontend-primevue/src/services` for direct `api.get/post` calls
      made outside the designated service module files (violates the
      "always go through the domain service module" convention) (see finding
      #13 — ~24 component/page files bypass the convention, deferred to Phase 9)
- [x] Confirm `BACKEND_CLEANUP_PLAN.md`'s per-phase "✅ Done" markers actually
      match the checklist table at the bottom (right now they **contradict
      each other** — phase prose says Done, summary table shows all ☐. Needs
      a 10-minute reconciliation pass before anything else, so we know what's
      really finished). **Done 2026-10-16** — see finding #2 (resolved) and
      finding #8 (new, Phase 5 partial-completion gap found during reconciliation).

### Phase 1 — Auth & Identity
**Risk:** High if wrong, but read-mostly audit | **Files:** `app/auth.py`,
`app/api/user_management.py`, `app/api/user.py`, `require_admin`/`get_current_user`
usage across all blueprints.

**☑ Done (2026-10-16)** — see `auth/AUTH_MODULE_AUDIT.md`. Scope was expanded
at user request to also build out real RBAC enforcement (previously
`user_level`/`can_view_all_clients`/`accessible_branch_ids` were unenforced
data fields, and `require_user_level`/`require_branch_access` were no-op
stubs) — this resolves Accounts Finding #3, deferred here from Phase 2.
Rollout scoped to Accounts only this pass; Policies/Activities/Google-contacts
tracked as a follow-up (Finding #2 in the auth audit doc).

- [x] Confirm every mutating route that should require auth actually checks it
      (grep for routes with no `get_current_user()`/decorator at all) —
      global `before_request` enforces auth app-wide; found + fixed one
      authorization gap (`change_customer_code` had no admin guard)
- [x] Confirm admin-only routes consistently use one `require_admin()` helper
      (Phase 3 of BACKEND_CLEANUP_PLAN flagged `user_management.py` as having
      its own copy — verify if that's actually fixed yet, per Phase 0 above) —
      confirmed already using the shared helper; stale note in
      BACKEND_CLEANUP_PLAN
- [x] Review JWT refresh/blacklist logic in `auth.py` for edge cases (expired
      + blacklisted interaction, logout-all-devices correctness) — reviewed,
      sound (blacklist on logout, rotation + reuse-detection on refresh)
- [x] Review `get_operator()` (`app/utils/audit.py`) usage consistency — is it
      actually called on every mutating route, or only some? — called
      internally by `create_audit_log()`, so consistency holds by construction

### Phase 2 — Accounts & Members
**Files:** `app/api/account.py`, `app/api/account_members.py`, `models.py`
(`Account`, `AccountMember`, `AccountMemberLink`), `docs/modules/accounts.md`,
`docs/modules/members.md`.

- [x] Verify merge/dedupe logic (`MergeClientDialog.vue` + backend merge route)
      doesn't orphan FKs (policies, documents, activities) on the losing record —
      gap found + fixed (`merge_clients()` wasn't re-pointing `AccountMemberLink`),
      see Accounts audit Finding #2
- [x] Verify member search / `membersApi.listForAccount` scoping — can it leak
      members across accounts? — `list_members()` enforces `_assert_account_in_scope()`;
      `search_members()` is an intentionally cross-account global finder by design
      (docstring), not a scoping bug
- [x] Confirm `Client = Account` alias isn't silently causing any stale-name
      bugs in less-visited routes — repo-wide grep for `models.Client` usage
      came back empty; alias is unused dead weight, not a live bug source
- [x] Re-validate the FK delete order noted in the pre-change checklist
      actually holds for every place that hard-deletes an `AccountMember` —
      covered by Members audit's full-file review of `account_members.py`

### Phase 3 — Policy Lifecycle (core)
**Files:** `app/api/policy.py`, `app/api/policy_event.py`,
`app/services/policy/*`, `models.py` (`Policy`, `PolicyEvent`, `PolicyInsured`).

- [x] Trace `issue → renew → cancel → reinstate → non_renew` transitions in
      `policy_lifecycle_service.py` for state machine gaps (e.g. can you
      reinstate a non_renewed policy? should you be able to?) — see
      Policy Lifecycle audit Finding #2 (F3)
- [x] Verify optimistic-locking (`version` column) is checked on *every*
      mutating policy route, not just the obvious ones — gap found + fixed
      (`PUT /policies/<id>` had no enforcement), see Finding #1 (F2)
- [x] Confirm `PolicyInsured` full-replace semantics (today's named-insureds
      fix) is the *only* place insureds are written — check
      `auto_policy/policies.py`'s add-only bind-time loop found this session;
      decide whether to make it a full-replace too or remove the duplicate path —
      gap found + fixed, see Finding #3 (F4)
- [x] Verify `policy_event_handler.py` side effects (commission recalc, ledger)
      fire exactly once per event, not duplicated on retries/edits — verified
      non-issue, see Finding #4

### Phase 4 — Commissions
**Files:** `app/api/commissions.py` + sub-blueprints,
`app/services/commissions/*`. Money-correctness, not just code hygiene.

- [ ] Fold in `BACKEND_CLEANUP_PLAN.md` Phase 4 (split + schemas) — verify
      actual current state first (see Phase 0)
- [ ] Trace `CommissionCalculator.calculate_for_policy_event()` against the
      three-tier agreement model for a case with missing/expired agreements —
      does it fail loudly (`CommissionCalculationError`) in every gap, or can
      it silently produce $0 / wrong-rate results?
- [ ] Spot-check `recalculate_for_date_range()` idempotency — running it twice
      on the same range should not double-count ledger entries

### Phase 5 — Line-of-business modules (one at a time)
`auto_policy/`, `home_policy/`, `commercial_coverage_v2/`, `commercial_app/` —
each is a large, semi-independent vertical slice (routes + services + its own
frontend module). Review each as its own mini-phase in this order (auto first
since it's had the most recent bug activity this session):

- [x] 5a. Auto Policy — `app/api/auto_policy/`, `app/services/auto_policy/`,
      `frontend-primevue/src/modules/auto-policy/`. **Review done
      2026-10-18** — see `design_docs/auto_policy/AUTO_POLICY_MODULE_AUDIT.md`.
      Two High-severity findings (no RBAC scoping at all; no optimistic
      locking + unvalidated manual update route) **fixed 2026-10-18** (branch_id
      + VersionedMixin added via migration, every route scoped, update_policy()
      rewritten with schema validation + version-check/409, 7 new regression
      tests, 44/44 suite passing). Finding #3 (premium/status drift between
      `AutoPolicy` and the linked `PolicyTerm`) **also fixed 2026-10-18** —
      financial/status fields locked on `update_policy()` once bound, and
      `PolicyEventHandler` now mirrors `PolicyTerm.policy_status` onto the
      linked `AutoPolicy` on every lifecycle transition (2 more regression
      tests, 46/46 suite passing). Findings #4-#7 (Low/Info — change-letter
      failures not surfaced, PDF parser format-coupling, `autoApi.ts` naming,
      broader `state_service.py` test coverage) **all fixed** — doc-gen
      failures now surfaced via a transient `document_generation_error` field
      + frontend toast; `applied_quote_parser.py` now fails loudly (400) on
      unrecognized PDF format instead of silently mis-parsing; service file
      renamed to `autoPolicyApi.ts`; added
      `tests/test_auto_policy_state_service.py` (4 tests) covering the
      vehicle add/remove/undo/supersede logic. Phase 5a fully complete,
      50/50 suite passing.

- [x] 5b. Home Policy — `app/api/home_policy/`, `app/services/home_policy/`,
      `frontend-primevue/src/modules/home-policy/`. **Review done
      2026-10-19** — see `design_docs/home_policy/HOME_POLICY_MODULE_AUDIT.md`.
      Unlike Auto Policy, this module was built *after* the Auto Policy audit
      and already had RBAC branch scoping, optimistic locking, enum-validated
      status, and field-lock/status-mirroring in place from day one — no
      High/Medium findings. Fixed during this pass: (1) a cross-cutting bug
      in the shared `PolicyInformationPanel.vue` component, which was
      always-editable even when embedded directly in the read-only
      `AutoPolicyDetailPage.vue`/`HomePolicyDetailPage.vue` detail views —
      added a `readonly` prop, now correctly disabled/hidden on both detail
      pages while staying fully editable on the 4 dedicated edit-flow pages;
      (2) removed an orphaned dead `autoApi.ts` duplicate left over from the
      5a rename; (3) renamed `homeApi.ts` → `homePolicyApi.ts` for naming
      convention consistency; (4) added `tests/test_home_policy.py` (9 tests)
      — the module previously had zero test coverage. Full suite 59/59
      passing.
- [ ] 5c. Commercial Coverage v2
- [ ] 5d. Commercial Application wizard (`commercial_app/`,
      `document_generator.py`'s 242+ field mappings — this is the Phase A
      docx formatting bug previously paused; fold that back in here)

### Phase 6 — Documents & Templates
**Files:** `document.py`, `template.py`, `template_management.py`,
`document_generator.py`, `field_resolver.py`, `template_engine.py`.

- [x] Field-mapping resolution correctness — reviewed; the `contact` vs
      `named_insured_contact` duplication is already logged as its own cleanup
      item in `docs/modules/template_field_catalog.md` §4, cross-referenced
      (not duplicated) in Finding #10 of `documents/DOCUMENTS_TEMPLATES_MODULE_AUDIT.md`
- [x] Verify generated-document storage path hierarchy can't be path-traversed
      — confirmed already correctly implemented via `_path_is_under()` in
      `document.py` (used by `view_document()`/`download_document()`), see
      "Current limitations" in `documents/DOCUMENTS_TEMPLATES_MODULE_AUDIT.md`

### Phase 7 — Statements & Analytics
`statements.py`, `statement_service.py`, `analytics.py`, `dashboard.py`,
`renewals.py` — reconciliation and reporting correctness (off-by-one date
windows, timezone handling on month boundaries, double-counting).

### Phase 8 — Supporting/peripheral modules (spot-check only)
`budget.py`, `tax.py`, `tax_profile.py`, `marketing.py`, `google_contacts.py`,
`google_calendar.py`, `prospects.py`, `organizations.py`, `system_settings.py`.
Lower traffic/risk — don't do a full line-by-line pass unless something looks
wrong in the Phase 0 smell scan output for these files specifically.

### Phase 9 — Frontend-wide pass (frontend-primevue only)
- [ ] Confirm every page follows the Typography Standard in
      `copilot-instructions.md` (spot-check a sample, not all ~60 pages)
- [ ] Find orphaned/duplicate API client instances (anything not importing the
      shared `@/services/api`)
- [ ] Find components that bypass the documented service-module layer
- [ ] Check for `clientsApi.ts` (compat shim) getting *new* code added to it
      (should only ever re-export)

---

## Findings log

Tracked in `CODE_AUDIT_FINDINGS.md` (created alongside this plan) — one row
per finding, triaged by severity, linked back to the phase that found it.

## Status

| Phase | Area | Status |
|---|---|---|
| 0 | Repo-wide smell scan | ☑ Done (2026-10-16) |
| 1 | Auth & Identity | ☑ Done (2026-10-16) — see `auth/AUTH_MODULE_AUDIT.md`; built out real RBAC enforcement (Accounts scope), fixed one authorization gap (`change_customer_code`) |
| 2 | Accounts & Members | ☑ Done (2026-10-17) — Members done, see `members/MEMBERS_MODULE_AUDIT.md`. Accounts: 9/9 findings fixed (incl. full `is_test_auto_account`/`AutoCoverage` removal, full contact-info consolidation — `phone`/`email`/`address` columns dropped — commission-KPI origin-term attribution fix, and Finding #3 branch/ownership scoping, resolved via Phase 1's RBAC build-out), see `accounts/ACCOUNTS_MODULE_AUDIT.md` |
| 3 | Policy Lifecycle | ☑ Done (2026-10-17) — see `policy/POLICY_LIFECYCLE_MODULE_AUDIT.md`; findings #1-3 fixed (F2-F4), 36/36 backend tests passing. One minor follow-up noted in passing (not yet fixed): `CommissionCalculationError` uncaught in `perform_policy_action()`'s except chain → surfaces as 500 instead of 400 |
| 4 | Commissions | ☐ |
| 5a–d | LOB modules (auto/home/comm-coverage/comm-app) | 🟡 5a (Auto Policy) ☑ Done (2026-10-18) — see `auto_policy/AUTO_POLICY_MODULE_AUDIT.md`; all findings fixed (RBAC scoping, optimistic locking, premium/status drift, doc-gen error surfacing, PDF parser hardening), 50/50 suite passing. 5b (Home Policy) ☑ Done (2026-10-19) — see `home_policy/HOME_POLICY_MODULE_AUDIT.md`; no High/Medium findings (module already had Auto's fixes baked in from day one), fixed a cross-cutting detail-page read-only bug + naming/dead-code cleanup + added missing test coverage, 59/59 suite passing. 5c–d not started |
| 6 | Documents & Templates | 🟡 Review complete (2026-10-20) — see `documents/DOCUMENTS_TEMPLATES_MODULE_AUDIT.md`; 2 dead-code fixes applied (removed unreachable `register_blueprint()` in `form_components.py`, removed orphaned `TemplateUploadDialog.vue`), 59/59 suite passing. Findings #1 (no RBAC/branch scoping on client-document routes) and #2 (no admin gate + no `register_error_handlers()` on `document_template_bp`) are High severity — awaiting sign-off before implementation |
| 7 | Statements & Analytics | ☐ |
| 8 | Supporting modules (spot-check) | ☐ |
| 9 | Frontend-wide pass | ☐ |
