"""
Database migration script to add authentication and role-based access:
- Users (buyers)
- Administrators
- Mess Owners
"""
import sqlite3
import os
import hashlib

db_path = os.path.join(os.path.dirname(__file__), 'tiffin.db')
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

try:
    # Users table (buyers)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE,
            password_hash TEXT NOT NULL,
            full_name TEXT,
            phone TEXT,
            address TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_login TIMESTAMP
        )
    ''')
    
    # Administrators table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS administrators (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT,
            email TEXT,
            role TEXT DEFAULT 'admin',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_login TIMESTAMP
        )
    ''')
    
    # Mess Owners table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS mess_owners (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT,
            email TEXT,
            phone TEXT,
            mess_id INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_login TIMESTAMP,
            FOREIGN KEY (mess_id) REFERENCES mess(id)
        )
    ''')
    
    # Helper function to hash passwords
    def hash_password(password):
        return hashlib.sha256(password.encode()).hexdigest()
    
    # Create default admin account (username: admin, password: admin123)
    admin_exists = cursor.execute("SELECT COUNT(*) FROM administrators WHERE username = 'admin'").fetchone()[0]
    if admin_exists == 0:
        admin_password = hash_password('admin123')
        cursor.execute("""
            INSERT INTO administrators (username, password_hash, full_name, email, role)
            VALUES (?, ?, ?, ?, ?)
        """, ('admin', admin_password, 'System Administrator', 'admin@tiffinfinder.com', 'admin'))
        print("✅ Default admin created: username='admin', password='admin123'")
    
    # Create default mess owner account (username: owner1, password: owner123)
    owner_exists = cursor.execute("SELECT COUNT(*) FROM mess_owners WHERE username = 'owner1'").fetchone()[0]
    if owner_exists == 0:
        owner_password = hash_password('owner123')
        cursor.execute("""
            INSERT INTO mess_owners (username, password_hash, full_name, email, phone, mess_id)
            VALUES (?, ?, ?, ?, ?, ?)
        """, ('owner1', owner_password, 'Mess Owner 1', 'owner1@tiffinfinder.com', '9876543210', 1))
        print("✅ Default mess owner created: username='owner1', password='owner123'")
    
    # Create default user account (username: user1, password: user123)
    user_exists = cursor.execute("SELECT COUNT(*) FROM users WHERE username = 'user1'").fetchone()[0]
    if user_exists == 0:
        user_password = hash_password('user123')
        cursor.execute("""
            INSERT INTO users (username, password_hash, full_name, email, phone)
            VALUES (?, ?, ?, ?, ?)
        """, ('user1', user_password, 'Test User', 'user1@example.com', '9876543210'))
        print("✅ Default user created: username='user1', password='user123'")
    
    conn.commit()
    print("\n✅ Authentication migration completed successfully!")
    print("   - Created users table")
    print("   - Created administrators table")
    print("   - Created mess_owners table")
    print("\n📝 Default Accounts Created:")
    print("   Admin: username='admin', password='admin123'")
    print("   Owner: username='owner1', password='owner123'")
    print("   User: username='user1', password='user123'")
    
except sqlite3.Error as e:
    print(f"❌ Error during migration: {e}")
    conn.rollback()
finally:
    conn.close()

