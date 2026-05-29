"""
Backfill Policy Commission Assignment
======================================
One-time data migration for single-brokerage, single-branch, single-user setups.

What it does:
  1. Verifies exactly 1 brokerage, 1 branch, 1 active user exist (or uses IDs you
     supply via --brokerage-id / --branch-id / --user-id).
  2. Updates every Policy where branch_id IS NULL → the target branch.
  3. Updates every Policy where writing_user_id IS NULL → the target user.
  4. Updates the target User's brokerage_id / branch_id if they are NULL.
  5. Re-runs the CommissionCalculator on every PolicyEvent that currently
     has no commission_calculation_id (so the three-way split is computed
     with the correct BBA/UCA structure).

Run in dry-run mode first (no DB writes):
    python scripts/migration/backfill_policy_commission_assignment.py --dry-run

Then commit:
    python scripts/migration/backfill_policy_commission_assignment.py

Override targets:
    python scripts/migration/backfill_policy_commission_assignment.py \\
        --brokerage-id 1 --branch-id 1 --user-id 2
"""
import sys
import os
import argparse
from pathlib import Path

# ---------------------------------------------------------------------------
# Bootstrap: add project root to sys.path so we can import the Flask app
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from app import create_app
from app.extensions import db
import models
from app.services.commission_calculator import CommissionCalculator


def parse_args():
    p = argparse.ArgumentParser(description='Backfill policy commission assignment')
    p.add_argument('--dry-run', action='store_true',
                   help='Print what would change without writing to the DB')
    p.add_argument('--brokerage-id', type=int, default=None)
    p.add_argument('--branch-id',    type=int, default=None)
    p.add_argument('--user-id',      type=int, default=None)
    p.add_argument('--skip-recalc',  action='store_true',
                   help='Skip commission recalculation step (just fix FKs)')
    return p.parse_args()


def resolve_targets(args, dry_run):
    """Return (brokerage, branch, user) — abort with clear message if ambiguous."""

    # --- Brokerage ---
    if args.brokerage_id:
        brokerage = models.Brokerage.query.get(args.brokerage_id)
        if not brokerage:
            sys.exit(f'ERROR: No brokerage with id={args.brokerage_id}')
    else:
        brokerages = models.Brokerage.query.all()
        if len(brokerages) == 0:
            sys.exit('ERROR: No brokerages found in DB. Create one first.')
        if len(brokerages) > 1:
            ids = ', '.join(str(b.id) for b in brokerages)
            sys.exit(
                f'ERROR: {len(brokerages)} brokerages found (ids: {ids}). '
                'Use --brokerage-id to specify which one to use.'
            )
        brokerage = brokerages[0]

    # --- Branch ---
    if args.branch_id:
        branch = models.Branch.query.get(args.branch_id)
        if not branch:
            sys.exit(f'ERROR: No branch with id={args.branch_id}')
        if branch.brokerage_id != brokerage.id:
            sys.exit(
                f'ERROR: Branch {branch.id} belongs to brokerage '
                f'{branch.brokerage_id}, not {brokerage.id}.'
            )
    else:
        branches = models.Branch.query.filter_by(brokerage_id=brokerage.id).all()
        if len(branches) == 0:
            sys.exit(f'ERROR: No branches found under brokerage {brokerage.id}.')
        if len(branches) > 1:
            ids = ', '.join(str(b.id) for b in branches)
            sys.exit(
                f'ERROR: {len(branches)} branches found (ids: {ids}). '
                'Use --branch-id to specify which one to use.'
            )
        branch = branches[0]

    # --- User ---
    if args.user_id:
        user = models.User.query.get(args.user_id)
        if not user:
            sys.exit(f'ERROR: No user with id={args.user_id}')
    else:
        users = models.User.query.filter_by(active=True).all()
        # Exclude system/admin-only accounts if possible
        if len(users) == 0:
            sys.exit('ERROR: No active users found.')
        if len(users) > 1:
            ids = ', '.join(f'{u.id} ({u.email})' for u in users)
            sys.exit(
                f'ERROR: {len(users)} active users found ({ids}). '
                'Use --user-id to specify the writing agent.'
            )
        user = users[0]

    return brokerage, branch, user


