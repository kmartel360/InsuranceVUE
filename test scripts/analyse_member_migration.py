#!/usr/bin/env python3
"""
Phase 2 Migration Analysis — Client flat fields → AccountMember records
=======================================================================
READ-ONLY — makes no changes to the database.

What this script reports
------------------------
For every client it checks whether the identity data stored in the flat
Client columns (first_name, last_name, first_name_2, last_name_2, company_name,
phone, email, phones JSON, emails JSON, address columns) is already covered
by an AccountMember record, or whether a seed member needs to be created.

Outputs a plain-text summary to stdout and a detailed CSV to:
    test scripts/migration_analysis_output.csv

Usage
-----
    python "test scripts/analyse_member_migration.py"

The script reads DATABASE_URL from the environment (or a .env file at the
project root).  You can also pass it on the command line:

    DATABASE_URL=postgresql://user:pass@host/db python "test scripts/analyse_member_migration.py"
"""

import os
import sys
import csv
import json
from pathlib import Path
from datetime import datetime

# ── Locate project root and load .env ────────────────────────────────────────
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent

env_path = PROJECT_ROOT / '.env'
if env_path.exists():
    try:
        from dotenv import load_dotenv
        load_dotenv(env_path)
        print(f"[info] Loaded .env from {env_path}")
    except ImportError:
        # Parse manually — only need DATABASE_URL
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    k, _, v = line.partition('=')
                    os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

# ── Database connection ───────────────────────────────────────────────────────
DATABASE_URL = os.getenv('DATABASE_URL')
if not DATABASE_URL:
    print('\n[error] DATABASE_URL is not set.')
    print('  Set it in a .env file at the project root, or pass it on the command line:')
    print('  DATABASE_URL=postgresql://user:pass@host/db python "test scripts/analyse_member_migration.py"')
    sys.exit(1)

try:
    import psycopg2
    import psycopg2.extras
except ImportError:
    # Try psycopg2-binary
    print('[info] psycopg2 not found — trying psycopg2-binary via pip install...')
    import subprocess
    subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'psycopg2-binary', '-q'])
    import psycopg2
    import psycopg2.extras

# SQLAlchemy uses postgresql+psycopg2:// — strip the dialect prefix for psycopg2 directly
db_url = DATABASE_URL.replace('postgresql+psycopg2://', 'postgresql://')

try:
    conn = psycopg2.connect(db_url, cursor_factory=psycopg2.extras.RealDictCursor)
    conn.set_session(readonly=True, autocommit=True)
    print(f'[info] Connected to database.')
except Exception as exc:
    print(f'[error] Could not connect: {exc}')
    sys.exit(1)

cur = conn.cursor()

# ── Helpers ───────────────────────────────────────────────────────────────────

def has_value(*args):
    """True if any arg is a non-empty, non-None string."""
    return any(bool(str(a).strip()) if a is not None else False for a in args)


def parse_json_list(val):
    if val is None:
        return []
    if isinstance(val, list):
        return val
    try:
        return json.loads(val) or []
    except Exception:
        return []


def build_member_name(first, last):
    parts = [p.strip() for p in [first or '', last or ''] if p and p.strip()]
    return ' '.join(parts)


# ── Counters ──────────────────────────────────────────────────────────────────
stats = {
    'total_clients': 0,
    'commercial': 0,
    'personal': 0,
    'farm': 0,
    'other_type': 0,

    # Clients already fully covered by members
    'already_has_identity_member': 0,

    # Clients that need a seed member created
    'needs_entity_member': 0,          # commercial: no entity member, has company_name
    'needs_entity_member_no_name': 0,  # commercial: no entity member, NO company_name either

    'needs_primary_insured': 0,        # personal: no insured member, has first_name
    'needs_primary_insured_no_name': 0,# personal: no insured member, NO first_name either

    'needs_second_insured': 0,         # personal: has first_name_2/last_name_2, not yet a member

    # Address data available to migrate
    'has_address_data': 0,
    'has_phones_json': 0,
    'has_emails_json': 0,
    'has_legacy_phone': 0,
    'has_legacy_email': 0,

    # Members already present per type
    'member_entity_count': 0,
    'member_insured_count': 0,
    'member_contact_count': 0,
    'total_members': 0,
}

rows_detail = []  # for CSV

