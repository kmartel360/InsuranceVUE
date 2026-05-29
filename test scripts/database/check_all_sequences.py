"""
Check and fix ALL PostgreSQL sequences
"""
import psycopg2

conn = psycopg2.connect("postgresql://insurance_user:adminadmin@192.168.0.19:6332/insurance_db")
cur = conn.cursor()

# Get all sequences and their associated tables
cur.execute("""
    SELECT 
        s.relname as sequence_name,
        t.relname as table_name,
        a.attname as column_name
    FROM pg_class s
    JOIN pg_depend d ON d.objid = s.oid
    JOIN pg_class t ON d.refobjid = t.oid
    JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = d.refobjsubid
    WHERE s.relkind = 'S'
    AND t.relkind = 'r'
    ORDER BY t.relname, s.relname
""")

sequences = cur.fetchall()

print("=" * 80)
print("Checking and Fixing ALL Database Sequences")
print("=" * 80)

fixed_count = 0
ok_count = 0
skipped_count = 0

for seq_name, table_name, column_name in sequences:
    print(f"\n{table_name}.{column_name} -> {seq_name}")
    
    try:
        # Get max ID from table
        cur.execute(f"SELECT MAX({column_name}) FROM {table_name}")
        max_id = cur.fetchone()[0]
        if max_id is None:
            max_id = 0
        
        # Get current sequence value
        cur.execute(f"SELECT last_value FROM {seq_name}")
        seq_value = cur.fetchone()[0]
        
        print(f"  Max ID in table:  {max_id}")
        print(f"  Sequence value:   {seq_value}")
        
        if max_id > seq_value:
            # Fix sequence
            new_value = max_id + 1
            cur.execute(f"SELECT setval('{seq_name}', {new_value})")
            conn.commit()
            print(f"  ✓ FIXED: Set to {new_value}")
            fixed_count += 1
        elif max_id < seq_value:
            print(f"  ✓ OK: Sequence ahead of data")
            ok_count += 1
        else:
            print(f"  ✓ OK: Sequence in sync")
            ok_count += 1
            
    except Exception as e:
        conn.rollback()
        print(f"  ⚠ SKIPPED: {str(e)[:60]}")
        skipped_count += 1

cur.close()
conn.close()

print("\n" + "=" * 80)
print(f"Summary:")
print(f"  Fixed:   {fixed_count}")
print(f"  OK:      {ok_count}")
print(f"  Skipped: {skipped_count}")
print(f"  Total:   {len(sequences)}")
print("=" * 80)
