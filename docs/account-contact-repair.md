# Account JSON-null contact repair

[Repair command](../scripts/repair_account_contacts.py) normalizes only stored
JSON `null` Account phone/email fields to `[]`. SQL NULL, arrays, other malformed
values, Member profiles, projections, assets and financial history are untouched.
Account version and the ordinary `updated_at` date advance for affected rows.
No application factory, startup jobs or migrations are invoked.

## Preparation

- Production execution requires separate approval. Current authorization covers
  preview/tooling only. Rehearse on an access-controlled disposable copy first;
  the synthetic test service must never receive production data.
- Provide `REPAIR_DATABASE_URL` through a private local environment/secret
  mechanism, using a SQLAlchemy `postgresql+psycopg` URL. There is deliberately no
  fallback to application/development credentials. Never paste or commit it.
- Run from the repository root with its existing environment. Use the read-only
  role for previews. Applying requires an approved role with SELECT/UPDATE on
  Account, SELECT/INSERT on audit logs, and audit sequence access; this document
  does not grant those privileges.
- Store manifests outside the repository in a restricted directory. They contain
  Account identifiers, versions and target metadata, but no names/contact values.

## Preview (no database writes)

```bash
.venv/bin/python -m scripts.repair_account_contacts preview \
  --out /secure/review/account-contacts.json
```

The output file is created exclusively with mode 0600; existing files are never
overwritten. Review the exact Accounts, fields, versions, target and operation ID.
Each listed field has an implicit before-state of JSON null and after-state `[]`.
The command discovers current candidates rather than hard-coding the original
three-Account count. A change in that count requires review, not blind approval.
The preview transaction is read-only. Statement and lock timeouts are explicitly
set per transaction to 15 and 2 seconds.

## Apply (not yet authorized on production)

After approved backup/recovery preparation and rehearsal, an authorized operator
can execute the exact reviewed manifest:

```bash
.venv/bin/python -m scripts.repair_account_contacts apply \
  --preview /secure/review/account-contacts.json \
  --operator 'accountable-operator' \
  --approve-operation '<reviewed-operation-id>'
```

The operator label is explicitly supplied by the accountable CLI operator, not
an authenticated web identity. Use restricted database credentials and retain
execution provenance. Approval is an explicit CLI guard, not a permission grant.

The command validates the manifest, matches database/server/schema identity,
locks Accounts in code order, checks loaded versions and exact JSON-null
before-states, and updates only the reviewed fields. Core SQL explicitly
advances the aggregate version. All updates and per-Account audit records commit
in one transaction; conflicts, permission errors, timeouts and audit failures
abort with a nonzero exit and roll back the batch. Errors are not silently caught
or turned into success.

Audit records include the operation ID, manifest digest, operator, prior version
and exact storage-state transition. Reapplying an identical successfully applied
manifest returns `already_applied`, without restoring earlier state or changing
versions again. Changed manifests do not share that replay identity. Never
automatically obtain new versions and retry a stale approval.

The target binding rejects server address/port changes, including failover; review
a fresh preview rather than bypassing the guard. Empty previews apply as no-ops.
Treat a database commit/connection failure as uncertain until the same manifest's
audit is inspected or its replay result is checked.

## Verification

Rerun the preview and all 26 DR-14 migration preflight predicates. An empty
JSON-null preview does not certify other malformed containers or all migration
constraints. Restore/correction decisions must account for subsequent edits;
do not blindly reverse versions or restore an old before-state.

Synthetic PostgreSQL regressions:

```bash
# Configure TEST_DATABASE_URL as described in testing-postgres.md first.
.venv/bin/python -m pytest tests/test_account_contact_repair.py -q
```

Tests temporarily remove the two checks only in the run-owned test schema to
represent pre-migration legacy rows, then restore them. They cover read-only
preview, JSON versus SQL NULL, preserved contacts/notes, version advancement,
audit/replay, stale and missing rows, late before-state conflicts, audit-failure
rollback, target/manifest validation and CLI approval/private file behavior.

## DBA handoff: backup and isolated-copy rehearsal

The user requested preparation of these steps, not production execution.

1. Use the organization's approved encrypted backup process for `insurance_db`.
   Include schema, data and required role/ownership configuration. Record the
   backup time, database/server identity, recovery procedure and responsible DBA
   in the private operations record. Do not place dumps or credentials here.
2. Verify restoration on a separate, access-controlled PostgreSQL instance or
   disposable database with no application traffic. Record that it restores
   successfully; a backup file's existence alone is not recovery verification.
   Never use the localhost synthetic test service described in testing-postgres.
3. Keep the copy disconnected from application services, schedulers, Google,
   mail and other external integrations. Do not launch the application factory.
   Restrict copied customer data and logs to approved operators and storage.
4. Configure a clearly named copy-only local profile/secret and a restricted
   operator role. The production read-only role should remain read-only.
   Do not share a password in chat. Verify the copy's distinct database/server
   identity before using `REPAIR_DATABASE_URL`.
5. Run the preview command against the copy and inspect its exact scope.
   The production assessment found three Accounts/six fields, but a backup from
   another time may differ. Generate a copy-bound manifest; never change the
   saved production manifest's target to force it to apply.
6. Preserve private before-state evidence, then apply the reviewed copy manifest
   with an accountable operator and its operation ID. Verify repaired fields
   are arrays, versions advance, audits exist, valid/SQL-null contacts and all
   unrelated fields remain unchanged. Replay the identical manifest and require
   `already_applied` with no duplicate audits or version changes.
7. Run all 26 exact predicates from the DR-14 migration on the copy. Contact-only
   success is not whole-database migration clearance. Record any other failures.
   If planning a migration rehearsal, explicitly approve that separately; the
   repair tool itself never runs migrations.
8. Retain the rehearsal result and recovery evidence in private operations
   records. Dispose of the copy using approved data-retention procedures only
   after the owner confirms it is no longer needed.

Return the configured copy profile name, verified backup/restore status and
rehearsal authorization. After a successful rehearsal, production execution
still requires explicit approval, a fresh reviewed production preview, an
identified write-capable operator and the agreed recovery/change window.
