# Backend test suite

Database-backed tests require the local disposable PostgreSQL 18 service.
There is **no development-database fallback**. See
[setup and reset instructions](../docs/testing-postgres.md).

## Run

From the repository root in a dedicated test shell:

```bash
docker compose --env-file .env.test-db -f compose.test-db.yml up -d --wait
set -a
. ./.env.test-db
set +a
export TEST_DATABASE_URL="postgresql+psycopg://insurance_test:${TEST_DB_PASSWORD}@127.0.0.1:6432/insurance_test"

.venv/bin/python -m pytest tests/test_database_safety.py tests/test_database_fixtures.py -q
.venv/bin/python -m pytest tests/test_auth.py tests/test_accounts.py tests/test_policy.py -q
```

Tests that do not request the database/application fixtures can run without
`TEST_DATABASE_URL`, for example `test_database_safety.py` and
`test_google_reauth.py`.

### Rewrite Auto real-PDF acceptance

After the disposable database setup above:

```bash
.venv/bin/python -m pytest -q --disable-warnings \
  tests/test_policy_rewrite_pdf_lifecycle.py \
  tests/test_policy_rewrite_changes.py tests/test_policy_rewrite_auto_quotes.py \
  tests/test_account_reset.py tests/test_policy_rewrite_rollout.py \
  tests/test_policy_rewrite_cancellations.py tests/test_policy_rewrite_renewals.py \
  tests/test_policy_rewrite_renewal_cancellation.py
```

The real-PDF suite requires the four Auto quote PDF fixtures in `tests/fixtures/`:
`Arianna.pdf`, `deborah_parsons_auto_quote.pdf`, `dummy_quote_test.pdf` and
`updated.pdf`. Missing inputs fail explicitly rather than skipping coverage.
It asserts document-specific carrier, dates, total/per-vehicle premium,
liability/physical-damage selections and history counts. The two-vehicle PDF
checks that premiums/coverages stay associated with the correct vehicle.
`tenants.pdf` (non-Auto), `Blake Petel - test.pdf` (image-only) and an
unreadable synthetic upload exercise explicit rejection without business writes.
Generated binders, certificates and other client documents are not quote inputs.

Each lifecycle starts with the real multipart parsing endpoint. Before saving,
the test adapter replaces applicant/member/licence/VIN and driver-history
details with synthetic values, retaining history counts and assignment shape.
No new personal-data fixture is written. The adapter represents explicit
operator selections; it does **not** execute or certify the Vue PDF mapper/UI.
The six-month term explicitly printed in `Arianna.pdf` is retained; missing
expiry dates in other PDFs receive an explicit one-year test-operator choice.

Acceptance covers pending NBS issuance and later confirmation, known signed
PCH amounts confirmed at issue or later (positive/refund/zero), unknown PCH
amounts, saved-basis commission rounding after agreements change, exact
reversal, original-before-reversal finalization, immutable reviews/issues,
current/future projections at the Toronto effective-minute boundary, stale
drafts, blocked earlier changes, latest-first reversal, duplicate reversal,
legacy-store isolation and guarded reset/reparse/reissue of the same identity.
The companion `test_policy_rewrite_cancellations.py` uses the same four parsed
fixtures and synthetic handoff to exercise cancellation/continuous restoration:
immediate recorded cancellation versus Toronto-effective coverage, PCH command
blocking, later-change void/restore with pending original-first financial chains,
positive/refund/zero values, explicit pending-$0 restoration, separately entered
late adjustments, historical expired-term restoration, stale/double commands,
invalid dates, access guards, repeated cycles, audit rollback and guarded reset.
`test_policy_rewrite_renewals.py` creates independent renewal terms from those
same PDF-derived issued contracts. Explicit synthetic insurer issuance dates,
renewal premiums and RWL agreements test issuance-date versus term-start
eligibility, known/zero premiums, pending confirmation, stale-source fresh
drafts, amendment/continuity restrictions, cancelled predecessors, independent
renewal-term PCH/cancellation servicing, audit rollback and constrained reset.
Expiry tests check Toronto 00:01 transitions with and without issued renewals:
drafts never extend coverage and expiry never writes a cancellation event.
`test_policy_rewrite_renewal_cancellation.py` covers explicit from-start
full-premium RWL cancellation, exact saved commission inverses, pending
original-first finance, separate later-change void/restore, withdrawal of the
same term before/at start and after expiry, repeated cycles, rejected overrides/
stale impacts, audit rollback, downgrade refusal and populated reset.
Renewal notices are not parsed by these tests; browser UX, Not Renewed follow-up
and cross-branch handoffs remain unverified. No automatic renewal drafts or
follow-up outcomes are introduced.
Run `.venv/bin/python -m tests.check_migrations` separately for captured-baseline
migration parity.

## Isolation guarantees

- Only `postgresql+psycopg://insurance_test:<password>@127.0.0.1:6432/insurance_test`
  is accepted. Query-string connection overrides are rejected.