def run(args):
    dry_run = args.dry_run
    tag = '[DRY RUN] ' if dry_run else ''

    print('=' * 60)
    print(f'{tag}Policy Commission Backfill')
    print('=' * 60)

    brokerage, branch, user = resolve_targets(args, dry_run)

    print(f'\nTarget brokerage : {brokerage.id} — {brokerage.name}')
    print(f'Target branch    : {branch.id} — {branch.name}')
    print(f'Target user      : {user.id} — {user.email}')

    # ------------------------------------------------------------------
    # 1. Fix user's own brokerage_id / branch_id if missing
    # ------------------------------------------------------------------
    user_changes = {}
    if user.brokerage_id is None:
        user_changes['brokerage_id'] = (None, brokerage.id)
    if user.branch_id is None:
        user_changes['branch_id'] = (None, branch.id)

    if user_changes:
        print(f'\n{tag}Update user {user.id} ({user.email}):')
        for field, (old, new) in user_changes.items():
            print(f'  {field}: {old!r} -> {new!r}')
        if not dry_run:
            for field, (_, new) in user_changes.items():
                setattr(user, field, new)
    else:
        print(f'\nUser {user.id} already has brokerage_id and branch_id set. [OK]')

    # ------------------------------------------------------------------
    # 2. Backfill policies with NULL branch_id or writing_user_id
    # ------------------------------------------------------------------
    policies_needing_branch = models.Policy.query.filter(
        models.Policy.branch_id.is_(None)
    ).all()
    policies_needing_writer = models.Policy.query.filter(
        models.Policy.writing_user_id.is_(None)
    ).all()

    # Union: all policies that need ANY fix
    all_policy_ids_to_fix = set(
        p.id for p in policies_needing_branch + policies_needing_writer
    )

    print(f'\n{tag}Policies missing branch_id    : {len(policies_needing_branch)}')
    print(f'{tag}Policies missing writing_user  : {len(policies_needing_writer)}')
    print(f'{tag}Unique policies needing update : {len(all_policy_ids_to_fix)}')

    if not dry_run and all_policy_ids_to_fix:
        # Bulk UPDATE is faster than row-by-row for large sets
        if policies_needing_branch:
            db.session.execute(
                db.update(models.Policy)
                .where(models.Policy.branch_id.is_(None))
                .values(branch_id=branch.id)
            )
        if policies_needing_writer:
            db.session.execute(
                db.update(models.Policy)
                .where(models.Policy.writing_user_id.is_(None))
                .values(writing_user_id=user.id)
            )
        print(f'  -> branch_id and writing_user_id backfilled on {len(all_policy_ids_to_fix)} policies.')
    elif dry_run and all_policy_ids_to_fix:
        print(f'  -> Would set branch_id={branch.id}, writing_user_id={user.id} on those policies.')

    # ------------------------------------------------------------------
    # 3. Recalculate commission for events with no calculation record
    # ------------------------------------------------------------------
    if args.skip_recalc:
        print('\nSkipping commission recalculation (--skip-recalc).')
    else:
        events_without_calc = models.PolicyEvent.query.filter(
            models.PolicyEvent.commission_calculation_id.is_(None),
            models.PolicyEvent.deleted_at.is_(None),
        ).all()

        print(f'\n{tag}Policy events without commission calculation: {len(events_without_calc)}')

        if dry_run:
            print(f'  -> Would run CommissionCalculator on {len(events_without_calc)} events.')
        else:
            calc_ok = 0
            calc_skip = 0
            calc_err = 0
            for event in events_without_calc:
                try:
                    result = CommissionCalculator.calculate_for_policy_event(event)
                    if result:
                        calc_ok += 1
                    else:
                        calc_skip += 1
                except Exception as exc:
                    calc_err += 1
                    print(f'  WARN: event {event.id} (policy {event.policy_id}): {exc}')

            print(f'  Calculated : {calc_ok}')
            print(f'  Skipped    : {calc_skip} (no matching structure found)')
            print(f'  Errors     : {calc_err}')

    # ------------------------------------------------------------------
    # 4. Commit or rollback
    # ------------------------------------------------------------------
    if dry_run:
        print('\n[DRY RUN] No changes written. Re-run without --dry-run to apply.')
        db.session.rollback()
    else:
        try:
            db.session.commit()
            print('\n[OK] All changes committed successfully.')
        except Exception as e:
            db.session.rollback()
            sys.exit(f'\nERROR: Commit failed — {e}')

    print('=' * 60)


if __name__ == '__main__':
    args = parse_args()
    app = create_app()
    with app.app_context():
        run(args)
