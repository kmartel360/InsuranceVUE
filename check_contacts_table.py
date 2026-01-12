"""
Check if contacts table exists
"""
import psycopg2

conn = psycopg2.connect("postgresql://insurance_user:adminadmin@192.168.0.19:6332/insurance_db")
cur = conn.cursor()

# Check if table exists
cur.execute("""
    SELECT EXISTS (
        SELECT FROM information_schema.tables 
        WHERE table_name = 'contacts'
    )
""")
exists = cur.fetchone()[0]
print(f"Table 'contacts' exists: {exists}")

if exists:
    # Get column info
    cur.execute("""
        SELECT column_name, data_type, is_nullable
        FROM information_schema.columns
        WHERE table_name = 'contacts'
        ORDER BY ordinal_position
    """)
    print("\nColumns:")
    for row in cur.fetchall():
        print(f"  {row[0]:20} {row[1]:20} NULL={row[2]}")
    
    # Get row count
    cur.execute("SELECT COUNT(*) FROM contacts")
    count = cur.fetchone()[0]
    print(f"\nRow count: {count}")

cur.close()
conn.close()