# ── Query all clients with their member counts ────────────────────────────────
print('[info] Querying clients ...')
cur.execute("""
    SELECT
        c.customer_code,
        c.customer_type,
        c.name,
        c.first_name,
        c.last_name,
        c.first_name_2,
        c.last_name_2,
        c.company_name,
        c.phone,
        c.email,
        c.phones,
        c.emails,
        c.address,
        c.address1,
        c.address2,
        c.city,
        c.province,
        c.postal_code,
        c.active,
        -- member counts
        COUNT(m.id) FILTER (WHERE m.member_type = 'entity')  AS cnt_entity,
        COUNT(m.id) FILTER (WHERE m.member_type = 'insured') AS cnt_insured,
        COUNT(m.id) FILTER (WHERE m.member_type = 'contact') AS cnt_contact,
        COUNT(m.id)                                           AS cnt_total
    FROM client c
    LEFT JOIN account_members m ON m.customer_code = c.customer_code
    GROUP BY c.customer_code
    ORDER BY c.customer_code
""")
clients = cur.fetchall()

print(f'[info] Found {len(clients):,} clients. Analysing ...')

for c in clients:
    stats['total_clients'] += 1
    ctype = (c['customer_type'] or 'personal').lower()

    if ctype == 'commercial':
        stats['commercial'] += 1
    elif ctype == 'personal':
        stats['personal'] += 1
    elif ctype == 'farm':
        stats['farm'] += 1
    else:
        stats['other_type'] += 1

    cnt_entity  = int(c['cnt_entity'] or 0)
    cnt_insured = int(c['cnt_insured'] or 0)
    cnt_contact = int(c['cnt_contact'] or 0)
    cnt_total   = int(c['cnt_total'] or 0)

    stats['total_members']         += cnt_total
    stats['member_entity_count']   += cnt_entity
    stats['member_insured_count']  += cnt_insured
    stats['member_contact_count']  += cnt_contact

    phones_json  = parse_json_list(c['phones'])
    emails_json  = parse_json_list(c['emails'])

    has_address = has_value(c['address1'], c['address'], c['city'], c['province'], c['postal_code'])
    has_phones_j = bool(phones_json)
    has_emails_j = bool(emails_json)
    has_leg_ph   = has_value(c['phone'])
    has_leg_em   = has_value(c['email'])

    if has_address:     stats['has_address_data'] += 1
    if has_phones_j:    stats['has_phones_json'] += 1
    if has_emails_j:    stats['has_emails_json'] += 1
    if has_leg_ph:      stats['has_legacy_phone'] += 1
    if has_leg_em:      stats['has_legacy_email'] += 1

    # ── Determine migration action ────────────────────────────────────────────
    action_flags = []
    migration_needed = False

    if ctype == 'commercial':
        if cnt_entity == 0:
            migration_needed = True
            if has_value(c['company_name']):
                stats['needs_entity_member'] += 1
                action_flags.append('CREATE_ENTITY')
            else:
                stats['needs_entity_member_no_name'] += 1
                action_flags.append('CREATE_ENTITY_NO_NAME')
        else:
            stats['already_has_identity_member'] += 1
            action_flags.append('OK_entity')
    else:
        # personal / farm / other
        if cnt_insured == 0:
            migration_needed = True
            if has_value(c['first_name']):
                stats['needs_primary_insured'] += 1
                action_flags.append('CREATE_INSURED_PRIMARY')
            else:
                stats['needs_primary_insured_no_name'] += 1
                action_flags.append('CREATE_INSURED_NO_NAME')
        else:
            stats['already_has_identity_member'] += 1
            action_flags.append('OK_insured')

        # Second person (spouse / partner)
        if has_value(c['first_name_2']) and cnt_insured < 2:
            migration_needed = True
            stats['needs_second_insured'] += 1
            action_flags.append('CREATE_INSURED_SECOND')

    # Contact/address data that should migrate onto the seed member
    data_to_migrate = []
    if has_address:     data_to_migrate.append('address')
    if has_phones_j:    data_to_migrate.append(f'phones_json({len(phones_json)})')
    if has_emails_j:    data_to_migrate.append(f'emails_json({len(emails_json)})')
    if has_leg_ph:      data_to_migrate.append('legacy_phone')
    if has_leg_em:      data_to_migrate.append('legacy_email')

    rows_detail.append({
        'customer_code':    c['customer_code'],
        'customer_type':    ctype,
        'name':             c['name'],
        'active':           c['active'],
        'action':           ' | '.join(action_flags),
        'migration_needed': migration_needed,
        # flat fields
        'flat_first_name':  c['first_name'] or '',
        'flat_last_name':   c['last_name'] or '',
        'flat_first_name_2':c['first_name_2'] or '',
        'flat_last_name_2': c['last_name_2'] or '',
        'flat_company_name':c['company_name'] or '',
        # member counts
        'cnt_entity':  cnt_entity,
        'cnt_insured': cnt_insured,
        'cnt_contact': cnt_contact,
        'cnt_total':   cnt_total,
        # data to carry forward
        'contact_data_to_migrate': ', '.join(data_to_migrate) or 'none',
    })

