"""
Check and fix PostgreSQL sequences after data migration
"""
import psycopg2

conn = psycopg2.connect("postgresql://insurance_user:adminadmin@192.168.0.19:6332/insurance_db")
cur = conn.cursor()

tables_with_sequences = [
    ('policy', 'policy_id_seq'),
    ('policy_event', 'policy_event_id_seq'),
    ('policy_type', 'policy_type_id_seq'),
    ('insurance_company', 'insurance_company_id_seq'),
    ('contact', 'contact_id_seq'),
    ('todo', 'todo_id_seq'),
    ('user', 'user_id_seq'),
    ('role', 'role_id_seq'),
    ('budget', 'budget_id_seq'),
    ('budget_month', 'budget_month_id_seq'),
]

print("Checking and fixing sequences...")
print("=" * 80)

for table, sequence in tables_with_sequences:
    # Get current max ID in table
    try:
        cur.execute(f"SELECT MAX(id) FROM {table}")
        max_id = cur.fetchone()[0]
        if max_id is None:
            max_id = 0
        
        # Get current sequence value
        cur.execute(f"SELECT last_value FROM {sequence}")
        seq_value = cur.fetchone()[0]
        
        print(f"\n{table}:")
        print(f"  Max ID in table: {max_id}")
        print(f"  Sequence value:  {seq_value}")
        
        if max_id > seq_value:
            # Fix sequence
            new_value = max_id + 1
            cur.execute(f"SELECT setval('{sequence}', {new_value})")
            conn.commit()  # Commit after each fix
            print(f"  ✓ Fixed: Set sequence to {new_value}")
        elif max_id < seq_value:
            print(f"  ⚠ Sequence ahead of data (OK)")
        else:
            print(f"  ✓ Sequence in sync")
    except Exception as e:
        conn.rollback()  # Rollback on error
        print(f"  ⚠ Skipped: {str(e)[:50]}")

conn.commit()
cur.close()
conn.close()

print("\n" + "=" * 80)
print("✓ Sequence check complete")
