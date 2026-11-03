# Account ownership creation follow-up

## Verified production observations (2026-11-03)

Read-only queries found three remaining Accounts with all three ownership fields
NULL. Their creation dates are 2026-07-28, 2026-08-12 and 2026-08-17; one is
currently a prospect and two are clients. Conversion/source markers do not
identify their original creation endpoint.

Their previously reviewed terms consistently use branch 2 and writer 2.
Branch 2 is **Milton**, under brokerage 2, **All-Risks Insurance Brokers**.
The other 243 Accounts are assigned to branch 2 and writer 2.
After column-level SELECT grants, writer 2 was verified as active admin
`kmartel@all-risks.com` (username `admin`), assigned to brokerage 2 and branch 2.
This confirms the proposed owner from the existing terms, rather than inferring
a historical writer from who performs a repair.

The refreshed Account check still shows all ownership fields NULL:

| Account | Version | Terms | Term branch / writer |
|---|---:|---:|---|
| 364867 | 6 | 1 | 2 / 2 |
| 581734 | 1 | 2 | 2 / 2 |
| 706870 | 3 | 1 | 2 / 2 |

## Observed code defects and historical limits

- Normal Account creation originally saved schema-loaded rows without resolving
  ownership. Git records the shared creation resolver being added on 2026-11-02
  (`30e70d8a`), after all three creation dates.
- Prospect creation is another Account producer. It still bypassed that resolver
  and could return 201 while saving all assignments as NULL. A disposable
  PostgreSQL HTTP regression reproduced this exact behavior.
- Prospect edits directly assigned request ownership fields, including NULL.
  Generic Account edits likewise accepted nullable ownership without validating
  the resulting branch/brokerage/writer combination.
- Account ownership FKs are nullable with `ON DELETE SET NULL`. Assigned Policies
  do not automatically populate their parent Account's ownership.

These are verified ways the inconsistency could arise, not proof of which
request, import, or deletion produced each historical row.

After audit SELECT was granted, a bounded search by the three Account codes
and embedded references found one Account audit: Account 364867 was renamed
from 625539 on 2026-07-30 by `kmartel@all-risks.com` (audit 161). Searching the
old code found no additional creation/ownership audit. The rename audit has
record counts but no ownership before/after snapshot, so it does not establish
whether ownership was already missing or changed during the rename. An embedded
reference also found a later transaction audit, not an Account ownership change.
No creation/ownership audits were found for the other two codes. Missing audit
evidence cannot identify their precise historical creation path.

## Local remediation

- Reuse the shared Account resolver for prospect creation, including creator
  defaults, active branch/writer checks, branch/brokerage consistency and scope.
- Validate prospect ownership IDs with the existing Account schema. Preserve
  `assigned_user_id` compatibility and reject conflicting writer aliases.
- Validate changed ownership on both Account and prospect edits using the same
  resolver. Reject clearing assignments or incomplete legacy repairs; do not
  assign the operator during unrelated edits.
- Record creation/ownership-update audits in the same transaction as the row.
- Cover default and explicit assignment, invalid/out-of-scope IDs, clearing
  attempts, rollback behavior, audit content and unchanged legacy ownership with
  focused PostgreSQL-backed HTTP regressions.

Validation: 135 tests passed across the ownership, domain-safety and optimistic-
concurrency suites on disposable PostgreSQL. Pylance reported no syntax errors
in the three changed backend files; `git diff --check` passed.

No production data was changed or code deployed by this investigation. The three
existing Accounts still require a separately approved repair; writer identity
is now confirmed. Organization/user hard-deletes and offline imports
remain separate potential sources of NULL ownership; no database NOT NULL
constraint was added because that would conflict with existing SET NULL rules.