cur.close()
conn.close()

# ── Print summary ─────────────────────────────────────────────────────────────
SEP = '─' * 72

print()
print(SEP)
print('  PHASE 2 MIGRATION ANALYSIS — AccountMember seed')
print(f'  Generated: {datetime.now().strftime("%Y-%m-%d %H:%M")}')
print(SEP)

print(f'\n  Total clients:            {stats["total_clients"]:>6,}')
print(f'    Personal:               {stats["personal"]:>6,}')
print(f'    Commercial:             {stats["commercial"]:>6,}')
print(f'    Farm:                   {stats["farm"]:>6,}')
print(f'    Other/unset:            {stats["other_type"]:>6,}')

print(f'\n  Existing AccountMembers:  {stats["total_members"]:>6,}')
print(f'    entity:                 {stats["member_entity_count"]:>6,}')
print(f'    insured:                {stats["member_insured_count"]:>6,}')
print(f'    contact:                {stats["member_contact_count"]:>6,}')

print(f'\n  Already has identity member (no action): {stats["already_has_identity_member"]:>6,}')

print(f'\n  Needs migration:')
print(f'    CREATE_ENTITY (has company_name):        {stats["needs_entity_member"]:>6,}')
print(f'    CREATE_ENTITY_NO_NAME (no company_name): {stats["needs_entity_member_no_name"]:>6,}')
print(f'    CREATE_INSURED_PRIMARY (has first_name): {stats["needs_primary_insured"]:>6,}')
print(f'    CREATE_INSURED_NO_NAME (no first_name):  {stats["needs_primary_insured_no_name"]:>6,}')
print(f'    CREATE_INSURED_SECOND (spouse/partner):  {stats["needs_second_insured"]:>6,}')

total_need_migration = (
    stats["needs_entity_member"] +
    stats["needs_entity_member_no_name"] +
    stats["needs_primary_insured"] +
    stats["needs_primary_insured_no_name"]
)
print(f'\n  Total clients needing at least one seed member: {total_need_migration:>6,}')

print(f'\n  Contact data available to migrate onto seed members:')
print(f'    Clients with address data:   {stats["has_address_data"]:>6,}')
print(f'    Clients with phones JSON:    {stats["has_phones_json"]:>6,}')
print(f'    Clients with emails JSON:    {stats["has_emails_json"]:>6,}')
print(f'    Clients with legacy phone:   {stats["has_legacy_phone"]:>6,}')
print(f'    Clients with legacy email:   {stats["has_legacy_email"]:>6,}')

# ── Spot-check: show a few examples that need migration ──────────────────────
needs_work = [r for r in rows_detail if r['migration_needed']]
sample = needs_work[:10]
if sample:
    print(f'\n  Sample of clients needing migration (first {len(sample)} of {len(needs_work)}):')
    print(f'  {"Code":<8} {"Type":<12} {"Action":<35} {"Name":<30}')
    print(f'  {"─"*8} {"─"*12} {"─"*35} {"─"*30}')
    for r in sample:
        print(f'  {r["customer_code"]:<8} {r["customer_type"]:<12} {r["action"]:<35} {r["name"][:30]:<30}')

# ── Write CSV ─────────────────────────────────────────────────────────────────
csv_path = SCRIPT_DIR / 'migration_analysis_output.csv'
fieldnames = [
    'customer_code', 'customer_type', 'name', 'active',
    'action', 'migration_needed',
    'flat_first_name', 'flat_last_name',
    'flat_first_name_2', 'flat_last_name_2',
    'flat_company_name',
    'cnt_entity', 'cnt_insured', 'cnt_contact', 'cnt_total',
    'contact_data_to_migrate',
]
with open(csv_path, 'w', newline='', encoding='utf-8') as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows_detail)

print(f'\n  Full detail written to: {csv_path}')
print(SEP)
print()
print('  Next step: run phase2_seed_members.py (which will be built after you')
print('  review this report) to perform the actual migration in a transaction.')
print(SEP)
print()
