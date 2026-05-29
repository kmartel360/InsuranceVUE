import json

# Load the latest backup
with open('data_backup_20260112_151713.json', 'r') as f:
    data = json.load(f)

# Check a sample policy_event row
sample = data['tables']['policy_event']['rows'][0]

print("Sample policy_event row:")
print(f"  created_at: '{sample['created_at']}' (len: {len(str(sample['created_at']))})")
print(f"  updated_at: '{sample['updated_at']}' (len: {len(str(sample['updated_at']))})")
print(f"  policy_number: '{sample['policy_number']}' (len: {len(sample['policy_number'])})")
print(f"  client_customer_code: '{sample['client_customer_code']}' (len: {len(sample['client_customer_code'])})")
print(f"  statement_month: '{sample['statement_month']}' (len: {len(sample['statement_month'])})")
print(f"  transaction_type: '{sample['transaction_type']}' (len: {len(sample['transaction_type'])})")

# Find the longest values
max_policy = max((r['policy_number'] for r in data['tables']['policy_event']['rows'] if r['policy_number']), key=len)
max_customer = max((r['client_customer_code'] for r in data['tables']['policy_event']['rows'] if r['client_customer_code']), key=len)
max_created = max((r['created_at'] for r in data['tables']['policy_event']['rows'] if r['created_at']), key=lambda x: len(str(x)))
max_updated = max((r['updated_at'] for r in data['tables']['policy_event']['rows'] if r['updated_at']), key=lambda x: len(str(x)))

print(f"\nLongest values:")
print(f"  policy_number: '{max_policy}' (len: {len(max_policy)})")
print(f"  client_customer_code: '{max_customer}' (len: {len(max_customer)})")
print(f"  created_at: '{max_created}' (len: {len(str(max_created))})")
print(f"  updated_at: '{max_updated}' (len: {len(str(max_updated))})")
