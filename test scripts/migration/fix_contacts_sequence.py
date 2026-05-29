"""
Fix contacts table sequence
"""
import psycopg2

conn = psycopg2.connect("postgresql://insurance_user:adminadmin@192.168.0.19:6332/insurance_db")
cur = conn.cursor()

# Get max ID
cur.execute("SELECT MAX(id) FROM contacts")
max_id = cur.fetchone()[0]
if max_id is None:
    max_id = 0

print(f"Max ID in contacts table: {max_id}")

# Get current sequence value
cur.execute("SELECT last_value FROM contacts_id_seq")
seq_value = cur.fetchone()[0]
print(f"Current sequence value: {seq_value}")

if max_id >= seq_value:
    new_value = max_id + 1
    cur.execute(f"SELECT setval('contacts_id_seq', {new_value})")
    conn.commit()
    print(f"✓ Fixed: Set sequence to {new_value}")
else:
    print(f"✓ Sequence already correct")

cur.close()
conn.close()
