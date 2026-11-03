# Nine migration-error Accounts: proposed hard-delete

The user confirmed all nine Accounts are invalid migration artifacts and approved
removal of their reviewed attachments, while preserving all global Member
profiles and Google contacts. No production deletion has been executed by the
assistant.

## Exact reviewed scope

- Accounts: 188015, 261689, 425641, 467391, 509969, 688675, 842254,
  868903, 888887.
- Nine Account-member links only; preserve all global Members, including the
  shared Member associated with Account 509969.
- Activities 20, 21, 22 and 541.
- Document metadata 37, 38 and 39; no external activity/change-log/generation
  references were found.
- Unissued pending quote term 643, identity 358, Auto shell 64 and its one
  insured relationship (Member 295 remains).
- Clear only Google contact 403's invalid Account match. Preserve its Member or
  company match and the Google contact itself.

The quote currently has no transactions, ledger entries, legacy commission
calculations, statement items, Auto drivers, vehicles or Auto changes.
The SQL checks these conditions again before deleting. No financial deletion or
commission recalculation is authorized by this cleanup.

## Execution

Use [the cleanup SQL](./delete_migration_error_accounts.sql) as an authorized DBA,
not the read-only review role. The app's Delete Account action only deactivates;
it does not perform this hard-delete.

1. Rehearse on the approved isolated restored copy first. Execute the whole
   script, not individual selections. Its default final `ROLLBACK` deliberately
   leaves everything unchanged.
2. The script locks the listed dependency tables briefly, validates exact Account
   versions and attachment scope, audits database before-states, clears cyclic
   FKs in order and deletes only the approved records. Locks block writes to
   these tables; use a short maintenance window, not unattended peak-time use.
3. Expect `remaining_target_accounts = 0` inside the transaction. An exception
   means stop and refresh the review, not remove the guard. If the SQL client
   stops on an error, explicitly issue `ROLLBACK` to release locks.
4. After successful restored-copy rehearsal and explicit production execution
   approval, change only the final `ROLLBACK` to `COMMIT`. Use a fresh review if
   versions or attachments have changed. Reverify backup recovery readiness.
5. Recheck all nine Account codes are absent, all Members/Google contacts remain,
   and there are no orphan or dangling references. Rerunning after deletion
   intentionally fails the nine-Account existence guard.

Audit rows retain private database snapshots including original document paths.
Do not export those snapshots to source control. The SQL does **not** delete
physical document/PDF files from disk or Google data remotely. Retained files
need a separately reviewed retention/removal step; do not recursively remove
Account directories. Stored snapshots are not a complete recovery procedure:
use the tested backup and agreed restore process if recovery is needed.

## Validation and limits

The cleanup is tested using synthetic data in the guarded disposable PostgreSQL
schema, not a restored production-data copy. Tests cover rollback-only default,
successful deletion preserving shared Members and Google Member matches,
changed-version refusal, financial-history refusal, external document-use
refusal and added Member-link refusal.

The review enumerated the live Account FK graph and known FK-free Account-code
references. Unmodeled references in external systems, file contents or arbitrary
JSON/text are outside this review. A passing SQL rehearsal does not certify
those external dependencies.
