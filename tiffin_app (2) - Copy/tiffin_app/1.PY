import sqlite3, os

db_path = os.path.join(os.path.dirname(__file__), 'tiffin.db')

if not os.path.exists(db_path):
    print("Database file not found at:", db_path)
    exit(1)

conn = sqlite3.connect(db_path)
c = conn.cursor()

# Get all tables
c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
tables = c.fetchall()

print("\n📌 DATABASE CONTENTS")
print("--------------------------")

for (table,) in tables:
    print(f"\n=== TABLE: {table} ===")

    # Get column names
    c.execute(f"PRAGMA table_info({table})")
    cols = [col[1] for col in c.fetchall()]
    print("Columns:", cols)

    # Get all rows
    c.execute(f"SELECT * FROM {table}")
    rows = c.fetchall()

    if not rows:
        print("(no rows)")
    else:
        for row in rows:
            print(row)

conn.close()
print("\nDone.")