- Server database/user identity is checked before schema creation/destruction.
- Each application fixture gets a random `pytest_<uuid>` schema and explicitly
  sets its search path. Public/development schemas are never cleanup targets.
- Per-test cleanup truncates qualified tables in that run's schema and resets
  sequences. Session teardown drops only that schema.
- No cleanup terminates other database sessions. Locks fail explicitly with a
  five-second lock timeout; statements have a thirty-second timeout.
- First-request filesystem migrations are disabled. Session/upload/template paths
  use pytest temporary directories.
- The client fixture also requests database cleanup, including read-only tests
  that do not explicitly name `db`.

The local database still uses one privileged test-only role; run-owned schemas
avoid fixture collisions, but they are not a security boundary against arbitrary
test SQL. Never put real application data in this service. Do not interpret these
fixtures as permission to run arbitrary tests against another database.

## ORM tests versus migration tests

The shared `app` fixture uses `db.create_all()`. It tests application behavior
against PostgreSQL but **does not certify Alembic migrations**. The previously
migration-only active-term partial indexes are now also in ORM metadata.

Check the verified remote snapshot and subsequent migrations separately:

```bash
.venv/bin/python -m tests.check_migrations
```

This command validates the same target and creates a fresh random **database**
on the disposable service. It restores the
[verified schema-only baseline](../migrations/baselines/README.md), verifies its
source fingerprint, records its captured revision, and upgrades to head using a
minimal Flask-Migrate app. It cleans its database on success or failure.
It never merges revisions or substitutes ORM tables for the captured schema.

Restore, upgrade to the current Alembic head (`seed_iam_roles_001`), and ORM
comparison pass with **zero drift operations**. Write the current comparison
report without applying autogenerated changes:

```bash
.venv/bin/python -m tests.check_migrations --drift-report docs/archive/design_review/baseline_drift.json
```

Verify baseline integrity, empty data, constraints on both ORM-created and
migrated schemas, and reversible index renaming with:

```bash
.venv/bin/python -m pytest tests/test_schema_baseline.py tests/test_schema_reconciliation.py -q
```

Baseline-specific tests are distinct from the existing ORM-backed app fixture.
They do not yet make every application test a migrated-schema integration test.
The comparison excludes only the configured, reflected/unmapped Flask-Session
table; it does not certify that externally owned table. Unexpected application
tables are still reported. Server defaults, checks, triggers, and data are outside
the full coverage of Alembic's ORM comparison.

### Historical migration blocker (documented 2026-11-02)

The migration graph has **five roots and one head** (originally 157 revisions at
`member_version_001` when captured; currently 197 revisions at
`seed_iam_roles_001`). Replay into an empty PostgreSQL schema fails at root
`add_category_type_field` with:

```text
sqlalchemy.exc.NoSuchTableError: document_categories
```

That migration alters an existing table rather than creating the initial schema.
Other roots similarly assume existing tables, including `policy`,
`document_templates`, and `commapp_form_components`.

The captured remote snapshot now supplies a verified starting point for future
upgrades. It does not pretend the original historical chain can replay from
empty. To reproduce that historical limitation explicitly:

```bash
.venv/bin/python -m tests.check_migrations --historical
```

## Fixtures and regression expectations

- `conftest.py`: shared `app`, `db`, `client`, `make_user`, auth/header fixtures.
- `db_support.py`: URL/server/schema guards shared with migration validation.
- `test_database_safety.py`: offline fail-closed validation.
- `test_database_fixtures.py`: real PostgreSQL cleanup, independent-session
  preservation, and ordinary-agent fixture smoke coverage.
- `schema_baseline.py` / `test_schema_baseline.py`: immutable snapshot loading,
  source-catalog parity, and migrated constraint tests in run-owned databases.
- `test_schema_reconciliation.py`: ORM/migrated constraint parity, blocking
  transaction references, narrow session-table comparison policy, and
  rename-only upgrade-downgrade-re-upgrade without rebuilding indexes, followed
  by current-head validation including intentional retired-table removal.
- `test_domain_safety.py`: DR-12/16/17/21 HTTP regressions: branch-agent creation/
  detail/edit, ownership validation, all-or-nothing insured replacement and bind,
  failure rollback, and standalone/bound/historical driver-role serialization.
- `test_merge_safety.py`: DR-01/20 complete ownership transfer, collision history,
  file/assignment preservation, contact unions and preview-bound primary choices,
  schema rejection, audit/deletion/commit rollback, Google/driver history,
  simultaneous merge commands, and PostgreSQL row-lock blocking.
- `test_financial_history.py`: DR-04/06/08/18/22 real-agreement writer/operator
  separation, matched/reconciled/paid protection across HTTP mutation paths,
  eligible posted edits/deletion/reversion, accrual consistency, latest Auto/Home
  undo, retained document/coverage history, chain cleanup, injected audit rollback,
  and PostgreSQL lock waits against concurrent payment/matching/reconciliation.
