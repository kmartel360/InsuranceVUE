# v2 Rewrite Research Notes (superseding the old proposedv2 schema draft)

> The SQL draft that used to live in this file (party/account/policy schema combined with an
> Ontario OAP1 coverage matrix) has been fully deprecated — it had blocking syntax corruption
> (curly quotes, duplicate CREATE TABLE statements, missing comment dashes), a buggy flagship
> "time travel" example query, and no commission/ownership model at all. It is no longer a
> reference for the v2 rewrite. This file now holds the findings that replaced it.
>
> **Decision: the v2 rewrite (FastAPI + Postgres 18) will be based on the schema/architecture of
> the sibling reference project `~/projects/insuranceagency` (Rust/Axum/SQLx), not this draft.**
> That project already has a fully-built brokerage/branch/user/insurance-company commission
> agreement system, Google-OAuth-only IAM with real revocable sessions, and a documented
> policy-version create/supersede model. The commission "waterfall" model there (producer share
> off the top of gross, then branch/brokerage split) is confirmed correct and will be carried
> forward as-is.

## Enhance-and-improve findings on `insuranceagency` (evidence-based, read 2026-10-16)

These are concrete gaps/opportunities found by reading actual source (not just its docs) before
adopting it as the v2 foundation — in priority order.

1. **Multi-tenant isolation is 100% application-layer — add Postgres RLS as a backstop.**
   Confirmed via grep: no `ROW LEVEL SECURITY` / `CREATE POLICY` anywhere in any migration.
   Every tenant-scoping guarantee relies on every handler remembering a `WHERE TenantID = $1`.
   Recommend enabling RLS on every tenant-scoped table, policy keyed on a `SET LOCAL
   app.current_tenant_id` set once per request/transaction, so a missed filter in a future query
   can't leak cross-tenant data.

2. **Zero optimistic concurrency control.** No version column or `xmin`-based check found on
   `Account`, `Party`, `Producer`, or anywhere else checked — two CSRs editing the same account
   concurrently silently last-write-wins clobber each other. Cheapest fix: expose Postgres's
   native `xmin` system column as an ETag at the API layer (`UPDATE ... WHERE xmin = $expected`)
   rather than adding a version column everywhere — mirrors the current Flask app's `_version`
   pattern without a schema change.

3. **No tests at all.** `find` across `src/` turned up zero Rust test files (only third-party
   `frontend/node_modules` tests). The commission waterfall math has no test pinning the docs'
   own worked example ($921 gross, 65% producer share, 75/25 branch/brokerage → Producer $598.65,
   Branch $241.76, Brokerage $80.59). Write unit tests for this before/while porting — it's
   exactly the kind of financial logic a silent regression is costly for.

4. **Confirmed dead-code artifact — same pattern as our Flask app's abandoned
   `policy_transaction_rewrite_001`/`BillingLedger`.** `App_User.ExternalAccessToken` /
   `ExternalRefreshToken` (plain `TEXT` columns, added in migration `0003`) are never read or
   written anywhere in the Rust code (confirmed by grep — zero hits outside the migration file).
   The real encrypted Google token storage lives in a separate table added in migration `0031`
   (`domains/integrations`, using `aes_gcm`/`TokenCipher` — confirmed wired up and actually used).
   Drop the two orphaned columns on `App_User` before porting rather than carrying them into v2.

5. **`app.rs` hardening gaps** (read directly, `tower-http` only has `cors`/`request-id`/`trace`
   features enabled):
   - CORS origin hardcoded to `http://localhost:5173` — needs to be env-driven per environment.
   - No rate-limiting layer (no `tower_governor` or equivalent) — OAuth callback and all API
     routes are unprotected against brute force/abuse.
   - No security-headers layer (CSP, `X-Frame-Options`, `X-Content-Type-Options`, HSTS).
   - No `DefaultBodyLimit` or `TimeoutLayer` — an oversized/slow request can tie up a worker.

6. **"Party belongs to this policy's account" is enforced only in application code, not the DB**
   (per `docs/architecture-decisions.md`: "not a raw DB FK since Postgres can't express that").
   True for a plain FK, but a `BEFORE INSERT/UPDATE` trigger *can* enforce it at the DB level —
   recommend adding one as defense-in-depth against any future direct-SQL/admin-tool path that
   bypasses the service layer, same reasoning as the RLS point above.

7. **Administrative-correction audit trail loses history on a second correction.** The documented
   escape hatch stamps `LastCorrectedAt`/`LastCorrectedByUserID` directly on the child row — a
   row corrected twice loses the identity/timestamp of the first correction. For an
   E&O-sensitive insurance system, replace with an append-only `Correction_Log` table instead.

8. **Scheduler has no cross-instance safety.** Docs admit "no scheduler crate yet; a
   `tokio::time::interval` loop is sufficient" — fine for one instance, but running >1 replica
   (even just during a zero-downtime deploy) could double-fire jobs (e.g. Prospect→Inactive
   transition, Policy_Term expiry→Expired). Wrap job bodies in `pg_try_advisory_lock` before
   ever scaling out.

9. **One open question to verify before relying on it**: when `Branch_Carrier_Line_Agreement`
   exists (eligibility) with `NULL` percentages *and* the branch has no `Branch_Commission_Agreement`
   row for that transaction type either — confirm this is a hard, explicit error (mirroring the
   current Flask app's `CommissionCalculationError` when required agreement tiers are missing),
   not a silent fallback.

## Still open / deferred
- Draft a consolidated v2 SQL schema adapting insuranceagency's IAM/CRM/commission tables with
  the fixes above baked in (RLS, xmin concurrency, dropped dead columns) — not started yet.
- `policy`/`risk`/`ledger` domains in insuranceagency are schema-only (empty route stubs) — the
  policy-version + commission-calculation engine still needs to be designed/built fresh in
  Python regardless of reference quality; use the schema + `docs/system_design.md`'s documented
  rules as the spec, not existing Rust business logic (there isn't any yet for these domains).

