import csv
from collections import Counter

path = r'test scripts\migration_analysis_output.csv'
rows = list(csv.DictReader(open(path, encoding='utf-8')))

total = len(rows)
actions = Counter()
types = Counter()
needs_migration = [r for r in rows if r['migration_needed'] == 'True']
has_second = [r for r in rows if 'CREATE_INSURED_SECOND' in r['action']]
no_name_entity = [r for r in rows if 'CREATE_ENTITY_NO_NAME' in r['action']]
no_name_insured = [r for r in rows if 'CREATE_INSURED_NO_NAME' in r['action']]

for r in rows:
    for a in r['action'].split('|'):
        actions[a.strip()] += 1
    types[r['customer_type']] += 1

print(f'Total clients: {total}')
print(f'Types: {dict(types)}')
print()
print('Action breakdown:')
for k, v in actions.most_common():
    print(f'  {k}: {v}')
print()
print(f'Needs migration: {len(needs_migration)}')
print(f'No-name entities (manual review): {len(no_name_entity)}')
print(f'No-name insureds (manual review): {len(no_name_insured)}')
print(f'Has spouse/second insured to create: {len(has_second)}')

nm_address = sum(1 for r in needs_migration if 'address' in r['contact_data_to_migrate'])
nm_phones  = sum(1 for r in needs_migration if 'phones_json' in r['contact_data_to_migrate'])
nm_emails  = sum(1 for r in needs_migration if 'emails_json' in r['contact_data_to_migrate'])
nm_lph     = sum(1 for r in needs_migration if 'legacy_phone' in r['contact_data_to_migrate'])
nm_lem     = sum(1 for r in needs_migration if 'legacy_email' in r['contact_data_to_migrate'])
print()
print('Contact data on clients needing migration:')
print(f'  With address:       {nm_address}')
print(f'  With phones JSON:   {nm_phones}')
print(f'  With emails JSON:   {nm_emails}')
print(f'  With legacy phone:  {nm_lph}')
print(f'  With legacy email:  {nm_lem}')
print()

if no_name_entity:
    print('Sample CREATE_ENTITY_NO_NAME (first 5):')
    for r in no_name_entity[:5]:
        print(f'  {r["customer_code"]} | stored name="{r["name"]}"')

if no_name_insured:
    print('Sample CREATE_INSURED_NO_NAME (first 5):')
    for r in no_name_insured[:5]:
        print(f'  {r["customer_code"]} | stored name="{r["name"]}"')

if has_second:
    print('Sample second insureds to create (first 5):')
    for r in has_second[:5]:
        n1 = (r['flat_first_name'] + ' ' + r['flat_last_name']).strip()
        n2 = (r['flat_first_name_2'] + ' ' + r['flat_last_name_2']).strip()
        code = r['customer_code']
        name = r['name']
        print(f'  {code} | primary="{n1}" second="{n2}" | stored name="{name}"')

# Extra: member count distribution
import statistics
totals  = [int(r['cnt_total'])   for r in rows]
print()
print('Member count distribution across all clients:')
print(f'  0 members:  {sum(1 for t in totals if t == 0)}')
print(f'  1 member:   {sum(1 for t in totals if t == 1)}')
print(f'  2 members:  {sum(1 for t in totals if t == 2)}')
print(f'  3+ members: {sum(1 for t in totals if t >= 3)}')
print(f'  max:        {max(totals)},  avg: {statistics.mean(totals):.2f}')

# 3+ member accounts
three_plus = [r for r in rows if int(r['cnt_total']) >= 3]
if three_plus:
    print()
    print('Clients with 3+ members (manual review):')
    for r in three_plus:
        print(f'  {r["customer_code"]} | {r["customer_type"]} | total={r["cnt_total"]} '
              f'(entity={r["cnt_entity"]} insured={r["cnt_insured"]} contact={r["cnt_contact"]}) | {r["name"]}')

# Spouse flat data across ALL clients (not just needs_migration)
has_spouse = [r for r in rows if r['flat_first_name_2'].strip() or r['flat_last_name_2'].strip()]
print()
print(f'Clients with first_name_2 / last_name_2 flat data (potential spouse): {len(has_spouse)}')
for r in has_spouse:
    n2   = (r['flat_first_name_2'] + ' ' + r['flat_last_name_2']).strip()
    ni   = int(r['cnt_insured'])
    code = r['customer_code']
    name = r['name']
    status = 'OK (2+ insured members exist)' if ni >= 2 else 'REVIEW (only 1 insured member)'
    print(f'  {code} | second="{n2}" | insured_members={ni} | {status} | name="{name}"')