- `test_review_probes.py`: remaining review invariants use the disposable
  PostgreSQL fixture; fixed findings are normal tests, unresolved ones strict xfails.
- `test_policy_projection.py`: DR-05/10 effective-date/ID replay parity across
  create/edit/delete/issue/renewal/recalculation, immediate future recording,
  cancellation/reinstatement, legacy null/soft-deleted history, quote assignment/
  baseline synchronization, issued metadata boundaries, forbidden derived/
  transfer inputs, servicing brokerage checks, issue context validation,
  explicit agreement clearing, validation rollback, and injected audit failure.
- `factories.py`: existing domain row factories.
- `test_transaction_confirmation.py`: DR-11/13 readiness combinations, explicit
  zero/negative/unknown amounts, quote/issue/renewal parity, later confirmation,
  forbidden clearing, nonfinancial events, direct recalculation rejection,
  idempotent accrual replacement, calculation/audit rollback, financial-history
  DTOs, renewal estimates, Home conversion, concurrent confirmation retries, and
  invalid financial inputs.
- `test_renewal_snapshots.py`: DR-07 address/context carry and lifecycle reset,
  independent Commercial/Auto/Home coverage and JSON, active-only Auto snapshots,
  remapped vehicle/driver assignments, retained rating references, validated
  insured selections, legacy/ambiguous links, repeated renewals, old paid-finance
  preservation, calculation/audit rollback, model-column matrix coverage, bound
  Commercial historical-mutation guards and real concurrent coverage-write waits.
- `test_member_integrity.py`: DR-02/03 global/scoped/Google profile parity, Account
  name/address sources and explicit clears, retained independent contact fields,
  direct derived-override rejection, immutable link intervals, optional primaries
  per type, unchanged ended/issued history, merge parity, dictionary-validation
  and audit rollback, request-order-independent Account creation, concurrent
  relinks and real ordered row-lock waits.
- `test_optimistic_concurrency.py`: DR-09 database predicate foundation across
  Account/Member/term and existing versioned coverage shells; stale update/delete
  rejection, entire-transaction rollback, simultaneous writers, unchanged flushes,
  read-only Member version DTO, covered HTTP 409/rollback adapters and reversible
  Member counter migration on synthetic existing profiles/links.
- `test_policy.py`: current smoke/CRUD tests include returned opaque version reuse
  and stale-save rejection; callers must not infer counters as `old + 1`.

The generic `test_user` retains unrestricted Account visibility and now has a
real branch/brokerage for valid creation defaults. Scope-sensitive tests must use
`make_user` with explicit branch/context;
ordinary agents are not unrestricted by default.

HTTP domain fixtures use signed established-session tokens with a historical
issued-at and current expiration. This avoids host-clock issued-at/verification
timestamp skew in domain tests without changing production signature/claim
validation. Dedicated authentication tests continue to exercise production token
generation, expiry, refresh, and invalid-token behavior.

Existing known-gap tests may assert historical behavior. Repairs should convert
the corresponding [review probes](test_review_probes.py) into
normal regression tests with the correct invariant rather than treating an
expected failure as passing coverage.

## Current Suite Coverage

The repository now includes **86 backend pytest modules** under `tests/` (with
real-PDF and JSON fixtures in `tests/fixtures/`) and **127 frontend Vitest
files** under `frontend-primevue/src/`. Beyond the core DR-01 through DR-22
safety/concurrency/reconciliation modules above, the backend suite covers:

- **FastAPI / ASGI strangler & typed services**: `test_asgi_strangler.py`,
  `test_validation_foundation.py`, `test_observability.py`, `test_iam.py`,
  `test_catalog.py`, `test_organizations.py`, `test_commissions_and_adjustments.py`,
  `test_crm_slice_a1.py`, `test_activities_slice_a2.py`,
  `test_prospects_slice_a3.py`, `test_accounts_slice_a4a.py`,
  `test_members_slice_a4b.py`, `test_policy_rewrite_slice_b1.py`.
- **Policy rewrite lifecycles & document generation**:
  `test_policy_rewrite_*.py`, `test_coverage_builder_rewrite*.py`,
  `test_rewrite_home_*.py`, `test_auto_quote_preview.py`,
  `test_auto_quote_proposal.py`, `test_home_quote_proposal.py`.
- **Integrations & tooling**: `test_copilot_integration.py`,
  `test_google_oauth_callback.py`, `test_google_reauth.py`,
  `test_standalone_tasks_and_gcal.py`, `test_social_content.py`,
  `test_system_settings.py`.

Run the full backend suite with `TEST_DATABASE_URL` set via `.venv/bin/python -m pytest -q`,
and verify baseline-to-head migration parity (`drop_client_quotes_001` →
`seed_iam_roles_001`) with `.venv/bin/python -m tests.check_migrations`.
