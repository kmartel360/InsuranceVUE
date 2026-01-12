"""
Check the actual column type in PostgreSQL
"""
import psycopg2

conn = psycopg2.connect("postgresql://insurance_user:adminadmin@192.168.0.19:6332/insurance_db")
cur = conn.cursor()

# Check column type
cur.execute("""
    SELECT column_name, data_type, character_maximum_length
    FROM information_schema.columns
    WHERE table_name = 'policy_event' AND column_name = 'statement_month'
""")

result = cur.fetchone()
if result:
    print(f"Column: {result[0]}")
    print(f"Data Type: {result[1]}")
    print(f"Max Length: {result[2]}")
else:
    print("Column not found")

# Check some actual data
print("\nSample data:")
cur.execute("SELECT statement_month FROM policy_event WHERE statement_month IS NOT NULL LIMIT 5")
for row in cur.fetchall():
    print(f"  {row[0]} (type: {type(row[0]).__name__})")

cur.close()
conn.close()
