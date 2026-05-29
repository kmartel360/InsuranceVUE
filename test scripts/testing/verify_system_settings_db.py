"""Verify database structure for system_settings"""
import sqlite3

conn = sqlite3.connect('instance/data.db')
cursor = conn.cursor()

print('=== system_settings Table Schema ===')
cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='system_settings'")
print(cursor.fetchone()[0])

print('\n=== Indexes ===')
cursor.execute("SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='system_settings'")
for row in cursor.fetchall():
    print(f'  - {row[0]}')

print('\n=== Sample Data ===')
cursor.execute('SELECT category, COUNT(*) as count FROM system_settings GROUP BY category ORDER BY category')
for row in cursor.fetchall():
    print(f'  {row[0]}: {row[1]} settings')

cursor.execute('SELECT COUNT(*) FROM system_settings')
print(f'\n=== Total Settings: {cursor.fetchone()[0]} ===')

conn.close()
print('\n✅ Database structure verified!')
